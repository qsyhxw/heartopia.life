"""Build the Build a Secret Base GAME_HUB section on Heartopia.Life (stdlib-only)."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_PATH = ROOT / "data/build-a-secret-base-pages.json"
CODES_PATH = ROOT / "data/build-a-secret-base-codes.json"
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
        '<figure class="bsb-frame">'
        f"{img_tag(src, alt, loading=loading)}"
        f"<figcaption>{esc(caption)}</figcaption>"
        "</figure>"
    )


def ad_slot(slot_id: str) -> str:
    return f'<div id="{esc(slot_id)}" class="bsb-ad-slot"></div>'


def parse_utc_date(date_str: str) -> dt.date:
    return dt.date.fromisoformat(date_str[:10])


def filter_codes_state(codes_doc: dict, as_of: dt.date) -> dict:
    active = []
    expired = list(codes_doc.get("expired", []))
    for item in codes_doc.get("active", []):
        exp = item.get("expires_at")
        if exp and parse_utc_date(exp) < as_of:
            expired.append(item)
        else:
            active.append(item)
    review_by = codes_doc.get("review_by")
    needs_review = bool(review_by and as_of > parse_utc_date(review_by))
    return {
        "active": active,
        "expired": expired,
        "as_of": as_of.isoformat(),
        "needs_review": needs_review,
        "review_by": review_by or "",
    }


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in PAGES_DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    brand_img = img_tag("/assets/build-a-secret-base/promo/game-icon.webp", "", loading="eager")
    return (
        '<header class="bsb-header">'
        '<div class="bsb-wrap bsb-header-inner">'
        f'<a class="bsb-brand" href="{esc(PAGES_DATA["hub_url"])}">'
        f"{brand_img}"
        '<span class="bsb-brand-text">'
        f'<span class="bsb-brand-title">{esc(PAGES_DATA["brand_title"])}</span>'
        f'<span class="bsb-brand-sub">{esc(PAGES_DATA["subtitle"])}</span>'
        "</span></a>"
        '<button type="button" class="bsb-nav-toggle" aria-expanded="false" aria-controls="bsb-primary-nav">Menu</button>'
        f'<nav id="bsb-primary-nav" class="bsb-nav" aria-label="Build a Secret Base navigation">{"".join(nav_links)}</nav>'
        "</div></header>"
    )


def render_footer() -> str:
    # 5-block footer with 19 links (strictly within 15-25 links, includes /#more-games & /privacy/#build-a-secret-base)
    core_links = [
        ("/build-a-secret-base/", "Build a Secret Base Hub"),
        ("/build-a-secret-base/beginner-guide/", "Beginner Guide & Controls"),
        ("/build-a-secret-base/multiplayer-party-guide/", "Multiplayer & Party Co-op"),
        ("/build-a-secret-base/codes-and-free-rewards/", "Codes Status & Free Rewards"),
        ("/build-a-secret-base/bombs-and-upgrades/", "Bomb Shop & Digging Speed"),
    ]
    tool_links = [
        ("/build-a-secret-base/game-passes-calculator/", "All 18 Game Passes & Calculator"),
        ("/build-a-secret-base/game-passes-calculator/?preset=builder-bundle#pass-calculator", "Builder Bundle Savings Preset"),
        ("/build-a-secret-base/game-passes-calculator/?preset=solo-max#pass-calculator", "Solo Zero-Waste Pass Preset"),
        ("/build-a-secret-base/boat-dock-and-blueprints/", "Boat Dock & Off-Sale Blueprints"),
    ]
    update_links = [
        (u["href"], f'{u["date"]}: {u["title"]}') for u in PAGES_DATA["latest_updates"][:3]
    ]
    official_links = [
        (PAGES_DATA["roblox_url"], "Play Build a Secret Base on Roblox"),
        (PAGES_DATA["group_url"], "project #a Roblox Community"),
    ]

    def ul(items: list[tuple[str, str]], external: bool = False) -> str:
        lis = []
        for href, label in items:
            ext = ' target="_blank" rel="noopener noreferrer"' if external else ""
            lis.append(f'<li><a href="{esc(href)}"{ext}>{esc(label)}</a></li>')
        return f'<ul class="bsb-footer-list">{"".join(lis)}</ul>'

    return (
        '<footer class="site-footer">'
        '<div class="bsb-wrap">'
        '<div class="bsb-footer-grid">'
        '<div>'
        '<h2>Build a Secret Base Guide</h2>'
        '<p>Independent fan guide hosted on Heartopia.Life for Roblox experience Place ID 99114191936317 by project #a. Not affiliated with Roblox Corporation or project #a.</p>'
        f'<p>Verified for <strong>{esc(PAGES_DATA["version_label"])}</strong>.</p>'
        '</div>'
        '<div>'
        '<h3>Core Guides</h3>'
        f'{ul(core_links)}'
        '</div>'
        '<div>'
        '<h3>Tools &amp; Blueprints</h3>'
        f'{ul(tool_links)}'
        '</div>'
        '<div>'
        '<h3>Recent Updates &amp; Official</h3>'
        f'{ul(update_links)}'
        '<h3 style="margin-top:14px">Official Links</h3>'
        f'{ul(official_links, external=True)}'
        '</div>'
        '</div>'
        '<div class="bsb-footer-bar">'
        '<span>Part of Heartopia.Life Roblox Guides</span>'
        '<div class="bsb-footer-trust">'
        '<a href="/build-a-secret-base/about/">About</a>'
        '<a href="/build-a-secret-base/contact/">Contact</a>'
        '<a href="/privacy/#build-a-secret-base">Privacy Policy</a>'
        '<a href="/#more-games">More games</a>'
        '<a href="/games/">All games directory</a>'
        '</div></div></div></footer>'
    )


def render_breadcrumb(page: dict) -> tuple[str, dict]:
    items = [
        {"name": "Build a Secret Base", "url": SITE + PAGES_DATA["hub_url"]},
        {"name": page["h1"], "url": SITE + page["url"]},
    ]
    nav_html = (
        '<nav class="bsb-breadcrumb" aria-label="Breadcrumb">'
        f'<a href="{esc(PAGES_DATA["hub_url"])}">Build a Secret Base</a>'
        '<span aria-hidden="true">&rsaquo;</span>'
        f'<span>{esc(page["h1"])}</span>'
        '</nav>'
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx + 1, "name": it["name"], "item": it["url"]}
            for idx, it in enumerate(items)
        ],
    }
    return nav_html, ld


def render_action_strip(tiles: list[tuple[str, str, str]]) -> str:
    cards = []
    for title, sub, href in tiles:
        cards.append(
            f'<a class="bsb-action-tile" href="{esc(href)}">'
            f'<strong>{esc(title)}</strong>'
            f'<span>{esc(sub)}</span>'
            '</a>'
        )
    return f'<div class="bsb-action-strip" aria-label="Next step shortcuts">{"".join(cards)}</div>'


def render_faq(faqs: list[dict]) -> tuple[str, dict | None]:
    if not faqs:
        return "", None
    items_html = []
    ld_entities = []
    for item in faqs:
        q = item["q"]
        a = item["a"]
        items_html.append(
            '<details class="bsb-faq-item">'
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
        '<section id="faq" class="bsb-section">'
        "<h2>Frequently Asked Questions</h2>"
        f'<div class="bsb-faq-list">{"".join(items_html)}</div>'
        "</section>"
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": ld_entities,
    }
    return section_html, ld


def render_related(slugs: list[str]) -> str:
    by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    cards = []
    for sl in slugs:
        target = by_slug.get(sl)
        if not target:
            continue
        cards.append(
            f'<a class="bsb-related-card" href="{esc(target["url"])}">'
            f'<strong>{esc(target["h1"])}</strong>'
            f'<span>{esc(target["description"])}</span>'
            '</a>'
        )
    cards.append(
        f'<a class="bsb-related-card" href="{esc(PAGES_DATA["hub_url"])}">'
        '<strong>Build a Secret Base Guide Hub</strong>'
        '<span>Return to the main overview, live snapshot, and update log.</span>'
        '</a>'
    )
    return (
        '<section id="related-guides" class="bsb-section">'
        '<h2>Related Build a Secret Base Guides</h2>'
        f'<div class="bsb-related-grid">{"".join(cards[:4])}</div>'
        '</section>'
    )


def render_hub_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    snap = PAGES_DATA["stats_snapshot"]
    active_count = len(codes_state["active"])
    featured_cards = [c for c in PAGES_DATA["hub_cards"] if c.get("featured")]
    regular_cards = [c for c in PAGES_DATA["hub_cards"] if not c.get("featured")]

    def card_html(c: dict) -> str:
        cls = "bsb-entry-card is-featured" if c.get("featured") else "bsb-entry-card"
        return (
            f'<a class="{cls}" href="{esc(c["href"])}">'
            f'{img_tag(c["icon"], "", loading="eager" if c.get("featured") else "lazy")}'
            '<span class="bsb-entry-body">'
            f'<span class="bsb-entry-badge">{esc(c["badge"])}</span>'
            f'<span class="bsb-entry-title">{esc(c["title"])}</span>'
            f'<span class="bsb-entry-desc">{esc(c["desc"])}</span>'
            '</span></a>'
        )

    updates_html = []
    for u in PAGES_DATA["latest_updates"]:
        updates_html.append(
            '<article class="bsb-update-card">'
            f'<span class="bsb-update-date">{esc(u["date"])}</span>'
            f'<h3><a href="{esc(u["href"])}">{esc(u["title"])}</a></h3>'
            f'<p>{esc(u["summary"])}</p>'
            '</article>'
        )

    # Top 5 highest-value live passes preview table (data-driven from JSON)
    top_ids = ["speed", "builder-bot", "boat-dock", "2x-cash", "builder-bundle"]
    by_id = {p["id"]: p for p in PAGES_DATA["game_passes"]}
    preview_rows = []
    for pid in top_ids:
        gp = by_id[pid]
        preview_rows.append(
            '<tr>'
            f'<td><div class="bsb-entity-cell">{img_tag(gp["icon"], "", cls="bsb-icon-sm")}<strong>{esc(gp["name"])}</strong></div></td>'
            f'<td class="col-nowrap">R${gp["price"]}</td>'
            f'<td class="col-nowrap"><span class="bsb-pill">{esc(gp["tier"])}</span></td>'
            f'<td>{esc(gp["short_effect"])}</td>'
            '</tr>'
        )

    faq_html, faq_ld = render_faq(page["faqs"])

    hero_img = img_tag(
        "/assets/build-a-secret-base/promo/hero-island-bunker.webp",
        "Build a Secret Base split artwork showing a tropical island underground entrance on the left and a lit wood-beam bunker with a glowing swimming pool and gaming desk on the right",
        loading="eager",
    )

    body = (
        '<section class="bsb-hero">'
        '<div class="bsb-wrap bsb-hero-grid">'
        '<div>'
        '<div class="bsb-hero-eyebrow">'
        '<span class="bsb-hero-tag">UNOFFICIAL ROBLOX GUIDE</span>'
        f'<span>Roblox &middot; Free-to-Play &middot; by {esc(PAGES_DATA["developer"])}</span>'
        f'<span class="bsb-hero-date">Updated {esc(PAGES_DATA["updated_long"])}</span>'
        '</div>'
        f'<h1>{esc(page["h1"])}</h1>'
        '<p class="bsb-hero-lead">Dig underground on your island, haul 8-piece supply runs, and check every live Game Pass, 50-Gem Bomb stat, and PC hotkey.</p>'
        '<div class="bsb-hero-metrics">'
        f'<div class="bsb-metric"><strong>{active_count} Active</strong><span>Codes (No Box Yet)</span></div>'
        f'<div class="bsb-metric"><strong>{snap["for_sale_passes"]} Live / R${snap["total_for_sale_robux"]:,}</strong><span>Passes (+{snap["off_sale_passes"]} Off-Sale)</span></div>'
        f'<div class="bsb-metric"><strong>50 Gems</strong><span>Free 5-Stud Bomb</span></div>'
        f'<div class="bsb-metric"><strong>Save R${snap["builder_bundle_savings"]}</strong><span>Builder Bundle vs Parts</span></div>'
        '</div>'
        '<div class="bsb-hero-actions">'
        '<a class="bsb-btn bsb-btn-primary" href="/build-a-secret-base/game-passes-calculator/">Open Robux Pass Calculator</a>'
        '<a class="bsb-btn bsb-btn-outline" href="/build-a-secret-base/beginner-guide/">30-Min Beginner Playbook</a>'
        '</div>'
        '</div>'
        '<div class="bsb-hero-visual">'
        f'{hero_img}'
        '<div class="bsb-hero-cap">'
        f'<span>Place ID {esc(PAGES_DATA["place_id"])} &middot; {esc(snap["party_size"])} Player Parties</span>'
        f'<span>Jan 2, 2027 Snapshot: {esc(snap["playing"])} playing &middot; {esc(snap["visits"])} visits</span>'
        '</div></div></div></section>'
        '<div class="bsb-wrap bsb-hub-main">'
        '<section id="start-here" class="bsb-section" style="margin-top:0" data-hub-entries>'
        '<h2>Core Guides &amp; Interactive Tools</h2>'
        f'<div class="bsb-entries-featured">{"".join(card_html(c) for c in featured_cards)}</div>'
        f'<div class="bsb-entries-grid">{"".join(card_html(c) for c in regular_cards)}</div>'
        '</section>'
        f'{ad_slot("heartopia_in_content")}'
        '<section id="live-preview" class="bsb-preview-band">'
        '<div class="bsb-preview-head">'
        '<h2>Live Store Snapshot: Best-Value Passes &amp; Savings Check</h2>'
        '<a class="bsb-btn bsb-btn-secondary" href="/build-a-secret-base/game-passes-calculator/?status=live#pass-database">Filter all 12 live passes</a>'
        '</div>'
        '<p>Twelve Game Passes are live as of January 2, 2027 (total R$1,398). Buying <strong>Builder Bundle (R$349)</strong> instead of Turbo Tools + Infinite Storage + Timber Pro + Tile Pro separately (R$496) saves <strong>R$147</strong>, and avoids the 99 R$ Fast Builder overlap trap.</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th>Game Pass</th><th class="col-nowrap">Price</th><th class="col-nowrap">Tier</th><th>Verified Effect</th></tr></thead>'
        f'<tbody>{"".join(preview_rows)}</tbody>'
        '</table></div></section>'
        '<section id="latest-updates" class="bsb-section">'
        '<h2>Latest Verified Updates</h2>'
        f'<div class="bsb-updates-list">{"".join(updates_html)}</div>'
        '</section>'
        f'{ad_slot("heartopia_in_content_2")}'
        '<section id="about-game" class="bsb-section">'
        '<h2>How Build a Secret Base Works (Official Experience Facts)</h2>'
        '<div class="bsb-card-grid">'
        '<article class="bsb-card">'
        '<h3>Co-op Island Digging &amp; Building</h3>'
        '<p>Start in the Harbor lobby by claiming the free <strong>JOIN + LIKE ($100 + Class)</strong> bag, then launch a 1 to 4 player island run inside an 18-player server. Follow the numbered step bar to dig green target blocks, blast rock with 50-Gem Bombs, and haul Timber, Tiles, and Lights from beach pallets.</p>'
        '</article>'
        '<article class="bsb-card">'
        '<h3>Verify the Right Roblox Experience</h3>'
        f'<p>Several Roblox games share similar titles (such as <em>Secret Base Tycoon</em> or <em>Build a Base and Steal</em>). This wiki specifically covers <strong>Build a Secret Base</strong> by <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">project #a</a> on <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Roblox (Place ID 99114191936317)</a>.</p>'
        '</article>'
        '</div></section>'
        f'{ad_slot("heartopia_in_content_3")}'
        f'{faq_html}'
        '</div>'
    )

    schemas: list[dict] = [
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": page["title"],
            "url": SITE + page["url"],
            "description": page["description"],
        }
    ]
    if faq_ld:
        schemas.append(faq_ld)
    return body, schemas


def render_beginner_page(page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    controls_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(c["key"])}</strong></td><td>{esc(c["action"])}</td><td>{esc(c["note"])}</td></tr>'
        for c in PAGES_DATA["controls"]
    )
    steps_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(s["step"])}</strong></td><td><strong>{esc(s["name"])}</strong></td><td class="col-nowrap">{esc(s["mechanic"])}</td><td>{esc(s["detail"])}</td></tr>'
        for s in PAGES_DATA["build_steps"]
    )

    harbor_rows = "".join(
        f'<tr><td><strong>{esc(h["name"])}</strong></td><td>{esc(h["location"])}</td><td>{esc(h["function"])}</td></tr>'
        for h in PAGES_DATA["harbor_facilities"]
    )

    action_strip = render_action_strip([
        ("Multiplayer & Co-op", "Yellow 1/1 vs cyan 4-player pads", "/build-a-secret-base/multiplayer-party-guide/"),
        ("Check 0-Code Status", "40 Gems + $100 & Class freebies", "/build-a-secret-base/codes-and-free-rewards/"),
        ("Bomb Shop Guide", "2 timer ticks to 1st 50-Gem Bomb", "/build-a-secret-base/bombs-and-upgrades/"),
        ("Robux Pass Calculator", "Regional prices & overlap check", "/build-a-secret-base/game-passes-calculator/?preset=budget-starter#pass-calculator"),
    ])

    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; Updated {esc(PAGES_DATA["updated_long"])} &middot; {esc(PAGES_DATA["version_label"])}</span><span class="bsb-pill">Beginner Playbook</span></p>'
        '</div>'
        '<div class="bsb-answer-box">'
        '<p class="bsb-box-title">First 30 Minutes: 7-Step Starter Checklist</p>'
        '<ol class="bsb-step-list" style="margin-bottom:0">'
        '<li><strong>Claim the free Harbor bag first:</strong> Join the project #a Roblox community, like the game, and walk over the glowing <strong>JOIN + LIKE FREE ($100 + Class)</strong> bag on the beach before starting a run.</li>'
        '<li><strong>Check the Classes booth and launch a 1-4 player party:</strong> Step onto a yellow <strong>1/1</strong> pad for instant solo or a cyan <strong>0/4</strong> pad for co-op (see our <a href="/build-a-secret-base/multiplayer-party-guide/">Multiplayer &amp; Party Guide</a>), then ride the escape rowboat to your island.</li>'
        '<li><strong>Learn key V on PC (or Hold on mobile):</strong> First-person PC digging locks your cursor—tap <strong>V</strong> whenever you need to click Shop, Upgrades, Daily, or CLAIM!. Mobile players use the dedicated bottom-right <strong>Hold</strong> button and tap HUD menus directly.</li>'
        '<li><strong>Place Lights on Step 02 using cyan outlines:</strong> Grab up to 8 Lights from the beach crates and click each glowing cyan wall frame inside your entry tunnel.</li>'
        '<li><strong>Maximize the free 1:24 Builder Bot on Steps 03-04:</strong> Mine only blocks inside the green zone (<em>Follow the slope</em>, then <em>Hollow out the hall</em>) so your early free Builder Bot trial (~1:24) helps dig the entire slope. Skip the <strong>R (Skip step)</strong> Robux button early so you do not lose Cash ticks.</li>'
        '<li><strong>Turn your 40 starting Gems into a 50-Gem Bomb:</strong> New runs start with <strong>40 Gems</strong> and add <strong>+5 Gems</strong> per short timer cycle. After two ticks, press <strong>B &rarr; Bombs</strong>, buy a 5-stud Bomb for 50 Gems, equip key <strong>2</strong>, and blast Step 4 rock.</li>'
        '<li><strong>Hold Shift on 8-plank Timber runs:</strong> Default carry capacity is 8 units per trip (<em>Timber 0/8</em>). Sprint between beach supply pallets and underground rooms, then spend Cash under <strong>U (Upgrades)</strong>.</li>'
        '</ol>'
        '</div>'
        f'{action_strip}'
        '<nav class="bsb-toc" aria-label="On this page">'
        '<a href="#pc-controls">PC Controls &amp; HUD Keys</a>'
        '<a href="#harbor-lobby">Harbor &amp; Party Setup</a>'
        '<a href="#step-by-step">Steps 1-7 Walkthrough</a>'
        '<a href="#common-mistakes">Common Beginner Mistakes</a>'
        '<a href="#faq">FAQ</a>'
        '</nav>'
        '<section id="pc-controls" class="bsb-section">'
        '<h2>PC &amp; Mobile Controls + HUD Hotkeys</h2>'
        '<p>On PC, Build a Secret Base locks your mouse in first-person digging mode so you can aim cleanly at underground blocks—press <strong>V</strong> to toggle cursor lock anytime. On mobile touchscreens, use the dedicated bottom-right <strong>Hold</strong> button to swing your Pickaxe continuously and tap Shop, Upgrades, Daily, or Bomb shop directly without unlocking a cursor.</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th class="col-nowrap">Key</th><th>Action</th><th>Why It Matters</th></tr></thead>'
        f'<tbody>{controls_rows}</tbody>'
        '</table></div>'
        f'{figure_frame("/assets/build-a-secret-base/frames/step3-dig-slope-hud.webp", "Step 3 Follow the slope underground HUD showing green dig blocks, PC hotkeys B Shop, T Rewards, Shift Sprint, U Upgrades, V Unlock mouse, and 1-4 hotbar", "Step 3 (Follow the slope, 23%): underground HUD showing the bright green dig boundary, pickaxe, 1-4 hotbar, and PC hotkey labels (B, T, Shift, U, V).", loading="eager")}'
        '</section>'
        f'{ad_slot("heartopia_in_content")}'
        '<section id="harbor-lobby" class="bsb-section">'
        '<h2>Harbor Lobby Facilities, Leaderboards &amp; 1-4 Player Parties</h2>'
        '<p>Every session starts on the Harbor beach with <strong>40 Gems</strong> ready in your HUD. Before boarding the rowboat escape intro, visit the free reward bag and review every interactive zone in Harbor (for full squad role splits and pass sharing, open our <a href="/build-a-secret-base/multiplayer-party-guide/">Multiplayer &amp; Party Guide</a>):</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th>Harbor Zone</th><th>Where to Find It</th><th>What It Does</th></tr></thead>'
        f'<tbody>{harbor_rows}</tbody>'
        '</table></div>'
        '<div class="bsb-media-grid">'
        f'{figure_frame("/assets/build-a-secret-base/frames/harbor-party-lobby.webp", "Harbor lobby beach showing Shop and Classes booths, Infinite Storage display, Cash and Pieces leaderboards, and the green START NOW launch button", "Harbor lobby showing Shop and Classes booths, Cash and Pieces leaderboards, and the green START NOW launch pad.")}'
        f'{figure_frame("/assets/build-a-secret-base/frames/create-party-slots.webp", "Create Party modal popup displaying selectable 1, 2, 3, and 4 player buttons with a green Confirm button", "Create Party popup displaying selectable 1, 2, 3, and 4 player slots with a green Confirm button.")}'
        '</div>'
        '</section>'
        '<section id="step-by-step" class="bsb-section">'
        '<h2>Steps 1 to 7 Core Progression Loop</h2>'
        '<p>Every underground build follows an alternating cycle: excavate the green target volume, then haul supplies (Lights, Timber, or Tiles) from the surface beach pallets to fit pieces inside cyan outlines. Digging blocks awards small starter cash ticks (for example, +$9 to +$14 in early runs), while laying timber planks in later steps awards higher cash ticks (such as +$24 per placement in a sample Step 06 run).</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th class="col-nowrap">Stage</th><th>Objective</th><th class="col-nowrap">Mechanic</th><th>How to Clear Faster</th></tr></thead>'
        f'<tbody>{steps_rows}</tbody>'
        '</table></div>'
        '<div class="bsb-media-grid">'
        f'{figure_frame("/assets/build-a-secret-base/frames/step2-lights-placement.webp", "Step 02 underground tunnel placing Lights 2 of 8 into glowing cyan wireframe wall slots", "Step 02 underground tunnel showing the Lights 2/8 counter and cyan wireframe wall placement outlines.")}'
        f'{figure_frame("/assets/build-a-secret-base/frames/step7-collect-timber.webp", "Island beach supply pallets showing Collect timber prompt with Timber 0 of 8 counter next to white tile stacks and yellow light crates", "Island beach supply pallets showing Collect timber (Timber 0/8 counter) alongside white tile stacks and light crates.")}'
        '</div>'
        '</section>'
        f'{ad_slot("heartopia_in_content_2")}'
        '<section id="common-mistakes" class="bsb-section">'
        '<h2>5 Beginner Mistakes That Slow Down Your First Base</h2>'
        '<div class="bsb-card-grid">'
        '<article class="bsb-card"><h3>1. Mining Outside the Green Highlight</h3><p>Blocks outside the green target zone do not advance the top Step percentage bar. Keep your crosshair on green blocks during <em>Follow the slope</em> and <em>Hollow out the hall</em>.</p></article>'
        '<article class="bsb-card"><h3>2. Hoarding Free Gems Instead of Buying Bombs</h3><p>Your bottom-left Gems meter fills automatically while you play. Every 50 Gems buys a 5-stud Bomb in <a href="/build-a-secret-base/bombs-and-upgrades/">Shop &rarr; Bombs</a>, cutting Step 4 digging time dramatically.</p></article>'
        '<article class="bsb-card"><h3>3. Skipping the Free Harbor $100 + Class Pack</h3><p>Do not step onto a launch pad before grabbing the free community reward bag in the Harbor—starting with a Class and $100 lets you buy early upgrades faster.</p></article>'
        '<article class="bsb-card"><h3>4. Buying Fast Builder Alongside Turbo Tools</h3><p>Official Roblox pass rules apply only the highest speed multiplier per category. Check our <a href="/build-a-secret-base/game-passes-calculator/">Game Passes Calculator</a> before spending Robux so you never pay twice.</p></article>'
        '</div>'
        f'<p>Need the exact store link to join the right experience? Launch <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Build a Secret Base on Roblox (Place ID 99114191936317)</a>.</p>'
        '</section>'
        f'{ad_slot("heartopia_in_content_3")}'
        f'{faq_html}'
        f'{render_related(page["related"])}'
        '</div>'
    )
    schemas: list[dict] = [bc_ld]
    if faq_ld:
        schemas.append(faq_ld)
    return body, schemas


def render_codes_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    faq_html, faq_ld = render_faq(page["faqs"])
    active = codes_state["active"]
    expired = codes_state["expired"]

    if active:
        active_rows = "".join(
            '<tr>'
            f'<td class="col-nowrap"><code>{esc(c["code"])}</code></td>'
            f'<td>{esc(c["reward"])}</td>'
            f'<td class="col-nowrap">{esc(c.get("added", CODES_DATA["updated"]))}</td>'
            f'<td class="col-nowrap"><button type="button" class="bsb-btn bsb-btn-ghost" data-copy-code="{esc(c["code"])}">Copy</button></td>'
            '</tr>'
            for c in active
        )
    else:
        active_rows = (
            '<tr>'
            '<td class="col-nowrap"><strong>No active codes</strong></td>'
            '<td>No promo code box exists in the Harbor lobby or island HUD yet (verified against live Roblox description and gameplay HUD).</td>'
            f'<td class="col-nowrap">{esc(codes_state["as_of"])}</td>'
            '<td class="col-nowrap"><span class="bsb-pill bsb-pill-amber">0 Active</span></td>'
            '</tr>'
        )

    fake_rows = "".join(
        f'<tr><td class="col-nowrap"><code>{esc(m["code"])}</code></td><td class="col-nowrap"><strong>{esc(m["actual_game"])}</strong></td><td>{esc(m["why_invalid"])}</td></tr>'
        for m in CODES_DATA["misattributed_codes"]
    )
    free_rows = "".join(
        f'<tr><td><strong>{esc(r["name"])}</strong></td><td>{esc(r["reward"])}</td><td>{esc(r["where"])}</td><td>{esc(r["requirement"])}</td><td class="col-nowrap">{esc(r["repeatable"])}</td></tr>'
        for r in CODES_DATA["free_reward_channels"]
    )

    review_banner = ""
    if codes_state["needs_review"]:
        review_banner = (
            '<div class="bsb-callout-sand">'
            f'<strong>Scheduled re-check notice:</strong> The last manual code-box check was {esc(CODES_DATA["updated"])} (review window {esc(codes_state["review_by"])}). Check the official Roblox page below for any newly added code UI.'
            '</div>'
        )

    action_strip = render_action_strip([
        ("50-Gem Bomb Loop", "Spend free Gems on Step 4 Bombs", "/build-a-secret-base/bombs-and-upgrades/"),
        ("Beginner Controls", "Press V to unlock mouse & claim", "/build-a-secret-base/beginner-guide/#pc-controls"),
        ("Budget Pass Preset", "Speed (29 R$) + Bot (49 R$)", "/build-a-secret-base/game-passes-calculator/?preset=budget-starter#pass-calculator"),
        ("Jan 1 Boat Dock", "New 49 R$ content update", "/build-a-secret-base/boat-dock-and-blueprints/"),
    ])

    expired_html = ""
    if expired:
        exp_rows = "".join(
            f'<tr><td class="col-nowrap"><code>{esc(e["code"])}</code></td><td>{esc(e.get("reward", "Expired reward"))}</td><td class="col-nowrap">{esc(e.get("expires_at", "Expired"))}</td></tr>'
            for e in expired
        )
        expired_html = (
            '<section id="expired-codes" class="bsb-section">'
            '<h2>Expired Build a Secret Base Codes</h2>'
            '<div class="bsb-table-wrap"><table class="bsb-table">'
            '<thead><tr><th>Code</th><th>Previous Reward</th><th class="col-nowrap">Expired</th></tr></thead>'
            f'<tbody>{exp_rows}</tbody></table></div></section>'
        )

    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; {len(active)} active codes &middot; Updated {esc(PAGES_DATA["updated_long"])}</span><span class="bsb-pill bsb-pill-amber">No Code Box Yet</span></p>'
        '</div>'
        f'{review_banner}'
        '<div class="bsb-answer-box">'
        f'<p><strong>{esc(CODES_DATA["status_headline"])}.</strong> {esc(CODES_DATA["status_detail"])} Instead of wasting time on misattributed codes from other games, claim the <strong>JOIN + LIKE FREE ($100 + Class)</strong> Harbor reward and farm free passive Gems for 50-Gem Bombs.</p>'
        '<div class="bsb-table-wrap" style="margin-bottom:0"><table class="bsb-table">'
        '<thead><tr><th class="col-nowrap">Code</th><th>Verified Status / Reward</th><th class="col-nowrap">Checked</th><th class="col-nowrap">Action</th></tr></thead>'
        f'<tbody>{active_rows}</tbody>'
        '</table></div>'
        '</div>'
        f'{action_strip}'
        '<nav class="bsb-toc" aria-label="On this page">'
        '<a href="#fake-codes">Why SECRETBASE Fails</a>'
        '<a href="#free-rewards">7 Real Free Reward Channels</a>'
        '<a href="#how-to-claim">How to Claim Harbor Freebies</a>'
        '<a href="#official-tracking">Where Official Codes Will Appear</a>'
        '<a href="#faq">FAQ</a>'
        '</nav>'
        '<section id="fake-codes" class="bsb-section">'
        '<h2>Misattributed Codes Warning (Different Roblox Games)</h2>'
        '<p>Search results frequently mix up <strong>Build a Secret Base</strong> by project #a (Place ID <code>99114191936317</code>) with older Roblox titles that share the phrase &ldquo;secret base.&rdquo; Every code listed below belongs to a different game and cannot be redeemed here:</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th class="col-nowrap">Misattributed Code</th><th class="col-nowrap">Actual Roblox Game</th><th>Why It Does Not Work Here</th></tr></thead>'
        f'<tbody>{fake_rows}</tbody>'
        '</table></div>'
        '</section>'
        f'{ad_slot("heartopia_in_content")}'
        '<section id="free-rewards" class="bsb-section">'
        '<h2>7 Free Reward Channels That Actually Work Right Now</h2>'
        '<p>Even without a promo code menu, free-to-play builders can stack seven verified zero-Robux reward and update channels from minute one—starting with the <strong>40 Gems</strong> already waiting in your Harbor HUD:</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th>Source</th><th>Reward</th><th>Location</th><th>How to Unlock</th><th class="col-nowrap">Cadence</th></tr></thead>'
        f'<tbody>{free_rows}</tbody>'
        '</table></div>'
        f'{figure_frame("/assets/build-a-secret-base/frames/harbor-free-join-reward.webp", "Harbor beach showing the glowing JOIN + LIKE FREE $100 + CLASS reward bag, Daily crate icon, Classes button, and 0/4 Create a Party pads", "Harbor beach showing the JOIN + LIKE FREE ($100 + CLASS) reward bag, Daily crate icon, Classes button, and 0/4 party pads.", loading="eager")}'
        '</section>'
        f'{ad_slot("heartopia_in_content_2")}'
        '<section id="how-to-claim" class="bsb-section">'
        '<h2>How to Claim Every Free Reward in 2 Minutes</h2>'
        '<ol class="bsb-step-list">'
        f'<li><strong>Join the developer group and like the game:</strong> Open the <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">project #a Roblox community (Group ID 855317224)</a>, click Join, and leave a thumbs-up on the official experience page.</li>'
        '<li><strong>Touch the glowing reward bag in Harbor:</strong> Rejoin or spawn in the Harbor lobby and stand on the yellow circle under <strong>JOIN + LIKE FREE! $100 + CLASS</strong> beside the party pads.</li>'
        '<li><strong>Open Daily &amp; Rewards with key T:</strong> On PC, press <strong>V</strong> to unlock your cursor first if you are already on the island, then press <strong>T</strong> (or click the crate icon) to collect your Daily reward.</li>'
        '<li><strong>Click the hourglass CLAIM! badge while building:</strong> Keep an eye on the left-side hourglass timer; whenever it flashes green <strong>CLAIM!</strong>, tap <strong>V</strong> and claim free Gems and Cash.</li>'
        '</ol>'
        f'{figure_frame("/assets/build-a-secret-base/frames/step6-timber-floor-cash.webp", "Step 06 underground floor placement showing the green hourglass CLAIM reward badge on the top left alongside Gems and Cash counters", "Step 06 underground floor placement showing the green hourglass CLAIM! badge, Timber 0/8 bar, and +$24 cash sample.")}'
        '</section>'
        f'{expired_html}'
        '<section id="official-tracking" class="bsb-section">'
        '<h2>Where New Official Codes Will Be Posted</h2>'
        f'<p>If project #a adds a code redemption menu in an upcoming patch, official codes will appear on the <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Build a Secret Base Roblox experience page</a> and the project #a community shout. We track the official Roblox Games API description for Universe ID <code>10790356186</code> daily and will convert the top table into one-click Copy buttons as soon as a real code launches.</p>'
        '</section>'
        f'{ad_slot("heartopia_in_content_3")}'
        f'{faq_html}'
        f'{render_related(page["related"])}'
        '</div>'
    )
    schemas: list[dict] = [bc_ld]
    if faq_ld:
        schemas.append(faq_ld)
    return body, schemas


def render_passes_calculator_page(page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    live_passes = [p for p in PAGES_DATA["game_passes"] if p["for_sale"]]
    off_sale_passes = [p for p in PAGES_DATA["game_passes"] if not p["for_sale"]]
    tier_order = {"S": 1, "A": 2, "B": 3, "C": 4}

    preset_btns = "".join(
        f'<button type="button" class="bsb-preset-btn" data-calc-preset="{esc(pr["id"])}">{esc(pr["label"])}</button>'
        for pr in PAGES_DATA["presets"]
    )
    check_items = "".join(
        '<label class="bsb-pass-option">'
        f'<input type="checkbox" name="bsb-pass" value="{esc(gp["id"])}">'
        f'{img_tag(gp["icon"], "", cls="bsb-icon-sm")}'
        '<span class="bsb-pass-option-info">'
        f'<strong>{esc(gp["name"])}</strong>'
        f'<span>R${gp["price"]} &middot; {esc(gp["cat_label"])}</span>'
        '</span></label>'
        for gp in live_passes
    )

    live_rows = []
    for gp in live_passes:
        rank = tier_order.get(gp["tier"], 9)
        bundle_tag = "In Builder Bundle" if gp["included_in_bundle"] else ("4-in-1 Bundle" if gp["id"] == "builder-bundle" else "Standalone")
        live_rows.append(
            f'<tr id="pass-{esc(gp["id"])}" data-slug="{esc(gp["id"])}" data-name="{esc(gp["name"])}" '
            f'data-cat="{esc(gp["category"])}" data-status="live" data-price="{gp["price"]}" data-rank="{rank}">'
            f'<td><div class="bsb-entity-cell">{img_tag(gp["icon"], "", cls="bsb-icon-sm")}<div><strong>{esc(gp["name"])}</strong><br><span style="font-size:0.78rem;color:var(--muted)">{esc(bundle_tag)}</span></div></div></td>'
            f'<td class="col-nowrap"><strong>R${gp["price"]}</strong></td>'
            f'<td class="col-nowrap"><span class="bsb-pill">{esc(gp["cat_label"])}</span></td>'
            f'<td class="col-nowrap"><span class="bsb-pill bsb-pill-ok">{esc(gp["tier"])}</span></td>'
            f'<td>{esc(gp["short_effect"])}</td>'
            f'<td>{esc(gp["advice"])}</td>'
            '</tr>'
        )
    live_rows.append('<tr data-empty-row hidden><td colspan="6">No live Game Passes match your current filter. Click Reset filters to show all 12 live passes.</td></tr>')

    off_sale_rows = []
    for gp in off_sale_passes:
        icon_cell = (
            img_tag(gp["icon"], "", cls="bsb-icon-sm")
            if gp["icon"]
            else '<span class="bsb-icon-badge" aria-hidden="true">API</span>'
        )
        off_sale_rows.append(
            f'<tr id="pass-{esc(gp["id"])}">'
            f'<td><div class="bsb-entity-cell">{icon_cell}<strong>{esc(gp["name"])}</strong></div></td>'
            f'<td class="col-nowrap"><span class="bsb-pill bsb-pill-bad">{esc(gp["tier"])}</span></td>'
            f'<td class="col-nowrap">{esc(gp["cat_label"])}</td>'
            f'<td>{esc(gp["official_desc"])}</td>'
            f'<td>{esc(gp["advice"])}</td>'
            '</tr>'
        )

    timed_rows = "".join(
        f'<tr><td><strong>{esc(tb["name"])}</strong></td><td class="col-nowrap">{esc(tb["observed_price"])}</td>'
        f'<td class="col-nowrap">{esc(tb["duration"])}</td><td>{esc(tb["permanent_alt"])}</td><td>{esc(tb["break_even"])}</td></tr>'
        for tb in PAGES_DATA["timed_boosts"]
    )
    regional_rows = "".join(
        f'<tr><td><strong>{esc(rp["item"])}</strong></td><td class="col-nowrap">{esc(rp["api_price"])}</td>'
        f'<td>{esc(rp["observed_ingame"])}</td><td>{esc(rp["note"])}</td></tr>'
        for rp in PAGES_DATA["regional_pricing_examples"]
    )

    action_strip = render_action_strip([
        ("Budget Starter (78 R$)", "Pre-load Speed + Builder Bot", "/build-a-secret-base/game-passes-calculator/?preset=budget-starter#pass-calculator"),
        ("Solo Max (576 R$)", "Zero-overlap endgame combo", "/build-a-secret-base/game-passes-calculator/?preset=solo-max#pass-calculator"),
        ("Co-op Pass Sharing", "Which passes share with friends", "/build-a-secret-base/multiplayer-party-guide/#pass-sharing"),
        ("Regional & Timed ROI", "Why in-game prices can look lower", "#regional-and-timed"),
    ])

    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; 12 Live Passes (R$1,398) + 6 Off-Sale &middot; Updated {esc(PAGES_DATA["updated_long"])}</span><span class="bsb-pill bsb-pill-ok">Zero-Storage Tool</span></p>'
        '</div>'
        '<div class="bsb-answer-box">'
        '<p><strong>Short answer:</strong> If you spend under 100 Robux, buy <strong>Speed (29 R$) + Builder Bot (49 R$)</strong> for 78 R$ total. If you want faster tools and no 8-item backpack cap, buy <strong>Builder Bundle (349 R$)</strong> before any of its 4 separate passes (496 R$ standalone, saving <strong>R$147</strong>), and skip <strong>Fast Builder (99 R$)</strong> because 3x Turbo Tools overrides 2x speed without stacking.</p>'
        '</div>'
        f'{action_strip}'
        '<section id="pass-calculator" class="bsb-section">'
        '<h2>Interactive Robux Savings &amp; Overlap Calculator</h2>'
        '<div class="bsb-calc-panel">'
        f'<div class="bsb-preset-row" aria-label="Recommended presets">{preset_btns}</div>'
        '<div class="bsb-calc-grid">'
        '<div>'
        '<h3 style="margin-top:0">1. Select Live Game Passes (12 For Sale)</h3>'
        f'<div class="bsb-pass-checks">{check_items}</div>'
        '</div>'
        '<aside class="bsb-calc-summary" aria-live="polite">'
        '<h3>2. Live Total &amp; Overlap Audit</h3>'
        '<div class="bsb-stat-pair">'
        '<div class="bsb-stat-box"><span class="lbl">Selected Cost</span><span id="calc-total-robux" class="val">R$ 349</span></div>'
        '<div class="bsb-stat-box"><span class="lbl">Optimal Zero-Waste</span><span id="calc-optimal-robux" class="val">R$ 349</span></div>'
        '</div>'
        '<div id="calc-alerts" class="bsb-calc-alerts"></div>'
        '<div class="bsb-roi-inputs">'
        '<label>Base Cash / Action ($)<input id="calc-base-payout" type="number" min="1" max="500" value="14"></label>'
        '<label>Work Actions / Run<input id="calc-actions-count" type="number" min="1" max="10000" value="100"></label>'
        '</div>'
        '<div id="calc-roi-output" class="bsb-roi-out"></div>'
        '<div class="bsb-share-row">'
        '<button type="button" id="calc-share-btn" class="bsb-share-btn">Copy Share Link</button>'
        '<button type="button" id="calc-reset-btn" class="bsb-reset-btn">Clear</button>'
        '</div>'
        '<div id="calc-share-status" class="bsb-share-status" aria-live="polite"></div>'
        '</aside>'
        '</div></div>'
        '</section>'
        f'{ad_slot("heartopia_in_content")}'
        '<section id="pass-database" class="bsb-section">'
        '<h2>All 12 Live Game Passes (Searchable Database)</h2>'
        '<p>Data: Roblox Game Passes API for Universe ID <code>10790356186</code> (live store export). All 12 live rows use their official in-game pass badges and exact store pricing.</p>'
        '<div class="bsb-filter-bar">'
        '<div class="bsb-field"><label for="bsb-pass-q">Search pass or perk</label><input id="bsb-pass-q" type="search" placeholder="e.g., reach, boat, 3x, cash" data-filter-search="passes"></div>'
        '<div class="bsb-field"><label for="bsb-pass-cat">Category</label><select id="bsb-pass-cat" data-filter-cat="passes">'
        '<option value="all">All categories (12)</option>'
        '<option value="bundle">4-in-1 Bundle (1)</option>'
        '<option value="mobility">Mobility (1)</option>'
        '<option value="automation">Automation (1)</option>'
        '<option value="storage">Carry Capacity (1)</option>'
        '<option value="speed">Build Speed (4)</option>'
        '<option value="cash">Cash &amp; Economy (3)</option>'
        '<option value="blueprint">Blueprint / Content (1)</option>'
        '</select></div>'
        '<div class="bsb-field"><label for="bsb-pass-sort">Sort by</label><select id="bsb-pass-sort" data-filter-sort="passes">'
        '<option value="tier">Recommended Tier (S-C)</option>'
        '<option value="price-asc">Price: Low to High</option>'
        '<option value="price-desc">Price: High to Low</option>'
        '<option value="name-asc">Name: A-Z</option>'
        '</select></div>'
        '<div class="bsb-field"><label>&nbsp;</label><button type="button" class="bsb-btn bsb-btn-ghost" data-filter-reset="passes">Reset filters</button></div>'
        '</div>'
        '<div class="bsb-filter-meta"><span data-filter-count="passes" aria-live="polite">Showing 12 of 12 entries</span><span>Formula: Builder Bundle Parts (149+199+49+99 = R$496) &minus; R$349 = R$147 saved</span></div>'
        '<p class="bsb-table-hint">Swipe horizontally to view all columns on mobile.</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table" data-filter-table="passes">'
        '<thead><tr><th>Game Pass</th><th class="col-nowrap">Price</th><th class="col-nowrap">Category</th><th class="col-nowrap">Tier</th><th>Official Effect</th><th>Buying Verdict</th></tr></thead>'
        f'<tbody>{"".join(live_rows)}</tbody>'
        '</table></div>'
        '</section>'
        f'{ad_slot("heartopia_in_content_2")}'
        '<section id="off-sale-passes" class="bsb-section">'
        '<h2>6 Off-Sale Pass Records in the Roblox API</h2>'
        '<p>Older external tracker snapshots still quote R$1,548 total because they listed <strong>Deep Sea Vault</strong> at 199 R$ while omitting <strong>Boat Dock</strong> (49 R$). In the January 2, 2027 Roblox API snapshot, Boat Dock is live and six pass records are marked <code>isForSale: false</code>:</p>'
        '<p class="bsb-table-hint">Swipe horizontally to view all columns on mobile.</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th>Pass Name</th><th class="col-nowrap">Status</th><th class="col-nowrap">Category</th><th>Official API Description</th><th>Current Alternative</th></tr></thead>'
        f'<tbody>{"".join(off_sale_rows)}</tbody>'
        '</table></div>'
        f'<p>Want details on how the live Boat Dock and off-sale blueprints work in co-op? Read our <a href="/build-a-secret-base/boat-dock-and-blueprints/">Boat Dock &amp; Blueprints Guide</a>, check the <a href="/build-a-secret-base/multiplayer-party-guide/#pass-sharing">Co-op Pass Sharing Matrix</a>, or verify live store tags on <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Roblox</a>.</p>'
        '</section>'
        '<section id="regional-and-timed" class="bsb-section">'
        '<h2>Observed In-Game Pricing &amp; Timed Boosts vs Permanent Passes</h2>'
        '<p>Two common surprises catch players off guard in-game: observed HUD prompts can show different Robux prices than the global Roblox API base price (possibly due to Roblox regional pricing or in-game dynamic offers), and temporary single-run boosts (like 15-minute 3x digging or step skips) cost more than permanent passes if you play multiple islands.</p>'
        '<h3>Observed In-Game HUD Prompts vs API Base Prices</h3>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th>Item</th><th class="col-nowrap">Roblox API Base Price</th><th>Observed In-Game Prompt</th><th>What to Check Before Buying</th></tr></thead>'
        f'<tbody>{regional_rows}</tbody>'
        '</table></div>'
        '<h3>Timed Single-Run Boosts vs Permanent Pass Break-Even</h3>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th>Timed Option</th><th class="col-nowrap">Observed Cost</th><th class="col-nowrap">Duration</th><th>Permanent Alternative</th><th>Break-Even Verdict</th></tr></thead>'
        f'<tbody>{timed_rows}</tbody>'
        '</table></div>'
        '</section>'
        f'{ad_slot("heartopia_in_content_3")}'
        f'{faq_html}'
        f'{render_related(page["related"])}'
        '</div>'
    )

    web_app_ld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Build a Secret Base Game Pass Savings Calculator",
        "url": SITE + page["url"],
        "applicationCategory": "GameApplication",
        "operatingSystem": "Web",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }
    schemas: list[dict] = [bc_ld, web_app_ld]
    if faq_ld:
        schemas.append(faq_ld)
    return body, schemas


def render_bombs_page(page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    bomb_rows = "".join(
        f'<tr id="bomb-{esc(b["id"])}">'
        f'<td><strong>{esc(b["name"])}</strong></td>'
        f'<td class="col-nowrap">{esc(b["hotbar_slot"])}</td>'
        f'<td class="col-nowrap">{b["radius_studs"]} studs</td>'
        f'<td class="col-nowrap">{esc(b["area_ratio_str"])}</td>'
        f'<td class="col-nowrap"><strong>{esc(b["cost_text"])}</strong></td>'
        f'<td>{esc(b["best_for"])}</td>'
        f'<td>{esc(b["verdict"])}</td>'
        '</tr>'
        for b in PAGES_DATA["bombs"]
    )

    action_strip = render_action_strip([
        ("Free Gems Sources", "Hourglass + passive Gems timer", "/build-a-secret-base/codes-and-free-rewards/#free-rewards"),
        ("Steps 1-7 Order", "Where to detonate Step 4 Bombs", "/build-a-secret-base/beginner-guide/#step-by-step"),
        ("Pass Calculator", "Compare Turbo Tools vs Nuke", "/build-a-secret-base/game-passes-calculator/?preset=builder-bundle#pass-calculator"),
        ("Boat Dock Tunnel", "Digging to the ocean in Jan 1", "/build-a-secret-base/boat-dock-and-blueprints/"),
    ])

    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; Updated {esc(PAGES_DATA["updated_long"])} &middot; {esc(PAGES_DATA["version_label"])}</span><span class="bsb-pill">Bomb Shop &amp; Digging</span></p>'
        '</div>'
        '<div class="bsb-answer-box">'
        '<p class="bsb-box-title">Bomb Shop Stats &amp; Blast Area Comparison</p>'
        '<p><strong>Best F2P play:</strong> Press <strong>B</strong> &rarr; <strong>Bombs</strong> and buy the standard <strong>5-stud Bomb for 50 free Gems</strong> as soon as you reach Step 4 (<em>Hollow out the hall</em>). Never spend 199 Robux on a single-use Nuke when permanent Infinite Storage costs the exact same 199 Robux.</p>'
        '<div class="bsb-table-wrap" style="margin-bottom:0"><table class="bsb-table">'
        '<thead><tr><th>Explosive</th><th class="col-nowrap">Hotbar</th><th class="col-nowrap">Radius</th><th class="col-nowrap">Area Ratio (r&sup2;/25)</th><th class="col-nowrap">Cost</th><th>Best Use Case</th><th>Verdict</th></tr></thead>'
        f'<tbody>{bomb_rows}</tbody>'
        '</table></div>'
        '</div>'
        f'{action_strip}'
        '<nav class="bsb-toc" aria-label="On this page">'
        '<a href="#bomb-shop-ui">How Bomb Shop Works</a>'
        '<a href="#gem-bomb-cycle">40 Starting Gems &amp; Free OP Drill</a>'
        '<a href="#step4-excavation">Step 4 Hollow Out the Hall Strategy</a>'
        '<a href="#carry-bottleneck">Solving the 8-Item Carry Bottleneck</a>'
        '<a href="#upgrades-priority">Upgrade &amp; Tool Priority</a>'
        '<a href="#faq">FAQ</a>'
        '</nav>'
        '<section id="bomb-shop-ui" class="bsb-section">'
        '<h2>How the Bomb Shop Works (50 Gems vs Robux)</h2>'
        '<p>Opening the Shop menu (key <strong>B</strong>) reveals three tabs: <strong>Perks</strong>, <strong>Cash</strong>, and <strong>Bombs</strong>. Every explosive follows the exact same usage rule printed at the top right of the menu: <em>Equip one and click the dig face</em>.</p>'
        f'{figure_frame("/assets/build-a-secret-base/frames/bomb-shop-menu.webp", "In-game SHOP Bombs tab listing Bomb 5 stud radius for 50 gems, Golden Bomb 8 stud radius for 19 Robux, and Nuke 14 stud radius for 199 Robux", "SHOP -> Bombs tab showing Bomb (5 stud radius, 50 gems, Owned 2), Golden Bomb (8 stud radius, 19 Robux, Owned 0), and Nuke (14 stud radius, 199 Robux, Owned 0).", loading="eager")}'
        '<p>By geometric cross-sectional blast area (proportional to radius squared, <code>r&sup2; / 25</code>), a Golden Bomb has a <strong>2.56x</strong> cross-section ratio (64 vs 25) and a Nuke has a <strong>7.84x</strong> cross-section ratio (196 vs 25)&mdash;actual blocks cleared per detonation still depend on tunnel walls and remaining target blocks. Because passive Gems regenerate automatically during normal play, chaining 50-Gem Bombs gives repeatable free excavation across every island run.</p>'
        '</section>'
        '<section id="gem-bomb-cycle" class="bsb-section">'
        '<h2>40 Starting Gems, +5 Timer &amp; Timed Boost Math</h2>'
        '<p>You do not have to grind from zero Gems for your first explosive. Fresh sessions spawn in Harbor with <strong>40 Gems</strong>, and the bottom-left island Gems bar automatically pays <strong>+5 Gems</strong> per short countdown cycle—meaning just two passive ticks (plus any Playtime Hourglass <strong>CLAIM!</strong> chest) unlock your first <strong>50-Gem Bomb</strong> right as Step 4 opens.</p>'
        '<p>During early excavation, you will also spot timed boost prompts such as the underground <strong>OP DRILL</strong> trial countdown (0:47 observed), <strong>OP Drill 15 SEC (3 R$, Ends on leave)</strong>, and <strong>Dig 3x faster (15 min, 9 R$)</strong>. Always use the free trial and 50-Gem Bombs first; buying 17 timed 9 R$ boosts (153 R$) already exceeds permanent <strong>Turbo Tools (149 R$)</strong>, which covers digging, fitting, and sawing permanently.</p>'
        f'{figure_frame("/assets/build-a-secret-base/frames/mobile-coop-digging.webp", "First-person mobile Step 04 view with one visible teammate by the green dig blocks, showing the +5 Gems countdown bar at 81 Gems, Bomb shop 50 gems wall sign, OP Drill 15 SEC 3 Robux prompt, Skip step 19 Robux, and bottom-right Hold button", "First-person mobile Step 04 view with one visible teammate (@hazez756), showing the +5 Gems countdown bar (81 Gems), Bomb shop 50 gems sign, OP Drill 15 SEC (3 R$, Ends on leave) prompt, and Hold dig button.")}'
        '</section>'
        f'{ad_slot("heartopia_in_content")}'
        '<section id="step4-excavation" class="bsb-section">'
        '<h2>Step 4 Strategy: Clearing &ldquo;Hollow Out the Hall&rdquo; Fast</h2>'
        '<p>Step 03 (<em>Follow the slope</em>) is narrow enough to clear smoothly with your starter Pickaxe, especially while the timed free <strong>Builder Bot</strong> assists nearby. Step 04 (<em>Hollow out the hall</em>) opens into a much wider subterranean chamber where hand-mining slows down sharply. Save your passive Gems from Steps 1-3, buy 1 to 2 standard Bombs at the start of Step 4, equip slot <strong>2</strong>, and detonate directly against the center of the green dig face so the full 5-stud radius hits target blocks.</p>'
        f'{figure_frame("/assets/build-a-secret-base/frames/step4-hollow-hall-drill.webp", "Step 4 Hollow out the hall underground cavern at 41 percent showing the pickaxe, 4-slot bomb hotbar, OP DRILL 0:47 overlay, Infinite Storage prompt, and Builder Bot timer", "Step 4 (Hollow out the hall, 41%): underground chamber showing the pickaxe, 4-slot bomb hotbar, OP DRILL 0:47 prompt, and Builder Bot timer.")}'
        '</section>'
        f'{ad_slot("heartopia_in_content_2")}'
        '<section id="carry-bottleneck" class="bsb-section">'
        '<h2>Beating the 8-Item Supply Carry Bottleneck (Steps 5-7+)</h2>'
        '<p>Once excavation finishes, your main slowdown shifts from digging speed to walking back and forth between the beach pallets and underground rooms. Base carry capacity is <strong>8 units per trip</strong> (shown at the bottom bar as <code>Lights 0/8</code> or <code>Timber 0/8</code>).</p>'
        '<div class="bsb-card-grid">'
        '<article class="bsb-card"><h3>Free-to-Play Countermeasures</h3><p>Hold <strong>Shift</strong> on every return trip, dig clean straight stairs on Step 03 so you never snag on rock lips while sprinting, and split roles in a 2-4 player party so one player focuses on digging while teammates haul Timber and Tiles.</p></article>'
        '<article class="bsb-card"><h3>Permanent Paid Upgrades (Best Order)</h3><p>1. <strong>Speed (29 R$)</strong> gives +40% walk speed even while carrying supplies.<br>2. <strong>Builder Bot (49 R$)</strong> automates nearby digging, sawing, and fitting.<br>3. <strong>Builder Bundle (349 R$)</strong> combines Infinite Storage (carry the entire step in one trip) with 3x Turbo Tools, Timber Pro (+4 studs reach), and Tile Pro (+6 studs reach).</p></article>'
        '</div>'
        f'{figure_frame("/assets/build-a-secret-base/frames/builder-bot-island-pallets.webp", "Island shoreline showing the yellow Builder Bot working beside timber and tile supply pallets with the V Unlock mouse prompt on the bottom right", "Island shoreline showing the yellow Builder Bot beside stacked timber and tile pallets, Pickaxe reticle, Step 04 bar, and V Unlock mouse HUD.")}'
        '</section>'
        '<section id="upgrades-priority" class="bsb-section">'
        '<h2>Upgrade &amp; Tool Priority Checklist</h2>'
        '<ol class="bsb-step-list">'
        '<li><strong>Spend Cash in U (Upgrades) first:</strong> Reinvest your early digging and timber-fitting Cash before saving for cosmetics so each manual swing clears faster.</li>'
        '<li><strong>Spend Gems exclusively on 50-Gem Bombs during big dig steps:</strong> Keep at least 50 Gems ready whenever a new chamber step unlocks.</li>'
        '<li><strong>Skip timed Robux boosters and Nukes:</strong> Timed 15-minute boosts and 199 R$ Nukes expire after one run. Check exact permanent alternatives in our <a href="/build-a-secret-base/game-passes-calculator/">Game Passes Savings Calculator</a>.</li>'
        '</ol>'
        '</section>'
        f'{ad_slot("heartopia_in_content_3")}'
        f'{faq_html}'
        f'{render_related(page["related"])}'
        '</div>'
    )
    schemas: list[dict] = [bc_ld]
    if faq_ld:
        schemas.append(faq_ld)
    return body, schemas


def render_boat_dock_page(page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    target_ids = ["boat-dock", "deep-sea-vault", "bigger-lobby", "supply-drone", "royal-vault", "neon-arcade", "op-drill"]
    by_id = {p["id"]: p for p in PAGES_DATA["game_passes"]}
    rows = []
    for pid in target_ids:
        gp = by_id[pid]
        status_cls = "bsb-pill-ok" if gp["for_sale"] else "bsb-pill-bad"
        status_txt = f'Live (R${gp["price"]})' if gp["for_sale"] else gp["tier"]
        icon_html = img_tag(gp["icon"], "", cls="bsb-icon-sm") if gp["icon"] else '<span class="bsb-icon-badge" aria-hidden="true">API</span>'
        rows.append(
            f'<tr>'
            f'<td><div class="bsb-entity-cell">{icon_html}<strong>{esc(gp["name"])}</strong></div></td>'
            f'<td class="col-nowrap"><span class="bsb-pill {status_cls}">{esc(status_txt)}</span></td>'
            f'<td class="col-nowrap">{esc(gp["cat_label"])}</td>'
            f'<td>{esc(gp["official_desc"])}</td>'
            '</tr>'
        )

    action_strip = render_action_strip([
        ("Co-op + Boat Dock Preset", "127 R$ group setup in calculator", "/build-a-secret-base/game-passes-calculator/?preset=coop-sea#pass-calculator"),
        ("All 12 Live Passes", "Full price & overlap database", "/build-a-secret-base/game-passes-calculator/#pass-database"),
        ("Beginner Steps 1-7", "How co-op island runs work", "/build-a-secret-base/beginner-guide/#harbor-lobby"),
        ("Codes & Freebies", "0 active codes + $100 free bag", "/build-a-secret-base/codes-and-free-rewards/"),
    ])

    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; Updated {esc(PAGES_DATA["updated_long"])} &middot; {esc(PAGES_DATA["version_label"])}</span><span class="bsb-pill bsb-pill-ok">Jan 1 Boat Dock Live</span></p>'
        '</div>'
        '<div class="bsb-answer-box">'
        '<p class="bsb-box-title">Blueprint &amp; Off-Sale Pass Status Overview</p>'
        '<p><strong>Boat Dock (49 R$)</strong> is the only paid blueprint/content expansion currently on sale in the January 2, 2027 Roblox API snapshot (pass record last updated January 1, 2027 at 18:20 UTC)&mdash;one owner unlocks the sea tunnel, dock, and buildable boat for the whole party to build together. <strong>Deep Sea Vault</strong> and five other API pass records (Bigger Lobby, Supply Drone, Royal Vault, Neon Arcade, OP Drill) are marked <code>isForSale: false</code> in the current snapshot.</p>'
        '<div class="bsb-table-wrap" style="margin-bottom:0"><table class="bsb-table">'
        '<thead><tr><th>Blueprint / Feature Pass</th><th class="col-nowrap">Store Status</th><th class="col-nowrap">Type</th><th>Official Roblox API Description</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody>'
        '</table></div>'
        '</div>'
        f'{action_strip}'
        '<nav class="bsb-toc" aria-label="On this page">'
        '<a href="#boat-dock-guide">Boat Dock (Live 49 R$)</a>'
        '<a href="#deep-sea-vault">Deep Sea Vault Off-Sale Audit</a>'
        '<a href="#off-sale-api-passes">5 Other Off-Sale API Passes</a>'
        '<a href="#faq">FAQ</a>'
        '</nav>'
        '<section id="boat-dock-guide" class="bsb-section">'
        '<h2>Boat Dock Pass (49 R$): How Co-op Sea Building Works</h2>'
        '<div class="bsb-card">'
        '<div class="bsb-card-head">'
        f'{img_tag("/assets/build-a-secret-base/icons/boat-dock.webp", "", cls="bsb-icon-sm")}'
        '<h3>Boat Dock &middot; Pass ID 2134983549 &middot; 49 Robux (Live)</h3>'
        '</div>'
        '<p>Updated on January 1, 2027, <strong>Boat Dock</strong> extends the underground secret base loop all the way out to the ocean shoreline. Instead of stopping at interior rooms like swimming pools and gaming rooms, you dig a tunnel to the sea, construct a wooden dock and your own boat, and sail away.</p>'
        '<ul>'
        '<li><strong>Party-friendly sharing:</strong> Official pass text confirms &ldquo;Yours forever, and your friends build too&rdquo;&mdash;only one player in your 1-4 player Harbor party needs to own Boat Dock for everyone to help construct the dock and boat (see full squad sharing rules in our <a href="/build-a-secret-base/multiplayer-party-guide/#pass-sharing">Multiplayer &amp; Party Guide</a>).</li>'
        '<li><strong>Best budget pairing:</strong> Pair Boat Dock (49 R$) with <strong>Speed (29 R$)</strong> and <strong>Builder Bot (49 R$)</strong> for a 127 R$ co-op setup—load it directly in our <a href="/build-a-secret-base/game-passes-calculator/?preset=coop-sea#pass-calculator">Robux Pass Calculator</a>.</li>'
        '</ul>'
        '</div>'
        f'{figure_frame("/assets/build-a-secret-base/frames/harbor-party-lobby.webp", "Harbor launch beach where 1 to 4 players group up on glowing party pads before starting an island run", "Harbor lobby beach showing party launch pads, Shop and Classes booths, and Cash/Pieces leaderboards.", loading="eager")}'
        '</section>'
        f'{ad_slot("heartopia_in_content")}'
        '<section id="deep-sea-vault" class="bsb-section">'
        '<h2>Deep Sea Vault Status in the Live API Snapshot</h2>'
        '<div class="bsb-card">'
        '<div class="bsb-card-head">'
        f'{img_tag("/assets/build-a-secret-base/icons/deep-sea-vault.webp", "", cls="bsb-icon-sm")}'
        '<h3>Deep Sea Vault &middot; Pass ID 2129851881 &middot; Off-Sale in Jan 2 Snapshot</h3>'
        '</div>'
        '<p>Older external tracker snapshots still list Deep Sea Vault as an active 199 Robux pass. Direct Roblox API checks on January 2, 2027 show it marked <code>isForSale: false</code> with <code>price: null</code> (record last updated <strong>December 30, 2026 at 08:25 UTC</strong>).</p>'
        '<p>Its official description outlines a shared undersea vault blueprint featuring illuminated trim, ocean glass floors, and a vault display, while letting the crew keep the original blueprint. We monitor the official Roblox experience update timestamp daily and re-check the live pass catalog on the <a href="/build-a-secret-base/game-passes-calculator/#off-sale-passes">Game Passes page</a> whenever project #a ships an update.</p>'
        '</div>'
        '</section>'
        f'{ad_slot("heartopia_in_content_2")}'
        '<section id="off-sale-api-passes" class="bsb-section">'
        '<h2>5 Other Off-Sale Room Styles &amp; Utility Passes in the API</h2>'
        '<p>Beyond Deep Sea Vault, five additional pass records exist under Universe ID <code>10790356186</code> marked <code>isForSale: false</code> in the January 2, 2027 API snapshot. Note that December 30 gameplay footage also showed an in-game HUD prompt reading <em>OP Drill Forever 59 R$</em>, though its live purchase state is unverified and its public store pass record remains off-sale. Always verify active items on the official <a href="' + esc(PAGES_DATA["roblox_url"]) + '" target="_blank" rel="noopener noreferrer">Roblox Store tab</a>:</p>'
        '<div class="bsb-card-grid">'
        '<article class="bsb-card"><h3>Bigger Lobby (5-6 Players)</h3><p>Record created Dec 30, 2026. Allows a host to open 5- or 6-player parties where friends join free. Marked off-sale in the Jan 2 API snapshot; observed Harbor lobbies support 1-4 players.</p></article>'
        '<article class="bsb-card"><h3>Supply Drone (15s Refill)</h3><p>Refills one backpack with materials for the current step up to once every 15 seconds. Marked off-sale in the Jan 2 API snapshot; use live <strong>Infinite Storage (199 R$)</strong> or <strong>Builder Bundle (349 R$)</strong> instead.</p></article>'
        '<article class="bsb-card"><h3>Royal Vault Room Style</h3><p>Permanent base theme featuring <strong>Onyx marble</strong>, <strong>Bordeaux paint</strong>, and <strong>Gilt wallpaper</strong> applicable to one or all rooms. Marked off-sale in the Jan 2 API snapshot.</p></article>'
        '<article class="bsb-card"><h3>Neon Arcade Room Style</h3><p>Permanent base theme featuring <strong>Pulse tiles</strong>, <strong>Electric Indigo paint</strong>, and <strong>Circuit wallpaper</strong> for single or full-base customization. Marked off-sale in the Jan 2 API snapshot.</p></article>'
        '</div>'
        f'{figure_frame("/assets/build-a-secret-base/frames/create-party-slots.webp", "In-game Create Party dialog displaying selectable 1, 2, 3, and 4 player buttons with a green Confirm button", "In-game Create Party modal showing selectable 1, 2, 3, and 4 player party sizes.")}'
        '</section>'
        f'{ad_slot("heartopia_in_content_3")}'
        f'{faq_html}'
        f'{render_related(page["related"])}'
        '</div>'
    )
    schemas: list[dict] = [bc_ld]
    if faq_ld:
        schemas.append(faq_ld)
    return body, schemas


def render_multiplayer_page(page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    sharing_rows = "".join(
        f'<tr><td><strong>{esc(r["pass_name"])}</strong></td>'
        f'<td class="col-nowrap">{esc(r["status"])}</td>'
        f'<td class="col-nowrap"><span class="bsb-pill {"bsb-pill-ok" if "Shared" in r["scope"] else ""}">{esc(r["scope"])}</span></td>'
        f'<td>{esc(r["detail"])}</td></tr>'
        for r in PAGES_DATA["coop_sharing"]
    )
    role_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(r["size"])}</strong></td>'
        f'<td>{esc(r["pad"])}</td>'
        f'<td class="col-nowrap">{esc(r["carry_per_wave"])}</td>'
        f'<td>{esc(r["roles"])}</td></tr>'
        for r in PAGES_DATA["party_roles"]
    )

    action_strip = render_action_strip([
        ("Co-op + Boat Dock Preset", "127 R$ shared sea build setup", "/build-a-secret-base/game-passes-calculator/?preset=coop-sea#pass-calculator"),
        ("Beginner Controls", "PC V unlock mouse & mobile Hold", "/build-a-secret-base/beginner-guide/"),
        ("50-Gem Bomb Guide", "Clear Step 4 hall fast together", "/build-a-secret-base/bombs-and-upgrades/"),
        ("Boat Dock & Vaults", "Check live vs off-sale blueprints", "/build-a-secret-base/boat-dock-and-blueprints/"),
    ])

    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; Updated {esc(PAGES_DATA["updated_long"])} &middot; {esc(PAGES_DATA["version_label"])}</span><span class="bsb-pill bsb-pill-ok">1-4 Co-op &amp; Planner</span></p>'
        '</div>'
        '<div class="bsb-answer-box">'
        '<p class="bsb-box-title">Quick Co-op Answer</p>'
        '<p>Harbor splits up to 18 players into <strong>1-4 player parties</strong>: use a <strong>yellow 1/1 pad</strong> for instant solo or a <strong>cyan 0/4 pad</strong> + <strong>INVITE FRIENDS</strong> for co-op. Only one owner needs <strong>Boat Dock (49 R$)</strong> for the whole squad.</p>'
        '</div>'
        '<section id="party-planner" class="bsb-section">'
        '<h2>Interactive Co-op Party Planner (Zero-Storage)</h2>'
        '<div class="bsb-calc-panel">'
        '<div class="bsb-preset-row" aria-label="Select party size">'
        '<button type="button" class="bsb-preset-btn" data-party-size="1" aria-pressed="false">1 Player (Solo)</button>'
        '<button type="button" class="bsb-preset-btn" data-party-size="2" aria-pressed="false">2 Players (Duo)</button>'
        '<button type="button" class="bsb-preset-btn" data-party-size="3" aria-pressed="false">3 Players (Trio)</button>'
        '<button type="button" class="bsb-preset-btn is-active" data-party-size="4" aria-pressed="true">4 Players (Squad)</button>'
        '</div>'
        '<div class="bsb-calc-grid">'
        '<div>'
        '<h3 style="margin-top:0">Optional Party Passes (1 Owner)</h3>'
        '<div class="bsb-pass-checks">'
        '<label class="bsb-pass-option"><input type="checkbox" id="party-opt-dock"><span class="bsb-pass-option-info"><strong>Boat Dock (49 R$)</strong><span>Shared sea dock &amp; boat for entire party</span></span></label>'
        '<label class="bsb-pass-option"><input type="checkbox" id="party-opt-inf"><span class="bsb-pass-option-info"><strong>1 Player Has Infinite Storage (199 R$)</strong><span>Dedicated runner carries full step in 1 trip</span></span></label>'
        '</div>'
        '</div>'
        '<aside class="bsb-calc-summary" aria-live="polite">'
        '<h3>Squad Carry &amp; Role Plan</h3>'
        '<div class="bsb-stat-pair">'
        '<div class="bsb-stat-box"><span class="lbl">Carry Throughput</span><span id="party-carry-out" class="val" style="font-size:1rem">32 units / wave (4 x 8 cap)</span></div>'
        '<div class="bsb-stat-box"><span class="lbl">Minimum Squad Robux</span><span id="party-robux-out" class="val" style="font-size:1rem">R$ 0 (F2P party)</span></div>'
        '</div>'
        '<div id="party-roles-out" class="bsb-roi-out"></div>'
        '<div class="bsb-share-row">'
        '<button type="button" id="party-share-btn" class="bsb-share-btn">Copy Co-op Link</button>'
        '</div>'
        '<div id="party-share-status" class="bsb-share-status" aria-live="polite"></div>'
        '</aside>'
        '</div></div>'
        '</section>'
        f'{action_strip}'
        '<nav class="bsb-toc" aria-label="On this page">'
        '<a href="#party-planner">Co-op Party Planner</a>'
        '<a href="#queue-pads">Solo vs Co-op Pads</a>'
        '<a href="#pass-sharing">Pass Sharing Matrix</a>'
        '<a href="#role-splits">1-4 Player Roles &amp; Mobile</a>'
        '<a href="#faq">FAQ</a>'
        '</nav>'
        f'{ad_slot("heartopia_in_content")}'
        '<section id="queue-pads" class="bsb-section">'
        '<h2>Yellow Solo Pads vs Cyan Co-op Pads &amp; Boat Escape Intro</h2>'
        '<p>On the Harbor beach, glowing floor frames control who boards the same island run. Stepping onto an empty cyan pad opens the <strong>Create Party</strong> popup where you choose <strong>1, 2, 3, or 4</strong> players and hit Confirm. Once queued on a cyan co-op pad, the UI displays the live headcount (for example, <code>3 / 4 &bull; STARTING IN 1</code>) alongside three controls: <strong>Start Now</strong> (launch immediately without waiting for the 4th slot), <strong>LEAVE</strong>, and <strong>INVITE FRIENDS</strong>. Solo players can skip the popup by stepping onto a <strong>yellow 1/1 pad</strong> and pressing <strong>Start Now</strong>.</p>'
        '<div class="bsb-media-grid">'
        f'{figure_frame("/assets/build-a-secret-base/frames/party-3-of-4-invite.webp", "Harbor beach cyan co-op queue pad displaying 3 of 4 players Starting in 1 with green Start Now, red LEAVE, and orange INVITE FRIENDS buttons", "Cyan co-op pad displaying 3/4 players, a 1-second launch countdown, and Start Now, LEAVE, and INVITE FRIENDS buttons.", loading="eager")}'
        f'{figure_frame("/assets/build-a-secret-base/frames/lobby-solo-pad.webp", "Harbor beach yellow 1 of 1 solo launch pad with Start Now and LEAVE buttons beside the server Cash leaderboard", "Yellow 1/1 solo launch pad with Start Now and LEAVE controls next to the Harbor leaderboard.")}'
        '</div>'
        '<p>Once the timer hits zero, your crew plays through a brief rowboat escape intro fleeing a pirate ship (<em>&ldquo;Row! Get us out of here!&rdquo;</em>) before landing on your shared island beach to start digging Step 01.</p>'
        f'{figure_frame("/assets/build-a-secret-base/frames/boat-escape-intro.webp", "Two Roblox avatars rowing a wooden boat away from a dark pirate ship on open ocean with subtitle Row! Get us out of here!", "Co-op boat escape cutscene launching players from Harbor toward their secret base island.")}'
        '</section>'
        f'{ad_slot("heartopia_in_content_2")}'
        '<section id="pass-sharing" class="bsb-section">'
        '<h2>Which Game Passes Share With Friends vs Personal Only</h2>'
        '<p>Before your squad buys duplicate Game Passes, check official Roblox API sharing rules. Only blueprint and lobby-size passes unlock features for teammates; speed, carry storage, automation, and cash passes apply exclusively to the player who owns them:</p>'
        '<p class="bsb-table-hint">Swipe horizontally to view all columns on mobile.</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th>Game Pass</th><th class="col-nowrap">Store Status</th><th class="col-nowrap">Sharing Scope</th><th>Verified Official Rule &amp; Co-op Strategy</th></tr></thead>'
        f'<tbody>{sharing_rows}</tbody>'
        '</table></div>'
        '<p>Planning a group Robux budget? Test exact totals and Builder Bundle R$147 savings in our <a href="/build-a-secret-base/game-passes-calculator/?preset=coop-sea#pass-calculator">Robux Pass Calculator</a>.</p>'
        '</section>'
        '<section id="role-splits" class="bsb-section">'
        '<h2>1-4 Player Role Splits &amp; PC/Mobile Cross-Play Tips</h2>'
        '<p>Because base backpack capacity is locked at <strong>8 supply units per player</strong>, splitting excavation and beach hauling across 2 to 4 friends is the strongest free-to-play speed boost in the game. PC and mobile players queue seamlessly into the same island—mobile teammates hold the bottom-right <strong>Hold</strong> button to dig smoothly beside PC players on Step 03 and Step 04.</p>'
        '<div class="bsb-table-wrap"><table class="bsb-table">'
        '<thead><tr><th class="col-nowrap">Squad Size</th><th>How to Queue</th><th class="col-nowrap">Carry / Wave</th><th>Optimal Role Split</th></tr></thead>'
        f'<tbody>{role_rows}</tbody>'
        '</table></div>'
        f'{figure_frame("/assets/build-a-secret-base/frames/mobile-coop-digging.webp", "First-person mobile Step 04 view with one visible teammate beside green target blocks, showing the yellow Hold dig button, +5 Gems timer, and Bomb shop prompt", "First-person mobile Step 04 view with one visible teammate (@hazez756) beside green target blocks, showing the Hold dig button and +5 Gems HUD.")}'
        '</section>'
        f'{ad_slot("heartopia_in_content_3")}'
        f'{faq_html}'
        f'{render_related(page["related"])}'
        '</div>'
    )
    schemas: list[dict] = [bc_ld]
    if faq_ld:
        schemas.append(faq_ld)
    return body, schemas


def render_about_page(page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; Updated {esc(PAGES_DATA["updated_long"])}</span><span class="bsb-pill">Zero-Ad Trust Page</span></p>'
        '</div>'
        '<section class="bsb-section">'
        '<h2>Independent Fan Guide &amp; Scope</h2>'
        '<p>This Build a Secret Base section is an unofficial fan wiki and interactive tool hub published on Heartopia.Life. We are not affiliated with, endorsed by, or sponsored by Roblox Corporation or the game developer <strong>project #a</strong>.</p>'
        f'<p>Every guide in this section strictly covers Roblox experience <strong>Build a Secret Base</strong> (Place ID <code>{esc(PAGES_DATA["place_id"])}</code>, Universe ID <code>{esc(PAGES_DATA["universe_id"])}</code>, Group ID <code>{esc(PAGES_DATA["group_id"])}</code>). We do not mix codes, prices, or mechanics from similarly named titles such as <em>Secret Base Tycoon</em>, <em>Build a Base and Steal</em>, or <em>Secret Base Under My Bed</em>.</p>'
        '</section>'
        '<section class="bsb-section">'
        '<h2>How We Verify Prices, Codes &amp; Gameplay</h2>'
        '<ul>'
        '<li><strong>Official Roblox API records:</strong> Experience status, live server limits, all 18 Game Pass IDs, Robux prices, on-sale vs off-sale flags, and non-stacking rules are verified directly from official Roblox Games and Game Passes API responses.</li>'
        '<li><strong>Gameplay captures:</strong> PC hotkeys (<code>V</code>, <code>B</code>, <code>U</code>, <code>T</code>, <code>Shift</code>, <code>1-4</code>), Bomb Shop Gem/Robux prices, 1-4 player Create Party slots, Step 1-7 prompts, and 8-unit backpack carry limits are verified directly from multiple gameplay captures.</li>'
        '<li><strong>Single-source calculator math:</strong> The Builder Bundle savings audit (R$496 standalone vs R$349 bundle = R$147 saved) and Cash ROI estimator run strictly in your browser with integer math and zero cookies or local storage.</li>'
        '</ul>'
        '</section>'
        '<section class="bsb-section">'
        '<h2>Corrections &amp; Updates</h2>'
        f'<p>Spot a newly released promo code, re-listed blueprint (such as Deep Sea Vault or Bigger Lobby), or balance change? Visit our <a href="/build-a-secret-base/contact/">Contact page</a> or email <a href="mailto:{esc(PAGES_DATA["contact_email"])}">{esc(PAGES_DATA["contact_email"])}</a>.</p>'
        '</section>'
        f'{render_related(page["related"])}'
        '</div>'
    )
    return body, [bc_ld]


def render_contact_page(page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    email = PAGES_DATA["contact_email"]
    body = (
        '<div class="bsb-prose-wrap">'
        f'{bc_html}'
        '<div class="bsb-page-head">'
        f'<h1>{esc(page["h1"])}</h1>'
        f'<p class="bsb-byline"><span>Heartopia.Life &middot; Updated {esc(PAGES_DATA["updated_long"])}</span><span class="bsb-pill">Zero-Ad Trust Page</span></p>'
        '</div>'
        '<section class="bsb-section">'
        '<h2>Reach the Editorial Team</h2>'
        f'<p>Email us at <a href="mailto:{esc(email)}">{esc(email)}</a> with <strong>Build a Secret Base</strong> in the subject line. This contact channel is for guide corrections and factual updates on Heartopia.Life (we cannot restore Roblox accounts, refund Robux, or modify in-game passes).</p>'
        '</section>'
        '<section class="bsb-section">'
        '<h2>What to Include in an Update Tip</h2>'
        '<ul>'
        '<li><strong>New active codes:</strong> Exact code spelling, reward received, and whether a new Codes button appeared in the Harbor or island HUD.</li>'
        '<li><strong>Pass or blueprint changes:</strong> Pass name, updated Robux price, or confirmation that Deep Sea Vault, Bigger Lobby, Royal Vault, or Neon Arcade returned to sale.</li>'
        '<li><strong>New rooms or step changes:</strong> Step number, supply type, and a brief note on what changed in the latest patch.</li>'
        '</ul>'
        '</section>'
        '<section class="bsb-section">'
        '<h2>Privacy &amp; Policies</h2>'
        '<p>Review how Heartopia.Life handles analytics, email inquiries, and zero-storage interactive tools in the <a href="/privacy/#build-a-secret-base">Build a Secret Base Privacy Notice</a>, or read our verification workflow on the <a href="/build-a-secret-base/about/">About page</a>.</p>'
        '</section>'
        f'{render_related(page["related"])}'
        '</div>'
    )
    return body, [bc_ld]


def build_html(page: dict, codes_state: dict, css_v: str, hub_css_v: str, js_v: str) -> str:
    slug = page["slug"]
    is_hub = slug == ""
    is_plain = bool(page.get("plain"))

    if is_hub:
        main_inner, schemas = render_hub_page(page, codes_state)
    elif slug == "beginner-guide":
        main_inner, schemas = render_beginner_page(page)
    elif slug == "codes-and-free-rewards":
        main_inner, schemas = render_codes_page(page, codes_state)
    elif slug == "game-passes-calculator":
        main_inner, schemas = render_passes_calculator_page(page)
    elif slug == "bombs-and-upgrades":
        main_inner, schemas = render_bombs_page(page)
    elif slug == "boat-dock-and-blueprints":
        main_inner, schemas = render_boat_dock_page(page)
    elif slug == "multiplayer-party-guide":
        main_inner, schemas = render_multiplayer_page(page)
    elif slug == "about":
        main_inner, schemas = render_about_page(page)
    elif slug == "contact":
        main_inner, schemas = render_contact_page(page)
    else:
        raise ValueError(f"Unknown page slug: {slug}")

    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_ad_script = "" if is_plain else f"\n{AD_UNITS}"
    hub_css_link = f'\n  <link rel="stylesheet" href="/assets/build-a-secret-base/hub.css?v={hub_css_v}">' if is_hub else ""
    body_cls = "bsb-theme bsb-hub" if is_hub else "bsb-theme bsb-guide"
    ld_scripts = "\n".join(
        f'  <script type="application/ld+json">{json_ld_dump(sc)}</script>' for sc in schemas
    )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(page["title"])}</title>
  <meta name="description" content="{esc(page["description"])}">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Heartopia.Life">
  <meta property="og:title" content="{esc(page["title"])}">
  <meta property="og:description" content="{esc(page["description"])}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(og_img)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(page["title"])}">
  <meta name="twitter:description" content="{esc(page["description"])}">
  <meta name="twitter:image" content="{esc(og_img)}">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="icon" type="image/png" sizes="96x96" href="/favicon-96x96.png">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
  <link rel="stylesheet" href="/assets/build-a-secret-base/theme.css?v={css_v}">{hub_css_link}
{head_scripts}
{ld_scripts}
</head>
<body class="{body_cls}" data-format="{esc(page["format"])}">
  <a class="bsb-skip" href="#main-content">Skip to content</a>
  {render_header(slug)}
  <main id="main-content">{main_inner}</main>
  {render_footer()}
  <script defer src="/assets/build-a-secret-base/app.js?v={js_v}"></script>{body_ad_script}
</body>
</html>
"""
    return doc.replace("\r\n", "\n")


