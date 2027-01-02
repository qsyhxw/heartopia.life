"""Build the Build a Power Grid GAME_HUB section on Heartopia.Life (stdlib-only)."""
from __future__ import annotations

import copy
import hashlib
import html as html_lib
import json
import math
import re
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_PATH = ROOT / "data/build-a-power-grid-pages.json"
CODES_PATH = ROOT / "data/build-a-power-grid-codes.json"

PAGES_DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))
CODES_DATA = json.loads(CODES_PATH.read_text(encoding="utf-8"))

# Extract reviewed regular-page integration blocks from Loftia reference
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


def resolve_codes_state(codes_data: dict, as_of: datetime) -> dict:
    live = bool(codes_data.get("live"))
    redeem_ui_present = bool(codes_data.get("redeem_ui_present", live))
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
                    "expired_note": f"Expired {exp_raw}",
                })
                continue
            rev_raw = entry.get("review_by")
            stale = bool(rev_raw and as_of >= parse_iso_utc(rev_raw))
            if stale:
                needs_review += 1
            active.append({**entry, "needs_review": stale})

    active_count = len(active)
    if live and active_count > 0:
        state_mode = "active"
        lead_code = active[0]["code"]
        card_desc = f"{active_count} active code(s) listed (including {lead_code}), step-by-step redemption, and free Daily Crate rewards."
        status_banner = f"{active_count} active code(s) · updated {codes_data['updated']}"
        meta_desc = (
            f"Verified Build a Power Grid codes ({codes_data['updated']}): {active_count} active code(s) including {lead_code}, "
            "redemption steps, wrong-game codes to skip, and free Daily Crate rewards."
        )
        redeem_hint = (
            "Redeem them in the in-game Codes panel and skip wrong-game strings like UPDATE or CITY13."
            if redeem_ui_present else
            "Watch for the in-game Codes box rollout in the latest patch and skip wrong-game strings like UPDATE or CITY13."
        )
        home_faq_first = {
            "q": "Are there any active Build a Power Grid codes right now?",
            "a": f"Yes. As of {codes_data['updated']}, {active_count} active code(s) are listed (starting with {lead_code}). {redeem_hint}"
        }
    elif live and active_count == 0:
        state_mode = "live_zero"
        card_desc = f"0 active codes right now (updated {codes_data['updated']}; {len(expired)} expired code(s) archived). Skip wrong-game codes and claim the free Daily Crate."
        status_banner = f"0 active codes ({len(expired)} expired) · updated {codes_data['updated']}"
        meta_desc = (
            f"Build a Power Grid codes ({codes_data['updated']}): 0 active codes right now with {len(expired)} expired code(s) archived, "
            "fake codes to skip, and free Daily Crate rewards."
        )
        home_faq_first = {
            "q": "Are there any active Build a Power Grid codes right now?",
            "a": f"No active codes are live right now as of {codes_data['updated']}; previous Garage Startup promo codes have expired and are archived on our Codes page. Skip wrong-game strings like UPDATE or CITY13."
        }
    else:
        state_mode = "unlaunched"
        card_desc = f"0 active codes as of {codes_data['updated']} (no Codes HUD button yet). Skip fake Backyard Power Tycoon codes and claim the free Lightning Rod & Daily Crate."
        status_banner = f"0 active codes · updated {codes_data['updated']}"
        meta_desc = (
            "Build a Power Grid codes (Jan 2, 2027): no active codes or code menu yet, "
            "fake codes to skip (UPDATE/CITY13), plus free Lightning Rod & Daily Crate."
        )
        home_faq_first = PAGES_DATA["home_faq"][0]

    return {
        "live": live,
        "redeem_ui_present": redeem_ui_present,
        "state_mode": state_mode,
        "active": active,
        "expired": expired,
        "active_count": active_count,
        "needs_review": needs_review,
        "card_desc": card_desc,
        "status_banner": status_banner,
        "meta_desc": meta_desc,
        "home_faq_first": home_faq_first,
    }


def half_up_round(val: float) -> int:
    return int(math.floor(val + 0.5))


def compute_grid_model(gen_w: float, base_load_w: float, batt_wh: float, night_min: float, chargers: int, rate: float, has_2x: bool) -> dict:
    charger_load_w = chargers * 120
    total_load_w = base_load_w + charger_load_w
    net_w = gen_w - total_load_w
    night_need_wh = total_load_w * (night_min / 60.0)
    is_shortfall = night_need_wh > 0 and batt_wh < night_need_wh
    raw_pct = (batt_wh / night_need_wh) * 100.0 if night_need_wh > 0 else 100.0
    if is_shortfall:
        coverage_pct = min(99, half_up_round(raw_pct))
        status = "Blackout Risk"
    else:
        coverage_pct = min(999, half_up_round(raw_pct))
        status = "Safe" if (night_need_wh == 0 or batt_wh >= night_need_wh * 1.2) else "Tight"
    kwh_per_hr = charger_load_w / 1000.0
    rev_per_hr = kwh_per_hr * rate * (2 if has_2x else 1)
    return {
        "total_load_w": total_load_w,
        "net_w": net_w,
        "night_need_wh": round(night_need_wh, 1),
        "is_shortfall": is_shortfall,
        "coverage_pct": coverage_pct,
        "status": status,
        "rev_per_hr": round(rev_per_hr, 2),
    }


def render_header(current_slug: str) -> str:
    nav_items = []
    for item in PAGES_DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_items.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    brand_img = img_tag("/assets/build-a-power-grid/promo/game-icon.webp", "", loading="eager")
    return (
        '<a class="bapg-skip" href="#main-content">Skip to content</a>\n'
        '<header class="bapg-header">\n'
        '  <div class="bapg-header-inner">\n'
        f'    <a class="bapg-brand" href="{esc(PAGES_DATA["hub_url"])}">'
        f'{brand_img}'
        f'<span class="bapg-brand-text"><span class="bapg-brand-name">{esc(PAGES_DATA["brand_title"])}</span>'
        f'<span class="bapg-brand-sub">{esc(PAGES_DATA["subtitle"])}</span></span></a>\n'
        '    <button type="button" class="bapg-menu-btn" aria-expanded="false" aria-controls="bapg-primary-nav">Menu</button>\n'
        f'    <nav id="bapg-primary-nav" class="bapg-nav" aria-label="Build a Power Grid navigation">{"".join(nav_items)}</nav>\n'
        '  </div>\n'
        '</header>'
    )


def render_footer() -> str:
    ft = PAGES_DATA["footer"]
    cols_html = []
    for col in ft["columns"]:
        lis = "".join(f'<li><a href="{esc(lk["href"])}">{esc(lk["label"])}</a></li>' for lk in col["links"])
        cols_html.append(f'<div class="footer-col"><h2>{esc(col["title"])}</h2><ul>{lis}</ul></div>')

    upd_lis = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["title"])}</a></li>'
        for u in PAGES_DATA["latest_updates"]
    )
    off_lis = "".join(
        f'<li><a href="{esc(o["href"])}" target="_blank" rel="noopener noreferrer">{esc(o["label"])}</a></li>'
        for o in ft["official"]
    )
    updates_col = (
        '<div class="footer-col">'
        '<h2>Latest Updates &amp; Official</h2>'
        f'<ul>{upd_lis}{off_lis}</ul>'
        '</div>'
    )
    info_links = "".join(f'<a href="{esc(i["href"])}">{esc(i["label"])}</a>' for i in ft["info"])
    return (
        '<footer class="site-footer">\n'
        '  <div class="footer-inner">\n'
        '    <div class="footer-grid">\n'
        '      <div class="footer-brand">\n'
        f'        <strong>{esc(PAGES_DATA["brand_title"])} Guide Hub</strong>\n'
        f'        <p>{esc(ft["tagline"])}</p>\n'
        f'        <p>{esc(ft["disclaimer"])}</p>\n'
        f'        <span class="footer-version">{esc(ft["version"])}</span>\n'
        '      </div>\n'
        f'      {"".join(cols_html)}\n'
        f'      {updates_col}\n'
        '    </div>\n'
        '    <div class="footer-bottom">\n'
        '      <span>&copy; 2026 Heartopia.Life &middot; Unofficial Build a Power Grid Guide</span>\n'
        f'      <div class="footer-info">{info_links}</div>\n'
        '    </div>\n'
        '  </div>\n'
        '</footer>'
    )


def render_breadcrumbs(page: dict) -> str:
    if page["slug"] == "" or page.get("plain"):
        return ""
    return (
        '<nav class="bapg-crumbs" aria-label="Breadcrumb">'
        '<a href="/build-a-power-grid/">Build a Power Grid</a>'
        '<span class="bapg-crumb-sep" aria-hidden="true">&rsaquo;</span>'
        f'<span aria-current="page">{esc(page["h1"])}</span>'
        '</nav>'
    )


def render_related(page: dict, codes_state: dict | None = None) -> str:
    rel_slugs = page.get("related") or []
    if not rel_slugs:
        return ""
    by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    icon_map = {
        "": "/assets/build-a-power-grid/promo/game-icon.webp",
        "codes": "/assets/build-a-power-grid/icons/badge-sold-to-the-city.webp",
        "beginner-wiring-guide": "/assets/build-a-power-grid/icons/badge-first-spark.webp",
        "night-report-contracts": "/assets/build-a-power-grid/icons/badge-first-s.webp",
        "gamepasses-profit-calculator": "/assets/build-a-power-grid/icons/gp-2x-cash.webp",
    }
    cards = []
    for s in rel_slugs:
        p = by_slug[s]
        desc = codes_state["meta_desc"] if (s == "codes" and codes_state is not None) else p["description"]
        ic = img_tag(icon_map[s], "", loading="lazy")
        cards.append(
            f'<a class="bapg-related-card" href="{esc(p["url"])}">'
            f'{ic}<span class="bapg-related-body">'
            f'<span class="bapg-related-title">{esc(p["h1"])}</span>'
            f'<span class="bapg-related-desc">{esc(desc)}</span>'
            '</span></a>'
        )
    return (
        '<section class="bapg-section" id="related-guides">'
        '<h2>Related Build a Power Grid Guides</h2>'
        f'<div class="bapg-related-grid">{"".join(cards)}</div>'
        '</section>'
    )


def render_faq_section(faq_items: list[dict], heading: str = "Frequently Asked Questions") -> str:
    blocks = []
    for idx, item in enumerate(faq_items):
        open_attr = " open" if idx == 0 else ""
        blocks.append(
            f'<details class="bapg-faq-item"{open_attr}>'
            f'<summary>{esc(item["q"])}</summary>'
            f'<p>{esc(item["a"])}</p>'
            '</details>'
        )
    return (
        '<section class="bapg-section" id="faq">'
        f'<h2>{esc(heading)}</h2>'
        f'<div class="bapg-faq-list">{"".join(blocks)}</div>'
        '</section>'
    )


def build_json_ld(page: dict, faq_items: list[dict] | None) -> str:
    scripts = []
    if page["slug"] == "":
        scripts.append(json_ld_dump({
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": page["title"],
            "description": page["description"],
            "url": SITE + page["url"],
            "dateModified": PAGES_DATA["updated"],
            "isPartOf": {"@type": "WebSite", "name": "Heartopia.Life", "url": SITE + "/"},
        }))
    elif not page.get("plain"):
        scripts.append(json_ld_dump({
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Build a Power Grid", "item": SITE + "/build-a-power-grid/"},
                {"@type": "ListItem", "position": 2, "name": page["h1"], "item": SITE + page["url"]},
            ],
        }))

    if faq_items:
        scripts.append(json_ld_dump({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": item["q"],
                    "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
                }
                for item in faq_items
            ],
        }))

    return "\n".join(f'<script type="application/ld+json">{s}</script>' for s in scripts)


