"""Build the Bento Off! GAME_HUB section on Heartopia.Life (stdlib-only, pure LF)."""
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
PAGES_PATH = ROOT / "data/bento-off-pages.json"
CODES_PATH = ROOT / "data/bento-off-codes.json"

PAGES_DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))
CODES_DATA = json.loads(CODES_PATH.read_text(encoding="utf-8"))

# Extract exact reviewed regular-page integration blocks from Loftia reference (00 §0.2 #7)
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


def fmt_long_date(dt: datetime) -> str:
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    return f"{months[dt.month - 1]} {dt.day}, {dt.year}"


def resolve_codes_state(codes_data: dict, as_of: datetime) -> dict:
    live = bool(codes_data.get("live"))
    active = []
    expired = list(codes_data.get("expired") or [])
    needs_review = 0

    if live:
        for entry in codes_data.get("codes") or []:
            added_dt = parse_iso_utc(entry["added"])
            if as_of < added_dt:
                continue
            exp_raw = entry.get("expires_at")
            if exp_raw and as_of >= parse_iso_utc(exp_raw):
                expired.append({
                    "code": entry["code"],
                    "reward": entry["reward"],
                    "expired_on": parse_iso_utc(exp_raw).date().isoformat(),
                    "notes": entry.get("notes", ""),
                })
                continue
            rev_raw = entry.get("review_by")
            if rev_raw and as_of.date() > date.fromisoformat(str(rev_raw)[:10]):
                needs_review += 1
            active.append(entry)

    total_coins = sum(int(c.get("coins") or 0) for c in active)
    tickets_list = []
    for c in active:
        t_type = c.get("ticket_type")
        t_qty = int(c.get("ticket_qty") or 0)
        if t_type and t_qty > 0:
            tickets_list.append(f"{t_qty} {t_type}")
    return {
        "live": live,
        "active": active,
        "active_count": len(active),
        "active_names": [c["code"] for c in active],
        "expired": expired,
        "expired_count": len(expired),
        "total_coins": total_coins,
        "tickets_summary": " and ".join(tickets_list) if tickets_list else "0 Tickets",
        "has_xmas26": any(c["code"] == "XMAS26" for c in active),
        "needs_review": needs_review,
        "updated": codes_data["updated"],
        "updated_long": codes_data["updated_long"],
        "as_of_date": as_of.date().isoformat(),
        "as_of_long": fmt_long_date(as_of),
    }


def resolve_events_state(pages_data: dict, as_of: datetime) -> dict:
    events = []
    live_count = 0
    ended_count = 0
    for ev in pages_data["active_events"]:
        start_dt = parse_iso_utc(ev["start_iso"])
        end_dt = parse_iso_utc(ev["end_iso"])
        if as_of < start_dt:
            status = "Upcoming"
        elif as_of < end_dt:
            status = "Live"
            live_count += 1
        else:
            status = "Ended"
            ended_count += 1
        item = dict(ev)
        item["status"] = status
        events.append(item)
    return {
        "all": events,
        "total_count": len(events),
        "live_count": live_count,
        "ended_count": ended_count,
    }


def compute_stats(pages_data: dict, codes_data: dict, as_of: datetime) -> dict:
    cs = resolve_codes_state(codes_data, as_of)
    es = resolve_events_state(pages_data, as_of)
    all_passes = pages_data["game_passes"]
    active_passes = [p for p in all_passes if p.get("for_sale")]
    upcoming_passes = [p for p in all_passes if not p.get("for_sale")]
    total_robux = sum(int(p["price"]) for p in active_passes if p.get("price") is not None)

    if not cs["live"]:
        codes_card_desc = "Promo code redemption is offline right now. Track Sticker Desk Studio announcements and Coin tips."
        codes_faq_answer = "Bento Off! does not have an active promo code box live right now. Check the official Roblox experience page for updates."
        hub_meta_codes = "official code status"
        codes_meta_desc = "Track Bento Off! Roblox code status, official Shop -> Codes steps, fake code warnings, and free Coin farming priorities."
        latest_codes_title = "Bento Off! Code Status & Free Coin Priorities"
        latest_codes_summary = "Tracks official Sticker Desk Studio code drops, fake code warnings, and early Coin spend choices."
        codes_lead_action = "No promo codes are open right now. Check the expired archive below and earn free Coins in Standard and Pro Servers."
        codes_spend_heading = "Smartest Way to Spend Early Round Coins"
        codes_spend_intro = "Once you earn your first 300-500 Coins from rounds and friend bonuses, prioritize permanent unlocks in this order:"
        codes_spend_faq = "Prioritize versatile Bento Shop Collections (items cost roughly 75-150 Coins each) or save toward one of the 4 Coin-purchasable Custom Tables so every voting reveal stands out."
        beginner_step1 = "Check the Codes page via Shop -> Codes in case Sticker Desk Studio has posted a fresh reward drop, then start collecting round Coins."
    elif cs["active_count"] == 0:
        codes_card_desc = f"0 active codes right now ({cs['expired_count']} expired). See Shop -> Codes steps and how to farm Coins fast in Pro Servers."
        codes_faq_answer = f"There are 0 active Bento Off! codes listed as of {cs['as_of_long']} ({cs['expired_count']} expired). Check Sticker Desk Studio's Roblox description and Events tab for new drops."
        hub_meta_codes = "0 active codes tracked"
        codes_meta_desc = "Check Bento Off! Roblox codes (0 active right now), review expired event codes, skip fake Bento Match strings, and farm Coins."
        latest_codes_title = "Bento Off! Codes Tracker (0 Active) & Expired Archive"
        latest_codes_summary = "Tracks official Roblox description and Virtual Event drops, expired codes archive, and fake-code warnings."
        codes_lead_action = f"0 active official codes are listed as of {cs['as_of_long']}. Review the expired archive below and build Coin income through Pro Servers (1.5x Coins)."
        codes_spend_heading = "Smartest Way to Spend Early Round Coins"
        codes_spend_intro = "With 0 active codes listed right now, put your early round and friend-bonus Coins toward high-reuse items first:"
        codes_spend_faq = "With 0 active codes right now, invest your early match Coins into versatile Bento Shop Collections (75-150 Coins each) or save toward one of the 4 Coin-purchasable Custom Tables."
        beginner_step1 = "Check the Codes page for any fresh drops in Shop -> Codes, then play Standard Public rounds to build your starting Coin bank."
    elif cs["active_count"] == 1:
        c0 = cs["active"][0]
        codes_card_desc = f"1 active code ({c0['code']} for {c0['reward']}), Shop -> Codes steps, Theme vs Time Ticket guide, and fake code warnings."
        codes_faq_answer = f"There is 1 active official Bento Off! code as of {cs['as_of_long']}: {c0['code']} ({c0['reward']}). Redeem it via Shop -> Codes."
        hub_meta_codes = f"active {c0['code']} code ({c0['reward']})"
        codes_meta_desc = f"Copy active Bento Off! Roblox code {c0['code']} ({c0['reward']}), follow Shop -> Codes steps, and avoid fake Bento Match codes."
        latest_codes_title = f"Bento Off! Active Code ({c0['code']}) & Redeem Steps"
        latest_codes_summary = f"Confirmed active code {c0['code']} ({c0['reward']}), Shop -> Codes screenshot, and expired archive."
        codes_lead_action = f"Redeem {c0['code']} inside Shop -> Codes for {c0['reward']}."
        codes_spend_heading = f"Smartest Way to Spend Your First {cs['total_coins']} Code Coins"
        codes_spend_intro = f"Redeeming {c0['code']} ({c0['reward']}) starts a new account with {cs['total_coins']} Coins before playing a single round:"
        codes_spend_faq = f"Use your {cs['total_coins']} Coins from {c0['code']} on versatile Bento Shop Collections (75-150 Coins each) or save toward one of the 4 Coin-purchasable Custom Tables."
        beginner_step1 = f'Redeem <a href="/bento-off/codes/"><code>{esc(c0["code"])}</code></a> in <strong>Shop &rarr; Codes</strong> for {esc(c0["reward"])}.'
    else:
        joined = " and ".join(c["code"] for c in cs["active"])
        summary_parts = [f"{c['code']} ({c['reward']})" for c in cs["active"]]
        codes_card_desc = f"{cs['active_count']} active official codes ({joined} = {cs['total_coins']} Coins + {cs['tickets_summary']}), one-click copy, and Shop -> Codes steps."
        codes_faq_answer = f"There are {cs['active_count']} active official Bento Off! codes as of {cs['as_of_long']}: {'; '.join(summary_parts)}. Redeem them via Shop -> Codes."
        hub_meta_codes = f"{cs['active_count']} active codes ({joined})"
        codes_meta_desc = f"Copy {cs['active_count']} active Bento Off! Roblox codes ({joined} for {cs['total_coins']} Coins + {cs['tickets_summary']}), Shop -> Codes steps, and fake-code checks."
        latest_codes_title = f"Bento Off! Active Codes ({joined}) & Ticket Guide"
        latest_codes_summary = f"Verified {joined} from official Roblox description and Virtual Events ({cs['total_coins']} Coins + {cs['tickets_summary']})."
        codes_lead_action = f"Redeem all {cs['active_count']} active codes ({joined}) inside Shop -> Codes for {cs['total_coins']} Coins plus {cs['tickets_summary']}."
        codes_spend_heading = f"Smartest Way to Spend Your First {cs['total_coins']} Code Coins"
        codes_spend_intro = f"Redeeming {joined} starts a brand-new account with {cs['total_coins']} Coins before playing a single round:"
        codes_spend_faq = f"Redeeming {joined} gives {cs['total_coins']} Coins; prioritize versatile Bento Shop Collections (75-150 Coins each) or save toward one of the 4 Coin-purchasable Custom Tables."
        code_tags = " and ".join(f"<code>{esc(c['code'])}</code>" for c in cs["active"])
        beginner_step1 = f'Redeem <a href="/bento-off/codes/">{code_tags}</a> in <strong>Shop &rarr; Codes</strong> for {cs["total_coins"]} Coins and {esc(cs["tickets_summary"])}.'

    ev_by_id = {ev["id"]: ev for ev in es["all"]}
    xmas_ev = ev_by_id["christmas-season-2026"]
    snow_ev = ev_by_id["snow-crystal-week"]
    if xmas_ev["status"] == "Upcoming":
        xmas_clause = f"Christmas Season 2026 starts {xmas_ev['start_utc']}"
    elif xmas_ev["status"] == "Live":
        xmas_clause = f"Christmas Season 2026 runs through {xmas_ev['end_utc']}"
    else:
        xmas_clause = f"Christmas Season 2026 ended on {xmas_ev['end_utc']}"

    if snow_ev["status"] == "Upcoming":
        snow_clause = f"Snow Crystal Week starts {snow_ev['start_utc']}"
        snow_crystal_faq = (
            f"Snow Crystal Week starts on {snow_ev['start_utc']} and runs through {snow_ev['end_utc']}. "
            "The Snow Crystal Bundle (149 R$) is scheduled for that week, while Ice Palace and Fireworks Night are free themes for everyone."
        )
    elif snow_ev["status"] == "Live":
        snow_clause = f"Snow Crystal Week ends {snow_ev['end_utc']}"
        snow_crystal_faq = (
            f"Snow Crystal Week is scheduled to end on {snow_ev['end_utc']}. "
            "The Snow Crystal Bundle (149 R$) is advertised for that week only, while Ice Palace and Fireworks Night are free themes for everyone."
        )
    else:
        snow_clause = f"Snow Crystal Week ended {snow_ev['end_utc']}"
        snow_crystal_faq = (
            f"Snow Crystal Week ended on {snow_ev['end_utc']}. "
            "Its two free themes (Ice Palace and Fireworks Night) were released for everyone, while the Snow Crystal Bundle was advertised for that event week."
        )
    events_lead_clauses = f"{xmas_clause}; {snow_clause}"
    events_meta_desc = (
        f"Track {es['live_count']} live of {es['total_count']} Bento Off! Roblox events "
        f"(Christmas Season 2026, Snow Crystal Week, Custom Tables, New Servers), verified themes, and Kitsune catalog."
    )

    kitsune_live = as_of >= parse_iso_utc("2027-01-02T00:00:00Z")
    if kitsune_live:
        kitsune_faq = (
            "All three Kitsune passes went on sale on January 2, 2027: Kitsune Bundle costs 149 Robux, "
            "Kitsune Shrine Table costs 149 Robux, and the combined Kitsune Set costs 249 Robux "
            "(saving 49 Robux compared with buying both separately for 298 Robux)."
        )
    else:
        kitsune_faq = (
            "The three Kitsune catalog passes (Kitsune Bundle, Kitsune Shrine Table, and Kitsune Set) "
            "are not on sale yet at this historical snapshot date."
        )

    return {
        "codes": cs,
        "events": es,
        "kitsune_live": kitsune_live,
        "kitsune_faq": kitsune_faq,
        "total_pass_count": len(all_passes),
        "active_pass_count": len(active_passes),
        "upcoming_pass_count": len(upcoming_passes),
        "total_robux": total_robux,
        "total_robux_str": f"{total_robux:,}",
        "event_count": es["live_count"],
        "event_total_count": es["total_count"],
        "theme_count": len(pages_data["verified_themes"]),
        "codes_card_desc": codes_card_desc,
        "codes_faq_answer": codes_faq_answer,
        "hub_meta_codes": hub_meta_codes,
        "codes_meta_desc": codes_meta_desc,
        "latest_codes_title": latest_codes_title,
        "latest_codes_summary": latest_codes_summary,
        "codes_lead_action": codes_lead_action,
        "codes_spend_heading": codes_spend_heading,
        "codes_spend_intro": codes_spend_intro,
        "codes_spend_faq": codes_spend_faq,
        "beginner_step1": beginner_step1,
        "events_lead_clauses": events_lead_clauses,
        "snow_crystal_faq": snow_crystal_faq,
        "events_meta_desc": events_meta_desc,
    }


