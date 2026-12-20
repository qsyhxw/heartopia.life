#!/usr/bin/env python3
"""Cross-season high-potential subtopic radar for Heartopia.Life. Stdlib only.

Combines three automated signals:
  1. Official Steam News announcements (extracts [Section] topics + key entities)
  2. Competitor sitemaps (from config/competitor-watch.json) vs local sitemap.xml gap check
  3. Reddit r/heartopia hot/new posts for real player question demand

Outputs ranked P0/P1 Topic Briefs, persists dedup state in GitHub Issues (like site_watch.py),
and sends a Gmail digest when new P0/P1 subtopics emerge or upgrade.
Also supports `--notify-hunt-report <path>` for daily hunt unlock reminders.
"""
import argparse
import base64
import gzip
import json
import os
import re
import smtplib
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

UA = "HeartopiaLifeSubtopicRadar/1.0 (+https://heartopia.life/)"
API = "https://api.github.com"
STATE_RE = re.compile(r"<!-- subtopic-radar-state (\S+) -->")

STOPWORDS = {
    "the", "and", "for", "with", "from", "new", "heartopia", "event", "events",
    "phase", "start", "limited", "exclusive", "fashionwave", "season", "wave",
    "guide", "how", "what", "when", "day", "days", "update", "news", "all",
}