def render_shell(page: dict, main_html: str, faq_items: list[dict] | None) -> str:
    theme_v = asset_ver("/assets/build-a-power-grid/theme.css")
    app_v = asset_ver("/assets/build-a-power-grid/app.js")
    extra_css = ""
    body_cls = "bapg-theme bapg-guide"
    if page["slug"] == "":
        hub_v = asset_ver("/assets/build-a-power-grid/hub.css")
        extra_css = f'\n  <link rel="stylesheet" href="/assets/build-a-power-grid/hub.css?v={hub_v}">'
        body_cls = "bapg-theme bapg-hub"

    is_plain = bool(page.get("plain"))
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    tail_ad_script = "" if is_plain else f"\n{AD_UNITS}"
    ld_html = build_json_ld(page, faq_items)

    return (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '  <meta charset="UTF-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'  <title>{esc(page["title"])}</title>\n'
        f'  <meta name="description" content="{esc(page["description"])}">\n'
        f'  <link rel="canonical" href="{esc(SITE + page["url"])}">\n'
        '  <link rel="icon" href="/favicon.ico" sizes="any">\n'
        '  <link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '  <link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
        f'  <meta property="og:type" content="website">\n'
        f'  <meta property="og:title" content="{esc(page["title"])}">\n'
        f'  <meta property="og:description" content="{esc(page["description"])}">\n'
        f'  <meta property="og:url" content="{esc(SITE + page["url"])}">\n'
        f'  <meta property="og:image" content="{esc(SITE + page["og_image"])}">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        f'  <link rel="stylesheet" href="/assets/build-a-power-grid/theme.css?v={theme_v}">{extra_css}\n'
        f'{head_scripts}\n'
        f'  <script defer src="/assets/build-a-power-grid/app.js?v={app_v}"></script>\n'
        f'{ld_html}\n'
        '</head>\n'
        f'<body class="{body_cls}" data-format="{esc(page["format"])}">\n'
        f'{render_header(page["slug"])}\n'
        f'{main_html}\n'
        f'{render_footer()}{tail_ad_script}\n'
        '</body>\n'
        '</html>\n'
    )


def render_hub_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    stats = PAGES_DATA["stats_snapshot"]
    total_robux = sum(p["price"] for p in PAGES_DATA["game_passes"])
    badge_count = len(PAGES_DATA["badges"])
    pass_count = len(PAGES_DATA["game_passes"])

    hero_img = img_tag(
        "/assets/build-a-power-grid/promo/hero-main.webp",
        "Build a Power Grid official artwork showing a player connecting an orange power cable from a solar panel to a charged green battery beside a backyard shed",
        loading="eager",
    )

    cards_html = []
    for card in PAGES_DATA["hub_cards"]:
        title = card["title"].format(badge_count=badge_count, pass_count=pass_count)
        desc = card["desc"].format(
            badge_count=badge_count,
            pass_count=pass_count,
            total_robux=f"{total_robux:,}",
            codes_card_desc=codes_state["card_desc"],
        )
        cls = "bapg-entry-card is-featured" if card.get("featured") else "bapg-entry-card"
        ic = img_tag(card["icon"], "", loading="eager" if card.get("featured") else "lazy", cls="bapg-entry-icon")
        cards_html.append(
            f'<a class="{cls}" href="{esc(card["href"])}">'
            f'<div class="bapg-entry-top">{ic}'
            f'<div class="bapg-entry-meta"><span class="bapg-entry-badge">{esc(card["badge"])}</span>'
            f'<span class="bapg-entry-title">{esc(title)}</span></div></div>'
            f'<p class="bapg-entry-desc">{esc(desc)}</p></a>'
        )

    updates_html = []
    for u in PAGES_DATA["latest_updates"]:
        updates_html.append(
            f'<a class="bapg-update-card" href="{esc(u["href"])}">'
            f'<span class="bapg-update-date">{esc(u["date"])}</span>'
            f'<span class="bapg-update-title">{esc(u["title"])}</span>'
            f'<span class="bapg-update-summary">{esc(u["summary"])}</span></a>'
        )

    pass_preview_rows = "".join(
        f'<tr><td><strong>{esc(gp["name"])}</strong></td><td class="bapg-num">{gp["price"]} R$</td><td>{esc(gp["priority"])}</td></tr>'
        for gp in PAGES_DATA["game_passes"][:4]
    )
    rarest_badges = [b for b in PAGES_DATA["badges"] if b["stage"] == "Endgame"]
    badge_preview_rows = "".join(
        f'<tr><td><strong>{esc(b["name"])}</strong></td><td class="bapg-num">{b["awarded"]:,}</td><td class="bapg-num">{b["win_rate_pct"]:.1f}%</td></tr>'
        for b in rarest_badges
    )

    events_cards = []
    for ev in PAGES_DATA.get("official_events", []):
        ev_lis = "".join(f"<li>{esc(h)}</li>" for h in ev["highlights"])
        events_cards.append(
            '<div class="bapg-preview-box">'
            f'<h3>{esc(ev["title"])} ({esc(ev["status"])})</h3>'
            f'<p><strong>Official UTC Window:</strong> {esc(ev["window_utc"])}</p>'
            f'<ul>{ev_lis}</ul>'
            '</div>'
        )
    events_section = (
        '    <section class="bapg-section bapg-prose" id="lightning-update">\n'
        '      <h2>Official Patch Tracker: Lightning Update (Jan 2-8, 2027)</h2>\n'
        f'      <div class="bapg-preview-grid">{"".join(events_cards)}</div>\n'
        '    </section>\n'
    ) if events_cards else ""

    home_faq = [codes_state["home_faq_first"]] + PAGES_DATA["home_faq"][1:]
    main = (
        '<main id="main-content" class="bapg-hub-main">\n'
        '  <div class="bapg-hero-band">\n'
        '    <div class="bapg-hero-inner">\n'
        '      <div class="bapg-hero-copy">\n'
        '        <span class="bapg-hero-kicker">Unofficial Roblox Guide Hub &middot; Garage Startup</span>\n'
        f'        <h1>{esc(page["h1"])}</h1>\n'
        '        <div class="bapg-hero-status">\n'
        f'          <span>{esc(PAGES_DATA["platform"])}</span>\n'
        f'          <span>{esc(PAGES_DATA["price"])}</span>\n'
        f'          <span>{esc(PAGES_DATA["patch_label"])}</span>\n'
        f'          <span>Updated {esc(PAGES_DATA["updated"])}</span>\n'
        '        </div>\n'
        '        <p class="bapg-hero-desc">Start with a backyard Hand Crank and Car Battery, wire solar panels and wind turbines into your Breaker Panel, sell electricity through the C1 house meter, and chase S Streak 10 on your Night Report.</p>\n'
        '        <div class="bapg-hero-actions">\n'
        '          <a class="bapg-btn bapg-btn-primary" href="/build-a-power-grid/beginner-wiring-guide/">Start Wiring Guide</a>\n'
        '          <a class="bapg-btn bapg-btn-ghost" href="/build-a-power-grid/gamepasses-profit-calculator/#grid-calculator">Open Profit Calculator</a>\n'
        '        </div>\n'
        '        <div class="bapg-quick-jump" aria-label="Quick section links">\n'
        f'          <a href="/build-a-power-grid/codes/">Codes ({codes_state["active_count"]} Active)</a>\n'
        '          <a href="#lightning-update">Lightning Update</a>\n'
        '          <a href="/build-a-power-grid/beginner-wiring-guide/#breaker-wiring">C1 Meter Wiring</a>\n'
        '          <a href="/build-a-power-grid/beginner-wiring-guide/#controls-table">PC Controls</a>\n'
        '          <a href="/build-a-power-grid/night-report-contracts/#badges-table">All 10 Badges</a>\n'
        '          <a href="/build-a-power-grid/gamepasses-profit-calculator/#passes-table">7 Game Passes</a>\n'
        '          <a href="#faq">Quick FAQ</a>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div class="bapg-hero-visual">\n'
        f'        <div class="bapg-hero-art-frame">{hero_img}</div>\n'
        '        <div class="bapg-telemetry-strip">\n'
        f'          <div class="bapg-tele-cell"><span>Codes Status</span><strong>{codes_state["active_count"]} Active</strong></div>\n'
        f'          <div class="bapg-tele-cell"><span>Game Passes</span><strong>{pass_count} ({total_robux:,} R$)</strong></div>\n'
        f'          <div class="bapg-tele-cell"><span>Roblox Visits</span><strong>{esc(stats["visits"])}</strong></div>\n'
        '        </div>\n'
        '      </div>\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="bapg-hub-wrap">\n'
        '    <div class="bapg-board-head">\n'
        '      <h2>Core Build a Power Grid Guides &amp; Tools</h2>\n'
        '      <p class="bapg-board-sub">Direct answers backed by official Roblox API data and live gameplay captures.</p>\n'
        '    </div>\n'
        f'    <div class="bapg-entries-board" data-hub-entries="true">{"".join(cards_html)}</div>\n'
        '    <div id="heartopia_in_content" class="bapg-ad-slot"></div>\n'
        f'{events_section}'
        '    <section class="bapg-section" id="live-data-preview">\n'
        f'      <h2>Live Grid Telemetry Snapshot ({esc(PAGES_DATA["updated_long"])})</h2>\n'
        '      <div class="bapg-preview-grid">\n'
        '        <div class="bapg-preview-box">\n'
        '          <h3>Top Game Passes by Value</h3>\n'
        f'          <div class="bapg-table-wrap"><table class="bapg-table"><thead><tr><th>Pass</th><th>Robux</th><th>Buy Priority</th></tr></thead><tbody>{pass_preview_rows}</tbody></table></div>\n'
        '          <p><a class="bapg-btn bapg-btn-secondary" href="/build-a-power-grid/gamepasses-profit-calculator/?cat=Automation#passes-table">Filter Automation Passes</a></p>\n'
        '        </div>\n'
        '        <div class="bapg-preview-box">\n'
        '          <h3>Rarest Endgame Badges</h3>\n'
        f'          <div class="bapg-table-wrap"><table class="bapg-table"><thead><tr><th>Badge</th><th>Winners</th><th>Rate</th></tr></thead><tbody>{badge_preview_rows}</tbody></table></div>\n'
        '          <p><a class="bapg-btn bapg-btn-light" href="/build-a-power-grid/night-report-contracts/?stage=Endgame#badges-table">Filter All 3 Endgame Badges</a></p>\n'
        '        </div>\n'
        '      </div>\n'
        '    </section>\n'
        '    <section class="bapg-section" id="latest-updates">\n'
        '      <h2>Latest Guide Updates</h2>\n'
        f'      <div class="bapg-updates-list">{"".join(updates_html)}</div>\n'
        '    </section>\n'
        '    <div id="heartopia_in_content_2" class="bapg-ad-slot"></div>\n'
        '    <section class="bapg-section bapg-prose" id="about-game">\n'
        '      <h2>How Build a Power Grid Works</h2>\n'
        '      <p>Created by <strong>Garage Startup</strong> (owned by Kolvin) on December 10, 2026, Build a Power Grid is a Roblox simulation tycoon where every watt must travel through real cables. You begin with $200, five Thin Cables, a Hand Crank, and a Car Battery inside a backyard shed. Once you place a Flex Panel solar unit outside, check the Phone Forecast, and wire an orange 1kW Outdoor Cord from Breaker Panel output C1 to the house meter, your income loop scales into Battery Chargers (Level 2), Medium Cable (Level 4), Contracts (Level 5), Workshop upgrades, and City Grid power exports.</p>\n'
        f'      <p>Official experience links: <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Play Build a Power Grid on Roblox</a> and <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">Garage Startup Roblox Group</a> ({esc(stats["group_members"])} members, {stats["max_players"]} players per server).</p>\n'
        '    </section>\n'
        '    <div id="heartopia_in_content_3" class="bapg-ad-slot"></div>\n'
        f'    {render_faq_section(home_faq, "Build a Power Grid FAQ")}\n'
        '  </div>\n'
        '</main>'
    )
    return main, home_faq