def fmt_text(tpl: str, stats: dict) -> str:
    return tpl.format(
        codes_card_desc=stats["codes_card_desc"],
        codes_faq_answer=stats["codes_faq_answer"],
        codes_spend_faq=stats["codes_spend_faq"],
        hub_meta_codes=stats["hub_meta_codes"],
        codes_meta_desc=stats["codes_meta_desc"],
        events_meta_desc=stats["events_meta_desc"],
        snow_crystal_faq=stats["snow_crystal_faq"],
        kitsune_faq=stats["kitsune_faq"],
        latest_codes_title=stats["latest_codes_title"],
        latest_codes_summary=stats["latest_codes_summary"],
        total_pass_count=stats["total_pass_count"],
        active_pass_count=stats["active_pass_count"],
        upcoming_pass_count=stats["upcoming_pass_count"],
        total_robux_str=stats["total_robux_str"],
        event_count=stats["event_count"],
        event_total_count=stats["event_total_count"],
        theme_count=stats["theme_count"],
    )


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in PAGES_DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    icon_html = img_tag("/assets/bento-off/icons/game-icon.webp", "", loading="eager")
    return (
        '<a class="bo-skip" href="#main-content">Skip to main content</a>\n'
        '<header class="bo-header">\n'
        '  <div class="bo-header-inner">\n'
        f'    <a class="bo-brand" href="{esc(PAGES_DATA["hub_url"])}">'
        f'{icon_html}'
        f'<span class="bo-brand-text"><span class="bo-brand-name">{esc(PAGES_DATA["brand_title"])}</span>'
        f'<span class="bo-brand-sub">{esc(PAGES_DATA["subtitle"])}</span></span></a>\n'
        '    <button type="button" class="bo-menu-btn" data-bo-menu-btn aria-expanded="false" aria-controls="bo-main-nav">Menu</button>\n'
        f'    <nav class="bo-nav" id="bo-main-nav" data-bo-nav aria-label="Bento Off guide navigation">{"".join(nav_links)}</nav>\n'
        '  </div>\n'
        '</header>'
    )


def render_footer(stats: dict) -> str:
    updates_li = []
    for u in PAGES_DATA["latest_updates"]:
        title = fmt_text(u["title"], stats)
        updates_li.append(f'<li><a href="{esc(u["href"])}">{esc(title)}</a></li>')

    return (
        '<footer class="site-footer">\n'
        '  <div class="footer-grid">\n'
        '    <div class="footer-brand">\n'
        f'      <strong>{esc(PAGES_DATA["brand_title"])} Guide Hub</strong>\n'
        '      <p>Independent Roblox player guides for Bento Off!: verified official codes, Free/Pro/Private servers, Christmas Season 2026 events, and all 22 Game Passes.</p>\n'
        f'      <p>Unofficial fan resource hosted on Heartopia.Life. Not affiliated with or endorsed by {esc(PAGES_DATA["developer"])} or Roblox Corporation.</p>\n'
        f'      <span class="footer-version">Checked {esc(stats["codes"]["as_of_date"])} · {esc(PAGES_DATA["patch_label"])}</span>\n'
        '    </div>\n'
        '    <div class="footer-col">\n'
        '      <h2>Core Guides</h2>\n'
        '      <ul>\n'
        '        <li><a href="/bento-off/">Bento Off! Hub</a></li>\n'
        '        <li><a href="/bento-off/codes/">Active Codes &amp; Tickets</a></li>\n'
        '        <li><a href="/bento-off/beginner-guide/">Beginner &amp; 3 Server Modes</a></li>\n'
        '        <li><a href="/bento-off/events-and-themes/">Events &amp; Theme List</a></li>\n'
        '        <li><a href="/bento-off/gamepasses-and-tables/">All 22 Game Passes</a></li>\n'
        '      </ul>\n'
        '    </div>\n'
        '    <div class="footer-col">\n'
        '      <h2>Quick Tools &amp; Filters</h2>\n'
        '      <ul>\n'
        '        <li><a href="/bento-off/gamepasses-and-tables/#robux-calculator">Robux Budget Calculator</a></li>\n'
        '        <li><a href="/bento-off/gamepasses-and-tables/?cat=Living+Table#passes-table">Living Tables (Save 148 R$)</a></li>\n'
        '        <li><a href="/bento-off/events-and-themes/#themes-table">Verified Themes Filter</a></li>\n'
        '        <li><a href="/bento-off/beginner-guide/#server-modes">Pro Server 300-Star Rules</a></li>\n'
        '      </ul>\n'
        '    </div>\n'
        '    <div class="footer-col">\n'
        '      <h2>Recent Updates &amp; Official</h2>\n'
        '      <ul>\n'
        + "".join(f"        {li}\n" for li in updates_li)
        + f'        <li><a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play Bento Off! on Roblox</a></li>\n'
        + f'        <li><a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Sticker Desk Studio Group</a></li>\n'
        '      </ul>\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="footer-info">\n'
        '    <div class="footer-info-links">\n'
        '      <a href="/bento-off/about/">About Bento Off! Hub</a>\n'
        '      <a href="/bento-off/contact/">Contact &amp; Corrections</a>\n'
        '      <a href="/privacy/#bento-off">Privacy Policy</a>\n'
        '      <a href="/#more-games">More games</a>\n'
        '    </div>\n'
        f'    <span>Part of Heartopia.Life · Editorial contact: {esc(PAGES_DATA["contact_email"])}</span>\n'
        '  </div>\n'
        '</footer>'
    )


def render_faq_section(faq_items: list[dict], stats: dict) -> tuple[str, list[dict]]:
    if not faq_items:
        return "", []
    resolved = [{"q": fmt_text(item["q"], stats), "a": fmt_text(item["a"], stats)} for item in faq_items]
    rows = []
    for item in resolved:
        rows.append(
            f'<details><summary>{esc(item["q"])}</summary><p>{esc(item["a"])}</p></details>'
        )
    sec_html = (
        '<section class="bo-section" id="faq">\n'
        '  <h2>Frequently Asked Questions</h2>\n'
        f'  <div class="bo-faq-list">{"".join(rows)}</div>\n'
        '</section>'
    )
    return sec_html, resolved


def render_related(current_slug: str, stats: dict) -> str:
    items = [
        ("codes", "Active Codes & Tickets", f"{stats['codes']['active_count']} active codes ({stats['codes']['total_coins']} Coins) & Shop -> Codes steps", "/bento-off/codes/", "/assets/bento-off/icons/pass-starter-bundle.webp"),
        ("beginner-guide", "Beginner & 3 Server Modes", "5 workbench tabs, 30-item cap, Free practice & Pro Server 1.5x Coins", "/bento-off/beginner-guide/", "/assets/bento-off/icons/pass-starter-pack.webp"),
        ("events-and-themes", "Events, Christmas & Themes", f"{stats['events']['live_count']} live events, 20-tier Season Card & verified themes filter", "/bento-off/events-and-themes/", "/assets/bento-off/icons/pass-snow-crystal-bundle.webp"),
        ("gamepasses-and-tables", "All 22 Passes & Calculator", f"{stats['active_pass_count']} live passes ({stats['total_robux_str']} R$), Kitsune Set savings & URL share planner", "/bento-off/gamepasses-and-tables/", "/assets/bento-off/icons/pass-vip-pass.webp"),
        ("", "Bento Off! Guide Hub", "Live player snapshot, quick code tray, and full directory", "/bento-off/", "/assets/bento-off/icons/game-icon.webp"),
    ]
    cards = []
    for slug, title, desc, href, icon in items:
        if slug == current_slug:
            continue
        cards.append(
            f'<a class="bo-related-card" href="{esc(href)}">'
            f'{img_tag(icon, "", cls="bo-pass-icon")}'
            f'<span><strong>{esc(title)}</strong><span>{esc(desc)}</span></span></a>'
        )
    return (
        '<section class="bo-section" id="related-guides">\n'
        '  <h2>Next Bento Off! Guides</h2>\n'
        f'  <div class="bo-related-grid">{"".join(cards[:4])}</div>\n'
        '</section>'
    )


def render_next_strip(tiles: list[tuple[str, str, str]]) -> str:
    html_tiles = []
    for kicker, title, href in tiles:
        html_tiles.append(
            f'<a class="bo-next-tile" href="{esc(href)}">'
            f'<span class="bo-next-kicker">{esc(kicker)}</span>'
            f'<span class="bo-next-title">{esc(title)}</span></a>'
        )
    return f'<div class="bo-next-strip" aria-label="Quick next steps">{"".join(html_tiles)}</div>'


def render_ad_slot(slot_id: str, is_plain: bool) -> str:
    if is_plain:
        return ""
    return f'<div class="bo-ad-slot"><div id="{esc(slot_id)}"></div></div>'