def slugify(text: str) -> str:
    s = re.sub(r"['’]", "", text.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def tokens_of(text: str) -> set[str]:
    return {t for t in slugify(text).split("-") if len(t) >= 3 and t not in STOPWORDS}


def http_get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,application/xml,text/xml,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data


def clean_bbcode(raw: str) -> str:
    text = raw.replace("\\[", "[").replace("\\]", "]")
    text = re.sub(r"\[/?(?:p|b|i|u|h[1-6]|list|\*|url[^\]]*|img[^\]]*)\]", "\n", text, flags=re.I)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def extract_official_candidates(news_items: list[dict], cfg: dict) -> list[dict]:
    """Parse Steam announcements into structured subtopic candidates."""
    ignore = {s.lower() for s in cfg.get("ignore_sections", [])}
    high_kw = [k.lower() for k in cfg.get("high_intent_section_keywords", [])]
    aliases = cfg.get("entity_aliases", {})
    found = {}

    for item in news_items:
        title = str(item.get("title", "")).strip()
        url = str(item.get("url", "")).strip()
        raw = str(item.get("contents", ""))
        text = clean_bbcode(raw)

        # Find bracketed headings like [Whimsy Resort], [Treasure Hunt], [Limited Recipes]
        matches = list(re.finditer(r"(?:^|\n)\[([A-Za-z0-9 '&:,\-]{3,60})\]\s*(?:\n|$)", text))
        for idx, m in enumerate(matches):
            sec_name = m.group(1).strip()
            sec_low = sec_name.lower()
            if sec_low in ignore or any(bad in sec_low for bad in ("bug fix", "maintenance", "optimization")):
                continue
            start = m.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else min(len(text), start + 900)
            snippet = re.sub(r"\s+", " ", text[start:end]).strip()[:360]

            sec_slug = slugify(sec_name)
            if not sec_slug or sec_slug in found:
                continue

            # Extract quoted named entities inside this section (e.g., "Rainbow Fish Event", "Roly-Poly Acorn")
            quoted = re.findall(r'"([A-Za-z0-9 \-\']{4,42})"', snippet)
            named = []
            for q in quoted:
                if q not in named and not q.lower().startswith("the answer"):
                    named.append(q)
            if "roly-poly acorn" in snippet.lower() and "Roly-Poly Acorn" not in named:
                named.insert(0, "Roly-Poly Acorn")
            if "holiday treats" in snippet.lower() and "Holiday Treats" not in named:
                named.insert(0, "Holiday Treats")
            if "wonder oak leaves" in snippet.lower() and "Wonder Oak Leaves" not in named:
                named.append("Wonder Oak Leaves")

            is_daily_hunt = bool(re.search(r"(?:one per day|16\s+treasure|daily\s+photo|photo targets)", snippet, re.I))
            is_high_intent = any(k in sec_low for k in high_kw)

            alias_list = list(aliases.get(sec_slug, []))
            for ent in named:
                s_ent = slugify(ent)
                if s_ent and s_ent not in alias_list:
                    alias_list.append(s_ent)
            if sec_slug not in alias_list:
                alias_list.append(sec_slug)

            primary_slug = alias_list[0] if alias_list else sec_slug
            found[sec_slug] = {
                "key": sec_slug,
                "name": sec_name,
                "suggestedSlug": primary_slug,
                "templateType": "daily-hunt" if is_daily_hunt else "guide",
                "highIntentSection": is_high_intent,
                "announcementTitle": title,
                "announcementUrl": url,
                "snippet": snippet,
                "entities": named[:6],
                "aliases": alias_list,
            }
    return list(found.values())


def parse_sitemap_urls(xml_bytes: bytes) -> list[str]:
    urls = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return urls
    for elem in root.iter():
        if elem.tag.endswith("loc") and elem.text:
            urls.append(elem.text.strip())
    return urls


def load_own_paths(root_dir: Path, cfg: dict) -> set[str]:
    paths = set()
    sm = root_dir / cfg.get("own_sitemap_path", "sitemap.xml")
    if sm.exists():
        for u in parse_sitemap_urls(sm.read_bytes()):
            paths.add(urllib.parse.urlparse(u).path.lower())
    hunts_dir = root_dir / "data" / "daily-hunts"
    if hunts_dir.exists():
        for f in hunts_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                paths.add(f"/events/{data.get('eventSlug', '')}/{data.get('slug', '')}/".lower())
            except Exception:
                pass
    return paths


def is_covered_locally(candidate: dict, own_paths: set[str]) -> list[str]:
    """Return matching own paths if this candidate already has a dedicated subtopic page."""
    matches = []
    aliases = [a.lower() for a in candidate.get("aliases", []) if len(a) >= 4]
    for p in own_paths:
        # Ignore the broad root event page when checking subtopic coverage
        segs = [s for s in p.strip("/").split("/") if s]
        if not segs:
            continue
        last_seg = segs[-1]
        for alias in aliases:
            if alias == last_seg or (len(alias) >= 8 and alias in last_seg):
                matches.append(p)
                break
    return sorted(set(matches))


def score_candidates(
    candidates: list[dict],
    own_paths: set[str],
    competitor_urls: dict[str, list[str]],
    reddit_posts: list[dict],
    cfg: dict,
) -> list[dict]:
    intent_kw = [k.lower() for k in cfg.get("community_intent_keywords", [])]
    p0_cut = int(cfg.get("p0_threshold", 60))
    p1_cut = int(cfg.get("p1_threshold", 40))
    scored = []

    for c in candidates:
        own_hits = is_covered_locally(c, own_paths)
        covered = bool(own_hits)

        match_terms = set()
        for a in c.get("aliases", []):
            match_terms.add(a.replace("-", " "))
            match_terms.add(a)
        match_terms.add(c["name"].lower())
        for ent in c.get("entities", []):
            match_terms.add(ent.lower())
        c_tokens = tokens_of(c["name"] + " " + " ".join(c.get("entities", [])))

        # Competitor matches
        comp_hits = {}
        for comp_name, urls in competitor_urls.items():
            matched = []
            for u in urls:
                path_low = urllib.parse.urlparse(u).path.lower()
                if any(term in path_low for term in c.get("aliases", []) if len(term) >= 5):
                    matched.append(u)
                elif c_tokens:
                    u_tokens = tokens_of(path_low)
                    if len(c_tokens & u_tokens) >= 2:
                        matched.append(u)
            if matched:
                comp_hits[comp_name] = matched[:3]

        # Community Reddit matches
        post_hits = []
        has_question_intent = False
        for post in reddit_posts:
            title_low = str(post.get("title", "")).lower()
            if any(t in title_low for t in match_terms if len(t) >= 5):
                post_hits.append(post)
                if any(k in title_low for k in intent_kw):
                    has_question_intent = True

        score = 0
        reasons = []
        if not covered:
            score += 40
            reasons.append("official section missing dedicated page (+40)")
            if c.get("highIntentSection"):
                score += 10
                reasons.append("high-intent gameplay/collector section (+10)")
            if c.get("templateType") == "daily-hunt":
                score += 10
                reasons.append("repeatable daily-hunt demand (+10)")
        else:
            score += 10
            reasons.append(f"already covered locally ({own_hits[0]})")

        if comp_hits:
            comp_pts = min(40, len(comp_hits) * 20)
            score += comp_pts
            reasons.append(f"{len(comp_hits)} competitor(s) have dedicated URLs (+{comp_pts})")
            if len(comp_hits) >= 2:
                score += 15
                reasons.append("multi-competitor convergence (+15)")

        if post_hits:
            comm_pts = min(24, len(post_hits) * 6)
            score += comm_pts
            reasons.append(f"{len(post_hits)} recent Reddit post(s) (+{comm_pts})")
            if has_question_intent:
                score += 8
                reasons.append("player search/question intent detected (+8)")

        tier = "COVERED" if covered else ("P0" if score >= p0_cut else ("P1" if score >= p1_cut else "P2"))
        scored.append({
            **c,
            "covered": covered,
            "ownPaths": own_hits,
            "competitorCount": len(comp_hits),
            "competitorSamples": comp_hits,
            "redditCount": len(post_hits),
            "redditSamples": [{"title": p["title"], "score": p.get("score", 0)} for p in post_hits[:3]],
            "score": score,
            "tier": tier,
            "reasons": reasons,
        })

    scored.sort(key=lambda x: (x["covered"], -x["score"], x["name"]))
    return scored


def fetch_steam_news(appid: int, count: int) -> list[dict]:
    url = f"https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid={appid}&count={count}&maxlength=0"
    data = json.loads(http_get(url).decode("utf-8"))
    return data.get("appnews", {}).get("newsitems", [])


def fetch_competitor_sitemaps(root_dir: Path, cfg: dict) -> tuple[dict[str, list[str]], list[str]]:
    comp_cfg_path = root_dir / cfg.get("competitor_config", "config/competitor-watch.json")
    result = {}
    failures = []
    if not comp_cfg_path.exists():
        return result, failures
    comp_cfg = json.loads(comp_cfg_path.read_text(encoding="utf-8"))
    for comp in comp_cfg.get("competitors", []):
        name = comp["name"]
        try:
            xml = http_get(comp["sitemap"], timeout=15)
            urls = parse_sitemap_urls(xml)
            # Handle sitemap index up to 3 sub-sitemaps
            if urls and all(u.endswith(".xml") or "sitemap" in u.lower() for u in urls[:3]):
                expanded = []
                for sub in urls[:3]:
                    try:
                        expanded.extend(parse_sitemap_urls(http_get(sub, timeout=15)))
                    except Exception:
                        pass
                urls = expanded
            result[name] = urls[:3000]
        except Exception as exc:
            failures.append(f"{name}: {exc}")
    return result, failures


def fetch_reddit_posts(subreddit: str) -> tuple[list[dict], list[str]]:
    posts = {}
    failures = []
    for feed in ("hot", "new"):
        json_url = f"https://www.reddit.com/r/{subreddit}/{feed}.json?limit=50"
        rss_url = f"https://www.reddit.com/r/{subreddit}/{feed}/.rss"
        try:
            payload = json.loads(http_get(json_url, timeout=15).decode("utf-8"))
            for child in payload.get("data", {}).get("children", []):
                d = child.get("data", {})
                pid = d.get("id")
                if pid:
                    posts[pid] = {
                        "id": pid,
                        "title": d.get("title", ""),
                        "score": int(d.get("score", 0)),
                        "comments": int(d.get("num_comments", 0)),
                    }
            continue
        except Exception as json_exc:
            try:
                xml = http_get(rss_url, timeout=15)
                root = ET.fromstring(xml)
                ns = {"atom": "http://www.w3.org/2005/Atom"}
                for entry in root.findall("atom:entry", ns):
                    eid = (entry.findtext("atom:id", "", ns) or "").strip()
                    title = (entry.findtext("atom:title", "", ns) or "").strip()
                    if eid and title:
                        posts[eid] = {"id": eid, "title": title, "score": 1, "comments": 0}
                continue
            except Exception as rss_exc:
                failures.append(f"reddit/{feed}: {json_exc} | rss: {rss_exc}")
    return list(posts.values()), failures


def format_topic_briefs(items: list[dict], site: str) -> str:
    lines = [f"## {site} 高潜力子专题雷达日报（{datetime.now(timezone.utc).strftime('%Y-%m-%d')}）", ""]
    for idx, it in enumerate(items, 1):
        lines.append(f"### {idx}. [{it['tier']}] {it['name']}（得分 {it['score']}）")
        lines.append(f"- **建议 URL 路由**：`/events/<event-slug>/{it['suggestedSlug']}/`")
        lines.append(f"- **建议模板类型**：`{it['templateType']}`")
        lines.append(f"- **来源公告**：{it['announcementTitle']}")
        if it.get("entities"):
            lines.append(f"- **核心实体词**：{', '.join(it['entities'])}")
        lines.append(f"- **竞品覆盖**：{it['competitorCount']} 家 · **社区热帖**：{it['redditCount']} 篇")
        lines.append(f"- **打分依据**：{'; '.join(it['reasons'])}")
        lines.append(f"- **官方摘要**：{it['snippet'][:220]}")
        if it.get("redditSamples"):
            sample_titles = " / ".join(s["title"][:70] for s in it["redditSamples"])
            lines.append(f"- **玩家热议标题**：{sample_titles}")
        lines.append("")
    lines.append("### 一键交付建页方式")
    lines.append("直接把本 Issue 链接或其中某条 Topic Brief 发给 Agent，说明「按 `daily-hunt` 或 `guide` 模板创建该子专题并挂载内链」即可自动建页、过门控并更新 sitemap。")
    return "\n".join(lines)


class GitHubIssues:
    def __init__(self, dry_run: bool):
        self.repo = os.environ.get("GITHUB_REPOSITORY", "")
        self.token = os.environ.get("GITHUB_TOKEN", "")
        self.dry = dry_run or not (self.repo and self.token)

    def _call(self, method: str, path: str, payload=None):
        req = urllib.request.Request(
            API + path,
            method=method,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={
                "Authorization": f"Bearer {self.token}",
                "User-Agent": UA,
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"null")

    def ensure_label(self, label: str, color: str = "d93f0b"):
        if self.dry:
            return
        try:
            self._call("POST", f"/repos/{self.repo}/labels", {"name": label, "color": color})
        except urllib.error.HTTPError as e:
            if e.code != 422:
                raise

    def last_state(self, label: str, key: str) -> dict:
        if not (self.repo and self.token):
            return {}
        q = urllib.parse.quote(f'repo:{self.repo} label:{label} "subtopic-radar-key {key}" in:body')
        res = self._call("GET", f"/search/issues?q={q}&sort=created&order=desc&per_page=5")
        for it in res.get("items", []):
            m = STATE_RE.search(it.get("body") or "")
            if m and f"subtopic-radar-key {key} " in it.get("body", ""):
                return json.loads(base64.b64decode(m.group(1)).decode("utf-8"))
        return {}

    def create(self, title: str, body: str, label: str, key: str, state: dict) -> str:
        blob = base64.b64encode(json.dumps(state, separators=(",", ":")).encode("utf-8")).decode("utf-8")
        full = f"{body}\n\n<!-- subtopic-radar-key {key} -->\n<!-- subtopic-radar-state {blob} -->\n"
        if self.dry:
            print(f"--- DRY-RUN Issue: {title}\n{full[:2500]}\n")
            return "(dry-run)"
        self.ensure_label(label)
        it = self._call("POST", f"/repos/{self.repo}/issues", {"title": title, "body": full, "labels": [label]})
        return it["html_url"]


def send_gmail(subject: str, body: str, dry_run: bool):
    if dry_run:
        print(f"--- DRY-RUN Email: {subject}\n{body[:1500]}")
        return
    user = os.environ.get("GMAIL_USERNAME", "").strip()
    pwd = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    to = (os.environ.get("PATCH_ALERT_EMAIL") or os.environ.get("EVENT_ALERT_EMAIL") or "").strip()
    if not (user and pwd and to):
        print("::warning::Gmail secrets missing; skipped email notification.")
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30) as smtp:
        smtp.login(user, pwd)
        smtp.send_message(msg)
    print(f"Radar digest email sent to {to}.")


def format_hunt_pr_body(report: dict) -> str:
    lines = [
        f"## 每日寻宝单源 / 新词候选位置待审（{report.get('checkedAt', '')}）",
        "",
        "以下位置仅命中单一来源或含词典未收录新地标，已自动生成五语页面并通过 `content_gate.py`。核对无误后点击 **Merge** 即可上线：",
        "",
    ]
    for h in report.get("hunts", []):
        if not h.get("prCandidates"):
            continue
        lines.append(f"### {h['eventSlug']} / {h['targetEntity']}")
        for item in h["prCandidates"]:
            lines.append(f"- **Day {item['day']} — {item['name']}**（`{item['reason']}`）")
            lines.append(f"  - 位置：{item['location']}")
            lines.append(f"  - 泡泡：{item['rewardBubble']}")
        lines.append("")
    return "\n".join(lines)


def notify_hunt_report(report_path: str, dry_run: bool):
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    pr_url = os.environ.get("PR_URL", "").strip()
    lines = [f"## 每日寻宝自动同步播报（{report.get('checkedAt', '')}）", ""]
    has_event = False
    for h in report.get("hunts", []):
        auto_days = h.get("autoPublishedDays", [])
        pr_days = h.get("prCandidates", [])
        new_days = h.get("newlyUnlocked", [])
        if not (auto_days or pr_days or new_days):
            continue
        has_event = True
        lines.append(f"### {h['eventSlug']} / {h['targetEntity']}")
        lines.append(f"- 数据文件：`data/daily-hunts/{h['eventSlug']}.json` · 专题路径：`/events/{h['eventSlug']}/{h['slug']}/`")
        if auto_days:
            lines.append(f"- **已自动直推上线（{len(auto_days)} 天）**：" + ", ".join(f"Day {d['day']} ({d['name']})" for d in auto_days))
        if pr_days:
            lines.append(f"- **已自动建审核 PR（{len(pr_days)} 天，一键 Merge 上线）**：" + ", ".join(f"Day {d['day']} ({d['reason']})" for d in pr_days))
            if pr_url:
                lines.append(f"  - 审核 PR：{pr_url}")
        if new_days:
            lines.append("- **今日新解锁待线索**：" + ", ".join(f"Day {d}" for d in new_days))
        lines.append("")
    if not has_event:
        print("No daily hunt status changes to notify.")
        return
    body = "\n".join(lines)
    title = f"[heartopia.life] 每日寻宝同步：直推 {report.get('autoPublishedTotal', 0)} · 待审 PR {report.get('prCandidatesTotal', 0)} · 新解锁 {report.get('newlyUnlockedTotal', 0)}"
    issues = GitHubIssues(dry_run)
    url = issues.create(title, body, "daily-hunt-sync", "daily-hunt-unlock", {"checkedAt": report.get("checkedAt")})
    send_gmail(title, f"{body}\nIssue: {url}\n", dry_run)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/subtopic-radar.json")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--out-json", default="")
    parser.add_argument("--notify-hunt-report", default="")
    parser.add_argument("--format-hunt-pr", default="")
    args = parser.parse_args()

    if args.format_hunt_pr:
        print(format_hunt_pr_body(json.loads(Path(args.format_hunt_pr).read_text(encoding="utf-8"))))
        return

    if args.notify_hunt_report:
        notify_hunt_report(args.notify_hunt_report, args.dry_run)
        return

    root_dir = Path(__file__).resolve().parent.parent
    cfg = json.loads((root_dir / args.config).read_text(encoding="utf-8"))
    own_paths = load_own_paths(root_dir, cfg)

    failures = []
    news_items = []
    comp_urls = {}
    reddit_posts = []

    if not args.offline:
        try:
            news_items = fetch_steam_news(int(cfg["steam_appid"]), int(cfg.get("steam_news_count", 5)))
        except Exception as exc:
            failures.append(f"steam-news: {exc}")
        comp_urls, comp_fail = fetch_competitor_sitemaps(root_dir, cfg)
        failures.extend(comp_fail)
        reddit_posts, red_fail = fetch_reddit_posts(cfg.get("reddit_subreddit", "heartopia"))
        failures.extend(red_fail)

    candidates = extract_official_candidates(news_items, cfg)
    ranked = score_candidates(candidates, own_paths, comp_urls, reddit_posts, cfg)
    actionable = [r for r in ranked if r["tier"] in ("P0", "P1")]

    summary = {
        "checkedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "site": cfg.get("site", "heartopia.life"),
        "totalCandidates": len(ranked),
        "p0Count": sum(1 for r in ranked if r["tier"] == "P0"),
        "p1Count": sum(1 for r in ranked if r["tier"] == "P1"),
        "coveredCount": sum(1 for r in ranked if r["covered"]),
        "failures": failures,
        "ranked": ranked,
    }

    if args.out_json:
        out_p = Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    issues = GitHubIssues(args.dry_run)
    label = cfg.get("label", "subtopic-radar")
    prev_state = issues.last_state(label, "heartopia-subtopics")
    prev_tiers = prev_state.get("tiers", {})
    rank_weight = {"P0": 3, "P1": 2, "P2": 1, "COVERED": 0}

    fresh = [
        it for it in actionable
        if rank_weight.get(it["tier"], 0) > rank_weight.get(prev_tiers.get(it["key"], "P2"), 1)
        or it["key"] not in prev_tiers
    ]

    next_tiers = {**prev_tiers, **{it["key"]: it["tier"] for it in ranked}}
    if fresh:
        body = format_topic_briefs(fresh, cfg.get("site", "heartopia.life"))
        if failures:
            body += "\n\n### 非致命抓取告警\n" + "\n".join(f"- {f}" for f in failures)
        title = f"[{cfg.get('site', 'heartopia.life')}] 高潜力子专题雷达：{len(fresh)} 个新增/升级选题"
        issue_url = issues.create(title, body, label, "heartopia-subtopics", {"tiers": next_tiers})
        send_gmail(title, f"{body}\n\nIssue: {issue_url}\n", args.dry_run)
    else:
        print(f"No new or upgraded P0/P1 subtopics ({len(ranked)} evaluated, {summary['coveredCount']} already covered).")

    if args.dry_run:
        print(json.dumps({
            "totalCandidates": summary["totalCandidates"],
            "p0Count": summary["p0Count"],
            "p1Count": summary["p1Count"],
            "coveredCount": summary["coveredCount"],
            "failures": failures,
            "top": [
                {
                    "tier": r["tier"],
                    "score": r["score"],
                    "name": r["name"],
                    "suggestedSlug": r["suggestedSlug"],
                    "templateType": r["templateType"],
                    "covered": r["covered"],
                    "competitorCount": r["competitorCount"],
                    "redditCount": r["redditCount"],
                }
                for r in ranked[:12]
            ],
        }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