def render_codes_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    mode = codes_state["state_mode"]
    ui_present = codes_state["redeem_ui_present"]
    if mode == "active":
        code_rows = []
        for c in codes_state["active"]:
            code_rows.append(
                f'<tr><td><span class="bapg-code-str">{esc(c["code"])}</span></td>'
                f'<td>{esc(c["reward"])}</td>'
                f'<td class="bapg-num">{esc(c["added"])}</td>'
                f'<td><button type="button" class="bapg-copy-btn" data-copy-code="{esc(c["code"])}">Copy</button></td></tr>'
            )
        active_tbody = "".join(code_rows)
        lead_text = (
            f'{codes_state["active_count"]} active Build a Power Grid promo code(s) verified as of {CODES_DATA["updated"]}. Copy a code above and redeem it in-game, then claim your free yard Daily Crate.'
            if ui_present else
            f'{codes_state["active_count"]} active Build a Power Grid promo code(s) verified as of {CODES_DATA["updated"]}; watch for the in-game Codes menu rollout on fresh servers and claim your free yard Daily Crate meanwhile.'
        )
        redeem_heading = "How to Redeem Codes" if ui_present else "How to Redeem Codes (Menu Rollout Pending)"
        redeem_intro = (
            'Follow these steps to claim active Build a Power Grid promo codes in the latest build:'
            if ui_present else
            'Active codes are listed above, though the in-game Codes input box has not been verified in every server yet. Check for a new menu inside Shop (T) or Settings (K) after rejoining a fresh server:'
        )
        redeem_steps = (
            '      <li>Launch <a href="https://www.roblox.com/games/121110271775177/Build-a-Power-Grid" target="_blank" rel="noopener noreferrer">Build a Power Grid on Roblox</a> and verify the developer reads <strong>Garage Startup</strong>.</li>\n'
            '      <li>Open the in-game Codes panel (inside Shop [T] or Settings [K]) and paste an active string from the table above.</li>\n'
            '      <li>Confirm redemption and also grab the free yard <strong>Daily Crate</strong> for bonus starter parts.</li>\n'
            if ui_present else
            '      <li>Launch <a href="https://www.roblox.com/games/121110271775177/Build-a-Power-Grid" target="_blank" rel="noopener noreferrer">Build a Power Grid on Roblox</a> and join an updated server by <strong>Garage Startup</strong>.</li>\n'
            '      <li>Check <strong>Shop (T)</strong> and <strong>Settings (K)</strong> once the developer activates the redemption box on live servers.</li>\n'
            '      <li>Claim the free yard <strong>Daily Crate</strong> right away while waiting for the menu rollout.</li>\n'
        )
        hud_alt = "Build a Power Grid backyard showing left HUD buttons Shop, Browser, Phone, Grid alongside the free Daily Crate and Helix Turbine"
        hud_caption = "Build a Power Grid backyard layout showing the Shop (T), Browser (B), Phone (M), and Grid (P) sidebar next to the free Daily Crate shelf."
        exp_empty_msg = "No expired Build a Power Grid codes archived yet."
        expired_tail = (
            f'New promo codes are posted first in the <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">Garage Startup Roblox Group</a> '
            'and the official experience description. This table tracks active and expired drops automatically.'
        )
        faq_first = (
            {
                "q": "How do I redeem active Build a Power Grid codes?",
                "a": "Launch Build a Power Grid by Garage Startup, open the in-game Codes box inside Shop (T) or Settings (K), enter an active code exactly as listed above, and submit to claim rewards."
            }
            if ui_present else
            {
                "q": "Where do I enter active Build a Power Grid codes?",
                "a": "Join a freshly updated server by Garage Startup and check Shop (T) or Settings (K) once the developer enables the in-game redemption menu on live servers."
            }
        )
    elif mode == "live_zero":
        active_tbody = (
            f'<tr><td colspan="4"><strong>No active promo codes right now</strong> (updated {esc(CODES_DATA["updated"])}). '
            'All prior promo codes have expired and are archived below; claim the free in-yard <strong>Daily Crate</strong> and <strong>Present</strong> box while waiting for the next drop.</td></tr>'
        )
        lead_text = f'0 active Build a Power Grid promo codes right now ({len(codes_state["expired"])} expired archived as of {CODES_DATA["updated"]}). Skip wrong-game strings and claim the free Daily Crate.'
        redeem_heading = "How to Redeem Codes When New Drops Arrive"
        redeem_intro = (
            'The Build a Power Grid code system has previously released promo codes, but none are active right now. Use these steps as soon as the next code drops:'
            if ui_present else
            'No active Build a Power Grid codes are live right now and no active redemption menu is currently exposed in the HUD. Watch for the next code update:'
        )
        redeem_steps = (
            '      <li>Launch <a href="https://www.roblox.com/games/121110271775177/Build-a-Power-Grid" target="_blank" rel="noopener noreferrer">Build a Power Grid on Roblox</a> and verify the developer reads <strong>Garage Startup</strong>.</li>\n'
            '      <li>Open the in-game Codes panel (inside Shop [T] or Settings [K]) once a new promo code is announced.</li>\n'
            '      <li>Meanwhile, claim the free yard <strong>Daily Crate</strong> and check the expired archive below so you do not re-enter old strings.</li>\n'
            if ui_present else
            '      <li>Launch <a href="https://www.roblox.com/games/121110271775177/Build-a-Power-Grid" target="_blank" rel="noopener noreferrer">Build a Power Grid on Roblox</a> and verify the developer reads <strong>Garage Startup</strong>.</li>\n'
            '      <li>Check <strong>Shop (T)</strong> and <strong>Settings (K)</strong> after future patch notes announce a re-enabled redemption box and new drop.</li>\n'
            '      <li>Meanwhile, claim the free yard <strong>Daily Crate</strong> and check the expired archive below so you do not re-enter old strings.</li>\n'
        )
        hud_alt = "Build a Power Grid backyard showing left HUD buttons Shop, Browser, Phone, Grid alongside the free Daily Crate and Helix Turbine"
        hud_caption = "Build a Power Grid backyard HUD reference (Shop, Browser, Phone, Grid) beside the free Daily Crate and Helix Turbine shelf."
        exp_empty_msg = "No expired Build a Power Grid codes archived yet."
        expired_tail = (
            f'Watch the <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">Garage Startup Roblox Group</a> '
            'and the official game description for the next promo drop. Previously active codes remain archived above.'
        )
        faq_first = {
            "q": "Are any Build a Power Grid codes active right now?",
            "a": f"No active codes are available as of {CODES_DATA['updated']}. All previously released Build a Power Grid codes have expired and are listed in the archive above."
        }
    else:
        active_tbody = (
            f'<tr><td colspan="4"><strong>No active promo codes released yet</strong> (checked {esc(PAGES_DATA["updated_long"])}). '
            'The current game HUD does not include a Codes redemption button; claim the free in-yard <strong>Daily Crate</strong> and the Lightning Update <strong>free Lightning Rod</strong> on your driveway instead.</td></tr>'
        )
        lead_text = CODES_DATA["status_note"]
        redeem_heading = "How to Redeem Codes (Current HUD Verification)"
        redeem_intro = (
            f'Before wasting time hunting inside menus, check the real in-game interface below. Through the {esc(PAGES_DATA["patch_label"])}, the HUD includes four main left-hand icons (<strong>Shop [T]</strong>, <strong>Browser [B]</strong>, <strong>Phone [M]</strong>, and <strong>Grid [P]</strong>) plus five top-right utility buttons. None of them open a promo code box.'
        )
        redeem_steps = (
            '      <li>Launch <a href="https://www.roblox.com/games/121110271775177/Build-a-Power-Grid" target="_blank" rel="noopener noreferrer">Build a Power Grid on Roblox</a> and verify the developer reads <strong>Garage Startup</strong>.</li>\n'
            '      <li>Watch the left-side <strong>Shop (T)</strong> and top-right <strong>Settings (K)</strong> panels after major patches, as Roblox tycoons normally place newly added code boxes inside one of those two menus.</li>\n'
            '      <li>Until a code box ships, walk to your backyard crate rack to open the free <strong>Daily Crate</strong> immediately instead.</li>\n'
        )
        hud_alt = "Build a Power Grid backyard showing left HUD buttons Shop, Browser, Phone, Grid with no Codes button, alongside the free Daily Crate and Helix Turbine"
        hud_caption = "Live Build a Power Grid HUD confirming the four left buttons (Shop, Browser, Phone, Grid) with no Codes icon, next to the free Daily Crate and Helix Turbine shelf."
        exp_empty_msg = "No expired Build a Power Grid codes yet because no code system has launched."
        expired_tail = (
            f'When Garage Startup launches its first promo codes, check the <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">Garage Startup Roblox Group</a> '
            'and the official game description. This page updates its active table automatically once verified codes go live.'
        )
        faq_first = {
            "q": "Why can I not find a Codes button in Build a Power Grid?",
            "a": "Garage Startup has not added a code redemption menu to Build a Power Grid yet. The left sidebar only contains Shop (T), Browser (B), Phone (M), and Grid (P), while top-right buttons handle build tools, saves, settings, contracts, and feedback."
        }

    fake_rows = "".join(
        f'<tr><td><span class="bapg-code-str">{esc(f["code"])}</span></td><td>{esc(f["wrong_game"])}</td><td>{esc(f["reason"])}</td></tr>'
        for f in CODES_DATA["fake_or_wrong_game_codes"]
    )
    exp_rows = (
        "".join(f'<tr><td><span class="bapg-code-str">{esc(e["code"])}</span></td><td>{esc(e["reward"])}</td><td>{esc(e.get("expired_note", "Expired"))}</td></tr>' for e in codes_state["expired"])
        if codes_state["expired"]
        else f'<tr><td colspan="3">{esc(exp_empty_msg)}</td></tr>'
    )

    hud_img = img_tag("/assets/build-a-power-grid/frames/hud-crates-free.webp", hud_alt, loading="eager")
    present_img = img_tag(
        "/assets/build-a-power-grid/frames/present-free-crate.webp",
        "Player opening a red free Present box in the Build a Power Grid yard while progressing toward Grid Level 4",
        loading="lazy",
    )

    faq = [
        faq_first,
        {
            "q": "Do codes like UPDATE, CITY, CITY13, or RELEASE work in Build a Power Grid?",
            "a": "No. UPDATE and CITY belong to Backyard Power Tycoon, while CITY13, RELEASE, and 2MVISITS belong to Power a City. Scraped lists often mix these three Roblox electricity games together."
        },
        {
            "q": "What free rewards can I claim right now without codes?",
            "a": "During the Lightning Update (Jan 2-8, 2027), grab the free Lightning Rod waiting on your driveway to catch 5 bolt colors for cash, claim the free yard Daily Crate, watch the top-left HUD for limited-time FREE 2x Cash promos, and unpack the free green Station Crate at Grid Level 2."
        },
        {
            "q": "Where will official Build a Power Grid codes appear first?",
            "a": "New codes for Garage Startup experiences appear first in the official Roblox experience description and the Garage Startup Roblox group announcements when milestone or update patches ship."
        }
    ]

    main = (
        '<main id="main-content" class="bapg-main">\n'
        f'  {render_breadcrumbs(page)}\n'
        '  <div class="bapg-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <div class="bapg-meta-line"><span>Heartopia.Life</span><span>Updated {esc(CODES_DATA["updated"])}</span><span>{esc(PAGES_DATA["patch_label"])}</span></div>\n'
        f'    <p class="bapg-lead">{esc(lead_text)}</p>\n'
        '  </div>\n'
        '  <div class="bapg-answer-box">\n'
        f'    <div class="bapg-answer-kicker">{esc(codes_state["status_banner"])}</div>\n'
        '    <div class="bapg-table-wrap">\n'
        '      <table class="bapg-table"><thead><tr><th>Code</th><th>Reward</th><th>Added</th><th>Copy</th></tr></thead>'
        f'      <tbody>{active_tbody}</tbody></table>\n'
        '    </div>\n'
        '  </div>\n'
        '  <nav class="bapg-toc" aria-label="On this page">\n'
        '    <a href="#how-to-redeem">HUD Status &amp; Redeem Steps</a>\n'
        '    <a href="#free-rewards">Free Rewards Available Now</a>\n'
        '    <a href="#fake-codes">Wrong-Game Codes to Skip</a>\n'
        '    <a href="#expired-codes">Expired Codes</a>\n'
        '    <a href="#faq">Codes FAQ</a>\n'
        '  </nav>\n'
        '  <section class="bapg-section bapg-prose" id="how-to-redeem">\n'
        f'    <h2>{esc(redeem_heading)}</h2>\n'
        f'    <p>{redeem_intro}</p>\n'
        '    <ol>\n'
        f'{redeem_steps}'
        '    </ol>\n'
        f'    <figure class="bapg-figure">{hud_img}<figcaption>{esc(hud_caption)}</figcaption></figure>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="free-rewards">\n'
        '    <h2>Free Starter Rewards Available Right Now</h2>\n'
        '    <p>You can still accelerate your first 15 minutes without spending Robux or waiting for codes:</p>\n'
        '    <ul>\n'
        '      <li><strong>Free Lightning Rod on Driveway (Lightning Update, Jan 2-8, 2027):</strong> Garage Startup&apos;s official Lightning Update places a free Lightning Rod on your driveway so you can catch Lightning Storm bolts (5 collectible bolt colors) for extra cash alongside new Beach and Mega Plant maps.</li>\n'
        '      <li><strong>Daily Crate (Free):</strong> Placed right in your yard next to the paid Backyard Crate (49). Claim it as soon as you load in for free starter hardware.</li>\n'
        '      <li><strong>Seasonal Driveway Gifts (Christmas Present Ended Jan 1):</strong> During the Dec 25-Jan 1 Christmas Update, a red Present box spawned in your yard for bonus parts; seasonal driveway freebies now rotate to the Lightning Rod event item.</li>\n'
        '      <li><strong>Level 2 Green Station Crate:</strong> Reaching Grid Level 2 delivers a free Battery Charger crate so you can start charging customer batteries for cash right away. Follow our <a href="/build-a-power-grid/beginner-wiring-guide/">Beginner &amp; Wiring Guide</a> to hit Level 2 in minutes.</li>\n'
        '      <li><strong>Top-Left FREE 2x Cash Banner:</strong> Keep an eye on the green cash prompt above the Shop button for limited-time free 2x income boosts before deciding on the permanent <a href="/build-a-power-grid/gamepasses-profit-calculator/">2x Cash Game Pass (179 R$)</a>.</li>\n'
        '    </ul>\n'
        f'    <figure class="bapg-figure">{present_img}<figcaption>Opening a free Present crate inside the yard while working toward Grid Level 4 Medium Cable unlocks.</figcaption></figure>\n'
        '  </section>\n'
        '  <section class="bapg-section bapg-prose" id="fake-codes">\n'
        '    <h2>Wrong-Game &amp; Fake Codes to Skip</h2>\n'
        '    <p>Because several Roblox energy games share nearly identical names, many code lists copy codes from older experiences. None of the strings below work in Garage Startup&apos;s Build a Power Grid:</p>\n'
        '    <div class="bapg-table-wrap"><table class="bapg-table"><thead><tr><th>String</th><th>Actual Game</th><th>Why It Fails Here</th></tr></thead>'
        f'    <tbody>{fake_rows}</tbody></table></div>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="expired-codes">\n'
        '    <h2>Expired Codes &amp; Where New Codes Post</h2>\n'
        '    <div class="bapg-table-wrap"><table class="bapg-table"><thead><tr><th>Code</th><th>Reward</th><th>Status</th></tr></thead>'
        f'    <tbody>{exp_rows}</tbody></table></div>\n'
        f'    <p>{expired_tail}</p>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="bapg-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "Build a Power Grid Codes FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return main, faq


def render_beginner_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    f_crank = img_tag(
        "/assets/build-a-power-grid/frames/first-power-crank.webp",
        "FIRST POWER step 6 of 7 showing x5 Thin Cable in inventory and arrow directing the player to wire the Hand Crank to the battery",
        loading="eager",
    )
    f_solar = img_tag(
        "/assets/build-a-power-grid/frames/solar-panel-place.webp",
        "GO SOLAR step 3 of 4 placing a Flex Panel beside the shed with red warning Keep the driveway clear and R to rotate",
        loading="lazy",
    )
    f_meter = img_tag(
        "/assets/build-a-power-grid/frames/outdoor-cord-meter.webp",
        "SELL POWER step 3 of 4 holding the orange 1kW Outdoor Cord reel to connect C1 on the shed breaker to the blue house meter socket",
        loading="lazy",
    )
    f_breaker = img_tag(
        "/assets/build-a-power-grid/frames/breaker-panel-wiring.webp",
        "Interior shed Breaker Panel showing IN, DATA, and C1-C4 sockets wired to a Car Battery at 0 percent with warning to add solar panels",
        loading="lazy",
    )
    f_sensor = img_tag(
        "/assets/build-a-power-grid/frames/sunlight-sensor-level4.webp",
        "Placing a Sunlight Sensor with DATA port beside a solar panel while the Next Goal tracker shows Reach Grid Level 4 for Medium Cable",
        loading="lazy",
    )

    eq_rows = "".join(
        f'<tr><td><strong>{esc(e["name"])}</strong></td><td>{esc(e["role"])}</td><td>{esc(e["unlock"])}</td><td>{esc(e["notes"])}</td></tr>'
        for e in PAGES_DATA["equipment_observed"]
    )
    ctrl_rows = "".join(
        f'<tr><td><span class="bapg-code-str">{esc(c["key"])}</span></td><td><strong>{esc(c["action"])}</strong></td><td>{esc(c["notes"])}</td></tr>'
        for c in PAGES_DATA["controls"]
    )

    faq = [
        {
            "q": "Why does my power not reach the house meter?",
            "a": "Check two points: first, confirm your orange 1kW Outdoor Cord connects breaker output C1 (not an unused C2-C4 slot) directly to the blue socket on the driveway side of the house; second, make sure your Breaker Panel switch is toggled on and your Car Battery is above 0%."
        },
        {
            "q": "Why can I not place my Flex Panel in front of the shed?",
            "a": "The placement HUD blocks the driveway lane with the warning Keep the driveway clear because the white Browser delivery van needs clear access to drop off ordered crates."
        },
        {
            "q": "How do I unlock the Battery Charger, Medium Cable, and Contracts?",
            "a": "Grid Level 2 drops a free green Station Crate containing your 120 W Battery Charger. Grid Level 4 unlocks Medium Cable for heavier loads, and Grid Level 5 unlocks Contracts."
        },
        {
            "q": "How do I pick up a misplaced Car Battery or recycle junk?",
            "a": "Aim at a placed Car Battery and hold Click to pick it back up cleanly. Only drop unwanted spare items into the blue Recycle bin outside the shed if you truly want to discard them."
        }
    ]

    main = (
        '<main id="main-content" class="bapg-main">\n'
        f'  {render_breadcrumbs(page)}\n'
        '  <div class="bapg-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <div class="bapg-meta-line"><span>Heartopia.Life</span><span>Updated {esc(PAGES_DATA["updated"])}</span><span>{esc(PAGES_DATA["patch_label"])}</span></div>\n'
        '    <p class="bapg-lead">Go from your starter $200 backyard shed to steady house-meter sales, Level 2 Battery Charger customers, Level 4 Medium Cables, and Level 5 Contracts without blowing a single early night.</p>\n'
        '  </div>\n'
        '  <div class="bapg-answer-box bapg-prose">\n'
        '    <div class="bapg-answer-kicker">First 30 Minutes Checklist (Exact Order)</div>\n'
        '    <ol>\n'
        '      <li><strong>Wire Hand Crank to Car Battery (FIRST POWER):</strong> Use one of your 5 starter Thin Cables to link the Hand Crank socket to your Car Battery and crank your first watts (unlocks <em>First Spark</em>).</li>\n'
        '      <li><strong>Place your Flex Panel beside the shed (GO SOLAR):</strong> Press <strong>R</strong> (or <strong>L1</strong>) to aim its port toward the shed, and stay off the paved lane so you do not trigger <em>Keep the driveway clear</em>.</li>\n'
        '      <li><strong>Check the weather before dusk:</strong> Press <strong>M</strong> to open <strong>Phone</strong>, select <strong>Forecast</strong>, and build extra daytime battery charge whenever calm or dark weather is coming.</li>\n'
        '      <li><strong>Run the orange 1kW Outdoor Cord (SELL POWER):</strong> Wait for the delivery van, grab the orange cord reel, and wire Breaker Panel output <strong>C1</strong> to the blue meter socket on the driveway side of the house.</li>\n'
        '      <li><strong>Claim free yard &amp; event gear:</strong> Open the free <strong>Daily Crate</strong> and claim the Lightning Update&apos;s free <strong>Lightning Rod</strong> on your driveway (Jan 2-8, 2027) to catch storm bolts for extra cash without spending your $200 reserve.</li>\n'
        '      <li><strong>Unpack the Level 2 Station Crate:</strong> At Grid Level 2, open the green crate to deploy your <strong>120 W Battery Charger</strong>, set a fair $/kWh rate, and plug the glowing green cord into customer batteries.</li>\n'
        '      <li><strong>Push straight to Level 4 and Level 5:</strong> Reinvest meter and charger cash into extra panels and storage to unlock <strong>Medium Cable (Level 4)</strong> and <strong>Contracts (Level 5)</strong>.</li>\n'
        '    </ol>\n'
        '  </div>\n'
        '  <nav class="bapg-toc" aria-label="On this page">\n'
        '    <a href="#starter-chain">Starter Quest Chain</a>\n'
        '    <a href="#breaker-wiring">Breaker Panel &amp; C1 Meter</a>\n'
        '    <a href="#equipment-table">Core Parts &amp; Unlocks</a>\n'
        '    <a href="#controls-table">PC &amp; Console Controls</a>\n'
        '    <a href="#beginner-mistakes">5 Costly Mistakes</a>\n'
        '    <a href="#faq">Wiring FAQ</a>\n'
        '  </nav>\n'
        '  <section class="bapg-section bapg-prose" id="starter-chain">\n'
        '    <h2>Starter Loop: First Power to Go Solar</h2>\n'
        '    <p>Every new save begins with <strong>$200</strong>, <strong>Level 1</strong>, five <strong>Thin Cables</strong>, and two quick-slot tools: <strong>Tester (1)</strong> and <strong>Flashlight (4)</strong>. Follow the yellow Next Goal card in the top-right corner closely because each tutorial milestone unlocks a core mechanic rather than busywork.</p>\n'
        f'    <figure class="bapg-figure">{f_crank}<figcaption>FIRST POWER (6 of 7): Follow the arrow to connect your Thin Cable from the Hand Crank into the starter Car Battery.</figcaption></figure>\n'
        '    <p>As soon as <strong>GO SOLAR</strong> starts, drop your first <strong>Flex Panel</strong> along the grass edge beside the red shed wall. Keep the panel clear of the concrete driveway where delivery vans park, then immediately open <strong>Phone (M) &rarr; Forecast</strong> to clear step 4 of 4 and unlock power sales.</p>\n'
        f'    <figure class="bapg-figure">{f_solar}<figcaption>GO SOLAR (3 of 4): Rotate the Flex Panel with R and keep the concrete driveway completely clear for Browser deliveries.</figcaption></figure>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="breaker-wiring">\n'
        '    <h2>Breaker Panel Layout &amp; C1 House Meter Wiring</h2>\n'
        '    <p>Inside your shed sits the wall-mounted <strong>Breaker Panel</strong>. Understanding its ports prevents 90% of early blackouts:</p>\n'
        '    <ul>\n'
        '      <li><strong>IN port:</strong> Receives power from your generators (Hand Crank, Flex Panels, Helix Turbines) and Car Battery bank.</li>\n'
        '      <li><strong>DATA port:</strong> Connects automation gear such as the <strong>Sunlight Sensor</strong> so your grid reacts cleanly to light conditions.</li>\n'
        '      <li><strong>C1, C2, C3, C4 outputs:</strong> Four individually switched outgoing circuits. Connect <strong>C1</strong> with the orange <strong>1kW Outdoor Cord</strong> to the blue house meter socket on the driveway wall to start earning passive meter cash.</li>\n'
        '    </ul>\n'
        f'    <figure class="bapg-figure">{f_meter}<figcaption>SELL POWER (3 of 4): Carry the orange 1kW Outdoor Cord from Breaker output C1 to the blue house meter socket by the driveway.</figcaption></figure>\n'
        '    <p>Watch the animated flow chevrons running along every wire and the top-center Watt balance bar (green generation vs. orange/red load). If your Car Battery drops to <strong>0% (Empty)</strong> and a red exclamation warning pops up over the terminals, your load exceeds generation—disconnect an extra draw or add another solar panel immediately.</p>\n'
        f'    <figure class="bapg-figure">{f_breaker}<figcaption>Inside the shed: Breaker Panel IN, DATA, and C1-C4 circuits wired to a Car Battery. Red Battery 0% alerts warn you to add more solar panels than your active draw.</figcaption></figure>\n'
        '    <p>Once you reach Level 3-4, place a <strong>Sunlight Sensor</strong> near your solar rows and wire its <strong>DATA</strong> terminal back into the panel. Reaching <strong>Grid Level 4</strong> unlocks <strong>Medium Cable</strong>, removing early Thin Cable bottlenecks before Contracts open at Level 5.</p>\n'
        f'    <figure class="bapg-figure">{f_sensor}<figcaption>Sunlight Sensor placement (with DATA port) alongside the Grid Level 4 Medium Cable milestone tracker.</figcaption></figure>\n'
        '  </section>\n'
        '  <section class="bapg-section bapg-prose" id="equipment-table">\n'
        '    <h2>Core Parts &amp; Unlock Schedule</h2>\n'
        '    <div class="bapg-table-wrap"><table class="bapg-table"><thead><tr><th>Part</th><th>Role</th><th>When It Unlocks</th><th>Practical Wiring Note</th></tr></thead>'
        f'    <tbody>{eq_rows}</tbody></table></div>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="controls-table">\n'
        '    <h2>Complete PC &amp; Console Controls</h2>\n'
        '    <div class="bapg-table-wrap"><table class="bapg-table"><thead><tr><th>Key / Button</th><th>Action</th><th>Best Time to Use It</th></tr></thead>'
        f'    <tbody>{ctrl_rows}</tbody></table></div>\n'
        '  </section>\n'
        '  <section class="bapg-section bapg-prose" id="beginner-mistakes">\n'
        '    <h2>5 Beginner Mistakes That Slow Down Level 1-5</h2>\n'
        '    <ul>\n'
        '      <li><strong>Blocking the driveway with solar panels:</strong> Parts placed in the truck lane fail placement checks and delay your Browser orders. Keep panels hugged tightly along the shed sides.</li>\n'
        '      <li><strong>Ignoring dusty Flex Panels:</strong> Solar panels lose efficiency as dust builds (for example, dropping to 85% clean). Walk over and clean them whenever a <em>Clean the Flex Panel</em> prompt appears—otherwise your battery enters nightfall half-empty.</li>\n'
        '      <li><strong>Letting the Car Battery sit at 0%:</strong> Running out of stored watts overnight ruins your <a href="/build-a-power-grid/night-report-contracts/">Night Report S grade</a> and breaks Clean Night streaks.</li>\n'
        '      <li><strong>Forgetting to collect meter cash:</strong> Without the <a href="/build-a-power-grid/gamepasses-profit-calculator/">Auto Collect pass (119 R$)</a>, cash accumulates at the driveway meter until you walk over and claim it.</li>\n'
        '      <li><strong>Buying cosmetic passes before expansion:</strong> If you spend Robux, skip Cable Colors (69 R$) early and prioritize 2x Cash (179 R$) or save for Helper Bot (249 R$).</li>\n'
        '    </ul>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="bapg-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "Beginner & Wiring FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return main, faq


def render_night_report_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    badge_rows = []
    for b in PAGES_DATA["badges"]:
        ic = img_tag(b["icon"], "", loading="lazy", cls="bapg-entity-icon")
        pill_cls = "bapg-pill-green" if b["stage"] == "Early" else ("bapg-pill-blue" if b["stage"] == "Mid" else "bapg-pill-orange")
        badge_rows.append(
            f'<tr id="badge-{esc(b["slug"])}" data-slug="{esc(b["slug"])}" data-name="{esc(b["name"])}" '
            f'data-category="{esc(b["stage"])}" data-awarded="{b["awarded"]}">'
            f'<td><div class="bapg-entity-cell">{ic}<div><strong>{esc(b["name"])}</strong></div></div></td>'
            f'<td><span class="bapg-pill {pill_cls}">{esc(b["stage"])}</span></td>'
            f'<td class="bapg-num">{b["awarded"]:,}</td>'
            f'<td class="bapg-num">{b["win_rate_pct"]:.1f}%</td>'
            f'<td>{esc(b["official_desc"])}</td>'
            f'<td>{esc(b["how_to_unlock"])}</td>'
            '</tr>'
        )
    empty_row = '<tr data-empty-row hidden><td colspan="6">No badges match your filter. Click Reset to view all 10 official badges.</td></tr>'

    f_hosp = img_tag(
        "/assets/build-a-power-grid/frames/hospital-emergency-contract.webp",
        "Battery Charger pad at 55 dollars per kWh and 120 W with glowing green charging plug beside a Hospital Emergency contract alert requiring 53 W share and 30 percent keep",
        loading="lazy",
    )
    f_clean = img_tag(
        "/assets/build-a-power-grid/frames/charger-clean-panel.webp",
        "Battery Charger OPEN at 50 dollars per kWh and 120 W with waiting customer, 724 W input, 95 percent battery, and Next Goal Clean the Flex Panel Dusty 85 percent clean",
        loading="lazy",
    )

    faq = [
        {
            "q": "Why is S Streak 10 the rarest badge in Build a Power Grid?",
            "a": "Only 1,979 players (0.9% daily win rate) held S Streak 10 at our Jan 2, 2027 API snapshot because a single overnight blackout, dirty solar array, or overcommitted emergency contract resets your streak back to zero."
        },
        {
            "q": "How do you earn the Clean Night badge?",
            "a": "Power all connected customers through the entire night using 100% clean power—Hand Crank, solar Flex Panels, wind Helix Turbines, and clean stored battery power—without burning fossil-fuel generators."
        },
        {
            "q": "Should I accept every Hospital Emergency contract?",
            "a": "No. Look at the Share wattage and uptime timer (for example, Share 53 W with a 128 W target over 1:54). If accepting pushes your net wattage negative or drains your battery before dusk, press Dismiss so you protect your Night Report S streak."
        },
        {
            "q": "How do you trigger and complete First Fix?",
            "a": "Equip the Tester (key 1) to inspect parts for faults and respond to maintenance prompts like Clean the Flex Panel (Dusty: 85% clean). Repairing or cleaning your first flagged issue unlocks First Fix."
        }
    ]

    main = (
        '<main id="main-content" class="bapg-main">\n'
        f'  {render_breadcrumbs(page)}\n'
        '  <div class="bapg-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <div class="bapg-meta-line"><span>Heartopia.Life</span><span>Updated {esc(PAGES_DATA["updated"])}</span><span>Data: Official Roblox Badges API (10 Badges)</span></div>\n'
        '    <p class="bapg-lead">Search and filter all 10 official Build a Power Grid badges with Jan 2, 2027 API completion counts, then follow verified strategies for Night Report S streaks, Clean Night, Contracts, First Fix maintenance, Workshop upgrades, and City Grid exports.</p>\n'
        '  </div>\n'
        '  <div class="bapg-answer-box">\n'
        '    <h2 class="bapg-answer-kicker">All 10 Official Badges Database (Early, Mid &amp; Endgame)</h2>\n'
        '    <p>Four starter badges have 687K+ winners (led by First Spark at 1.06M), while completion drops at <strong>First Fix (162.9K)</strong>, <strong>First Contract (139.0K)</strong>, <strong>First Upgrade (61.4K)</strong>, and the 3 endgame badges below 6.3K. Filter by stage below.</p>\n'
        '    <div data-filter-table="badges-table" data-param-name="stage" data-entity-param="badge">\n'
        '      <div class="bapg-filter-bar">\n'
        '        <div class="bapg-field"><label for="badge-search">Search badge or unlock</label><input id="badge-search" type="search" placeholder="e.g. City Grid, Clean Night, Workshop" data-filter-search></div>\n'
        '        <div class="bapg-field"><label for="badge-stage">Progression stage</label><select id="badge-stage" data-filter-select><option value="all">All stages (10)</option><option value="Early">Early (4)</option><option value="Mid">Mid (3)</option><option value="Endgame">Endgame (3)</option></select></div>\n'
        '        <div class="bapg-field"><label for="badge-sort">Sort order</label><select id="badge-sort" data-filter-sort><option value="awarded-desc">Most unlocked first</option><option value="awarded-asc">Rarest first</option><option value="name-asc">Name A-Z</option></select></div>\n'
        '        <button type="button" class="bapg-btn bapg-btn-light" data-filter-reset>Reset</button>\n'
        '      </div>\n'
        '      <div class="bapg-filter-meta"><span data-filter-count aria-live="polite">Showing 10 of 10 entries</span><span>Official snapshot: Jan 2, 2027</span></div>\n'
        '      <div class="bapg-table-wrap">\n'
        '        <table id="badges-table" class="bapg-table"><thead><tr><th>Badge</th><th>Stage</th><th>Awarded</th><th>Win Rate</th><th>Official Requirement</th><th>How to Unlock</th></tr></thead>'
        f'        <tbody>{"".join(badge_rows)}{empty_row}</tbody></table>\n'
        '      </div>\n'
        '    </div>\n'
        '  </div>\n'
        '  <nav class="bapg-toc" aria-label="On this page">\n'
        '    <a href="#s-rank-strategy">Night Report S &amp; S Streak 10</a>\n'
        '    <a href="#clean-night">Clean Night Rules</a>\n'
        '    <a href="#contracts">Contracts &amp; Hospital Emergency</a>\n'
        '    <a href="#maintenance-workshop">First Fix &amp; Workshop Upgrades</a>\n'
        '    <a href="#city-grid">1 MWh &amp; City Grid Endgame</a>\n'
        '    <a href="#faq">Badges FAQ</a>\n'
        '  </nav>\n'
        '  <section class="bapg-section bapg-prose" id="s-rank-strategy">\n'
        '    <h2>How to Consistently Earn S on Your Night Report (and S Streak 10)</h2>\n'
        '    <p>Every night cycle grades your grid performance on the <strong>Night Report</strong>. Getting your <em>First S</em> happens quickly in the early backyard, but holding <strong>S Streak 10</strong> (only 1,979 completions) requires disciplined reserve planning:</p>\n'
        '    <ol>\n'
        '      <li><strong>Check Phone (M) &rarr; Forecast every afternoon:</strong> Do not wait until the top timer says Night in 1:00. Check weather early so you know whether wind turbines will offset zero solar generation overnight.</li>\n'
        '      <li><strong>Enter sunset at 90%+ battery reserve:</strong> Before nightfall, ensure your top bar shows strong green surplus (for example, +724 W against -52 W load) and nearly full batteries. Model your exact safety margin in our <a href="/build-a-power-grid/gamepasses-profit-calculator/#grid-calculator">Grid Profit &amp; Night Battery Calculator</a>.</li>\n'
        '      <li><strong>Clean dusty panels before 4:00 PM:</strong> Dusty Flex Panels silently cut charging rates in late afternoon, leaving you short right before sunrise.</li>\n'
        '      <li><strong>Pause risky expansion at dusk:</strong> Never rewire your main Breaker Panel or disconnect batteries right before sunset, and dismiss marginal contracts when chasing night 7-10 of your streak.</li>\n'
        '    </ol>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="clean-night">\n'
        '    <h2>Clean Night: 100% Renewable Overnight Setup</h2>\n'
        '    <p><strong>Clean Night</strong> requires powering customers all night on 100% clean power. The easiest way to secure it early is before you ever rely on fuel-burning generators: stack extra <strong>Car Batteries</strong> fed by <strong>Flex Panels</strong> during the day and pair them with a <strong>Helix Turbine</strong> for passive nighttime wind watts. Keep your active customer load modest on the night you target the badge so your clean battery reserve lasts comfortably past sunrise.</p>\n'
        '  </section>\n'
        '  <section class="bapg-section bapg-prose" id="contracts">\n'
        '    <h2>Contracts &amp; Emergency Events (Level 5+)</h2>\n'
        '    <p>Contracts unlock at <strong>Grid Level 5</strong> (accessible via top-right clipboard <strong>N</strong> and live alert popups). Timed emergencies—such as <strong>HOSPITAL EMERGENCY</strong>—ask you to dedicate a specific wattage share while maintaining high uptime over a short countdown (for instance, a 1:54 window demanding 128 W target with Share 53 W / Keep 30%).</p>\n'
        '    <ul>\n'
        '      <li><strong>Check spare Watts before clicking Accept:</strong> Compare the contract&apos;s required Share wattage against your current green surplus on the top HUD bar.</li>\n'
        '      <li><strong>Keep customer plugs moving simultaneously:</strong> Remember to grab the glowing green plug beside your Battery Charger pad whenever a customer drops off a battery so charging revenue does not stall during a contract.</li>\n'
        '      <li><strong>Use Dismiss strategically:</strong> Dismissing an under-supplied emergency contract protects your main battery reserve and Night Report grade.</li>\n'
        '    </ul>\n'
        f'    <figure class="bapg-figure">{f_hosp}<figcaption>Live Hospital Emergency contract card (1:54 timer, 0/128 W uptime bar, Share 53 W / Keep 30%, Accept/Dismiss) beside a 120 W Battery Charger set to $55/kWh.</figcaption></figure>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="maintenance-workshop">\n'
        '    <h2>First Fix Maintenance &amp; Workshop Upgrades</h2>\n'
        '    <p>Around mid-game, parts begin accumulating wear—dust on Flex Panels, lubrication needs on rotating hardware, and topping up fuel generators. This is why <strong>First Fix</strong> (162.9K) and <strong>First Upgrade</strong> (61.4K) separate casual starters from active builders.</p>\n'
        '    <ul>\n'
        '      <li><strong>Spot issues fast with Tester (1):</strong> Equip the Tester and aim at low-output parts to inspect health and dust percentages.</li>\n'
        '      <li><strong>Automate maintenance later:</strong> Once your lot holds a dozen parts, <a href="/build-a-power-grid/gamepasses-profit-calculator/?pass=helper-bot#passes-table">Helper Bot (249 R$)</a> automatically cleans, greases, and tops up gear so wear never ruins a Night Report.</li>\n'
        '      <li><strong>Upgrade before spamming clutter:</strong> Upgrading core parts at the <strong>Workshop</strong> raises Watt density per square foot, letting you clear <em>First Upgrade</em> and delay buying Bigger Lot.</li>\n'
        '    </ul>\n'
        f'    <figure class="bapg-figure">{f_clean}<figcaption>Next Goal alert showing Clean the Flex Panel (Dusty: 85% clean) alongside a healthy +724 W input / -52 W load balance and 95% battery reserve.</figcaption></figure>\n'
        '  </section>\n'
        '  <section class="bapg-section bapg-prose" id="city-grid">\n'
        '    <h2>Endgame Scaling: 1 MWh Delivered &amp; Sold to the City</h2>\n'
        '    <p>Fewer than 6,300 players have crossed <strong>1 MWh Delivered</strong> (6,263 winners; 1,000 kWh total delivered) or <strong>Sold to the City</strong> (4,104 winners). At 120 W per starter Battery Charger, reaching 1 MWh purely on a starter pad would take days—so focus on upgrading cables at Grid Level 4 (Medium Cable), upgrading output hardware at the Workshop, hiring workers and expanding into the Beach/Mega Plant maps from the Lightning Update, and exporting high-watt surplus directly onto the <strong>City Grid</strong>. Review cabling basics anytime in our <a href="/build-a-power-grid/beginner-wiring-guide/#breaker-wiring">Breaker Panel &amp; Wiring Guide</a>.</p>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="bapg-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "Night Report & Badges FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return main, faq


def render_passes_calc_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    total_robux = sum(p["price"] for p in PAGES_DATA["game_passes"])
    pass_rows = []
    pass_checks = []
    for gp in PAGES_DATA["game_passes"]:
        ic = img_tag(gp["icon"], "", loading="lazy", cls="bapg-entity-icon")
        tier_cls = "bapg-pill-orange" if gp["priority_rank"] == 1 else ("bapg-pill-green" if gp["priority_rank"] <= 3 else ("bapg-pill-blue" if gp["priority_rank"] <= 5 else "bapg-pill-slate"))
        pass_rows.append(
            f'<tr id="pass-{esc(gp["slug"])}" data-slug="{esc(gp["slug"])}" data-name="{esc(gp["name"])}" '
            f'data-category="{esc(gp["category"])}" data-price="{gp["price"]}" data-rank="{gp["priority_rank"]}">'
            f'<td><div class="bapg-entity-cell">{ic}<div><strong>{esc(gp["name"])}</strong></div></div></td>'
            f'<td class="bapg-num">{gp["price"]} R$</td>'
            f'<td>{esc(gp["category"])}</td>'
            f'<td><span class="bapg-pill {tier_cls}">{esc(gp["priority"])}</span></td>'
            f'<td>{esc(gp["official_desc"])}</td>'
            f'<td>{esc(gp["verdict"])} <strong>F2P tip:</strong> {esc(gp["free_alternative"])}</td>'
            '</tr>'
        )
        checked = " checked" if gp["slug"] == "2x-cash" else ""
        pass_checks.append(
            f'<label class="bapg-check-label">'
            f'<input type="checkbox" data-pass-slug="{esc(gp["slug"])}" data-pass-price="{gp["price"]}"{checked}>'
            f'<span>{esc(gp["name"])} ({gp["price"]} R$)</span></label>'
        )

    empty_row = '<tr data-empty-row hidden><td colspan="6">No Game Passes match your filter. Click Reset to view all 7 official passes.</td></tr>'
    f_charger = img_tag(
        "/assets/build-a-power-grid/frames/charger-clean-panel.webp",
        "Battery Charger station displaying OPEN, 50 dollars per kWh, and 120 W load while a customer waits with a portable battery",
        loading="lazy",
    )

    faq = [
        {
            "q": "How much do all 7 Build a Power Grid Game Passes cost together?",
            "a": "Buying all 7 official Game Passes totals 1,093 Robux: Cable Colors (69 R$), Express Delivery (79 R$), Auto Collect (119 R$), 2x Cash (179 R$), Bigger Lot (199 R$), VIP (199 R$), and Helper Bot (249 R$)."
        },
        {
            "q": "What is the best Game Pass if I only have 200 Robux?",
            "a": "Buy 2x Cash (179 Robux). It doubles customer payouts across your entire progression curve, speeding up Level 4 Medium Cables, Workshop upgrades, and new sites far faster than VIP or Bigger Lot."
        },
        {
            "q": "What exactly does Helper Bot (249 Robux) automate?",
            "a": "According to its official Roblox description, Helper Bot cleans, greases, and tops up your parts automatically. That removes manual dust wiping on Flex Panels and keeps fuel and mechanical parts running smoothly for Night Report S streaks."
        },
        {
            "q": "What is the best $/kWh price to set on Battery Chargers?",
            "a": "In-game pricing is adjustable—live runs commonly operate around $40 to $55 per kWh on starter 120 W Battery Chargers. Raise rates gradually while customers keep queuing; if foot traffic slows, step the price back down by $5/kWh."
        }
    ]

    main = (
        '<main id="main-content" class="bapg-main">\n'
        f'  {render_breadcrumbs(page)}\n'
        '  <div class="bapg-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <div class="bapg-meta-line"><span>Heartopia.Life</span><span>Updated {esc(PAGES_DATA["updated"])}</span><span>Data: Official Roblox Game Passes API (7 Passes · {total_robux:,} R$ Total)</span></div>\n'
        '    <p class="bapg-lead">Compare every official Build a Power Grid Game Pass with exact Robux pricing, F2P alternatives, and buy priority—then model your net Watt surplus, overnight battery safety, and $/kWh charger payouts below.</p>\n'
        '  </div>\n'
        '  <div class="bapg-answer-box">\n'
        '    <h2 class="bapg-answer-kicker">All 7 Official Game Passes (Ranked by Progression Value)</h2>\n'
        f'    <p>All 7 passes total <strong>{total_robux:,} Robux</strong>: prioritize <strong>2x Cash (179 R$)</strong> early and <strong>Helper Bot (249 R$)</strong> mid-game. Filter by category or sort by price below.</p>\n'
        '    <div data-filter-table="passes-table" data-param-name="cat" data-entity-param="pass">\n'
        '      <div class="bapg-filter-bar">\n'
        '        <div class="bapg-field"><label for="pass-search">Search Game Pass or effect</label><input id="pass-search" type="search" placeholder="e.g. Helper Bot, blueprint, drone" data-filter-search></div>\n'
        '        <div class="bapg-field"><label for="pass-cat">Category</label><select id="pass-cat" data-filter-select><option value="all">All categories (7)</option><option value="Income">Income (1)</option><option value="Automation">Automation (2)</option><option value="Expansion">Expansion (1)</option><option value="Convenience">Convenience (1)</option><option value="Utility &amp; Cosmetic">Utility &amp; Cosmetic (1)</option><option value="Cosmetic">Cosmetic (1)</option></select></div>\n'
        '        <div class="bapg-field"><label for="pass-sort">Sort order</label><select id="pass-sort" data-filter-sort><option value="rank-asc">Best buy priority</option><option value="price-asc">Cheapest Robux first</option><option value="price-desc">Highest Robux first</option><option value="name-asc">Name A-Z</option></select></div>\n'
        '        <button type="button" class="bapg-btn bapg-btn-light" data-filter-reset>Reset</button>\n'
        '      </div>\n'
        '      <div class="bapg-filter-meta"><span data-filter-count aria-live="polite">Showing 7 of 7 entries</span><span>Official Robux prices verified Jan 2, 2027</span></div>\n'
        '      <div class="bapg-table-wrap">\n'
        '        <table id="passes-table" class="bapg-table"><thead><tr><th>Game Pass</th><th>Price</th><th>Category</th><th>Priority</th><th>Official Description</th><th>Value Verdict &amp; F2P Tip</th></tr></thead>'
        f'        <tbody>{"".join(pass_rows)}{empty_row}</tbody></table>\n'
        '      </div>\n'
        '    </div>\n'
        '  </div>\n'
        '  <nav class="bapg-toc" aria-label="On this page">\n'
        '    <a href="#grid-calculator">Live Grid Profit &amp; Night Calculator</a>\n'
        '    <a href="#buy-order">Best Buy Order by Robux Budget</a>\n'
        '    <a href="#charger-pricing">Battery Charger $/kWh Strategy</a>\n'
        '    <a href="#faq">Game Passes FAQ</a>\n'
        '  </nav>\n'
        '  <section class="bapg-section" id="grid-calculator">\n'
        '    <h2>Interactive Grid Surplus, Night Battery &amp; Robux Calculator</h2>\n'
        '    <p>Enter your top-HUD wattage numbers, active 120 W Battery Chargers, and custom $/kWh rate to check overnight blackout risk and model continuous charging revenue (calculated via standard <code>kW &times; $/kWh &times; multiplier</code>).</p>\n'
        '    <form id="bapg-profit-calc" class="bapg-calc-grid" onsubmit="return false;">\n'
        '      <div class="bapg-calc-inputs">\n'
        '        <div class="bapg-field"><label for="calc-gen-w">Total Generation (W)</label><input id="calc-gen-w" type="number" min="0" step="10" value="360"></div>\n'
        '        <div class="bapg-field"><label for="calc-load-w">Base Grid / House Load (W)</label><input id="calc-load-w" type="number" min="0" step="5" value="60"></div>\n'
        '        <div class="bapg-field"><label for="calc-chargers">Active 120 W Chargers</label><input id="calc-chargers" type="number" min="0" max="30" step="1" value="1"></div>\n'
        '        <div class="bapg-field"><label for="calc-rate">Charger Rate ($/kWh)</label><input id="calc-rate" type="number" min="1" max="500" step="5" value="50"></div>\n'
        '        <div class="bapg-field"><label for="calc-batt-wh">Stored Battery Bank (Wh)</label><input id="calc-batt-wh" type="number" min="0" step="10" value="200"></div>\n'
        '        <div class="bapg-field"><label for="calc-night-min">Night Duration (Minutes)</label><input id="calc-night-min" type="number" min="1" max="60" step="1" value="5"></div>\n'
        '        <div class="bapg-calc-passes">\n'
        '          <strong>Select Game Passes to Budget &amp; Model</strong>\n'
        f'          <div class="bapg-pass-checks">{"".join(pass_checks)}</div>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div class="bapg-calc-out" aria-live="polite">\n'
        '        <h3>Live Telemetry Output</h3>\n'
        '        <div class="bapg-calc-row"><span>Daytime Net Surplus</span><strong id="out-net-w">+180 W</strong></div>\n'
        '        <div class="bapg-calc-row"><span>Overnight Energy Need</span><strong id="out-night-wh">15.0 Wh needed</strong></div>\n'
        '        <div class="bapg-calc-row"><span>Night Report S Safety</span><strong id="out-night-status">Safe (999% reserve)</strong></div>\n'
        '        <div class="bapg-calc-row"><span>Modeled Charger Revenue</span><strong id="out-hourly-rev">$12.00 / hr (2x Cash)</strong></div>\n'
        '        <div class="bapg-calc-row"><span>Selected Passes Budget</span><strong id="out-robux-total">179 R$</strong></div>\n'
        '        <div class="bapg-calc-verdict" id="out-verdict">Under these inputs, battery reserve covers the modeled night load with 2x Cash active. Helper Bot (249 R$) is the next efficiency pick once cleaning Flex Panels slows down your day.</div>\n'
        '      </div>\n'
        '    </form>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="buy-order">\n'
        '    <h2>Recommended Game Pass Buy Order by Budget</h2>\n'
        '    <div class="bapg-two-col">\n'
        '      <div class="bapg-card">\n'
        '        <h3>Low Budget (Under 200 R$)</h3>\n'
        '        <p>Pick <strong>2x Cash (179 R$)</strong> over any combination of Express Delivery + Cable Colors. Doubling customer payments accelerates every part purchase, Workshop upgrade, and site expansion from Level 2 onward.</p>\n'
        '      </div>\n'
        '      <div class="bapg-card">\n'
        '        <h3>Mid Budget (300-450 R$)</h3>\n'
        '        <p>Pair <strong>2x Cash (179 R$)</strong> with <strong>Helper Bot (249 R$)</strong> for <strong>428 R$</strong> total. Together they solve the two biggest mid-game bottlenecks: funding upgrades and preventing dusty panels from breaking <a href="/build-a-power-grid/night-report-contracts/">S Streak 10</a>.</p>\n'
        '      </div>\n'
        '    </div>\n'
        '    <p>Once your core income and maintenance are automated, <strong>Auto Collect (119 R$)</strong> removes meter trips and <strong>Bigger Lot (199 R$)</strong> opens floor space for high-wattage solar and turbine farms chasing 1 MWh Delivered and City Grid sales. Treat <strong>VIP (199 R$)</strong> and <strong>Cable Colors (69 R$)</strong> as pure luxury extras unless you specifically want a second blueprint slot.</p>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="bapg-ad-slot"></div>\n'
        '  <section class="bapg-section bapg-prose" id="charger-pricing">\n'
        '    <h2>Battery Charger Pricing Strategy ($/kWh)</h2>\n'
        '    <p>Your first <strong>Battery Charger</strong> arrives in the Level 2 Station Crate and draws <strong>120 W</strong> while charging customer batteries. Live gameplay runs commonly set rates between <strong>$40/kWh and $55/kWh</strong> (as an adjustable example, not a fixed cap) alongside small completion bonuses.</p>\n'
        '    <ul>\n'
        '      <li><strong>Never run chargers on a negative Watt bar:</strong> Each active 120 W charger eats significant starter power. Keep daytime generation above base load plus 120 W per pad.</li>\n'
        '      <li><strong>Plug customers in immediately:</strong> Watch for the yellow exclamation icon over waiting customers and attach the glowing green charging plug right away to keep throughput high.</li>\n'
        '      <li><strong>Verify starter wiring first:</strong> If your charger stays unpowered, re-check your <a href="/build-a-power-grid/beginner-wiring-guide/#breaker-wiring">Breaker Panel C1-C4 switches</a> and Car Battery percentage.</li>\n'
        '    </ul>\n'
        f'    <figure class="bapg-figure">{f_charger}<figcaption>Example 120 W Battery Charger set to $50/kWh during a live run with +724 W generation and 95% battery reserve.</figcaption></figure>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="bapg-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "Game Passes & Profit Calculator FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return main, faq


def render_about_page(page: dict) -> tuple[str, list[dict] | None]:
    main = (
        '<main id="main-content" class="bapg-main">\n'
        '  <div class="bapg-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <div class="bapg-meta-line"><span>Heartopia.Life</span><span>Updated {esc(PAGES_DATA["updated"])}</span><span>Place ID 121110271775177</span></div>\n'
        '    <p class="bapg-lead">How this independent Build a Power Grid guide hub verifies Roblox metadata, gameplay mechanics, and update changes.</p>\n'
        '  </div>\n'
        '  <section class="bapg-section bapg-prose">\n'
        '    <h2>Independent Fan Site Notice</h2>\n'
        '    <p>This Build a Power Grid section is an unofficial fan guide hosted on Heartopia.Life. It is not affiliated with, endorsed by, or sponsored by <strong>Garage Startup</strong>, developer <strong>Kolvin</strong>, or <strong>Roblox Corporation</strong>. All game names, badges, icons, and trademarks belong to their respective owners.</p>\n'
        '    <h2>How We Compile and Update Facts</h2>\n'
        '    <ul>\n'
        '      <li><strong>Official Roblox API Snapshots:</strong> Game Pass prices (69-249 R$), official descriptions, all 10 badge names, award counts, and live availability are pulled directly from Roblox public APIs for Universe <code>10783460454</code> and Place <code>121110271775177</code>.</li>\n'
        '      <li><strong>Live Gameplay Verification:</strong> HUD menus, PC and console shortcuts, Breaker Panel C1-C4 wiring, Flex Panel dust alerts, and Hospital Emergency contract parameters are cross-checked against recorded in-game footage.</li>\n'
        '      <li><strong>Entity Separation:</strong> We strictly separate Garage Startup&apos;s <em>Build a Power Grid</em> from similarly named Roblox experiences (such as <em>Backyard Power Tycoon</em>, <em>Power a City</em>, and <em>Power Grid Simulator</em>) so wrong-game codes never pollute our tables.</li>\n'
        '    </ul>\n'
        '    <h2>Scope of This Hub</h2>\n'
        '    <p>Current coverage includes <a href="/build-a-power-grid/codes/">Codes &amp; Free Daily Crates</a>, the <a href="/build-a-power-grid/beginner-wiring-guide/">Beginner &amp; Wiring Guide</a>, the <a href="/build-a-power-grid/night-report-contracts/">Night Report, Contracts &amp; 10 Badges Database</a>, and the <a href="/build-a-power-grid/gamepasses-profit-calculator/">7 Game Passes &amp; Grid Profit Calculator</a>. To flag a newly released code or patch change, visit our <a href="/build-a-power-grid/contact/">Contact page</a>.</p>\n'
        '  </section>\n'
        '</main>'
    )
    return main, None


def render_contact_page(page: dict) -> tuple[str, list[dict] | None]:
    email = PAGES_DATA["contact_email"]
    main = (
        '<main id="main-content" class="bapg-main">\n'
        '  <div class="bapg-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <div class="bapg-meta-line"><span>Heartopia.Life</span><span>Updated {esc(PAGES_DATA["updated"])}</span><span>Editorial Corrections</span></div>\n'
        '    <p class="bapg-lead">Send new Build a Power Grid promo codes, patch adjustments, or badge and Game Pass corrections to our editorial inbox.</p>\n'
        '  </div>\n'
        '  <section class="bapg-section bapg-prose">\n'
        '    <h2>Editorial Email</h2>\n'
        f'    <p>Reach the Build a Power Grid guide editors at <a href="mailto:{esc(email)}">{esc(email)}</a>.</p>\n'
        '    <h2>Helpful Reports to Send</h2>\n'
        '    <ul>\n'
        '      <li><strong>New Promo Codes or HUD Changes:</strong> Let us know if Garage Startup adds a Codes button or posts an official code in the Roblox group or experience description.</li>\n'
        '      <li><strong>Balance &amp; Wattage Changes:</strong> Report updated Battery Charger wattage, new cable tiers above Medium Cable, or Workshop upgrade adjustments.</li>\n'
        '      <li><strong>New Badges, Contracts &amp; Game Passes:</strong> Share screenshots or official patch notes when new sites, contracts, or Robux passes launch.</li>\n'
        '    </ul>\n'
        '    <p>Note that Heartopia.Life is an unofficial guide site and cannot restore lost Roblox saves, refund Robux Game Passes, or process in-game moderation appeals. For account or billing support, contact Roblox Support directly or use the in-game Feedback button (key J).</p>\n'
        '  </section>\n'
        '</main>'
    )
    return main, None


def build_all(as_of: datetime) -> list[Path]:
    codes_state = resolve_codes_state(CODES_DATA, as_of)
    written = []
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        if slug == "":
            main_html, faq = render_hub_page(page, codes_state)
            out_path = ROOT / "build-a-power-grid/index.html"
        elif slug == "codes":
            page_eff = {**page, "description": codes_state["meta_desc"]}
            main_html, faq = render_codes_page(page_eff, codes_state)
            out_path = ROOT / "build-a-power-grid/codes/index.html"
            html_out = render_shell(page_eff, main_html, faq).replace("\r\n", "\n")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(html_out.encode("utf-8"))
            written.append(out_path)
            continue
        elif slug == "beginner-wiring-guide":
            main_html, faq = render_beginner_page(page, codes_state)
            out_path = ROOT / "build-a-power-grid/beginner-wiring-guide/index.html"
        elif slug == "night-report-contracts":
            main_html, faq = render_night_report_page(page, codes_state)
            out_path = ROOT / "build-a-power-grid/night-report-contracts/index.html"
        elif slug == "gamepasses-profit-calculator":
            main_html, faq = render_passes_calc_page(page, codes_state)
            out_path = ROOT / "build-a-power-grid/gamepasses-profit-calculator/index.html"
        elif slug == "about":
            main_html, faq = render_about_page(page)
            out_path = ROOT / "build-a-power-grid/about/index.html"
        elif slug == "contact":
            main_html, faq = render_contact_page(page)
            out_path = ROOT / "build-a-power-grid/contact/index.html"
        else:
            raise ValueError(f"Unknown page slug: {slug}")

        html_out = render_shell(page, main_html, faq).replace("\r\n", "\n")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(html_out.encode("utf-8"))
        written.append(out_path)
    return written


def run_self_test() -> None:
    # 1. Zero active codes current live state
    st0 = resolve_codes_state(CODES_DATA, parse_iso_utc(CODES_DATA["updated_utc"]))
    assert st0["active_count"] == 0, f"Expected 0 active codes, got {st0['active_count']}"
    assert "0 active codes" in st0["status_banner"]

    # 2. Simulated future live code, expiry, and review_by assertions
    sim = copy.deepcopy(CODES_DATA)
    sim["live"] = True
    sim["redeem_ui_present"] = True
    sim["codes"] = [
        {"code": "GRID100", "reward": "$500 Cash", "added": "2027-01-01", "expires_at": "2027-01-10T00:00:00Z", "review_by": "2027-01-05"},
    ]
    st_before = resolve_codes_state(sim, parse_iso_utc("2026-12-31T23:59:00Z"))
    assert st_before["active_count"] == 0 and st_before["state_mode"] == "live_zero", "Future code leaked before added date"

    st_active = resolve_codes_state(sim, parse_iso_utc("2027-01-02T12:00:00Z"))
    assert st_active["active_count"] == 1 and st_active["needs_review"] == 0 and st_active["state_mode"] == "active"

    st_review = resolve_codes_state(sim, parse_iso_utc("2027-01-06T00:00:00Z"))
    assert st_review["active_count"] == 1 and st_review["needs_review"] == 1

    st_expired = resolve_codes_state(sim, parse_iso_utc("2027-01-11T00:00:00Z"))
    assert st_expired["active_count"] == 0 and len(st_expired["expired"]) == 1 and st_expired["state_mode"] == "live_zero"

    # 2b. Full-HTML 3-state conflict scan across Hub + Codes (body, captions, meta description, FAQ, JSON-LD)
    hub_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "")
    codes_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "codes")

    # State 1: unlaunched (live=False)
    h0_main, h0_faq = render_hub_page(hub_page, st0)
    h0_html = render_shell(hub_page, h0_main, h0_faq)
    c0_eff = {**codes_page, "description": st0["meta_desc"]}
    c0_main, c0_faq = render_codes_page(c0_eff, st0)
    c0_html = render_shell(c0_eff, c0_main, c0_faq)
    assert "Codes (0 Active)" in h0_html and "has not released any promo codes" in h0_html
    assert "No active promo codes released yet" in c0_html and "no Codes icon" in c0_html

    # State 2: live=True + 1 active code (zero "no codes / no button" conflicts across Hub, Codes, AND related guides)
    beg_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "beginner-wiring-guide")
    nr_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "night-report-contracts")
    gp_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "gamepasses-profit-calculator")
    h1_main, h1_faq = render_hub_page(hub_page, st_active)
    h1_html = render_shell(hub_page, h1_main, h1_faq)
    c1_eff = {**codes_page, "description": st_active["meta_desc"]}
    c1_main, c1_faq = render_codes_page(c1_eff, st_active)
    c1_html = render_shell(c1_eff, c1_main, c1_faq)
    b1_main, b1_faq = render_beginner_page(beg_page, st_active)
    b1_html = render_shell(beg_page, b1_main, b1_faq)
    n1_main, _ = render_night_report_page(nr_page, st_active)
    g1_main, _ = render_passes_calc_page(gp_page, st_active)
    for bad in ("Codes (0 Active)", "has not released any promo codes", "no Codes HUD button", "no Codes button", "no Codes icon", "No active promo codes released yet", "no code menu yet"):
        assert bad not in h1_html, f"Active hub HTML conflict: {bad}"
        assert bad not in c1_html, f"Active codes HTML conflict: {bad}"
        assert bad not in b1_html, f"Active related guide HTML conflict: {bad}"
    assert "GRID100" in h1_html and "GRID100" in c1_html and 'data-copy-code="GRID100"' in c1_html
    assert esc(st_active["meta_desc"]) in b1_html and esc(st_active["meta_desc"]) in n1_main and esc(st_active["meta_desc"]) in g1_main

    # State 2c: live=True + redeem_ui_present=False must NOT tell players to open/redeem in the in-game Codes panel (lead, steps, FAQ, Hub FAQ)
    sim_no_ui = copy.deepcopy(sim)
    sim_no_ui["redeem_ui_present"] = False
    st_act_no_ui = resolve_codes_state(sim_no_ui, parse_iso_utc("2027-01-02T12:00:00Z"))
    h_no_ui_main, h_no_ui_faq = render_hub_page(hub_page, st_act_no_ui)
    h_no_ui_html = render_shell(hub_page, h_no_ui_main, h_no_ui_faq)
    c_no_ui_eff = {**codes_page, "description": st_act_no_ui["meta_desc"]}
    c_no_ui_main, c_no_ui_faq = render_codes_page(c_no_ui_eff, st_act_no_ui)
    c_no_ui_html = render_shell(c_no_ui_eff, c_no_ui_main, c_no_ui_faq)
    for bad_ui in ("Open the in-game Codes panel", "open the in-game Codes box", "Redeem them in the in-game Codes panel", "redeem it in-game"):
        assert bad_ui not in h_no_ui_html, f"No-UI active hub conflict: {bad_ui}"
        assert bad_ui not in c_no_ui_html, f"No-UI active codes conflict: {bad_ui}"
    assert "Watch for the in-game Codes box rollout" in h_no_ui_html
    assert "watch for the in-game Codes menu rollout" in c_no_ui_html

    st_exp_no_ui = resolve_codes_state(sim_no_ui, parse_iso_utc("2027-01-11T00:00:00Z"))
    ce_no_ui_main, _ = render_codes_page({**codes_page, "description": st_exp_no_ui["meta_desc"]}, st_exp_no_ui)
    assert "Open the in-game Codes panel" not in ce_no_ui_main and "redeem it in-game" not in ce_no_ui_main

    # State 3: live=True + 0 active (all expired; zero "not released yet / no code system launched" conflicts)
    h2_main, h2_faq = render_hub_page(hub_page, st_expired)
    h2_html = render_shell(hub_page, h2_main, h2_faq)
    c2_eff = {**codes_page, "description": st_expired["meta_desc"]}
    c2_main, c2_faq = render_codes_page(c2_eff, st_expired)
    c2_html = render_shell(c2_eff, c2_main, c2_faq)
    b2_main, b2_faq = render_beginner_page(beg_page, st_expired)
    b2_html = render_shell(beg_page, b2_main, b2_faq)
    for bad in ("No active promo codes released yet", "has not added a code redemption menu", "no code system has launched", "no Codes icon", "no code menu yet"):
        assert bad not in h2_html, f"Expired hub HTML conflict: {bad}"
        assert bad not in c2_html, f"Expired codes HTML conflict: {bad}"
        assert bad not in b2_html, f"Expired related guide HTML conflict: {bad}"
    assert "GRID100" in c2_html and "No active promo codes right now" in c2_html
    assert esc(st_expired["meta_desc"]) in b2_html

    # 3. Calculator formula parity assertions (including B01 exact shortfall & 98.5% -> 99% half-up parity)
    m1 = compute_grid_model(360, 60, 200, 5, 1, 50, True)
    assert m1["total_load_w"] == 180 and m1["net_w"] == 180 and m1["night_need_wh"] == 15.0 and m1["status"] == "Safe" and m1["rev_per_hr"] == 12.0, m1
    m2 = compute_grid_model(200, 100, 10, 10, 2, 40, False)
    assert m2["total_load_w"] == 340 and m2["net_w"] == -140 and m2["is_shortfall"] and m2["status"] == "Blackout Risk" and m2["rev_per_hr"] == 9.6, m2
    # B01a: 110 Wh vs 110.4167 Wh (99.6226%) MUST be Blackout Risk & 99% (never rounded up to 100% Tight/Safe)
    m_b01 = compute_grid_model(200, 125, 110, 53, 0, 50, False)
    assert m_b01["is_shortfall"] is True and m_b01["status"] == "Blackout Risk" and m_b01["coverage_pct"] == 99, m_b01
    # B01b: 98.5 Wh vs 100 Wh (98.5%) MUST be Blackout Risk & 99% in BOTH JS and Python (half-up rounding parity)
    m_b01_half = compute_grid_model(200, 100, 98.5, 60, 0, 50, False)
    assert m_b01_half["is_shortfall"] is True and m_b01_half["status"] == "Blackout Risk" and m_b01_half["coverage_pct"] == 99, m_b01_half
    assert half_up_round(98.5) == 99 and half_up_round(100.5) == 101

    # 4. Data integrity checks
    assert len(PAGES_DATA["badges"]) == 10
    assert len(PAGES_DATA["game_passes"]) == 7
    assert sum(p["price"] for p in PAGES_DATA["game_passes"]) == 1093
    print("build_build_a_power_grid.py --self-test PASS")


def main() -> None:
    args = sys.argv[1:]
    if "--self-test" in args:
        run_self_test()
        return
    if "--as-of-updated" in args:
        as_of = parse_iso_utc(CODES_DATA["updated_utc"])
    else:
        as_of = datetime.now(timezone.utc)
    written = build_all(as_of)
    print(f"Built {len(written)} Build a Power Grid pages (as_of={as_of.isoformat()})")


if __name__ == "__main__":
    main()