def render_crumb(page: dict) -> str:
    if not page["slug"]:
        return ""
    return (
        '<nav class="bo-crumb" aria-label="Breadcrumb">'
        '<a href="/bento-off/">Bento Off! Hub</a>'
        '<span aria-hidden="true">/</span>'
        f'<span aria-current="page">{esc(page["h1"])}</span>'
        '</nav>'
    )


def render_hub_body(page: dict, stats: dict) -> tuple[str, list[dict]]:
    cs = stats["codes"]
    es = stats["events"]
    snap = PAGES_DATA["stats_snapshot"]

    if cs["active"]:
        mini_rows = []
        for idx, c in enumerate(cs["active"]):
            cid = f"hub-code-{idx}"
            mini_rows.append(
                '<div class="bo-mini-code-row">'
                f'<div class="bo-mini-code-info"><code id="{cid}">{esc(c["code"])}</code>'
                f'<span>{esc(c["reward"])}</span></div>'
                f'<button type="button" class="bo-copy-btn" data-copy-code="{esc(c["code"])}" data-copy-select="#{cid}">Copy</button>'
                '</div>'
            )
        mini_codes_html = "".join(mini_rows)
        hero_code_cta = f'Copy {cs["active_count"]} Active {"Code" if cs["active_count"] == 1 else "Codes"}'
    else:
        mini_codes_html = '<p style="margin:0;font-size:0.9rem;">0 active codes listed right now. Check the <a href="/bento-off/codes/">Codes page</a> for expired history and Pro Server Coin farming.</p>'
        hero_code_cta = "Check Code Status"

    featured_cards = []
    regular_cards = []
    for card in PAGES_DATA["hub_cards"]:
        desc = fmt_text(card["desc"], stats)
        title = fmt_text(card["title"], stats)
        card_html = (
            f'<a class="bo-entry-card{" is-featured" if card.get("featured") else ""}" href="{esc(card["href"])}">'
            f'{img_tag(card["icon"], "", cls="bo-entry-icon")}'
            f'<span class="bo-entry-body">'
            f'<span class="bo-entry-tag">{esc(card["badge"])}</span>'
            f'<span class="bo-entry-title">{esc(title)}</span>'
            f'<span class="bo-entry-desc">{esc(desc)}</span>'
            '</span></a>'
        )
        if card.get("featured"):
            featured_cards.append(card_html)
        else:
            regular_cards.append(card_html)

    updates_cards = []
    for u in PAGES_DATA["latest_updates"]:
        updates_cards.append(
            '<article class="bo-update-card">'
            f'<span class="bo-update-date">{esc(u["date"])}</span>'
            f'<a href="{esc(u["href"])}">{esc(fmt_text(u["title"], stats))}</a>'
            f'<p>{esc(fmt_text(u["summary"], stats))}</p>'
            '</article>'
        )

    event_rows = []
    for ev in es["all"]:
        st_cls = "bo-pill-green" if ev["status"] == "Live" else ""
        event_rows.append(
            '<tr>'
            f'<td><strong>{esc(ev["title"])}</strong><br><span style="font-size:0.84rem;color:var(--bo-muted)">{esc(ev["subtitle"])}</span></td>'
            f'<td class="col-nowrap"><span class="bo-pill {st_cls}">{esc(ev["status"])}</span></td>'
            f'<td class="col-nowrap">{esc(ev["end_utc"])}</td>'
            f'<td>{esc(ev["highlights"][0])}</td>'
            '</tr>'
        )

    faq_html, faq_resolved = render_faq_section(page["faq"], stats)

    body = f"""
<section class="bo-hero-band">
  <div class="bo-hero-grid">
    <div class="bo-hero-copy">
      <div class="bo-hero-status">
        <span class="bo-hero-badge bo-hero-badge-gold">Roblox · Free-to-Play</span>
        <span class="bo-hero-badge">Updated {esc(cs["as_of_date"])}</span>
        <span class="bo-hero-badge">Unofficial Fan Guide</span>
      </div>
      <h1>{esc(page["h1"])}</h1>
      <p class="bo-hero-lead">Pack themed bento boxes in 4-minute rounds, vote 1-5 stars on living tables, climb Chef Ranks, and unlock free holiday boxes. Everything verified from Sticker Desk Studio's live Roblox API and gameplay frames.</p>
      <div class="bo-hero-cta">
        <a class="bo-btn bo-btn-primary" href="/bento-off/codes/">{esc(hero_code_cta)}</a>
        <a class="bo-btn bo-btn-secondary" href="/bento-off/gamepasses-and-tables/#robux-calculator">Robux Budget Planner</a>
        <a class="bo-btn bo-btn-light" href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play on Roblox</a>
      </div>
      <div class="bo-hero-stats">
        <div class="bo-hero-stat"><strong>{cs["active_count"]} Active</strong><span>{cs["total_coins"]} Coins via Codes</span></div>
        <div class="bo-hero-stat"><strong>{esc(snap["visits"])}</strong><span>Total Roblox Visits</span></div>
        <div class="bo-hero-stat"><strong>{stats["active_pass_count"]} Live</strong><span>All Official Game Passes</span></div>
        <div class="bo-hero-stat"><strong>{es["live_count"]} Live</strong><span>Active Roblox Events</span></div>
      </div>
    </div>
    <div class="bo-hero-stage">
      <div class="bo-hero-photo">
        {img_tag("/assets/bento-off/promo/hero-main.webp", "Bento Off pink bento box featuring a cat onigiri with red ribbon, tamagoyaki roll, octopus sausages, and fruit", loading="eager")}
      </div>
      <div class="bo-live-codes-tray">
        <div class="bo-live-codes-head">
          <strong>Live Official Codes ({cs["active_count"]} Active)</strong>
          <a href="/bento-off/codes/">All codes &rarr;</a>
        </div>
        <div class="bo-mini-code-list">{mini_codes_html}</div>
      </div>
    </div>
  </div>
</section>

<div class="bo-hub-body">
  <section class="bo-hub-section" id="guide-hub" data-hub-entries>
    <h2>Bento Off! Guides, Databases &amp; Tools</h2>
    <div class="bo-entries-featured">{"".join(featured_cards)}</div>
    <div class="bo-entries-grid">{"".join(regular_cards)}</div>
  </section>

  {render_ad_slot("heartopia_in_content", False)}

  <section class="bo-section" id="live-events-snapshot">
    <h2>Roblox Events Snapshot ({es["live_count"]} Live of {es["total_count"]} Tracked)</h2>
    <p>Statuses below are evaluated against official Sticker Desk Studio UTC end timestamps as of <strong>{esc(cs["as_of_date"])}</strong>. See full rewards and verified themes on the <a href="/bento-off/events-and-themes/">Events &amp; Themes Guide</a>.</p>
    <div class="bo-table-wrap">
      <table class="bo-table">
        <thead><tr><th>Event</th><th class="col-nowrap">Status</th><th class="col-nowrap">Ends (Exact UTC)</th><th>Headline Reward or Feature</th></tr></thead>
        <tbody>{"".join(event_rows)}</tbody>
      </table>
    </div>
  </section>

  <section class="bo-hub-section" id="latest-updates">
    <h2>Latest Guide Updates</h2>
    <div class="bo-updates-grid">{"".join(updates_cards)}</div>
  </section>

  {render_ad_slot("heartopia_in_content_2", False)}

  <section class="bo-section" id="about-bento-off">
    <h2>What Is Bento Off! on Roblox?</h2>
    <div class="bo-prose">
      <p><strong>Bento Off!</strong> (Place ID <code>126847746773315</code>) is a multiplayer party and lunch-packing game by <strong>{esc(PAGES_DATA["developer"])}</strong> for up to 13 players per server. Each round selects one of 50+ prompts—such as Sleepy Cat, Spooky Lunch, Hanami Picnic, or Gingerbread House—and gives chefs a timed workbench with up to 30 item slots to layer rice, proteins, nori faces, and toppings before live 1-5 star server voting.</p>
      <p>Recent updates expanded the game far beyond standard lobbies: you can practice with every item unlocked in a <a href="/bento-off/beginner-guide/#server-modes">Free Server</a>, grind 1.5x Coins in 300-Star <a href="/bento-off/beginner-guide/#server-modes">Pro Servers</a>, customize your voting backdrop with <a href="/bento-off/gamepasses-and-tables/?cat=Living+Table#passes-table">Living Tables</a>, and grab the newly released <a href="/bento-off/events-and-themes/#kitsune-preview">Kitsune Shrine</a> bundle and living table.</p>
    </div>
    <div class="bo-gallery-3">
      <figure>
        {img_tag("/assets/bento-off/promo/card-thumb.webp", "Classic green bento box packed with shrimp tempura, grilled salmon, karaage, and rolled tamagoyaki")}
        <figcaption>Classic matcha-lid bento layout with balanced proteins and sides.</figcaption>
      </figure>
      <figure>
        {img_tag("/assets/bento-off/promo/thumb-lacquer.webp", "Black and gold lacquer four-compartment bento box with nigiri sushi, tonkatsu, and curry egg")}
        <figcaption>Four-compartment lacquer tray highlighting color contrast for voting reveals.</figcaption>
      </figure>
      <figure>
        {img_tag("/assets/bento-off/promo/thumb-sushi.webp", "Wooden red-strap bento box arranged with maki rolls, nigiri, strawberries, sakuramochi, and kiwi")}
        <figcaption>Sushi and fruit arrangement matching Japanese classic and Fruit Party prompts.</figcaption>
      </figure>
    </div>
  </section>

  {render_ad_slot("heartopia_in_content_3", False)}

  {faq_html}
</div>
"""
    return body, faq_resolved


