"""Build the Mud Fishing GAME_HUB section on Heartopia.Life (stdlib-only)."""
from __future__ import annotations

import copy
import hashlib
import html as html_lib
import json
import re
import struct
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_PATH = ROOT / "data/mud-fishing-pages.json"
CODES_PATH = ROOT / "data/mud-fishing-codes.json"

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


def figure_frame(src: str, alt: str, caption: str, *, loading: str = "lazy") -> str:
    return (
        '<figure class="mf-frame">'
        f"{img_tag(src, alt, loading=loading)}"
        f"<figcaption>{esc(caption)}</figcaption>"
        "</figure>"
    )


# ==================== DUAL-CLOCK CODE RESOLUTION (00 §0.2 #8) ====================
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


def _fmt_12h(dt: datetime) -> str:
    h24 = dt.hour
    ampm = "AM" if h24 < 12 else "PM"
    h12 = h24 % 12 or 12
    return f"{h12}:{dt.minute:02d} {ampm}"


def derive_u2_context(u2_raw: dict) -> dict:
    """Derive all Update 2 display strings from single-source machine fields in codes JSON."""
    start_dt = parse_iso_utc(str(u2_raw["window_utc"]))
    end_raw = u2_raw.get("window_end_utc")
    end_dt = parse_iso_utc(str(end_raw)) if end_raw else (start_dt + timedelta(hours=1))
    api_dt = parse_iso_utc(str(u2_raw["api_updated"]))
    est_dt = start_dt - timedelta(hours=5)
    date_short = f"{start_dt.strftime('%b')} {start_dt.day}"
    date_long = f"{start_dt.strftime('%B')} {start_dt.day}, {start_dt.year}"
    api_updated_short = f"{api_dt.strftime('%b')} {api_dt.day}"
    api_updated_long = f"{api_dt.strftime('%B')} {api_dt.day}, {api_dt.year}"
    api_updated_hm = f"{api_dt.strftime('%H:%M')} UTC"
    start_hm = start_dt.strftime("%H:%M")
    end_hm = end_dt.strftime("%H:%M")
    est_str = f"{_fmt_12h(est_dt)} EST"
    gmt_str = f"{_fmt_12h(start_dt)} GMT"
    window_short = f"{date_short}, {start_hm} UTC"
    window_long = f"{date_long} at {start_hm} UTC"
    window_label = f"{date_short}, {start_dt.year} at {start_hm} UTC ({est_str} / {gmt_str}, per Roblox Event API updated {api_updated_short})"
    window_range = f"{date_short}, {start_dt.year} {start_hm}-{end_hm} UTC ({est_str} / {gmt_str})"
    return {
        "title": str(u2_raw["title"]),
        "window_utc": str(u2_raw["window_utc"]),
        "promised_new_codes": int(u2_raw["promised_new_codes"]),
        "changes_count": int(u2_raw.get("announced_changes_count", 0)),
        "start_hm": start_hm,
        "date_short": date_short,
        "date_long": date_long,
        "api_updated_short": api_updated_short,
        "api_updated_long": api_updated_long,
        "api_updated_hm": api_updated_hm,
        "window_short": window_short,
        "window_long": window_long,
        "window_label": window_label,
        "window_range": window_range,
    }


def interpolate_u2(obj: object, u2: dict, u3: dict | None = None) -> object:
    tokens = {
        "{u2_title}": u2["title"],
        "{u2_codes_count}": str(u2["promised_new_codes"]),
        "{u2_changes_count}": str(u2["changes_count"]),
        "{u2_start_hm}": u2["start_hm"],
        "{u2_date_short}": u2["date_short"],
        "{u2_date_long}": u2["date_long"],
        "{u2_api_updated_short}": u2["api_updated_short"],
        "{u2_api_updated_long}": u2["api_updated_long"],
        "{u2_api_updated_hm}": u2["api_updated_hm"],
        "{u2_window_short}": u2["window_short"],
        "{u2_window_long}": u2["window_long"],
        "{u2_window_label}": u2["window_label"],
        "{u2_window_range}": u2["window_range"],
    }
    if u3 is not None:
        tokens.update({
            "{u3_title}": u3["title"],
            "{u3_date_short}": u3["date_short"],
            "{u3_date_long}": u3["date_long"],
            "{u3_api_updated_short}": u3["api_updated_short"],
            "{u3_window_short}": u3["window_short"],
            "{u3_window_long}": u3["window_long"],
            "{u3_window_label}": u3["window_label"],
            "{u3_window_range}": u3["window_range"],
        })
    if isinstance(obj, str):
        out = obj
        for k, v in tokens.items():
            if k in out:
                out = out.replace(k, v)
        return out
    if isinstance(obj, list):
        return [interpolate_u2(x, u2, u3) for x in obj]
    if isinstance(obj, dict):
        return {k: interpolate_u2(v, u2, u3) for k, v in obj.items()}
    return obj


U2_CTX = derive_u2_context(CODES_DATA["update2_notice"])
U3_CTX = derive_u2_context(CODES_DATA["update3_notice"])
PAGES_DATA = interpolate_u2(PAGES_DATA, U2_CTX, U3_CTX)


def resolve_codes_state(codes_data: dict, as_of_dt: datetime) -> dict:
    as_of_utc = as_of_dt.astimezone(timezone.utc)
    as_of_date = as_of_utc.date()
    live = bool(codes_data.get("live", True))
    active: list[dict] = []
    expired: list[dict] = list(codes_data.get("expired_codes", []))
    needs_review = 0

    if live:
        for item in codes_data.get("codes", []):
            added_raw = str(item.get("added", "")).strip()
            if added_raw and date.fromisoformat(added_raw[:10]) > as_of_date:
                continue
            exp_raw = item.get("expires_at")
            if exp_raw:
                exp_dt = parse_iso_utc(str(exp_raw))
                if exp_dt <= as_of_utc:
                    expired.append(item)
                    continue
            rev_raw = item.get("review_by")
            entry = dict(item)
            entry["needs_review"] = bool(rev_raw and date.fromisoformat(str(rev_raw)[:10]) < as_of_date)
            if entry["needs_review"]:
                needs_review += 1
            active.append(entry)

    u2 = derive_u2_context(codes_data["update2_notice"])
    active_count = len(active)
    if active_count > 0:
        lead_code = active[0]["code"]
        card_desc = (
            f"{active_count} working code ({lead_code}: 2x Cash for 30 min), Update 2 Afterlife ({u2['window_short']}) "
            f"{u2['promised_new_codes']}-code rollout tracker, and free VoyageFlop group Epic fish steps."
        )
    else:
        card_desc = (
            f"0 active codes right now; track the {u2['promised_new_codes']} announced Update 2 Afterlife codes plus "
            "free VoyageFlop group Epic fish, Daily gifts, and Friend Boost."
        )

    return {
        "active": active,
        "expired": expired,
        "active_count": active_count,
        "needs_review": needs_review,
        "card_desc": card_desc,
        "as_of_date": as_of_date.isoformat(),
    }


def render_faq(faqs: list[dict]) -> tuple[str, dict]:
    items_html = []
    ld_entities = []
    for item in faqs:
        q = item["q"]
        a = item["a"]
        items_html.append(
            '<details class="mf-faq-item">'
            f"<summary>{esc(q)}</summary>"
            f"<p>{esc(a)}</p>"
            "</details>"
        )
        ld_entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    section_html = (
        '<section id="faq" class="mf-section">'
        "<h2>Frequently Asked Questions</h2>"
        f'<div class="mf-faq-list">{"".join(items_html)}</div>'
        "</section>"
    )
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": ld_entities,
    }
    return section_html, faq_ld


def render_breadcrumbs(page: dict) -> tuple[str, dict]:
    crumbs = [
        {"name": "Mud Fishing", "url": f"{SITE}/mud-fishing/"},
        {"name": page["h1"], "url": f"{SITE}{page['url']}"},
    ]
    nav_html = (
        '<nav aria-label="Breadcrumb">'
        '<ol class="mf-breadcrumbs">'
        '<li><a href="/mud-fishing/">Mud Fishing</a></li>'
        '<li aria-hidden="true">/</li>'
        f'<li aria-current="page">{esc(page["h1"])}</li>'
        "</ol>"
        "</nav>"
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx + 1, "name": c["name"], "item": c["url"]}
            for idx, c in enumerate(crumbs)
        ],
    }
    return nav_html, ld


def render_action_bar(items: list[tuple[str, str, str]]) -> str:
    tiles = []
    for href, title, sub in items:
        tiles.append(
            f'<a class="mf-action-tile" href="{esc(href)}">'
            f"<strong>{esc(title)}</strong>"
            f"<span>{esc(sub)}</span>"
            "</a>"
        )
    return f'<div class="mf-action-bar" aria-label="Quick next steps">{"".join(tiles)}</div>'


def render_related(slugs: list[str]) -> str:
    by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    cards = []
    for s in slugs:
        p = by_slug[s]
        cards.append(
            f'<a class="mf-related-card" href="{esc(p["url"])}">'
            f'<strong>{esc(p["h1"])}</strong>'
            f'<span>{esc(p["description"])}</span>'
            "</a>"
        )
    return (
        '<section class="mf-section" aria-label="Related Mud Fishing guides">'
        "<h2>Related Mud Fishing Guides</h2>"
        f'<div class="mf-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in PAGES_DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    mark = img_tag("/assets/mud-fishing/icons/brand-emblem.webp", "", loading="eager")
    return (
        '<header class="mf-header">'
        '<div class="mf-header-inner">'
        '<a class="mf-brand" href="/mud-fishing/">'
        f"{mark}"
        '<span class="mf-brand-text">'
        f'<span class="mf-brand-name">{esc(PAGES_DATA["brand_title"])}</span>'
        f'<span class="mf-brand-sub">{esc(PAGES_DATA["subtitle"])}</span>'
        "</span>"
        "</a>"
        '<button type="button" class="mf-menu-btn" data-mf-menu-btn aria-expanded="false" aria-controls="mf-primary-nav">Menu</button>'
        f'<nav id="mf-primary-nav" class="mf-nav" aria-label="Mud Fishing navigation">{"".join(nav_links)}</nav>'
        "</div>"
        "</header>"
    )


def render_footer() -> str:
    # 5-block standard footer, total 18 links (strictly inside 15-25):
    # Col 1 (Core Guides): 4 links
    # Col 2 (Databases & Tools): 4 links
    # Col 3 (Recently Updated): 3 links (single source latest_updates)
    # Col 4 (Official Links): 2 links
    # Bottom bar: 4 links (About, Contact, Privacy #mud-fishing, More games)
    # Plus Hub link = 17 links total
    latest_lis = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["title"])}</a></li>'
        for u in PAGES_DATA["latest_updates"]
    )
    official_lis = "".join(
        f'<li><a href="{esc(o["href"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in PAGES_DATA["footer"]["official"]
    )
    return (
        '<footer class="site-footer">'
        '<div class="footer-grid">'
        '<div class="footer-brand">'
        f'<h2>{esc(PAGES_DATA["brand_title"])} Wiki</h2>'
        f'<p>{esc(PAGES_DATA["footer"]["tagline"])}</p>'
        f'<p>{esc(PAGES_DATA["footer"]["disclaimer"])}</p>'
        f'<p class="footer-version">Build: {esc(PAGES_DATA["patch_label"])} · Updated {esc(PAGES_DATA["updated_long"])}</p>'
        "</div>"
        '<div class="footer-col">'
        "<h2>Core Guides</h2>"
        "<ul>"
        '<li><a href="/mud-fishing/">Mud Fishing Hub</a></li>'
        '<li><a href="/mud-fishing/codes/">Active Codes &amp; Update 2</a></li>'
        '<li><a href="/mud-fishing/update-2-afterlife/">Update 2 Afterlife &amp; U3</a></li>'
        '<li><a href="/mud-fishing/beginner-guide/">Beginner 30-Min Guide</a></li>'
        '<li><a href="/mud-fishing/auto-farm-afk-guide/">Safe AFK &amp; Auto-Farm</a></li>'
        "</ul>"
        "</div>"
        '<div class="footer-col">'
        "<h2>Databases &amp; Tools</h2>"
        "<ul>"
        '<li><a href="/mud-fishing/drinks-baskets-zones/">Drinks, Baskets &amp; Zones</a></li>'
        '<li><a href="/mud-fishing/mutations-events-fish/">Mutations, Fish &amp; Events</a></li>'
        '<li><a href="/mud-fishing/game-passes/">Game Passes Tier List</a></li>'
        '<li><a href="/mud-fishing/income-calculator/">Offline Cash Calculator</a></li>'
        '<li><a href="/mud-fishing/drinks-baskets-zones/?cat=Zone#gear-database">Zone Unlock Ladder</a></li>'
        "</ul>"
        "</div>"
        '<div class="footer-col">'
        "<h2>Recently Updated</h2>"
        f"<ul>{latest_lis}</ul>"
        "</div>"
        '<div class="footer-col">'
        "<h2>Official Links</h2>"
        f"<ul>{official_lis}</ul>"
        "</div>"
        "</div>"
        '<div class="footer-info">'
        '<div class="footer-info-links">'
        '<a href="/mud-fishing/about/">About This Section</a>'
        '<a href="/mud-fishing/contact/">Contact Editors</a>'
        '<a href="/privacy/#mud-fishing">Privacy Policy</a>'
        '<a href="/#more-games">More games</a>'
        "</div>"
        "<span>Heartopia.Life · Unofficial Fan Guide</span>"
        "</div>"
        "</footer>"
    )


def ad_slot(slot_id: str) -> str:
    return f'<div class="mf-ad-slot"><div id="{slot_id}"></div></div>'


