"""Build the Pull a Seed GAME_HUB section on Heartopia.Life (stdlib-only)."""
from __future__ import annotations

import copy
import hashlib
import html as html_lib
import json
import re
import struct
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_PATH = ROOT / "data/pull-a-seed-pages.json"
CODES_PATH = ROOT / "data/pull-a-seed-codes.json"

PAGES_DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))
CODES_DATA = json.loads(CODES_PATH.read_text(encoding="utf-8"))

# Explicit allowlist extraction from reviewed regular reference page (00 §0.2 #7)
REF_HTML = (ROOT / "loftia/fishing/index.html").read_text(encoding="utf-8").replace("\r\n", "\n")
REF_SCRIPTS = re.findall(r"<script\b[^>]*>[\s\S]*?</script>", REF_HTML, re.I)


def pick_one(predicate, label: str) -> str:
    hits = [b for b in REF_SCRIPTS if predicate(b)]
    if len(hits) != 1:
        raise RuntimeError(f"Expected exactly 1 {label} script in reference, got {len(hits)}")
    return hits[0]


UMAMI_SCRIPT = pick_one(lambda b: 'data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"' in b, "Umami")
GA_LOADER = pick_one(lambda b: "googletagmanager.com/gtag/js?id=G-FRJ91G3VRR" in b, "GA4 loader")
GA_CONFIG = pick_one(lambda b: "gtag('config', 'G-FRJ91G3VRR')" in b, "GA4 config")
NITRO_QUEUE = pick_one(lambda b: "window.nitroAds=window.nitroAds||" in b, "NitroPay queue")
NITRO_LOADER = pick_one(lambda b: "s.nitropay.com/ads-2368.js" in b, "NitroPay loader")
AD_UNITS = pick_one(lambda b: "createAd('heartopia_anchor'" in b, "NitroPay createAd units")

TRUST_HEAD_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG])
REGULAR_HEAD_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG, NITRO_QUEUE, NITRO_LOADER])


def esc(val: object) -> str:
    return html_lib.escape(str(val), quote=True)


def json_ld_dump(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def asset_ver(rel_path: str) -> str:
    path = ROOT / rel_path.lstrip("/")
    if not path.is_file():
        raise FileNotFoundError(f"Missing static asset: {rel_path}")
    raw = path.read_bytes()
    if path.suffix.lower() in {".css", ".js", ".json", ".svg"}:
        raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:8]


def image_dims(rel_path: str) -> tuple[int, int]:
    path = ROOT / rel_path.lstrip("/")
    if not path.is_file():
        raise FileNotFoundError(f"Missing image asset: {rel_path}")
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
            return w, h
        if chunk == b"VP8 " and len(data) >= 30:
            w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            return w, h
        if chunk == b"VP8L" and len(data) >= 25:
            bits = struct.unpack("<I", data[21:25])[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return w, h
    raise ValueError(f"Unsupported image format: {rel_path}")


def img_tag(src: str, alt: str, *, loading: str = "lazy", cls: str = "") -> str:
    w, h = image_dims(src)
    cls_attr = f' class="{esc(cls)}"' if cls else ""
    return f'<img{cls_attr} src="{esc(src)}" width="{w}" height="{h}" alt="{esc(alt)}" loading="{esc(loading)}">'


# ==================== DUAL-CLOCK TIME & CODE FILTERING (00 §0.2 #8) ====================
def parse_iso_utc(raw: str) -> datetime:
    s = raw.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        y, m, d = (int(x) for x in s.split("-"))
        return datetime(y, m, d, 0, 0, 0, tzinfo=timezone.utc)
    norm = s.replace(" ", "T")
    if norm.endswith(("Z", "z")):
        norm = norm[:-1] + "+00:00"
    dt = datetime.fromisoformat(norm)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def has_time_component(raw: str) -> bool:
    return bool(re.search(r"[Tt ]\d{2}:\d{2}", raw.strip()))


def fmt_month_year(d: date) -> str:
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    return f"{months[d.month - 1]} {d.year}"


def fmt_long_date(d: date) -> str:
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    return f"{months[d.month - 1]} {d.day}, {d.year}"


def resolve_codes_state(codes_data: dict, as_of_dt: datetime) -> dict:
    as_of_utc = as_of_dt.astimezone(timezone.utc)
    as_of_date = as_of_utc.date()
    updated_date = date.fromisoformat(codes_data["updated"])
    live = bool(codes_data.get("live", True))

    active: list[dict] = []
    expired_from_live: list[dict] = []
    needs_review_count = 0

    if live:
        for item in codes_data.get("codes", []):
            added_raw = str(item.get("added", "")).strip()
            if added_raw:
                if has_time_component(added_raw):
                    if parse_iso_utc(added_raw) > as_of_utc:
                        continue
                else:
                    if date.fromisoformat(added_raw[:10]) > as_of_date:
                        continue
            exp_raw = item.get("expires_at")
            if exp_raw:
                if parse_iso_utc(str(exp_raw)) <= as_of_utc:
                    expired_from_live.append({
                        "code": item["code"],
                        "reward": item["reward"],
                        "added": added_raw[:10],
                        "expired_on": str(exp_raw)[:10],
                        "note": "Expired on scheduled UTC cutoff.",
                    })
                    continue
            rev_raw = item.get("review_by")
            past_review = False
            if rev_raw:
                rev_date = parse_iso_utc(str(rev_raw)).date()
                if as_of_date > rev_date:
                    past_review = True
                    needs_review_count += 1
            entry = dict(item)
            entry["past_review"] = past_review
            active.append(entry)

    # Preserve historical fidelity during replay (B01 & v3.103):
    # - Before added: not yet live (skip)
    # - Added <= as_of_date < expired_on (when live=True): active on that historical date!
    # - As_of_date >= expired_on: archived in expired_hist
    expired_hist: list[dict] = []
    if live:
        for item in codes_data.get("expired_codes", []):
            added_raw = str(item.get("added", "")).strip()
            exp_on = str(item.get("expired_on", "")).strip()
            added_d = date.fromisoformat(added_raw[:10]) if added_raw else None
            exp_d = date.fromisoformat(exp_on[:10]) if exp_on else None
            if added_d and added_d > as_of_date:
                continue
            if exp_d and as_of_date < exp_d:
                entry = {
                    "code": item["code"],
                    "reward": item["reward"],
                    "added": added_raw[:10],
                    "status_note": f"Listed by the developer on {fmt_long_date(added_d)}" if added_d else "Listed by the developer",
                    "past_review": False,
                }
                active.append(entry)
                continue
            expired_hist.append(dict(item))

    all_expired = expired_from_live + expired_hist
    is_replay = as_of_date != updated_date
    status_date_str = as_of_date.isoformat() if is_replay else codes_data["updated"]
    status_date_long = fmt_long_date(as_of_date if is_replay else updated_date)

    ms = codes_data["next_milestone"]
    ms_snap_date = date.fromisoformat(ms["snapshot_date"])
    ms_snap_long = fmt_long_date(ms_snap_date)
    ms_snap_utc = parse_iso_utc(ms["snapshot_utc"]) if ms.get("snapshot_utc") else parse_iso_utc(ms["snapshot_date"] + "T00:00:00Z")
    ms_is_different_instant = (as_of_date != ms_snap_date) or (as_of_utc < ms_snap_utc)
    target_likes = int(ms["target_likes"])
    pct = min(100, int(round((ms["current_likes"] * 100) / target_likes)))
    milestone_short = (
        f"{target_likes // 1000}K"
        if target_likes >= 1000 and target_likes % 1000 == 0
        else f"{target_likes:,}"
    )
    milestone_target_fmt = f"{target_likes:,}"

    if not live:
        latest_label = "not live yet"
    elif active:
        latest_label = active[0]["code"]
    else:
        latest_label = "none currently listed"

    return {
        "live": live,
        "as_of_utc": as_of_utc,
        "as_of_date": as_of_date.isoformat(),
        "updated_date": codes_data["updated"],
        "updated_long": fmt_long_date(updated_date),
        "status_date": status_date_str,
        "status_date_long": status_date_long,
        "month_year": fmt_month_year(as_of_date if is_replay else updated_date),
        "is_replay": is_replay,
        "active": active,
        "active_code_count": len(active),
        "expired": all_expired,
        "expired_code_count": len(all_expired),
        "needs_review_count": needs_review_count,
        "latest_code_label": latest_label,
        "milestone_current": ms["current_likes"],
        "milestone_target": target_likes,
        "milestone_short": milestone_short,
        "milestone_target_fmt": milestone_target_fmt,
        "milestone_remaining": max(0, target_likes - ms["current_likes"]),
        "milestone_pct": pct,
        "milestone_label": ms["label"],
        "milestone_snapshot_long": ms_snap_long,
        "milestone_is_replay_note": f" (Roblox snapshot {ms_snap_long} {ms_snap_utc.strftime('%H:%M')} UTC)" if ms_is_different_instant else "",
        "like_ratio_pct": ms["like_ratio_pct"],
    }


def compute_stats(pages_data: dict, codes_data: dict, as_of_dt: datetime) -> dict:
    cs = resolve_codes_state(codes_data, as_of_dt)
    passes = pages_data["game_passes"]
    total_robux = sum(int(p["price"]) for p in passes)
    buckets = [p for p in passes if p.get("is_bucket")]
    best_bucket_eff = max(buckets, key=lambda p: p["bucket_mult"] / p["price"])
    cheapest_pass = min(passes, key=lambda p: p["price"])
    most_expensive = max(passes, key=lambda p: p["price"])

    pass_count = len(passes)
    ms_short = cs["milestone_short"]
    # Unified 3-state descriptions so Hub cards, meta/OG, and Related cards stay 100% consistent (B02)
    if not cs["live"]:
        hub_desc = (
            f"Pull a Seed Roblox guide: code release tracker, 7-day rewards, weather mutations, "
            f"12 soil layers & all {pass_count} game passes."
        )
        codes_desc = (
            f"Pull a Seed Roblox code status (redemption panel not live yet), {ms_short} likes milestone tracker, "
            "7-day daily rewards & free Lucky Seed."
        )
        codes_card_desc = (
            f"Code redemption is not live yet; track the {ms_short} likes milestone, 7-day daily rewards, "
            "and free group Lucky Seed."
        )
        hub_hero_lead = (
            "Code release tracker, 7-day free rewards, HUD walkthrough, weather mutations, "
            "and exact Robux math for all official Pull a Seed game passes."
        )
        footer_tagline = (
            "Independent Roblox reference for Pull a Seed: code release tracking, 7-day rewards, "
            "weather mutations, and official game pass math."
        )
    elif cs["active_code_count"] > 0:
        n = cs["active_code_count"]
        word = "code" if n == 1 else "codes"
        hub_desc = (
            f"Pull a Seed Roblox guide: {n} developer-listed {word} ({cs['latest_code_label']}), "
            f"7-day rewards, weather mutations, 12 soil layers & all {pass_count} game passes."
        )
        codes_desc = (
            f"Pull a Seed Roblox codes ({n} developer-listed: {cs['latest_code_label']}), {ms_short} likes tracker, "
            "reported Shop redeem steps, 7-day rewards & free Lucky Seed."
        )
        codes_card_desc = (
            f"{n} developer-listed {word} ({cs['latest_code_label']}), {ms_short} likes progress tracker, "
            "and community-reported Shop redeem steps."
        )
        hub_hero_lead = (
            "Developer-listed codes, 7-day free rewards, HUD walkthrough, weather mutations, "
            "and exact Robux math for all official Pull a Seed game passes."
        )
        footer_tagline = (
            "Independent Roblox reference for Pull a Seed: developer-listed codes, 7-day rewards, "
            "weather mutations, and official game pass math."
        )
    else:
        hub_desc = (
            f"Pull a Seed Roblox guide: 0 active codes listed right now, 7-day rewards, weather mutations, "
            f"12 soil layers & all {pass_count} game passes."
        )
        codes_desc = (
            f"Pull a Seed Roblox codes: 0 active codes listed right now, {ms_short} likes tracker, archived codes, "
            "7-day daily rewards & free Lucky Seed."
        )
        codes_card_desc = (
            f"0 active codes listed right now; track the {ms_short} likes goal, archived codes, and free 7-day rewards."
        )
        hub_hero_lead = (
            "Code milestone tracker, 7-day free rewards, HUD walkthrough, weather mutations, "
            "and exact Robux math for all official Pull a Seed game passes."
        )
        footer_tagline = (
            "Independent Roblox reference for Pull a Seed: code milestone tracking, 7-day rewards, "
            "weather mutations, and official game pass math."
        )

    return {
        **cs,
        "hub_desc": hub_desc,
        "codes_desc": codes_desc,
        "codes_card_desc": codes_card_desc,
        "hub_hero_lead": hub_hero_lead,
        "footer_tagline": footer_tagline,
        "pass_count": pass_count,
        "total_robux": total_robux,
        "total_robux_fmt": f"R${total_robux:,}",
        "bucket_count": len(buckets),
        "best_bucket_name": best_bucket_eff["name"],
        "cheapest_pass_name": cheapest_pass["name"],
        "cheapest_pass_price": f"R${cheapest_pass['price']:,}",
        "most_expensive_name": most_expensive["name"],
        "most_expensive_price": f"R${most_expensive['price']:,}",
        "daily_count": len(codes_data["daily_rewards"]),
        "weather_count": len(pages_data["weather_events"]),
    }


def default_as_of_updated(codes_data: dict) -> datetime:
    noon = parse_iso_utc(codes_data["updated"] + "T12:00:00Z")
    ms_snap = codes_data.get("next_milestone", {}).get("snapshot_utc")
    if ms_snap:
        snap_dt = parse_iso_utc(str(ms_snap))
        if snap_dt.date() == noon.date() and snap_dt > noon:
            return snap_dt
    return noon


def render_official_events_section(pages_data: dict) -> str:
    events = pages_data.get("official_events", [])
    if not events:
        return ""
    rows = "".join(
        "<tr>"
        f"<td><strong>{esc(ev['title'])}</strong><br><span style=\"font-size:0.84rem;color:var(--muted)\">{esc(ev['subtitle'])}</span></td>"
        f"<td>{esc(ev['window_utc'])}</td>"
        f"<td>{esc(ev['note'])}</td>"
        "</tr>"
        for ev in events
    )
    return (
        '  <section id="official-events" class="pas-section">\n'
        '    <h2>Upcoming Official Roblox Events</h2>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Official Event</th><th>Scheduled UTC Window</th><th>Why It Matters</th></tr></thead>\n'
        f'        <tbody>{rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
    )


def render_events_inline_note(pages_data: dict) -> str:
    events = pages_data.get("official_events", [])
    if not events:
        return ""
    parts = [f"<strong>{esc(ev['title'])}</strong> ({esc(ev['window_utc'])})" for ev in events]
    return (
        '<p style="margin:8px 0 0;font-size:0.86rem;color:var(--muted)">'
        f'Scheduled Roblox events: {" &middot; ".join(parts)}.</p>'
    )


def fmt(text: str, st: dict) -> str:
    return str(text).format(**st)


# ==================== SHARED SHELL & COMPONENTS ====================
def render_header(active_slug: str, pages_data: dict) -> str:
    nav_links = []
    for item in pages_data["nav"]:
        cur = ' aria-current="page"' if item["slug"] == active_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    icon_html = img_tag("/assets/pull-a-seed/promo/game-icon.webp", "", loading="eager", cls="pas-brand-icon")
    return (
        '<a class="pas-skip" href="#main">Skip to content</a>\n'
        '<header class="pas-header">\n'
        '  <div class="pas-header-inner">\n'
        f'    <a class="pas-brand" href="{esc(pages_data["hub_url"])}">{icon_html}'
        f'<span class="pas-brand-text"><span class="pas-brand-title">{esc(pages_data["brand_title"])}</span>'
        f'<span class="pas-brand-sub">{esc(pages_data["subtitle"])}</span></span></a>\n'
        '    <button class="pas-nav-toggle" type="button" data-nav-toggle aria-expanded="false" aria-controls="pas-main-nav">Menu</button>\n'
        f'    <nav id="pas-main-nav" class="pas-nav" data-nav-menu aria-label="Pull a Seed navigation">{"".join(nav_links)}</nav>\n'
        '  </div>\n'
        '</header>'
    )


def render_footer(pages_data: dict, st: dict) -> str:
    ft = pages_data["footer"]
    cols_html = []
    for col in ft["columns"]:
        links = "".join(
            f'<a href="{esc(lk["href"])}">{esc(fmt(lk["label"], st))}</a>'
            for lk in col["links"]
        )
        cols_html.append(f'<div class="footer-col"><h2>{esc(col["title"])}</h2>{links}</div>')

    # Latest updates (single source of truth shared with hub page per 02 §5.2 v3.40)
    upd_links = "".join(
        f'<a href="{esc(u["href"])}">{esc(u["title"])}</a>'
        for u in pages_data["latest_updates"][:3]
    )
    off_links = "".join(
        f'<a href="{esc(o["href"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a>'
        for o in ft["official"]
    )
    cols_html.append(
        '<div class="footer-col">'
        f'<h2>Latest &amp; Official</h2>{upd_links}{off_links}'
        '</div>'
    )
    info_links = "".join(
        f'<a href="{esc(i["href"])}">{esc(i["label"])}</a>'
        for i in ft["info"]
    )
    return (
        '<footer class="site-footer">\n'
        '  <div class="footer-grid">\n'
        '    <div class="footer-brand">\n'
        f'      <strong>{esc(pages_data["brand_title"])} Guide</strong>\n'
        f'      <p>{esc(fmt(ft["tagline"], st))}</p>\n'
        f'      <p>{esc(ft["disclaimer"])}</p>\n'
        f'      <span class="footer-version">{esc(ft["version"])}</span>\n'
        '    </div>\n'
        f'    {"".join(cols_html)}\n'
        '  </div>\n'
        '  <div class="footer-info">\n'
        f'    <span>&copy; 2026 Heartopia.Life &middot; {esc(pages_data["brand_title"])} Section</span>\n'
        f'    <div class="footer-info-links">{info_links}</div>\n'
        '  </div>\n'
        '</footer>'
    )


def render_breadcrumb(items: list[tuple[str, str]]) -> tuple[str, dict]:
    parts = []
    schema_items = []
    for idx, (label, href) in enumerate(items, start=1):
        if idx < len(items):
            parts.append(f'<a href="{esc(href)}">{esc(label)}</a><span aria-hidden="true">/</span>')
        else:
            parts.append(f'<span aria-current="page">{esc(label)}</span>')
        schema_items.append({
            "@type": "ListItem",
            "position": idx,
            "name": label,
            "item": SITE + href,
        })
    html_str = f'<nav class="pas-crumb" aria-label="Breadcrumb">{"".join(parts)}</nav>'
    schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": schema_items,
    }
    return html_str, schema