def render_codes_body(page: dict, stats: dict) -> tuple[str, list[dict]]:
    cs = stats["codes"]
    active_rows = []
    for idx, c in enumerate(cs["active"]):
        cid = f"code-val-{idx}"
        if c.get("expires_at"):
            exp_note = f"Ends {c['expires_at'][:10]}"
        elif c["code"] == "XMAS26":
            exp_note = "Season ends 2027-01-06"
        else:
            exp_note = "Active (No end date)"
        active_rows.append(
            "<tr>"
            f'<td class="col-nowrap"><code class="bo-code-chip" id="{cid}">{esc(c["code"])}</code></td>'
            f'<td><strong>{esc(c["reward"])}</strong><br><span style="font-size:0.84rem;color:var(--bo-muted)">{esc(c["notes"])}</span></td>'
            f'<td class="col-nowrap">{esc(c["added"])}<br><span style="font-size:0.8rem;color:var(--bo-muted)">{esc(exp_note)}</span></td>'
            f'<td class="col-nowrap"><button type="button" class="bo-copy-btn" data-copy-code="{esc(c["code"])}" data-copy-select="#{cid}">Copy Code</button></td>'
            "</tr>"
        )
    if not active_rows:
        active_rows.append('<tr><td colspan="4">0 active codes listed on the official Roblox page right now. Check the expired archive below and earn free Coins in Pro Servers (1.5x Coins).</td></tr>')

    expired_rows = []
    for e in cs["expired"]:
        expired_rows.append(
            "<tr>"
            f'<td class="col-nowrap"><code>{esc(e["code"])}</code></td>'
            f'<td>{esc(e["reward"])}</td>'
            f'<td class="col-nowrap">{esc(e.get("expired_on", "Expired"))}</td>'
            "</tr>"
        )
    if not expired_rows:
        expired_rows.append(
            f'<tr><td colspan="3">No official Bento Off! codes are marked expired as of {esc(cs["as_of_long"])} '
            '(re-check XMAS26 after Christmas Season 2026 closes on January 6, 2027 00:00:13 UTC).</td></tr>'
        )

    fake_rows = []
    for f in CODES_DATA["fake_code_warnings"]:
        fake_rows.append(
            f'<tr><td class="col-nowrap"><code>{esc(f["string"])}</code></td><td>{esc(f["reason"])}</td></tr>'
        )

    if cs["has_xmas26"]:
        ticket_callout = (
            '<div class="bo-callout bo-callout-green">'
            '<strong>Important correction on XMAS26:</strong> Official Roblox Virtual Events data confirms <code>XMAS26</code> grants '
            '<strong>200 Coins + 1 Time Ticket</strong> (+30s packing extension), not a Theme Ticket. Only <code>BENTO</code> gives a Theme Ticket.'
            '</div>'
        )
    else:
        ticket_callout = (
            '<div class="bo-callout bo-callout-green">'
            '<strong>Ticket reminder:</strong> <code>BENTO</code> awards a <strong>Theme Ticket</strong> (pick or write next prompt, normally 49 R$), '
            'while seasonal <strong>Time Tickets</strong> add +30 seconds to your packing timer (normally 25 R$).'
            '</div>'
        )

    step4_codes = " or ".join(f"<code>{esc(c['code'])}</code>" for c in cs["active"]) if cs["active"] else "any active official code"

    next_strip = render_next_strip([
        ("Spend Coins", "4 Coin Tables & 72 Shop Items", "/bento-off/gamepasses-and-tables/"),
        ("Christmas Event", "20-Tier Snowflakes Season Card", "/bento-off/events-and-themes/#christmas-season-2026"),
        ("Farm 1.5x Coins", "Unlock Pro Servers (300 Stars)", "/bento-off/beginner-guide/#server-modes"),
        ("Save Robux", "49 R$ Starter Bundle Calculator", "/bento-off/gamepasses-and-tables/?preset=starter-value#robux-calculator"),
    ])

    faq_html, faq_resolved = render_faq_section(page["faq"], stats)

    body = f"""
{render_crumb(page)}
<h1>{esc(page["h1"])}</h1>
<p class="bo-byline">
  <span>Heartopia.Life · Updated {esc(cs["as_of_long"])} · {esc(PAGES_DATA["patch_label"])}</span>
  <span class="bo-pill bo-pill-green">{cs["active_count"]} Active {"Code" if cs["active_count"] == 1 else "Codes"}</span>
  <span class="bo-pill">{cs["total_coins"]} Total Coins</span>
</p>

<div class="bo-answer-box">
  <p class="bo-answer-lead"><strong>{cs["active_count"]} active {"code" if cs["active_count"] == 1 else "codes"} · listed by Sticker Desk Studio as of {esc(cs["as_of_long"])}.</strong> {esc(stats["codes_lead_action"])}</p>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th class="col-nowrap">Code</th><th>Reward &amp; Official Source</th><th class="col-nowrap">Added / Status</th><th class="col-nowrap">Action</th></tr></thead>
      <tbody>{"".join(active_rows)}</tbody>
    </table>
  </div>
  {ticket_callout}
</div>

{next_strip}

<nav class="bo-toc" aria-label="On this page">
  <a href="#how-to-redeem">How to Redeem</a>
  <a href="#tickets-explained">Theme vs Time Ticket</a>
  <a href="#spend-plan">Best Early Coins Spend</a>
  <a href="#fake-codes">Wrong-Game Code Warnings</a>
  <a href="#expired-codes">Expired Archive</a>
  <a href="#faq">FAQ</a>
</nav>

<section class="bo-section" id="how-to-redeem">
  <h2>How to Redeem Bento Off! Codes</h2>
  <ol class="bo-steps">
    <li>Launch <a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Bento Off! on Roblox</a> and load into any public, Free, Pro, or Private server.</li>
    <li>Click the <strong>Shop</strong> stall icon in the top-right HUD cluster (left of the green Bento Book icon).</li>
    <li>Inside the Bento Shop popup, select the <strong>Codes</strong> tab on the far right of the top bar (next to News, Style, and Robux).</li>
    <li>Paste {step4_codes} exactly in uppercase and press <strong>Redeem</strong> to trigger the instant reward popup.</li>
  </ol>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/frames/shop-codes-ui.webp", "Bento Shop popup showing the News, Style, Robux, and Codes top navigation tabs alongside Candy Shop collection items", loading="eager")}
    <figcaption>In-game Bento Shop window showing the four top tabs (News, Style, Robux, Codes) where you enter active codes.</figcaption>
  </figure>
</section>

{render_ad_slot("heartopia_in_content", False)}

<section class="bo-section" id="tickets-explained">
  <h2>Theme Ticket vs. Time Ticket: Exact Differences</h2>
  <p>Bento Off! uses two distinct ticket types with different Robux replacement values observed directly in-game:</p>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th>Ticket Type</th><th>Official Source</th><th class="col-nowrap">Normal Robux Cost</th><th>Where You Use It</th><th>Best Timing</th></tr></thead>
      <tbody>
        <tr>
          <td><strong>Theme Ticket</strong></td>
          <td class="col-nowrap"><code>BENTO</code> / Starter Bundle</td>
          <td class="col-nowrap">49 R$ per pick</td>
          <td>Right-hand <strong>Next Theme</strong> panel during voting (shows <code>Pick · Free x1</code>).</td>
          <td>Save for a full 10-13 player lobby or a Private Server with friends so your chosen or custom prompt maximizes votes.</td>
        </tr>
        <tr>
          <td><strong>Time Ticket</strong></td>
          <td class="col-nowrap"><code>XMAS26</code> / Starter Bundle</td>
          <td class="col-nowrap">25 R$ per +30s</td>
          <td>Top-center <strong>+30</strong> button next to the round countdown clock while packing.</td>
          <td>Hold for detail-heavy prompts (like Gingerbread House or Hanami Picnic) when you are stacking 20-30 items and layering nori faces.</td>
        </tr>
      </tbody>
    </table>
  </div>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/frames/next-theme-ticket.webp", "Bento Off Zoo Day voting screen showing the Next Theme panel on the right with a yellow Pick Free x1 Theme Ticket button")}
    <figcaption>Voting screen showing the right-side Next Theme panel where your Theme Ticket unlocks a free theme pick (normally 49 R$).</figcaption>
  </figure>
</section>

<section class="bo-section" id="spend-plan">
  <h2>{esc(stats["codes_spend_heading"])}</h2>
  <div class="bo-prose">
    <p>{esc(stats["codes_spend_intro"])}</p>
    <ol class="bo-steps">
      <li><strong>Test items in a Free Server first:</strong> Tap the top-left <strong>Server</strong> button and enter a <a href="/bento-off/beginner-guide/#server-modes">Free Server</a> where every released item is free to try. Check which food sets you actually use across multiple prompts before spending Coins.</li>
      <li><strong>Unlock versatile Shop Collections (75-150 Coins per piece):</strong> Bento Shop tracks 72 collectible pieces grouped into 8-item sets (such as Candy Shop at 75-150 Coins each). Buying 3-4 flexible sweets or garnishes covers dessert, kawaii, and holiday themes immediately.</li>
      <li><strong>Save for a Coin Custom Table:</strong> The December 29 Custom Tables update added <strong>4 tables purchasable with Coins</strong>. Equipping a custom voting backdrop upgrades every round's presentation without spending 149 R$ on a Robux Living Table.</li>
    </ol>
  </div>
</section>

{render_ad_slot("heartopia_in_content_2", False)}

<section class="bo-section" id="fake-codes">
  <h2>Wrong-Game &amp; Misquoted Code Warnings</h2>
  <p>Several newer Roblox games share the word "Bento" or "Off". Avoid wasting time on these commonly mixed-up strings:</p>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th class="col-nowrap">String / Claim</th><th>Why It Fails in Bento Off!</th></tr></thead>
      <tbody>{"".join(fake_rows)}</tbody>
    </table>
  </div>
</section>

<section class="bo-section" id="expired-codes">
  <h2>Expired Codes &amp; Where New Codes Drop</h2>
  <p>Sticker Desk Studio posts new codes in two official places: the main Roblox experience description and the in-page <strong>Events</strong> tab (where <code>XMAS26</code> was published for Christmas Season 2026). Join the <a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Sticker Desk Studio Roblox Group</a> for season drops.</p>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th class="col-nowrap">Code</th><th>Former Reward</th><th class="col-nowrap">Expired Date</th></tr></thead>
      <tbody>{"".join(expired_rows)}</tbody>
    </table>
  </div>
</section>

{render_ad_slot("heartopia_in_content_3", False)}
{faq_html}
{render_related("codes", stats)}
"""
    return body, faq_resolved


