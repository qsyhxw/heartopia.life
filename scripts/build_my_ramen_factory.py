"""Build the My Ramen Factory GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/my-ramen-factory-pages.json"
CODES_PATH = ROOT / "data/my-ramen-factory-codes.json"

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
    updated = codes_data["updated"]
    if live and active_count > 0:
        state_mode = "active"
        lead_code = active[0]["code"]
        card_desc = f"{active_count} active code(s) listed (starting with {lead_code}), redemption steps, and wrong-game fake code filter."
        status_banner = f"{active_count} active code(s) · updated {updated}"
        hub_takeaway = f"Live codes listed (starting with {lead_code}); skip unrelated Ramen Simulator strings"
        meta_desc = (
            f"My Ramen Factory codes ({updated}): {active_count} active code(s) including {lead_code}, "
            "how to redeem in-game, fake codes to skip, and fast early cash tips."
        )
        redeem_hint = (
            "Enter them in the in-game Codes menu and skip unrelated Ramen Simulator or Cookie Factory strings."
            if redeem_ui_present else
            "Watch for the in-game Codes panel rollout in the latest patch and skip unrelated Ramen Simulator strings."
        )
        home_faq_first = {
            "q": "Are there any active My Ramen Factory codes right now?",
            "a": f"Yes. As of {updated}, {active_count} active code(s) are listed (starting with {lead_code}). {redeem_hint}"
        }
    elif live and active_count == 0:
        state_mode = "live_zero"
        if len(expired) > 0:
            card_desc = f"0 active codes right now (updated {updated}; {len(expired)} expired code(s) archived). Skip fake codes and grow fast with Dough Chef ($20)."
            status_banner = f"0 active codes ({len(expired)} expired) · updated {updated}"
            hub_takeaway = f"0 active codes ({len(expired)} archived as expired); skip wrong-game strings"
            meta_desc = (
                f"My Ramen Factory codes ({updated}): 0 active codes right now with {len(expired)} expired code(s) archived, "
                "wrong-game codes to skip, and free early cash routes."
            )
            home_faq_first = {
                "q": "Are there any active My Ramen Factory codes right now?",
                "a": f"No active codes are live as of {updated}; {len(expired)} earlier code(s) are archived as expired on our Codes page. Skip unrelated strings like PETS or RELEASE."
            }
        else:
            card_desc = f"0 active codes right now (updated {updated}; 0 expired codes archived yet). Skip fake codes and grow fast with Dough Chef ($20)."
            status_banner = f"0 active codes · updated {updated}"
            hub_takeaway = (
                "Code panel live, 0 active codes currently listed; skip wrong-game strings"
                if redeem_ui_present else
                "0 active codes listed; in-game Codes panel not yet confirmed"
            )
            meta_desc = (
                f"My Ramen Factory codes ({updated}): 0 active codes currently listed (0 expired archived), "
                "wrong-game codes to skip, and free early cash routes."
            )
            home_faq_first = {
                "q": "Are there any active My Ramen Factory codes right now?",
                "a": f"No active codes are currently listed as of {updated}, and no expired codes are archived yet. Skip unrelated strings like PETS or RELEASE."
            }
    else:
        state_mode = "unlaunched"
        card_desc = "0 active codes listed as of Dec 29, 2026 (no visible Codes HUD button). Skip Ramen Simulator / Make Ramen to Get Rich fakes and start with Dough Chef ($20)."
        status_banner = f"0 active codes · updated {updated}"
        hub_takeaway = "No visible Codes HUD button on 2026-12-29; skip Ramen Simulator fakes"
        meta_desc = (
            "Checked My Ramen Factory codes status (Dec 29, 2026): 0 active codes and no visible Codes HUD button. "
            "Avoid fake codes from other ramen games and grow faster."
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
        "hub_takeaway": hub_takeaway,
        "updated": updated,
        "meta_desc": meta_desc,
        "home_faq_first": home_faq_first,
    }


def compute_profit_model(bowl_val: float, stack: int, mult: float, target_cost: float) -> dict:
    per_bowl = bowl_val * mult
    per_trip = per_bowl * stack
    bowls_needed = math.ceil(target_cost / per_bowl)
    trips_needed = math.ceil(bowls_needed / stack)
    return {
        "per_bowl": round(per_bowl, 2),
        "per_trip": round(per_trip, 2),
        "bowls_needed": bowls_needed,
        "trips_needed": trips_needed,
    }


def compute_robux_plan(global_slugs: list[str], sell_rooms: int, mgr_rooms: int, budget: int) -> dict:
    price_map = {p["slug"]: int(p["price"]) for p in PAGES_DATA["game_passes"] if p["group"] == "global"}
    global_cost = sum(price_map[s] for s in global_slugs if s in price_map)
    room_cost = sell_rooms * 25 + mgr_rooms * 45
    total = global_cost + room_cost
    count = len([s for s in global_slugs if s in price_map]) + sell_rooms + mgr_rooms
    return {
        "global_cost": global_cost,
        "room_cost": room_cost,
        "total": total,
        "count": count,
        "remaining": budget - total,
    }


def render_header(active_slug: str) -> str:
    brand = PAGES_DATA["brand"]
    brand_icon = img_tag(brand["icon"], "", loading="eager", cls="mrf-brand-icon")
    nav_items = []
    for item in PAGES_DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == active_slug else ""
        nav_items.append(f'<li><a href="{esc(item["url"])}"{cur}>{esc(item["label"])}</a></li>')
    return (
        '<header class="mrf-header">\n'
        '  <div class="mrf-header-inner">\n'
        f'    <a class="mrf-brand" href="{esc(brand["hub_url"])}">\n'
        f'      {brand_icon}\n'
        '      <span class="mrf-brand-text">\n'
        f'        <span class="mrf-brand-name">{esc(brand["title"])}</span>\n'
        f'        <span class="mrf-brand-sub">{esc(brand["subtitle"])}</span>\n'
        '      </span>\n'
        '    </a>\n'
        '    <nav class="mrf-nav" aria-label="My Ramen Factory navigation">\n'
        '      <button type="button" id="mrf-nav-toggle" class="mrf-nav-toggle" aria-expanded="false" aria-controls="mrf-nav-list">Menu</button>\n'
        f'      <ul id="mrf-nav-list" class="mrf-nav-list">{"".join(nav_items)}</ul>\n'
        '    </nav>\n'
        '  </div>\n'
        '</header>'
    )


def render_footer() -> str:
    brand = PAGES_DATA["brand"]
    footer = PAGES_DATA["footer"]
    col_blocks = []
    for col in footer["columns"]:
        lis = "".join(f'<li><a href="{esc(lk["url"])}">{esc(lk["label"])}</a></li>' for lk in col["links"])
        col_blocks.append(f'<div class="footer-col"><h2>{esc(col["heading"])}</h2><ul>{lis}</ul></div>')

    upd_lis = "".join(
        f'<li><a href="{esc(u["url"])}">{esc(u["label"])} ({esc(u["date"])})</a></li>'
        for u in PAGES_DATA["latest_updates"]
    )
    off_lis = "".join(
        f'<li><a href="{esc(o["url"])}" target="_blank" rel="noopener noreferrer">{esc(o["label"])}</a></li>'
        for o in footer["official"]
    )
    return (
        '<footer class="site-footer">\n'
        '  <div class="site-footer-grid">\n'
        '    <div>\n'
        f'      <h2>{esc(brand["title"])}</h2>\n'
        f'      <p>{esc(brand["tagline"])}</p>\n'
        f'      <p>{esc(brand["disclaimer"])}</p>\n'
        '    </div>\n'
        f'    {"".join(col_blocks)}\n'
        '    <div class="footer-col">\n'
        '      <h2>Latest Updates &amp; Official</h2>\n'
        f'      <ul>{upd_lis}{off_lis}</ul>\n'
        f'      <span class="footer-version">{esc(footer["version"])}</span>\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="site-footer-bottom">\n'
        '    <div class="footer-trust-links">\n'
        '      <a href="/my-ramen-factory/about/">About</a>\n'
        '      <a href="/my-ramen-factory/contact/">Contact</a>\n'
        '      <a href="/privacy/#my-ramen-factory">Privacy</a>\n'
        '      <a href="/#more-games">More games</a>\n'
        '    </div>\n'
        '    <span>Part of Heartopia.Life</span>\n'
        '  </div>\n'
        '</footer>'
    )


def render_faq_section(faq_list: list[dict], heading: str) -> str:
    items = []
    for row in faq_list:
        items.append(
            '<details class="mrf-faq-item">'
            f'<summary>{esc(row["q"])}</summary>'
            f'<p>{esc(row["a"])}</p>'
            '</details>'
        )
    return (
        '<section class="mrf-section" id="faq">\n'
        f'  <h2>{esc(heading)}</h2>\n'
        f'  <div class="mrf-faq-list">{"".join(items)}</div>\n'
        '</section>'
    )


def render_related(page: dict, codes_state: dict) -> str:
    by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    cards = []
    for rslug in page.get("related") or []:
        target = by_slug.get(rslug)
        if not target:
            continue
        desc = codes_state["card_desc"] if rslug == "codes" else target["description"]
        cards.append(
            f'<a class="mrf-related-card" href="{esc(target["url"])}">'
            f'<strong>{esc(target["h1"])}</strong>'
            f'<span>{esc(desc)}</span>'
            '</a>'
        )
    cards.append(
        '<a class="mrf-related-card" href="/my-ramen-factory/">'
        '<strong>My Ramen Factory Guide Hub</strong>'
        '<span>Return to the main hub for live stats, all guides, and quick links.</span>'
        '</a>'
    )
    return (
        '<section class="mrf-section" id="related-guides">\n'
        '  <h2>Next My Ramen Factory Guides</h2>\n'
        f'  <div class="mrf-related-grid">{"".join(cards)}</div>\n'
        '</section>'
    )


def render_breadcrumb(page: dict) -> tuple[str, dict]:
    items = [
        {"@type": "ListItem", "position": 1, "name": "My Ramen Factory", "item": SITE + "/my-ramen-factory/"},
        {"@type": "ListItem", "position": 2, "name": page["h1"], "item": SITE + page["url"]},
    ]
    nav_html = (
        '<nav class="mrf-crumb" aria-label="Breadcrumb">'
        '<a href="/my-ramen-factory/">My Ramen Factory</a>'
        '<span class="mrf-crumb-mid" aria-hidden="true">/</span>'
        f'<span class="mrf-crumb-mid">{esc(page["section"])}</span>'
        '<span aria-hidden="true">/</span>'
        f'<span>{esc(page["h1"])}</span>'
        '</nav>'
    )
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}
    return nav_html, ld


def wrap_doc(
    page: dict,
    main_html: str,
    *,
    meta_desc: str | None = None,
    faq_list: list[dict] | None = None,
    extra_ld: list[dict] | None = None,
    body_cls_extra: str = "",
    load_hub_css: bool = False,
) -> str:
    theme_v = asset_ver("/assets/my-ramen-factory/theme.css")
    app_v = asset_ver("/assets/my-ramen-factory/app.js")
    hub_link = ""
    if load_hub_css:
        hub_v = asset_ver("/assets/my-ramen-factory/hub.css")
        hub_link = f'\n  <link rel="stylesheet" href="/assets/my-ramen-factory/hub.css?v={hub_v}">'

    desc = meta_desc or page["description"]
    canon = SITE + page["url"]
    og_img = SITE + page["og_image"]
    is_plain = bool(page.get("plain"))

    ld_blocks = []
    if extra_ld:
        for obj in extra_ld:
            ld_blocks.append(f'  <script type="application/ld+json">{json_ld_dump(obj)}</script>')
    if faq_list:
        faq_ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": item["q"],
                    "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
                }
                for item in faq_list
            ],
        }
        ld_blocks.append(f'  <script type="application/ld+json">{json_ld_dump(faq_ld)}</script>')

    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    tail_ad_script = "" if is_plain else f"\n  {AD_UNITS}"
    body_classes = f"mrf-theme {body_cls_extra}".strip()

    return (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '  <meta charset="UTF-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'  <title>{esc(page["title"])}</title>\n'
        f'  <meta name="description" content="{esc(desc)}">\n'
        f'  <link rel="canonical" href="{esc(canon)}">\n'
        '  <meta property="og:type" content="article">\n'
        f'  <meta property="og:title" content="{esc(page["title"])}">\n'
        f'  <meta property="og:description" content="{esc(desc)}">\n'
        f'  <meta property="og:url" content="{esc(canon)}">\n'
        f'  <meta property="og:image" content="{esc(og_img)}">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        '  <link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '  <link rel="icon" type="image/png" sizes="96x96" href="/favicon-96x96.png">\n'
        '  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">\n'
        f'  <link rel="stylesheet" href="/assets/my-ramen-factory/theme.css?v={theme_v}">{hub_link}\n'
        f'  {head_scripts}\n'
        f'{chr(10).join(ld_blocks)}\n'
        '</head>\n'
        f'<body class="{esc(body_classes)}" data-format="{esc(page["format"])}">\n'
        '  <a class="mrf-skip" href="#main-content">Skip to main content</a>\n'
        f'  {render_header(page["slug"])}\n'
        f'  {main_html}\n'
        f'  {render_footer()}\n'
        f'  <script defer src="/assets/my-ramen-factory/app.js?v={app_v}"></script>{tail_ad_script}\n'
        '</body>\n'
        '</html>\n'
    )


def build_hub(page: dict, codes_state: dict) -> str:
    g = PAGES_DATA["game"]
    hero_img = img_tag(
        "/assets/my-ramen-factory/promo/hero-conveyor.webp",
        "My Ramen Factory chef standing beside a conveyor belt of steaming ramen bowls",
        loading="eager",
    )

    featured_cards = []
    compact_cards = []
    for card in PAGES_DATA["hub_cards"]:
        desc = codes_state["card_desc"] if card["slug"] == "codes" else card["desc"]
        icon_html = img_tag(card["icon"], "", loading="eager" if card["featured"] else "lazy", cls="mrf-entry-icon")
        cls = "mrf-entry-card" if card["featured"] else "mrf-entry-card mrf-entry-card--compact"
        card_html = (
            f'<a class="{cls}" href="{esc(card["url"])}">'
            f'{icon_html}'
            '<span class="mrf-entry-body">'
            f'<span class="mrf-entry-badge">{esc(card["badge"])}</span>'
            f'<span class="mrf-entry-title">{esc(card["title"])}</span>'
            f'<span class="mrf-entry-desc">{esc(desc)}</span>'
            '</span>'
            '</a>'
        )
        if card["featured"]:
            featured_cards.append(card_html)
        else:
            compact_cards.append(card_html)

    updates_html = "".join(
        '<li>'
        f'<span class="mrf-update-date">{esc(u["date"])}</span>'
        f'<a href="{esc(u["url"])}">{esc(u["label"])}</a>'
        f'<p>{esc(u["summary"])}</p>'
        '</li>'
        for u in PAGES_DATA["latest_updates"]
    )

    home_faq = [codes_state["home_faq_first"]] + PAGES_DATA["home_faq"][1:]

    main_html = (
        '<main id="main-content" class="mrf-hub-main">\n'
        '  <section class="mrf-hero">\n'
        '    <div class="mrf-hero-inner">\n'
        '      <div>\n'
        '        <div class="mrf-hero-stamp-row">\n'
        '          <span class="mrf-hero-tag">Unofficial Roblox Guide</span>\n'
        f'          <span class="mrf-hero-status"><span>{esc(g["platform"])}</span> · <span>{esc(g["price"])}</span> · <span>Updated {esc(g["checked_date"])}</span></span>\n'
        '        </div>\n'
        f'        <h1>{esc(page["h1"])}</h1>\n'
        '        <p class="mrf-hero-sub">Build your Classic Shoyu stall into an 8-lobby ramen empire. Check verified codes status, master the 6-step kitchen loop, compare all 23 official Game Passes, and calculate exact cash funding.</p>\n'
        '        <div class="mrf-telemetry">\n'
        f'          <div class="mrf-tele-cell"><span class="mrf-tele-label">Visits</span><span class="mrf-tele-val">{esc(g["visits_snapshot"])}</span></div>\n'
        f'          <div class="mrf-tele-cell"><span class="mrf-tele-label">Game Passes</span><span class="mrf-tele-val">{g["pass_count"]} ({g["pass_total_robux"]:,} R$)</span></div>\n'
        f'          <div class="mrf-tele-cell"><span class="mrf-tele-label">Kitchen Rooms</span><span class="mrf-tele-val">Lobby 1-{g["lobby_count"]}</span></div>\n'
        f'          <div class="mrf-tele-cell"><span class="mrf-tele-label">Active Codes</span><span class="mrf-tele-val">{codes_state["active_count"]} Live</span></div>\n'
        '        </div>\n'
        '        <div class="mrf-hero-actions">\n'
        '          <a class="mrf-btn" href="/my-ramen-factory/beginner-guide/">Start 6-Step Kitchen Guide</a>\n'
        '          <a class="mrf-btn mrf-btn--ghost" href="/my-ramen-factory/game-passes/">Filter All 23 Game Passes</a>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div class="mrf-hero-visual">\n'
        f'        <div class="mrf-hero-frame">{hero_img}</div>\n'
        '        <div class="mrf-snapshot-strip">\n'
        '          <div class="mrf-snap-box"><strong>1st Hire</strong><span>Dough Chef ($20)</span></div>\n'
        '          <div class="mrf-snap-box"><strong>Observed 2x Pad</strong><span>Billboard (50 R$)</span></div>\n'
        '          <div class="mrf-snap-box"><strong>Room #2 Unlock</strong><span>Chicken Ramen</span></div>\n'
        '        </div>\n'
        '      </div>\n'
        '    </div>\n'
        '  </section>\n'
        '  <div class="mrf-hub-wrap">\n'
        '    <div class="mrf-board-head">\n'
        '      <h2>Ramen Factory Guide Board</h2>\n'
        '      <p>Six direct routes covering codes, Classic Shoyu cooking steps, staff order, all 23 Game Passes, and cash math.</p>\n'
        '    </div>\n'
        '    <div class="mrf-menu-board" data-hub-entries="true">\n'
        f'      <div class="mrf-featured-col">{"".join(featured_cards)}</div>\n'
        f'      <div class="mrf-compact-col">{"".join(compact_cards)}</div>\n'
        '    </div>\n'
        '    <div id="heartopia_in_content" class="mrf-ad-slot"></div>\n'
        '    <div class="mrf-preview-grid">\n'
        '      <section class="mrf-preview-box" id="quick-data-preview">\n'
        '        <h2>Live Factory Snapshot (Dec 29, 2026)</h2>\n'
        '        <div class="mrf-table-wrap">\n'
        '          <table class="mrf-table">\n'
        '            <thead><tr><th>System</th><th>Verified Value</th><th>Quick Takeaway</th></tr></thead>\n'
        '            <tbody>\n'
        f'              <tr><td><strong>Codes Status</strong></td><td class="mrf-num">{esc(codes_state["status_banner"])}</td><td>{esc(codes_state["hub_takeaway"])}</td></tr>\n'
        '              <tr><td><strong>Base Bowl &amp; Lv.1 Value</strong></td><td class="mrf-num">$20 -&gt; $22.50</td><td>Classic Shoyu starts at $20; Lv.1 upgrade costs $40</td></tr>\n'
        '              <tr><td><strong>4 Kitchen Staff</strong></td><td class="mrf-num">$20 / $60 / $180 / $300</td><td>Dough Chef, Noodle Chef, Soup Chef, then Restocker</td></tr>\n'
        '              <tr><td><strong>Per-Room Automation</strong></td><td class="mrf-num">25 R$ / 45 R$ each</td><td>AutoSell &amp; AutoManager apply per single Lobby (1-8)</td></tr>\n'
        '            </tbody>\n'
        '          </table>\n'
        '        </div>\n'
        '        <div class="mrf-mini-links">\n'
        '          <a href="/my-ramen-factory/game-passes/?group=global#pass-table">Filter 7 Global Passes</a>\n'
        '          <a href="/my-ramen-factory/game-passes/?group=autosell#pass-table">Filter 8 AutoSell Passes</a>\n'
        '          <a href="/my-ramen-factory/upgrades-profit-calculator/?cat=wall#upgrade-table">Filter Wall Upgrades</a>\n'
        '        </div>\n'
        '      </section>\n'
        '      <section class="mrf-preview-box" id="latest-updates">\n'
        '        <h2>Latest Guide Updates</h2>\n'
        f'        <ul class="mrf-update-list">{updates_html}</ul>\n'
        '      </section>\n'
        '    </div>\n'
        '    <div id="heartopia_in_content_2" class="mrf-ad-slot"></div>\n'
        '    <section class="mrf-section" id="about-game">\n'
        '      <h2>About My Ramen Factory on Roblox</h2>\n'
        f'      <p><strong>My Ramen Factory</strong> is a free-to-play Roblox cooking tycoon created by <strong>{esc(g["creator"])}</strong> on {esc(g["created_date"])} (most recently updated {esc(g["updated_date"])}, up to {g["max_players"]} players per server). You start inside a single Classic Shoyu ramen kitchen with $0, roll and slice noodles by hand, stir soy-sauce broth, plate bowls, carry stacks out to the street stall, refill Flour sacks, hire 4 automated workers, and expand into additional kitchen lobbies starting with Expand #2 (Chicken Ramen).</p>\n'
        f'      <p>Official Roblox links: <a href="{esc(g["roblox_url"])}" target="_blank" rel="noopener noreferrer">Play My Ramen Factory on Roblox</a> and <a href="{esc(g["group_url"])}" target="_blank" rel="noopener noreferrer">SushiFood Industry Roblox Group</a>.</p>\n'
        '    </section>\n'
        '    <div id="heartopia_in_content_3" class="mrf-ad-slot"></div>\n'
        f'    {render_faq_section(home_faq, "My Ramen Factory FAQ")}\n'
        '  </div>\n'
        '</main>'
    )
    return wrap_doc(
        page,
        main_html,
        faq_list=home_faq,
        body_cls_extra="mrf-hub",
        load_hub_css=True,
    )


def build_codes(page: dict, codes_state: dict) -> str:
    g = PAGES_DATA["game"]
    codes_data_updated = codes_state.get("updated", CODES_DATA["updated"])
    crumb_html, crumb_ld = render_breadcrumb(page)
    hud_img = img_tag(
        "/assets/my-ramen-factory/frames/hud-street-stall.webp",
        "My Ramen Factory in-game HUD capture (2026-12-29) showing Shop and Index on the left, Settings and Starter Pack, 2x Cash, and Ramen Party on the right, with no visible Codes button",
        loading="eager",
    )

    if codes_state["state_mode"] == "active":
        rows = []
        for entry in codes_state["active"]:
            rev_tag = ' <span class="mrf-pill mrf-pill--top">Needs re-check</span>' if entry.get("needs_review") else ""
            rows.append(
                '<tr>'
                f'<td><code>{esc(entry["code"])}</code>{rev_tag}</td>'
                f'<td>{esc(entry["reward"])}</td>'
                f'<td class="mrf-num">{esc(entry["added"])}</td>'
                f'<td><button type="button" class="mrf-copy-btn" data-copy-code="{esc(entry["code"])}">Copy</button></td>'
                '</tr>'
            )
        active_tbody = "".join(rows)
        lead_text = f'{codes_state["active_count"]} active code(s) listed by {g["creator"]} as of {codes_data_updated}. Copy any working code below and avoid fake strings from unrelated ramen games.'
    elif codes_state["state_mode"] == "live_zero":
        if len(codes_state["expired"]) > 0:
            zero_detail = f'All {len(codes_state["expired"])} previous code(s) expired; archived below'
            lead_text = f'As of {codes_data_updated}, 0 active My Ramen Factory codes are live ({len(codes_state["expired"])} expired code(s) moved to the archive table below).'
        else:
            zero_detail = '0 active codes currently listed (0 expired archived)'
            lead_text = f'As of {codes_data_updated}, 0 active My Ramen Factory codes are listed and 0 expired codes are archived yet.'
        active_tbody = (
            '<tr>'
            '<td><code>No active codes</code></td>'
            f'<td>{esc(zero_detail)}</td>'
            f'<td class="mrf-num">{esc(codes_data_updated)}</td>'
            '<td><span class="mrf-pill">0 Active</span></td>'
            '</tr>'
        )
    else:
        active_tbody = (
            '<tr>'
            '<td><code>No codes released yet</code></td>'
            '<td>No visible Codes button on the live HUD as of Dec 29, 2026</td>'
            f'<td class="mrf-num">{esc(codes_data_updated)}</td>'
            '<td><span class="mrf-pill">0 Active</span></td>'
            '</tr>'
        )
        lead_text = (
            f'As of {codes_data_updated}, My Ramen Factory lists 0 active promo codes in its official Roblox description and shows no visible Codes button on the live HUD. '
            'Use the verified free cash start below instead of wasting time on wrong-game codes.'
        )

    fake_rows = "".join(
        '<tr>'
        f'<td><code>{esc(r["code"])}</code></td>'
        f'<td><strong>{esc(r["real_game"])}</strong></td>'
        f'<td>{esc(r["reason"])}</td>'
        '</tr>'
        for r in CODES_DATA["wrong_game_codes"]
    )

    if codes_state["expired"]:
        exp_rows = "".join(
            f'<tr><td><code>{esc(e["code"])}</code></td><td>{esc(e["reward"])}</td><td>{esc(e.get("expired_note", "Expired"))}</td></tr>'
            for e in codes_state["expired"]
        )
        exp_html = (
            '<div class="mrf-table-wrap"><table class="mrf-table">'
            '<thead><tr><th>Expired Code</th><th>Former Reward</th><th>Status</th></tr></thead>'
            f'<tbody>{exp_rows}</tbody></table></div>'
        )
    elif codes_state["state_mode"] == "unlaunched":
        exp_html = '<p>No expired My Ramen Factory codes exist yet because the experience launched on Dec 16, 2026 without an announced code list. Once SushiFood Industry publishes promo codes, expired strings will archive here.</p>'
    else:
        exp_html = '<p>No expired My Ramen Factory codes are archived yet. When an active code expires, it moves into this table for reference.</p>'

    if codes_state["state_mode"] == "active":
        redeem_h2 = "How to Redeem Active My Ramen Factory Codes"
        if codes_state["redeem_ui_present"]:
            step2_html = '<strong>Open the in-game Codes menu:</strong> Click the active Codes button inside the HUD or menu panel.'
            step3_html = '<strong>Paste an active code and confirm:</strong> Copy any working string from the top table above (exact case) and submit to claim your reward.'
            faq0_q = "How do I redeem active My Ramen Factory codes?"
            faq0_a = f'Open the in-game Codes panel inside Place 88428786036914, paste an active code listed above (updated {codes_data_updated}), and press redeem.'
        else:
            step2_html = '<strong>Check for the newly patched Codes input:</strong> Wait for the server to update to the latest patch so the Codes input panel loads.'
            step3_html = '<strong>Enter an active code from the table above:</strong> Copy the exact string listed for the current update and submit it once the menu appears.'
            faq0_q = "Where do I enter newly listed My Ramen Factory codes?"
            faq0_a = f'Active codes are listed as of {codes_data_updated}, though older servers may need a rejoin before the updated Codes input panel appears.'
        hud_caption = "Historical HUD capture (2026-12-29) showing the original Classic Shoyu layout (Shop, Index, Settings, and right-side packs) before codes launched."
    elif codes_state["state_mode"] == "live_zero":
        redeem_h2 = "How to Check & Redeem My Ramen Factory Codes"
        if codes_state["redeem_ui_present"]:
            step2_html = '<strong>Open the in-game Codes panel:</strong> When a new milestone code drops, open the Codes box in the live Roblox experience.'
        else:
            step2_html = '<strong>Check for the in-game Codes panel:</strong> Currently 0 codes are active and no in-game Codes box is confirmed live yet—check official patch notes first.'
        step3_html = '<strong>Check official drops first:</strong> Currently 0 codes are active; watch the Roblox game description and group announcements for the next batch.'
        faq0_q = "Are any My Ramen Factory codes active right now?"
        faq0_a = f'No active codes are listed as of {codes_data_updated}. Check the official Roblox description and SushiFood Industry group for the next drop.'
        hud_caption = "Historical HUD capture (2026-12-29) showing the Classic Shoyu street-stall layout (Shop, Index, Settings, and right-side paid packs)."
    else:
        redeem_h2 = "How to Check for Codes & Redeem When Added"
        step2_html = '<strong>Inspect the live HUD:</strong> On our 2026-12-29 check, the visible HUD shows <strong>Shop</strong> and <strong>Index</strong> on the left plus <strong>Settings</strong> and paid packs on the right—no visible Codes button appears on screen.'
        step3_html = '<strong>Watch future patches:</strong> If SushiFood Industry introduces promo codes later, check the official Roblox description first and look for a new Codes button in the HUD or menu panels.'
        faq0_q = "Is there a visible Codes button on the My Ramen Factory HUD?"
        faq0_a = "No. On our Dec 29, 2026 HUD check, the left sidebar shows Shop and Index while the right sidebar shows Settings, Starter Pack (10 R$), 2x Cash (20 R$), and Ramen Party (50 R$), with no visible Codes button."
        hud_caption = "In-game HUD capture (2026-12-29) at the Classic Shoyu street stall: Shop and Index on the left, Settings and paid packs on the right, with no visible Codes button."

    faq = [
        {"q": faq0_q, "a": faq0_a},
        {
            "q": "Why do codes like PETS, RELEASE, or COOKIE fail?",
            "a": "Those codes belong to unrelated Roblox titles such as Ramen Simulator, Make Ramen to Get Rich, or factory clones. They are not valid in SushiFood Industry's My Ramen Factory (Place 88428786036914)."
        },
        {
            "q": "Where will official My Ramen Factory codes be posted first?",
            "a": "New Roblox tycoons publish milestone codes in the official Roblox game description and the developer's Roblox group (SushiFood Industry). Check both after major Friday or weekend patches."
        },
        {
            "q": "What is the fastest free cash start without codes?",
            "a": "Cook and serve your first Classic Shoyu bowl ($20) to immediately hire Dough Chef ($20), then buy Ramen Value ($40) and Worker Speed ($40) before hiring Noodle Chef ($60)."
        }
    ]

    main_html = (
        '<main id="main-content" class="mrf-container">\n'
        f'  {crumb_html}\n'
        '  <div class="mrf-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="mrf-meta-line">Heartopia.Life · Updated {esc(codes_data_updated)} · Place {g["place_id"]}</p>\n'
        f'    <p class="mrf-lead">{esc(lead_text)}</p>\n'
        '  </div>\n'
        '  <div class="mrf-answer-box" id="active-codes">\n'
        f'    <span class="mrf-stamp">{esc(codes_state["status_banner"])}</span>\n'
        '    <div class="mrf-table-wrap">\n'
        '      <table class="mrf-table">\n'
        '        <thead><tr><th>Code</th><th>Reward / Status</th><th>Checked</th><th>Action</th></tr></thead>\n'
        f'        <tbody>{active_tbody}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </div>\n'
        '  <nav class="mrf-toc" aria-label="On this page">\n'
        '    <a href="#how-to-redeem">HUD &amp; Redeem Check</a>\n'
        '    <a href="#fake-codes">Wrong-Game Codes</a>\n'
        '    <a href="#free-cash-start">Free Cash Start</a>\n'
        '    <a href="#expired-codes">Expired &amp; Official Sources</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        '  <section class="mrf-section" id="how-to-redeem">\n'
        f'    <h2>{esc(redeem_h2)}</h2>\n'
        '    <ol class="mrf-steps">\n'
        '      <li><span class="mrf-step-num">1</span><div><strong>Launch the exact Roblox experience:</strong> Open <a href="https://www.roblox.com/games/88428786036914/My-Ramen-Factory" target="_blank" rel="noopener noreferrer">My Ramen Factory by SushiFood Industry</a> (Place ID 88428786036914).</div></li>\n'
        f'      <li><span class="mrf-step-num">2</span><div>{step2_html}</div></li>\n'
        f'      <li><span class="mrf-step-num">3</span><div>{step3_html}</div></li>\n'
        '    </ol>\n'
        f'    <figure class="mrf-figure">{hud_img}<figcaption>{esc(hud_caption)}</figcaption></figure>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="fake-codes">\n'
        '    <h2>Wrong-Game Codes to Skip</h2>\n'
        '    <p>Search results frequently mix old Roblox ramen simulators into My Ramen Factory queries. None of the strings below work in SushiFood Industry\'s game:</p>\n'
        '    <div class="mrf-table-wrap">\n'
        '      <table class="mrf-table">\n'
        '        <thead><tr><th>Fake / Wrong-Game String</th><th>Actual Roblox Game</th><th>Why It Fails</th></tr></thead>\n'
        f'        <tbody>{fake_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="free-cash-start">\n'
        '    <h2>Fastest Free Cash Start (No Codes Needed)</h2>\n'
        '    <p>Even with 0 promo codes, you can automate your first kitchen within minutes without spending Robux:</p>\n'
        '    <ol class="mrf-steps">\n'
        '      <li><span class="mrf-step-num">1</span><div><strong>Serve your first Classic Shoyu bowl ($20):</strong> Finish the 4 kitchen stations, walk through the front door to the street counter, and collect $20 immediately.</div></li>\n'
        '      <li><span class="mrf-step-num">2</span><div><strong>Hire Dough Chef ($20):</strong> Step onto the green floor pad beside the rolling pin right away so dough rolls continuously while you cut and boil.</div></li>\n'
        '      <li><span class="mrf-step-num">3</span><div><strong>Buy Ramen Value ($40) &amp; Worker Speed ($40):</strong> Raising bowl value from $20 to $22.50 and chef speed from 1x to 1.4x snowballs your income faster than saving early for Restocker.</div></li>\n'
        '    </ol>\n'
        '    <p>See our <a href="/my-ramen-factory/beginner-guide/">6-Step Kitchen Loop &amp; Staff Guide</a> or run exact numbers in the <a href="/my-ramen-factory/upgrades-profit-calculator/">Upgrades &amp; Profit Calculator</a>.</p>\n'
        '  </section>\n'
        '  <section class="mrf-section" id="expired-codes">\n'
        '    <h2>Expired Codes &amp; Official Drop Channels</h2>\n'
        f'    {exp_html}\n'
        f'    <p>Follow the official <a href="{esc(g["group_url"])}" target="_blank" rel="noopener noreferrer">SushiFood Industry Roblox Group</a> to catch the first milestone code drop if the studio adds a redemption panel in a future patch.</p>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="mrf-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "My Ramen Factory Codes FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return wrap_doc(
        page,
        main_html,
        meta_desc=codes_state["meta_desc"],
        faq_list=faq,
        extra_ld=[crumb_ld],
        body_cls_extra="mrf-guide",
    )


def build_beginner(page: dict, codes_state: dict) -> str:
    g = PAGES_DATA["game"]
    crumb_html, crumb_ld = render_breadcrumb(page)
    img_entrance = img_tag(
        "/assets/my-ramen-factory/frames/kitchen-entrance-loop.webp",
        "My Ramen Factory Classic Shoyu storefront entrance with red lanterns, indigo noren, CLOSE sign, and top bar showing Stir & season and Flour 4/5",
        loading="eager",
    )
    img_4step = img_tag(
        "/assets/my-ramen-factory/frames/kitchen-4step-minigames.webp",
        "Four-panel My Ramen Factory kitchen guide showing Cut Noodles swipe minigame, Stir & Season soy sauce pot, Plate Ramen toppings tray, and Get Flour sacks by the entrance",
        loading="lazy",
    )
    img_serve = img_tag(
        "/assets/my-ramen-factory/frames/serve-street-counter.webp",
        "Player carrying stacked ramen bowls through the main doorway to the street stall with top bar prompt Serve at the street stall and Press HOME for the front room",
        loading="lazy",
    )

    step_lis = "".join(
        '<li>'
        f'<span class="mrf-step-num">{s["step"]}</span>'
        f'<div><strong>{esc(s["name"])}</strong> ({esc(s["station"])}): {esc(s["action"])} <em>Tip:</em> {esc(s["tip"])}</div>'
        '</li>'
        for s in PAGES_DATA["kitchen_steps"]
    )

    staff_rows = "".join(
        '<tr>'
        f'<td><div class="mrf-entity-cell">{img_tag(u["icon"], "", loading="lazy", cls="mrf-icon-slot")}<strong>{esc(u["name"])}</strong></div></td>'
        f'<td class="mrf-num">{esc(u["cost_display"])}</td>'
        f'<td>{esc(u["tier_change"])}</td>'
        f'<td>{esc(u["location"])}</td>'
        '</tr>'
        for u in PAGES_DATA["upgrades"] if u["cat"] == "staff"
    )

    faq = [
        {
            "q": "Why does the red sign outside my ramen shop say CLOSE?",
            "a": "The street stall starts closed when 0 bowls sit on the front counter. Carry plated Classic Shoyu bowls through the front indigo noren door and place them on the wooden street counter to open sales."
        },
        {
            "q": "Why did my kitchen stop making dough?",
            "a": "Check the Flour meter above the mixing tub on the far left (for example, FLOUR 0/5). Walk to the Classic Shoyu Get flour sacks near the entrance, press E to take a sack, and pour it into the mixing tub until you hire Restocker ($300)."
        },
        {
            "q": "What does the HOME button at the top of the screen do?",
            "a": "Clicking HOME teleports you straight back to the front room and street stall entrance, saving walking time when carrying stacked bowls or moving between expanded rooms."
        },
        {
            "q": "What is the second kitchen room after Classic Shoyu?",
            "a": "The boarded expansion door on the right wall of Lobby 1 is labeled EXPAND #2: Chicken Ramen. Official Game Pass records confirm 8 total kitchen lobbies (Lobby 1 through Lobby 8)."
        }
    ]

    main_html = (
        '<main id="main-content" class="mrf-container">\n'
        f'  {crumb_html}\n'
        '  <div class="mrf-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="mrf-meta-line">Heartopia.Life · Updated {esc(g["checked_date"])} · Classic Shoyu (Lobby 1) to Expand #2</p>\n'
        '    <p class="mrf-lead">Follow this exact first-15-minute Classic Shoyu route to eliminate manual grinding: finish the 6-step cooking loop, hire Dough Chef ($20) after your very first bowl, and never stall at Flour 0/5.</p>\n'
        '  </div>\n'
        '  <div class="mrf-answer-box" id="first-15-minutes">\n'
        '    <span class="mrf-stamp mrf-stamp--nori">First 15 Minutes Checklist</span>\n'
        '    <ol class="mrf-steps">\n'
        '      <li><span class="mrf-step-num">1</span><div>Follow the floor arrows left to <strong>Roll dough</strong>, then press <strong>E</strong> across <strong>Cut noodles</strong>, <strong>Stir &amp; season</strong>, and <strong>Plate ramen</strong>.</div></li>\n'
        '      <li><span class="mrf-step-num">2</span><div>Carry finished Classic Shoyu bowls ($20 each) out to the <strong>street stall</strong> so the red CLOSE sign opens and customers start paying.</div></li>\n'
        '      <li><span class="mrf-step-num">3</span><div>Spend your very first <strong>$20</strong> on the green <strong>Dough Chef</strong> floor pad next to the rolling pin.</div></li>\n'
        '      <li><span class="mrf-step-num">4</span><div>Tap the back wall to buy <strong>Ramen Value ($40, $20 -&gt; $22.50)</strong> and <strong>Worker Speed ($40, 1x -&gt; 1.4x)</strong>.</div></li>\n'
        '      <li><span class="mrf-step-num">5</span><div>Hire <strong>Noodle Chef ($60)</strong>, then upgrade <strong>Stack Limit ($120, 6 -&gt; 8 bowls)</strong> before hiring <strong>Soup Chef ($180)</strong> and <strong>Restocker ($300)</strong>.</div></li>\n'
        '      <li><span class="mrf-step-num">6</span><div>Refill the mixing tub from the entrance <strong>Get flour</strong> sacks whenever <strong>Flour hits 0/5</strong>, then push toward the right-wall <strong>Expand #2 (Chicken Ramen)</strong> door.</div></li>\n'
        '    </ol>\n'
        '  </div>\n'
        '  <nav class="mrf-toc" aria-label="On this page">\n'
        '    <a href="#six-step-loop">6-Step Kitchen Loop</a>\n'
        '    <a href="#staff-order">4 Staff Hiring Order</a>\n'
        '    <a href="#street-stall-home">Street Stall &amp; HOME Shortcut</a>\n'
        '    <a href="#mistakes">Common Mistakes</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        '  <section class="mrf-section" id="six-step-loop">\n'
        '    <h2>The 6-Step Classic Shoyu Kitchen Loop</h2>\n'
        '    <p>Lobby 1 (Classic Shoyu) arranges all cooking stations left-to-right along the back counter while raw flour sacks sit near the front entrance. Every bowl follows the exact six steps below:</p>\n'
        f'    <ol class="mrf-steps">{step_lis}</ol>\n'
        f'    <figure class="mrf-figure">{img_4step}<figcaption>All four interactive Classic Shoyu tasks: swipe Cut Noodles, pour soy sauce in Stir &amp; Season, hold toppings in Plate Ramen, and haul entrance flour sacks to refill the mixing tub.</figcaption></figure>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="staff-order">\n'
        '    <h2>Kitchen Staff Hiring Order ($20 to $300)</h2>\n'
        '    <p>Do not save up for Restocker before automating cooking. Each green floor pad inside Classic Shoyu removes one manual minigame permanently for that room:</p>\n'
        '    <div class="mrf-table-wrap">\n'
        '      <table class="mrf-table">\n'
        '        <thead><tr><th>Staff Member</th><th>Hire Cost</th><th>What They Automate</th><th>Floor Pad Spot</th></tr></thead>\n'
        f'        <tbody>{staff_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <p>Need to decide when to buy back-wall upgrades like Ramen Value ($40) or Stack Limit ($120) between hires? Use our <a href="/my-ramen-factory/upgrades-profit-calculator/">Upgrades &amp; Profit Calculator</a>.</p>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="street-stall-home">\n'
        '    <h2>Street Stall Delivery, HOME Shortcut &amp; Room #2 Expansion</h2>\n'
        '    <p>Your back-kitchen rack holds up to <strong>8 bowls</strong> at start (<code>Rack 0/8</code>), while the outdoor street stall holds <strong>20 bowls</strong> (upgradable to 30 for $90). Whenever you pick up a full stack of trays, click the blue <strong>HOME</strong> button at the top bar to jump straight toward the front doorway and unload onto the street stall faster.</p>\n'
        f'    <figure class="mrf-figure">{img_entrance}<figcaption>Classic Shoyu storefront with hired Dough and Noodle chefs working inside while the top tracker monitors Flour (4/5) and Rack (0/8).</figcaption></figure>\n'
        f'    <figure class="mrf-figure">{img_serve}<figcaption>Delivering stacked ramen trays to the street counter—use the top HOME button to snap back to the front room quickly.</figcaption></figure>\n'
        '    <p>Once all 4 staff members are running smoothly in Classic Shoyu, check the wooden boarded door on the far right wall labeled <strong>EXPAND #2 — Chicken Ramen</strong> to unlock your second kitchen lobby. If you plan to use Robux for automation later, read the <a href="/my-ramen-factory/game-passes/#lobby-warning">Lobby 1-8 Per-Room Game Pass Rule</a> first so you never buy the wrong room pass.</p>\n'
        '  </section>\n'
        '  <section class="mrf-section" id="mistakes">\n'
        '    <h2>5 Beginner Mistakes to Avoid</h2>\n'
        '    <div class="mrf-card-grid">\n'
        '      <div class="mrf-info-card"><h3>1. Buying Restocker Speed ($80) too early</h3><p>Restocker Speed only affects the hired Restocker NPC ($300). Buying it while hauling flour yourself wastes $80 that could fund Noodle Chef ($60).</p></div>\n'
        '      <div class="mrf-info-card"><h3>2. Ignoring Flour 0/5</h3><p>Hired Dough, Noodle, and Soup chefs freeze the moment the left mixing tub empties. Top up from the entrance sacks whenever you walk past the front door.</p></div>\n'
        '      <div class="mrf-info-card"><h3>3. Buying AutoManager Lobby 2-8 early</h3><p>Pink floor pads inside Classic Shoyu only respond to AutoSell Lobby1 (25 R$) and AutoManager Lobby1 (45 R$). Higher Lobby passes stay inactive until those rooms open.</p></div>\n'
        '      <div class="mrf-info-card"><h3>4. Skipping Counter Limit ($90)</h3><p>Once Dough, Noodle, and Soup chefs run at 1.4x speed, the base 20-bowl street stall fills quickly. Raise Counter Limit to 30 bowls and boost Customer Speed on the street wall.</p></div>\n'
        '    </div>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="mrf-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "My Ramen Factory Beginner FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return wrap_doc(
        page,
        main_html,
        faq_list=faq,
        extra_ld=[crumb_ld],
        body_cls_extra="mrf-guide",
    )


def build_game_passes(page: dict, codes_state: dict) -> str:
    g = PAGES_DATA["game"]
    crumb_html, crumb_ld = render_breadcrumb(page)
    passes = PAGES_DATA["game_passes"]

    pass_rows = []
    for idx, p in enumerate(passes, 1):
        pill_cls = "mrf-pill mrf-pill--top" if p["priority"] in {"Top Pick", "Best Budget", "High Value"} else "mrf-pill"
        pass_rows.append(
            f'<tr id="pass-{esc(p["slug"])}" data-slug="{esc(p["slug"])}" data-cat="{esc(p["group"])}" data-price="{p["price"]}" data-name="{esc(p["name"].lower())}" data-order="{idx}">'
            f'<td><div class="mrf-entity-cell">{img_tag(p["icon"], "", loading="lazy", cls="mrf-icon-slot")}<strong>{esc(p["name"])}</strong></div></td>'
            f'<td><span class="{pill_cls}">{esc(p["group_label"])}</span></td>'
            f'<td class="mrf-num">{p["price"]} R$</td>'
            f'<td>{esc(p["scope"])}</td>'
            f'<td>{esc(p["verdict"])}</td>'
            '</tr>'
        )

    global_checks = "".join(
        '<label class="mrf-check-item">'
        f'<input type="checkbox" name="global_pass" value="{esc(p["slug"])}" data-price="{p["price"]}"{" checked" if p["slug"] in {"speed", "billboard"} else ""}>'
        f'<span><strong>{esc(p["name"])}</strong> ({p["price"]} R$)</span>'
        '</label>'
        for p in passes if p["group"] == "global"
    )

    hud_pack_rows = "".join(
        f'<tr><td><strong>{esc(h["name"])}</strong></td><td class="mrf-num">{esc(h["price"])}</td><td>{esc(h["position"])}</td><td>{esc(h["note"])}</td></tr>'
        for h in PAGES_DATA["hud_shop_packs"]
    )

    faq = [
        {
            "q": "How much do all 23 My Ramen Factory Game Passes cost together?",
            "a": "Buying all 23 official Game Passes costs exactly 1,414 Robux: 854 R$ for the 7 non-lobby Store passes, 200 R$ for all eight AutoSell Lobby passes (25 R$ each), and 360 R$ for all eight AutoManager Lobby passes (45 R$ each)."
        },
        {
            "q": "Which Game Passes have verified in-game floor pads right now?",
            "a": "Live Classic Shoyu gameplay confirms three labeled pads: the streetfront Billboard pad (marked 2x, 50 R$), the pink Auto Sell pad (marked This kitchen, 25 R$ for Lobby 1), and the pink Manager pad (marked This kitchen, 45 R$ for Lobby 1). All 23 official Roblox API pass descriptions are blank, so verify Speed, Rush, VIP, Master Chef, Investor, and Thief inside the in-game Shop popup before buying."
        },
        {
            "q": "Why are there 8 separate AutoManager and AutoSell passes?",
            "a": "My Ramen Factory sells room automation per individual kitchen lobby (Lobby 1 through Lobby 8). Inside Lobby 1, the pink floor mats specifically state This kitchen, meaning Lobby 1 passes do not carry over to Lobby 2 Chicken Ramen."
        },
        {
            "q": "Are Starter Pack (10 R$), 2x Cash (20 R$), and Ramen Party (50 R$) Game Passes?",
            "a": "No. Those three buttons on the right-hand HUD are separate in-game products, not part of the 23 Store Game Passes listed on Place 88428786036914."
        }
    ]

    main_html = (
        '<main id="main-content" class="mrf-container">\n'
        f'  {crumb_html}\n'
        '  <div class="mrf-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="mrf-meta-line">Heartopia.Life · Updated {esc(g["checked_date"])} · Roblox API Universe {g["universe_id"]} · 23 Passes (1,414 R$ Total)</p>\n'
        '    <p class="mrf-lead">Filter all 23 official My Ramen Factory Game Passes below and plan your exact Robux budget before buying—especially per-room AutoSell (25 R$) and AutoManager (45 R$) passes for Lobbies 1 through 8.</p>\n'
        '  </div>\n'
        '  <section class="mrf-section" id="pass-table">\n'
        '    <h2>All 23 Official Game Passes (Filterable Database)</h2>\n'
        '    <div class="mrf-filter-bar">\n'
        '      <div class="mrf-field"><label for="mrf-pass-search">Search pass or lobby</label><input id="mrf-pass-search" type="search" placeholder="e.g. Billboard, Lobby1, VIP..."></div>\n'
        '      <div class="mrf-field"><label for="mrf-pass-group">Category</label><select id="mrf-pass-group"><option value="all">All 23 Passes (1,414 R$)</option><option value="global">7 Global Passes (854 R$)</option><option value="autosell">8 AutoSell Lobbies (200 R$)</option><option value="automanager">8 AutoManager Lobbies (360 R$)</option></select></div>\n'
        '      <div class="mrf-field"><label for="mrf-pass-sort">Sort by</label><select id="mrf-pass-sort"><option value="order">Default Group Order</option><option value="price-asc">Price: Low to High</option><option value="price-desc">Price: High to Low</option><option value="name-asc">Name: A to Z</option></select></div>\n'
        '      <button type="button" id="mrf-pass-reset" class="mrf-btn mrf-btn--secondary">Reset</button>\n'
        '    </div>\n'
        '    <p id="mrf-pass-count" class="mrf-count-line" aria-live="polite">Showing 23 of 23 official Game Passes</p>\n'
        '    <div class="mrf-table-wrap">\n'
        '      <table id="mrf-pass-table" class="mrf-table">\n'
        '        <thead><tr><th>Game Pass</th><th>Group</th><th>Price</th><th>Scope</th><th>Buy Verdict</th></tr></thead>\n'
        '        <tbody>\n'
        f'          {"".join(pass_rows)}\n'
        '          <tr id="mrf-pass-empty" hidden><td colspan="5">No Game Passes match your current filter. Click Reset to view all 23 passes.</td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="robux-planner">\n'
        '    <h2>Interactive Robux Budget &amp; Lobby Automation Planner</h2>\n'
        '    <p>Select global passes and the exact number of unlocked kitchen lobbies you want to automate to check total Robux cost before visiting the <a href="https://www.roblox.com/games/88428786036914/My-Ramen-Factory" target="_blank" rel="noopener noreferrer">official Roblox Store tab</a>.</p>\n'
        '    <form id="mrf-robux-planner" onsubmit="return false;">\n'
        '      <div class="mrf-mini-links" style="margin-top:0;margin-bottom:12px;">\n'
        '        <button type="button" class="mrf-copy-btn" data-preset="starter">Preset: 100 R$ Starter</button>\n'
        '        <button type="button" class="mrf-copy-btn" data-preset="lobby1">Preset: Full Lobby 1 (145 R$)</button>\n'
        '        <button type="button" class="mrf-copy-btn" data-preset="full">Preset: All 23 Passes (1,414 R$)</button>\n'
        '      </div>\n'
        f'      <div class="mrf-check-grid">{global_checks}</div>\n'
        '      <div class="mrf-calc-grid">\n'
        '        <div class="mrf-field"><label for="mrf-autosell-rooms">AutoSell Lobbies (25 R$ each, 0-8)</label><input id="mrf-autosell-rooms" type="number" min="0" max="8" value="1"></div>\n'
        '        <div class="mrf-field"><label for="mrf-automanager-rooms">AutoManager Lobbies (45 R$ each, 0-8)</label><input id="mrf-automanager-rooms" type="number" min="0" max="8" value="1"></div>\n'
        '        <div class="mrf-field"><label for="mrf-robux-budget">Your Robux Budget (R$)</label><input id="mrf-robux-budget" type="number" min="0" max="10000" value="150"></div>\n'
        '      </div>\n'
        '      <div class="mrf-calc-results">\n'
        '        <div class="mrf-stat-card"><span class="mrf-stat-label">Planned Total</span><span id="mrf-out-robux-total" class="mrf-stat-val">145 R$</span></div>\n'
        '        <div class="mrf-stat-card"><span class="mrf-stat-label">Passes Selected</span><span id="mrf-out-pass-count" class="mrf-stat-val">4 / 23 passes</span></div>\n'
        '        <div class="mrf-stat-card"><span class="mrf-stat-label">Budget Margin</span><span id="mrf-out-budget-rem" class="mrf-stat-val">+5 R$ left</span></div>\n'
        '      </div>\n'
        '      <p id="mrf-out-planner-note" class="mrf-count-line" style="margin-top:12px;" aria-live="polite">Fits your 150 R$ budget (75 R$ global + 70 R$ across 1 AutoSell &amp; 1 AutoManager lobbies).</p>\n'
        '    </form>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="lobby-warning">\n'
        '    <h2>Per-Room Warning: AutoSell &amp; AutoManager (Lobby 1-8)</h2>\n'
        '    <p>Sixteen of the twenty-three official passes are tied to single rooms: <strong>AutoSell Lobby1-8</strong> (25 R$ each, 200 R$ total) and <strong>AutoManager Lobby1-8</strong> (45 R$ each, 360 R$ total). Inside Classic Shoyu, both pink floor mats explicitly display <code>This kitchen</code>. Always verify which room number you are standing in before purchasing from the Roblox Store page, or step directly on the pink pad inside that room so the game prompts the matching Lobby ID.</p>\n'
        '    <h3>Evidence Scope &amp; Budget Tiers</h3>\n'
        '    <div class="mrf-card-grid">\n'
        '      <div class="mrf-info-card"><h3>50-100 R$ (Observed Pads First)</h3><p>Start with passes verified directly on Lobby 1 floor pads: <strong>Billboard (50 R$, labeled 2x)</strong> and <strong>AutoSell Lobby1 (25 R$, This kitchen)</strong>, or check <strong>Speed (25 R$)</strong> in Shop first.</p></div>\n'
        '      <div class="mrf-info-card"><h3>120-300 R$ (Verify Blank API Passes First)</h3><p>Add <strong>AutoManager Lobby1 (45 R$)</strong> for Lobby 1 management. Because official Roblox API descriptions are blank for Rush (30 R$), VIP (100 R$), Master Chef (150 R$), Investor (200 R$), and Thief (299 R$), always inspect their in-game Shop tooltips before spending.</p></div>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section class="mrf-section" id="hud-packs">\n'
        '    <h2>Right-Side HUD Packs vs Permanent Game Passes</h2>\n'
        '    <p>Do not confuse the three right-sidebar buttons inside the live game with the 23 permanent Store passes:</p>\n'
        '    <div class="mrf-table-wrap">\n'
        '      <table class="mrf-table">\n'
        '        <thead><tr><th>In-Game Button</th><th>Price</th><th>HUD Location</th><th>Notes</th></tr></thead>\n'
        f'        <tbody>{hud_pack_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <p>Playing strictly zero-Robux? Follow our <a href="/my-ramen-factory/upgrades-profit-calculator/">Cash Upgrades &amp; Profit Calculator</a> to automate Classic Shoyu with in-game cash instead.</p>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="mrf-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "My Ramen Factory Game Passes FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return wrap_doc(
        page,
        main_html,
        faq_list=faq,
        extra_ld=[crumb_ld],
        body_cls_extra="mrf-guide",
    )


def build_upgrades(page: dict, codes_state: dict) -> str:
    g = PAGES_DATA["game"]
    crumb_html, crumb_ld = render_breadcrumb(page)
    upgrades = PAGES_DATA["upgrades"]

    img_boards = img_tag(
        "/assets/my-ramen-factory/frames/upgrades-staff-expand.webp",
        "Four-panel My Ramen Factory upgrade view showing Classic Shoyu wall upgrades ($40-$120), Hire Noodle Chef ($60) and Expand #2 Chicken Ramen door, House Specials with Restocker ($300), and street stall Counter Limit & Customer Speed boards",
        loading="eager",
    )

    up_rows = []
    for idx, u in enumerate(upgrades, 1):
        pill_cls = "mrf-pill mrf-pill--nori" if u["priority"] in {"1st Buy", "2nd Buy", "3rd Buy"} else "mrf-pill"
        up_rows.append(
            f'<tr id="up-{esc(u["slug"])}" data-slug="{esc(u["slug"])}" data-cat="{esc(u["cat"])}" data-price="{u["cost"]}" data-name="{esc(u["name"].lower())}" data-order="{idx}">'
            f'<td><div class="mrf-entity-cell">{img_tag(u["icon"], "", loading="lazy", cls="mrf-icon-slot")}<strong>{esc(u["name"])}</strong></div></td>'
            f'<td><span class="{pill_cls}">{esc(u["cat_label"])}</span></td>'
            f'<td class="mrf-num">{esc(u["cost_display"])}</td>'
            f'<td>{esc(u["tier_change"])}</td>'
            f'<td>{esc(u["note"])}</td>'
            '</tr>'
        )

    faq = [
        {
            "q": "Should I buy Ramen Value ($40) or Worker Speed ($40) first?",
            "a": "Buy Ramen Value ($40) right after hiring Dough Chef ($20). Raising each Classic Shoyu bowl from $20 to $22.50 pays back in 16 bowls and multiplies every delivery afterward; buy Worker Speed ($40, 1x to 1.4x) immediately next."
        },
        {
            "q": "How many Classic Shoyu bowls does it take to hire all 4 kitchen staff?",
            "a": "Hiring Dough Chef ($20), Noodle Chef ($60), Soup Chef ($180), and Restocker ($300) totals $560. At base $20 per bowl that takes 28 bowls, or 25 bowls after buying Ramen Value Lv.1 ($22.50 per bowl)."
        },
        {
            "q": "Where is the Customer Speed upgrade located?",
            "a": "Customer Speed sits outside on the right side of the street stall directly beneath the purple Counter Limit (20 to 30, $90) board."
        },
        {
            "q": "What is the House Specials board on the left wall?",
            "a": "House Specials is a three-tier specialty menu board beside the entrance flour sacks inside Classic Shoyu that lets you invest cash into higher-value specialty ramen variants once your core chefs are active."
        }
    ]

    main_html = (
        '<main id="main-content" class="mrf-container">\n'
        f'  {crumb_html}\n'
        '  <div class="mrf-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="mrf-meta-line">Heartopia.Life · Updated {esc(g["checked_date"])} · Classic Shoyu Staff, Wall Boards &amp; Payback Math</p>\n'
        '    <p class="mrf-lead">Filter all 11 verified Classic Shoyu upgrades and staff hires ($20-$300), then calculate exactly how many bowls and street-stall trips you need for your next unlock.</p>\n'
        '  </div>\n'
        '  <section class="mrf-section" id="upgrade-table">\n'
        '    <h2>Classic Shoyu Upgrades &amp; Staff Database (11 Entries)</h2>\n'
        '    <div class="mrf-filter-bar">\n'
        '      <div class="mrf-field"><label for="mrf-upgrade-search">Search upgrade or staff</label><input id="mrf-upgrade-search" type="search" placeholder="e.g. Dough Chef, Stack, Counter..."></div>\n'
        '      <div class="mrf-field"><label for="mrf-upgrade-cat">Category</label><select id="mrf-upgrade-cat"><option value="all">All 11 Upgrades &amp; Staff</option><option value="staff">Kitchen Staff (4)</option><option value="wall">Back Wall Upgrades (4)</option><option value="counter">Street Counter &amp; Expansion (2)</option><option value="special">House Specials (1)</option></select></div>\n'
        '      <div class="mrf-field"><label for="mrf-upgrade-sort">Sort by</label><select id="mrf-upgrade-sort"><option value="order">Recommended Buy Order</option><option value="price-asc">Cost: Low to High</option><option value="price-desc">Cost: High to Low</option><option value="name-asc">Name: A to Z</option></select></div>\n'
        '      <button type="button" id="mrf-upgrade-reset" class="mrf-btn mrf-btn--secondary">Reset</button>\n'
        '    </div>\n'
        '    <p id="mrf-upgrade-count" class="mrf-count-line" aria-live="polite">Showing 11 of 11 kitchen upgrades &amp; hires</p>\n'
        '    <div class="mrf-table-wrap">\n'
        '      <table id="mrf-upgrade-table" class="mrf-table">\n'
        '        <thead><tr><th>Upgrade / Staff</th><th>Category</th><th>Cost</th><th>Effect / Tier</th><th>ROI Priority Note</th></tr></thead>\n'
        '        <tbody>\n'
        f'          {"".join(up_rows)}\n'
        '          <tr id="mrf-upgrade-empty" hidden><td colspan="5">No upgrades match your filter. Click Reset to view all 11 entries.</td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="profit-calc">\n'
        '    <h2>Ramen Cash Funding &amp; Payback Calculator</h2>\n'
        '    <p><strong>Funding basis (full bowl revenue):</strong> <code>Cash per Bowl = Bowl Value × Multiplier</code>, <code>Max Cash per Trip = Cash per Bowl × Stack</code>, <code>Bowls to Fund Target = ceil(Target Cost ÷ Cash per Bowl)</code>. <strong>Incremental payback (separate basis):</strong> Ramen Value Lv.1 ($40) adds +$2.50/bowl, so paying back its cost from the extra gain alone takes <code>$40 ÷ $2.50 = 16 bowls</code> (whereas funding $40 from full $22.50 bowl revenue takes 2 bowls).</p>\n'
        '    <form id="mrf-profit-calc" onsubmit="return false;">\n'
        '      <div class="mrf-calc-grid">\n'
        '        <div class="mrf-field"><label for="mrf-bowl-value">Bowl Value ($)</label><select id="mrf-bowl-value"><option value="20" selected>$20.00 (Base Classic Shoyu)</option><option value="22.5">$22.50 (Ramen Value Lv.1)</option><option value="25">$25.00 (Higher Tier Scenario)</option><option value="30">$30.00 (Mid Scenario)</option><option value="40">$40.00 (Late Lobby 1 Scenario)</option></select></div>\n'
        '        <div class="mrf-field"><label for="mrf-stack-size">Max Bowls Carried per Trip (Stack)</label><input id="mrf-stack-size" type="number" min="1" max="20" value="6"></div>\n'
        '        <div class="mrf-field"><label for="mrf-cash-mult">Cash Multiplier (Scenario)</label><select id="mrf-cash-mult"><option value="1" selected>1x (Free-to-Play Base)</option><option value="2">2x (Observed 2x Pad / 2x Cash)</option><option value="4">4x (What-If Scenario — Stacking Unverified)</option></select></div>\n'
        '        <div class="mrf-field"><label for="mrf-target-cost">Target Unlock to Fund</label><select id="mrf-target-cost"><option value="20">Dough Chef ($20)</option><option value="40">Ramen Value / Worker Speed ($40)</option><option value="60" selected>Noodle Chef ($60)</option><option value="80">Restocker Speed ($80)</option><option value="90">Counter Limit 20-&gt;30 ($90)</option><option value="120">Stack Limit 6-&gt;8 ($120)</option><option value="180">Soup Chef ($180)</option><option value="300">Restocker ($300)</option><option value="560">All 4 Staff Combined ($560)</option></select></div>\n'
        '      </div>\n'
        '      <div class="mrf-calc-results">\n'
        '        <div class="mrf-stat-card"><span class="mrf-stat-label">Cash per Bowl</span><span id="mrf-out-bowl-net" class="mrf-stat-val">$20</span></div>\n'
        '        <div class="mrf-stat-card"><span class="mrf-stat-label">Max Cash / Trip</span><span id="mrf-out-trip-cash" class="mrf-stat-val">$120</span></div>\n'
        '        <div class="mrf-stat-card"><span class="mrf-stat-label">Bowls to Fund</span><span id="mrf-out-bowls-needed" class="mrf-stat-val">3 bowls</span></div>\n'
        '        <div class="mrf-stat-card"><span class="mrf-stat-label">Trips Needed</span><span id="mrf-out-trips-needed" class="mrf-stat-val">1 trip</span></div>\n'
        '      </div>\n'
        '      <p id="mrf-out-profit-note" class="mrf-count-line" style="margin-top:12px;" aria-live="polite">Funding basis (full bowl revenue): at $20/bowl and up to 6 bowls/trip, funding $60 takes 3 sold bowls across 1 street-stall trip (final trip partial). Note: incremental payback for Ramen Value Lv.1 ($40 / +$2.50 gain) is 16 bowls.</p>\n'
        '    </form>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_2" class="mrf-ad-slot"></div>\n'
        '  <section class="mrf-section" id="upgrade-boards">\n'
        '    <h2>Where Every Classic Shoyu Upgrade Sits</h2>\n'
        '    <p>Four separate zones hold your Lobby 1 upgrades: the back kitchen wall (Ramen Value, Stack Limit, Worker Speed, Restocker Speed, Counter Limit), the left wall beside entrance flour sacks (House Specials 3 tiers), the green floor pads (4 staff hires), and the street stall wall (Counter Limit and Customer Speed).</p>\n'
        f'    <figure class="mrf-figure">{img_boards}<figcaption>Verified Classic Shoyu upgrade boards, floor hire pads ($20/$60/$180/$300), House Specials wall, Expand #2 (Chicken Ramen) door, and outdoor street counter boards.</figcaption></figure>\n'
        '    <p>Need help with the manual cooking steps before unlocking chefs? Head back to our <a href="/my-ramen-factory/beginner-guide/">6-Step Kitchen Loop Guide</a> or compare permanent boosts on the <a href="/my-ramen-factory/game-passes/">23 Game Passes Database</a>.</p>\n'
        '  </section>\n'
        '  <div id="heartopia_in_content_3" class="mrf-ad-slot"></div>\n'
        f'  {render_faq_section(faq, "My Ramen Factory Upgrades & Profit FAQ")}\n'
        f'  {render_related(page, codes_state)}\n'
        '</main>'
    )
    return wrap_doc(
        page,
        main_html,
        faq_list=faq,
        extra_ld=[crumb_ld],
        body_cls_extra="mrf-guide",
    )


def build_about(page: dict) -> str:
    g = PAGES_DATA["game"]
    b = PAGES_DATA["brand"]
    main_html = (
        '<main id="main-content" class="mrf-container">\n'
        '  <div class="mrf-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="mrf-meta-line">Heartopia.Life · Updated {esc(g["checked_date"])}</p>\n'
        '    <p class="mrf-lead">This dedicated My Ramen Factory section on Heartopia.Life is an independent fan guide built for Roblox cooking-tycoon players.</p>\n'
        '  </div>\n'
        '  <section class="mrf-section">\n'
        '    <h2>Independence &amp; Scope</h2>\n'
        f'    <p>Heartopia.Life is not affiliated with, endorsed by, or sponsored by <strong>{esc(g["creator"])}</strong> or Roblox Corporation. All guides in this section strictly cover <strong>My Ramen Factory</strong> (Root Place ID <code>{g["place_id"]}</code>, Universe ID <code>{g["universe_id"]}</code>) and intentionally separate it from unrelated experiences like Ramen Simulator, Midnight Ramen Shop, or Make Ramen to Get Rich.</p>\n'
        '  </section>\n'
        '  <section class="mrf-section">\n'
        '    <h2>How We Verify Game Data</h2>\n'
        '    <p>Game Pass IDs, Robux prices, icon badges, server caps, and update timestamps are pulled directly from public Roblox API endpoints for Universe 10788662216. Kitchen loop mechanics, HUD button checks, staff hiring costs ($20/$60/$180/$300), and Classic Shoyu wall upgrade prices ($40/$40/$80/$90/$120) are verified frame-by-frame against live gameplay recordings.</p>\n'
        '    <p>Interactive filters and calculators on this section run locally in your browser using deterministic formulas matched to our verified JSON data files.</p>\n'
        '  </section>\n'
        '  <section class="mrf-section">\n'
        '    <h2>Corrections &amp; Updates</h2>\n'
        f'    <p>Because My Ramen Factory launched on {esc(g["created_date"])} and updates frequently, new rooms, code systems, or balance tweaks can arrive without warning. Visit our <a href="/my-ramen-factory/contact/">Contact &amp; Corrections page</a> or email <a href="mailto:{esc(b["contact_email"])}">{esc(b["contact_email"])}</a> to report changes.</p>\n'
        '  </section>\n'
        '</main>'
    )
    return wrap_doc(page, main_html, body_cls_extra="mrf-guide")


def build_contact(page: dict) -> str:
    g = PAGES_DATA["game"]
    b = PAGES_DATA["brand"]
    main_html = (
        '<main id="main-content" class="mrf-container">\n'
        '  <div class="mrf-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="mrf-meta-line">Heartopia.Life · Updated {esc(g["checked_date"])}</p>\n'
        '    <p class="mrf-lead">Help keep our My Ramen Factory codes tracker, Lobby 1-8 automation database, and Classic Shoyu upgrade numbers accurate.</p>\n'
        '  </div>\n'
        '  <section class="mrf-section">\n'
        '    <h2>Editorial Inbox</h2>\n'
        f'    <p>Email our editorial team directly at <a href="mailto:{esc(b["contact_email"])}">{esc(b["contact_email"])}</a> with the subject line <code>My Ramen Factory Update</code>.</p>\n'
        '  </section>\n'
        '  <section class="mrf-section">\n'
        '    <h2>Helpful Reports to Send</h2>\n'
        '    <ol class="mrf-steps">\n'
        '      <li><span class="mrf-step-num">1</span><div><strong>New Codes or HUD Changes:</strong> Let us know if SushiFood Industry adds a Codes button inside Shop or Settings, along with the exact code string and reward.</div></li>\n'
        '      <li><span class="mrf-step-num">2</span><div><strong>Lobby 2-8 Expansion Costs &amp; Recipes:</strong> Share confirmed cash unlock costs or new ramen room names beyond Expand #2 (Chicken Ramen).</div></li>\n'
        '      <li><span class="mrf-step-num">3</span><div><strong>Game Pass Price Adjustments:</strong> Report any Robux price change or newly added pass on Place 88428786036914.</div></li>\n'
        '    </ol>\n'
        '    <p>For site-wide privacy details, review the <a href="/privacy/#my-ramen-factory">My Ramen Factory Privacy Notice</a>.</p>\n'
        '  </section>\n'
        '</main>'
    )
    return wrap_doc(page, main_html, body_cls_extra="mrf-guide")


def build_all(as_of: datetime | None = None, write_files: bool = True) -> dict[str, str]:
    now = as_of or datetime.now(timezone.utc)
    codes_state = resolve_codes_state(CODES_DATA, now)
    outputs: dict[str, str] = {}

    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        if slug == "":
            html = build_hub(page, codes_state)
            rel = "my-ramen-factory/index.html"
        elif slug == "codes":
            html = build_codes(page, codes_state)
            rel = "my-ramen-factory/codes/index.html"
        elif slug == "beginner-guide":
            html = build_beginner(page, codes_state)
            rel = "my-ramen-factory/beginner-guide/index.html"
        elif slug == "game-passes":
            html = build_game_passes(page, codes_state)
            rel = "my-ramen-factory/game-passes/index.html"
        elif slug == "upgrades-profit-calculator":
            html = build_upgrades(page, codes_state)
            rel = "my-ramen-factory/upgrades-profit-calculator/index.html"
        elif slug == "about":
            html = build_about(page)
            rel = "my-ramen-factory/about/index.html"
        elif slug == "contact":
            html = build_contact(page)
            rel = "my-ramen-factory/contact/index.html"
        else:
            raise ValueError(f"Unknown page slug: {slug}")

        html = html.replace("\r\n", "\n")
        outputs[rel] = html
        if write_files:
            dst = ROOT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(html.encode("utf-8"))
    return outputs


def run_self_test() -> None:
    # 1. Verify 23 official game passes sum to 1,414 R$
    gps = PAGES_DATA["game_passes"]
    assert len(gps) == 23, f"Expected 23 game passes, got {len(gps)}"
    assert sum(int(p["price"]) for p in gps) == 1414, "Game pass Robux sum mismatch"
    assert sum(1 for p in gps if p["group"] == "global") == 7
    assert sum(1 for p in gps if p["group"] == "autosell") == 8
    assert sum(1 for p in gps if p["group"] == "automanager") == 8

    # 2. Verify 4-state codes lifecycle using isolated in-memory fixtures (independent of live CODES_DATA)
    wrong_sample = copy.deepcopy(CODES_DATA["wrong_game_codes"])
    hub_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "")
    codes_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "codes")

    # 2a. Unlaunched fixture
    fix_unlaunched = {
        "game": "My Ramen Factory",
        "live": False,
        "redeem_ui_present": False,
        "updated": "2026-12-29",
        "codes": [],
        "expired": [],
        "wrong_game_codes": wrong_sample,
    }
    st_un = resolve_codes_state(fix_unlaunched, parse_iso_utc("2026-12-29T12:00:00Z"))
    assert st_un["state_mode"] == "unlaunched" and st_un["active_count"] == 0
    html_un_codes = build_codes(codes_page, st_un)
    assert "No codes released yet" in html_un_codes and "no visible Codes button" in html_un_codes

    # 2b. Active fixture (redeem_ui_present=True + review_by triggered + future code filtered out)
    fix_live = {
        "game": "My Ramen Factory",
        "live": True,
        "redeem_ui_present": True,
        "updated": "2027-01-05",
        "codes": [
            {"code": "RAMEN100K", "reward": "$500 Cash", "added": "2027-01-02", "expires_at": "2027-01-10T00:00:00Z", "review_by": "2027-01-04T00:00:00Z"},
            {"code": "FUTURE", "reward": "$999", "added": "2027-02-01"},
        ],
        "expired": [],
        "wrong_game_codes": wrong_sample,
    }
    st_active = resolve_codes_state(fix_live, parse_iso_utc("2027-01-05T00:00:00Z"))
    assert st_active["state_mode"] == "active" and st_active["active_count"] == 1 and st_active["needs_review"] == 1
    html_act_hub = build_hub(hub_page, st_active)
    html_act_codes = build_codes(codes_page, st_active)
    assert "RAMEN100K" in html_act_codes and "FUTURE" not in html_act_codes and "Needs re-check" in html_act_codes
    assert "No visible Codes HUD button" not in html_act_hub
    assert "0 active" not in html_act_codes.lower() and "no codes released yet" not in html_act_codes.lower()
    assert "no visible codes button on the live hud" not in html_act_codes.lower()

    # 2c. Live-zero with expired archive
    st_zero_exp = resolve_codes_state(fix_live, parse_iso_utc("2027-01-11T00:00:00Z"))
    assert st_zero_exp["state_mode"] == "live_zero" and st_zero_exp["active_count"] == 0 and len(st_zero_exp["expired"]) == 1
    html_ze_codes = build_codes(codes_page, st_zero_exp)
    assert "No active codes" in html_ze_codes and "RAMEN100K" in html_ze_codes

    # 2d. Live-zero with empty archive (both redeem_ui_present=True and False)
    fix_zero_empty = {
        "game": "My Ramen Factory",
        "live": True,
        "redeem_ui_present": True,
        "updated": "2027-01-05",
        "codes": [],
        "expired": [],
        "wrong_game_codes": wrong_sample,
    }
    st_zero_empty = resolve_codes_state(fix_zero_empty, parse_iso_utc("2027-01-05T00:00:00Z"))
    assert st_zero_empty["state_mode"] == "live_zero" and len(st_zero_empty["expired"]) == 0
    html_zempty_codes = build_codes(codes_page, st_zero_empty)
    html_zempty_hub = build_hub(hub_page, st_zero_empty)
    assert "previous code(s) expired" not in html_zempty_codes and "earlier code(s) are archived as expired" not in html_zempty_hub
    assert "Updated 2027-01-05 · Place" in html_zempty_codes and "Updated 2026-12-29 · Place" not in html_zempty_codes.split('<footer')[0]

    fix_zero_noui = copy.deepcopy(fix_zero_empty)
    fix_zero_noui["redeem_ui_present"] = False
    st_zero_noui = resolve_codes_state(fix_zero_noui, parse_iso_utc("2027-01-05T00:00:00Z"))
    html_znoui_codes = build_codes(codes_page, st_zero_noui)
    html_znoui_hub = build_hub(hub_page, st_zero_noui)
    assert "Code panel live" not in html_znoui_hub and "Open the in-game Codes panel" not in html_znoui_codes

    # 3. Verify Robux planner & Profit calculator truth tables
    plan_lobby1 = compute_robux_plan(["speed", "billboard"], 1, 1, 150)
    assert plan_lobby1 == {"global_cost": 75, "room_cost": 70, "total": 145, "count": 4, "remaining": 5}, plan_lobby1
    plan_all = compute_robux_plan(["speed", "rush", "billboard", "vip", "master-chef", "investor", "thief"], 8, 8, 1414)
    assert plan_all["total"] == 1414 and plan_all["count"] == 23 and plan_all["remaining"] == 0, plan_all

    prof_base = compute_profit_model(20.0, 6, 1.0, 60.0)
    assert prof_base == {"per_bowl": 20.0, "per_trip": 120.0, "bowls_needed": 3, "trips_needed": 1}, prof_base
    prof_lv1 = compute_profit_model(22.5, 8, 2.0, 560.0)
    assert prof_lv1 == {"per_bowl": 45.0, "per_trip": 360.0, "bowls_needed": 13, "trips_needed": 2}, prof_lv1

    print("build_my_ramen_factory.py --self-test PASS")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return
    as_of = parse_iso_utc(CODES_DATA["updated"] + "T12:00:00Z") if "--as-of-updated" in sys.argv else None
    outputs = build_all(as_of=as_of, write_files=True)
    print(f"Built {len(outputs)} My Ramen Factory pages.")


if __name__ == "__main__":
    main()