def render_faq(faqs: list[tuple[str, str]]) -> tuple[str, dict]:
    items_html = []
    schema_entities = []
    for q, a in faqs:
        items_html.append(
            '<details class="pas-faq-item">'
            f'<summary>{esc(q)}</summary>'
            f'<p>{esc(a)}</p>'
            '</details>'
        )
        schema_entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    html_str = (
        '<section id="faq" class="pas-section">\n'
        '  <h2>Frequently Asked Questions</h2>\n'
        f'  <div class="pas-faq-list">{"".join(items_html)}</div>\n'
        '</section>'
    )
    schema = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": schema_entities,
    }
    return html_str, schema


def render_related(slug: str, pages_data: dict, st: dict) -> str:
    pmap = {p["slug"]: p for p in pages_data["pages"]}
    cur = pmap[slug]
    rels = cur.get("related", [])
    if not rels:
        return ""
    cards = []
    for rslug in rels:
        rp = pmap[rslug]
        cards.append(
            f'<a class="pas-related-link" href="{esc(rp["url"])}">'
            f'<strong>{esc(fmt(rp["title"], st))}</strong>'
            f'<span>{esc(fmt(rp["description"], st))}</span>'
            '</a>'
        )
    return (
        '<section class="pas-related" aria-label="Related guides">\n'
        '  <h2>Next Pull a Seed Guides</h2>\n'
        f'  <div class="pas-related-grid">{"".join(cards)}</div>\n'
        '</section>'
    )


def render_ad_slot(slot_id: str) -> str:
    return f'<div class="pas-ad-wrap"><div id="{esc(slot_id)}"></div></div>'


def render_shell(
    page: dict,
    main_html: str,
    pages_data: dict,
    st: dict,
    *,
    og_image: str,
    schemas: list[dict],
) -> str:
    is_plain = bool(page.get("plain"))
    is_hub = page["slug"] == ""
    title = fmt(page["title"], st)
    desc = fmt(page["description"], st)
    canon = SITE + page["url"]
    theme_v = asset_ver("/assets/pull-a-seed/theme.css")
    app_v = asset_ver("/assets/pull-a-seed/app.js")
    extra_css = ""
    if is_hub:
        hub_v = asset_ver("/assets/pull-a-seed/hub.css")
        extra_css = f'\n  <link rel="stylesheet" href="/assets/pull-a-seed/hub.css?v={hub_v}">'

    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_ad_script = "" if is_plain else f"\n{AD_UNITS}"
    body_cls = "pull-a-seed-theme pull-a-seed-hub" if is_hub else "pull-a-seed-theme pull-a-seed-guide"

    schema_tags = "\n".join(
        f'  <script type="application/ld+json">{json_ld_dump(sc)}</script>'
        for sc in schemas
    )
    if schema_tags:
        schema_tags = "\n" + schema_tags

    html = (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '  <meta charset="UTF-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'  <title>{esc(title)}</title>\n'
        f'  <meta name="description" content="{esc(desc)}">\n'
        f'  <link rel="canonical" href="{esc(canon)}">\n'
        f'  <meta property="og:title" content="{esc(title)}">\n'
        f'  <meta property="og:description" content="{esc(desc)}">\n'
        f'  <meta property="og:url" content="{esc(canon)}">\n'
        '  <meta property="og:type" content="website">\n'
        f'  <meta property="og:image" content="{SITE}{esc(og_image)}">\n'
        '  <link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '  <link rel="icon" type="image/x-icon" href="/favicon.ico">\n'
        '  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">\n'
        f'  <link rel="stylesheet" href="/assets/pull-a-seed/theme.css?v={theme_v}">{extra_css}\n'
        f'{head_scripts}{schema_tags}\n'
        '</head>\n'
        f'<body class="{body_cls}" data-format="{esc(page["format"])}">\n'
        f'{render_header(page["slug"], pages_data)}\n'
        f'<main id="main">\n{main_html}\n</main>\n'
        f'{render_footer(pages_data, st)}\n'
        f'<script defer src="/assets/pull-a-seed/app.js?v={app_v}"></script>{body_ad_script}\n'
        '</body>\n'
        '</html>\n'
    )
    # Strip trailing whitespace on lines so git diff --check stays clean
    return "\n".join(line.rstrip() for line in html.replace("\r\n", "\n").splitlines()) + "\n"