def render_beginner_body(page: dict, stats: dict) -> tuple[str, list[dict]]:
    cs = stats["codes"]
    server_rows = []
    for s in PAGES_DATA["server_modes"]:
        server_rows.append(
            "<tr>"
            f'<td class="col-nowrap"><strong>{esc(s["mode"])}</strong></td>'
            f'<td class="col-nowrap">{esc(s["requirement"])}</td>'
            f'<td>{esc(s["timer_voting"])}</td>'
            f'<td class="col-nowrap">{esc(s["coin_rate"])}</td>'
            f'<td>{esc(s["best_for"])}</td>'
            "</tr>"
        )

    tab_rows = []
    for t in PAGES_DATA["workbench_tabs"]:
        tab_rows.append(
            "<tr>"
            f'<td class="col-nowrap"><strong>{esc(t["tab"])}</strong></td>'
            f'<td>{esc(t["sub_sections"])}</td>'
            f'<td>{esc(t["tip"])}</td>'
            "</tr>"
        )

    next_strip = render_next_strip([
        (f"Free {cs['total_coins']} Coins" if cs["total_coins"] else "Codes Tracker", "Check Active Codes & Tickets", "/bento-off/codes/"),
        (f"{stats['events']['live_count']} Live Events", "Christmas 20-Tier Rewards", "/bento-off/events-and-themes/"),
        ("Living Tables", "Compare All 22 Game Passes", "/bento-off/gamepasses-and-tables/"),
        ("Starter Value", "49 R$ Bundle vs Passes Tool", "/bento-off/gamepasses-and-tables/?preset=starter-value#robux-calculator"),
    ])

    faq_html, faq_resolved = render_faq_section(page["faq"], stats)

    body = f"""
{render_crumb(page)}
<h1>{esc(page["h1"])}</h1>
<p class="bo-byline">
  <span>Heartopia.Life · Updated {esc(cs["as_of_long"])} · {esc(PAGES_DATA["patch_label"])}</span>
  <span class="bo-pill bo-pill-green">30-Item Cap</span>
  <span class="bo-pill">Pro Server: 300+ Stars</span>
</p>

<div class="bo-answer-box">
  <p class="bo-answer-lead"><strong>First 30 minutes checklist:</strong> follow these 6 steps to unlock free rewards, build 5-star bentos cleanly inside the 30-piece cap, and reach <strong>Pro Servers (1.5x Coins)</strong> fast.</p>
  <ol class="bo-steps">
    <li>{stats["beginner_step1"]}</li>
    <li>Open the <strong>Box</strong> tab first during packing: pick your container shape, outer/inside colors, and a matching <strong>Base Fill</strong> (such as Sakura Rice, Matcha Rice, or Spooky Rice) before placing food.</li>
    <li>Place 1-2 focal characters from <strong>Food &rarr; Rice</strong> plus <strong>Faces</strong>, then frame them with <strong>Liners &amp; Cups</strong> while keeping an eye on the <strong>30-piece cap</strong> at bottom-right.</li>
    <li>Check the bottom-left <strong>Christmas Season</strong> icon after every match to claim Snowflakes and climb the 20 tiers toward permanent holiday boxes.</li>
    <li>Use the bottom-left <strong>Invite +10%</strong> button when playing with friends to boost round Coin income.</li>
    <li>Once you hit <strong>300 Stars</strong>, switch via the top-left <strong>Server</strong> button to a <strong>Pro Server</strong> for <strong>1.5x Coins</strong>—and vote on every single bento so you never lose Stars.</li>
  </ol>
</div>

{next_strip}

<nav class="bo-toc" aria-label="On this page">
  <a href="#server-modes">Free, Pro &amp; Private Servers</a>
  <a href="#workbench-ui">5 Workbench Tabs &amp; Controls</a>
  <a href="#voting-ranks">1-5 Star Voting &amp; Chef Ranks</a>
  <a href="#bento-book">Bento Book &amp; Coin Farming</a>
  <a href="#common-mistakes">Common Mistakes</a>
  <a href="#faq">FAQ</a>
</nav>

<section class="bo-section" id="server-modes">
  <h2>Free, Pro &amp; Private Server Modes Explained</h2>
  <p>The December 30 <strong>New Servers!</strong> update added a top-left <strong>Server</strong> switcher so you can choose between four lobby styles or tap <strong>New server</strong> to hop into a fresher 13-player room.</p>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/events/event-new-servers.webp", "Official New Servers banner comparing Free, Pro, and Private Bento Off server modes", loading="eager")}
    <figcaption>Official New Servers breakdown: Free (no timer, all items unlocked to try), Pro (300+ Stars, 1.5x Coins), and Private (friends only).</figcaption>
  </figure>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th class="col-nowrap">Server Mode</th><th class="col-nowrap">Unlock Req.</th><th>Timer &amp; Voting Rules</th><th class="col-nowrap">Coin Rate</th><th>Best Use</th></tr></thead>
      <tbody>{"".join(server_rows)}</tbody>
    </table>
  </div>
  <div class="bo-callout">
    <strong>Pro Server warning:</strong> Pro Servers pay <strong>1.5x Coins</strong>, but voting is strictly enforced. Going AFK during the reveal phase deducts Stars for every missed vote—switch to a Free Server if you need to step away.
  </div>
</section>

{render_ad_slot("heartopia_in_content", False)}

<section class="bo-section" id="workbench-ui">
  <h2>5 Workbench Tabs, 30-Piece Limit &amp; Packing Controls</h2>
  <p>Each standard round starts with roughly a 4-minute clock (extendable by +30 seconds using a Time Ticket or 25 R$) and a right-side workbench split into five tabs. Bottom canvas buttons let you <strong>Undo</strong>, <strong>Zoom</strong>, inspect your <strong>Layer count</strong>, and track the <strong>0/30</strong> piece limit.</p>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th class="col-nowrap">Tab</th><th>Sub-Categories &amp; Options</th><th>Practical Packing Tip</th></tr></thead>
      <tbody>{"".join(tab_rows)}</tbody>
    </table>
  </div>
  <div class="bo-media-grid">
    <figure class="bo-figure">
      {img_tag("/assets/bento-off/frames/workbench-exclusives.webp", "Bento Off packing workbench showing the 5 tabs, 0/30 piece limit, +30 timer button, and Hanami Picnic Exclusives panel")}
      <figcaption>Top-right HUD (Shop, Bento Book, Trophy, Menu), +30s timer boost, and the 3 round-specific Theme Exclusives (9 R$ once or 99 R$ forever).</figcaption>
    </figure>
    <figure class="bo-figure">
      {img_tag("/assets/bento-off/frames/workbench-packing.webp", "Mid-round Hanami Picnic bento at 12/30 pieces showing layered bear rice, dango skewers, rose garnish, and heart macaron")}
      <figcaption>Mid-round packing at 12/30 pieces: notice the small colored dots on items that support recoloring.</figcaption>
    </figure>
  </div>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/frames/box-liners-done.webp", "Closed bear bento box waiting screen with Invite +10% Coins prompt, Keep packing button, and Box Base Fill plus Liners & Cups")}
    <figcaption>After tapping Done!, your box closes while other chefs finish—click Keep packing anytime before 0:00 to reopen and tweak pieces.</figcaption>
  </figure>
</section>

{render_ad_slot("heartopia_in_content_2", False)}

<section class="bo-section" id="voting-ranks">
  <h2>1-5 Star Voting, Living Tables &amp; Chef Ranks</h2>
  <div class="bo-prose">
    <p>When the packing timer ends, every player's bento box opens one by one on its equipped table. The lobby votes <strong>1 to 5 stars</strong> and sends live reaction emotes on the right side of the screen. Winning rounds and earning high star totals pushes you up the <strong>Weekly Leaderboard</strong> and unlocks higher <strong>Chef Ranks</strong>.</p>
    <p>If you own a <a href="/bento-off/gamepasses-and-tables/?cat=Living+Table#passes-table">Living Table</a> (or one of the 4 Coin-purchasable Custom Tables), the entire server sees your backdrop during your reveal—and voters can tap animated companions like the sleepy cat, baby otter, or Shiba puppy while scoring.</p>
  </div>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/frames/voting-otter-table.webp", "Bento Off voting reveal phase showing a Fruit Party bento on the interactive Otter Beach Living Table with 1 to 5 star rating buttons")}
    <figcaption>Reveal and voting phase on the Otter Beach Living Table (149 R$, or 299 R$ inside Fluffy Friends Tables).</figcaption>
  </figure>
</section>

<section class="bo-section" id="bento-book">
  <h2>Bento Book &amp; Fastest Coin Progression</h2>
  <div class="bo-prose">
    <p>Open the green <strong>Bento Book</strong> icon in the top-right HUD to save your favorite lunch designs and track new boxes and ingredients as you collect them. For pure Coin growth without spending Robux:</p>
    <ol class="bo-steps">
      <li>Stack <strong>Pro Server (1.5x Coins)</strong> as soon as you reach 300 Stars.</li>
      <li>Play with friends via the bottom-left <strong>Invite +10%</strong> prompt for round bonus Coins.</li>
      <li>Claim all <strong>Christmas Season 2026</strong> quest rewards before January 6 so you unlock free boxes and holiday food pieces instead of buying substitutes.</li>
      <li>Model optional multipliers like <strong>2x Coins (149 R$)</strong> or <strong>VIP Pass (+25% Coins)</strong> inside our <a href="/bento-off/gamepasses-and-tables/#robux-calculator">Robux &amp; Coin Calculator</a>.</li>
    </ol>
  </div>
</section>

<section class="bo-section" id="common-mistakes">
  <h2>Common Beginner Mistakes to Avoid</h2>
  <ul class="bo-steps">
    <li><strong>Leaving the base box empty:</strong> Plain empty trays look unfinished next to filled bases. Pick a Base Fill (White Rice, Sakura Rice, Matcha Rice, Curry, or Lettuce Bed) and a Liner or Cup first.</li>
    <li><strong>Spamming 30 tiny pieces too early:</strong> Hitting 30/30 leaves no room for nori eyes or blush accents that give your bento a clear focal face.</li>
    <li><strong>Buying standalone Rainbow Steam for 49 R$:</strong> Starter Bundle costs the exact same 49 R$ and includes Rainbow Steam plus a box, 1,000 Coins, and both Tickets.</li>
    <li><strong>Going AFK in Pro Servers:</strong> Missing votes in Pro Servers actively deducts Stars.</li>
  </ul>
</section>

{render_ad_slot("heartopia_in_content_3", False)}
{faq_html}
{render_related("beginner-guide", stats)}
"""
    return body, faq_resolved