def wrap_page(page: dict, main_html: str, *, json_lds: list[dict], is_hub: bool = False) -> str:
    theme_v = asset_ver("/assets/mud-fishing/theme.css")
    app_v = asset_ver("/assets/mud-fishing/app.js")
    extra_css = ""
    if is_hub:
        hub_v = asset_ver("/assets/mud-fishing/hub.css")
        extra_css = f'\n<link rel="stylesheet" href="/assets/mud-fishing/hub.css?v={hub_v}">'

    is_plain = bool(page.get("plain"))
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_ad_units = "" if is_plain else f"\n{AD_UNITS}"
    body_classes = "mud-fishing-theme mud-fishing-hub" if is_hub else "mud-fishing-theme mud-fishing-guide"

    ld_tags = "\n".join(
        f'<script type="application/ld+json">{json_ld_dump(obj)}</script>'
        for obj in json_lds
    )
    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(page["title"])}</title>
<meta name="description" content="{esc(page["description"])}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(page["title"])}">
<meta property="og:description" content="{esc(page["description"])}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_img)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/assets/mud-fishing/theme.css?v={theme_v}">{extra_css}
{head_scripts}
{ld_tags}
</head>
<body class="{body_classes}" data-format="{esc(page["format"])}">
<a class="skip-link" href="#main-content">Skip to main content</a>
{render_header(page["slug"])}
{main_html}
{render_footer()}
<script defer src="/assets/mud-fishing/app.js?v={app_v}"></script>{body_ad_units}
</body>
</html>
"""
    return html.replace("\r\n", "\n")


# ==================== PAGE BUILDERS ====================

def build_hub(page: dict, codes_state: dict) -> str:
    s = PAGES_DATA["stats_snapshot"]
    live_passes = [p for p in PAGES_DATA["official_gamepasses"] if p["status"] == "For Sale"]
    total_robux = sum(p["price"] for p in live_passes)
    repl = {
        "codes_card_desc": codes_state["card_desc"],
        "active_pass_count": str(len(live_passes)),
        "total_robux_fmt": f"R${total_robux:,}",
    }

    def fmt_card(c: dict, featured: bool) -> str:
        title = c["title"].format(**repl)
        desc = c["desc"].format(**repl)
        cls = "mf-entry-card is-featured" if featured else "mf-entry-card"
        ic = img_tag(c["icon"], "", loading="eager" if featured else "lazy")
        return (
            f'<a class="{cls}" href="{esc(c["href"])}">'
            f'<span class="mf-entry-icon">{ic}</span>'
            '<span class="mf-entry-body">'
            f'<span class="mf-entry-top"><span class="mf-badge mf-badge-info">{esc(c["badge"])}</span></span>'
            f"<h3>{esc(title)}</h3>"
            f"<p>{esc(desc)}</p>"
            "</span>"
            "</a>"
        )

    feat_html = "".join(fmt_card(c, True) for c in PAGES_DATA["hub_cards"] if c.get("featured"))
    sec_html = "".join(fmt_card(c, False) for c in PAGES_DATA["hub_cards"] if not c.get("featured"))

    if codes_state["active"]:
        preview_rows = "".join(
            '<div class="mf-preview-code-row">'
            f'<div><span class="mf-code-pill">{esc(c["code"])}</span> <span>{esc(c["reward"])}</span></div>'
            f'<button type="button" class="mf-copy-btn" data-copy-code="{esc(c["code"])}">Copy</button>'
            "</div>"
            for c in codes_state["active"]
        )
    else:
        preview_rows = '<p>No active codes are live right now. Check the <a href="/mud-fishing/codes/">Codes tracker</a> for Update 2 drops.</p>'

    u2 = U2_CTX
    updates_html = "".join(
        '<li class="mf-update-item">'
        f'<span class="mf-update-date">{esc(u["date"])}</span>'
        f'<a href="{esc(u["href"])}">{esc(u["title"])}</a>'
        f'<p>{esc(u["summary"])}</p>'
        "</li>"
        for u in PAGES_DATA["latest_updates"]
    )
    faq_html, faq_ld = render_faq(PAGES_DATA["hub_faqs"])
    hero_img = img_tag(
        "/assets/mud-fishing/promo/hero-mud-pour.webp",
        "Mud Fishing players pouring soda into muddy water as a giant catfish splashes out",
        loading="eager",
    )

    main_html = f"""<main id="main-content">
<section class="mf-hub-hero" aria-label="Mud Fishing overview">
  <div class="mf-hero-inner">
    <div class="mf-hero-copy">
      <span class="mf-hero-kicker">Unofficial Roblox Guide · VoyageFlop</span>
      <h1>{esc(page["h1"])}</h1>
      <div class="mf-status-strip">
        <span class="mf-status-pill">Roblox · Free-to-Play</span>
        <span class="mf-status-pill">{codes_state["active_count"]} Active Code</span>
        <span class="mf-status-pill">Update 2: {esc(u2["window_short"])}</span>
        <span class="mf-status-pill">Updated {esc(PAGES_DATA["updated_long"])}</span>
      </div>
      <p class="mf-hero-desc">Pour soda into the mud, haul up to 16 fish per catch, and stack Shiny plus mutated species in your offline-earning aquarium. Jump straight to working codes, the $750 tutorial route, or our zero-storage zone unlock calculator.</p>
      <div class="mf-hero-ctas">
        <a class="mf-btn" href="/mud-fishing/codes/">Redeem Active Codes ({codes_state["active_count"]})</a>
        <a class="mf-btn-secondary" href="/mud-fishing/income-calculator/?preset=early">Open Cash Calculator</a>
      </div>
    </div>
    <div class="mf-hero-media">
      <figure class="mf-hero-frame">
        {hero_img}
        <div class="mf-hero-statbar">
          <div class="mf-hero-stat"><strong>{esc(s["fish_count"])}</strong><span>Fish Species</span></div>
          <div class="mf-hero-stat"><strong>{s["zones_current"]} &rarr; 11</strong><span>Zones (U2)</span></div>
          <div class="mf-hero-stat"><strong>{s["mutations_current"]} &rarr; 14</strong><span>Mutations</span></div>
          <div class="mf-hero-stat"><strong>{esc(s["max_drink_luck"])}</strong><span>Max Drink Luck</span></div>
        </div>
      </figure>
    </div>
  </div>
</section>

<div class="mf-hub-wrap">
  <section class="mf-hub-entries-section" data-hub-entries aria-label="Core Mud Fishing guides">
    <h2>Start Here: Core Mud Fishing Guides &amp; Tools</h2>
    <div class="mf-featured-row">{feat_html}</div>
    <div class="mf-entries-grid">{sec_html}</div>
  </section>

  {ad_slot("heartopia_in_content")}

  <div class="mf-preview-grid">
    <section class="mf-preview-card" aria-label="Live codes preview">
      <h2>Live Codes &amp; Update 2 Snapshot</h2>
      <p><strong>{codes_state["active_count"]} active code</strong> verified on {esc(PAGES_DATA["updated_long"])}. Finish the 5-minute tutorial first so the Shop button unlocks.</p>
      {preview_rows}
      <div class="mf-callout">
        <strong>{esc(u2["title"])} ({esc(u2["window_label"])}):</strong> Official Update 2 rolled out on {esc(u2["date_short"])} alongside the newly launched <strong>x2 Gems Game Pass (149 R$)</strong>, the Afterlife zone, 5 new fish, 1 new drink, 1 new basket, 1 new mutation, and Olympus Basket/Nectar reworks. Official Roblox event notes list <strong>{u2["promised_new_codes"]} new codes</strong>; the experience description currently lists <code>RELEASE</code> while the new strings post.
      </div>
      <p><a href="/mud-fishing/codes/">See full redemption steps, RELEASE timing math &amp; free group Epic fish &rarr;</a></p>
    </section>

    <section class="mf-preview-card" aria-label="Latest updates">
      <h2>Latest Guide Updates</h2>
      <ul class="mf-update-list">{updates_html}</ul>
    </section>
  </div>

  <section class="mf-section">
    <h2>How Mud Fishing Progression Works</h2>
    <p>Mud Fishing is a Roblox simulation tycoon by VoyageFlop (also known as Tired Of Flopping, Place ID <code>{esc(PAGES_DATA["place_id"])}</code>). Instead of casting a rod into clear water, you equip drinks starting with Sparkling Water and Classic Cola ($150, x1.5 Luck), click directly on muddy ground to pour, and pull fish from Common up to Divine rarity.</p>
    <p>Every fish placed on your aquarium stands earns passive cash per second—even while you are offline. Reinvest your early cash into a larger pen ($250), a Wicker Basket ($400 for 2 fish per pull), and deeper zones starting with <a href="/mud-fishing/drinks-baskets-zones/?cat=Zone#gear-database">Sunset Canyon ($10K) and Frozen Tundra ($50K)</a>. Jump into the official <a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Mud Fishing Roblox experience</a> or join the <a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">VoyageFlop community group</a> for your free Epic fish.</p>
  </section>

  {ad_slot("heartopia_in_content_2")}

  {faq_html}