# ==================== PAGE 1: HUB (/pull-a-seed/) ====================
def build_hub(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    snap = pages_data["stats_snapshot"]
    hero_img = img_tag(
        "/assets/pull-a-seed/promo/underground-strata.webp",
        "Pull a Seed underground strata cross-section from Topsoil turf down to crystal caverns and the purple core",
        loading="eager",
    )

    if not st["live"]:
        live_code_block = (
            '<div class="pas-live-code-box">\n'
            '  <div class="pas-live-code-top">\n'
            '    <div class="pas-live-code-meta"><strong>Code system status:</strong> Not live yet in the client.</div>\n'
            '  </div>\n'
            f'  <p style="margin:0;font-size:0.88rem;color:#e6ddf7">Checked {esc(st["status_date_long"])}. Meanwhile claim the 7-day Daily Rewards and Free Group Lucky Seed.</p>\n'
            '</div>'
        )
    elif st["active_code_count"] > 0:
        first_code = st["active"][0]
        live_code_block = (
            '<div class="pas-live-code-box">\n'
            '  <div class="pas-live-code-top">\n'
            '    <div class="pas-live-code-meta">'
            f'      <span id="pas-hub-code-val" class="pas-live-code-tag">{esc(first_code["code"])}</span>'
            f'      <span><strong>{esc(first_code["reward"])}</strong> &middot; {st["active_code_count"]} active code</span>'
            '    </div>\n'
            f'    <button type="button" class="pas-btn-copy" data-copy-code="{esc(first_code["code"])}" data-copy-target="pas-hub-code-val">Copy Code</button>\n'
            '  </div>\n'
            f'  <p style="margin:0;font-size:0.86rem;color:#e6ddf7">Next code milestone: <strong>{esc(st["milestone_label"])}</strong> ({st["milestone_current"]:,} / {st["milestone_target"]:,} likes &middot; {st["milestone_pct"]}%{esc(st["milestone_is_replay_note"])}).</p>\n'
            '</div>'
        )
    else:
        live_code_block = (
            '<div class="pas-live-code-box">\n'
            '  <div class="pas-live-code-top">\n'
            '    <div class="pas-live-code-meta"><strong>0 active codes</strong> currently listed in the official Roblox description.</div>\n'
            '  </div>\n'
            f'  <p style="margin:0;font-size:0.86rem;color:#e6ddf7">Next code drops at <strong>{esc(st["milestone_label"])}</strong> ({st["milestone_current"]:,} / {st["milestone_target"]:,} likes). Claim the free 7-day rewards and group Lucky Seed instead.</p>\n'
            '</div>'
        )

    cards_html = []
    for c in pages_data["hub_cards"]:
        feat_cls = " is-featured" if c.get("featured") else ""
        icon_html = img_tag(c["icon"], "", loading="eager" if c.get("featured") else "lazy", cls="pas-entry-icon")
        cards_html.append(
            f'<a class="pas-entry-card{feat_cls}" href="{esc(c["href"])}">'
            f'{icon_html}'
            '<span class="pas-entry-body">'
            f'<span class="pas-entry-badge">{esc(c["badge"])}</span>'
            f'<span class="pas-entry-title">{esc(fmt(c["title"], st))}</span>'
            f'<span class="pas-entry-desc">{esc(fmt(c["desc"], st))}</span>'
            '</span></a>'
        )

    updates_html = "".join(
        '<article class="pas-update-card">'
        f'<span class="pas-update-date">{esc(u["date"])}</span>'
        f'<a href="{esc(u["href"])}">{esc(u["title"])}</a>'
        f'<p>{esc(u["summary"])}</p>'
        '</article>'
        for u in pages_data["latest_updates"]
    )

    if not st["live"]:
        faq_code_a = "No in-game code redemption box is live yet. Check the Codes page for milestone tracking, the 7-day Daily Rewards table, and the free Grows Underground group Lucky Seed."
    elif st["active_code_count"] > 0:
        live_list = ", ".join(c["code"] for c in st["active"])
        faq_code_a = (
            f"As of {st['status_date_long']}, the official Roblox description lists {st['active_code_count']} active code ({live_list}) for {st['active'][0]['reward']}. "
            f"The next milestone code unlocks at {st['milestone_target']:,} likes ({st['milestone_current']:,} reached so far)."
        )
    else:
        faq_code_a = (
            f"There are 0 active codes listed as of {st['status_date_long']}. "
            f"The developer's next milestone code unlocks at {st['milestone_target']:,} likes, and you can still claim the 7-day Daily Rewards and free group Lucky Seed."
        )

    faqs = [
        ("What are the current Pull a Seed codes?", faq_code_a),
        (
            "Do seeds grow offline in Pull a Seed?",
            "Yes. Your planted mystery seeds continue growing and building up to x10,000 Luck while you are offline. Buying Sprinkler (R$449, 5x), Gold Sprinkler (R$699, 15x), or Diamond Sprinkler (R$1,299, 35x) keeps all plants automatically watered even while you are away.",
        ),
        (
            "How is Pull a Seed different from Throw a Seed on Roblox?",
            "Pull a Seed by Grows Underground (Place ID 102393510184784) is an underground root-growing and digging simulator across 12 soil layers. Throw a Seed by Fish Time Studios is a separate distance-launching game, so Throw a Seed codes like FROSTY or HARVEST will not work here.",
        ),
        (
            "How do you get a free Lucky Seed without Robux?",
            "Open the right-side REWARDS panel (Day 1/7 gift icon), like and favorite Pull a Seed on Roblox, join the Grows Underground community group, and click CLAIM under Free Lucky Seed. Reaching Day 7 of Daily Rewards also grants a Lucky Seed.",
        ),
        (
            "How do weather mutations work in Pull a Seed?",
            "Watch the weather countdown in the bottom-right corner. When Clear skies rotates into events such as Sunflare (Sunkissed chance) or Ember Shower (Scorched chance), pull mature plants during the active timer to roll value-multiplying mutations.",
        ),
        (
            "Which Pull a Seed game pass gives the best value first?",
            "Green Thumb (R$99) is the cheapest permanent boost (+25% root growth), Gold Bucket (R$199) offers the highest active watering speed per Robux (40x), and Gold Sprinkler (R$699, 15x AFK) delivers nearly double the offline speed per Robux of the base Sprinkler (R$449, 5x).",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    web_app_schema = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Pull a Seed Growth Speed Checker",
        "url": SITE + "/pull-a-seed/",
        "applicationCategory": "GameApplication",
        "operatingSystem": "Any",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

    main_html = (
        '<section class="pas-hero-band">\n'
        '  <div class="pas-hero-inner">\n'
        '    <div class="pas-hero-copy">\n'
        '      <div class="pas-hero-eyebrow">'
        '        <span class="pas-hero-pill">Unofficial Fan Guide</span>'
        f'        <span>{esc(pages_data["platform"])} &middot; {esc(pages_data["price"])}</span>'
        f'        <span class="pas-hero-date">&middot; Updated {esc(st["status_date_long"])}</span>'
        '      </div>\n'
        f'      <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'      <p class="pas-hero-lead">{esc(st["hub_hero_lead"])}</p>\n'
        f'      {live_code_block}\n'
        '      <div class="pas-hero-actions">\n'
        '        <a class="pas-btn pas-btn-primary" href="/pull-a-seed/codes/">All Codes &amp; Freebies</a>\n'
        '        <a class="pas-btn pas-btn-secondary" href="/pull-a-seed/game-passes/">Game Pass Planner</a>\n'
        f'        <a class="pas-btn pas-btn-secondary" href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play on Roblox</a>\n'
        '      </div>\n'
        '    </div>\n'
        '    <div class="pas-hero-panel">\n'
        f'      <div class="pas-strata-frame">{hero_img}</div>\n'
        '    </div>\n'
        '  </div>\n'
        '</section>\n'
        '<div class="pas-wrap">\n'
        '  <section class="pas-entries-wrap" data-hub-entries>\n'
        '    <div class="pas-entries-head">\n'
        '      <h2>Start Here: Pull a Seed Guides &amp; Tools</h2>\n'
        f'      <span style="font-size:0.88rem;color:var(--muted);font-weight:700">{len(pages_data["hub_cards"])} verified task hubs</span>'
        '    </div>\n'
        f'    <div class="pas-entries-grid">{"".join(cards_html)}</div>\n'
        '  </section>\n'
        '  <section class="pas-section" aria-label="Growth speed quick checker">\n'
        '    <h2>Quick Growth Speed Checker</h2>\n'
        '    <div class="pas-quick-calc pas-quick-calc-inline">\n'
        '      <div class="pas-quick-calc-row">\n'
        '        <div>\n'
        '          <label for="pas-hub-minutes">Base unwatered time (min)</label>\n'
        '          <input id="pas-hub-minutes" type="number" min="1" max="10080" value="60">\n'
        '        </div>\n'
        '        <div>\n'
        '          <label for="pas-hub-mode">Watering / Pass setup</label>\n'
        '          <select id="pas-hub-mode">\n'
        '            <option value="f2p-afk">Offline F2P (1x)</option>\n'
        '            <option value="f2p-water" selected>Free Manual Water (5x)</option>\n'
        '            <option value="sprinkler-afk">Sprinkler Offline (5x)</option>\n'
        '            <option value="sprinkler-gt">Sprinkler + Green Thumb (6.25x)</option>\n'
        '            <option value="gold-sprinkler-afk">Gold Sprinkler Offline (15x)</option>\n'
        '            <option value="gold-sprinkler-gt">Gold Sprinkler + Green Thumb (18.75x)</option>\n'
        '            <option value="diamond-sprinkler-afk">Diamond Sprinkler Offline (35x)</option>\n'
        '            <option value="diamond-sprinkler-gt">Diamond Sprinkler + Green Thumb (43.75x)</option>\n'
        '            <option value="gold-bucket">Gold Bucket Active (40x)</option>\n'
        '            <option value="gold-gt">Gold Bucket + Green Thumb (50x)</option>\n'
        '            <option value="diamond-bucket">Diamond Bucket Active (70x)</option>\n'
        '            <option value="rainbow-bucket">Rainbow Bucket Active (100x)</option>\n'
        '            <option value="rainbow-gt">Rainbow Bucket + Green Thumb (125x)</option>\n'
        '          </select>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div id="pas-hub-speed-out" class="pas-quick-calc-result" aria-live="polite">Effective time: <strong>12m</strong> (5x vs. 60m base growth)</div>\n'
        '    </div>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section class="pas-section">\n'
        '    <h2>Pull a Seed Key Numbers at a Glance</h2>\n'
        '    <div class="pas-facts-strip">\n'
        f'      <div class="pas-fact-tile"><span>Soil Depth</span><strong>{snap["soil_layers"]} Layers</strong></div>\n'
        f'      <div class="pas-fact-tile"><span>Plant Tiers</span><strong>{snap["rarities"]} Rarities</strong></div>\n'
        f'      <div class="pas-fact-tile"><span>Max Growth Luck</span><strong>{esc(snap["max_luck"])} Luck</strong></div>\n'
        f'      <div class="pas-fact-tile"><span>Index Completion</span><strong>{esc(snap["index_luck_bonus"])} Permanent</strong></div>\n'
        '    </div>\n'
        '    <p style="margin-top:12px">Plant mystery seeds in your plot, water them for <strong>5x faster growth</strong>, let underground roots scale up to <strong>x10,000 Luck</strong> (even offline), and dig from <strong>Topsoil</strong> down to the <strong>Diamond Core</strong> to chase <strong>Secret</strong> tier plants and weather mutations. Check the <a href="/pull-a-seed/beginner-guide/">Beginner Guide</a> for the exact HUD flow or open the <a href="/pull-a-seed/game-passes/">Game Pass Database</a> before spending Robux.</p>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section class="pas-section">\n'
        '    <h2>Latest Guide Updates</h2>\n'
        f'    <div class="pas-updates-list">{updates_html}</div>\n'
        '  </section>\n'
        f'{render_official_events_section(pages_data)}'
        f'  {faq_html}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/pull-a-seed/promo/underground-strata.webp",
        schemas=[web_app_schema, faq_schema],
    )


# ==================== PAGE 2: CODES (/pull-a-seed/codes/) ====================
def build_codes(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb([
        ("Pull a Seed", "/pull-a-seed/"),
        ("Codes", "/pull-a-seed/codes/"),
    ])

    shop_img = img_tag(
        "/assets/pull-a-seed/frames/hub-shop-ui.webp",
        "Pull a Seed main plaza showing top SEEDS, GARDEN and SELL tabs, Barlow stall, and the green Shop icon on the left side of the screen",
        loading="eager",
    )
    rewards_img = img_tag(
        "/assets/pull-a-seed/frames/daily-rewards-ui.webp",
        "Pull a Seed REWARDS menu showing all 7 Daily Rewards from $1K to Lucky Seed and the two-step Free Lucky Seed claim",
        loading="lazy",
    )

    if not st["live"]:
        status_banner = (
            f'<p><strong>Code system not live yet</strong> &middot; Checked {esc(st["status_date_long"])}</p>'
            '<p>No in-game code redemption panel is active at this timestamp. Use the 7-day Daily Rewards and Free Group Lucky Seed sections below for free boosts.</p>'
        )
        active_rows = '<tr><td colspan="4">Code redemption is not live yet for this date.</td></tr>'
    elif st["active_code_count"] > 0:
        review_note = ""
        if st["needs_review_count"] > 0:
            review_note = " &middot; Verification recheck recommended (past scheduled review date)"
        status_banner = (
            f'<p><strong>{st["active_code_count"]} active code{"s" if st["active_code_count"] != 1 else ""}</strong> '
            f'&middot; Checked {esc(st["status_date_long"])}{review_note}</p>'
        )
        rows = []
        for idx, c in enumerate(st["active"]):
            cid = f"pas-code-{idx}"
            rev_tag = ' <span class="pas-badge pas-badge-expired">Needs recheck</span>' if c.get("past_review") else ""
            rows.append(
                '<tr>'
                f'<td class="pas-td-code"><span id="{cid}" class="pas-code-pill">{esc(c["code"])}</span>{rev_tag}</td>'
                f'<td class="pas-td-reward"><strong>{esc(c["reward"])}</strong><br><span style="font-size:0.84rem;color:var(--muted)">{esc(c["status_note"])}</span></td>'
                f'<td class="pas-td-added">Added {esc(c["added"])}</td>'
                f'<td class="pas-td-copy"><button type="button" class="pas-btn-copy" data-copy-code="{esc(c["code"])}" data-copy-target="{cid}">Copy</button></td>'
                '</tr>'
            )
        active_rows = "".join(rows)
    else:
        status_banner = (
            f'<p><strong>0 active codes</strong> currently listed in the official Roblox description &middot; Checked {esc(st["status_date_long"])}</p>'
        )
        active_rows = f'<tr><td colspan="4">0 active codes are currently listed by the developer. Watch the {esc(st["milestone_target_fmt"])}-like milestone bar below for the next drop.</td></tr>'

    if st["expired"]:
        exp_rows = "".join(
            '<tr>'
            f'<td><span class="pas-code-pill">{esc(e["code"])}</span></td>'
            f'<td>{esc(e["reward"])}</td>'
            f'<td>{esc(e.get("expired_on", "—"))}</td>'
            f'<td>{esc(e.get("note", "Removed from official description"))}</td>'
            '</tr>'
            for e in st["expired"]
        )
    else:
        exp_rows = '<tr><td colspan="4">No expired codes recorded for this date.</td></tr>'

    daily_rows = "".join(
        '<tr>'
        f'<td><strong>Day {d["day"]}</strong></td>'
        f'<td><strong>{esc(d["display"])}</strong> ({esc(d["reward"])})</td>'
        f'<td>{esc(d["notes"])}</td>'
        '</tr>'
        for d in codes_data["daily_rewards"]
    )

    wrong_rows = "".join(
        '<tr>'
        f'<td><code>{esc(w["code"])}</code></td>'
        f'<td>{esc(w["game"])}</td>'
        '<td>Different Roblox experience; always fails in Pull a Seed</td>'
        '</tr>'
        for w in codes_data["wrong_game_codes"]
    )

    free_steps_li = "".join(f"<li>{esc(s)}</li>" for s in codes_data["free_group_reward"]["steps"])

    replay_note = ""
    if st["is_replay"]:
        replay_note = f' &middot; Snapshot date {esc(st["status_date_long"])} (catalog updated {esc(st["updated_long"])})'

    if not st["live"]:
        faq_active_a = "No in-game code redemption box is active at this timestamp. Claim the 7-day Daily Rewards and the Free Group Lucky Seed from the right-side REWARDS menu instead."
    elif st["active_code_count"] > 0:
        code_names = ", ".join(c["code"] for c in st["active"])
        faq_active_a = (
            f"The developer lists {st['active_code_count']} active code ({code_names}) as of {st['status_date_long']}, granting {st['active'][0]['reward']}. "
            "Enter it in uppercase inside the community-reported Shop Codes menu (in-game HUD captures confirm the green Shop cart sits above Index)."
        )
    else:
        faq_active_a = (
            f"There are 0 active codes listed as of {st['status_date_long']}. "
            f"The next milestone code unlocks at {st['milestone_target']:,} likes on the official Roblox page."
        )

    faqs = [
        ("What is the newest developer-listed Pull a Seed code?", faq_active_a),
        (
            "When does the next Pull a Seed code release?",
            f"The official Roblox description states '{st['milestone_label']}'. As of {st['milestone_snapshot_long']}, Pull a Seed has {st['milestone_current']:,} likes ({st['milestone_pct']}% of the goal), leaving {st['milestone_remaining']:,} likes until the next milestone code.",
        ),
        (
            "Why did codes like FROSTY, STARFALL, or HARVEST fail?",
            "Those codes belong to a separate Roblox game called Throw a Seed by Fish Time Studios. Pull a Seed is developed by Grows Underground (Place ID 102393510184784) and only accepts its own milestone codes.",
        ),
        (
            "How do I claim the Free Lucky Seed without using a code?",
            "Click the Day 1/7 gift icon on the right side of the screen to open REWARDS, like and favorite the game on Roblox, join the Grows Underground community group, and press CLAIM under Free Lucky Seed.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    if not st["live"]:
        lead_text = (
            f"Track the Pull a Seed Roblox code release status, {st['milestone_target_fmt']}-like milestone countdown, "
            "all 7 Daily Rewards, and the free Grows Underground group Lucky Seed."
        )
        redeem_section = (
            '  <section id="how-to-redeem" class="pas-section">\n'
            '    <h2>Where Codes Will Appear Once Redemption Opens</h2>\n'
            '    <p>No in-game code redemption panel is active at this timestamp. When developer codes open, check inside the <strong>green Shop cart icon</strong> on the left HUD (above the blue Index book icon) after launching '
            f'<a href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Pull a Seed on Roblox</a> (Place ID <code>102393510184784</code>).</p>\n'
            f'    <figure class="pas-figure">{shop_img}<figcaption>The green Shop cart button sits on the left HUD bar above the blue Index icon, next to Barlow\'s SELL stall and the SEEDS shop.</figcaption></figure>\n'
            '  </section>\n'
        )
    elif st["active_code_count"] > 0:
        lead_text = (
            f"Copy the latest developer-listed Pull a Seed Roblox code, track the {st['milestone_target_fmt']}-like milestone countdown, "
            "and claim all 7 Daily Rewards plus the free Grows Underground group Lucky Seed."
        )
        redeem_section = (
            '  <section id="how-to-redeem" class="pas-section">\n'
            '    <h2>How to Redeem Codes in Pull a Seed</h2>\n'
            '    <p><strong>Menu location (Community-Reported):</strong> In-game HUD captures confirm the green <strong>Shop</strong> cart sits directly above the blue Index book icon (with no separate Twitter bird button). Look for the Codes input inside that Shop window; sub-tab layout can shift with updates.</p>\n'
            '    <ol class="pas-steps">\n'
            f'      <li>Launch <a href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Pull a Seed on Roblox</a> (verified Place ID <code>102393510184784</code> by Grows Underground).</li>\n'
            '      <li>Click or tap the <strong>green Shop cart icon</strong> on the left side of the screen (directly above the blue Index book icon).</li>\n'
            '      <li>Open or scroll to the <strong>Codes</strong> input area inside the Shop menu (community-reported path).</li>\n'
            '      <li>Paste the developer-listed uppercase code (no trailing spaces) and press <strong>Redeem</strong>.</li>\n'
            '    </ol>\n'
            f'    <figure class="pas-figure">{shop_img}<figcaption>The green Shop cart button sits on the left HUD bar above the blue Index icon, next to Barlow\'s SELL stall and the SEEDS shop.</figcaption></figure>\n'
            '  </section>\n'
        )
    else:
        lead_text = (
            f"Track the {st['milestone_target_fmt']}-like Pull a Seed Roblox code milestone, review archived codes, "
            "and claim all 7 Daily Rewards plus the free Grows Underground group Lucky Seed while 0 codes are active."
        )
        redeem_section = (
            '  <section id="how-to-redeem" class="pas-section">\n'
            '    <h2>How to Redeem Codes in Pull a Seed</h2>\n'
            '    <p><strong>Menu location (Community-Reported):</strong> In-game HUD captures confirm the green <strong>Shop</strong> cart sits above the blue Index book icon; look for the Codes input inside Shop once new milestone codes go live.</p>\n'
            '    <ol class="pas-steps">\n'
            f'      <li>Launch <a href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Pull a Seed on Roblox</a> (verified Place ID <code>102393510184784</code> by Grows Underground).</li>\n'
            '      <li>Click or tap the <strong>green Shop cart icon</strong> on the left side of the screen (above the blue Index book icon).</li>\n'
            '      <li>Open the <strong>Codes</strong> input area inside Shop (community-reported path) whenever the developer posts a new milestone code.</li>\n'
            '      <li>Enter the new uppercase code without extra spaces and press <strong>Redeem</strong>.</li>\n'
            '    </ol>\n'
            f'    <figure class="pas-figure">{shop_img}<figcaption>The green Shop cart button sits on the left HUD bar above the blue Index icon, next to Barlow\'s SELL stall and the SEEDS shop.</figcaption></figure>\n'
            '  </section>\n'
        )

    main_html = (
        '<div class="pas-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="pas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="pas-byline">Heartopia.Life &middot; Updated {esc(st["status_date_long"])}{replay_note}</p>\n'
        f'    <p class="pas-lead">{esc(lead_text)}</p>\n'
        '  </div>\n'
        '  <div class="pas-answer-box">\n'
        f'    {status_banner}\n'
        '    <div class="pas-table-wrap" style="margin:10px 0 0">\n'
        '      <table class="pas-table pas-codes-table">\n'
        '        <thead><tr><th>Code</th><th>Reward &amp; Status</th><th>Added</th><th>Copy</th></tr></thead>\n'
        f'        <tbody>{active_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <div class="pas-milestone">\n'
        '      <div class="pas-milestone-head">'
        f'        <span>Next Code Milestone: {esc(st["milestone_label"])}</span>'
        f'        <span>{st["milestone_current"]:,} / {st["milestone_target"]:,} likes ({st["milestone_pct"]}%{esc(st["milestone_is_replay_note"])})</span>'
        '      </div>\n'
        f'      <div class="pas-bar-track" role="progressbar" aria-valuenow="{st["milestone_pct"]}" aria-valuemin="0" aria-valuemax="100"><div class="pas-bar-fill" style="width:{st["milestone_pct"]}%"></div></div>\n'
        f'      <p style="margin:8px 0 0;font-size:0.86rem;color:var(--muted)">{st["milestone_remaining"]:,} likes remaining to unlock the next developer milestone code ({st["like_ratio_pct"]}% approval ratio on Roblox{esc(st["milestone_is_replay_note"])}).</p>\n'
        f'      {render_events_inline_note(pages_data)}\n'
        '    </div>\n'
        '  </div>\n'
        '  <nav class="pas-toc" aria-label="Page sections">'
        '    <a href="#how-to-redeem">How to Redeem</a>'
        '    <a href="#daily-rewards">7-Day Daily Rewards</a>'
        '    <a href="#free-lucky-seed">Free Group Lucky Seed</a>'
        '    <a href="#expired-codes">Expired &amp; Wrong-Game Codes</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        f'{redeem_section}'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="daily-rewards" class="pas-section">\n'
        f'    <h2>All {st["daily_count"]} Daily Login Rewards (No Codes Needed)</h2>\n'
        '    <p>Tap the <strong>Day 1/7 gift icon</strong> on the right side of the screen (above the Quest icon) once per day to claim cash, instant growth timers, 3 Lucky Pulls, and a Day 7 Lucky Seed:</p>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Day</th><th>Reward</th><th>Best Way to Spend It</th></tr></thead>\n'
        f'        <tbody>{daily_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <figure class="pas-figure">{rewards_img}<figcaption>Open the right-side REWARDS panel to track all 7 daily milestones and claim the permanent Free Lucky Seed below them.</figcaption></figure>\n'
        '  </section>\n'
        '  <section id="free-lucky-seed" class="pas-section">\n'
        '    <h2>How to Claim the Free Group Lucky Seed</h2>\n'
        '    <p>Below the 7-day strip inside the same <strong>REWARDS</strong> menu sits a permanent one-time <strong>Free Lucky Seed</strong> checklist. Complete both requirements to unlock the <strong>CLAIM</strong> button:</p>\n'
        f'    <ol class="pas-steps">{free_steps_li}</ol>\n'
        f'    <p>Official community link: <a href="{esc(pages_data["group_url"])}" rel="noopener noreferrer" target="_blank">Grows Underground Roblox Group</a>. Save your Lucky Seed until you understand <a href="/pull-a-seed/beginner-guide/#weather-mutations">weather mutation timing</a> so you can pull it during Sunflare or Ember Shower.</p>\n'
        '  </section>\n'
        '  <section id="expired-codes" class="pas-section">\n'
        '    <h2>Expired Codes &amp; Common Wrong-Game Trap</h2>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Expired Code</th><th>Original Reward</th><th>Removed Date</th><th>Developer Note</th></tr></thead>\n'
        f'        <tbody>{exp_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <h3>Do Not Mix Up Pull a Seed with Throw a Seed</h3>\n'
        '    <p>Many search results accidentally list codes from <strong>Throw a Seed</strong> (a separate distance-throwing Roblox game). The codes below will always reject in Pull a Seed:</p>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Rejected Code</th><th>Actual Game</th><th>Result in Pull a Seed</th></tr></thead>\n'
        f'        <tbody>{wrong_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        f'  {faq_html}\n'
        f'  {render_related("codes", pages_data, st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/pull-a-seed/frames/daily-rewards-ui.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== PAGE 3: BEGINNER GUIDE (/pull-a-seed/beginner-guide/) ====================
def build_beginner(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb([
        ("Pull a Seed", "/pull-a-seed/"),
        ("Beginner Guide", "/pull-a-seed/beginner-guide/"),
    ])

    garden_img = img_tag(
        "/assets/pull-a-seed/frames/garden-plot-loop.webp",
        "Pull a Seed garden plot showing tilled planting spots, a growing multicolor plant, and top SEEDS, GARDEN and SELL tabs",
        loading="eager",
    )
    pull_img = img_tag(
        "/assets/pull-a-seed/frames/pull-luck-mechanic.webp",
        "Pull a Seed active pull showing x22 Luck above a purple plant, the 3-dot PULL wheel, and the red CANCEL button",
        loading="lazy",
    )
    weather_img = img_tag(
        "/assets/pull-a-seed/frames/ember-shower-weather.webp",
        "Pull a Seed Ember Shower weather event showing orange fire sky, Pull now Scorched chance timer, and a Topsoil +12 Luck tooltip",
        loading="lazy",
    )
    reveal_img = img_tag(
        "/assets/pull-a-seed/frames/pull-reveal-odds.webp",
        "Pull a Seed plant reveal screen showing 1 in 6 rarity odds and Tap to Skip prompt",
        loading="lazy",
    )

    weather_rows = "".join(
        '<tr>'
        f'<td><strong>{esc(w["name"])}</strong></td>'
        f'<td><strong>{esc(w["mutation"])}</strong></td>'
        f'<td><code>{esc(w["hud_prompt"])}</code></td>'
        f'<td>{esc(w["strategy"])}</td>'
        '</tr>'
        for w in pages_data["weather_events"]
    )

    faqs = [
        (
            "How high can seed luck stack in Pull a Seed?",
            "Leaving a planted seed underground builds its pull luck continuously up to x10,000 Luck. Completing your plant Index adds a permanent +10% luck bonus on top.",
        ),
        (
            "Should I keep or sell my first rare plants?",
            "Keep your highest passive-income plants placed in your garden to generate steady cash per second, and sell lower-earning duplicates at Barlow's SELL stand to fund better mystery seeds and deeper soil layers.",
        ),
        (
            "Does watering help while I am offline?",
            "Manual watering speeds growth by 5x only while you actively water. To keep watered speed running while offline, you need Sprinkler (R$449, 5x), Gold Sprinkler (R$699, 15x), or Diamond Sprinkler (R$1,299, 35x), though unwatered seeds still grow and gain luck offline at 1x speed.",
        ),
        (
            "How many soil layers and rarities are in Pull a Seed?",
            "The game features 12 soil layers running from Topsoil down to the Diamond Core, with each deeper layer unlocking its own plants across 7 rarity tiers from Common up to Secret.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    main_html = (
        '<div class="pas-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="pas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="pas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])} &middot; 12 Soil Layers &amp; Weather Mutations</p>\n'
        '    <p class="pas-lead">Master the opening 30 minutes of Pull a Seed: navigate SEEDS, GARDEN, and Barlow\'s SELL stall, time pulls around x10,000 Luck and weather mutations, and unlock deeper soil layers without wasting cash.</p>\n'
        '  </div>\n'
        '  <div class="pas-answer-box">\n'
        '    <span class="pas-kicker">First 30 Minutes Action Plan</span>\n'
        '    <ol class="pas-steps">\n'
        '      <li>Open the right-side <strong>REWARDS</strong> icon first to grab Day 1 (<strong>$1K cash</strong>) and claim the free <strong>Grows Underground group Lucky Seed</strong>; also check the <a href="/pull-a-seed/codes/">active code table</a>.</li>\n'
        '      <li>Use the top <strong>SEEDS</strong> teleport button to buy starter mystery seeds and fill all empty spots in your <strong>GARDEN</strong> plot immediately so every slot builds luck in parallel.</li>\n'
        '      <li>Water fresh seeds continuously during active play for <strong>5x faster growth</strong>, and help nearby players whenever the server cooperative watering <strong>QUEST</strong> appears.</li>\n'
        '      <li>When you tap <strong>PULL</strong> (3-step pull wheel), check the accumulated <strong>Luck multiplier</strong> first; pull low-tier starter seeds early for cash flow, then let higher-tier seeds cook longer for rarer rolls.</li>\n'
        '      <li>Keep your highest cash-per-second plants displayed in your garden and sell excess pulls at <strong>Barlow\'s SELL</strong> stand to unlock deeper soil layers past <strong>Topsoil</strong>.</li>\n'
        '      <li>Watch the bottom-right weather timer and hold mature roots for active mutation windows such as <strong>Sunflare (Sunkissed)</strong> or <strong>Ember Shower (Scorched)</strong>.</li>\n'
        '    </ol>\n'
        '  </div>\n'
        '  <nav class="pas-toc" aria-label="Page sections">'
        '    <a href="#core-loop">HUD &amp; Core Loop</a>'
        '    <a href="#soil-rarities">12 Soil Layers &amp; 7 Rarities</a>'
        '    <a href="#weather-mutations">Weather Events &amp; Mutations</a>'
        '    <a href="#mistakes">Common Mistakes</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="core-loop" class="pas-section">\n'
        '    <h2>HUD Navigation &amp; The Core Pull Loop</h2>\n'
        '    <p>Every action loops through three top-bar teleports: <strong>SEEDS</strong> (buy mystery seeds), <strong>GARDEN</strong> (your fenced planting plot), and <strong>SELL</strong> (NPC <strong>Barlow\'s</strong> stand where you liquidate plants for cash). On the left HUD, the green cart opens <strong>Shop</strong> (passes and codes) and the blue book opens your <strong>Index</strong>.</p>\n'
        f'    <figure class="pas-figure">{garden_img}<figcaption>Keep multiple planting spots filled in your garden plot so several roots accumulate luck in parallel while you water or play offline.</figcaption></figure>\n'
        '    <p>Pressing <strong>PULL</strong> starts a 3-dot tug sequence displaying your live Luck multiplier (scaling up to <strong>x10,000 Luck</strong>). You can hit the red <strong>CANCEL</strong> button before finishing if you accidentally triggered a pull too early. After the third tug, the game plays an odds reveal (for example <code>1 in 6</code>) with a <strong>TAP TO SKIP</strong> prompt.</p>\n'
        f'    <figure class="pas-figure">{pull_img}<figcaption>The 3-dot PULL sequence displays your live Luck multiplier (x22 Luck here) and a red CANCEL safety button if you decide to hold off.</figcaption></figure>\n'
        f'    <figure class="pas-figure">{reveal_img}<figcaption>Completed pulls display exact 1-in-N odds before placing the harvested plant into your inventory or garden.</figcaption></figure>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="soil-rarities" class="pas-section">\n'
        '    <h2>12 Soil Layers, 7 Rarities &amp; Permanent +10% Index Luck</h2>\n'
        '    <div class="pas-cards-2">\n'
        '      <article class="pas-card">\n'
        '        <h3>12 Soil Layers (Topsoil &rarr; Diamond Core)</h3>\n'
        '        <p>Every player starts in <strong>Topsoil</strong> (Layer 1) and digs progressively deeper through 12 distinct underground layers all the way to the <strong>Diamond Core</strong> (Layer 12). Each deeper layer introduces its own exclusive plant pool and stronger base cash payouts.</p>\n'
        '      </article>\n'
        '      <article class="pas-card">\n'
        '        <h3>7 Rarities &amp; Index Bonus</h3>\n'
        '        <p>Plants span <strong>7 rarity tiers</strong> from <strong>Common</strong> up to <strong>Secret</strong>. Every unique discovery logs automatically in your blue left-side <strong>Index</strong> book, and filling the Index grants a permanent <strong>+10% luck forever</strong> across all future pulls.</p>\n'
        '      </article>\n'
        '    </div>\n'
        '    <p><strong>Keep vs. Sell rule of thumb:</strong> Never leave empty display slots in your garden when logging off. Keep your highest passive-earning pulls planted for cash generation, and sell duplicates or weaker Topsoil rolls to Barlow whenever that cash unlocks a better seed tier or your next soil layer. Because servers hold up to 6 players, inviting friends also builds your bottom-left <strong>Friend Boost</strong> percentage.</p>\n'
        '  </section>\n'
        '  <section id="weather-mutations" class="pas-section">\n'
        '    <h2>Weather Events &amp; Value-Multiplying Mutations</h2>\n'
        '    <p>Check the countdown in the bottom-right corner before harvesting a high-luck seed. During <strong>Clear skies</strong>, the timer counts down to the next dynamic weather event. Pulling mature seeds while an event is active gives your harvest a chance to roll that weather\'s mutation and multiply its sell and passive value:</p>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Weather Event</th><th>Mutation Rolled</th><th>In-Game HUD Prompt</th><th>Recommended Action</th></tr></thead>\n'
        f'        <tbody>{weather_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <figure class="pas-figure">{weather_img}<figcaption>Ember Shower lights up the sky and shows "Pull now: Scorched chance" in the bottom-right timer while hovering a seed displays its soil layer and current Luck bonus.</figcaption></figure>\n'
        f'    {render_events_inline_note(pages_data)}\n'
        '  </section>\n'
        '  <section id="mistakes" class="pas-section">\n'
        '    <h2>Five Beginner Mistakes to Avoid</h2>\n'
        '    <ol class="pas-steps">\n'
        '      <li><strong>Pulling every seed at x1–x3 Luck:</strong> Quick flips help during your first 5 minutes, but letting at least half your plot soak offline builds dramatically higher luck multipliers for rarer Index entries.</li>\n'
        '      <li><strong>Spending Robux on single Double This Pull popups:</strong> Paying Robux per pull adds up quickly; if you spend at all, compare permanent upgrades in the <a href="/pull-a-seed/game-passes/">Game Passes &amp; Budget Planner</a> first (starting with Green Thumb at R$99 or Lucky Gloves at R$349).</li>\n'
        '      <li><strong>Ignoring the Clear skies countdown:</strong> Pulling a long-grown seed 20 seconds before Sunflare or Ember Shower starts forfeits a free mutation roll.</li>\n'
        '      <li><strong>Skipping the server watering Quest:</strong> Cooperative quests (such as watering each other\'s plots for 240 seconds) speed up growth for free while filling shared milestones.</li>\n'
        '      <li><strong>Logging off with empty garden tiles:</strong> Seeds grow and accumulate luck offline for free, so always replant every empty tile before closing Roblox.</li>\n'
        '    </ol>\n'
        '  </section>\n'
        f'  {faq_html}\n'
        f'  {render_related("beginner-guide", pages_data, st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/pull-a-seed/frames/ember-shower-weather.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== PAGE 4: GAME PASSES DATABASE (/pull-a-seed/game-passes/) ====================
def build_game_passes(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb([
        ("Pull a Seed", "/pull-a-seed/"),
        ("Game Passes", "/pull-a-seed/game-passes/"),
    ])

    tier_rank = {"S": 1, "A": 2, "B": 3}
    pass_rows = []
    planner_checks = []
    bucket_rows = []
    sprinkler_rows = []

    for p in pages_data["game_passes"]:
        icon_html = img_tag(p["icon"], "", loading="eager", cls="pas-item-icon")
        b_mult = int(p.get("bucket_mult", 0))
        s_mult = int(p.get("afk_mult", 0)) if p.get("is_sprinkler") else 0
        eff_note = ""
        if b_mult > 0:
            per_r = b_mult / p["price"]
            eff_note = f"{per_r:.3f}x speed per R$"
            bucket_rows.append(
                '<tr>'
                f'<td><div class="pas-item-cell">{icon_html}<strong>{esc(p["name"])}</strong></div></td>'
                f'<td><strong>R${p["price"]:,}</strong></td>'
                f'<td><strong>{b_mult}x</strong> ({b_mult // 5}x faster than free 5x)</td>'
                f'<td><strong>{per_r:.3f}x / R$</strong></td>'
                f'<td>{esc(p["verdict"])}</td>'
                '</tr>'
            )
        elif s_mult > 0:
            per_r = s_mult / p["price"]
            eff_note = f"{per_r:.4f}x AFK speed per R$"
            sprinkler_rows.append(
                '<tr>'
                f'<td><div class="pas-item-cell">{icon_html}<strong>{esc(p["name"])}</strong></div></td>'
                f'<td><strong>R${p["price"]:,}</strong></td>'
                f'<td><strong>{s_mult}x</strong> ({s_mult}x faster than 1x offline)</td>'
                f'<td><strong>{per_r:.4f}x / R$</strong></td>'
                f'<td>{esc(p["verdict"])}</td>'
                '</tr>'
            )
        pass_rows.append(
            f'<tr id="pass-{esc(p["id"])}" data-pass-row data-price="{p["price"]}" '
            f'data-category="{esc(p["category"])}" data-tier-rank="{tier_rank.get(p["tier"], 9)}" data-name="{esc(p["name"])}">'
            f'<td><div class="pas-item-cell">{icon_html}<strong>{esc(p["name"])}</strong></div></td>'
            f'<td><strong>R${p["price"]:,}</strong></td>'
            f'<td>{esc(p["category"])}</td>'
            f'<td><span class="pas-badge pas-tier-{esc(p["tier"])}">{esc(p["tier"])}-Tier</span></td>'
            f'<td>{esc(p["official_effect"])}{(" (" + esc(eff_note) + ")") if eff_note else ""}</td>'
            f'<td>{esc(p["playstyle"])}</td>'
            '</tr>'
        )
        planner_checks.append(
            '<label class="pas-pass-toggle">'
            f'<input type="checkbox" data-pass-id="{esc(p["id"])}" data-name="{esc(p["name"])}" '
            f'data-price="{p["price"]}" data-bucket-mult="{b_mult}" data-sprinkler-mult="{s_mult}">'
            '<span class="pas-pass-toggle-text">'
            f'<strong>{esc(p["name"])}</strong>'
            f'<span>R${p["price"]:,} &middot; {esc(p["category"])}</span>'
            '</span></label>'
        )

    categories = sorted({p["category"] for p in pages_data["game_passes"]})
    cat_options = '<option value="all">All Categories</option>' + "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in categories
    )

    faqs = [
        (
            "How much do all Pull a Seed game passes cost together?",
            f"All {st['pass_count']} official game passes total {st['total_robux_fmt']}, ranging from {st['cheapest_pass_name']} ({st['cheapest_pass_price']}) to {st['most_expensive_name']} ({st['most_expensive_price']}). However, you never need all three buckets or all three sprinklers at once—picking only one top tier in each line saves R$1,796.",
        ),
        (
            "Should I buy Sprinkler, Gold Sprinkler, or a Water Bucket first?",
            "Buy Gold Sprinkler (R$699, 15x) or Diamond Sprinkler (R$1,299, 35x) if you rely on offline AFK growth, since both deliver far higher offline speed per Robux than base Sprinkler (R$449, 5x). Buy Gold Bucket (R$199, 40x) or Rainbow Bucket (R$629, 100x) first if you actively water plants on screen.",
        ),
        (
            "Why is Gold Bucket rated higher value per Robux than Diamond Bucket?",
            "Gold Bucket delivers 40x active watering for R$199 (0.201x speed per Robux), while Diamond Bucket delivers 70x for R$449 (0.156x per Robux). Most active players get better efficiency either stopping at Gold Bucket or jumping directly to Rainbow Bucket (100x for R$629, 0.159x per Robux).",
        ),
        (
            "How does Green Thumb combine with Sprinkler and Buckets?",
            "The official Roblox Store text confirms Green Thumb (R$99) adds +25% root growth speed on its own. Our planner models that +25% multiplicatively with Sprinkler or your equipped bucket (for example 6.25x AFK or 50x with Gold Bucket), though exact in-game stacking can be adjusted by developer balance patches.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    web_app_schema = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Pull a Seed Game Pass Budget & Speed Planner",
        "url": SITE + "/pull-a-seed/game-passes/",
        "applicationCategory": "GameApplication",
        "operatingSystem": "Any",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

    main_html = (
        '<div class="pas-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="pas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="pas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])} &middot; Official Roblox Store Prices ({st["pass_count"]} Passes)</p>\n'
        f'    <p class="pas-lead">All {st["pass_count"]} official Pull a Seed passes cost {st["total_robux_fmt"]} combined (updated Jan 2, 2027 with <strong>Gold Sprinkler</strong> and <strong>Diamond Sprinkler</strong>), but buying smart saves up to R$1,796: start with <strong>Green Thumb (R$99)</strong>, pick one Sprinkler tier (5x / 15x / 35x AFK) or <strong>Gold Bucket (R$199)</strong> for active speed, and avoid stacking lower tiers.</p>\n'
        '  </div>\n'
        '  <div class="pas-filter-bar" role="region" aria-label="Filter game passes">\n'
        '    <div class="pas-filter-field">\n'
        '      <label for="pas-pass-search">Search pass or effect</label>\n'
        '      <input id="pas-pass-search" type="search" placeholder="e.g. Sprinkler, luck, 40x, cash">\n'
        '    </div>\n'
        '    <div class="pas-filter-field">\n'
        '      <label for="pas-pass-category">Category</label>\n'
        f'      <select id="pas-pass-category">{cat_options}</select>\n'
        '    </div>\n'
        '    <div class="pas-filter-field">\n'
        '      <label for="pas-pass-sort">Sort by</label>\n'
        '      <select id="pas-pass-sort">'
        '        <option value="price-asc" selected>Price: Low to High</option>'
        '        <option value="price-desc">Price: High to Low</option>'
        '        <option value="tier-asc">Value Tier (S &rarr; B)</option>'
        '      </select>\n'
        '    </div>\n'
        '  </div>\n'
        f'  <p id="pas-pass-count" class="pas-status-line" aria-live="polite">Showing {st["pass_count"]} of {st["pass_count"]} official game passes</p>\n'
        '  <div class="pas-table-wrap">\n'
        '    <table id="pas-passes-table" class="pas-table">\n'
        '      <thead><tr><th>Game Pass</th><th>Price</th><th>Category</th><th>Value Tier</th><th>Official In-Game Effect</th><th>Best For</th></tr></thead>\n'
        '      <tbody>\n'
        f'        {"".join(pass_rows)}\n'
        '        <tr id="pas-pass-empty" hidden><td colspan="6">No game passes match that filter. Clear the search box or switch Category back to All Categories.</td></tr>\n'
        '      </tbody>\n'
        '    </table>\n'
        '  </div>\n'
        '  <nav class="pas-toc" aria-label="Page sections">'
        '    <a href="#pass-planner">Interactive Budget Planner</a>'
        '    <a href="#sprinkler-math">Sprinkler AFK Math</a>'
        '    <a href="#bucket-math">Bucket Efficiency Math</a>'
        '    <a href="#budget-tiers">Best Order by Budget</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="pass-planner" class="pas-section">\n'
        '    <h2>Interactive Robux Budget &amp; Growth Speed Planner</h2>\n'
        '    <div id="pas-planner-widget" class="pas-planner-box">\n'
        '      <p style="margin-top:0">Toggle the passes you are considering below. Individual pass rates come from the official Roblox Store descriptions; combined speeds (such as 6.25x or 50x) and single-active-bucket comparisons use a multiplicative planner model and alert you if multiple buckets are selected.</p>\n'
        '      <div class="pas-filter-bar" style="margin:10px 0 12px">\n'
        '        <div class="pas-filter-field">\n'
        '          <label for="pas-planner-minutes">Base unwatered seed time (minutes, 1–10080)</label>\n'
        '          <input id="pas-planner-minutes" type="number" min="1" max="10080" value="60">\n'
        '        </div>\n'
        '        <div style="display:flex;align-items:end">\n'
        '          <button id="pas-planner-clear" type="button" class="pas-btn pas-btn-secondary">Reset Selection</button>\n'
        '        </div>\n'
        '      </div>\n'
        f'      <div class="pas-planner-grid">{"".join(planner_checks)}</div>\n'
        '      <div class="pas-planner-out">\n'
        '        <div class="pas-stat-card"><span>Selected Robux Total</span><strong id="pas-out-robux">R$0</strong></div>\n'
        '        <div class="pas-stat-card"><span>Active Watering Rate</span><strong id="pas-out-active">5x (12m)</strong></div>\n'
        '        <div class="pas-stat-card"><span>Offline / AFK Rate</span><strong id="pas-out-afk">1x (1h)</strong></div>\n'
        '      </div>\n'
        '      <div id="pas-out-warn" class="pas-warn-box" role="status" aria-live="polite" hidden></div>\n'
        '    </div>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="sprinkler-math" class="pas-section">\n'
        '    <h2>Sprinkler Comparison: Offline Growth per Robux (New Jan 2, 2027)</h2>\n'
        '    <p>Grows Underground expanded the Automation line on January 2, 2027 with <strong>Gold Sprinkler (15x)</strong> and <strong>Diamond Sprinkler (35x)</strong>. Both new tiers deliver roughly double to 2.4x the offline growth per Robux compared to the base Sprinkler, so buy directly at the tier that matches your budget:</p>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Sprinkler Pass</th><th>Price</th><th>Offline Speed</th><th>AFK Speed / R$</th><th>Verdict</th></tr></thead>\n'
        f'        <tbody>{"".join(sprinkler_rows)}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section id="bucket-math" class="pas-section">\n'
        '    <h2>Water Bucket Comparison: Speed per Robux</h2>\n'
        '    <p>Free manual watering gives <strong>5x</strong> growth speed, while each paid bucket lists its own watering rate (40x, 70x, or 100x). Because you water with one equipped bucket at a time in our planner model, compare exact speed-per-Robux (<code>Bucket Multiplier / Robux Price</code>) before purchasing:</p>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Bucket Pass</th><th>Price</th><th>Active Speed</th><th>Speed / R$</th><th>Verdict</th></tr></thead>\n'
        f'        <tbody>{"".join(bucket_rows)}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section id="budget-tiers" class="pas-section">\n'
        '    <h2>Recommended Buy Order by Robux Budget</h2>\n'
        '    <div class="pas-table-wrap">\n'
        '      <table class="pas-table">\n'
        '        <thead><tr><th>Budget Tier</th><th>Recommended Passes</th><th>Total Cost</th><th>Why This Combination Works</th></tr></thead>\n'
        '        <tbody>\n'
        '          <tr><td><strong>Free-to-Play</strong></td><td>No passes needed</td><td>R$0</td><td>Claim <a href="/pull-a-seed/codes/">active codes</a>, 7-day rewards, and the free group Lucky Seed; rely on offline growth plus active 5x watering during <a href="/pull-a-seed/beginner-guide/#weather-mutations">weather events</a>.</td></tr>\n'
        '          <tr><td><strong>Starter (Under R$350)</strong></td><td>Green Thumb + Gold Bucket</td><td>R$298</td><td>Combines permanent +25% root growth with the highest-efficiency active watering bucket (modeled at 50x combined active speed).</td></tr>\n'
        '          <tr><td><strong>Best Mid-Tier AFK</strong></td><td>Green Thumb + Gold Sprinkler</td><td>R$798</td><td>Pairs 15x offline Gold Sprinkler watering with +25% root growth (modeled at 18.75x AFK speed)—skips base Sprinkler to save R$449.</td></tr>\n'
        '          <tr><td><strong>Endgame Hunter</strong></td><td>Green Thumb + Gold Sprinkler + Lucky Gloves</td><td>R$1,147</td><td>Pairs 24/7 15x watered growth with permanent 2x luck on every pull for deeper soil layers and Secret hunts.</td></tr>\n'
        '          <tr><td><strong>Complete Store (No Dupes)</strong></td><td>All utility passes + Rainbow Bucket + Diamond Sprinkler</td><td>R$3,424</td><td>Saves R$1,796 versus buying all 10 passes (R$5,220) by skipping lower buckets (R$648) and lower sprinklers (R$1,148).</td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <p>All {st["pass_count"]} passes are sold directly through the official <a href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Pull a Seed Roblox Store page</a> (prices verified {esc(st["updated_long"])}).</p>\n'
        '  </section>\n'
        f'  {faq_html}\n'
        f'  {render_related("game-passes", pages_data, st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/pull-a-seed/promo/underground-strata.webp",
        schemas=[crumb_schema, web_app_schema, faq_schema],
    )


# ==================== TRUST PAGES (ZERO ADS) ====================
def build_about(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    main_html = (
        '<div class="pas-wrap pas-prose">\n'
        '  <div class="pas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="pas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])}</p>\n'
        '    <p class="pas-lead">Independent player documentation for the Roblox simulation game Pull a Seed, developed by Grows Underground.</p>\n'
        '  </div>\n'
        '  <section class="pas-section">\n'
        '    <h2>Unofficial Fan Resource Statement</h2>\n'
        '    <p>Heartopia.Life is an independent gaming guide website and is not affiliated with, endorsed by, or sponsored by Grows Underground or Roblox Corporation. All game titles, icons, and in-game mechanics belong to their respective owners.</p>\n'
        '    <h2>How We Verify Pull a Seed Data</h2>\n'
        f'    <p>This section tracks official Roblox experience metadata for Place ID <code>102393510184784</code> (Universe <code>10780753471</code>), all {st["pass_count"]} official Game Passes ({st["total_robux_fmt"]} combined store pricing), developer-listed redemption codes and like milestones, and direct English in-game HUD captures for Daily Rewards, Barlow\'s Sell stall, and weather events (Sunflare and Ember Shower).</p>\n'
        '    <p>Unpublished details (such as full names for unrevealed middle soil layers or exact drop-rate tables) are never invented; pages state verified boundaries clearly and expand only as confirmed data becomes available.</p>\n'
        '    <h2>Section Coverage &amp; Corrections</h2>\n'
        '    <p>Explore the <a href="/pull-a-seed/">Pull a Seed Guide Hub</a>, <a href="/pull-a-seed/codes/">Active Codes &amp; 7-Day Rewards</a>, <a href="/pull-a-seed/beginner-guide/">Beginner &amp; Weather Guide</a>, and <a href="/pull-a-seed/game-passes/">Game Passes &amp; Budget Planner</a>. Spot a newly dropped milestone code or game update? Reach us on the <a href="/pull-a-seed/contact/">Contact page</a>.</p>\n'
        '  </section>\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/pull-a-seed/promo/underground-strata.webp",
        schemas=[],
    )


def build_contact(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    email = pages_data["contact_email"]
    main_html = (
        '<div class="pas-wrap pas-prose">\n'
        '  <div class="pas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="pas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])}</p>\n'
        '    <p class="pas-lead">Send Pull a Seed milestone code updates, newly confirmed weather mutations, soil layer names, or price adjustments directly to the Heartopia.Life editors.</p>\n'
        '  </div>\n'
        '  <section class="pas-section">\n'
        '    <h2>Editorial Contact</h2>\n'
        f'    <p>Email <a href="mailto:{esc(email)}">{esc(email)}</a> with <strong>Pull a Seed</strong> in the subject line.</p>\n'
        '    <h2>Details That Help Us Update Faster</h2>\n'
        '    <ul>\n'
        '      <li><strong>New or expired codes:</strong> Exact uppercase code string, in-game reward message, and date seen in the official description.</li>\n'
        '      <li><strong>Weather events &amp; mutations:</strong> Exact bottom-right weather name, mutation label, and any observed sell multiplier.</li>\n'
        '      <li><strong>Soil layers &amp; plant Index:</strong> Exact layer name, unlock cost, and rarity tier shown in the in-game Index menu.</li>\n'
        '    </ul>\n'
        '    <p>Review site-wide data handling in the <a href="/privacy/#pull-a-seed">Heartopia.Life Privacy Policy</a>, or return to the <a href="/pull-a-seed/">Pull a Seed Guide Hub</a>.</p>\n'
        '  </section>\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/pull-a-seed/promo/underground-strata.webp",
        schemas=[],
    )


BUILDERS = {
    "": build_hub,
    "codes": build_codes,
    "beginner-guide": build_beginner,
    "game-passes": build_game_passes,
    "about": build_about,
    "contact": build_contact,
}


def render_all_in_memory(pages_data: dict, codes_data: dict, as_of_dt: datetime) -> dict[str, str]:
    st = compute_stats(pages_data, codes_data, as_of_dt)
    out: dict[str, str] = {}
    for page in pages_data["pages"]:
        slug = page["slug"]
        out[slug] = BUILDERS[slug](page, pages_data, codes_data, st)
    return out


def run_self_test() -> None:
    # 1. Baseline stats & single source of truth checks
    as_of_updated = default_as_of_updated(CODES_DATA)
    st = compute_stats(PAGES_DATA, CODES_DATA, as_of_updated)
    expected_code = CODES_DATA["codes"][0]["code"]
    if st["pass_count"] != 10 or st["total_robux"] != 5220:
        raise RuntimeError(f"Expected 10 passes totaling 5220, got {st['pass_count']} / {st['total_robux']}")
    if st["active_code_count"] != 1 or st["active"][0]["code"] != expected_code:
        raise RuntimeError(f"Expected 1 active code {expected_code}, got {st['active_code_count']}")

    # 2. Mutation test: delete 1 Game Pass in memory & verify dynamic derivation (00 §0.2 #5)
    mut_pages = copy.deepcopy(PAGES_DATA)
    removed = mut_pages["game_passes"].pop()
    mut_html = render_all_in_memory(mut_pages, CODES_DATA, as_of_updated)
    expect_robux = f"R${5220 - removed['price']:,}"
    if "All 9 Game Passes" not in mut_html[""] or expect_robux not in mut_html["game-passes"]:
        raise RuntimeError("Dynamic Game Pass count/total mutation test failed")

    # 3. Dual-clock timezone parity & timestamped added lower bound (00 §0.2 #8)
    ts_codes = copy.deepcopy(CODES_DATA)
    ts_codes["codes"].append({
        "code": "MIDNIGHT",
        "reward": "1x Test Seed",
        "added": "2026-12-28T10:00:00+02:00",  # 08:00Z
        "expires_at": "2026-12-29T02:00:00+02:00",  # 00:00Z
        "review_by": "2027-01-05",
        "status_note": "Timed test",
    })
    before_add = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-28T07:59:59Z"))
    at_add = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-28T08:00:00Z"))
    at_exp = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-29T00:00:00Z"))
    if any(c["code"] == "MIDNIGHT" for c in before_add["active"]):
        raise RuntimeError("Future timestamped code leaked before UTC added instant")
    if not any(c["code"] == "MIDNIGHT" for c in at_add["active"]):
        raise RuntimeError("Timestamped code missing at exact UTC added instant")
    if any(c["code"] == "MIDNIGHT" for c in at_exp["active"]):
        raise RuntimeError("Expired code remained active at exact expires_at <= as_of boundary")

    # 4. Historical replay fidelity (B01 & v3.103):
    #    - 2026-12-25: neither future LUCKY nor future PULL appears
    #    - 2026-12-26: LUCKY is active (added 12-26, expired 12-27), expired is empty
    #    - 2026-12-27 & 2026-12-28: PULL is active, LUCKY is preserved in expired & HTML
    replay_25 = resolve_codes_state(CODES_DATA, parse_iso_utc("2026-12-25T12:00:00Z"))
    if replay_25["active_code_count"] != 0 or replay_25["expired_code_count"] != 0:
        raise RuntimeError(f"Replay 2026-12-25 leaked future codes: {replay_25['active_code_count']} / {replay_25['expired_code_count']}")
    replay_26 = resolve_codes_state(CODES_DATA, parse_iso_utc("2026-12-26T12:00:00Z"))
    if [c["code"] for c in replay_26["active"]] != ["LUCKY"] or replay_26["expired_code_count"] != 0:
        raise RuntimeError(f"Replay 2026-12-26 expected active=['LUCKY'], expired=[], got {replay_26['active']} / {replay_26['expired']}")
    rep_html_26 = render_all_in_memory(PAGES_DATA, CODES_DATA, parse_iso_utc("2026-12-26T12:00:00Z"))["codes"]
    ms_snap_dt = parse_iso_utc(CODES_DATA["next_milestone"]["snapshot_utc"])
    expected_snap_label = f"Roblox snapshot {fmt_long_date(ms_snap_dt.date())} {ms_snap_dt.strftime('%H:%M')} UTC"
    if expected_snap_label not in rep_html_26:
        raise RuntimeError(f"Historical replay missing explicit milestone snapshot UTC label: {expected_snap_label}")
    # Same-day pre-snapshot instant (snapshot - 1s < snapshot) must also carry snapshot label
    from datetime import timedelta
    pre_snap = resolve_codes_state(CODES_DATA, ms_snap_dt - timedelta(seconds=1))
    at_snap = resolve_codes_state(CODES_DATA, ms_snap_dt)
    if not pre_snap["milestone_is_replay_note"] or at_snap["milestone_is_replay_note"]:
        raise RuntimeError("Same-day pre-snapshot vs at-snapshot milestone label boundary failed")
    for dstr in ("2026-12-27T12:00:00Z", "2026-12-28T12:00:00Z", "2026-12-30T12:00:00Z"):
        rep = resolve_codes_state(CODES_DATA, parse_iso_utc(dstr))
        if [c["code"] for c in rep["active"]] != ["PULL"]:
            raise RuntimeError(f"Replay {dstr} expected active=['PULL'], got {rep['active']}")
        if not any(e["code"] == "LUCKY" for e in rep["expired"]):
            raise RuntimeError(f"Replay {dstr} dropped archived expired code LUCKY")
    rep_html_27 = render_all_in_memory(PAGES_DATA, CODES_DATA, parse_iso_utc("2026-12-27T12:00:00Z"))["codes"]
    if ">LUCKY<" not in rep_html_27 or ">PULL<" not in rep_html_27:
        raise RuntimeError("Rendered 2026-12-27 codes HTML missing PULL or archived LUCKY")
    rep_31 = resolve_codes_state(CODES_DATA, parse_iso_utc("2026-12-31T12:00:00Z"))
    if [c["code"] for c in rep_31["active"]] != ["2027"]:
        raise RuntimeError(f"Replay 2026-12-31 expected active=['2027'], got {rep_31['active']}")
    exp_31_codes = {e["code"] for e in rep_31["expired"]}
    if not {"PULL", "LUCKY"}.issubset(exp_31_codes):
        raise RuntimeError(f"Replay 2026-12-31 missing archived PULL/LUCKY: {exp_31_codes}")

    # 5. Past review_by warning check (2027-01-10 > 2027-01-04)
    past_rev = resolve_codes_state(CODES_DATA, parse_iso_utc("2027-01-10T12:00:00Z"))
    if past_rev["active_code_count"] != 1 or past_rev["needs_review_count"] != 1:
        raise RuntimeError("Past review_by should keep code active with needs_review_count=1")

    # 6. Three-state full-site conflict scan across ALL 6 pages (B02 & v3.103):
    #    covers visible body, cards, meta/OG descriptions, footer, FAQ, JSON-LD, and Related cards.
    s_not_live = copy.deepcopy(CODES_DATA)
    s_not_live["live"] = False
    html_not_live = render_all_in_memory(PAGES_DATA, s_not_live, as_of_updated)
    for slug, doc in html_not_live.items():
        low = doc.lower()
        for bad in (
            "data-copy-code=",
            "1 active code",
            "1 developer-listed",
            "verified codes",
            ">lucky<",
            "active pull a seed roblox codes",
            "exact shop redeem",
            "copy the latest developer-listed",
            "paste the developer-listed uppercase code",
            "how to redeem codes in pull a seed",
        ):
            if bad in low:
                raise RuntimeError(f"live=False state leaked '{bad}' in slug={slug!r}")
    if "not live yet" not in html_not_live["codes"].lower() or "code release tracker" not in html_not_live[""].lower():
        raise RuntimeError("live=False missing expected unlaunched phrasing")

    s_zero = copy.deepcopy(CODES_DATA)
    s_zero["codes"] = []
    html_zero = render_all_in_memory(PAGES_DATA, s_zero, as_of_updated)
    for slug, doc in html_zero.items():
        low = doc.lower()
        for bad in (
            "data-copy-code=",
            "1 active code",
            "1 developer-listed",
            "0 live: 0 live right now",
            "exact shop redeem",
            "copy the latest developer-listed",
            "paste the developer-listed uppercase code",
        ):
            if bad in low:
                raise RuntimeError(f"live=True+0 active state leaked '{bad}' in slug={slug!r}")
    if "0 active codes listed right now" not in html_zero["codes"].lower():
        raise RuntimeError("live=True+0 missing expected zero-active phrasing")

    html_active = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_updated)
    for slug, doc in html_active.items():
        low = doc.lower()
        for bad in (
            "0 active codes",
            "not live yet",
            "no in-game code redemption",
            "exact shop redeem",
            "newest working pull a seed code",
        ):
            if bad in low:
                raise RuntimeError(f"live=True+active state leaked '{bad}' in slug={slug!r}")
    copy_marker = f'data-copy-code="{expected_code}"'
    if copy_marker not in html_active["codes"] or copy_marker not in html_active[""]:
        raise RuntimeError(f"live=True+active missing {expected_code} copy buttons")
    if f"{st['milestone_short']} likes" not in html_active["codes"] or f"{st['milestone_target_fmt']}-like" not in html_active["codes"]:
        raise RuntimeError("Active codes HTML missing dynamic milestone target labels")

    print(
        f"SELF-TEST PASS: {st['pass_count']} passes ({st['total_robux_fmt']}), "
        f"{st['active_code_count']} active code, dual-clock UTC & 3-state conflict scans verified."
    )


def build_all(as_of_dt: datetime) -> None:
    rendered = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_dt)
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_dir = ROOT / "pull-a-seed" / slug if slug else ROOT / "pull-a-seed"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(rendered[slug], encoding="utf-8", newline="\n")
    print(f"BUILT {len(PAGES_DATA['pages'])} pages under /pull-a-seed/ (as_of={as_of_dt.date().isoformat()})")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        run_self_test()
    else:
        as_of_arg = None
        if "--as-of-updated" in sys.argv:
            as_of_arg = default_as_of_updated(CODES_DATA)
        elif "--as-of" in sys.argv:
            idx = sys.argv.index("--as-of")
            if idx + 1 >= len(sys.argv):
                raise RuntimeError("--as-of requires an ISO date/timestamp argument")
            as_of_arg = parse_iso_utc(sys.argv[idx + 1])
        else:
            as_of_arg = datetime.now(timezone.utc)
        build_all(as_of_arg)
