"""Build the Build A School GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/build-a-school-pages.json"
CODES_PATH = ROOT / "data/build-a-school-codes.json"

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
    live = bool(codes_data.get("live", False))

    active: list[dict] = []
    expired_from_live: list[dict] = []
    needs_review_count = 0

    if live:
        for item in codes_data.get("codes", []):
            added_raw = str(item.get("added", "")).strip()
            added_utc_date = ""
            if added_raw:
                added_dt = parse_iso_utc(added_raw)
                added_utc_date = added_dt.date().isoformat()
                if has_time_component(added_raw):
                    if added_dt > as_of_utc:
                        continue
                else:
                    if added_dt.date() > as_of_date:
                        continue
            exp_raw = item.get("expires_at")
            if exp_raw:
                exp_dt = parse_iso_utc(str(exp_raw))
                if exp_dt <= as_of_utc:
                    # Normalize archived expiration date to UTC calendar day (B06)
                    expired_from_live.append({
                        "code": item["code"],
                        "reward": item["reward"],
                        "added": added_utc_date,
                        "expired_on": exp_dt.date().isoformat(),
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
            if added_utc_date:
                entry["added"] = added_utc_date
            entry["past_review"] = past_review
            active.append(entry)

    expired_hist: list[dict] = []
    if live:
        for item in codes_data.get("expired_codes", []):
            added_raw = str(item.get("added", "")).strip()
            exp_on = str(item.get("expired_on", "")).strip()
            added_d = parse_iso_utc(added_raw).date() if added_raw else None
            exp_d = parse_iso_utc(exp_on).date() if exp_on else None
            if added_d and added_d > as_of_date:
                continue
            if exp_d and as_of_date < exp_d:
                entry = {
                    "code": item["code"],
                    "reward": item["reward"],
                    "added": added_d.isoformat() if added_d else "",
                    "status_note": f"Listed by the developer on {fmt_long_date(added_d)}" if added_d else "Listed by the developer",
                    "past_review": False,
                }
                active.append(entry)
                continue
            arch = dict(item)
            if added_d:
                arch["added"] = added_d.isoformat()
            if exp_d:
                arch["expired_on"] = exp_d.isoformat()
            expired_hist.append(arch)

    top_review_raw = codes_data.get("review_by")
    top_past_review = False
    if top_review_raw:
        if as_of_date > parse_iso_utc(str(top_review_raw)).date():
            top_past_review = True

    all_expired = expired_from_live + expired_hist
    is_replay = as_of_date != updated_date
    status_date = as_of_date if is_replay else updated_date

    return {
        "live": live,
        "active": active,
        "expired": all_expired,
        "active_code_count": len(active),
        "expired_code_count": len(all_expired),
        "needs_review_count": needs_review_count,
        "top_past_review": top_past_review,
        "is_replay": is_replay,
        "updated_iso": codes_data["updated"],
        "updated_long": fmt_long_date(updated_date),
        "status_date_iso": status_date.isoformat(),
        "status_date_long": fmt_long_date(status_date),
        "month_year": fmt_month_year(status_date),
    }


def compute_stats(pages_data: dict, codes_data: dict, as_of_dt: datetime) -> dict:
    cs = resolve_codes_state(codes_data, as_of_dt)
    passes = pages_data["game_passes"]
    total_robux = sum(int(p["price"]) for p in passes)
    cheapest = min(passes, key=lambda p: int(p["price"]))
    priciest = max(passes, key=lambda p: int(p["price"]))

    # Three-state copy derivation (00 §0.2 #8 — zero conflict words across all 6 pages)
    if not cs["live"]:
        codes_card_title = "Codes Status & Tycoon Mix-Up Fix"
        codes_card_desc = "No public Build A School promo codes are listed yet—check status and avoid unrelated Build a School Tycoon codes."
        codes_card_badge = "Status Check"
        codes_meta_short = "public codes status (no official promo codes listed yet)"
        codes_page_meta = f"Build A School Roblox codes status ({cs['month_year']}): no public promo codes listed yet by Roleplay School Simulation, plus why Build a School Tycoon codes fail."
        codes_update_note = "Verified no public promo codes listed yet for Place 99847975705743, plus entity chart separating old 2025 Tycoon codes."
        codes_short_badge = "Codes: None listed yet"
    elif cs["active_code_count"] == 0:
        codes_card_title = "Build A School Codes Tracker (0 Active)"
        codes_card_desc = (
            "0 active codes listed right now—check expired code archive, official channels, and old Tycoon disambiguation."
            if cs["expired_code_count"] > 0
            else "0 active codes listed right now—check official Roblox update channels and old Tycoon disambiguation."
        )
        codes_card_badge = "0 Active"
        codes_meta_short = "0 active Roblox codes listed right now"
        codes_page_meta = f"Build A School Roblox codes ({cs['month_year']}): 0 active codes listed right now. Check status, official drop channels, and Tycoon disambiguation."
        codes_update_note = "0 active developer-listed codes right now; official drop checks updated."
        codes_short_badge = "Codes: 0 active"
    else:
        n = cs["active_code_count"]
        noun = "code" if n == 1 else "codes"
        codes_card_title = f"Active Build A School Codes ({n} Live)"
        codes_card_desc = f"Copy {n} developer-listed {noun} for Build A School, check reward values, and avoid expired or wrong-game codes."
        codes_card_badge = f"{n} Active"
        codes_meta_short = f"{n} active developer-listed Roblox {noun}"
        codes_page_meta = f"Build A School Roblox codes ({cs['month_year']}): {n} active developer-listed {noun}, exact rewards, redemption steps, and expired list."
        codes_update_note = f"{n} active developer-listed {noun} available with one-click copy."
        codes_short_badge = f"Codes: {n} active"

    income_math = {}
    for p in passes:
        pct = int(p.get("income_bonus_pct", 0))
        price = int(p["price"])
        if pct > 0 and price > 0:
            scaled = (pct * 20000 + price) // (2 * price)
            income_math[p["slug"]] = f"+{scaled // 100}.{scaled % 100:02d}%"
        else:
            income_math[p["slug"]] = "Utility (0%)"

    return {
        **cs,
        "pass_count": len(passes),
        "total_robux": total_robux,
        "total_robux_fmt": f"R${total_robux:,}",
        "cheapest_pass_name": cheapest["name"],
        "cheapest_pass_price": f"R${cheapest['price']:,}",
        "most_expensive_name": priciest["name"],
        "most_expensive_price": f"R${priciest['price']:,}",
        "theme_count": len(pages_data["school_themes"]),
        "codes_card_title": codes_card_title,
        "codes_card_desc": codes_card_desc,
        "codes_card_badge": codes_card_badge,
        "codes_meta_short": codes_meta_short,
        "codes_page_meta": codes_page_meta,
        "codes_update_note": codes_update_note,
        "codes_short_badge": codes_short_badge,
        "income_math": income_math,
    }


def fmt(template: str, st: dict) -> str:
    return template.format(**st)


def pass_data_attrs(p: dict) -> str:
    is_ctrl = "1" if p.get("category") == "Classroom Control" else "0"
    return (
        f' data-price="{int(p["price"])}"'
        f' data-bonus-pct="{int(p.get("income_bonus_pct", 0))}"'
        f' data-mult-num="{int(p.get("mult_num", 1))}"'
        f' data-mult-den="{int(p.get("mult_den", 1))}"'
        f' data-control="{is_ctrl}"'
    )


def render_ad_slot(slot_id: str) -> str:
    return f'<div class="bas-ad-slot"><div id="{esc(slot_id)}"></div></div>'


def render_faq(faqs: list[tuple[str, str]]) -> tuple[str, dict]:
    items = []
    entities = []
    for q, a in faqs:
        items.append(
            '<details class="bas-faq-item">\n'
            f'  <summary>{esc(q)}</summary>\n'
            f'  <p>{esc(a)}</p>\n'
            '</details>'
        )
        entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    faq_html = (
        '<section id="faq" class="bas-section">\n'
        '  <h2>Frequently Asked Questions</h2>\n'
        f'  <div class="bas-faq-list">\n    {"".join(items)}\n  </div>\n'
        '</section>'
    )
    schema = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": entities,
    }
    return faq_html, schema


def render_breadcrumb(page: dict, pages_data: dict) -> tuple[str, dict]:
    hub_url = pages_data["hub_url"]
    if page["slug"] == "":
        return "", {}
    crumb_html = (
        '<nav class="bas-crumb" aria-label="Breadcrumb">'
        f'<a href="{esc(hub_url)}">Build A School</a>'
        '<span aria-hidden="true">/</span>'
        f'<span aria-current="page">{esc(page["crumb"])}</span>'
        '</nav>'
    )
    schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Build A School", "item": SITE + hub_url},
            {"@type": "ListItem", "position": 2, "name": page["crumb"], "item": SITE + page["url"]},
        ],
    }
    return crumb_html, schema


def render_related(current_slug: str, pages_data: dict, st: dict) -> str:
    by_slug = {p["slug"]: p for p in pages_data["pages"]}
    page = by_slug[current_slug]
    rel_slugs = page.get("related", [])
    if not rel_slugs:
        return ""
    cards = []
    for rslug in rel_slugs:
        rp = by_slug[rslug]
        cards.append(
            f'<a class="bas-related-card" href="{esc(rp["url"])}">'
            f'<strong>{esc(fmt(rp["h1"], st))}</strong>'
            f'<span>{esc(fmt(rp["description"], st))}</span>'
            '</a>'
        )
    return (
        '<section class="bas-section" aria-label="Related guides">\n'
        '  <h2>Next Build A School Guides</h2>\n'
        f'  <div class="bas-related-grid">{"".join(cards)}</div>\n'
        '</section>'
    )


def render_footer(pages_data: dict, st: dict) -> str:
    ft = pages_data["footer"]
    col_blocks = []
    for col in ft["columns"]:
        links_html = "".join(
            f'<li><a href="{esc(lnk["url"])}">{esc(fmt(lnk["label"], st))}</a></li>'
            for lnk in col["links"]
        )
        col_blocks.append(
            '<div class="footer-col">\n'
            f'  <h2>{esc(col["heading"])}</h2>\n'
            f'  <ul>{links_html}</ul>\n'
            '</div>'
        )

    updates_links = "".join(
        f'<li><a href="{esc(u["url"])}">{esc(fmt(u["title"], st))}</a></li>'
        for u in pages_data["latest_updates"][:3]
    )
    col_blocks.append(
        '<div class="footer-col">\n'
        '  <h2>Latest Updates</h2>\n'
        f'  <ul>{updates_links}</ul>\n'
        '</div>'
    )

    official_links = "".join(
        f'<li><a href="{esc(o["url"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in ft["official"]
    )
    col_blocks.append(
        '<div class="footer-col">\n'
        '  <h2>Official Links</h2>\n'
        f'  <ul>{official_links}</ul>\n'
        '</div>'
    )

    info_links = "".join(
        f'<a href="{esc(i["url"])}">{esc(i["label"])}</a>'
        for i in ft["info"]
    )

    return (
        '<footer class="site-footer">\n'
        '  <div class="footer-inner">\n'
        '    <div class="footer-grid">\n'
        '      <div class="footer-brand">\n'
        f'        <strong>{esc(pages_data["game"])} Guide</strong>\n'
        f'        <p>{esc(ft["tagline"])}</p>\n'
        f'        <p>{esc(ft["disclaimer"])}</p>\n'
        f'        <span class="footer-version">{esc(pages_data["version_label"])} &middot; {esc(st["status_date_iso"])}</span>\n'
        '      </div>\n'
        f'      {"".join(col_blocks)}\n'
        '    </div>\n'
        '    <div class="footer-info">\n'
        f'      <div class="footer-info-links">{info_links}</div>\n'
        '      <span>Heartopia.Life &middot; Unofficial Fan Guide</span>\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="footer-consent">\n'
        '    <span data-ccpa-link="1"></span>\n'
        '    <span id="gdpr-consent-box" style="display:none;"> &nbsp;|&nbsp; <a href="#" onclick="if(window.__cmp) window.__cmp(\'showModal\'); return false;">Update Privacy Preferences</a></span>\n'
        '  </div>\n'
        '</footer>'
    )


def render_shell(
    page: dict,
    main_html: str,
    pages_data: dict,
    st: dict,
    *,
    og_image: str,
    schemas: list[dict],
) -> str:
    is_hub = page["slug"] == ""
    is_plain = bool(page.get("plain"))
    title = fmt(page["title"], st)
    desc = fmt(page["description"], st)
    canon = SITE + page["url"]

    theme_css = f"/assets/build-a-school/theme.css?v={asset_ver('/assets/build-a-school/theme.css')}"
    hub_css = f"/assets/build-a-school/hub.css?v={asset_ver('/assets/build-a-school/hub.css')}"
    app_js = f"/assets/build-a-school/app.js?v={asset_ver('/assets/build-a-school/app.js')}"

    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_classes = ["build-a-school-theme", "build-a-school-hub" if is_hub else "build-a-school-guide"]
    if not is_hub:
        body_classes.append("guide-layout")

    nav_links = []
    for item in pages_data["nav"]:
        cur = ' aria-current="page"' if item["slug"] == page["slug"] else ""
        nav_links.append(f'<a href="{esc(item["url"])}"{cur}>{esc(item["label"])}</a>')

    schema_tags = "\n".join(
        f'<script type="application/ld+json">{json_ld_dump(s)}</script>'
        for s in schemas
        if s
    )

    extra_css = f'\n<link rel="stylesheet" href="{esc(hub_css)}">' if is_hub else ""
    ad_units_block = "" if is_plain else f"\n{AD_UNITS}"
    brand_img = img_tag("/assets/build-a-school/icons/school-badge.webp", "", loading="eager", cls="bas-brand-icon")

    html = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f"<title>{esc(title)}</title>\n"
        f'<meta name="description" content="{esc(desc)}">\n'
        f'<link rel="canonical" href="{esc(canon)}">\n'
        '<link rel="icon" href="/favicon.ico" sizes="any">\n'
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
        '<meta property="og:type" content="website">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(desc)}">\n'
        f'<meta property="og:url" content="{esc(canon)}">\n'
        f'<meta property="og:image" content="{esc(SITE + og_image)}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<link rel="stylesheet" href="/assets/guide-article-layout.css">\n'
        f'<link rel="stylesheet" href="{esc(theme_css)}">{extra_css}\n'
        f"{head_scripts}\n"
        f"{schema_tags}\n"
        "</head>\n"
        f'<body class="{esc(" ".join(body_classes))}" data-format="{esc(page["format"])}">\n'
        '<a class="bas-skip-link" href="#main-content">Skip to main content</a>\n'
        '<header class="bas-header">\n'
        '  <div class="bas-header-inner">\n'
        f'    <a class="bas-brand" href="{esc(pages_data["hub_url"])}">'
        f'{brand_img}'
        '<span class="bas-brand-text">'
        f'<span class="bas-brand-title">{esc(pages_data["game"])}</span>'
        f'<span class="bas-brand-sub">{esc(pages_data["subtitle"])}</span>'
        '</span></a>\n'
        '    <button id="bas-menu-btn" class="bas-menu-btn" type="button" aria-expanded="false" aria-controls="bas-nav">Menu</button>\n'
        f'    <nav id="bas-nav" class="bas-nav" aria-label="Build A School navigation">{"".join(nav_links)}</nav>\n'
        '  </div>\n'
        '</header>\n'
        f'<main id="main-content">\n{main_html}\n</main>\n'
        f'{render_footer(pages_data, st)}\n'
        f'<script defer src="{esc(app_js)}"></script>{ad_units_block}\n'
        "</body>\n"
        "</html>\n"
    )
    lines = [line.rstrip() for line in html.replace("\r\n", "\n").split("\n")]
    return "\n".join(lines).rstrip("\n") + "\n"


# ==================== PAGE 1: F9 HUB (/build-a-school/) ====================
def build_hub(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    passes = pages_data["game_passes"]
    stats = pages_data["snapshot_stats"]

    wb_items = []
    for p in passes:
        checked = " checked" if p["slug"] == "2x-money" else ""
        wb_items.append(
            '<label class="bas-wb-item">'
            f'<input type="checkbox" data-wb-pass="{esc(p["slug"])}"{pass_data_attrs(p)}{checked}>'
            '<span class="bas-wb-item-text">'
            f'<strong>{esc(p["name"])}</strong>'
            f'<span>R${p["price"]:,} &middot; {esc(p["tier"])}-Tier</span>'
            '</span>'
            '</label>'
        )

    active_icons = {p["icon"] for p in passes}
    fallback_icon = "/assets/build-a-school/icons/school-badge.webp"
    entry_cards = []
    for card in pages_data["hub_cards"]:
        feat = " is-featured" if card.get("featured") else ""
        ic_path = card["icon"]
        if "/icons/pass-" in ic_path and ic_path not in active_icons:
            ic_path = fallback_icon
        ic = img_tag(ic_path, "", loading="eager" if card.get("featured") else "lazy", cls="bas-entry-icon")
        entry_cards.append(
            f'<a class="bas-entry-card{feat}" href="{esc(card["url"])}">'
            f'{ic}'
            '<div class="bas-entry-body">'
            '<div class="bas-entry-top">'
            f'<span class="bas-entry-badge">{esc(fmt(card["badge"], st))}</span>'
            '</div>'
            f'<strong>{esc(fmt(card["title"], st))}</strong>'
            f'<p>{esc(fmt(card["desc"], st))}</p>'
            '</div>'
            '</a>'
        )

    theme_steps = []
    for th in pages_data["school_themes"]:
        theme_steps.append(
            '<div class="bas-theme-step">'
            f'<small>{esc(th["stage"])}</small>'
            f'<strong>{esc(th["name"])}</strong>'
            f'<p>{esc(th["focus"])}</p>'
            '</div>'
        )

    update_rows = []
    for u in pages_data["latest_updates"]:
        update_rows.append(
            '<li>'
            f'<span class="bas-update-date">{esc(u["date"])}</span>'
            f'<div><a href="{esc(u["url"])}"><strong>{esc(fmt(u["title"], st))}</strong></a> &mdash; {esc(fmt(u["note"], st))}</div>'
            '</li>'
        )

    if not st["live"]:
        faq_codes_a = (
            f"No public promo codes were listed on the Build A School Roblox page or Roleplay School Simulation group as of {st['status_date_long']}. "
            "Community-recorded codes like Astronaut or BuggedOut belong to Split Second Studios' separate 2025 game Build a School Tycoon (Place 94327763702131) and do not apply to Place 99847975705743."
        )
    elif st["active_code_count"] == 0:
        faq_codes_a = (
            f"There are 0 active developer-listed Build A School codes as of {st['status_date_long']}. "
            "Do not use codes from Split Second Studios' Build a School Tycoon, which is a separate Roblox experience."
        )
    else:
        names = ", ".join(c["code"] for c in st["active"])
        faq_codes_a = (
            f"There are {st['active_code_count']} active developer-listed Build A School codes as of {st['status_date_long']}: {names}. "
            "Copy each code directly from our Codes page and ignore codes from unrelated Build a School Tycoon games."
        )

    faqs = [
        ("Are there any working Build A School codes on Roblox right now?", faq_codes_a),
        (
            "Which Build A School game pass should I buy first?",
            f"Buy 2x Money (R$199) first. It doubles all school cash forever (+50.25% bonus per 100 Robux), giving 7.5x more income per Robux than VIP Principal (+20% for R$299). Combined, all {st['pass_count']} official passes total {st['total_robux_fmt']}.",
        ),
        (
            "Should I buy Head Teacher or Megaphone for noisy classrooms?",
            "Pick one rather than both early on. Megaphone (R$149) lets active principals shout at every noisy classroom at once, while Head Teacher (R$249) puts all teachers at top level so they calm classes fastest automatically.",
        ),
        (
            "Which themed schools are listed in Build A School?",
            "The official Roblox description confirms Sports, Anime, Royal, and Sci-Fi schools (plus additional themes noted as 'and more'), without stating a fixed unlock order or public cash threshold.",
        ),
        (
            "How is Build A School different from Build a School Tycoon?",
            "Build A School (Place ID 99847975705743, created December 2026 by Roleplay School Simulation) puts you in the Principal role disciplining naughty kids, hiring teachers, and unlocking themed schools. Build a School Tycoon (Place ID 94327763702131) is an older Split Second Studios experience with separate codes.",
        ),
        (
            "Does Build A School support private servers or more than 6 players per server?",
            "Official Roblox metadata lists a maximum of 6 players per public server (maxPlayers: 6) with VIP private servers currently disabled (createVipServersAllowed: false) as of December 29, 2026.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    web_app_schema = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Build A School Game Pass Value Workbench",
        "url": SITE + "/build-a-school/",
        "applicationCategory": "GameApplication",
        "operatingSystem": "Any",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

    hero_img = img_tag(
        "/assets/build-a-school/promo/hero-campus.webp",
        "Official Build A School overhead campus artwork showing classrooms, water slide, basketball court, and themed build icons",
        loading="eager",
    )

    main_html = (
        '<section class="bas-hero">\n'
        '  <div class="bas-hero-inner">\n'
        '    <div class="bas-hero-copy">\n'
        '      <span class="bas-hero-kicker">Unofficial Roblox Guide &middot; Place 99847975705743</span>\n'
        f'      <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        '      <div class="bas-hero-status">\n'
        '        <span>Roblox (Free)</span>\n'
        f'        <span>{esc(pages_data["creator"])}</span>\n'
        f'        <span>{esc(st["codes_short_badge"])}</span>\n'
        f'        <span>Updated {esc(st["status_date_iso"])}</span>\n'
        '      </div>\n'
        f'      <p class="bas-hero-desc">Principal handbook for <strong>Build A School</strong> on Roblox: check public code status without falling for unrelated Tycoon code lists, compare all {st["pass_count"]} official Game Passes ({st["total_robux_fmt"]} total), and review Sports, Anime, Royal, and Sci-Fi school themes.</p>\n'
        '      <div class="bas-hero-actions">\n'
        '        <a class="bas-btn bas-btn-primary" href="/build-a-school/game-passes/">Open Pass Planner</a>\n'
        '        <a class="bas-btn bas-btn-dark-outline" href="/build-a-school/codes/">Check Codes Status</a>\n'
        '      </div>\n'
        f'      <figure class="bas-hero-photo">{hero_img}</figure>\n'
        '    </div>\n'
        '    <div id="bas-hub-workbench" class="bas-hero-workbench" role="region" aria-label="Quick Game Pass Value Workbench">\n'
        '      <div class="bas-wb-head">\n'
        f'        <h2>Quick Pass Value Checker ({st["pass_count"]} Passes)</h2>\n'
        f'        <span class="bas-wb-tag">{esc(st["total_robux_fmt"])} Full Store</span>\n'
        '      </div>\n'
        '      <p class="bas-wb-sub">Toggle official passes below to preview Robux cost, illustrative multiplier hypotheses (actual stacking unconfirmed), and overlap warnings.</p>\n'
        f'      <div class="bas-wb-list">{"".join(wb_items)}</div>\n'
        '      <div class="bas-wb-metrics">\n'
        '        <div class="bas-wb-metric"><span>Selected Robux</span><strong id="bas-wb-cost">R$199</strong></div>\n'
        '        <div class="bas-wb-metric"><span>Modeled Multiplier</span><strong id="bas-wb-mult">2.00x</strong></div>\n'
        '      </div>\n'
        '      <div id="bas-wb-note" class="bas-wb-note" role="status" aria-live="polite" hidden></div>\n'
        '      <div class="bas-wb-foot">\n'
        '        <span>Official Roblox Store pricing</span>\n'
        '        <a href="/build-a-school/game-passes/#pass-planner">Full budget calculator &rarr;</a>\n'
        '      </div>\n'
        '    </div>\n'
        '  </div>\n'
        '</section>\n'
        '<div class="bas-hub-main">\n'
        '  <div class="bas-hub-heading">\n'
        '    <h2>Start Your Principal Run</h2>\n'
        '    <span>All live guides &amp; tools in this hub</span>\n'
        '  </div>\n'
        f'  <div class="bas-entries-grid" data-hub-entries>{"".join(entry_cards)}</div>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section class="bas-section">\n'
        '    <h2>Official Listed School Themes</h2>\n'
        '    <p>Build A School expands beyond a single starter campus. The official Roblox experience description lists four named themes (plus future additions) without publishing a fixed unlock order or cash threshold:</p>\n'
        f'    <div class="bas-themes-track">{"".join(theme_steps)}</div>\n'
        '    <p style="margin-top:14px">See the opening playbook in the <a href="/build-a-school/beginner-guide/">Beginner Principal Guide</a>.</p>\n'
        '  </section>\n'
        '  <section class="bas-section">\n'
        '    <h2>Latest Build A School Updates</h2>\n'
        f'    <ul class="bas-updates-list">{"".join(update_rows)}</ul>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section class="bas-section">\n'
        '    <h2>Official Roblox Experience Snapshot</h2>\n'
        f'    <p>Verified against the archived Roblox API snapshot for Universe <code>{pages_data["universe_id"]}</code> (Place ID <code>{pages_data["place_id"]}</code>) captured at {esc(pages_data["snapshot_utc"])}: <strong>{stats["playing"]:,}</strong> concurrent players in 6-player servers, <strong>{stats["visits"]:,}</strong> total visits, <strong>{stats["favorites"]:,}</strong> favorites, and <strong>{stats["welcome_badge_24h"]:,}</strong> welcome badge awards in the past 24 hours ({stats["welcome_badge_total"]:,} total awards).</p>\n'
        f'    <p>Launch the game directly on the official <a href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Build A School Roblox page</a> or follow <a href="{esc(pages_data["group_url"])}" rel="noopener noreferrer" target="_blank">Roleplay School Simulation</a> for future update drops.</p>\n'
        '  </section>\n'
        f'  {faq_html}\n'
        '</div>'
    )

    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/build-a-school/promo/hero-campus.webp",
        schemas=[web_app_schema, faq_schema],
    )


# ==================== PAGE 2: F1 CODES (/build-a-school/codes/) ====================
def build_codes(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, pages_data)

    if not st["live"]:
        status_banner = (
            '<div class="bas-status-box">'
            f'<strong>No public promo codes listed yet ({esc(st["status_date_long"])}).</strong> '
            'No promo codes appear in the public Build A School Roblox description or the Roleplay School Simulation group page. '
            'If you tried entering <code>Astronaut</code> or <code>BuggedOut</code>, those are community-recorded codes for a separate game called <em>Build a School Tycoon</em>.'
            '</div>'
        )
        if st["top_past_review"]:
            status_banner += (
                '<div class="bas-danger-box">'
                f'<strong>Recheck due:</strong> Last manual check was {esc(st["updated_long"])}. Verify the official Roblox experience description for newly added milestone codes.'
                '</div>'
            )
        first_table = (
            f'<p class="bas-status-line">Public code status: None listed yet &middot; Checked {esc(st["status_date_long"])}</p>\n'
            '<div class="bas-table-wrap">\n'
            '  <table class="bas-table">\n'
            '    <thead><tr><th>Roblox Experience</th><th>Creator / Place ID</th><th>Code Status</th><th>Common Codes Seen Online</th></tr></thead>\n'
            '    <tbody>\n'
            + "".join(
                f'<tr><td><strong>{esc(row["game"])}</strong></td>'
                f'<td>{esc(row["creator"])}<br><code>{esc(row["place_id"])}</code></td>'
                f'<td>{esc(row["codes_status"])}</td>'
                f'<td>{esc(row["example_codes"])}</td></tr>'
                for row in codes_data["wrong_game_comparison"]
            )
            + '    </tbody>\n'
            '  </table>\n'
            '</div>'
        )
        redeem_section = (
            '  <section id="how-codes-work" class="bas-section">\n'
            '    <h2>How We Track Future Build A School Code Drops</h2>\n'
            '    <p>As of the December 28, 2026 client update, the public Roblox description encourages Likes and Favorites for updates and lists no promo codes. We monitor the official experience metadata for description changes; once Roleplay School Simulation publishes verified codes, we update this page with a one-click copy table and verified redemption steps.</p>\n'
            '    <ol>\n'
            '      <li>Confirm you joined <strong>Build A School</strong> by <strong>Roleplay School Simulation</strong> (Place ID <code>99847975705743</code>).</li>\n'
            '      <li>Check the official <a href="' + esc(pages_data["roblox_url"]) + '" rel="noopener noreferrer" target="_blank">Build A School Roblox page</a> description after updates for milestone announcements.</li>\n'
            '      <li>Bookmark this tracker and revisit after major campus updates.</li>\n'
            '    </ol>\n'
            '  </section>\n'
        )
        faq_list = [
            (
                "Does Build A School have any public promo codes right now?",
                f"No public promo codes were listed on the Build A School Roblox page or Roleplay School Simulation group as of {st['status_date_long']} (Place ID 99847975705743).",
            ),
            (
                "Why do Astronaut, BuggedOut, Members500K, and TownTycoon not work?",
                "Those four community-recorded codes belong to Build a School Tycoon by Split Second Studios (Place ID 94327763702131), a separate Roblox experience. They do not apply to Roleplay School Simulation's Build A School.",
            ),
            (
                "Where will new Build A School codes likely appear first?",
                "Roblox creators typically post milestone codes directly in the official Roblox game description or their linked community group (Roleplay School Simulation, Group ID 1106108993).",
            ),
            (
                "What is the fastest free way to earn cash without codes?",
                "Step on coin pads immediately, keep hiring and upgrading teachers so classes stay calm, and actively discipline naughty students while praising good ones to keep passive cash per second climbing.",
            ),
        ]
    elif st["active_code_count"] == 0:
        has_exp = st["expired_code_count"] > 0
        if has_exp:
            status_banner = (
                '<div class="bas-status-box">'
                f'<strong>0 active codes listed right now ({esc(st["status_date_long"])}).</strong> '
                'All previously listed developer codes have expired. Check the expired archive below and verify you are playing Place ID <code>99847975705743</code>.'
                '</div>'
            )
            exp_rows = "".join(
                f'<tr><td><code>{esc(c["code"])}</code></td><td>{esc(c["reward"])}</td><td>{esc(c.get("expired_on", "Expired"))}</td></tr>'
                for c in st["expired"]
            )
            first_table = (
                f'<p class="bas-status-line">0 active codes listed right now &middot; Updated {esc(st["status_date_long"])}</p>\n'
                '<div class="bas-table-wrap">\n'
                '  <table class="bas-table">\n'
                '    <thead><tr><th>Expired Code</th><th>Former Reward</th><th>Expired (UTC)</th></tr></thead>\n'
                f'    <tbody>{exp_rows}</tbody>\n'
                '  </table>\n'
                '</div>'
            )
        else:
            status_banner = (
                '<div class="bas-status-box">'
                f'<strong>0 active codes listed right now ({esc(st["status_date_long"])}).</strong> '
                'No developer codes have been archived yet. Verify you are playing Place ID <code>99847975705743</code> and check official drop channels below.'
                '</div>'
            )
            first_table = (
                f'<p class="bas-status-line">0 active codes listed right now &middot; Updated {esc(st["status_date_long"])}</p>\n'
                '<div class="bas-table-wrap">\n'
                '  <table class="bas-table">\n'
                '    <thead><tr><th>Roblox Experience</th><th>Creator / Place ID</th><th>Code Status</th><th>Notes</th></tr></thead>\n'
                '    <tbody>'
                + "".join(
                    f'<tr><td><strong>{esc(row["game"])}</strong></td>'
                    f'<td>{esc(row["creator"])}<br><code>{esc(row["place_id"])}</code></td>'
                    f'<td>{esc(row["codes_status"])}</td>'
                    f'<td>{esc(row["notes"])}</td></tr>'
                    for row in codes_data["wrong_game_comparison"]
                )
                + '</tbody>\n'
                '  </table>\n'
                '</div>'
            )
        redeem_section = (
            '  <section id="how-codes-work" class="bas-section">\n'
            '    <h2>How to Prepare for the Next Code Drop</h2>\n'
            '    <ol>\n'
            '      <li>Launch <strong>Build A School</strong> by Roleplay School Simulation (Place ID <code>99847975705743</code>).</li>\n'
            '      <li>Check the official <a href="' + esc(pages_data["roblox_url"]) + '" rel="noopener noreferrer" target="_blank">Build A School Roblox page</a> after major updates for fresh codes.</li>\n'
            '      <li>Enter codes exactly as capitalized once new drops go live.</li>\n'
            '    </ol>\n'
            '  </section>\n'
        )
        faq_list = [
            (
                "Are there any active Build A School codes right now?",
                f"There are 0 active codes listed right now as of {st['status_date_long']}. New drops appear in the official Roblox description during milestones.",
            ),
            (
                "Why do Astronaut and BuggedOut fail in Build A School?",
                "Those community-recorded codes are for Split Second Studios' Build a School Tycoon (Place ID 94327763702131), not Roleplay School Simulation's Build A School (99847975705743).",
            ),
            (
                "How can I earn money fast while waiting for codes?",
                "Reinvest coins into classrooms and teachers early, praise well-behaved students, and stop naughty kids quickly so cash per second scales smoothly.",
            ),
        ]
    else:
        n = st["active_code_count"]
        noun = "code" if n == 1 else "codes"
        status_banner = (
            '<div class="bas-status-box">'
            f'<strong>{n} active developer-listed {noun} ({esc(st["status_date_long"])}).</strong> '
            'Copy each code exactly as shown—Roblox codes are case-sensitive.'
            '</div>'
        )
        rows = []
        for c in st["active"]:
            rev_tag = " (Recheck due)" if c.get("past_review") else ""
            rows.append(
                '<tr>'
                f'<td><code>{esc(c["code"])}</code></td>'
                f'<td>{esc(c["reward"])}{esc(rev_tag)}</td>'
                f'<td>{esc(c.get("added", st["status_date_iso"]))}</td>'
                f'<td><button type="button" class="bas-btn bas-btn-primary" data-copy-code="{esc(c["code"])}">Copy</button></td>'
                '</tr>'
            )
        first_table = (
            f'<p class="bas-status-line">{n} active {noun} &middot; Updated {esc(st["status_date_long"])}</p>\n'
            '<div class="bas-table-wrap">\n'
            '  <table class="bas-table">\n'
            '    <thead><tr><th>Code</th><th>Reward</th><th>Added (UTC)</th><th>Copy</th></tr></thead>\n'
            f'    <tbody>{"".join(rows)}</tbody>\n'
            '  </table>\n'
            '</div>'
        )
        exp_rows = "".join(
            f'<tr><td><code>{esc(c["code"])}</code></td><td>{esc(c["reward"])}</td><td>{esc(c.get("expired_on", "Expired"))}</td></tr>'
            for c in st["expired"]
        ) or '<tr><td colspan="3">No expired codes archived yet.</td></tr>'
        redeem_section = (
            '  <section id="how-codes-work" class="bas-section">\n'
            '    <h2>How to Redeem Codes in Build A School</h2>\n'
            '    <ol>\n'
            '      <li>Launch <a href="' + esc(pages_data["roblox_url"]) + '" rel="noopener noreferrer" target="_blank">Build A School on Roblox</a> (Place ID <code>99847975705743</code>).</li>\n'
            '      <li>Open the verified in-game Codes entry box from the main screen.</li>\n'
            '      <li>Paste one of the developer-listed codes above with exact capitalization and confirm.</li>\n'
            '    </ol>\n'
            '    <h3>Expired Codes Archive</h3>\n'
            '    <div class="bas-table-wrap"><table class="bas-table"><thead><tr><th>Code</th><th>Former Reward</th><th>Expired (UTC)</th></tr></thead><tbody>' + exp_rows + '</tbody></table></div>\n'
            '  </section>\n'
        )
        faq_list = [
            (
                "How many Build A School codes are active right now?",
                f"There are {n} active developer-listed {noun} as of {st['status_date_long']}.",
            ),
            (
                "Why did my code say invalid?",
                "Check capitalization and make sure you are not entering community-recorded codes from Split Second Studios' separate game Build a School Tycoon (Astronaut, BuggedOut, Members500K, TownTycoon).",
            ),
            (
                "Where do new Build A School codes drop?",
                "New codes are announced on the official Roblox experience page and the Roleplay School Simulation group.",
            ),
        ]

    faq_html, faq_schema = render_faq(faq_list)
    bus_img = img_tag(
        "/assets/build-a-school/frames/school-bus-arrival.webp",
        "Official Build A School visual showing a yellow school bus driving across a crosswalk with students waving inside",
        loading="lazy",
    )
    gates_img = img_tag(
        "/assets/build-a-school/frames/student-rush-gates.webp",
        "Official Build A School visual showing students gathered outside glass school entrance doors",
        loading="lazy",
    )

    main_html = (
        '<div class="bas-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="bas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="bas-byline">Heartopia.Life &middot; Updated {esc(st["status_date_long"])} &middot; {esc(pages_data["version_label"])}</p>\n'
        f'    <p class="bas-lead">Public promo code check for <strong>Build A School</strong> by Roleplay School Simulation (Place ID <code>{pages_data["place_id"]}</code>), plus a breakdown separating it from unrelated school tycoon code lists.</p>\n'
        '  </div>\n'
        f'  {status_banner}\n'
        f'  {first_table}\n'
        '  <nav class="bas-toc" aria-label="Page sections">\n'
        '    <a href="#not-tycoon">Wrong-Game Mix-Up</a>\n'
        '    <a href="#how-codes-work">Code Drop Steps</a>\n'
        '    <a href="#free-boosts">Free Progress Tips</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="not-tycoon" class="bas-section">\n'
        '    <h2>Why Search Results Show Wrong Codes for Build A School</h2>\n'
        '    <p>Most pages ranking for "Build a School Roblox codes" cover <strong>Build a School Tycoon</strong> (developed by Split Second Studios, Place ID <code>94327763702131</code>). Community sites commonly list codes such as <code>Astronaut</code>, <code>BuggedOut</code>, <code>Members500K</code>, and <code>TownTycoon</code> for that older experience. Because both titles share the words "Build a School", players routinely try those codes in Roleplay School Simulation\'s December 2026 release (<code>99847975705743</code>), where they do not apply.</p>\n'
        '    <p>Before testing any code you see on YouTube or social media, verify two markers on the Roblox page: the creator name must read <strong>Roleplay School Simulation</strong>, and the description must list <strong>Sports, Anime, Royal, and Sci-Fi</strong> schools.</p>\n'
        f'    <figure class="bas-figure">{bus_img}<figcaption>Official Build A School artwork: yellow school bus arriving with students (Roleplay School Simulation, Place 99847975705743).</figcaption></figure>\n'
        '  </section>\n'
        f'{redeem_section}'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="free-boosts" class="bas-section">\n'
        '    <h2>Best Ways to Progress Fast Without Promo Codes</h2>\n'
        '    <p>Because Build A School scales through continuous money-per-second generation rather than gacha pulls, you can progress smoothly without promo codes:</p>\n'
        '    <ul>\n'
        '      <li><strong>Prioritize coin pads that expand income:</strong> Spend early cash on classrooms and staff upgrades before cosmetic extras so every second pays more.</li>\n'
        '      <li><strong>Hire and upgrade teachers early:</strong> Official pass details confirm top-level teachers calm classes fastest, keeping classroom earnings steady.</li>\n'
        '      <li><strong>Stay active as Principal:</strong> Telling off naughty kids and praising well-behaved students keeps campus order high.</li>\n'
        '      <li><strong>Skip low-efficiency Robux traps:</strong> If you ever decide to spend Robux, check our <a href="/build-a-school/game-passes/">Game Pass Value Planner</a> first—<strong>2x Money (R$199)</strong> beats VIP Principal (R$299) by 7.5x per Robux.</li>\n'
        '    </ul>\n'
        f'    <figure class="bas-figure">{gates_img}<figcaption>Official Build A School visual showing students gathered outside the glass school entrance doors.</figcaption></figure>\n'
        f'    <p>You can also follow the official <a href="{esc(pages_data["group_url"])}" rel="noopener noreferrer" target="_blank">Roleplay School Simulation Roblox group</a> for future update announcements.</p>\n'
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
        og_image="/assets/build-a-school/frames/school-bus-arrival.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== PAGE 3: F4 GAME PASSES (/build-a-school/game-passes/) ====================
def build_game_passes(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, pages_data)
    passes = pages_data["game_passes"]
    by_slug = {p["slug"]: p for p in passes}
    categories = sorted({p["category"] for p in passes})
    cat_options = '<option value="all" selected>All Categories</option>' + "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in categories
    )

    pass_rows = []
    planner_checks = []
    for p in passes:
        tier_cls = f"bas-tier-{p['tier'].lower()}"
        ic = img_tag(p["icon"], "", loading="eager", cls="bas-pass-icon")
        pass_rows.append(
            f'<tr id="pass-{esc(p["slug"])}" data-slug="{esc(p["slug"])}" data-price="{p["price"]}" data-tier="{esc(p["tier"])}" data-category="{esc(p["category"])}">'
            f'<td><div class="bas-pass-cell">{ic}<div><strong>{esc(p["name"])}</strong><br><small>ID {p["id"]}</small></div></div></td>'
            f'<td><strong>R${p["price"]:,}</strong></td>'
            f'<td>{esc(p["category"])}</td>'
            f'<td><span class="bas-badge {tier_cls}">{esc(p["tier"])}-Tier &middot; {esc(p["verdict"])}</span></td>'
            f'<td>{esc(p["official_desc"])}</td>'
            f'<td>{esc(st["income_math"][p["slug"]])}</td>'
            '</tr>'
        )
        checked = " checked" if p["slug"] == "2x-money" else ""
        planner_checks.append(
            '<label class="bas-check-card">'
            f'<input type="checkbox" data-plan-pass="{esc(p["slug"])}"{pass_data_attrs(p)}{checked}>'
            '<span class="bas-check-meta">'
            f'<strong>{esc(p["name"])} (R${p["price"]:,})</strong>'
            f'<span>{esc(p["role"])}</span>'
            '</span>'
            '</label>'
        )

    faqs = [
        (
            "How much do all Build A School game passes cost together?",
            f"All {st['pass_count']} official Build A School passes total {st['total_robux_fmt']}, ranging from {st['cheapest_pass_name']} ({st['cheapest_pass_price']}) to {st['most_expensive_name']} ({st['most_expensive_price']}). Most players do not need to buy all {st['pass_count']} because Head Teacher and Megaphone both address noisy classrooms.",
        ),
        (
            "Is 2x Money better than VIP Principal?",
            "Yes, by a wide margin. 2x Money costs R$199 for a permanent +100% cash boost (+50.25% bonus per 100 Robux), whereas VIP Principal costs R$299 for +20% cash (+6.69% per 100 Robux) plus a gold star next to your name. Always buy 2x Money first.",
        ),
        (
            "Do 2x Money and VIP Principal stack to 2.20x or 2.40x?",
            "The official Roblox Store descriptions confirm 2x Money doubles money forever and VIP Principal adds +20% money, but actual in-game stacking is not confirmed by the store text. Our calculator shows 2.20x (additive hypothesis) and 2.40x (multiplicative hypothesis) as illustrative scenarios only.",
        ),
        (
            "Should I buy Head Teacher or Megaphone first?",
            "Choose Megaphone (R$149) if you actively patrol your campus and want to quiet every noisy room with one shout for R$100 less. Choose Head Teacher (R$249) if you prefer passive automation where every teacher operates at top level to calm classes fastest.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    web_app_schema = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Build A School Robux Budget & Income Planner",
        "url": SITE + "/build-a-school/game-passes/",
        "applicationCategory": "GameApplication",
        "operatingSystem": "Any",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

    teachers_img = img_tag(
        "/assets/build-a-school/frames/hire-teachers.webp",
        "Official Build A School visual showing three teachers with different coin sizes in front of a chalkboard",
        loading="lazy",
    )
    iq_img = img_tag(
        "/assets/build-a-school/frames/brain-o-meter-iq.webp",
        "Official Build A School visual showing the Brain-o-meter IQ testing helmet attached to a seated student",
        loading="lazy",
    )

    overlap_cards = []
    if "head-teacher" in by_slug and "megaphone" in by_slug:
        ht_p = by_slug["head-teacher"]["price"]
        mg_p = by_slug["megaphone"]["price"]
        overlap_cards.append(
            '      <div class="bas-scene-card">\n'
            f'        {teachers_img}\n'
            f'        <div class="bas-scene-body"><strong>Head Teacher (R${ht_p:,}) vs Megaphone (R${mg_p:,})</strong><p>Head Teacher keeps all teachers at top level so rooms calm automatically. Megaphone lets you shout at every noisy class at once. Buying both costs R${ht_p + mg_p:,} for overlapping crowd control—choose one based on whether you play passively or actively.</p></div>\n'
            '      </div>\n'
        )
    if "brain-o-meter" in by_slug:
        bm_p = by_slug["brain-o-meter"]["price"]
        overlap_cards.append(
            '      <div class="bas-scene-card">\n'
            f'        {iq_img}\n'
            f'        <div class="bas-scene-body"><strong>Brain-o-meter (R${bm_p:,})</strong><p>Official store description: "Test IQ right at the desk." It is the lowest-cost pass in the shop, but adds no direct cash multiplier, so prioritize 2x Money first if your goal is faster unlocks.</p></div>\n'
            '      </div>\n'
        )
    utility_heading = "Head Teacher vs Megaphone &amp; Brain-o-meter Utility" if "brain-o-meter" in by_slug else "Head Teacher vs Megaphone Classroom Control"

    preset_defs = [
        ("f2p", "F2P", []),
        ("starter", "Best Starter", ["2x-money"]),
        ("active", "Active Control", ["2x-money", "megaphone"]),
        ("handsoff", "Hands-Off", ["2x-money", "head-teacher"]),
        ("maxcash", "Both Income Passes", ["2x-money", "vip-principal"]),
        ("all", "Full Store", [p["slug"] for p in passes]),
    ]
    preset_buttons = []
    for pkey, plabel, req_slugs in preset_defs:
        if pkey != "all" and not all(s in by_slug for s in req_slugs):
            continue
        pcost = sum(int(by_slug[s]["price"]) for s in req_slugs if s in by_slug)
        act = " is-active" if pkey == "starter" else ""
        slugs_attr = ",".join(req_slugs)
        preset_buttons.append(
            f'        <button type="button" class="bas-preset-btn{act}" data-preset="{esc(pkey)}" data-preset-slugs="{esc(slugs_attr)}">{esc(plabel)} (R${pcost:,})</button>\n'
        )

    budget_rows = [
        '          <tr><td><strong>Free-to-Play</strong></td><td>None</td><td>R$0</td><td>Reinvest coins into classrooms and teachers early; follow the <a href="/build-a-school/beginner-guide/">Beginner Principal Playbook</a>.</td></tr>\n'
    ]
    if "2x-money" in by_slug:
        p2x = int(by_slug["2x-money"]["price"])
        budget_rows.append(
            f'          <tr><td><strong>Best Starter (Under R${p2x + 1:,})</strong></td><td>2x Money</td><td>R${p2x:,}</td><td>Doubles cash permanently at the highest income efficiency in the shop.</td></tr>\n'
        )
    if "2x-money" in by_slug and "megaphone" in by_slug:
        p_act = int(by_slug["2x-money"]["price"]) + int(by_slug["megaphone"]["price"])
        budget_rows.append(
            f'          <tr><td><strong>Active Principal (R${p_act:,})</strong></td><td>2x Money + Megaphone</td><td>R${p_act:,}</td><td>Pairs double cash with instant global shout control across every noisy classroom.</td></tr>\n'
        )
    if "2x-money" in by_slug and "head-teacher" in by_slug:
        p_ho = int(by_slug["2x-money"]["price"]) + int(by_slug["head-teacher"]["price"])
        budget_rows.append(
            f'          <tr><td><strong>Hands-Off Tycoon (R${p_ho:,})</strong></td><td>2x Money + Head Teacher</td><td>R${p_ho:,}</td><td>Pairs double cash with top-level teachers who calm classes fastest automatically.</td></tr>\n'
        )
    if "2x-money" in by_slug and "vip-principal" in by_slug:
        p_both = int(by_slug["2x-money"]["price"]) + int(by_slug["vip-principal"]["price"])
        budget_rows.append(
            f'          <tr><td><strong>Both Income Passes (R${p_both:,})</strong></td><td>2x Money + VIP Principal</td><td>R${p_both:,}</td><td>Combines both income passes (modeled at 2.20x additive or 2.40x multiplicative; actual in-game stacking is unconfirmed) plus the gold star tag.</td></tr>\n'
        )

    init_robux = f"R${int(by_slug['2x-money']['price']):,}" if "2x-money" in by_slug else "R$0"
    init_mult = "2.00x" if "2x-money" in by_slug else "1.00x"
    init_inc = "$200/s" if "2x-money" in by_slug else "$100/s"
    init_eff = f"{st['income_math']['2x-money']} / 100 R$" if "2x-money" in by_slug else "+0.00% / 100 R$"

    main_html = (
        '<div class="bas-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="bas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="bas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])} &middot; Official Roblox Store Prices ({st["pass_count"]} Passes)</p>\n'
        f'    <p class="bas-lead">All {st["pass_count"]} Build A School passes total <strong>{st["total_robux_fmt"]}</strong>, and <strong>2x Money (R$199)</strong> delivers 7.5x more income per Robux than VIP Principal (R$299). Filter every official pass below or model your Robux budget before spending.</p>\n'
        '  </div>\n'
        '  <div class="bas-filter-bar" role="region" aria-label="Filter Build A School game passes">\n'
        '    <div class="bas-filter-field">\n'
        '      <label for="bas-pass-search">Search pass or effect</label>\n'
        '      <input id="bas-pass-search" type="search" placeholder="e.g. money, calm, megaphone">\n'
        '    </div>\n'
        '    <div class="bas-filter-field">\n'
        '      <label for="bas-pass-category">Category</label>\n'
        f'      <select id="bas-pass-category">{cat_options}</select>\n'
        '    </div>\n'
        '    <div class="bas-filter-field">\n'
        '      <label for="bas-pass-sort">Sort by</label>\n'
        '      <select id="bas-pass-sort">\n'
        '        <option value="tier-asc" selected>Value Tier (S &rarr; B)</option>\n'
        '        <option value="price-asc">Price: Low to High</option>\n'
        '        <option value="price-desc">Price: High to Low</option>\n'
        '      </select>\n'
        '    </div>\n'
        '  </div>\n'
        f'  <p id="bas-pass-count" class="bas-status-line" aria-live="polite">Showing {st["pass_count"]} of {st["pass_count"]} official game passes</p>\n'
        '  <div class="bas-table-wrap">\n'
        '    <table id="bas-passes-table" class="bas-table">\n'
        '      <thead><tr><th>Game Pass</th><th>Price</th><th>Category</th><th>Value Rating</th><th>Official Store Effect</th><th>Income / 100 R$</th></tr></thead>\n'
        '      <tbody>\n'
        f'        {"".join(pass_rows)}\n'
        '        <tr id="bas-pass-empty" hidden><td colspan="6">No game passes match that filter. Clear the search box or switch Category back to All Categories.</td></tr>\n'
        '      </tbody>\n'
        '    </table>\n'
        '  </div>\n'
        '  <nav class="bas-toc" aria-label="Page sections">\n'
        '    <a href="#pass-planner">Interactive Planner</a>\n'
        '    <a href="#value-math">2x Money vs VIP Math</a>\n'
        '    <a href="#overlap-guide">Head Teacher vs Megaphone</a>\n'
        '    <a href="#budget-tiers">Buy Order by Budget</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="pass-planner" class="bas-section">\n'
        '    <h2>Interactive Robux Budget &amp; Income Planner</h2>\n'
        '    <div id="bas-planner-widget" class="bas-planner-box">\n'
        '      <p style="margin-top:0">Choose a quick preset or toggle individual passes. Actual in-game stacking between 2x Money and VIP Principal is not confirmed by the Roblox Store, so this planner shows two illustrative hypotheses—additive (2.20x) and multiplicative (2.40x)—computed with exact integer BigInt math.</p>\n'
        '      <div class="bas-preset-row" role="group" aria-label="Quick Robux presets">\n'
        f'{"".join(preset_buttons)}'
        '      </div>\n'
        '      <div class="bas-filter-bar" style="margin:10px 0 12px;grid-template-columns:repeat(2,minmax(0,1fr))">\n'
        '        <div class="bas-filter-field">\n'
        '          <label for="bas-base-income">Your current base cash per second ($/s, 1-10,000,000)</label>\n'
        '          <input id="bas-base-income" type="number" min="1" max="10000000" value="100">\n'
        '        </div>\n'
        '        <div style="display:flex;align-items:end">\n'
        '          <button id="bas-planner-clear" type="button" class="bas-btn bas-btn-secondary">Reset Selection</button>\n'
        '        </div>\n'
        '      </div>\n'
        f'      <div class="bas-planner-grid">{"".join(planner_checks)}</div>\n'
        '      <div class="bas-planner-out">\n'
        f'        <div class="bas-stat-card"><span>Selected Robux Total</span><strong id="bas-out-robux">{esc(init_robux)}</strong></div>\n'
        f'        <div class="bas-stat-card"><span>Modeled Multiplier</span><strong id="bas-out-mult">{esc(init_mult)}</strong></div>\n'
        f'        <div class="bas-stat-card"><span>Modeled Cash / Sec</span><strong id="bas-out-income">{esc(init_inc)}</strong></div>\n'
        '      </div>\n'
        f'      <p class="bas-status-line" style="margin-top:10px">Selected income efficiency: <strong id="bas-out-eff">{esc(init_eff)}</strong></p>\n'
        '      <div id="bas-out-warn" class="bas-status-box" role="status" aria-live="polite" hidden></div>\n'
        '    </div>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="value-math" class="bas-section">\n'
        '    <h2>2x Money vs VIP Principal: Exact Cost-Per-Boost Math</h2>\n'
        '    <p>Only two Build A School passes directly increase cash generation. Comparing official percentage gain per 100 Robux (<code>Bonus % &divide; Robux Price &times; 100</code>) shows why VIP Principal should never be your first purchase:</p>\n'
        '    <div class="bas-table-wrap">\n'
        '      <table class="bas-table">\n'
        '        <thead><tr><th>Income Pass</th><th>Price</th><th>Official Cash Boost</th><th>Boost per 100 R$</th><th>Verdict</th></tr></thead>\n'
        '        <tbody>\n'
        '          <tr><td><strong>2x Money</strong></td><td>R$199</td><td>+100% (2.00x forever)</td><td><strong>+50.25% / 100 R$</strong></td><td>Best pass in the store; buy first</td></tr>\n'
        '          <tr><td><strong>VIP Principal</strong></td><td>R$299</td><td>+20% + Gold Star name tag</td><td>+6.69% / 100 R$</td><td>Cosmetic prestige + secondary income option only</td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section id="overlap-guide" class="bas-section">\n'
        f'    <h2>{utility_heading}</h2>\n'
        '    <p>Non-income passes focus on classroom management and desk tools rather than direct cash multipliers:</p>\n'
        f'    <div class="bas-scene-grid">\n{"".join(overlap_cards)}    </div>\n'
        '  </section>\n'
        '  <section id="budget-tiers" class="bas-section">\n'
        '    <h2>Recommended Buy Order by Robux Budget</h2>\n'
        '    <div class="bas-table-wrap">\n'
        '      <table class="bas-table">\n'
        '        <thead><tr><th>Budget Tier</th><th>Recommended Passes</th><th>Total Cost</th><th>Why This Setup Works</th></tr></thead>\n'
        '        <tbody>\n'
        f'{"".join(budget_rows)}'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <p>All {st["pass_count"]} passes are purchased inside the official <a href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Build A School Roblox Store page</a> (prices verified {esc(st["updated_long"])}).</p>\n'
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
        og_image="/assets/build-a-school/frames/hire-teachers.webp",
        schemas=[crumb_schema, web_app_schema, faq_schema],
    )


# ==================== PAGE 4: F8 BEGINNER GUIDE (/build-a-school/beginner-guide/) ====================
def build_beginner(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, pages_data)
    by_slug = {p["slug"]: p for p in pages_data["game_passes"]}

    img_chalk = img_tag(
        "/assets/build-a-school/frames/chalkboard-discipline.webp",
        "Official Build A School visual showing the principal behind a student drawing on a green chalkboard",
        loading="eager",
    )
    img_campus = img_tag(
        "/assets/build-a-school/frames/campus-expansion.webp",
        "Official Build A School aerial campus visual with classrooms, water slide, basketball court, and build buttons",
        loading="lazy",
    )
    img_teachers = img_tag(
        "/assets/build-a-school/frames/hire-teachers.webp",
        "Official Build A School visual comparing three teachers with different coin sizes in front of a chalkboard",
        loading="lazy",
    )
    img_window = img_tag(
        "/assets/build-a-school/frames/catch-runaway-student.webp",
        "Official Build A School visual showing a naughty student climbing out a classroom window on a knotted cloth rope",
        loading="lazy",
    )
    img_office = img_tag(
        "/assets/build-a-school/frames/principal-office-desk.webp",
        "Official Build A School visual showing the principal at a wooden office desk with students",
        loading="lazy",
    )
    img_iq = img_tag(
        "/assets/build-a-school/frames/brain-o-meter-iq.webp",
        (
            "Official Build A School visual showing a student under the Brain-o-meter IQ testing helmet"
            if "brain-o-meter" in by_slug
            else "Official Build A School visual showing a student under a classroom IQ testing helmet"
        ),
        loading="lazy",
    )

    theme_rows = "".join(
        f'<tr><td><strong>{esc(th["name"])}</strong></td><td>{esc(th["stage"])}</td><td>{esc(th["focus"])}</td><td>{esc(th["unlock_note"])}</td></tr>'
        for th in pages_data["school_themes"]
    )

    tool_card_html = ""
    if "brain-o-meter" in by_slug:
        bm = by_slug["brain-o-meter"]
        tool_card_html = (
            '      <div class="bas-scene-card">\n'
            f'        {img_iq}\n'
            f'        <div class="bas-scene-body"><strong>Optional Desk Tool: {esc(bm["name"])} (R${bm["price"]:,})</strong><p>Official Roblox Store text lists <a href="/build-a-school/game-passes/#pass-brain-o-meter">{esc(bm["name"])} (R${bm["price"]:,})</a> as "{esc(bm["official_desc"])}" Check your in-game menu for default tools; for cash speed, 2x Money remains the stronger first upgrade.</p></div>\n'
            '      </div>\n'
        )
    else:
        tool_card_html = (
            '      <div class="bas-scene-card">\n'
            f'        {img_iq}\n'
            '        <div class="bas-scene-body"><strong>Classroom Testing Artwork</strong><p>Official campus artwork highlights classroom evaluation themes alongside teacher hiring and student discipline.</p></div>\n'
            '      </div>\n'
        )

    faqs = [
        (
            "What is the main goal in Build A School on Roblox?",
            "You play as the Principal: step on coin pads to expand your school, hire and upgrade teachers, tell off naughty kids, praise good students, grow your money-per-second income, and unlock new themed campuses (Sports, Anime, Royal, Sci-Fi, and more).",
        ),
        (
            "How do you get the Build A School badge?",
            "The official Build A School badge (ID 805792817852127, 'You joined Build A School! Welcome, Principal.') unlocks automatically with a 100% win rate when you join the experience.",
        ),
        (
            "Why are classrooms getting noisy and how do teachers help?",
            "Official Game Pass descriptions confirm noisy classrooms require calming and that higher-level teachers calm classes faster, while the Megaphone pass lets you shout at every noisy class at once.",
        ),
        (
            "What are the exact unlock order and cash prices for Sports, Anime, Royal, and Sci-Fi schools?",
            "Roleplay School Simulation lists Sports, Anime, Royal, and Sci-Fi as unlockable schools on the official Roblox page, but does not publish a fixed unlock order or cash threshold publicly. Check your in-game unlock menu for current prices.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    main_html = (
        '<div class="bas-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="bas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="bas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])} &middot; {esc(pages_data["version_label"])}</p>\n'
        '    <p class="bas-lead">First 30 minutes in <strong>Build A School</strong> on Roblox (Roleplay School Simulation): follow this 6-step opening sequence to scale money per second and work toward Sports, Anime, Royal, and Sci-Fi schools.</p>\n'
        '  </div>\n'
        '  <div class="bas-section" style="margin-top:0">\n'
        '    <p style="margin-top:0"><strong>Your First 30 Minutes — Do These 6 Things in Order:</strong></p>\n'
        '    <ol>\n'
        '      <li><strong>Confirm the right game and claim your welcome badge:</strong> Join Place ID <code>99847975705743</code> by Roleplay School Simulation to unlock the automatic <em>Build A School</em> Principal badge.</li>\n'
        '      <li><strong>Step on starter coin pads immediately:</strong> Convert your opening cash into active classrooms first instead of letting money sit idle.</li>\n'
        '      <li><strong>Hire your first teachers early:</strong> Teachers keep classrooms running and calm noisy classes automatically as you expand.</li>\n'
        '      <li><strong>Patrol rooms — tell off naughty kids, praise good ones:</strong> Stay active as Principal between building pads so troublemakers do not leave rooms noisy.</li>\n'
        '      <li><strong>Reinvest into teacher upgrades and campus expansion:</strong> Higher-level teachers calm classes faster while your passive money per second grows.</li>\n'
        '      <li><strong>Work toward the official themed schools:</strong> Once your starter layout earns steadily, save toward the official themed campuses listed on Roblox (<strong>Sports</strong>, <strong>Anime</strong>, <strong>Royal</strong>, and <strong>Sci-Fi</strong>).</li>\n'
        '    </ol>\n'
        '  </div>\n'
        '  <nav class="bas-toc" aria-label="Page sections">\n'
        '    <a href="#core-loop">Core Principal Loop</a>\n'
        '    <a href="#discipline-teachers">Discipline &amp; Tools</a>\n'
        '    <a href="#school-themes">Themed Schools</a>\n'
        '    <a href="#mistakes">Common Mistakes</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="core-loop" class="bas-section">\n'
        '    <h2>The Core Principal Gameplay Loop</h2>\n'
        '    <p>Build A School blends step-on-pad Roblox tycoon building with active Principal duties. Your session balances two habits: growing <strong>passive money per second</strong> from classrooms and staff, and keeping <strong>classroom discipline</strong> under control by telling off naughty kids and praising good ones.</p>\n'
        '    <div class="bas-scene-grid">\n'
        '      <div class="bas-scene-card">\n'
        f'        {img_campus}\n'
        '        <div class="bas-scene-body"><strong>1. Step on Coins &amp; Expand Campus</strong><p>Use coin pads to build classrooms and campus facilities so your passive cash per second keeps rising.</p></div>\n'
        '      </div>\n'
        '      <div class="bas-scene-card">\n'
        f'        {img_chalk}\n'
        '        <div class="bas-scene-body"><strong>2. Tell Off Naughty Kids, Praise Good Ones</strong><p>Respond to classroom mischief and reward good students as Principal to keep your school running smoothly.</p></div>\n'
        '      </div>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section id="discipline-teachers" class="bas-section">\n'
        '    <h2>Teachers, Discipline &amp; Optional Classroom Tools</h2>\n'
        '    <p>Official Roblox Game Pass descriptions confirm two core classroom mechanics: <strong>teachers can be leveled up so they calm noisy classes faster</strong>, and shouting across noisy rooms can be streamlined with the optional Megaphone pass.</p>\n'
        '    <div class="bas-scene-grid">\n'
        '      <div class="bas-scene-card">\n'
        f'        {img_teachers}\n'
        '        <div class="bas-scene-body"><strong>Hire &amp; Upgrade Teachers Early</strong><p>Investing in staff upgrades helps settle noisy classrooms faster while keeping steady coin output online.</p></div>\n'
        '      </div>\n'
        '      <div class="bas-scene-card">\n'
        f'        {img_window}\n'
        '        <div class="bas-scene-body"><strong>Keep Naughty Kids in Line</strong><p>Patrol your classrooms so unruly students do not leave rooms disruptive while you save for bigger pads.</p></div>\n'
        '      </div>\n'
        '      <div class="bas-scene-card">\n'
        f'        {img_office}\n'
        '        <div class="bas-scene-body"><strong>Principal Roleplay &amp; Control</strong><p>Switch cleanly between placing new rooms and stepping in whenever multiple classes get noisy.</p></div>\n'
        '      </div>\n'
        f'{tool_card_html}'
        '    </div>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="school-themes" class="bas-section">\n'
        '    <h2>Official Listed Schools: Sports, Anime, Royal &amp; Sci-Fi</h2>\n'
        '    <p>Rather than stopping after a single school building, Build A School lists additional themed schools on its official Roblox page. Because Roleplay School Simulation has not published a fixed unlock order or public cash thresholds, check the in-game unlock menu for current prices:</p>\n'
        '    <div class="bas-table-wrap">\n'
        '      <table class="bas-table">\n'
        '        <thead><tr><th>School Theme</th><th>Category</th><th>Verified Summary</th><th>Unlock Status</th></tr></thead>\n'
        f'        <tbody>{theme_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section id="mistakes" class="bas-section">\n'
        '    <h2>4 Common Beginner Mistakes to Avoid</h2>\n'
        '    <ul>\n'
        '      <li><strong>Wasting time on Build a School Tycoon codes:</strong> Community-recorded codes like <code>Astronaut</code> and <code>BuggedOut</code> belong to a separate Roblox game (Place 94327763702131). Check our <a href="/build-a-school/codes/">Build A School Codes Tracker</a> for real status updates.</li>\n'
        '      <li><strong>Buying VIP Principal before 2x Money:</strong> VIP Principal costs R$299 for +20% cash, while <strong>2x Money costs R$199 for +100% cash</strong>. Compare every option in the <a href="/build-a-school/game-passes/">Game Passes Planner</a>.</li>\n'
        '      <li><strong>Buying both Head Teacher and Megaphone on a tight budget:</strong> Both target noisy classrooms—picking one first saves R$149–R$249.</li>\n'
        '      <li><strong>Leaving cash unspent between waves:</strong> Because income ticks every second, buying the next classroom or teacher pad right away compounds faster than hoarding cash early.</li>\n'
        '    </ul>\n'
        f'    <p>Ready to jump in? Launch the official <a href="{esc(pages_data["roblox_url"])}" rel="noopener noreferrer" target="_blank">Build A School Roblox experience</a> (6 players per server, free to play on PC, mobile, and console).</p>\n'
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
        og_image="/assets/build-a-school/frames/chalkboard-discipline.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== TRUST PAGES (ZERO ADS) ====================
def build_about(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    main_html = (
        '<div class="bas-wrap bas-prose">\n'
        '  <div class="bas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="bas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])}</p>\n'
        '    <p class="bas-lead">Independent player documentation and tools for the Roblox school tycoon experience Build A School by Roleplay School Simulation.</p>\n'
        '  </div>\n'
        '  <section class="bas-section">\n'
        '    <h2>Unofficial Fan Resource Statement</h2>\n'
        '    <p>Heartopia.Life is an independent gaming guide website and is not affiliated with, endorsed by, or sponsored by Roleplay School Simulation or Roblox Corporation. All game titles, icons, thumbnails, and in-game mechanics belong to their respective owners.</p>\n'
        '    <h2>How We Verify Build A School Data</h2>\n'
        f'    <p>Every figure in this section is checked directly against official Roblox API endpoints for Place ID <code>{pages_data["place_id"]}</code> (Universe <code>{pages_data["universe_id"]}</code>), covering all {st["pass_count"]} official Game Passes ({st["total_robux_fmt"]} combined store pricing), the official welcome badge (ID <code>{pages_data["snapshot_stats"]["welcome_badge_id"]}</code>), and official experience descriptions.</p>\n'
        '    <p>Where exact internal formulas or shifting cash thresholds are not published by the developer (such as whether 2x Money and VIP Principal combine additively or multiplicatively, or themed school unlock order and prices), we show clearly labeled planning hypotheses instead of inventing unverified numbers.</p>\n'
        '    <h2>Section Coverage &amp; Corrections</h2>\n'
        '    <p>Browse the <a href="/build-a-school/">Build A School Guide Hub</a>, <a href="/build-a-school/codes/">Codes Status &amp; Disambiguation</a>, <a href="/build-a-school/game-passes/">Game Passes &amp; Value Planner</a>, and <a href="/build-a-school/beginner-guide/">Beginner Principal Guide</a>. Spot a newly dropped developer code or game update? Reach us on the <a href="/build-a-school/contact/">Contact page</a>.</p>\n'
        '  </section>\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/build-a-school/promo/hero-campus.webp",
        schemas=[],
    )


def build_contact(page: dict, pages_data: dict, codes_data: dict, st: dict) -> str:
    email = pages_data["contact_email"]
    main_html = (
        '<div class="bas-wrap bas-prose">\n'
        '  <div class="bas-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="bas-byline">Heartopia.Life &middot; Updated {esc(st["updated_long"])}</p>\n'
        '    <p class="bas-lead">Send Build A School code drops, themed school unlock prices, teacher tier numbers, or game pass price updates directly to the Heartopia.Life editors.</p>\n'
        '  </div>\n'
        '  <section class="bas-section">\n'
        '    <h2>Editorial Contact</h2>\n'
        f'    <p>Email <a href="mailto:{esc(email)}">{esc(email)}</a> with <strong>Build A School</strong> in the subject line.</p>\n'
        '    <h2>Helpful Details to Include</h2>\n'
        '    <ul>\n'
        '      <li><strong>New promo codes:</strong> Exact spelling/capitalization, in-game reward text, and date posted on Roblox Place ID <code>99847975705743</code>.</li>\n'
        '      <li><strong>Themed school thresholds:</strong> Exact unlock order and cash cost shown in-game for Sports, Anime, Royal, Sci-Fi, or newly added schools.</li>\n'
        '      <li><strong>Game Pass updates:</strong> New passes added to the store, Robux price changes, or confirmed stacking tests between 2x Money and VIP Principal.</li>\n'
        '    </ul>\n'
        '    <p>Review site-wide data handling in the <a href="/privacy/#build-a-school">Heartopia.Life Privacy Policy</a>, or return to the <a href="/build-a-school/">Build A School Guide Hub</a>.</p>\n'
        '  </section>\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        pages_data,
        st,
        og_image="/assets/build-a-school/promo/hero-campus.webp",
        schemas=[],
    )


BUILDERS = {
    "": build_hub,
    "codes": build_codes,
    "game-passes": build_game_passes,
    "beginner-guide": build_beginner,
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
    as_of_updated = parse_iso_utc(CODES_DATA["updated"] + "T12:00:00Z")
    st = compute_stats(PAGES_DATA, CODES_DATA, as_of_updated)

    # 1. Baseline stats & single-source arithmetic checks
    if st["pass_count"] != 5 or st["total_robux"] != 995:
        raise RuntimeError(f"Expected 5 passes totaling R$995, got {st['pass_count']} / {st['total_robux']}")
    if st["income_math"]["2x-money"] != "+50.25%" or st["income_math"]["vip-principal"] != "+6.69%":
        raise RuntimeError(f"Income efficiency math mismatch: {st['income_math']}")

    # 2. Mutation test (B04): delete Brain-o-meter in memory & verify ZERO leftover references across ALL 6 pages
    mut_pages = copy.deepcopy(PAGES_DATA)
    removed = mut_pages["game_passes"].pop()
    if removed["slug"] != "brain-o-meter":
        raise RuntimeError(f"Expected last pass brain-o-meter, got {removed['slug']}")
    mut_html = render_all_in_memory(mut_pages, CODES_DATA, as_of_updated)
    expect_total = f"R${995 - removed['price']:,}"
    for slug, expect_piece in [
        ("", "All 4 Game Passes"),
        ("", expect_total),
        ("game-passes", expect_total),
        ("game-passes", "Showing 4 of 4 official game passes"),
        ("about", "all 4 official Game Passes"),
        ("beginner-guide", "All 4 Game Passes &amp; Planner"),
    ]:
        if expect_piece not in mut_html[slug]:
            raise RuntimeError(f"Mutation test failed: missing {expect_piece!r} in slug={slug!r}")
    for slug, doc in mut_html.items():
        if "pass-brain-o-meter" in doc or "R$99" in doc or "Brain-o-meter" in doc:
            raise RuntimeError(f"Mutation test failed (B04): deleted pass leaked into slug={slug!r}")

    # 2b. Full 5-item single-deletion preset parity sweep (B04 closure):
    for idx_del in range(len(PAGES_DATA["game_passes"])):
        m_data = copy.deepcopy(PAGES_DATA)
        dropped = m_data["game_passes"].pop(idx_del)
        rem_by_slug = {p["slug"]: int(p["price"]) for p in m_data["game_passes"]}
        gp_doc = render_all_in_memory(m_data, CODES_DATA, as_of_updated)["game-passes"]
        for p_slugs, p_label_price in re.findall(r'data-preset-slugs="([^"]*)"[^>]*>[^<]*\(R\$([0-9,]+)\)</button>', gp_doc):
            req = [s for s in p_slugs.split(",") if s]
            for s in req:
                if s not in rem_by_slug:
                    raise RuntimeError(f"Preset still references deleted pass {dropped['slug']}: {req}")
            expect_p = sum(rem_by_slug[s] for s in req)
            got_p = int(p_label_price.replace(",", ""))
            if got_p != expect_p:
                raise RuntimeError(f"Preset price mismatch after dropping {dropped['slug']}: label R${got_p} != R${expect_p}")

    # 3. Dual-clock timezone parity, cross-day UTC archive date (B06), added lower bound, expires_at <= as_of, review_by, replay
    ts_codes = copy.deepcopy(CODES_DATA)
    ts_codes["live"] = True
    ts_codes["codes"] = [
        {
            "code": "PRINCIPAL100",
            "reward": "500 Cash",
            "added": "2026-12-29T10:00:00+02:00",  # 2026-12-29T08:00:00Z
            "expires_at": "2026-12-30T00:30:00+02:00",  # 2026-12-29T22:30:00Z (cross-day UTC!)
            "review_by": "2027-01-05",
        }
    ]
    ts_codes["expired_codes"] = [
        {
            "code": "LAUNCH50",
            "reward": "250 Cash",
            "added": "2026-12-26",
            "expired_on": "2026-12-28",
        }
    ]
    r_before = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-29T07:59:59Z"))
    r_at_add = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-29T08:00:00Z"))
    r_at_exp = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-29T22:30:00Z"))
    r_hist_25 = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-25T12:00:00Z"))
    r_hist_27 = resolve_codes_state(ts_codes, parse_iso_utc("2026-12-27T12:00:00Z"))
    r_past_rev = resolve_codes_state(
        {**ts_codes, "codes": [{**ts_codes["codes"][0], "expires_at": None}]},
        parse_iso_utc("2027-01-10T12:00:00Z"),
    )
    if any(c["code"] == "PRINCIPAL100" for c in r_before["active"]):
        raise RuntimeError("Future timestamped code leaked before UTC added instant")
    if not any(c["code"] == "PRINCIPAL100" for c in r_at_add["active"]):
        raise RuntimeError("Timestamped code missing at exact UTC added instant")
    if any(c["code"] == "PRINCIPAL100" for c in r_at_exp["active"]):
        raise RuntimeError("Expired code stayed active at expires_at <= as_of boundary")
    # B06 cross-day UTC expiration archive date assertion
    exp_match = [e for e in r_at_exp["expired"] if e["code"] == "PRINCIPAL100"]
    if len(exp_match) != 1 or exp_match[0]["expired_on"] != "2026-12-29":
        raise RuntimeError(f"Cross-day UTC expired_on mismatch (B06): {exp_match}")
    if r_hist_25["active_code_count"] != 0 or r_hist_25["expired_code_count"] != 0:
        raise RuntimeError("Historical replay 2026-12-25 leaked future archived codes")
    if [c["code"] for c in r_hist_27["active"]] != ["LAUNCH50"] or r_hist_27["expired_code_count"] != 0:
        raise RuntimeError("Historical replay 2026-12-27 failed to restore active LAUNCH50")
    if r_past_rev["needs_review_count"] != 1:
        raise RuntimeError("Past review_by failed to flag needs_review_count=1")

    # 4. Three-state (plus B05 empty-history vs expired-history) full-site conflict scan across ALL 6 pages
    # State A: live=False
    html_not_live = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_updated)
    for slug, doc in html_not_live.items():
        low = doc.lower()
        for bad in ("data-copy-code=", "1 active code", "1 active developer-listed", "how to redeem codes in build a school"):
            if bad in low:
                raise RuntimeError(f"live=False leaked '{bad}' in slug={slug!r}")
    if "no public promo codes listed yet" not in html_not_live["codes"].lower():
        raise RuntimeError("live=False missing expected unreleased wording")

    # State B1 (B05): live=True + 0 active + 0 expired (empty history)
    s_zero_empty = copy.deepcopy(CODES_DATA)
    s_zero_empty["live"] = True
    s_zero_empty["codes"] = []
    s_zero_empty["expired_codes"] = []
    html_zero_empty = render_all_in_memory(PAGES_DATA, s_zero_empty, as_of_updated)
    for slug, doc in html_zero_empty.items():
        low = doc.lower()
        for bad in (
            "data-copy-code=",
            "no public promo codes listed yet",
            "all previously listed developer codes have expired",
            "1 active code",
            "how to redeem codes in build a school",
        ):
            if bad in low:
                raise RuntimeError(f"live=True+0(empty) leaked '{bad}' in slug={slug!r}")
    if "no developer codes have been archived yet" not in html_zero_empty["codes"].lower():
        raise RuntimeError("live=True+0(empty) missing expected empty-archive wording")

    # State B2 (B05): live=True + 0 active + >=1 expired (archived history)
    s_zero_exp = copy.deepcopy(s_zero_empty)
    s_zero_exp["expired_codes"] = [{"code": "LAUNCH50", "reward": "250 Cash", "added": "2026-12-26", "expired_on": "2026-12-28"}]
    html_zero_exp = render_all_in_memory(PAGES_DATA, s_zero_exp, as_of_updated)
    for slug, doc in html_zero_exp.items():
        low = doc.lower()
        for bad in ("data-copy-code=", "no developer codes have been archived yet", "no expired codes archived yet"):
            if bad in low:
                raise RuntimeError(f"live=True+0(expired) leaked '{bad}' in slug={slug!r}")
    if "all previously listed developer codes have expired" not in html_zero_exp["codes"].lower() or ">LAUNCH50<" not in html_zero_exp["codes"]:
        raise RuntimeError("live=True+0(expired) missing expired archive banner or LAUNCH50 row")

    # State C: live=True + >=1 active code
    html_active = render_all_in_memory(PAGES_DATA, ts_codes, parse_iso_utc("2026-12-29T12:00:00Z"))
    for slug, doc in html_active.items():
        low = doc.lower()
        for bad in ("no public promo codes listed yet", "0 active codes listed right now", "codes: none listed yet"):
            if bad in low:
                raise RuntimeError(f"live=True+active leaked '{bad}' in slug={slug!r}")
    if 'data-copy-code="PRINCIPAL100"' not in html_active["codes"] or ">LAUNCH50<" not in html_active["codes"]:
        raise RuntimeError("live=True+active missing PRINCIPAL100 copy button or archived LAUNCH50")

    print(
        f"SELF-TEST PASS: {st['pass_count']} passes ({st['total_robux_fmt']}), "
        "B04 full-page deletion, B05 empty/expired zero states, B06 cross-day UTC & 3-state scans verified."
    )


def build_all(as_of_dt: datetime) -> None:
    rendered = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_dt)
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_dir = ROOT / "build-a-school" / slug if slug else ROOT / "build-a-school"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(rendered[slug], encoding="utf-8", newline="\n")
    print(f"BUILT {len(PAGES_DATA['pages'])} pages under /build-a-school/ (as_of={as_of_dt.date().isoformat()})")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        run_self_test()
    else:
        if "--as-of-updated" in sys.argv:
            as_of_arg = parse_iso_utc(CODES_DATA["updated"] + "T12:00:00Z")
        elif "--as-of" in sys.argv:
            idx = sys.argv.index("--as-of")
            if idx + 1 >= len(sys.argv):
                raise RuntimeError("--as-of requires an ISO date/timestamp argument")
            as_of_arg = parse_iso_utc(sys.argv[idx + 1])
        else:
            as_of_arg = datetime.now(timezone.utc)
        build_all(as_of_arg)