</div>
</main>"""

    return wrap_page(page, main_html, json_lds=[faq_ld], is_hub=True)


def build_codes(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    u2 = U2_CTX

    if codes_state["active"]:
        code_rows = "".join(
            "<tr>"
            f'<td class="col-nowrap"><span class="mf-code-pill">{esc(c["code"])}</span></td>'
            f'<td>{esc(c["reward"])}</td>'
            f'<td class="col-nowrap">{esc(c["added"])}</td>'
            f'<td class="col-nowrap"><button type="button" class="mf-copy-btn" data-copy-code="{esc(c["code"])}">Copy</button></td>'
            "</tr>"
            for c in codes_state["active"]
        )
    else:
        code_rows = f'<tr><td colspan="4">No active codes right now. Bookmark this page for the {u2["promised_new_codes"]} announced {esc(u2["title"])} codes.</td></tr>'

    exp_rows = (
        "".join(
            f'<tr><td class="col-nowrap"><code>{esc(c["code"])}</code></td><td>{esc(c["reward"])}</td><td>Expired</td></tr>'
            for c in codes_state["expired"]
        )
        if codes_state["expired"]
        else '<tr><td colspan="3">None yet—RELEASE is still active as of January 2, 2027.</td></tr>'
    )

    faqs = [
        {
            "q": "When do the next Mud Fishing codes release?",
            "a": f"{u2['title']} rolled out on {u2['window_label']} with {u2['promised_new_codes']} new codes listed in the official event notes. As of Jan 2, 2027 (20:28 UTC), the official Roblox description still lists RELEASE only—new strings will be added immediately once VoyageFlop publishes them."
        },
        {
            "q": "Why does the Mud Fishing Shop button not show up yet?",
            "a": "New accounts must complete the short opening tutorial until Tutorial Complete appears on screen. The left-side Shop icon and bottom Codes box unlock immediately afterward."
        },
        {
            "q": "Should I redeem RELEASE right away or wait?",
            "a": "Wait until you finish the tutorial, claim your free VoyageFlop group Epic fish, and fill your aquarium stands. Doubling a single $2/s Roach adds only $3,600 over 30 minutes, while doubling a $254/s Epic Tarpon adds $457,200."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_bar = render_action_bar([
        ("/mud-fishing/income-calculator/?preset=early&release=1", "Simulate RELEASE Profit", "See exact 30-min cash gain"),
        ("/mud-fishing/beginner-guide/", "Finish Tutorial Fast", "Exact $750 opening order"),
        ("/mud-fishing/drinks-baskets-zones/?cat=Zone#gear-database", "Zone Unlock Prices", "$10K Canyon to $1B Abyss"),
        ("/mud-fishing/game-passes/", "Compare x2 Cash vs VIP", "6 official passes ranked"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · {esc(PAGES_DATA["patch_label"])}</p>
  <p class="mf-lead">Copy active Mud Fishing Roblox codes, track the {u2["promised_new_codes"]} Update 2 Afterlife codes ({esc(u2["window_short"])}), and avoid wasting your 30-minute 2x Cash boost on starter fish.</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">{codes_state["active_count"]} active code · updated {esc(PAGES_DATA["updated_long"])}</span>
  <p><strong>RELEASE</strong> is listed directly by VoyageFlop in the official Roblox description and grants <strong>2x Cash for 30 minutes</strong> immediately when claimed. <strong>{esc(u2["title"])}</strong> rolled out on <strong>{esc(u2["window_label"])}</strong> with <strong>{u2["promised_new_codes"]} new codes</strong> listed in the event notes; as of Jan 2 (20:28 UTC), the official Roblox description still shows <code>RELEASE</code> only while the Update 2 code strings publish.</p>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Code</th>
          <th>Reward</th>
          <th>Listed</th>
          <th>Copy</th>
        </tr>
      </thead>
      <tbody>{code_rows}</tbody>
    </table>
  </div>
</div>

{action_bar}

<nav class="mf-toc" aria-label="On this page">
  <a href="#how-to-redeem">How to Redeem</a>
  <a href="#release-timing">When to Pop RELEASE</a>
  <a href="#update-2-codes">{u2["promised_new_codes"]} Announced Update 2 Codes</a>
  <a href="#free-group-epic">Free Group Epic Fish</a>
  <a href="#expired-codes">Expired Codes</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="how-to-redeem" class="mf-section">
  <h2>How to Redeem Mud Fishing Codes</h2>
  <ol>
    <li>Launch <a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Mud Fishing on Roblox</a> and finish the brief 5-minute tutorial until <strong>Tutorial Complete!</strong> appears.</li>
    <li>Click the <strong>Shop</strong> icon in the top-left menu grid (above Index and Teleport).</li>
    <li>Scroll past the Robux Game Passes and boost bundles all the way to the bottom treasure-chest <strong>Codes</strong> box.</li>
    <li>Enter <code>RELEASE</code> in the <code>@Code</code> field and press <strong>Claim</strong>—the 30:00 2x Cash countdown appears in the bottom-right corner immediately.</li>
  </ol>
  {figure_frame(
      "/assets/mud-fishing/frames/shop-menu-aquarium-pads.webp",
      "Mud Fishing gameplay HUD showing the left-side Shop button, wooden aquarium collect pads, and active 2x Cash timer in the bottom-right corner",
      "Once the tutorial ends, open Shop on the left sidebar and scroll past Robux items to find the Codes box; active 2x Cash timers track in the lower-right corner."
  )}
</section>

{ad_slot("heartopia_in_content")}

<section id="release-timing" class="mf-section">
  <h2>Best Time to Use RELEASE (30-Minute Profit Math)</h2>
  <p>Because <code>RELEASE</code> starts its 30-minute (1,800-second) clock immediately upon claiming, popping it while your stands only hold starter Common catches wastes nearly the entire boost. Fill your wooden stands and claim your free Epic fish first:</p>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Aquarium Setup</th>
          <th>Base Income</th>
          <th>Extra Cash from RELEASE (30 min)</th>
          <th>Recommended Action</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>1 Starter Common Roach</td>
          <td class="col-nowrap">$2/s</td>
          <td class="col-nowrap">+$3,600</td>
          <td>Hold the code—do not redeem yet</td>
        </tr>
        <tr>
          <td>1 Shiny Mossy Rudd</td>
          <td class="col-nowrap">$58/s</td>
          <td class="col-nowrap">+$104,400</td>
          <td>Instant Sunset Canyon ($10K) + Frozen Tundra ($50K)</td>
        </tr>
        <tr>
          <td>1 Epic Tarpon + Rare Stands</td>
          <td class="col-nowrap">$320/s</td>
          <td class="col-nowrap">+$576,000</td>
          <td>Strong early-mid trigger window (<a href="/mud-fishing/income-calculator/?preset=early&amp;release=1">simulate</a>)</td>
        </tr>
        <tr>
          <td>Mutated Mid-Game Stands</td>
          <td class="col-nowrap">$5,000/s</td>
          <td class="col-nowrap">+$9,000,000</td>
          <td>Pair with x2 Cash pass for massive surge</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>

<section id="update-2-codes" class="mf-section">
  <h2>{u2["promised_new_codes"]} Announced Codes for {esc(u2["title"])}</h2>
  <p><strong>{esc(u2["title"])}</strong> rolled out on <strong>{esc(u2["window_label"])}</strong> with <strong>{u2["promised_new_codes"]} new codes</strong> listed in the official event notes alongside the Afterlife zone, 5 new fish, 1 new drink, 1 new basket, 1 new mutation, Olympus Basket/Nectar reworks, and the newly launched <strong>x2 Gems Game Pass (149 R$)</strong>. As of our Jan 2 (20:28 UTC) check, the official Roblox experience description still displays only <code>RELEASE</code>; we will add the new strings here as soon as VoyageFlop posts them publicly.</p>
  <p>Save space on your highest-paying aquarium pads so any new Cash or Luck boost codes hit maximum return. Track all {u2["changes_count"]} Update 2 changes, Olympus reworks, and {esc(U3_CTX["title"])} ({esc(U3_CTX["window_short"])}) on our dedicated <a href="/mud-fishing/update-2-afterlife/">Update 2 Afterlife Patch Guide</a>, or check the <a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">VoyageFlop Roblox community</a>.</p>
</section>

<section id="free-group-epic" class="mf-section">
  <h2>Free Rewards Without Codes (Group Epic Fish, Daily &amp; Friend Boost)</h2>
  <ul>
    <li><strong>Free Epic Fish (Group Reward):</strong> Join the VoyageFlop Roblox group, rejoin a server, and walk to the red-and-blue <strong>Group Reward! +1 Epic Fish</strong> gift boxes on the right side of the starting Summer Forest area.</li>
    <li><strong>Daily Menu:</strong> Open the <strong>Daily</strong> gift icon on the left sidebar every session for recurring login bonuses.</li>
    <li><strong>Friend Boost:</strong> Playing in a 5-player server with Roblox friends adds a passive percentage bonus visible in the bottom-left HUD under your cash total.</li>
  </ul>
  {figure_frame(
      "/assets/mud-fishing/frames/starter-catch-group-reward.webp",
      "Mud Fishing Summer Forest hub showing a starter Common Roach catch and the Group Reward +1 Epic Fish gift boxes on the right",
      "Walk past the trees on the right side of the starting area to claim the Group Reward +1 Epic Fish once you join VoyageFlop."
  )}
</section>

{ad_slot("heartopia_in_content_2")}

<section id="expired-codes" class="mf-section">
  <h2>Expired Mud Fishing Codes</h2>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Code</th>
          <th>Former Reward</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>{exp_rows}</tbody>
    </table>
  </div>
</section>

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_beginner(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faqs = [
        {
            "q": "Why does Mud Fishing tell me to save up for a better basketball?",
            "a": "The tutorial prompt 'Save up for a better basketball! $400' and the 'Basketball hoops' shop header are in-game typos for Wicker Basket. Buying it lets you catch 2 fish per pour."
        },
        {
            "q": "Why can I not pour soda on the wooden dock?",
            "a": "You must stand directly on the mud or sand ground outside your wooden aquarium platform. Clicking while on wooden boards triggers the 'Stand on the ground to fish' warning."
        },
        {
            "q": "Should I upgrade my drink or basket first after the tutorial?",
            "a": "Alternate both early: baskets multiply how many fish pop out per pour (from 1 to 2 immediately with the $400 Wicker Basket), while drinks multiply your Luck (up to x100) so those extra catches roll Rare, Epic, and mutated tiers."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_bar = render_action_bar([
        ("/mud-fishing/codes/", "Redeem RELEASE Code", "2x Cash once stands are full"),
        ("/mud-fishing/drinks-baskets-zones/", "Zones & Gear Ladder", "Next unlocks after $400 basket"),
        ("/mud-fishing/income-calculator/?preset=starter", "Starter ETA Calculator", "Time to $10K Sunset Canyon"),
        ("/mud-fishing/mutations-events-fish/", "Events & Mutations", "Blood Moon, Aurora & Golden Spot"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · {esc(PAGES_DATA["patch_label"])}</p>
  <p class="mf-lead">Follow this exact first 30-minute Mud Fishing route to clear the $750 tutorial cleanly, grab your free Epic fish, dodge Robux misclicks, and unlock Sunset Canyon ($10K) fast.</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">First 30 Minutes Checklist</span>
  <ol>
    <li><strong>Pour Sparkling Water on mud</strong> outside the wooden deck and place your first two catches (such as Roach or Blennies) onto empty aquarium pads.</li>
    <li><strong>Spend your starter $750 in exact tutorial order:</strong> <strong>$250</strong> for a bigger aquarium pen, <strong>$150</strong> for <strong>Classic Cola (x1.5 Luck)</strong>, and <strong>$400</strong> for the <strong>Wicker Basket (2 fish per pour)</strong>.</li>
    <li><strong>Always click the Cash button, not the purple Robux button</strong> sitting beside each shop sign.</li>
    <li><strong>Claim the free VoyageFlop Group Epic Fish</strong> from the red-and-blue gift boxes on the right side of Summer Forest, then place it on a pad immediately.</li>
    <li><strong>Only redeem code <code>RELEASE</code> after your stands are loaded</strong> with Rare or Epic fish so the 30-minute 2x Cash boost catapults you past <strong>Sunset Canyon ($10K)</strong> and <strong>Frozen Tundra ($50K)</strong>.</li>
    <li><strong>Drop everything when a Golden Spot, Blood Moon, Aurora, or Gold Rush appears</strong>—pour nonstop in your highest unlocked zone until the event ends.</li>
  </ol>
</div>

{action_bar}

<nav class="mf-toc" aria-label="On this page">
  <a href="#core-loop">Core Gameplay Loop</a>
  <a href="#tutorial-spend">$750 Tutorial Breakdown</a>
  <a href="#ui-menu">HUD &amp; Teleport Controls</a>
  <a href="#common-mistakes">5 Beginner Mistakes to Avoid</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="core-loop" class="mf-section">
  <h2>How the Core Mud Fishing Loop Works</h2>
  <p>Step off your wooden platform onto muddy terrain, equip your current drink in hotbar slot 1, and click to pour. Your character kneels and pours soda into the mud hole while displaying your active Luck multiplier (for example <code>x1.5 Luck</code> with Classic Cola or higher during boosts). Once a fish surfaces, carry it back to your wooden aquarium stands so it starts ticking passive cash every second.</p>
  <p>Step across the bright green <strong>Collect</strong> pads in front of each stand to pocket accumulated cash—or automate collection permanently with the <a href="/mud-fishing/game-passes/">R$99 Auto Collect Game Pass</a>. Your aquarium continues generating cash while you are offline, making high-$/s Epic and mutated fish your top priority before logging off.</p>
  <div class="mf-media-grid">
    {figure_frame(
        "/assets/mud-fishing/frames/pouring-soda-wicker-basket.webp",
        "Character pouring soda into a mud hole with a x2.25 Luck indicator and Wicker Basket equipped on the back",
        "Pouring soda into mud triggers fish spawns; wearing a Wicker Basket pulls multiple fish per pour."
    )}
    {figure_frame(
        "/assets/mud-fishing/frames/starter-catch-group-reward.webp",
        "Summer Forest mud fishing area showing a newly caught Common Roach ($2/s) and the Group Reward +1 Epic Fish chests",
        "Starter catches pay $2-$4/s; grab the right-side Group Reward +1 Epic Fish immediately after joining VoyageFlop."
    )}
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="tutorial-spend" class="mf-section">
  <h2>Exact $750 Tutorial Spend &amp; the 'Basketball' Typo</h2>
  <p>The opening tutorial takes roughly five minutes and gives you $750 plus early pad income to unlock the Shop and Codes menus. If the banner reads <em>Save up for a better basketball! $400</em> or the shop window says <em>Basketball hoops</em>, that is simply a spelling quirk for <strong>Baskets</strong>—buy the <strong>Wicker Basket ($400)</strong> to double your catch count per pour.</p>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Step</th>
          <th>Upgrade</th>
          <th>Cost</th>
          <th>Why It Matters</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td class="col-nowrap">1</td>
          <td>Bigger Aquarium Pen</td>
          <td class="col-nowrap">$250</td>
          <td>Adds display pads so more fish generate passive $/s simultaneously.</td>
        </tr>
        <tr>
          <td class="col-nowrap">2</td>
          <td>Classic Cola</td>
          <td class="col-nowrap">$150</td>
          <td>Raises pour Luck to x1.5 so Uncommon and Rare catches like Rudd ($26/s) and Lionfish ($40/s) appear faster.</td>
        </tr>
        <tr>
          <td class="col-nowrap">3</td>
          <td>Wicker Basket</td>
          <td class="col-nowrap">$400</td>
          <td>Holds 2 fish per pull instead of 1, doubling every future pour and event window.</td>
        </tr>
        <tr>
          <td class="col-nowrap">4</td>
          <td>Sunset Canyon Gate</td>
          <td class="col-nowrap">$10,000</td>
          <td>First zone unlock beyond Summer Forest; pairs cleanly with a well-timed RELEASE boost.</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>

<section id="ui-menu" class="mf-section">
  <h2>Menu Shortcuts, Aquarium Stands, Pen Level &amp; Gems HUD</h2>
  <p>After clearing the tutorial, six icons appear on the left side of your screen: <strong>Shop</strong> (Game Passes, boosts, and bottom Codes box), <strong>Fish</strong> (inventory management and selling low-tier duplicates to keep space clean), <strong>Index</strong> (collection progress across 100+ species and mutations), <strong>Daily</strong> (recurring rewards), <strong>Teleport</strong> (instant jump between <strong>Your Plot</strong> and unlocked zones), and <strong>Settings</strong>.</p>
  <p>Press <strong>E</strong> near any aquarium stand to pick up and swap weaker fish whenever you pull a higher-$/s catch, and expand your plot by upgrading your <strong>Pen Level</strong> (scaling past Level 6 in mid-to-late aquariums). Notice the purple <strong>Gems</strong> counter in the bottom-left HUD beside your Cash and Friend Boost—VoyageFlop also launched the <a href="/mud-fishing/game-passes/#gp-x2-gems">x2 Gems Game Pass (149 R$)</a> alongside <a href="/mud-fishing/update-2-afterlife/">Update 2 Afterlife</a>. Want hands-free passive earnings without risking account bans? Read our <a href="/mud-fishing/auto-farm-afk-guide/">Safe AFK &amp; Offline Cash Guide</a>.</p>
  {figure_frame(
      "/assets/mud-fishing/frames/teleport-menu-ui.webp",
      "Mud Fishing in-game Teleport menu showing Your Plot and Summer Forest fast-travel buttons",
      "Use the Teleport button on the left sidebar to bounce instantly between Your Plot and unlocked fishing zones."
  )}
</section>

{ad_slot("heartopia_in_content_2")}

<section id="common-mistakes" class="mf-section">
  <h2>5 Common Beginner Mistakes to Avoid</h2>
  <ul>
    <li><strong>Redeeming <code>RELEASE</code> on empty pads:</strong> Its 30-minute 2x Cash clock cannot be paused. Fill your plot with Rare/Epic fish first, then test your expected payout in the <a href="/mud-fishing/income-calculator/?preset=early&amp;release=1">Income Calculator</a>.</li>
    <li><strong>Misclicking the purple Robux button:</strong> Zone gates and shop upgrades put a purple Robux shortcut right next to the green Cash price—verify you are tapping Cash.</li>
    <li><strong>Leaving $2/s Common fish on stands overnight:</strong> Always swap out Roach and Blennies for Rare ($26–$40/s), Epic ($254/s), or mutated fish before closing Roblox so offline income compounds.</li>
    <li><strong>Clicking while standing on wooden planks:</strong> Step completely onto dirt/mud or your pour will cancel with the <em>Stand on the ground to fish</em> prompt.</li>
    <li><strong>Ignoring Golden Spots and global weather:</strong> Even early drinks pull dramatically rarer fish inside <a href="/mud-fishing/mutations-events-fish/#world-events">Golden Spot beams, Blood Moons, and Auroras</a>.</li>
  </ul>
</section>

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_drinks_zones(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    items = PAGES_DATA["gear_and_zones"]
    rows_html = []
    for idx, it in enumerate(items):
        cat_badge = "mf-badge-a" if it["category"] == "Zone" else ("mf-badge-s" if it["category"] == "Drink" else "mf-badge-b")
        rows_html.append(
            f'<tr id="gear-{esc(it["slug"])}" data-mf-row data-slug="{esc(it["slug"])}" '
            f'data-cat="{esc(it["category"])}" data-name="{esc(it["name"])}" '
            f'data-num="{it["cost_num"]}" data-order="{idx}">'
            f'<td><strong>{esc(it["name"])}</strong></td>'
            f'<td class="col-nowrap"><span class="mf-badge {cat_badge}">{esc(it["category"])}</span></td>'
            f'<td class="col-nowrap">{esc(it["stage"])}</td>'
            f'<td class="col-nowrap">{esc(it["cost"])}</td>'
            f'<td>{esc(it["effect"])}</td>'
            f'<td class="col-nowrap">{esc(it["source"])}</td>'
            "</tr>"
        )

    u2 = U2_CTX
    faqs = [
        {
            "q": "How many zones are in Mud Fishing?",
            "a": f"Mud Fishing launches with 10 zones stretching from Summer Forest to Sakura Gardens, and official {u2['title']} event notes announce an 11th zone scheduled for {u2['window_label']}."
        },
        {
            "q": "How much do Sunset Canyon, Frozen Tundra, and Misty Swamp cost?",
            "a": "Sunset Canyon is the first unlockable gate at $10,000 ($10K), followed by Frozen Tundra at $50,000 ($50K) and Misty Swamp at $20,000,000 ($20M). Late-game gates jump to $150M (Candy Valley) and $1B (Cosmic Abyss)."
        },
        {
            "q": "What are the highest Drink Luck and Basket capacity caps?",
            "a": "Official VoyageFlop specs confirm drinks scale up to x100 Luck and baskets scale up to catching 16 fish at once, with Olympus Nectar and Olympus Basket both scheduled for a rework in Update 2."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_bar = render_action_bar([
        ("/mud-fishing/income-calculator/?zone=sunset-canyon", "Calc Sunset Canyon ETA", "Exact minutes to $10K"),
        ("/mud-fishing/income-calculator/?zone=frozen-tundra", "Calc Frozen Tundra ETA", "Exact minutes to $50K"),
        ("/mud-fishing/mutations-events-fish/", "Mutations & Fish $/s", "See $2/s to $6.1M/s catches"),
        ("/mud-fishing/codes/", "Active Codes & U2", f"2x Cash + {u2['promised_new_codes']} announced codes"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · {esc(PAGES_DATA["patch_label"])}</p>
  <p class="mf-lead">Search and filter verified Mud Fishing zones, Luck drinks (up to x100), and multi-catch baskets (up to 16 fish at once), including Update 2 Afterlife and Olympus gear reworks.</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">Quick Progression Summary</span>
  <p>Mud Fishing features <strong>10 base zones</strong> (expanding to <strong>11 with Update 2 Afterlife</strong>), drinks scaling up to <strong>x100 Luck</strong>, and baskets hauling up to <strong>16 fish per pour</strong>. Five gameplay-verified cash gates jump from <strong>$10K (Sunset Canyon)</strong>, <strong>$50K (Frozen Tundra)</strong>, and <strong>$20M (Misty Swamp)</strong> to <strong>$150M (Candy Valley)</strong> and <strong>$1B (Cosmic Abyss)</strong>. Intermediate shop tiers without verified public pricing are flagged transparently so you can check the live stand in-game.</p>
</div>

{action_bar}

<section id="gear-database" class="mf-section" data-mf-filter-root>
  <h2>Searchable Zones, Drinks &amp; Baskets Database ({len(items)} Verified Entries)</h2>
  <div class="mf-controls">
    <div class="mf-field">
      <label for="mf-gear-search">Search name or effect</label>
      <input id="mf-gear-search" type="search" data-mf-search placeholder="e.g. Sunset, Cola, Olympus, 50K">
    </div>
    <div class="mf-field">
      <label for="mf-gear-cat">Filter category</label>
      <select id="mf-gear-cat" data-mf-cat>
        <option value="all">All Categories (Zones, Drinks, Baskets)</option>
        <option value="Zone">Zones Only</option>
        <option value="Drink">Drinks Only</option>
        <option value="Basket">Baskets Only</option>
      </select>
    </div>
    <div class="mf-field">
      <label for="mf-gear-sort">Sort order</label>
      <select id="mf-gear-sort" data-mf-sort>
        <option value="default">Progression Order</option>
        <option value="cost-asc">Cost: Low to High</option>
        <option value="cost-desc">Cost: High to Low</option>
        <option value="name-asc">Name: A to Z</option>
      </select>
    </div>
  </div>

  <div class="mf-control-bar">
    <p class="mf-count-note" data-mf-count aria-live="polite">Showing {len(items)} of {len(items)} entries</p>
    <div class="mf-btn-row">
      <button type="button" class="mf-copy-btn" data-mf-reset>Reset Filters</button>
      <button type="button" class="mf-copy-btn" data-mf-share>Copy Share Link</button>
    </div>
  </div>

  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Name</th>
          <th>Category</th>
          <th>Stage</th>
          <th>Unlock / Cost</th>
          <th>Verified Effect &amp; Notes</th>
          <th>Verification</th>
        </tr>
      </thead>
      <tbody data-mf-tbody>
        {"".join(rows_html)}
        <tr data-mf-empty hidden><td colspan="6">No zones, drinks, or baskets match your current search—click Reset Filters to view all entries.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="zone-evidence" class="mf-section">
  <h2>In-Game Zone Gates &amp; Progression Visuals</h2>
  <p>Zone gates appear sequentially along the main trail from Summer Forest. Your active next-zone target also tracks at the top center of the HUD as a live blue progress bar showing your exact cash percentage toward the next biome.</p>
  <div class="mf-media-grid">
    {figure_frame(
        "/assets/mud-fishing/frames/sunset-canyon-gate-10k.webp",
        "Mud Fishing gameplay view of the Summer Forest to Sunset Canyon $10K Buy gate with Classic Cola x1.5 Luck equipped",
        "Sunset Canyon ($10K) is the first zone barrier right past Summer Forest; the HUD displays Classic Cola's x1.5 Luck."
    )}
    {figure_frame(
        "/assets/mud-fishing/frames/frozen-tundra-50k-tarpon.webp",
        "Mud Fishing HUD displaying the Frozen Tundra 50K unlock notification alongside Epic Tarpon ($254/s) and Rare aquarium fish",
        "Frozen Tundra ($50K) unlocks rapidly once you place Uncommon/Rare ($26-$40/s) and Epic ($254/s) fish on your wooden stands."
    )}
  </div>
  {figure_frame(
      "/assets/mud-fishing/frames/misty-swamp-gate-20m.webp",
      "Mud Fishing live gameplay gate showing the Misty Swamp 20M Buy sign beside high-tier mutated fish",
      "Misty Swamp ($20M) is a major mid-game gate paired with Toxic Sludge and high Luck setups before pushing into Candy Valley ($150M)."
  )}
</section>

<section id="upgrade-priority" class="mf-section">
  <h2>Drink vs. Basket vs. Zone Upgrade Priority</h2>
  <ul>
    <li><strong>Phase 1 ($0–$10K):</strong> Buy Classic Cola ($150) and Wicker Basket ($400) first, claim the VoyageFlop Group Epic fish, then push straight to <strong>Sunset Canyon ($10K)</strong> instead of over-spending on minor stand cosmetics.</li>
    <li><strong>Phase 2 ($10K–$50K):</strong> Fill stands with Sunset Canyon Rare/Epic pulls (such as Lionfish and Tarpon), then pop <code>RELEASE</code> to leap directly into <strong>Frozen Tundra ($50K)</strong>.</li>
    <li><strong>Phase 3 (Mid-to-Endgame &amp; Update 2):</strong> Balance basket capacity (moving toward the 16-fish cap) with high-Luck drinks (moving toward x100 Luck). Note that <strong>Olympus Basket</strong> and <strong>Olympus Nectar</strong> are scheduled for official reworks on {esc(u2["date_short"])} in {esc(u2["title"])}—hold big Robux or endgame cash decisions until the reworked stats go live.</li>
  </ul>
</section>

{ad_slot("heartopia_in_content_2")}

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_mutations_fish(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    items = PAGES_DATA["fish_and_mutations"]
    rows_html = []
    for idx, it in enumerate(items):
        badge_cls = "mf-badge-a" if it["kind"] == "Fish" else "mf-badge-s"
        rows_html.append(
            f'<tr id="fm-{esc(it["slug"])}" data-mf-row data-slug="{esc(it["slug"])}" '
            f'data-cat="{esc(it["kind"])}" data-name="{esc(it["name"])}" '
            f'data-num="{it["income_num"]}" data-order="{idx}">'
            f'<td><strong>{esc(it["name"])}</strong></td>'
            f'<td class="col-nowrap"><span class="mf-badge {badge_cls}">{esc(it["kind"])}</span></td>'
            f'<td class="col-nowrap">{esc(it["tier"])}</td>'
            f'<td class="col-nowrap">{esc(it["sample_income"])}</td>'
            f'<td>{esc(it["notes"])}</td>'
            f'<td class="col-nowrap">{esc(it["source"])}</td>'
            "</tr>"
        )

    event_rows = "".join(
        "<tr>"
        f'<td><strong>{esc(ev["name"])}</strong></td>'
        f'<td class="col-nowrap">{esc(ev["effect"])}</td>'
        f'<td>{esc(ev["best_action"])}</td>'
        "</tr>"
        for ev in PAGES_DATA["world_events"]
    )

    faqs = [
        {
            "q": "Can Shiny stack with other mutations in Mud Fishing?",
            "a": "Yes. Live gameplay HUD catches confirm dual-tagged fish such as Shocked Shiny Ruffles, meaning Shiny can roll alongside elemental or weather mutations on the same fish."
        },
        {
            "q": "How many fish and mutations exist in Mud Fishing?",
            "a": f"The official VoyageFlop listing confirms 100+ fish from Common to Divine rarity plus Shiny fish and 13 mutations. {U2_CTX['title']} (scheduled for {U2_CTX['window_short']}) is announced to add 5 more fish, a 14th mutation, and reworked mutation VFX."
        },
        {
            "q": "What are the rarest trophy fish in Mud Fishing?",
            "a": "The official Roblox experience highlights Eclipse Dragon and Coral Titan as top Divine catches, while Mythical fish like the 140.7 kg Tusked Octopus already reach $6.1M/s in late-game aquariums."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_bar = render_action_bar([
        ("/mud-fishing/income-calculator/?preset=mythical", "Test $6.1M/s Octopus", "See Cosmic Abyss $1B ETA"),
        ("/mud-fishing/drinks-baskets-zones/?cat=Drink#gear-database", "Luck Drinks Ladder", "Scale toward x100 Luck"),
        ("/mud-fishing/game-passes/", "x2 Luck vs Faster Fishing", "Best event-hunting pass"),
        ("/mud-fishing/codes/", "Active Boost Codes", "Stack 2x Cash with Gold Rush"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · {esc(PAGES_DATA["patch_label"])}</p>
  <p class="mf-lead">Filter gameplay-verified fish $/s benchmarks ($2/s Common Roach to $6.1M/s Mythical Tusked Octopus), 9 confirmed mutations (out of 13 live + 1 Update 2), and all 4 Luck/Cash map events.</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">Mutations &amp; Rarity Essentials</span>
  <p>Fish scale from <strong>Common</strong> and <strong>Uncommon</strong> (Triggerfish $8/s, Rudd $26/s) up to <strong>Mythical</strong> ($6.1M/s) and <strong>Divine</strong> (Eclipse Dragon, Coral Titan). Weight, <code>TINY</code> rolls, and <strong>Shiny + mutation stacking</strong> (<em>Shocked Shiny Ruffles</em>, <em>Radioactive Leatherback Turtle</em>) multiply $/s—farm <strong>Blood Moon, Aurora, Gold Rush, and 5x Luck Golden Spots</strong>.</p>
</div>

{action_bar}

<section id="fish-mutations-db" class="mf-section" data-mf-filter-root>
  <h2>Searchable Fish &amp; Mutations Index ({len(items)} Verified Entries)</h2>
  <div class="mf-controls">
    <div class="mf-field">
      <label for="mf-fm-search">Search fish, mutation, or rarity</label>
      <input id="mf-fm-search" type="search" data-mf-search placeholder="e.g. Octopus, Neon, Solar, Divine">
    </div>
    <div class="mf-field">
      <label for="mf-fm-cat">Filter type</label>
      <select id="mf-fm-cat" data-mf-cat>
        <option value="all">All Fish &amp; Mutations</option>
        <option value="Fish">Fish Samples Only</option>
        <option value="Mutation">Mutations &amp; Variants Only</option>
      </select>
    </div>
    <div class="mf-field">
      <label for="mf-fm-sort">Sort order</label>
      <select id="mf-fm-sort" data-mf-sort>
        <option value="default">Rarity &amp; Tier Order</option>
        <option value="cost-desc">Sample $/s: High to Low</option>
        <option value="cost-asc">Sample $/s: Low to High</option>
        <option value="name-asc">Name: A to Z</option>
      </select>
    </div>
  </div>

  <div class="mf-control-bar">
    <p class="mf-count-note" data-mf-count aria-live="polite">Showing {len(items)} of {len(items)} entries</p>
    <div class="mf-btn-row">
      <button type="button" class="mf-copy-btn" data-mf-reset>Reset Filters</button>
      <button type="button" class="mf-copy-btn" data-mf-share>Copy Share Link</button>
    </div>
  </div>

  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Name</th>
          <th>Type</th>
          <th>Rarity / Slot</th>
          <th>Observed $/s or Effect</th>
          <th>Gameplay Notes</th>
          <th>Verification</th>
        </tr>
      </thead>
      <tbody data-mf-tbody>
        {"".join(rows_html)}
        <tr data-mf-empty hidden><td colspan="6">No fish or mutations match your query—click Reset Filters to show the full list.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="world-events" class="mf-section">
  <h2>All 4 World Events &amp; Luck Boosters</h2>
  <p>Blood Moon, Aurora, Gold Rush, and Golden Spot are active environmental boosters rather than standalone mutations. Keep your best multi-fish basket and highest Luck drink equipped so you can farm nonstop whenever a server event triggers:</p>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Event / Spot</th>
          <th>Official Effect</th>
          <th>Best Farming Strategy</th>
        </tr>
      </thead>
      <tbody>{event_rows}</tbody>
    </table>
  </div>
</section>

<section id="mutation-visuals" class="mf-section">
  <h2>Mutated Aquarium &amp; Multi-Catch Gameplay Benchmarks</h2>
  <p>Notice how quickly income leaps once mutated and Mythical species replace starter stands: Crystal Armored Eel ($1.8K/s) and Solar Plesiosaurus ($3.1K/s) anchor mid-game income, while a 140.7 kg Mythical Tusked Octopus jumps straight to $6.1M/s inside the late-game aquarium.</p>
  <div class="mf-media-grid">
    {figure_frame(
        "/assets/mud-fishing/frames/mutated-eel-plesiosaurus.webp",
        "Mud Fishing wooden aquarium displaying Crystal Armored Eel at $1.8K/s and Solar Plesiosaurus at $3.1K/s",
        "Crystal Armored Eel ($1.8K/s) and Solar Plesiosaurus ($3.1K/s) show how mid-game mutations multiply passive cash."
    )}
    {figure_frame(
        "/assets/mud-fishing/frames/candy-valley-tusked-octopus.webp",
        "Late-game Mud Fishing aquarium showing Candy Valley $150M progress bar and a Mythical Tusked Octopus earning $6.1M/s",
        "Mythical Tusked Octopus (140.7 kg, $6.1M/s) displayed in a glass aquarium with Candy Valley ($150M) tracked above."
    )}
  </div>
  <div class="mf-media-grid">
    {figure_frame(
        "/assets/mud-fishing/frames/multi-catch-mutations.webp",
        "Multi-fish basket haul in Mud Fishing pulling Blazing Sculpin and Frozen Bitterling mutations simultaneously",
        "Upgrading your basket lets a single mud pour roll multiple mutations at once, such as Blazing Sculpin and Frozen Bitterling."
    )}
    {figure_frame(
        "/assets/mud-fishing/frames/golden-spot-multicatch.webp",
        "Mud Fishing gameplay pull inside a glowing Golden Spot showing Epic Red Gurnard TINY x0.61 ($122/s), Red Gurnard ($127/s), and Uncommon Triggerfish ($8/s)",
        "Golden Spot luck beams boost multi-catch hauls—this single pull landed two Epic Red Gurnards ($122-$127/s, including TINY x0.61) alongside an Uncommon Triggerfish ($8/s)."
    )}
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_game_passes(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    passes = PAGES_DATA["official_gamepasses"]
    live = [p for p in passes if p["status"] == "For Sale"]
    total_robux = sum(p["price"] for p in live)

    rows_html = []
    for idx, gp in enumerate(passes):
        tier = gp["tier"]
        t_cls = "mf-badge-s" if tier == "S" else ("mf-badge-a" if tier == "A" else ("mf-badge-b" if tier == "B" else "mf-badge-info"))
        price_str = f"R${gp['price']}" if gp["price"] > 0 else "Off-Sale"
        ic = img_tag(gp["icon"], "", loading="eager" if idx < 5 else "lazy")
        calc_link = (
            f'<a href="/mud-fishing/income-calculator/?preset={esc(gp["calc_preset"])}">Simulate</a>'
            if gp["calc_preset"] in {"x2cash", "vip"}
            else "—"
        )
        rows_html.append(
            f'<tr id="gp-{esc(gp["slug"])}" data-mf-row data-slug="{esc(gp["slug"])}" '
            f'data-cat="{esc(gp["status"])}" data-name="{esc(gp["name"])}" '
            f'data-num="{gp["price"]}" data-order="{idx}">'
            f'<td><span class="mf-item-cell"><span class="mf-icon-box">{ic}</span><strong>{esc(gp["name"])}</strong></span></td>'
            f'<td class="col-nowrap"><span class="mf-badge {t_cls}">{esc(tier)}</span></td>'
            f'<td class="col-nowrap">{price_str}</td>'
            f'<td class="col-nowrap">{esc(gp["status"])}</td>'
            f'<td>{esc(gp["official_desc"])}</td>'
            f'<td>{esc(gp["verdict"])}</td>'
            f'<td class="col-nowrap">{calc_link}</td>'
            "</tr>"
        )

    faqs = [
        {
            "q": "Is VIP worth buying before x2 Cash in Mud Fishing?",
            "a": "No. VIP costs 299 Robux for 1.5x Cash plus a chat tag, whereas x2 Cash costs 199 Robux for a full 2.0x Cash multiplier. Always buy x2 Cash first if your goal is faster progression."
        },
        {
            "q": "How much do all live Mud Fishing Game Passes cost together?",
            "a": "All 6 live Game Passes (Auto Collect R$99, Faster Fishing R$149, x2 Gems R$149, x2 Cash R$199, x2 Luck R$249, and VIP R$299) total 1,144 Robux."
        },
        {
            "q": "Is the x2 Gems Game Pass (149 Robux) worth buying?",
            "a": "x2 Gems launched for sale on January 2, 2027 at 149 Robux ('Find 2x Gems when you fish!'). Prioritize Auto Collect (R$99) and x2 Cash (R$199) first for core zone unlocks, then add x2 Gems once Gems upgrades become a main bottleneck."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_bar = render_action_bar([
        ("/mud-fishing/income-calculator/?preset=x2cash", "Test x2 Cash (R$199)", "Compare vs base $/s"),
        ("/mud-fishing/income-calculator/?preset=vip", "Test VIP (R$299)", "Compare 1.5x vs 2.0x"),
        ("/mud-fishing/codes/", "Free 2x Cash Code", "Redeem RELEASE before spending"),
        ("/mud-fishing/drinks-baskets-zones/", "Free Zone & Gear Path", "Progress 100% F2P"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · {esc(PAGES_DATA["patch_label"])}</p>
  <p class="mf-lead">Official Roblox API audit of all {len(live)} live Mud Fishing Game Passes (R${total_robux:,} total) plus {len(passes) - len(live)} legacy off-sale API entry, ranked by progression value per Robux.</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">Best Robux Buy Order</span>
  <p><strong>1. Auto Collect (R$99)</strong> for effortless AFK/pad pickup &rarr; <strong>2. x2 Cash (R$199)</strong> for the highest cash-per-Robux multiplier &rarr; <strong>3. Faster Fishing (R$149)</strong> to double event pulls &rarr; <strong>4. x2 Luck (R$249)</strong> for late-game Mythical/Divine hunting &rarr; <strong>5. x2 Gems (R$149, launched Jan 2)</strong> once you actively farm Gems &rarr; <strong>6. VIP (R$299)</strong> last (1.5x Cash costs R$100 more than 2x Cash). Redeem free code <a href="/mud-fishing/codes/">RELEASE</a> before buying temporary Robux boosts.</p>
</div>

{action_bar}

<section id="gamepass-database" class="mf-section" data-mf-filter-root>
  <h2>All {len(passes)} Official Mud Fishing Game Passes (Roblox API Verified)</h2>
  <div class="mf-controls">
    <div class="mf-field">
      <label for="mf-gp-search">Search pass name or perk</label>
      <input id="mf-gp-search" type="search" data-mf-search placeholder="e.g. Cash, Luck, Gems, VIP">
    </div>
    <div class="mf-field">
      <label for="mf-gp-cat">Filter availability</label>
      <select id="mf-gp-cat" data-mf-cat>
        <option value="all">All 7 API Passes</option>
        <option value="For Sale">Live For Sale Only ({len(live)})</option>
        <option value="Off-Sale (Legacy)">Legacy Off-Sale (x2 Strength)</option>
      </select>
    </div>
    <div class="mf-field">
      <label for="mf-gp-sort">Sort order</label>
      <select id="mf-gp-sort" data-mf-sort>
        <option value="default">Recommended Value Tier</option>
        <option value="cost-asc">Price: Low to High</option>
        <option value="cost-desc">Price: High to Low</option>
        <option value="name-asc">Name: A to Z</option>
      </select>
    </div>
  </div>

  <div class="mf-control-bar">
    <p class="mf-count-note" data-mf-count aria-live="polite">Showing {len(passes)} of {len(passes)} entries</p>
    <div class="mf-btn-row">
      <button type="button" class="mf-copy-btn" data-mf-reset>Reset Filters</button>
      <button type="button" class="mf-copy-btn" data-mf-share>Copy Share Link</button>
    </div>
  </div>

  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Game Pass</th>
          <th>Tier</th>
          <th>Price</th>
          <th>Status</th>
          <th>Official Description</th>
          <th>Value Verdict</th>
          <th>Calculator</th>
        </tr>
      </thead>
      <tbody data-mf-tbody>
        {"".join(rows_html)}
        <tr data-mf-empty hidden><td colspan="7">No Game Passes match your filter—click Reset Filters to view all 7 entries.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="budget-plans" class="mf-section">
  <h2>Recommended Robux Budgets (99 R$ to 1,144 R$)</h2>
  <div class="mf-cards-2">
    <div class="mf-card">
      <h3>Budget Starter (99 Robux)</h3>
      <p>Pick <strong>Auto Collect (R$99)</strong>. It keeps every aquarium pad drained automatically while you camp Sunset Canyon, Frozen Tundra, and Golden Spot spawns—see our <a href="/mud-fishing/auto-farm-afk-guide/">Safe AFK &amp; Auto-Farm Guide</a> for full passive setups.</p>
    </div>
    <div class="mf-card">
      <h3>Fastest Progression Duo (298 Robux)</h3>
      <p>Combine <strong>Auto Collect (R$99) + x2 Cash (R$199)</strong>. Together they cost 1 Robux less than VIP alone while doubling cash and automating pad collection.</p>
    </div>
    <div class="mf-card">
      <h3>Active Grinder Trio (447 Robux)</h3>
      <p>Add <strong>Faster Fishing (R$149)</strong> so bites trigger 2x faster during limited Blood Moon, Aurora, and Golden Spot windows.</p>
    </div>
    <div class="mf-card">
      <h3>Avoid Temporary Robux Boosts</h3>
      <p>Skip recurring 12-Robux <code>x2 Cash 15m</code> or 19-Robux <code>x2 Luck 15m</code> consumables if you play regularly—permanent Game Passes pay back within a few hours.</p>
    </div>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


# ==================== EXACT PIECEWISE CALCULATOR (MIRRORS app.js) ====================
CALC_ZONES = [
    ("sunset-canyon", "Sunset Canyon", 10_000),
    ("frozen-tundra", "Frozen Tundra", 50_000),
    ("misty-swamp", "Misty Swamp", 20_000_000),
    ("candy-valley", "Candy Valley", 150_000_000),
    ("cosmic-abyss", "Cosmic Abyss", 1_000_000_000),
]


def fmt_cash_int(val: int) -> str:
    if val < 0:
        val = 0
    if val >= 1_000_000_000:
        b_scaled = (val + 5_000_000) // 10_000_000
        return f"${b_scaled // 100}.{b_scaled % 100:02d}B"
    if val >= 10_000_000:
        m_scaled = (val + 5_000) // 10_000
        return f"${m_scaled // 100}.{m_scaled % 100:02d}M"
    return f"${val:,}"


def fmt_duration_int(sec: int) -> str:
    if sec <= 0:
        return "Unlocked now"
    if sec > 315_360_000:
        return ">10y (3,650d+)"
    days = sec // 86400
    hrs = (sec % 86400) // 3600
    mins = (sec % 3600) // 60
    rem_s = sec % 60
    if days > 0:
        return f"{days}d {hrs}h {mins}m {rem_s}s"
    if hrs > 0:
        return f"{hrs}h {mins}m {rem_s}s"
    if mins > 0:
        return f"{mins}m {rem_s}s"
    return f"{rem_s}s"


def calc_piecewise_eta(rem: int, base_num: int, base_den: int, eff_num: int, eff_den: int, use_rel: bool) -> int:
    if rem <= 0:
        return 0
    if not use_rel:
        return (rem * base_den + base_num - 1) // base_num
    if rem * eff_den <= eff_num * 1800:
        return (rem * eff_den + eff_num - 1) // eff_num
    rem_after_scaled = rem * base_den - eff_num * 1800
    post_sec = (rem_after_scaled + base_num - 1) // base_num
    return 1800 + post_sec


def compute_calc_snapshot(dps: int, bank: int, friend_pct: int, use_rel: bool, use_x2: bool, use_vip: bool, target_id: str) -> dict:
    base_num = dps * (2 if use_x2 else 1) * (3 if use_vip else 1) * (100 + friend_pct)
    base_den = (2 if use_vip else 1) * 100
    eff_num = base_num * (2 if use_rel else 1)
    eff_den = base_den
    eff_dps = eff_num // eff_den
    per_min = (eff_num * 60) // eff_den
    per_30m = (eff_num * 1800) // eff_den
    per_hour = ((eff_num * 1800 + base_num * 1800) // base_den) if use_rel else ((base_num * 3600) // base_den)
    per_8h = (base_num * 28800) // base_den
    rel_extra = (base_num * 1800) // base_den
    mult_pct = ((2 if use_x2 else 1) * (3 if use_vip else 1) * (100 + friend_pct) * (2 if use_rel else 1) * 100) // eff_den
    zone_rows = []
    target_eta_str = ""
    for zid, zname, zcost in CALC_ZONES:
        need = max(0, zcost - bank)
        s_base = calc_piecewise_eta(need, base_num, base_den, base_num, base_den, False)
        s_eff = calc_piecewise_eta(need, base_num, base_den, eff_num, eff_den, use_rel)
        zone_rows.append((zid, zname, fmt_cash_int(zcost), fmt_duration_int(s_base), fmt_duration_int(s_eff)))
        if zid == target_id:
            target_eta_str = f"{fmt_duration_int(s_eff)} ({zname})"
    return {
        "eff_dps": fmt_cash_int(eff_dps) + "/s",
        "mult": f"{mult_pct // 100}.{mult_pct % 100:02d}x",
        "per_min": fmt_cash_int(per_min),
        "per_30m": fmt_cash_int(per_30m),
        "per_hour": fmt_cash_int(per_hour),
        "per_8h": fmt_cash_int(per_8h),
        "rel_extra": "+" + fmt_cash_int(rel_extra),
        "target_eta": target_eta_str,
        "zone_rows": zone_rows,
    }


def build_calculator(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    snap = compute_calc_snapshot(320, 4200, 0, True, False, False, "frozen-tundra")
    static_eta_rows = "".join(
        f'<tr><td>{esc(zname)}</td><td class="col-nowrap">{esc(zcost)}</td><td class="col-nowrap">{esc(s_base)}</td><td class="col-nowrap">{esc(s_eff)}</td></tr>'
        for _zid, zname, zcost, s_base, s_eff in snap["zone_rows"]
    )
    faqs = [
        {
            "q": "How does the Mud Fishing calculator compute x2 Cash, VIP, and Friend Boost?",
            "a": "The calculator uses exact integer rational math (zero floating-point rounding drift) multiplying base aquarium $/s by 2x (x2 Cash), 1.5x (VIP), your Friend Boost percentage, and an optional 2x RELEASE boost."
        },
        {
            "q": "Does this calculator save my data or use cookies?",
            "a": "No. It runs 100% locally in your browser with zero cookies and zero local storage. Clicking Copy Share Link encodes your active $/s, passes, and zone target into the page URL so you can bookmark or share it."
        },
        {
            "q": "Why does the 8-hour offline figure exclude RELEASE?",
            "a": "Code RELEASE only lasts 30 minutes (1,800 seconds), so the 8-hour offline estimate intentionally calculates using only your permanent multipliers (x2 Cash, VIP, and Friend Boost) for realistic overnight planning."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)
    app_ld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Mud Fishing Offline Cash & Zone Unlock Calculator",
        "url": f"{SITE}{page['url']}",
        "applicationCategory": "GameApplication",
        "operatingSystem": "Web",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

    action_bar = render_action_bar([
        ("/mud-fishing/codes/", "Get RELEASE 2x Cash", "30-minute cash surge"),
        ("/mud-fishing/game-passes/", "Compare x2 Cash vs VIP", "199 R$ vs 299 R$ math"),
        ("/mud-fishing/drinks-baskets-zones/?cat=Zone#gear-database", "All Zone Gates", "$10K to $1B ladder"),
        ("/mud-fishing/mutations-events-fish/", "Boost Your $/s", "Fish & mutation values"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Zero-Storage Interactive Tool</p>
  <p class="mf-lead">Estimate exact passive aquarium cash per minute, 30-minute RELEASE boost profit, 8-hour offline income, and unlock countdowns for Sunset Canyon ($10K) through Cosmic Abyss ($1B).</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">Quick Presets</span>
  <p>Enter the combined <code>$/s</code> shown above your aquarium stands (or pick a verified gameplay preset below), toggle your active passes, and click <strong>Copy Share Link</strong> to share your exact setup URL.</p>
</div>

{action_bar}

<section id="mf-income-calculator" class="mf-section">
  <h2>Aquarium Passive Income &amp; Zone Unlock Planner</h2>
  <div class="mf-preset-row" aria-label="Aquarium income presets">
    <button type="button" class="mf-preset-btn" data-calc-preset="starter" aria-pressed="false">Starter ($10/s)</button>
    <button type="button" class="mf-preset-btn" data-calc-preset="early" aria-pressed="false">Early Epic Tarpon ($320/s)</button>
    <button type="button" class="mf-preset-btn" data-calc-preset="mid" aria-pressed="false">Mutated Mid-Game ($5K/s)</button>
    <button type="button" class="mf-preset-btn" data-calc-preset="mythical" aria-pressed="false">Mythical Octopus ($6.1M/s)</button>
  </div>

  <div class="mf-calc-layout">
    <div class="mf-calc-panel">
      <div class="mf-controls" style="grid-template-columns: repeat(2, minmax(0, 1fr)); margin-top: 0; border: 0; padding: 0; background: transparent;">
        <div class="mf-field">
          <label for="mf-dps">Base Aquarium Cash / sec ($/s)</label>
          <input id="mf-dps" type="number" min="1" max="1000000000" step="1" value="320">
        </div>
        <div class="mf-field">
          <label for="mf-bank">Current Cash on Hand ($)</label>
          <input id="mf-bank" type="number" min="0" max="1000000000000" step="100" value="4200">
        </div>
        <div class="mf-field">
          <label for="mf-friend">Friend Boost (%)</label>
          <input id="mf-friend" type="number" min="0" max="100" step="5" value="0">
        </div>
        <div class="mf-field">
          <label for="mf-zone">Target Zone Gate</label>
          <select id="mf-zone">
            <option value="sunset-canyon">Sunset Canyon ($10,000)</option>
            <option value="frozen-tundra" selected>Frozen Tundra ($50,000)</option>
            <option value="misty-swamp">Misty Swamp ($20,000,000)</option>
            <option value="candy-valley">Candy Valley ($150,000,000)</option>
            <option value="cosmic-abyss">Cosmic Abyss ($1,000,000,000)</option>
          </select>
        </div>
      </div>

      <div class="mf-check-grid">
        <label class="mf-check"><input id="mf-chk-release" type="checkbox" checked> Code RELEASE (2x / 30m)</label>
        <label class="mf-check"><input id="mf-chk-x2cash" type="checkbox"> x2 Cash Pass (R$199)</label>
        <label class="mf-check"><input id="mf-chk-vip" type="checkbox"> VIP Pass (1.5x, R$299)</label>
      </div>

      <div class="mf-btn-row">
        <button type="button" id="mf-calc-share" class="mf-btn-secondary">Copy Share Link</button>
      </div>
    </div>

    <div class="mf-calc-results" aria-live="polite">
      <h3>Live Payout &amp; Unlock ETA</h3>
      <div class="mf-kpi-grid">
        <div class="mf-kpi"><span>Effective Cash / sec (30m)</span><strong id="mf-out-dps">{esc(snap["eff_dps"])}</strong></div>
        <div class="mf-kpi"><span>Active Multiplier</span><strong id="mf-out-mult">{esc(snap["mult"])}</strong></div>
        <div class="mf-kpi"><span>Per Minute</span><strong id="mf-out-min">{esc(snap["per_min"])}</strong></div>
        <div class="mf-kpi"><span>30-Min Session</span><strong id="mf-out-30m">{esc(snap["per_30m"])}</strong></div>
        <div class="mf-kpi"><span>1-Hour Active (30m Boost + 30m Base)</span><strong id="mf-out-hour">{esc(snap["per_hour"])}</strong></div>
        <div class="mf-kpi"><span>8-Hour Offline (Perm)</span><strong id="mf-out-8h">{esc(snap["per_8h"])}</strong></div>
      </div>
      <div class="mf-kpi" style="margin-bottom: 10px;">
        <span>Extra Net Profit from Code RELEASE (30m)</span>
        <strong id="mf-out-release-gain">{esc(snap["rel_extra"])}</strong>
      </div>
      <div class="mf-kpi">
        <span>Selected Zone Countdown</span>
        <strong id="mf-out-eta">{esc(snap["target_eta"])}</strong>
      </div>
    </div>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="zone-eta-table" class="mf-section">
  <h2>All Verified Zone Unlock Countdowns</h2>
  <p>Compare how long every verified Mud Fishing biome gate takes using your permanent income alone versus running active boosts:</p>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Zone Gate</th>
          <th>Unlock Cost</th>
          <th>ETA (Permanent Multipliers)</th>
          <th>ETA (With Active Toggle)</th>
        </tr>
      </thead>
      <tbody id="mf-zone-eta-body">
        {static_eta_rows}
      </tbody>
    </table>
  </div>
  {figure_frame(
      "/assets/mud-fishing/frames/cosmic-abyss-aquarium.webp",
      "Late-game Mud Fishing aquarium hall showing glass display tanks and the Cosmic Abyss $1B zone unlock progress bar",
      "Reaching late-game gates like Cosmic Abyss ($1B) relies on replacing starter stands with Mythical and mutated million-per-second fish."
  )}
</section>

{ad_slot("heartopia_in_content_2")}

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, app_ld, faq_ld])


def build_about(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Independent Roblox Guide Section · Updated {esc(PAGES_DATA["updated_long"])}</p>
</div>

<section class="mf-section">
  <h2>Unofficial Fan Guide Disclosure</h2>
  <p>This Mud Fishing section on Heartopia.Life is an independent fan resource created for Roblox players. It is not affiliated with, endorsed by, or sponsored by <strong>{esc(PAGES_DATA["developer"])}</strong> ({esc(PAGES_DATA["developer_alias"])}) or Roblox Corporation.</p>
</section>

<section class="mf-section">
  <h2>How Mud Fishing Facts &amp; Numbers Are Verified</h2>
  <ul>
    <li><strong>Official Roblox APIs:</strong> Experience metadata (Place ID <code>{esc(PAGES_DATA["place_id"])}</code>, Universe ID <code>{esc(PAGES_DATA["universe_id"])}</code>), server size (5 players), all 7 Game Pass listings and icons, VoyageFlop group details, and official Update 2 Afterlife schedules are read directly from Roblox public APIs.</li>
    <li><strong>Gameplay HUD Captures:</strong> Zone cash gates ($10K Sunset Canyon, $50K Frozen Tundra, $20M Misty Swamp, $150M Candy Valley, $1B Cosmic Abyss), fish $/s benchmarks ($2/s Roach through $6.1M/s Tusked Octopus), Shiny + Shocked mutation stacking, and the tutorial 'basketball' typo are verified directly from live gameplay footage.</li>
    <li><strong>Transparent Boundaries:</strong> Intermediate zone gates and shop prices not yet confirmed on live HUD captures are marked clearly rather than estimated, and pages update rapidly after weekly Saturday patches.</li>
  </ul>
</section>

<section class="mf-section">
  <h2>What This Section Covers</h2>
  <ul>
    <li><a href="/mud-fishing/codes/">Codes &amp; Update 2 Drop</a> — working codes, 30-minute RELEASE profit timing, and free group Epic fish steps.</li>
    <li><a href="/mud-fishing/update-2-afterlife/">Update 2 Afterlife &amp; Update 3 Guide</a> — official UTC event windows, {U2_CTX["changes_count"]} announced patch changes, Olympus reworks, and Gems HUD tracking.</li>
    <li><a href="/mud-fishing/beginner-guide/">Beginner Guide</a> — exact $750 tutorial order, Pen Level/Index shortcuts, and early progression tips.</li>
    <li><a href="/mud-fishing/auto-farm-afk-guide/">Safe AFK &amp; Auto-Farm Guide</a> — Roblox script ban risks plus 5 legal offline and passive cash methods.</li>
    <li><a href="/mud-fishing/drinks-baskets-zones/">Drinks, Baskets &amp; Zones Database</a> — searchable unlock ladder (5 verified gates) and Olympus rework tracking.</li>
    <li><a href="/mud-fishing/mutations-events-fish/">Mutations, Fish &amp; Events</a> — verified fish $/s benchmarks, 13+ mutations, and 4 map events.</li>
    <li><a href="/mud-fishing/game-passes/">Game Passes Guide</a> — all 6 live passes (R$1,144 total, including x2 Gems R$149) and 1 legacy off-sale API entry ranked by Robux value.</li>
    <li><a href="/mud-fishing/income-calculator/">Offline Cash &amp; Zone Calculator</a> — zero-storage URL-shareable passive income planner.</li>
  </ul>
  <p>Spotted a new Update 2 code or shop price change? Reach our editors via the <a href="/mud-fishing/contact/">Contact page</a>.</p>
</section>
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld])


def build_contact(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    email = PAGES_DATA["contact_email"]
    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Corrections &amp; Update 2 Code Tips · Updated {esc(PAGES_DATA["updated_long"])}</p>
</div>

<section class="mf-section">
  <h2>Editorial Contact Email</h2>
  <p>Send newly released Mud Fishing codes, Afterlife Update 2 zone or fish stats, or calculator bug reports directly to our guide editors:</p>
  <p><strong>Email:</strong> <a href="mailto:{esc(email)}">{esc(email)}</a></p>
  <p>This inbox reaches the unofficial Heartopia.Life editorial team only. We cannot restore Roblox accounts, refund Robux purchases, or resolve VoyageFlop moderation actions.</p>
</section>

<section class="mf-section">
  <h2>Helpful Details to Include</h2>
  <ul>
    <li><strong>New or expired codes:</strong> Exact code spelling, reward granted, and whether it required tutorial completion.</li>
    <li><strong>Zone, drink, or basket prices:</strong> Exact in-game Cash cost, Luck multiplier, or basket fish capacity after Update 2.</li>
    <li><strong>Fish &amp; mutation benchmarks:</strong> Species name, rarity tier, weight (kg), mutation tags, and observed $/s.</li>
    <li><strong>Calculator or filter feedback:</strong> Your browser, device width, and the URL generated by Copy Share Link.</li>
  </ul>
  <p>For data and analytics disclosures, review the <a href="/privacy/#mud-fishing">Mud Fishing section of our Privacy Policy</a>.</p>
</section>
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld])


def build_update2(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    u2 = U2_CTX
    u3 = U3_CTX
    event_cards = []
    for ev in PAGES_DATA["official_events"]:
        hl_lis = "".join(f"<li>{esc(h)}</li>" for h in ev["highlights"])
        event_cards.append(
            '<div class="mf-card">'
            f'<h3>{esc(ev["title"])} &mdash; {esc(ev["subtitle"])}</h3>'
            f'<p><strong>Official Event Window:</strong> {esc(ev["window_utc"])} (Event ID <code>{esc(ev["id"])}</code>)</p>'
            f"<ul>{hl_lis}</ul>"
            "</div>"
        )

    faqs = [
        {
            "q": "What time did Mud Fishing Update 2 (Afterlife) release?",
            "a": f"Per the official Roblox Virtual Events API (updated {u2['api_updated_short']}), {u2['title']} rolled out on {u2['window_range']} (client build updated Jan 2 at 18:55 UTC) alongside the 149 Robux x2 Gems Game Pass."
        },
        {
            "q": "Were Olympus Basket and Olympus Nectar reworked in Update 2?",
            "a": f"Yes. Official {u2['title']} event notes explicitly list reworked Olympus Basket and Olympus Nectar alongside 1 new drink and 1 new basket—check the updated in-game stand stats before spending endgame cash."
        },
        {
            "q": "When is Mud Fishing Update 3 scheduled?",
            "a": f"VoyageFlop updated {u3['title']} in the official Roblox Virtual Events API (Event ID 4543946896013656749) to {u3['window_range']}, one week after Update 2."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_bar = render_action_bar([
        ("/mud-fishing/codes/", f"Track {u2['promised_new_codes']} New Codes", "Check live RELEASE + U2 drops"),
        ("/mud-fishing/drinks-baskets-zones/", "Olympus & Zone Ladder", "5 verified gates + Afterlife"),
        ("/mud-fishing/game-passes/", "Live x2 Gems (R$149)", "6 live passes ranked (R$1,144)"),
        ("/mud-fishing/income-calculator/?preset=mid", "Plan Zone Unlock Cash", "Simulate zone unlock ETA"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Official Roblox Event API Verified</p>
  <p class="mf-lead">{esc(u2["title"])} rolled out {esc(u2["window_short"])}: {u2["changes_count"]} official changes, live x2 Gems (R$149), Olympus reworks &amp; {esc(u3["title"])} ({esc(u3["date_short"])}).</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">Update 2 Live &amp; Update 3 Schedule</span>
  <p><strong>{esc(u2["title"])}</strong> launched {esc(u2["window_range"])} with <strong>x2 Gems (149 R$)</strong>, Afterlife zone, 5 fish, new drink/basket/mutation, and Olympus reworks. <strong>{esc(u3["title"])}</strong> is set for <strong>{esc(u3["window_short"])}</strong>.</p>
</div>

{action_bar}

<nav class="mf-toc" aria-label="On this page">
  <a href="#u2-changes">{u2["changes_count"]} Changes</a>
  <a href="#u2-schedule-clarification">{esc(u2["start_hm"])} vs 17:00 UTC</a>
  <a href="#u2-prep-checklist">Pre-Patch Prep</a>
  <a href="#u2-roadmap">U1–U3 Timeline</a>
  <a href="#gems-clue">Gems HUD</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="u2-changes" class="mf-section">
  <h2>All {u2["changes_count"]} Announced Changes in {esc(u2["title"])}</h2>
  <p>VoyageFlop published the exact Update 2 feature list directly inside Roblox Event <code>8262811642868400915</code>:</p>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Category</th>
          <th>Announced Content</th>
          <th>Player Impact &amp; Action</th>
        </tr>
      </thead>
      <tbody>
        <tr><td><strong>New Zone (11th)</strong></td><td>Afterlife biome</td><td>Extends the 10-zone base ladder past Sakura Gardens; save cash before buying late-game cosmetics.</td></tr>
        <tr><td><strong>New Fish</strong></td><td>5 New Fishes</td><td>Expect higher late-game $/s aquarium centerpieces; keep 2-3 stand slots easy to swap via <strong>E</strong>.</td></tr>
        <tr><td><strong>New Gear</strong></td><td>1 New Drink &amp; 1 New Basket</td><td>Compare their Luck and fish-per-pour stats against reworked Olympus gear before spending.</td></tr>
        <tr><td><strong>Mutations</strong></td><td>1 New Mutation (14th) + Mutation VFX rework (Fixed Part)</td><td>Raises total mutations from 13 to 14 and polishes visual effects on mutated displays.</td></tr>
        <tr><td><strong>Gear Reworks</strong></td><td>Reworked Olympus Basket &amp; Olympus Nectar</td><td>Hold major endgame drink/basket cash purchases until post-rework multipliers are verified in-game.</td></tr>
        <tr><td><strong>New Codes</strong></td><td>{u2["promised_new_codes"]} New Codes announced</td><td>Watch our <a href="/mud-fishing/codes/">Mud Fishing Codes tracker</a> right after {esc(u2["window_short"])} for live redemption.</td></tr>
        <tr><td><strong>Limited Event</strong></td><td>1 New Exclusive Event</td><td>Pair with your highest-capacity basket and <a href="/mud-fishing/mutations-events-fish/#world-events">Luck boosts</a> during launch hour.</td></tr>
      </tbody>
    </table>
  </div>
  <div class="mf-media-grid">
    {figure_frame(
        "/assets/mud-fishing/promo/update-2-afterlife-banner.webp",
        "Official Roblox event banner for Mud Fishing AFTERLIFE UPDATE 2 showing a glowing winged multi-armed boss creature",
        "Official Roblox Virtual Event banner (mediaId 96652420975804) for AFTERLIFE [ UPDATE 2 ]."
    )}
    {figure_frame(
        "/assets/mud-fishing/promo/afterlife-boss.webp",
        "Official Mud Fishing artwork showing players pulling a glowing green-flamed skeletal boss fish out of a mud pit",
        "Official Afterlife promotional key art highlighting skeletal trophy catches and mud-pit gear."
    )}
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="u2-schedule-clarification" class="mf-section">
  <h2>Why Some Sites Say 17:00 UTC Instead of {esc(u2["start_hm"])} UTC</h2>
  <p>Early December 30 third-party recaps cached an older <strong>17:00 UTC (12:00 PM EST)</strong> estimate. However, VoyageFlop updated official Roblox Virtual Event <code>8262811642868400915</code> on <strong>{esc(u2["api_updated_long"])} ({esc(u2["api_updated_hm"])})</strong>, adjusting the start window to <strong>{esc(u2["window_range"])}</strong>. Log in 10 minutes before <strong>{esc(u2["start_hm"])} UTC</strong> so you do not miss the launch-hour exclusive event or initial code drop.</p>
</section>

<section id="u2-prep-checklist" class="mf-section">
  <h2>5-Step Pre-Patch Prep Checklist</h2>
  <ol>
    <li><strong>Clear duplicate low-tier fish from your Fish bag</strong> so your inventory never caps mid-event when pulling with upgraded baskets.</li>
    <li><strong>Load your highest-$/s fish on aquarium stands</strong> so passive offline cash keeps banking right up to patch launch—check your hourly pace in the <a href="/mud-fishing/income-calculator/">Income Calculator</a>.</li>
    <li><strong>Pause Olympus Basket / Olympus Nectar purchases</strong> until the official Update 2 rework stats go live.</li>
    <li><strong>Hold code <code>RELEASE</code> (or stack it smartly)</strong> if you have not claimed it yet—popping a 30-minute 2x Cash boost after placing higher-tier Update 2 fish yields far more cash than popping it early.</li>
    <li><strong>Join the VoyageFlop Roblox group</strong> beforehand if you still need the free Epic fish chest in Summer Forest.</li>
  </ol>
</section>

<section id="u2-roadmap" class="mf-section">
  <h2>Official Update 1 &rarr; Update 2 &rarr; {esc(u3["title"])} Timeline</h2>
  <p>VoyageFlop follows a fast weekly Saturday patch cadence tracked directly via Roblox Virtual Events:</p>
  <div class="mf-cards-2">
    {"".join(event_cards)}
  </div>
</section>

<section id="gems-clue" class="mf-section">
  <h2>Live Gems HUD Counter &amp; Newly Launched x2 Gems Game Pass (149 R$)</h2>
  <p>Live gameplay HUD captures already displayed a purple <strong>Gems</strong> counter in the bottom-left corner right above your Cash balance and <strong>Friend Boost</strong>. On January 2, 2027 (14:47 UTC), VoyageFlop officially switched the <strong>x2 Gems</strong> Game Pass (<code>id 2136019120</code>: <em>"Find 2x Gems when you fish!"</em>) from off-sale to <strong>For Sale at 149 Robux</strong>, bringing the store to 6 live passes (R$1,144 total). See where it ranks in our <a href="/mud-fishing/game-passes/#gp-x2-gems">Game Passes Tier List</a>.</p>
  {figure_frame(
      "/assets/mud-fishing/frames/candy-valley-tusked-octopus.webp",
      "Mud Fishing live HUD showing Pen Level 6, 39 purple Gems counter, $216.3M cash, Friend Boost, and Candy Valley $150M progress bar",
      "Live gameplay HUD confirms the purple Gems counter and Pen Level scaling, now paired with the live 149 Robux x2 Gems Game Pass."
  )}
</section>

{ad_slot("heartopia_in_content_2")}

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_auto_farm(page: dict, codes_state: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faqs = [
        {
            "q": "Are Mud Fishing Roblox scripts safe to use?",
            "a": "No. Third-party Auto Fish, Auto Collect, or Anti-AFK exploit scripts violate Roblox Terms of Service, risk permanent account bans via Hyperion detection, and frequently bundle malicious links or credential stealers disguised as keyless script hubs."
        },
        {
            "q": "Does Mud Fishing really earn cash while you are completely offline?",
            "a": "Yes. Official VoyageFlop specs and live aquarium gameplay confirm every fish placed on your aquarium stands continues generating passive cash per second even when Roblox is closed, making offline play safer and more efficient than running risky AFK scripts."
        },
        {
            "q": "What is the cheapest legal way to auto-collect cash in Mud Fishing?",
            "a": "The official Auto Collect Game Pass costs 99 Robux (verified in the Roblox Game Passes API) and automatically collects cash from every green aquarium pad without walking back to your plot."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_bar = render_action_bar([
        ("/mud-fishing/income-calculator/?preset=early", "Calc 8-Hour Offline Cash", "Exact passive payout math"),
        ("/mud-fishing/game-passes/", "Auto Collect (R$99) Audit", "All 6 live passes ranked"),
        ("/mud-fishing/codes/", "Free 2x Cash Code", "Redeem RELEASE legally"),
        ("/mud-fishing/beginner-guide/", "Swap Weak Stand Fish", "Maximize passive $/s fast"),
    ])

    main_html = f"""<main id="main-content" class="mf-main">
{bc_html}
<div class="mf-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="mf-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Account-Safe Progression Guide</p>
  <p class="mf-lead">Skip ban-risk Mud Fishing scripts—use built-in offline aquarium income, legal R$99 Auto Collect, Faster Fishing &amp; Friend Boost instead.</p>