def run_self_test() -> None:
    snap = PAGES_DATA["stats_snapshot"]
    live = [p for p in PAGES_DATA["game_passes"] if p["for_sale"]]
    off_sale = [p for p in PAGES_DATA["game_passes"] if not p["for_sale"]]
    assert len(live) == snap["for_sale_passes"] == 12, f"Live pass count mismatch: {len(live)}"
    assert len(off_sale) == snap["off_sale_passes"] == 6, f"Off-sale pass count mismatch: {len(off_sale)}"
    assert len(live) + len(off_sale) == snap["total_passes"] == 18
    live_sum = sum(int(p["price"]) for p in live)
    assert live_sum == snap["total_for_sale_robux"] == 1398, f"Live sum mismatch: {live_sum}"

    bundle_parts_sum = sum(int(p["price"]) for p in live if p["included_in_bundle"])
    assert bundle_parts_sum == snap["builder_bundle_parts_sum"] == 496, f"Bundle parts sum mismatch: {bundle_parts_sum}"
    bundle_price = next(int(p["price"]) for p in live if p["id"] == "builder-bundle")
    assert bundle_price == snap["builder_bundle_price"] == 349
    assert bundle_parts_sum - bundle_price == snap["builder_bundle_savings"] == 147

    # Bomb area math assertion (exact integers)
    for b in PAGES_DATA["bombs"]:
        assert b["radius_studs"] * b["radius_studs"] == b["area_units"], f"Bomb area mismatch: {b['id']}"
        ratio_hundredths = (b["area_units"] * 100) // 25
        expected_str = f"{ratio_hundredths // 100}.{ratio_hundredths % 100:02d}x"
        assert b["area_ratio_str"] == expected_str, f"Bomb ratio mismatch: {b['area_ratio_str']} != {expected_str}"

    # 3-tier codes regression (0 active, synthetic active + expired, past review_by)
    s0 = filter_codes_state(CODES_DATA, parse_utc_date(CODES_DATA["updated"]))
    assert len(s0["active"]) == 0 and not s0["needs_review"], "Zero-code baseline failed"

    synth = dict(CODES_DATA)
    synth["active"] = [
        {"code": "TESTLIVE", "reward": "$250 Cash", "added": "2027-01-02", "expires_at": "2027-01-10"},
        {"code": "TESTEXP", "reward": "$100 Cash", "added": "2027-01-01", "expires_at": "2027-01-01"},
    ]
    s1 = filter_codes_state(synth, dt.date(2027, 1, 2))
    assert [c["code"] for c in s1["active"]] == ["TESTLIVE"], "Historical replay active filter failed"
    assert any(c["code"] == "TESTEXP" for c in s1["expired"]), "Historical replay expiry archive failed"

    s2 = filter_codes_state(CODES_DATA, dt.date(2027, 1, 20))
    assert s2["needs_review"] is True, "Past review_by trigger failed"

    # Presets reference only valid live passes
    live_ids = {p["id"] for p in live}
    for pr in PAGES_DATA["presets"]:
        for pid in pr["passes"]:
            assert pid in live_ids, f"Preset {pr['id']} references invalid/off-sale pass {pid}"

    print("PASS build_build_a_secret_base.py --self-test (counts, Robux math, bomb area, 3-tier codes)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Build a Secret Base GAME_HUB pages")
    parser.add_argument("--self-test", action="store_true", help="Run arithmetic and codes regression tests")
    parser.add_argument("--as-of-updated", action="store_true", help="Use codes.json updated date as UTC clock")
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return 0

    as_of = parse_utc_date(CODES_DATA["updated"]) if args.as_of_updated else dt.datetime.now(dt.timezone.utc).date()
    codes_state = filter_codes_state(CODES_DATA, as_of)

    css_v = asset_ver("/assets/build-a-secret-base/theme.css")
    hub_css_v = asset_ver("/assets/build-a-secret-base/hub.css")
    js_v = asset_ver("/assets/build-a-secret-base/app.js")

    written = 0
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_path = ROOT / "build-a-secret-base" / (f"{slug}/index.html" if slug else "index.html")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        html_out = build_html(page, codes_state, css_v, hub_css_v, js_v)
        out_path.write_bytes(html_out.encode("utf-8"))
        written += 1

    print(f"Built {written} Build a Secret Base pages (as_of={as_of.isoformat()}, theme={css_v}, hub={hub_css_v}, app={js_v})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