def render_events_body(page: dict, stats: dict) -> tuple[str, list[dict]]:
    es = stats["events"]
    theme_cats = sorted({t["category"] for t in PAGES_DATA["verified_themes"]})
    cat_opts = '<option value="all">All Categories</option>' + "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in theme_cats
    )

    theme_rows = []
    for idx, t in enumerate(PAGES_DATA["verified_themes"]):
        theme_rows.append(
            f'<tr data-row data-order="{idx}" data-cat="{esc(t["category"])}" data-sub="{esc(t["source"])}" data-name="{esc(t["theme"])}">'
            f'<td><strong>{esc(t["theme"])}</strong></td>'
            f'<td class="col-nowrap">{esc(t["category"])}</td>'
            f'<td class="col-nowrap">{esc(t["release"])}</td>'
            f'<td>{esc(t["design_tip"])}</td>'
            '</tr>'
        )

    event_cards = []
    for ev in es["all"]:
        bullets = "".join(f"<li>{esc(h)}</li>" for h in ev["highlights"])
        st_cls = "bo-pill-green" if ev["status"] == "Live" else ""
        if ev["status"] == "Upcoming":
            time_pill = f"Starts {ev['start_utc']}"
        elif ev["status"] == "Ended":
            time_pill = f"Ended {ev['end_utc']}"
        else:
            time_pill = f"Ends {ev['end_utc']}"
        event_cards.append(
            f'<article class="bo-card" id="{esc(ev["id"])}">'
            f'{img_tag(ev["banner"], ev["banner_alt"], cls="bo-banner")}'
            f'<span class="bo-pill {st_cls}">{esc(ev["status"])}</span> '
            f'<span class="bo-pill bo-pill-red">{esc(ev["category"])}</span> '
            f'<span class="bo-pill">{esc(time_pill)}</span>'
            f'<h3 style="margin-top:10px">{esc(ev["title"])} — {esc(ev["subtitle"])}</h3>'
            f'<ul class="bo-steps">{bullets}</ul>'
            '</article>'
        )

    kitsune_passes = [p for p in PAGES_DATA["game_passes"] if p["slug"].startswith("kitsune-")]
    kitsune_rows = []
    kitsune_live = stats["kitsune_live"]
    for kp in kitsune_passes:
        kp_price = f'{kp["price"]} R$' if (kitsune_live and kp.get("price") is not None) else "TBD"
        kp_pill_cls = "bo-pill-green" if (kitsune_live and kp.get("for_sale")) else ""
        kp_status = f'Live ({kp_price})' if (kitsune_live and kp.get("for_sale")) else "Off-Sale (Upcoming)"
        kitsune_rows.append(
            "<tr>"
            f'<td><div class="bo-icon-cell">{img_tag(kp["icon"], "", cls="bo-pass-icon")}<strong>{esc(kp["name"])}</strong></div></td>'
            f'<td>{esc(kp["official_desc"])}</td>'
            f'<td class="col-nowrap">{esc(kp_price)}</td>'
            f'<td class="col-nowrap"><span class="bo-pill {kp_pill_cls}">{esc(kp_status)}</span></td>'
            "</tr>"
        )
    kitsune_heading = "Kitsune Shrine Catalog (Now Live as of Jan 2, 2027)" if kitsune_live else "Kitsune Shrine Catalog Preview"
    kitsune_intro = (
        'All three Kitsune passes went live in Sticker Desk Studio\'s official Roblox store on January 2, 2027 (06:20 UTC). '
        'Buying <strong>Kitsune Set (249 R$)</strong> bundles both Kitsune Bundle (149 R$) and Kitsune Shrine Table (149 R$), '
        'saving <strong>49 R$</strong> compared with purchasing them separately (298 R$). Compare them in the '
        '<a href="/bento-off/gamepasses-and-tables/#robux-calculator">Robux Budget Calculator</a>.'
        if kitsune_live
        else 'Kitsune catalog passes are tracked below and will unlock pricing in the <a href="/bento-off/gamepasses-and-tables/#robux-calculator">Robux Budget Calculator</a> once released.'
    )

    next_strip = render_next_strip([
        ("Holiday Code", "Claim Active Codes & Tickets", "/bento-off/codes/"),
        ("All 22 Passes", "Snow Crystal & Kitsune Catalog", "/bento-off/gamepasses-and-tables/"),
        ("Pro Farming", "Free vs Pro Server Guide", "/bento-off/beginner-guide/#server-modes"),
        ("Living Tables", "Filter All 7 Live Tables", "/bento-off/gamepasses-and-tables/?cat=Living+Table#passes-table"),
    ])

    faq_html, faq_resolved = render_faq_section(page["faq"], stats)

    body = f"""
{render_crumb(page)}
<h1>{esc(page["h1"])}</h1>
<p class="bo-byline">
  <span>Heartopia.Life · Updated {esc(stats["codes"]["as_of_long"])} · {esc(PAGES_DATA["patch_label"])}</span>
  <span class="bo-pill bo-pill-red">{es["live_count"]} Live / {es["total_count"]} Tracked Events</span>
  <span class="bo-pill bo-pill-green">12 Named Themes + 1 Custom Example</span>
</p>

<div class="bo-answer-box" data-filter-root id="themes-table">
  <p class="bo-answer-lead"><strong>{es["live_count"]} of {es["total_count"]} tracked Bento Off! events are active as of {esc(stats["codes"]["as_of_date"])}</strong> ({esc(stats["events_lead_clauses"])}). Search and filter our 12 verified named themes plus 1 custom-prompt example below.</p>
  <div class="bo-filter-bar">
    <div class="bo-field">
      <label for="theme-search">Search Verified Themes</label>
      <input id="theme-search" type="search" placeholder="e.g. Gingerbread, Hanami, Cat, Ice..." data-filter-search>
    </div>
    <div class="bo-field">
      <label for="theme-cat">Filter by Category</label>
      <select id="theme-cat" data-filter-cat>{cat_opts}</select>
    </div>
    <div class="bo-field">
      <label for="theme-sort">Sort Order</label>
      <select id="theme-sort" data-filter-sort>
        <option value="default">Featured Order</option>
        <option value="name-asc">Theme Name (A-Z)</option>
      </select>
    </div>
  </div>
  <div class="bo-filter-meta">
    <span data-filter-count aria-live="polite">Showing {stats["theme_count"]} of {stats["theme_count"]} entries</span>
    <button type="button" class="bo-preset-btn" data-filter-reset>Reset Filters</button>
  </div>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th>Verified Theme</th><th class="col-nowrap">Category</th><th class="col-nowrap">Added / Pool</th><th>High-Scoring Bento Strategy</th></tr></thead>
      <tbody>
        {"".join(theme_rows)}
        <tr data-filter-empty hidden><td colspan="4">No matching verified themes found. Clear your search or reset the category filter.</td></tr>
      </tbody>
    </table>
  </div>
</div>

{next_strip}

<nav class="bo-toc" aria-label="On this page">
  <a href="#live-events">Tracked Official Events</a>
  <a href="#christmas-season-2026">Christmas Season 2026</a>
  <a href="#snow-crystal-week">Snow Crystal Week</a>
  <a href="#kitsune-preview">Kitsune Shrine Catalog (Live)</a>
  <a href="#faq">FAQ</a>
</nav>

<section class="bo-section" id="live-events">
  <h2>Tracked Official Events &amp; Exact UTC End Times ({es["live_count"]} Live)</h2>
  <p>Every window and reward list below is pulled directly from Sticker Desk Studio's Roblox Virtual Events feed for Universe <code>10787410522</code> and checked to the second in UTC.</p>
  <div class="bo-card-grid">{"".join(event_cards)}</div>
</section>

{render_ad_slot("heartopia_in_content", False)}

<section class="bo-section" id="theme-tickets-events">
  <h2>Using Theme Tickets During Seasonal Events</h2>
  <div class="bo-prose">
    <p>Across the base 50+ prompts plus 3 Christmas themes, 2 Snow Crystal themes, and 12 Custom Tables themes, waiting for a specific prompt randomly can take dozens of rounds. If you want to test a seasonal bento design or complete a specific look, spend a <a href="/bento-off/codes/#tickets-explained">Theme Ticket</a> in the right-hand <strong>Next Theme</strong> panel—or practice freely with zero timer inside a <a href="/bento-off/beginner-guide/#server-modes">Free Server</a>.</p>
  </div>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/frames/next-theme-ticket.webp", "Zoo Day voting screen showing the Next Theme selector with Pick Free x1 using a Theme Ticket")}
    <figcaption>Next Theme selector during voting: pick any prompt from the pool or write a custom prompt for free with a Theme Ticket.</figcaption>
  </figure>
</section>

{render_ad_slot("heartopia_in_content_2", False)}

<section class="bo-section" id="kitsune-preview">
  <h2>{esc(kitsune_heading)}</h2>
  <p>{kitsune_intro}</p>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th>Kitsune Catalog Entry</th><th>Official Catalog Description</th><th class="col-nowrap">Price</th><th class="col-nowrap">Status</th></tr></thead>
      <tbody>{"".join(kitsune_rows)}</tbody>
    </table>
  </div>
</section>

{render_ad_slot("heartopia_in_content_3", False)}
{faq_html}
{render_related("events-and-themes", stats)}
"""
    return body, faq_resolved