</div>

<div class="mf-answer-box">
  <span class="mf-answer-label">Scripts vs. Legal AFK Farming</span>
  <p><strong>Do not run third-party Mud Fishing scripts or exploit executors</strong> (high Roblox ban and malware risk; we never host exploit code). <strong>Mud Fishing already earns cash offline</strong>—upgrade your stand fish, redeem free code <code>RELEASE</code>, and pair official <strong>Auto Collect (R$99)</strong> to farm safely on PC, Mobile, and Console.</p>
</div>

{action_bar}

<nav class="mf-toc" aria-label="On this page">
  <a href="#script-risks">Script Risks</a>
  <a href="#legal-methods">5 Legal Methods</a>
  <a href="#offline-vs-afk">20-Min AFK Rule</a>
  <a href="#budget-afk-setups">F2P vs 298 R$</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="script-risks" class="mf-section">
  <h2>Why Third-Party Mud Fishing Scripts Are High Risk</h2>
  <ul>
    <li><strong>Account Ban &amp; Progress Wipe:</strong> Injecting executors (PC or Mobile) to run Auto Fish, Auto Sell, or teleport loops violates Roblox Terms of Service and can permanently lock your account and purchased Robux passes.</li>
    <li><strong>Fake "Keyless" &amp; Link-Shortener Traps:</strong> Many public script videos route players through adware installers, Discord phishing servers, or browser token grabbers.</li>
    <li><strong>Unnecessary for Passive Cash:</strong> Unlike games that stop paying the second you log out, Mud Fishing's aquarium stands keep ticking passive $/s offline—meaning your real bottleneck is stand quality, not leaving an exploit running overnight.</li>
  </ul>
</section>

<section id="legal-methods" class="mf-section">
  <h2>5 Official Legal Auto-Farm &amp; Passive Cash Methods</h2>
  <div class="mf-table-wrap">
    <table class="mf-table">
      <thead>
        <tr>
          <th>Legal Method</th>
          <th>Cost</th>
          <th>What It Automates or Multiplies</th>
          <th>Best Use Case</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>1. Offline Aquarium Stands</strong></td>
          <td class="col-nowrap">Free ($0 / 0 R$)</td>
          <td>Generates passive cash every second even when Roblox is closed.</td>
          <td>Every player—always replace $2/s Common fish with Rare/Epic/Mythical catches before logging out.</td>
        </tr>
        <tr>
          <td><strong>2. Auto Collect Game Pass</strong></td>
          <td class="col-nowrap">99 Robux</td>
          <td>Automatically drains all green Collect pads (verified up to $2.7M+ per pad in late-game aquariums).</td>
          <td>Best single quality-of-life purchase; lets you camp distant zones like Misty Swamp ($20M) without running back.</td>
        </tr>
        <tr>
          <td><strong>3. Faster Fishing + Multi-Fish Basket</strong></td>
          <td class="col-nowrap">149 R$ + Cash</td>
          <td>2x faster bites stacked with baskets pulling up to 16 fish per pour.</td>
          <td>Maximizes hauls during timed <a href="/mud-fishing/mutations-events-fish/#world-events">Golden Spot (5x Luck), Blood Moon, and Aurora</a> windows.</td>
        </tr>
        <tr>
          <td><strong>4. x2 Cash Game Pass + Code RELEASE</strong></td>
          <td class="col-nowrap">199 R$ / Free Code</td>
          <td>Permanent 2x passive cash plus free 30-minute 2x surge from <code>RELEASE</code>.</td>
          <td>Beats VIP (R$299 for 1.5x) by 100 Robux; simulate exact 8-hour gains in our <a href="/mud-fishing/income-calculator/">Calculator</a>.</td>
        </tr>
        <tr>
          <td><strong>5. 5-Player Friend Boost Server</strong></td>
          <td class="col-nowrap">Free (0 R$)</td>
          <td>Adds a live passive percentage bonus shown in the bottom-left HUD under your cash total.</td>
          <td>Play in a 5-player server with Roblox friends—note that official private server pricing is not listed publicly, so check the live Roblox Servers tab before buying one.</td>
        </tr>
      </tbody>
    </table>
  </div>
  <div class="mf-media-grid">
    {figure_frame(
        "/assets/mud-fishing/promo/cola-glow-catch.webp",
        "Official Mud Fishing artwork showing a player pouring soda into mud beside a glowing purple fish tail",
        "Combining high-Luck drinks with multi-fish baskets multiplies legitimate catch speed without risking exploits."
    )}
    {figure_frame(
        "/assets/mud-fishing/frames/golden-spot-multicatch.webp",
        "Live Mud Fishing multi-catch haul inside a Golden Spot beam landing Epic Red Gurnard ($122-$127/s) and Triggerfish ($8/s)",
        "Short active sessions inside Golden Spot luck beams fill your aquarium with high-$/s fish that keep paying offline."
    )}
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="offline-vs-afk" class="mf-section">
  <h2>Offline Aquarium Income vs. Active AFK (20-Minute Idle Rule)</h2>
  <p>Standard Roblox servers automatically disconnect idle players after <strong>20 minutes of inactivity</strong>. Because Mud Fishing aquariums continue accruing cash offline, you do not need risky third-party auto-clickers or Anti-AFK macros just to earn money overnight:</p>
  <ol>
    <li><strong>Before logging off:</strong> Open your <strong>Fish</strong> bag, walk to every aquarium stand, press <strong>E</strong> to swap out any weaker fish, and sell unneeded low-tier duplicates.</li>
    <li><strong>Upgrade Pen Level when affordable:</strong> Extra stand slots scale your offline multiplier permanently (live mid-to-late plots reach Pen Level 6+ with glass tanks).</li>
    <li><strong>Log back in for short high-value bursts:</strong> Collect your accumulated offline cash (or let <strong>Auto Collect</strong> gather from your pads automatically), unlock the next zone gate (<a href="/mud-fishing/drinks-baskets-zones/?cat=Zone#gear-database">$10K Sunset Canyon through $1B Cosmic Abyss</a>), and pour during active weather events.</li>
  </ol>