def render_passes_body(page: dict, stats: dict) -> tuple[str, list[dict]]:
    passes = PAGES_DATA["game_passes"]
    cats = []
    for p in passes:
        if p["category"] not in cats:
            cats.append(p["category"])
    cat_opts = '<option value="all">All Categories (22)</option>' + "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in cats
    )

    pass_rows = []
    for idx, p in enumerate(passes):
        price_num = p["price"] if p["price"] is not None else 99999
        price_label = f'{p["price"]} R$' if p["price"] is not None else "TBD (Off-Sale)"
        status_key = "live" if p.get("for_sale") else "upcoming"
        tier_cls = "bo-pill-green" if p["tier"] == "S" else ("bo-pill-red" if p["tier"] == "C" else "")
        pass_rows.append(
            f'<tr data-row data-order="{idx}" data-cat="{esc(p["category"])}" data-sub="{status_key}" '
            f'data-price="{price_num}" data-name="{esc(p["name"])}" data-slug="{esc(p["slug"])}">'
            f'<td><div class="bo-icon-cell">{img_tag(p["icon"], "", cls="bo-pass-icon")}<div><strong>{esc(p["name"])}</strong><br><span style="font-size:0.82rem;color:var(--bo-muted)">{esc(p["category"])}</span></div></div></td>'
            f'<td class="col-nowrap"><strong>{esc(price_label)}</strong></td>'
            f'<td class="col-nowrap"><span class="bo-pill {tier_cls}">{esc(p["tier"])}</span></td>'
            f'<td>{esc(p["official_desc"])}</td>'
            f'<td>{esc(p["verdict"])}</td>'
            '</tr>'
        )

    pick_boxes = []
    for p in passes:
        if not p.get("for_sale"):
            continue
        pick_boxes.append(
            f'<label class="bo-pick-item">'
            f'<input type="checkbox" data-pass-slug="{esc(p["slug"])}" data-pass-price="{int(p["price"])}">'
            f'<span><strong>{esc(p["name"])}</strong> ({int(p["price"])} R$)</span>'
            '</label>'
        )

    next_strip = render_next_strip([
        ("Free Coins First", "Check Active Codes & Tickets", "/bento-off/codes/"),
        ("Try Free First", "Test All Items in Free Server", "/bento-off/beginner-guide/#server-modes"),
        ("Snow Crystal", "Event Ends Jan 2 11:00:49 UTC", "/bento-off/events-and-themes/#snow-crystal-week"),
        ("Kitsune Live", "Set (249 R$) Saves 49 R$", "/bento-off/events-and-themes/#kitsune-preview"),
    ])

    faq_html, faq_resolved = render_faq_section(page["faq"], stats)

    body = f"""
{render_crumb(page)}
<h1>{esc(page["h1"])}</h1>
<p class="bo-byline">
  <span>Heartopia.Life · Updated {esc(stats["codes"]["as_of_long"])} · {esc(PAGES_DATA["patch_label"])}</span>
  <span class="bo-pill bo-pill-green">{stats["active_pass_count"]} Live ({stats["total_robux_str"]} R$ Total)</span>
  <span class="bo-pill">Kitsune Set Live (249 R$)</span>
</p>

<div class="bo-answer-box" data-filter-root id="passes-table">
  <p class="bo-answer-lead"><strong>Top buys first:</strong> grab <strong>Starter Bundle (49 R$)</strong> before anything else (it includes 49 R$ Rainbow Steam plus Picnic Basket, 1,000 Coins, and both Tickets), then <strong>Exclusives Pass (99 R$)</strong> if you play 12+ rounds (breaks even at 11). Filter all {stats["total_pass_count"]} official Roblox passes below.</p>
  <div class="bo-filter-bar">
    <div class="bo-field">
      <label for="pass-search">Search Game Passes</label>
      <input id="pass-search" type="search" placeholder="e.g. Starter, Otter, VIP, Kitsune..." data-filter-search>
    </div>
    <div class="bo-field">
      <label for="pass-cat">Category</label>
      <select id="pass-cat" data-filter-cat>{cat_opts}</select>
    </div>
    <div class="bo-field">
      <label for="pass-sort">Sort &amp; Availability</label>
      <select id="pass-sort" data-filter-sort>
        <option value="default">Recommended Order</option>
        <option value="price-asc">Price: Low to High</option>
        <option value="price-desc">Price: High to Low</option>
        <option value="name-asc">Name (A-Z)</option>
      </select>
    </div>
  </div>
  <div class="bo-filter-meta">
    <span data-filter-count aria-live="polite">Showing {stats["total_pass_count"]} of {stats["total_pass_count"]} entries</span>
    <button type="button" class="bo-preset-btn" data-filter-reset>Reset Filters</button>
  </div>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th>Game Pass</th><th class="col-nowrap">Price</th><th class="col-nowrap">Value</th><th>Official Description</th><th>Buying Verdict</th></tr></thead>
      <tbody>
        {"".join(pass_rows)}
        <tr data-filter-empty hidden><td colspan="5">No matching Game Passes found. Reset filters to view all {stats["total_pass_count"]} official catalog entries.</td></tr>
      </tbody>
    </table>
  </div>
</div>

{next_strip}

<nav class="bo-toc" aria-label="On this page">
  <a href="#robux-calculator">Robux &amp; Coin Calculator</a>
  <a href="#bundle-traps">Bundle Traps to Avoid</a>
  <a href="#living-tables-guide">Living Tables vs Coin Tables</a>
  <a href="#exclusives-math">Exclusives Pass Math</a>
  <a href="#faq">FAQ</a>
</nav>

<section class="bo-section" id="robux-calculator" data-bo-calculator>
  <h2>Interactive Robux Budget &amp; Coin Multiplier Planner</h2>
  <p>Select passes or load a preset to check bundle overlaps, calculate Exclusives Pass breakeven, and compare Coin multiplier bounds. Click <strong>Copy Share Link</strong> to share your exact setup via URL—zero cookies or local storage used.</p>
  <div class="bo-preset-row" aria-label="Quick presets">
    <button type="button" class="bo-preset-btn" data-calc-preset="starter-value">Starter Value (148 R$)</button>
    <button type="button" class="bo-preset-btn" data-calc-preset="budget-250">Creative Core (247 R$)</button>
    <button type="button" class="bo-preset-btn" data-calc-preset="coin-grinder">Coin Grinder (348 R$)</button>
    <button type="button" class="bo-preset-btn" data-calc-preset="living-tables">All 6 Living Tables (598 R$)</button>
  </div>
  <div class="bo-calc-grid">
    <div class="bo-calc-panel">
      <h3>1. Choose Passes &amp; Play Settings</h3>
      <div class="bo-filter-bar" style="margin-top:8px">
        <div class="bo-field">
          <label for="calc-server">Server Type</label>
          <select id="calc-server" data-calc-server>
            <option value="standard">Standard Public (1.0x)</option>
            <option value="pro">Pro Server 300+ Stars (1.5x)</option>
          </select>
        </div>
        <div class="bo-field">
          <label for="calc-friends">Friend Invite Bonus</label>
          <select id="calc-friends" data-calc-friends>
            <option value="yes">With Friends (+10%)</option>
            <option value="no">Solo Lobby (+0%)</option>
          </select>
        </div>
        <div class="bo-field">
          <label for="calc-rounds">Planned Rounds (Exclusives)</label>
          <input id="calc-rounds" type="number" min="1" max="200" value="20" data-calc-rounds>
        </div>
      </div>
      <div class="bo-pick-grid">{"".join(pick_boxes)}</div>
    </div>
    <div class="bo-calc-summary">
      <h3>2. Live Budget &amp; Savings Summary</h3>
      <div class="bo-stat-row"><span>Total Robux Cost</span><strong data-out-robux>148 R$</strong></div>
      <div class="bo-stat-row"><span>Passes Selected</span><strong data-out-count>2 selected</strong></div>
      <div class="bo-stat-row"><span>Exclusives vs 9 R$/round</span><strong data-out-excl>20 rounds x 9 R$ = 180 R$ (Exclusives Pass saves 81 R$)</strong></div>
      <div class="bo-stat-row"><span>Coin Multiplier (Additive scenario)</span><strong data-out-mult-add>1.10x</strong></div>
      <div class="bo-stat-row"><span>Coin Multiplier (Multiplicative scenario)</span><strong data-out-mult-mul>1.10x</strong></div>
      <div class="bo-alert-box" data-out-warnings aria-live="polite">No bundle overlaps detected.</div>
      <p style="font-size:0.78rem;color:#eadbc3;margin:10px 0 0">Scenario note: Sticker Desk Studio has not published its internal Coin stacking formula. Both modelled bounds assume 2x Coins doubles the combined bonus multiplier—Additive: (1 + bonuses) x 2 (max 3.70x); Multiplicative: product of bonuses x 2 (max 4.13x).</p>
      <div class="bo-share-row">
        <button type="button" class="bo-btn bo-btn-primary" data-calc-share>Copy Share Link</button>
        <button type="button" class="bo-btn bo-btn-light" data-calc-reset>Clear All</button>
      </div>
      <p style="font-size:0.82rem;color:#9be7c8;margin:8px 0 0" data-calc-share-status aria-live="polite"></p>
    </div>
  </div>
</section>

{render_ad_slot("heartopia_in_content", False)}

<section class="bo-section" id="bundle-traps">
  <h2>Four Robux Bundle Traps to Avoid</h2>
  <div class="bo-table-wrap">
    <table class="bo-table">
      <thead><tr><th>Avoid Buying</th><th>Buy Instead</th><th class="col-nowrap">Exact Savings</th><th>Why</th></tr></thead>
      <tbody>
        <tr>
          <td>Standalone <strong>Rainbow Steam</strong> (49 R$)</td>
          <td><strong>Starter Bundle</strong> (49 R$)</td>
          <td class="col-nowrap">Free Box + 1,000 Coins + 2 Tickets</td>
          <td>Same 49 R$ price, and Starter Bundle already bundles Rainbow Steam inside.</td>
        </tr>
        <tr>
          <td><strong>Kitsune Bundle</strong> (149 R$) + <strong>Kitsune Shrine Table</strong> (149 R$) separately</td>
          <td><strong>Kitsune Set</strong> (249 R$)</td>
          <td class="col-nowrap">Save 49 R$ (vs 298 R$)</td>
          <td>Kitsune Set (live Jan 2, 2027) includes both the Kitsune box + 8 exclusive pieces and the living Kitsune Shrine Table.</td>
        </tr>
        <tr>
          <td>2-3 single pet tables (Cat Cafe / Otter Beach / Sakura Picnic at 149 R$ each)</td>
          <td><strong>Fluffy Friends Tables</strong> (299 R$)</td>
          <td class="col-nowrap">Save 148 R$ (vs 447 R$)</td>
          <td>2 single tables cost 298 R$—paying 1 R$ more unlocks the full 3-table set.</td>
        </tr>
        <tr>
          <td>2-3 single fairytale tables (Princess Vanity / Fairy Tea Garden / Cozy Melody at 149 R$ each)</td>
          <td><strong>Fairytale Tables</strong> (299 R$)</td>
          <td class="col-nowrap">Save 148 R$ (vs 447 R$)</td>
          <td>Exact same 299 R$ bundle discount compared with 447 R$ separately.</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>

{render_ad_slot("heartopia_in_content_2", False)}

<section class="bo-section" id="living-tables-guide">
  <h2>Living Tables vs. Free Coin Tables &amp; VIP Royal Tables</h2>
  <div class="bo-prose">
    <p>Custom Tables appear underneath your bento whenever the lobby votes on your lunchbox. You do not need Robux to upgrade from the default desk: the December 29 Custom Tables update added <strong>4 tables purchasable with Coins</strong>, plus <strong>2 royal tables</strong> included inside the 199 R$ VIP Pass. Paid Living Tables add interactive companions voters can tap during scoring.</p>
  </div>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/events/event-custom-tables.webp", "Official Custom Tables lineup showing all 6 interactive Living Tables: Cat Cafe, Princess Vanity, Otter Beach, Cozy Melody, Sakura Picnic, and Fairy Tea Garden")}
    <figcaption>All 6 live interactive Living Tables from the Custom Tables update (3 in Fluffy Friends Tables, 3 in Fairytale Tables).</figcaption>
  </figure>
</section>

<section class="bo-section" id="exclusives-math">
  <h2>Exclusives Pass (99 R$) Breakeven Math</h2>
  <div class="bo-prose">
    <p>Every round highlights <strong>3 Theme Exclusives</strong> tailored to the active prompt (for example, Sakura Tree, Smiling Hanami Dango, and Sakura Mochi Bloom during Hanami Picnic). Unlocking them for one match costs <strong>9 R$</strong>, whereas the permanent <strong>Exclusives Pass</strong> costs <strong>99 R$</strong>—breaking even on your <strong>11th round</strong> (99 R$ vs 99 R$) and saving 9 R$ on every round from round 12 onward.</p>
  </div>
  <figure class="bo-figure">
    {img_tag("/assets/bento-off/frames/workbench-exclusives.webp", "Hanami Picnic Exclusives panel comparing 9 Robux for This round against 99 Robux for Every round")}
    <figcaption>In-game Theme Exclusives panel showing the 9 R$ single-round option beside the permanent 99 R$ Exclusives Pass.</figcaption>
  </figure>
</section>

{render_ad_slot("heartopia_in_content_3", False)}
{faq_html}
{render_related("gamepasses-and-tables", stats)}
"""
    return body, faq_resolved


def render_about_body(page: dict, stats: dict) -> tuple[str, list[dict]]:
    body = f"""
{render_crumb(page)}
<h1>{esc(page["h1"])}</h1>
<p class="bo-byline"><span>Heartopia.Life · Updated {esc(stats["codes"]["as_of_long"])} · Zero-Ad Trust Page</span></p>

<section class="bo-section">
  <h2>Independent Fan Guide Statement</h2>
  <div class="bo-prose">
    <p>This Bento Off! Guide Hub (<code>heartopia.life/bento-off/</code>) is an independent, unofficial player resource maintained by the Heartopia.Life editorial team. We are not affiliated with, sponsored by, or endorsed by <strong>{esc(PAGES_DATA["developer"])}</strong> or Roblox Corporation. All game titles, icons, and in-game visuals belong to their respective owners.</p>
  </div>
</section>

<section class="bo-section">
  <h2>How We Verify Bento Off! Facts</h2>
  <div class="bo-prose">
    <p>Every guide in this section is compiled from verifiable primary sources rather than rumor lists:</p>
    <ul class="bo-steps">
      <li><strong>Official Roblox APIs:</strong> Place ID <code>126847746773315</code> / Universe ID <code>10787410522</code> experience description, live Virtual Events feed (Christmas Season 2026, Snow Crystal Week, Custom Tables, New Servers), and full Game Passes catalog (22 entries).</li>
      <li><strong>Gameplay Frame Checks:</strong> In-game UI screenshots are inspected to confirm real button paths (<code>Shop &rarr; Codes</code>), workbench tabs, the 30-piece box limit, and in-round pricing (9 R$ vs 99 R$ Exclusives, 25 R$ +30s Time Ticket, 49 R$ Theme Ticket).</li>
      <li><strong>Explicit Limits:</strong> When the developer has not published an internal formula (such as exact additive vs. multiplicative Coin multiplier stacking), our guides state that boundary clearly instead of guessing.</li>
    </ul>
    <p>Current verified patch baseline: <strong>{esc(PAGES_DATA["patch_label"])}</strong>.</p>
  </div>
</section>

<section class="bo-section">
  <h2>What This Hub Covers</h2>
  <ul class="bo-steps">
    <li><a href="/bento-off/codes/">Active Codes &amp; Ticket Guide</a> — official codes, copy buttons, and wrong-game code warnings.</li>
    <li><a href="/bento-off/beginner-guide/">Beginner &amp; Server Modes Guide</a> — workbench tabs, 30-item cap, Free/Pro/Private server rules, and voting.</li>
    <li><a href="/bento-off/events-and-themes/">Events, Christmas Season &amp; Themes</a> — live UTC event windows, verified theme filter, and live Kitsune catalog tracking.</li>
    <li><a href="/bento-off/gamepasses-and-tables/">All 22 Game Passes &amp; Robux Calculator</a> — searchable pass catalog, bundle overlap alerts, and URL-shareable planner.</li>
  </ul>
  <p>Spotted an expired code or a new theme? Reach us via <a href="/bento-off/contact/">Contact &amp; Corrections</a>.</p>
</section>
"""
    return body, []