</section>

<section id="budget-afk-setups" class="mf-section">
  <h2>Recommended Legal AFK &amp; Passive Setups (F2P vs. Low Robux)</h2>
  <div class="mf-cards-2">
    <div class="mf-card">
      <h3>100% Free-to-Play (0 Robux)</h3>
      <p>Claim the free VoyageFlop Group Epic fish, upgrade to <strong>Wicker Basket ($400)</strong> and better drinks, stack <strong>Friend Boost</strong> in a 5-player server, and redeem <code>RELEASE</code> only after your stands pass $300/s—then let offline income fund Frozen Tundra ($50K) and beyond.</p>
    </div>
    <div class="mf-card">
      <h3>Best Legal Auto-Farm Duo (298 Robux)</h3>
      <p>Pair <strong>Auto Collect (R$99) + x2 Cash (R$199)</strong> so your fish earn double cash while Auto Collect gathers pad payouts automatically as you camp high-Luck Golden Spots and weather events on PC, Mobile, or Console. Compare exact unlock timers in our <a href="/mud-fishing/income-calculator/?preset=mid&amp;x2cash=1">Income Calculator</a>.</p>
    </div>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

{faq_html}
{render_related(page["related"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


BUILDERS = {
    "": build_hub,
    "codes": build_codes,
    "beginner-guide": build_beginner,
    "drinks-baskets-zones": build_drinks_zones,
    "mutations-events-fish": build_mutations_fish,
    "game-passes": build_game_passes,
    "income-calculator": build_calculator,
    "update-2-afterlife": build_update2,
    "auto-farm-afk-guide": build_auto_farm,
    "about": build_about,
    "contact": build_contact,
}


def run_self_test() -> None:
    pages = PAGES_DATA["pages"]
    assert len(pages) == 11, f"Expected 11 pages, got {len(pages)}"
    assert len(PAGES_DATA["hub_cards"]) == 8, f"Expected 8 hub cards, got {len(PAGES_DATA['hub_cards'])}"
    live_passes = [p for p in PAGES_DATA["official_gamepasses"] if p["status"] == "For Sale"]
    assert len(live_passes) == 6, f"Expected 6 live passes, got {len(live_passes)}"
    assert sum(p["price"] for p in live_passes) == 1144, "Live passes must sum to 1,144 Robux"

    # 3-tier dual-clock code regression tests (08 F1 / 00 §0.2 #8):
    # 1. Historical replay before RELEASE added (2026-12-29) -> 0 active
    st_hist = resolve_codes_state(CODES_DATA, datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc))
    assert st_hist["active_count"] == 0, f"Historical replay expected 0 active, got {st_hist['active_count']}"

    # 2. Past review_by (2027-01-15) -> needs_review == 1
    st_rev = resolve_codes_state(CODES_DATA, datetime(2027, 1, 15, 12, 0, tzinfo=timezone.utc))
    assert st_rev["active_count"] == 1 and st_rev["needs_review"] == 1, "Review-by flag failed"

    # 3. 0 active codes fallback (live=False)
    zero_data = copy.deepcopy(CODES_DATA)
    zero_data["live"] = False
    st_zero = resolve_codes_state(zero_data, datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc))
    assert st_zero["active_count"] == 0 and "0 active codes" in st_zero["card_desc"], "0-active fallback failed"

    # Build all 9 pages in memory at anchor date
    anchor = parse_iso_utc(CODES_DATA["updated"])
    st_now = resolve_codes_state(CODES_DATA, anchor)
    assert st_now["active_count"] == 1, "Expected 1 active code at anchor date"
    for p in pages:
        assert p["slug"] in BUILDERS, f"Missing builder for {p['slug']}"
        out = BUILDERS[p["slug"]](p, st_now)
        assert "\r\n" not in out, f"CRLF in generated {p['slug']}"
        assert "{u2_" not in out and "{u3_" not in out, f"Unresolved u2/u3 placeholder in {p['slug']}"
        assert len(out) > 2500, f"Unexpectedly short HTML for {p['slug']}"

    # Single-source Update 2 & Update 3 schedule derivation test (B02 SSOT):
    alt_u2 = derive_u2_context({
        "title": "TEST PATCH [ U9 ]",
        "window_utc": "2027-02-14T18:30:00Z",
        "window_end_utc": "2027-02-14T19:30:00Z",
        "api_updated": "2027-02-13T09:15:00Z",
        "promised_new_codes": 5,
        "announced_changes_count": 12,
    })
    alt_u3 = derive_u2_context({
        "title": "UPDATE 10",
        "window_utc": "2027-02-21T17:00:00Z",
        "window_end_utc": "2027-02-21T18:00:00Z",
        "api_updated": "2027-02-14",
        "promised_new_codes": 0,
    })
    assert alt_u2["window_short"] == "Feb 14, 18:30 UTC", alt_u2
    assert alt_u2["window_long"] == "February 14, 2027 at 18:30 UTC", alt_u2
    assert alt_u2["start_hm"] == "18:30" and alt_u2["api_updated_hm"] == "09:15 UTC", alt_u2
    assert alt_u2["changes_count"] == 12, alt_u2
    assert "1:30 PM EST / 6:30 PM GMT" in alt_u2["window_label"], alt_u2
    assert "18:30-19:30 UTC" in alt_u2["window_range"], alt_u2
    assert alt_u3["date_short"] == "Feb 21" and "17:00-18:00 UTC" in alt_u3["window_range"], alt_u3
    alt_pages = interpolate_u2(json.loads(PAGES_PATH.read_text(encoding="utf-8")), alt_u2, alt_u3)
    assert "Feb 14, 18:30 UTC" in alt_pages["patch_label"]
    assert "5 Announced Codes" in alt_pages["latest_updates"][0]["title"]
    assert "12 announced Afterlife changes" in alt_pages["hub_cards"][6]["desc"]
    assert "UPDATE 10" in alt_pages["latest_updates"][0]["title"]
    assert "TEST PATCH [ U9 ]" in alt_pages["hub_faqs"][0]["a"]
    assert "February 14, 2027 at 18:30 UTC" in alt_pages["hub_faqs"][0]["a"]

    # Piecewise calculator boundary assertions (B01 & A02 + 5th verified gate Misty Swamp $20M):
    s_early = compute_calc_snapshot(320, 4200, 0, True, False, False, "candy-valley")
    assert s_early["per_30m"] == "$1,152,000", s_early
    assert s_early["per_hour"] == "$1,728,000", f"1h piecewise mismatch: {s_early['per_hour']}"
    assert s_early["per_8h"] == "$9,216,000", s_early
    assert s_early["target_eta"] == "5d 9h 42m 17s (Candy Valley)", f"Candy Valley ETA mismatch: {s_early['target_eta']}"
    assert len(s_early["zone_rows"]) == 5, "Expected 5 verified zone gates in calculator"
    s_swamp = compute_calc_snapshot(5000, 25000, 10, True, True, False, "misty-swamp")
    assert "Misty Swamp" in s_swamp["target_eta"], s_swamp
    # Exact 30-minute boundary (1,800s): 100/s * 2 * 1800 = 360,000 -> exactly 30m 0s
    assert calc_piecewise_eta(360_000, 10_000, 100, 20_000, 100, True) == 1800
    # Just over 30-minute boundary (+100 cash -> +1s at permanent 100/s -> 1801s)
    assert calc_piecewise_eta(360_100, 10_000, 100, 20_000, 100, True) == 1801
    # >10y cap label check
    assert fmt_duration_int(315_360_001) == ">10y (3,650d+)"

    print("build_mud_fishing.py --self-test PASS (11 pages, 8 hub cards, 5 verified zones, 1,144 R$ pass math, 3-tier dual-clock codes, U2+U3 SSOT, piecewise B01 math, LF verified)")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return

    if "--as-of-updated" in sys.argv:
        as_of = parse_iso_utc(CODES_DATA["updated"])
    else:
        as_of = datetime.now(timezone.utc)

    codes_state = resolve_codes_state(CODES_DATA, as_of)
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_path = ROOT / (f"mud-fishing/{slug}/index.html" if slug else "mud-fishing/index.html")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        html = BUILDERS[slug](page, codes_state)
        out_path.write_bytes(html.encode("utf-8"))
        print(f"BUILT {out_path.relative_to(ROOT).as_posix()} ({len(html)} bytes)")


if __name__ == "__main__":
    main()