def render_contact_body(page: dict, stats: dict) -> tuple[str, list[dict]]:
    email = PAGES_DATA["contact_email"]
    body = f"""
{render_crumb(page)}
<h1>{esc(page["h1"])}</h1>
<p class="bo-byline"><span>Heartopia.Life · Updated {esc(stats["codes"]["as_of_long"])} · Zero-Ad Trust Page</span></p>

<section class="bo-section">
  <h2>Editorial Inbox for Bento Off! Updates</h2>
  <div class="bo-prose">
    <p>If a Bento Off! code expires, a new Sticker Desk Studio seasonal update launches, or Game Pass pricing changes, email our editorial team directly:</p>
    <p><a class="bo-btn bo-btn-secondary" href="mailto:{esc(email)}?subject=Bento%20Off%20Guide%20Correction">{esc(email)}</a></p>
  </div>
</section>

<section class="bo-section">
  <h2>Helpful Details to Include in Your Message</h2>
  <ul class="bo-steps">
    <li><strong>Code reports:</strong> The exact code string, the in-game message you saw in <code>Shop &rarr; Codes</code>, and the date you tested it.</li>
    <li><strong>Theme or event updates:</strong> The exact theme name or Roblox Event title and any new free box or reveal rewards.</li>
    <li><strong>Game Pass or Coin table changes:</strong> The pass name, new Robux or Coin price, and whether a bundle went on or off sale.</li>
    <li><strong>Page corrections:</strong> The URL under <code>heartopia.life/bento-off/</code> and the specific line that needs updating.</li>
  </ul>
  <p>Please do not send Roblox account passwords or personal billing details. For site-wide privacy details, review the <a href="/privacy/#bento-off">Heartopia.Life Privacy Policy</a> or return to the <a href="/bento-off/">Bento Off! Guide Hub</a>.</p>
</section>
"""
    return body, []


def build_page_html(page: dict, stats: dict, theme_v: str, hub_v: str, app_v: str) -> str:
    slug = page["slug"]
    is_plain = bool(page.get("plain"))
    title = fmt_text(page["title"], stats)
    desc = fmt_text(page["description"], stats)
    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    if slug == "":
        main_body, faq_resolved = render_hub_body(page, stats)
    elif slug == "codes":
        main_body, faq_resolved = render_codes_body(page, stats)
    elif slug == "beginner-guide":
        main_body, faq_resolved = render_beginner_body(page, stats)
    elif slug == "events-and-themes":
        main_body, faq_resolved = render_events_body(page, stats)
    elif slug == "gamepasses-and-tables":
        main_body, faq_resolved = render_passes_body(page, stats)
    elif slug == "about":
        main_body, faq_resolved = render_about_body(page, stats)
    elif slug == "contact":
        main_body, faq_resolved = render_contact_body(page, stats)
    else:
        raise ValueError(f"Unknown slug: {slug}")

    ld_blocks = []
    if slug:
        crumb_ld = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Bento Off! Hub", "item": SITE + "/bento-off/"},
                {"@type": "ListItem", "position": 2, "name": page["h1"], "item": canonical},
            ],
        }
        ld_blocks.append(f'<script type="application/ld+json">{json_ld_dump(crumb_ld)}</script>')
    if faq_resolved:
        faq_ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": item["q"],
                    "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
                }
                for item in faq_resolved
            ],
        }
        ld_blocks.append(f'<script type="application/ld+json">{json_ld_dump(faq_ld)}</script>')

    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    ad_units_block = "" if is_plain else f"\n{AD_UNITS}"
    hub_css_link = f'\n  <link rel="stylesheet" href="/assets/bento-off/hub.css?v={hub_v}">' if slug == "" else ""
    body_cls = "bento-off-theme bento-off-hub" if slug == "" else "bento-off-theme bento-off-guide"

    html_doc = (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '  <meta charset="UTF-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'  <title>{esc(title)}</title>\n'
        f'  <meta name="description" content="{esc(desc)}">\n'
        f'  <link rel="canonical" href="{esc(canonical)}">\n'
        '  <link rel="icon" href="/favicon.ico" sizes="any">\n'
        '  <link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '  <link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
        '  <meta property="og:type" content="website">\n'
        f'  <meta property="og:title" content="{esc(title)}">\n'
        f'  <meta property="og:description" content="{esc(desc)}">\n'
        f'  <meta property="og:url" content="{esc(canonical)}">\n'
        f'  <meta property="og:image" content="{esc(og_img)}">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        f'  <link rel="stylesheet" href="/assets/bento-off/theme.css?v={theme_v}">{hub_css_link}\n'
        f'  {head_scripts}\n'
        + ("".join(f"  {b}\n" for b in ld_blocks))
        + '</head>\n'
        f'<body class="{body_cls}" data-format="{esc(page["format"])}">\n'
        f'{render_header(slug)}\n'
        f'<main id="main-content" class="bo-main">\n'
        f'{main_body.strip()}\n'
        '</main>\n'
        f'{render_footer(stats)}\n'
        f'<script defer src="/assets/bento-off/app.js?v={app_v}"></script>{ad_units_block}\n'
        '</body>\n'
        '</html>\n'
    )
    return html_doc.replace("\r\n", "\n")


def run_self_test() -> None:
    pages_by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    tv, hv, av = "00000000", "00000000", "00000000"

    # 1. Historical replay before Dec 23 -> 0 codes + Upcoming events, full HTML check (zero Jan 2 date leakage)
    st0 = compute_stats(PAGES_DATA, CODES_DATA, parse_iso_utc("2026-12-20T00:00:00Z"))
    assert st0["codes"]["active_count"] == 0 and st0["codes"]["total_coins"] == 0
    assert st0["events"]["live_count"] == 0 and st0["events"]["ended_count"] == 0
    html0_all = {slug: build_page_html(page, st0, tv, hv, av) for slug, page in pages_by_slug.items()}
    for slug, page_html in html0_all.items():
        assert "January 2, 2027" not in page_html, f"Stale Jan 2 date leaked into {slug or 'hub'}"
        assert "Checked 2026-12-20" in page_html, f"Footer as_of date missing in {slug or 'hub'}"
        if slug == "":
            assert "Updated 2026-12-20" in page_html, "Hub hero badge did not reflect as_of date"
        else:
            assert "Updated December 20, 2026" in page_html, f"Byline as_of date missing in {slug}"
    html0_codes = html0_all["codes"]
    html0_beg = html0_all["beginner-guide"]
    html0_ev = html0_all["events-and-themes"]
    assert "500 Code Coins" not in html0_codes and "Redeem all 2" not in html0_codes
    assert "0 active codes" in html0_codes.lower()
    assert "as of December 20, 2026" in html0_codes
    assert "marked expired as of December 20, 2026" in html0_codes
    assert "500 Coins" not in html0_beg
    assert ">Upcoming<" in html0_ev
    assert "Christmas Season 2026 starts 2026-12-23" in html0_ev
    assert "Snow Crystal Week starts 2026-12-26" in html0_ev
    assert "Snow Crystal Week ended" not in html0_ev
    assert "Starts 2026-12-23 00:00:13 UTC" in html0_ev

    # 2. Current state Jan 2 00:00 UTC -> 2 active codes (500 Coins), 4 live events
    st2 = compute_stats(PAGES_DATA, CODES_DATA, parse_iso_utc("2027-01-02T00:00:00Z"))
    assert st2["codes"]["active_count"] == 2 and st2["codes"]["total_coins"] == 500
    assert st2["events"]["live_count"] == 4
    html2_codes = build_page_html(pages_by_slug["codes"], st2, tv, hv, av)
    assert "500 Code Coins" in html2_codes and "BENTO and XMAS26" in html2_codes

    # 3. Synthetic 1-code expiry state -> XMAS26 expired, BENTO active (300 Coins), full HTML check
    syn = copy.deepcopy(CODES_DATA)
    syn["codes"][1]["expires_at"] = "2027-01-06T00:00:13Z"
    st1 = compute_stats(PAGES_DATA, syn, parse_iso_utc("2027-01-07T00:00:00Z"))
    assert st1["codes"]["active_count"] == 1 and st1["codes"]["expired_count"] == 1 and st1["codes"]["total_coins"] == 300
    html1_codes = build_page_html(pages_by_slug["codes"], st1, tv, hv, av)
    assert "300 Code Coins" in html1_codes and "500 Code Coins" not in html1_codes
    assert "Redeem BENTO inside Shop" in html1_codes
    assert "as of January 7, 2027" in html1_codes

    # 4. Event exact-millisecond UTC boundary check:
    #    At 11:00:49.200Z (before .476Z) Snow Crystal Week is still Live; at 12:00:00Z it is Ended
    st_pre = compute_stats(PAGES_DATA, CODES_DATA, parse_iso_utc("2027-01-02T11:00:49.200+00:00"))
    assert st_pre["events"]["live_count"] == 4, f"Millisecond boundary failed: {st_pre['events']['live_count']}"
    st_ev = compute_stats(PAGES_DATA, CODES_DATA, parse_iso_utc("2027-01-02T12:00:00Z"))
    assert st_ev["events"]["live_count"] == 3 and st_ev["events"]["ended_count"] == 1
    html_ev = build_page_html(pages_by_slug["events-and-themes"], st_ev, tv, hv, av)
    assert "3 Live / 4 Tracked Events" in html_ev and ">Ended<" in html_ev
    assert "Track 3 live of 4 Bento Off! Roblox events" in html_ev
    assert "Snow Crystal Week ended 2027-01-02 11:00:49 UTC" in html_ev
    assert "Ended 2027-01-02 11:00:49 UTC" in html_ev

    # 5. review_by past check & live=False check
    st_rev = resolve_codes_state(CODES_DATA, parse_iso_utc("2027-01-20T00:00:00Z"))
    assert st_rev["needs_review"] == 2
    off_codes = copy.deepcopy(CODES_DATA)
    off_codes["live"] = False
    st_off = compute_stats(PAGES_DATA, off_codes, parse_iso_utc("2027-01-02T00:00:00Z"))
    html_off = build_page_html(pages_by_slug["codes"], st_off, tv, hv, av)
    assert "No promo codes are open right now" in html_off

    print("Bento Off self-test PASS (full 2/1/0-code HTML rendering, UTC event expiry, review_by & live=False verified)")


def main() -> int:
    args = sys.argv[1:]
    if "--self-test" in args:
        run_self_test()
        return 0

    if "--as-of-updated" in args:
        as_of = parse_iso_utc(PAGES_DATA["updated"] + "T00:00:00Z")
    else:
        as_of = datetime.now(timezone.utc)

    stats = compute_stats(PAGES_DATA, CODES_DATA, as_of)
    theme_v = asset_ver("/assets/bento-off/theme.css")
    hub_v = asset_ver("/assets/bento-off/hub.css")
    app_v = asset_ver("/assets/bento-off/app.js")

    written = 0
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_path = ROOT / ("bento-off/index.html" if not slug else f"bento-off/{slug}/index.html")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        html_out = build_page_html(page, stats, theme_v, hub_v, app_v)
        out_path.write_bytes(html_out.encode("utf-8"))
        written += 1

    print(
        f"Built {written} Bento Off pages "
        f"(as_of={as_of.date().isoformat()}, active_codes={stats['codes']['active_count']}, live_events={stats['events']['live_count']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
