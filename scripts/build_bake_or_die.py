"""Build the Bake or Die GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/bake-or-die-pages.json"
CODES_PATH = ROOT / "data/bake-or-die-codes.json"

PAGES_DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))
CODES_DATA = json.loads(CODES_PATH.read_text(encoding="utf-8"))

# Extract exact reviewed regular-page integration blocks (00 §0.2 #7)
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
                expired.append(entry)
                continue
            rev_raw = entry.get("review_by")
            stale = bool(rev_raw and as_of.date() > parse_iso_utc(rev_raw).date())
            if stale:
                needs_review += 1
            active.append({**entry, "needs_review": stale})

    if not live:
        card_desc = "Confirms no promo code box yet, lists 4 free reward routes, and solves the randomized Evergreen keypad & Food Factory Keycard."
    elif active:
        card_desc = f"{len(active)} active developer-listed code(s) plus step-by-step Evergreen keypad and Food Factory Keycard guides."
    else:
        card_desc = "0 active promo codes listed right now, plus 4 free reward routes and Evergreen keypad & Food Factory Keycard unlocks."

    return {
        "live": live,
        "active": active,
        "expired": expired,
        "active_count": len(active),
        "expired_count": len(expired),
        "needs_review_count": needs_review,
        "card_desc": card_desc,
    }


def compute_stats(pages_data: dict, codes_data: dict, as_of: datetime) -> dict:
    cs = resolve_codes_state(codes_data, as_of)
    classes = pages_data["classes"]
    s_classes = [c for c in classes if c["tier"] == "S"]
    return {
        "class_count": len(classes),
        "s_tier_count": len(s_classes),
        "s_classes": s_classes,
        "badge_count": len(pages_data["badges"]),
        "recipe_count": len(pages_data["recipes"]),
        "boss_count": len(pages_data["bosses"]),
        "perk_count": len(pages_data["perks"]),
        "codes_state": cs,
    }


def render_header(pages_data: dict, current_slug: str) -> str:
    nav_links = []
    for item in pages_data["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    brand_img = img_tag("/assets/bake-or-die/icons/brand-icon.webp", "", loading="eager")
    return (
        '<header class="bod-header">\n'
        '  <div class="bod-checker-bar" aria-hidden="true"></div>\n'
        '  <div class="bod-header-inner">\n'
        f'    <a class="bod-brand" href="{esc(pages_data["hub_url"])}">\n'
        f'      {brand_img}\n'
        '      <span class="bod-brand-text">\n'
        f'        <span class="bod-brand-title">{esc(pages_data["brand_title"])}</span>\n'
        f'        <span class="bod-brand-sub">{esc(pages_data["subtitle"])}</span>\n'
        '      </span>\n'
        '    </a>\n'
        '    <button type="button" class="bod-menu-btn" data-bod-menu aria-expanded="false" aria-controls="bod-primary-nav">Menu</button>\n'
        f'    <nav id="bod-primary-nav" class="bod-nav" aria-label="Bake or Die navigation">{"".join(nav_links)}</nav>\n'
        '  </div>\n'
        '</header>'
    )


def render_footer(pages_data: dict, st: dict) -> str:
    f = pages_data["footer"]
    brand_img = img_tag("/assets/bake-or-die/icons/brand-icon.webp", "", loading="lazy")
    cols_html = []
    for col in f["columns"]:
        items = "".join(
            f'<li><a href="{esc(l["href"])}">{esc(l["label"].replace("28", str(st["class_count"])))}</a></li>'
            for l in col["links"]
        )
        cols_html.append(
            f'<div class="bod-footer-col"><h3>{esc(col["title"])}</h3><ul>{items}</ul></div>'
        )
    updates_items = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["title"])}</a></li>'
        for u in pages_data["latest_updates"][:3]
    )
    official_items = "".join(
        f'<li><a href="{esc(o["href"])}" target="_blank" rel="noopener noreferrer">{esc(o["label"])}</a></li>'
        for o in f["official_links"]
    )
    bottom_links = "".join(
        f'<a href="{esc(b["href"])}">{esc(b["label"])}</a>' for b in f["bottom_links"]
    )
    return (
        '<footer class="site-footer">\n'
        '  <div class="bod-footer-inner">\n'
        '    <div class="bod-footer-grid">\n'
        '      <div class="bod-footer-col">\n'
        f'        <div class="bod-footer-brand">{brand_img}<strong>{esc(pages_data["brand_title"])}</strong></div>\n'
        f'        <p>{esc(f["brand_blurb"])}</p>\n'
        f'        <p class="bod-footer-meta">Unofficial fan section hosted on Heartopia.Life &middot; Not affiliated with Big Bakers or Roblox Corporation.</p>\n'
        '      </div>\n'
        f'      {"".join(cols_html)}\n'
        '      <div class="bod-footer-col">\n'
        '        <h3>Latest &amp; Official</h3>\n'
        f'        <ul>{updates_items}{official_items}</ul>\n'
        f'        <p class="bod-footer-meta" style="margin-top:8px">Updated {esc(pages_data["updated"])} &middot; {esc(pages_data["patch_label"])}</p>\n'
        '      </div>\n'
        '    </div>\n'
        '    <div class="bod-footer-bottom">\n'
        f'      <span>&copy; 2026 Heartopia.Life &middot; Bake or Die Guide</span>\n'
        f'      <nav class="bod-footer-bottom-links" aria-label="Section footer links">{bottom_links}</nav>\n'
        '    </div>\n'
        '  </div>\n'
        '</footer>'
    )


def render_related(pages_data: dict, page: dict) -> str:
    by_slug = {p["slug"]: p for p in pages_data["pages"]}
    cards = []
    for rslug in page.get("related") or []:
        target = by_slug.get(rslug)
        if not target:
            continue
        cards.append(
            f'<a class="bod-related-card" href="{esc(target["url"])}">'
            f'<strong>{esc(target["h1"])}</strong>'
            f'<span>{esc(target["description"])}</span></a>'
        )
    return (
        '<section class="bod-related" aria-label="Related Bake or Die guides">\n'
        '  <h2>Next Bake or Die Guides</h2>\n'
        f'  <div class="bod-related-grid">{"".join(cards)}</div>\n'
        '</section>'
    )


def render_faq_section(faqs: list[dict], heading: str = "Frequently Asked Questions") -> tuple[str, dict]:
    items_html = []
    ld_entities = []
    for item in faqs:
        link_html = ""
        if item.get("link_href") and item.get("link_label"):
            link_html = f'<div class="bod-faq-link"><a href="{esc(item["link_href"])}">{esc(item["link_label"])}</a></div>'
        items_html.append(
            '<details class="bod-faq-item">'
            f'<summary>{esc(item["q"])}</summary>'
            f'<p>{esc(item["a"])}</p>{link_html}'
            '</details>'
        )
        ld_entities.append({
            "@type": "Question",
            "name": item["q"],
            "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
        })
    html_block = (
        f'<section id="faq"><h2>{esc(heading)}</h2>\n'
        f'<div class="bod-faq-list">{"".join(items_html)}</div></section>'
    )
    ld_obj = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": ld_entities}
    return html_block, ld_obj


def ad_slot(slot_id: str, plain: bool) -> str:
    if plain:
        return ""
    return f'<div id="{esc(slot_id)}" class="bod-ad-slot"></div>'


def format_text(tpl: str, st: dict) -> str:
    return (
        tpl.replace("{class_count}", str(st["class_count"]))
        .replace("{badge_count}", str(st["badge_count"]))
        .replace("{recipe_count}", str(st["recipe_count"]))
        .replace("{boss_count}", str(st["boss_count"]))
        .replace("{perk_count}", str(st["perk_count"]))
        .replace("{codes_card_desc}", st["codes_state"]["card_desc"])
    )


def render_hub_body(pages_data: dict, codes_data: dict, st: dict) -> tuple[str, list[dict]]:
    snap = pages_data["stats_snapshot"]
    hero_img = img_tag(
        "/assets/bake-or-die/promo/hero-diner-defense.webp",
        "Bake or Die bakers defending barricaded diner windows against zombies while stacking freshly baked pies",
        loading="eager",
    )
    entry_cards = []
    for card in pages_data["hub_cards"]:
        cls = "bod-entry-card is-featured" if card.get("featured") else "bod-entry-card"
        ic = img_tag(card["icon"], "", loading="eager", cls="bod-entry-icon")
        entry_cards.append(
            f'<a class="{cls}" href="{esc(card["href"])}">'
            f'{ic}<div class="bod-entry-body">'
            f'<span class="bod-entry-badge">{esc(card["badge"])}</span>'
            f'<h3>{esc(format_text(card["title"], st))}</h3>'
            f'<p>{esc(format_text(card["desc"], st))}</p>'
            f'</div></a>'
        )

    s_cards = []
    for c in st["s_classes"]:
        ic = img_tag(c["icon"], "", loading="lazy")
        s_cards.append(
            f'<a class="bod-s-card" href="/bake-or-die/classes-tier-list/?class={esc(c["slug"])}#class-table">'
            f'{ic}<div><strong>{esc(c["name"])}</strong><span>{esc(c["cost"])}</span></div></a>'
        )

    updates_li = "".join(
        f'<li><time datetime="{esc(u["date"])}">{esc(u["date"])}</time>'
        f'<a href="{esc(u["href"])}">{esc(u["title"])}</a>'
        f'<p>{esc(u["summary"])}</p></li>'
        for u in pages_data["latest_updates"]
    )

    cs = st["codes_state"]
    if not cs["live"]:
        code_preview_title = "Promo Codes & Christmas Shop Status"
        code_preview_body = (
            f'<p><strong>Promo code box:</strong> Not live as of {esc(codes_data["updated_long"])}. '
            'Avoid fake code lists; free rewards come from Day 15/30 login classes, Lobby Daily Quests, and Badges.</p>'
            '<p><strong>Save Christmas Event (through Jan 16):</strong> Farm Jingle Bells from the Dec 19 storyline and Night 20+ Neo Snowman train to unlock <strong>Santa (2,000 Jingle Bells)</strong>.</p>'
            '<p><a class="bod-btn bod-btn-primary" href="/bake-or-die/codes/">Codes &amp; Evergreen Door Routes</a></p>'
        )
    elif cs["active"]:
        first_code = cs["active"][0]["code"]
        code_preview_title = f"Active Codes ({cs['active_count']} Listed)"
        code_preview_body = (
            f'<p>Latest developer-listed code: <strong>{esc(first_code)}</strong> '
            f'<button type="button" class="bod-btn bod-btn-ghost" data-copy-code="{esc(first_code)}">Copy</button></p>'
            '<p><a class="bod-btn bod-btn-primary" href="/bake-or-die/codes/">View All Active Codes</a></p>'
        )
    else:
        code_preview_title = "Promo Codes Status (0 Active)"
        code_preview_body = (
            '<p>0 active codes listed right now. Check the Evergreen keypad, Hospital, and Food Factory unlock steps plus free login rewards below.</p>'
            '<p><a class="bod-btn bod-btn-primary" href="/bake-or-die/codes/">Codes &amp; Free Rewards</a></p>'
        )

    if not cs["live"]:
        home_faq_list = list(pages_data["home_faq"])
    elif cs["active"]:
        home_faq_list = [
            {
                "q": "Are there any working Bake or Die codes right now?",
                "a": f"Yes. There are {cs['active_count']} active developer-listed code(s) available right now, starting with {cs['active'][0]['code']}. Check our Codes page to copy active entries and review expired codes.",
                "link_label": "Copy active codes on the Codes page",
                "link_href": "/bake-or-die/codes/"
            },
            *pages_data["home_faq"][1:],
        ]
    else:
        home_faq_list = [
            {
                "q": "Are there any working Bake or Die codes right now?",
                "a": "There are 0 active promo codes listed right now. Use Day 15 and Day 30 login classes, Lobby Daily Quests, Roblox badges, and the Christmas Jingle Bells shop until new codes drop.",
                "link_label": "Check Codes status & facility door routes",
                "link_href": "/bake-or-die/codes/"
            },
            *pages_data["home_faq"][1:],
        ]

    faq_html, faq_ld = render_faq_section(home_faq_list, "Bake or Die Quick Answers (FAQ)")

    body = (
        '<main id="main" class="bod-hub-main">\n'
        '  <section class="bod-hero">\n'
        '    <div class="bod-hero-inner">\n'
        '      <div class="bod-hero-copy">\n'
        '        <div class="bod-hero-kicker">\n'
        '          <span class="bod-hero-tag">Unofficial Fan Guide</span>\n'
        f'          <span>{esc(pages_data["patch_label"])}</span>\n'
        '        </div>\n'
        '        <h1>Bake or Die Guide &amp; Wiki</h1>\n'
        f'        <p class="bod-hero-lead">Filter all {st["class_count"]} playable classes, verify December 2026 codes &amp; Evergreen facility door routes, compare 6-slot Divine pie recipes, and beat all {st["boss_count"]} bosses in order.</p>\n'
        '        <div class="bod-status-strip">\n'
        f'          <span><strong>Platform:</strong> {esc(pages_data["platform"])}</span>\n'
        f'          <span><strong>Price:</strong> {esc(pages_data["price"])}</span>\n'
        f'          <span><strong>Server Cap:</strong> {snap["max_players"]} players</span>\n'
        f'          <span><strong>Updated:</strong> {esc(pages_data["updated"])}</span>\n'
        '        </div>\n'
        '        <div class="bod-hero-actions">\n'
        f'          <a class="bod-btn bod-btn-primary" href="/bake-or-die/classes-tier-list/">All {st["class_count"]} Classes Tier List</a>\n'
        '          <a class="bod-btn bod-hero-btn-alt" href="/bake-or-die/codes/">Codes &amp; Facility Doors</a>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div class="bod-hero-visual">\n'
        f'        {hero_img}\n'
        '        <div class="bod-hero-strip-meta">\n'
        f'          <div class="bod-stat-cell"><strong>{snap["visits"]}</strong><span>Total Visits</span></div>\n'
        f'          <div class="bod-stat-cell"><strong>{snap["playing"]:,}</strong><span>Playing Snapshot</span></div>\n'
        f'          <div class="bod-stat-cell"><strong>{snap["approval_pct"]}</strong><span>Upvote Rating</span></div>\n'
        '        </div>\n'
        '      </div>\n'
        '    </div>\n'
        '  </section>\n'
        '  <div class="bod-hub-wrap">\n'
        '    <section class="bod-hub-section" data-hub-entries aria-label="Core Bake or Die guides">\n'
        '      <h2>Jump Straight to Your Task</h2>\n'
        f'      <div class="bod-entry-grid">{"".join(entry_cards)}</div>\n'
        '    </section>\n'
        f'    {ad_slot("heartopia_in_content", False)}\n'
        '    <section class="bod-hub-section">\n'
        '      <h2>Current Meta Snapshot (Dec 2026)</h2>\n'
        '      <div class="bod-preview-split">\n'
        '        <div class="bod-preview-panel">\n'
        f'          <h3>Top {st["s_tier_count"]} S-Tier Classes Right Now</h3>\n'
        f'          <div class="bod-s-tier-list">{"".join(s_cards)}</div>\n'
        f'          <p style="margin:0"><a class="bod-btn bod-btn-ghost" href="/bake-or-die/classes-tier-list/?tier=S#class-table">Filter all {st["class_count"]} classes by tier &amp; unlock</a></p>\n'
        '        </div>\n'
        '        <div class="bod-preview-panel">\n'
        f'          <h3>{esc(code_preview_title)}</h3>\n'
        f'          {code_preview_body}\n'
        '        </div>\n'
        '      </div>\n'
        '    </section>\n'
        '    <section class="bod-hub-section">\n'
        '      <h2>Latest Guide Updates</h2>\n'
        f'      <ul class="bod-updates-list">{updates_li}</ul>\n'
        '    </section>\n'
        f'    {ad_slot("heartopia_in_content_2", False)}\n'
        '    <section class="bod-hub-section">\n'
        '      <h2>About Bake or Die on Roblox</h2>\n'
        '      <div class="bod-card-grid">\n'
        '        <article class="bod-card">\n'
        '          <h3>Daytime Bakery, Nighttime Survival</h3>\n'
        '          <p>Developed by Big Bakers, Bake or Die pairs diner management with wave-based zombie defense on 24-player servers. Haul overnight corpses into the Meat Grinder, upgrade a 6-slot Mixer, and sell high-rarity pies to fund Gunsmith weapons and Auto-Turrets.</p>\n'
        '        </article>\n'
        '        <article class="bod-card">\n'
        '          <h3>Official Game Details</h3>\n'
        f'          <p><strong>Creator:</strong> Big Bakers ({snap["group_members"]} group members) &middot; <strong>Place ID:</strong> 86479448397834 &middot; <strong>Last Client Update:</strong> {esc(snap["last_game_update"])} &middot; <strong>Snapshot:</strong> {esc(snap["snapshot_utc"])}.</p>\n'
        f'          <p><a href="{esc(pages_data["roblox_url"])}" target="_blank" rel="noopener noreferrer">Open Bake or Die on Roblox</a></p>\n'
        '        </article>\n'
        '      </div>\n'
        '    </section>\n'
        f'    {ad_slot("heartopia_in_content_3", False)}\n'
        f'    <div class="bod-prose">{faq_html}</div>\n'
        '  </div>\n'
        '</main>'
    )
    return body, [faq_ld]


def render_inner_shell(pages_data: dict, page: dict, body_inner: str, toc_items: list[tuple[str, str]] | None = None,
                       byline_extra: str = "") -> str:
    toc_html = ""
    if toc_items and len(toc_items) >= 4:
        links = "".join(f'<a href="#{esc(tid)}">{esc(lbl)}</a>' for tid, lbl in toc_items)
        toc_html = f'<nav class="bod-toc" aria-label="On this page"><span class="bod-toc-label">Jump to</span>{links}</nav>'
    related_html = render_related(pages_data, page)
    return (
        '<main id="main" class="bod-main">\n'
        '  <div class="bod-article-wrap">\n'
        '    <nav class="bod-crumbs" aria-label="Breadcrumb">\n'
        '      <ol>\n'
        f'        <li><a href="{esc(pages_data["hub_url"])}">Bake or Die</a></li>\n'
        f'        <li aria-current="page">{esc(page["h1"])}</li>\n'
        '      </ol>\n'
        '    </nav>\n'
        '    <header class="bod-page-head">\n'
        f'      <h1>{esc(page["h1"])}</h1>\n'
        '      <p class="bod-byline">\n'
        f'        <span>Heartopia.Life &middot; Updated <strong>{esc(pages_data["updated"])}</strong> &middot; {esc(pages_data["patch_label"])}</span>\n'
        f'        {byline_extra}\n'
        '      </p>\n'
        '    </header>\n'
        f'    {toc_html}\n'
        f'    <div class="bod-prose">{body_inner}</div>\n'
        f'    {related_html}\n'
        '  </div>\n'
        '</main>'
    )


def render_beginner_page(pages_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    badge_rows = []
    for b in pages_data["badges"]:
        ic = img_tag(b["icon"], "", loading="lazy", cls="bod-item-icon")
        badge_rows.append(
            f'<tr><td><div class="bod-cell-item">{ic}<strong>{esc(b["name"])}</strong></div></td>'
            f'<td>{esc(b["official_desc"])}</td><td>{esc(b["awarded"])}</td><td>{esc(b["how_to"])}</td></tr>'
        )

    fig_diner = img_tag("/assets/bake-or-die/frames/diner-front.webp", "Front exterior of the Bake or Die neon DINER building in the desert", loading="eager")
    fig_grinder = img_tag("/assets/bake-or-die/frames/grinder-machine.webp", "Red metal Meat Grinder machine inside the diner for turning zombie corpses into ingredients", loading="lazy")
    fig_turret = img_tag("/assets/bake-or-die/frames/turret-defense-blueprint.webp", "Placing an Auto-Turret defense blueprint inside the diner to guard windows", loading="lazy")
    fig_lobby = img_tag("/assets/bake-or-die/frames/lobby-classes-nuggets.webp", "Bake or Die lobby showing the Classes and Gold Nuggets booths before entering a run", loading="lazy")

    faqs = [
        {
            "q": "Does Bake or Die save your diner, guns, or day count?",
            "a": "No. Your diner layout, weapons, blueprints built during the run, and day count reset when you die or leave the server. Only Gold Nuggets, unlocked classes, and Roblox badges save permanently to your account."
        },
        {
            "q": "What is the fastest way to get Gold Nuggets without spending Robux?",
            "a": "Complete Lobby Daily Quests before every session, claim the one-time Gold Nugget rewards inside the in-game Badges scroll menu, and log in daily so you unlock Scavenger (Day 15) and S-tier Mad Scientist (Day 30) for free."
        },
        {
            "q": "Should beginners play solo or join a 24-player server?",
            "a": "Start on a populated 24-player server until you earn Sunrise Shift Begins and learn the Grinder-Mixer-Oven rhythm. Split roles so one group clears windows and hauls corpses while another runs the Mixer and Ovens."
        }
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Beginner FAQ")

    toc = [
        ("core-loop", "Core Day/Night Loop"),
        ("save-rules", "What Saves vs Resets"),
        ("early-priorities", "Early Buy Order"),
        ("badges", f"All {st['badge_count']} Official Badges"),
        ("nuggets", "Free Gold Nuggets"),
        ("faq", "FAQ"),
    ]

    inner = (
        '<div class="bod-answer-box">\n'
        '  <p><strong>First 30-Minute Playbook:</strong> Follow these six steps on Day 1 to survive Night 1, trigger your first two badges, and avoid wasting early cash.</p>\n'
        '  <ol>\n'
        '    <li><strong>Join a populated 24-player server</strong> and check the Lobby Daily Quests board before entering so every kill and pie earns Gold Nuggets.</li>\n'
        '    <li><strong>Clear and grind corpses at dawn:</strong> Drag overnight zombie bodies straight into the Meat Grinder before they spoil.</li>\n'
        '    <li><strong>Fill every Mixer slot before baking:</strong> One full multi-ingredient pie pays far more per oven cycle than single-meat pies.</li>\n'
        '    <li><strong>Drink Jug-Chug Juice (+50 HP)</strong> at the back-right of the diner before exploring the street.</li>\n'
        '    <li><strong>Loot early blueprints on Day 1-2:</strong> Sweep the Church, Convenience Store (grab Jumpy Juice too), and Warehouse next to the Gas Station for Iron Fence and Iron Repair Hammer.</li>\n'
        '    <li><strong>Hold inside the diner through Night 1</strong> with repaired windows to lock in the Sunrise Shift Begins badge, then prepare for Day 6 Evil Chicken.</li>\n'
        '  </ol>\n'
        '</div>\n'
        f'<figure class="bod-figure">{fig_diner}</figure>\n'
        f'{ad_slot("heartopia_in_content", False)}\n'
        '<h2 id="core-loop">Core Day/Night Survival Loop</h2>\n'
        '<p>Bake or Die runs on a repeating supply loop: <strong>Kill Zombies &rarr; Meat Grinder &rarr; Mixer &rarr; Oven &rarr; Sell &rarr; Upgrade Defenses</strong>. Every zombie wave is both your main threat and your raw ingredient supply.</p>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_grinder}<figcaption>Drop corpses straight into the Meat Grinder at dawn so ingredients feed your Mixer immediately.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_turret}<figcaption>Once cash stabilizes, place Auto-Turret blueprints to cover window breaches during later waves.</figcaption></figure>\n'
        '</div>\n'
        '<h2 id="save-rules">Does Bake or Die Save Progress?</h2>\n'
        '<p>Players frequently lose track of what carries over between sessions. Account-level unlocks are permanent, while every match is a roguelite run that resets on death or server disconnect.</p>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Progress Type</th><th>Saves Permanently?</th><th>Notes</th></tr></thead><tbody>\n'
        '  <tr><td><strong>Gold Nuggets</strong></td><td><span class="bod-tag bod-tag-free">Yes</span></td><td>Stays on your account for purchasing permanent lobby classes.</td></tr>\n'
        '  <tr><td><strong>Unlocked Classes &amp; Levels</strong></td><td><span class="bod-tag bod-tag-free">Yes</span></td><td>Includes shop classes, Day 15/30 login classes, and seasonal event classes like Santa.</td></tr>\n'
        '  <tr><td><strong>Roblox Badges &amp; Stats</strong></td><td><span class="bod-tag bod-tag-free">Yes</span></td><td>Milestone counters (1,000 pies / 1,000 kills) persist across runs.</td></tr>\n'
        '  <tr><td><strong>Diner Layout, Turrets &amp; Ovens</strong></td><td><span class="bod-tag bod-tag-tier-S">No (Resets)</span></td><td>Every new server starts with the default un-upgraded diner.</td></tr>\n'
        '  <tr><td><strong>In-Run Cash, Guns &amp; Perks</strong></td><td><span class="bod-tag bod-tag-tier-S">No (Resets)</span></td><td>Gunsmith firearms, Perk Juices, and facility keycards apply only to the current match.</td></tr>\n'
        '</tbody></table></div>\n'
        '<h2 id="early-priorities">What to Buy First vs What to Skip</h2>\n'
        '<ul>\n'
        '  <li><strong>Buy first in the lobby:</strong> Skip Repairman (20 Nuggets). Pick <strong>Juggernaut (30 Nuggets)</strong> if you die early, or save for <strong>Gunslinger (65 Nuggets)</strong> or <strong>Doctor (75 Nuggets)</strong> while climbing toward free <strong>Scavenger (Day 15)</strong> and <strong>Mad Scientist (Day 30)</strong>. See our <a href="/bake-or-die/classes-tier-list/">All 28 Classes Tier List</a>.</li>\n'
        '  <li><strong>Buy first in a match:</strong> Upgrade your Mixer slots toward 6 slots and buy a reliable automatic firearm (SMG or M4) at the Gunsmith before Day 6 when <a href="/bake-or-die/bosses-locations/">Evil Chicken</a> hatches.</li>\n'
        '  <li><strong>Avoid baking 1-ingredient pies after Night 1:</strong> Mix vegetable, fruit, and sewer drops to multiply pie payouts—check the <a href="/bake-or-die/recipes/">Pie Recipes Database</a> for 6-slot Divine setups.</li>\n'
        '</ul>\n'
        f'{ad_slot("heartopia_in_content_2", False)}\n'
        f'<h2 id="badges">All {st["badge_count"]} Official Roblox Badges</h2>\n'
        '<p>Exact badge requirements and global award totals captured from the Roblox Badges API on December 28, 2026:</p>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Badge</th><th>Official Requirement</th><th>Players Awarded</th><th>Fastest Way to Unlock</th></tr></thead><tbody>'
        f'{"".join(badge_rows)}</tbody></table></div>\n'
        '<h2 id="nuggets">How to Farm Gold Nuggets &amp; Free Classes Fast</h2>\n'
        '<p>You do not need promo codes or Robux to build a top-tier roster. Stack these four free sources in the lobby every day:</p>\n'
        '<ul>\n'
        '  <li><strong>Daily Login Streak:</strong> Day 15 gives <strong>Scavenger</strong> (Scrap Magnet + 50% defense discount) and Day 30 gives S-tier <strong>Mad Scientist</strong> (Level 5 Hand Cannon + Crawler summons) completely free.</li>\n'
        '  <li><strong>Lobby Daily Quests:</strong> Check the board before launching a run; these are your steadiest daily Gold Nugget income.</li>\n'
        '  <li><strong>Badge Rewards Scroll:</strong> Redeem each completed milestone in-game for bonus Nuggets.</li>\n'
        '  <li><strong>Christmas Jingle Bells Shop (through Jan 16):</strong> Farm 2,000 Jingle Bells during the Dec 19 Save Christmas event to unlock S-tier <strong>Santa</strong> without spending Nuggets.</li>\n'
        '</ul>\n'
        f'<figure class="bod-figure">{fig_lobby}<figcaption>Lobby booths for Classes and Gold Nuggets—claim Daily Quests and daily login rewards here before entering a server.</figcaption></figure>\n'
        f'{ad_slot("heartopia_in_content_3", False)}\n'
        f'{faq_html}'
    )
    return render_inner_shell(pages_data, page, inner, toc), [faq_ld]


def render_classes_page(pages_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    classes = pages_data["classes"]
    tiers_order = ["S", "A", "B", "C", "D", "E", "F"]
    tier_rows_html = []
    for t in tiers_order:
        items = [c for c in classes if c["tier"] == t]
        if not items:
            continue
        chips = "".join(
            f'<a class="bod-tier-chip" href="#class-{esc(c["slug"])}">'
            f'{img_tag(c["icon"], "", loading="eager")}'
            f'<span>{esc(c["name"])}</span></a>'
            for c in items
        )
        tier_rows_html.append(
            f'<div class="bod-tier-row"><div class="bod-tier-label bod-tier-{t}">{t}</div>'
            f'<div class="bod-tier-chips">{chips}</div></div>'
        )

    table_rows = []
    entity_class_urls = {
        "santa": "/bake-or-die/santa-class-build/",
        "mad-scientist": "/bake-or-die/mad-scientist-build/",
    }
    for c in classes:
        ic = img_tag(c["icon"], "", loading="lazy", cls="bod-item-icon")
        unlock_cls = "bod-tag bod-tag-free" if c["unlock"] == "Daily Login" else "bod-tag"
        name_html = (
            f'<a href="{entity_class_urls[c["slug"]]}"><strong>{esc(c["name"])}</strong></a>'
            if c["slug"] in entity_class_urls
            else f'<strong>{esc(c["name"])}</strong>'
        )
        table_rows.append(
            f'<tr id="class-{esc(c["slug"])}" data-slug="{esc(c["slug"])}" data-tier="{esc(c["tier"])}" data-unlock="{esc(c["unlock"])}">'
            f'<td><div class="bod-cell-item">{ic}{name_html}</div></td>'
            f'<td><span class="bod-tag bod-tag-tier-{esc(c["tier"])}">{esc(c["tier"])}-Tier</span></td>'
            f'<td><span class="{unlock_cls}">{esc(c["unlock"])}</span><br><small>{esc(c["cost"])}</small></td>'
            f'<td>{esc(c["role"])}<br><small>{esc(c["weapon"])}</small></td>'
            f'<td>{esc(c["summary"])}</td></tr>'
        )

    fig_santa = img_tag("/assets/bake-or-die/frames/class-shop-santa.webp", "In-game Bake or Die class menu showing the Santa class abilities and starter roster", loading="lazy")
    fig_glad = img_tag("/assets/bake-or-die/frames/class-gladiator.webp", "Gladiator melee class standing inside the Bake or Die diner", loading="lazy")
    fig_tech = img_tag("/assets/bake-or-die/frames/class-technician.webp", "Technician class surrounded by turret and spike base defenses", loading="lazy")

    faqs = [
        {
            "q": "What is the best free class in Bake or Die?",
            "a": "Mad Scientist (unlocked free at 30 daily logins) is the strongest zero-cost class in the game, pairing a Level 5 Hand Cannon with summoned Crawler minions. Scavenger (Day 15 login) is the best free utility class for base upgrades."
        },
        {
            "q": "Is Santa worth 2,000 Jingle Bells in the Christmas Update?",
            "a": "Yes. Santa sits at the top of S-tier because the Level 5 North Pole Staff freezes crowds with Blizzard, full-heals and speeds up allies (+30%) with Christmas Cheer, and summons up to 10 Snowmen at Level 3."
        },
        {
            "q": "Should I buy Gunslinger or save for Bounty Hunter?",
            "a": "Buy Gunslinger (65 Gold Nuggets) if you need an immediate early-game gun upgrade, then move straight to Bounty Hunter later. Bounty Hunter outperforms Gunslinger with +30% gun damage, -35% recoil, Pump Shotgun start, and $2,500 bonus cash per boss kill."
        }
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Classes FAQ")

    toc = [
        ("best-by-goal", "Best Class by Goal"),
        ("class-database", f"All {st['class_count']} Classes Filter"),
        ("patch-shifts", "Dec 19 Christmas Meta Shifts"),
        ("faq", "FAQ"),
    ]

    inner = (
        '<p><strong>Patch Dec 19, 2026 (Christmas Update) &middot; Community-Reported Rankings &middot; Ranked for solo clearing &amp; late-game boss survivability.</strong> '
        'Click any class chip below to jump straight to its full stats row (filters auto-unlock if hidden).</p>\n'
        f'<div class="tier-grid" aria-label="Bake or Die class tier grid">{"".join(tier_rows_html)}</div>\n'
        f'{ad_slot("heartopia_in_content", False)}\n'
        '<h2 id="best-by-goal">Best Class by Playstyle &amp; Budget</h2>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Goal</th><th>Top Pick</th><th>Why It Wins</th><th>Main Trade-Off</th></tr></thead><tbody>\n'
        '  <tr><td><strong>Best Overall / Event</strong></td><td><a href="/bake-or-die/santa-class-build/"><strong>Santa</strong></a> (2,000 Jingle Bells)</td><td>Blizzard freeze, Christmas Cheer heal +30% speed, and 10 Snowmen at Lv.3 carry solo and squad runs.</td><td>Time-limited to the Christmas Shop (through Jan 16).</td></tr>\n'
        '  <tr><td><strong>Best 100% Free</strong></td><td><a href="/bake-or-die/mad-scientist-build/"><strong>Mad Scientist</strong></a> (Day 30 Login)</td><td>Zero Nuggets needed; Level 5 Hand Cannon + Crawler minions rival top paid classes.</td><td>Requires 30 daily logins to unlock.</td></tr>\n'
        '  <tr><td><strong>Best Permanent Solo</strong></td><td><strong>Wizard</strong> or <strong>Angel</strong></td><td>Wizard brings free healing + Illusion/Lightning AoE; Angel gives 3 self-revives at Level 3.</td><td>Higher lobby unlock tier than starter classes.</td></tr>\n'
        '  <tr><td><strong>Best Gunner</strong></td><td><strong>Bounty Hunter</strong></td><td>+30% gun damage, -35% recoil, Pump Shotgun start, and $2,500 cash per boss kill.</td><td>More expensive than early Gunslinger (65 Nuggets).</td></tr>\n'
        '  <tr><td><strong>Best Budget Starter</strong></td><td><strong>Gunslinger (65)</strong> / <strong>Doctor (75)</strong></td><td>Gunslinger boosts early gunplay; Doctor Lv.3 gives a free Revive Kit for squad runs.</td><td>Outscaled by S-tier summon/magic kits in Food Factory.</td></tr>\n'
        '</tbody></table></div>\n'
        f'<h2 id="class-database">Filter All {st["class_count"]} Playable Classes</h2>\n'
        '<div class="bod-filter-bar" role="region" aria-label="Filter Bake or Die classes">\n'
        '  <div class="bod-filter-field"><label for="class-search">Search class, weapon, or perk</label><input id="class-search" type="search" placeholder="e.g. Santa, Revive, Shotgun, Login"></div>\n'
        '  <div class="bod-filter-field"><label for="class-tier-filter">Tier</label><select id="class-tier-filter"><option value="ALL">All Tiers (S-F)</option><option value="S">S-Tier</option><option value="A">A-Tier</option><option value="B">B-Tier</option><option value="C">C-Tier</option><option value="D">D-Tier</option><option value="E">E-Tier</option><option value="F">F-Tier</option></select></div>\n'
        '  <div class="bod-filter-field"><label for="class-unlock-filter">Unlock Method</label><select id="class-unlock-filter"><option value="ALL">All Unlock Methods</option><option value="Daily Login">Free Daily Login</option><option value="Gold Nuggets">Gold Nuggets / Shop</option><option value="Seasonal Event">Seasonal Event</option></select></div>\n'
        '</div>\n'
        '<div class="bod-filter-actions">\n'
        f'  <span id="class-count" class="bod-filter-count" aria-live="polite">Showing {st["class_count"]} of {st["class_count"]} classes</span>\n'
        '  <button type="button" id="class-reset" class="bod-btn bod-btn-ghost">Reset Filters</button>\n'
        '</div>\n'
        '<div class="bod-table-wrap"><table id="class-table" class="bod-table"><thead><tr><th>Class</th><th>Tier</th><th>Unlock &amp; Cost</th><th>Role &amp; Starter</th><th>Strengths &amp; Verdict</th></tr></thead><tbody>'
        f'{"".join(table_rows)}'
        '<tr id="class-empty-row" hidden><td colspan="5">No classes match your current filters. Click Reset Filters to view all classes.</td></tr>'
        '</tbody></table></div>\n'
        f'{ad_slot("heartopia_in_content_2", False)}\n'
        '<h2 id="patch-shifts">December 19 Christmas Update Meta Shifts</h2>\n'
        '<p>Older tier lists still place Gunslinger and Gladiator at the top, but late-2026 updates shifted the meta heavily toward upgradeable magic/summon kits and self-sustain:</p>\n'
        '<ul>\n'
        '  <li><strong>Santa joins S-tier immediately:</strong> Farming 2,000 Jingle Bells before January 16 gives you freeze crowd control, burst healing, and 10 summoned snowmen that shred waves alongside <a href="/bake-or-die/bosses-locations/">Neo Snowman</a> minions.</li>\n'
        '  <li><strong>Bounty Hunter replaces Gunslinger for gun mains:</strong> Extra boss ($2,500) and civilian ($1,500) payouts accelerate your path to the $40,000 Minigun and $10,000 Pew Pew Juice.</li>\n'
        '  <li><strong>Bombastica stays strong but ammo-gated:</strong> Kaboom Cannon damage is massive, yet relying on Fire Zombie drops for Explosive Pies makes Wizard and Mad Scientist far more consistent for solo runs.</li>\n'
        '</ul>\n'
        f'<figure class="bod-figure">{fig_santa}<figcaption>In-game class selection screen showing Santa\'s North Pole Staff tiers, Christmas Cheer heal/speed buff, and Snowman summons.</figcaption></figure>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_glad}<figcaption>Gladiator excels at close-quarters melee stacking but cannot equip firearms.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_tech}<figcaption>Technician specializes in spike traps and turrets for long 24-player defense runs.</figcaption></figure>\n'
        '</div>\n'
        f'{ad_slot("heartopia_in_content_3", False)}\n'
        f'{faq_html}'
    )
    byline_extra = '<span class="bod-badge-pill">Community-Reported Tier List</span>'
    return render_inner_shell(pages_data, page, inner, toc, byline_extra), [faq_ld]


def render_codes_page(pages_data: dict, codes_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    cs = st["codes_state"]
    if not cs["live"]:
        code_status_row = (
            '<tr><td><strong>Promo Code Box</strong></td>'
            '<td><span class="bod-tag bod-tag-tier-S">Not Live Yet</span></td>'
            f'<td>No promo code redemption box exists in Bake or Die as of {esc(codes_data["updated_long"])}. Use the 4 free reward channels below or scroll down for in-game facility keypad codes.</td></tr>'
        )
        summary_line = f'0 promo codes active (code system not live yet) &middot; Checked {esc(codes_data["updated"])}'
    elif cs["active"]:
        rows = []
        for c in cs["active"]:
            rows.append(
                f'<tr><td><strong>{esc(c["code"])}</strong></td>'
                f'<td>{esc(c["reward"])}</td>'
                f'<td>Listed {esc(c["added"])} &nbsp;<button type="button" class="bod-btn bod-btn-ghost" data-copy-code="{esc(c["code"])}">Copy</button></td></tr>'
            )
        code_status_row = "".join(rows)
        summary_line = f'{cs["active_count"]} active code(s) listed by the developer &middot; Updated {esc(codes_data["updated"])}'
    else:
        code_status_row = (
            '<tr><td><strong>Active Promo Codes</strong></td>'
            '<td><span class="bod-tag">0 Active</span></td>'
            f'<td>0 active codes listed right now (checked {esc(codes_data["updated_long"])}). Use the free reward routes below until Big Bakers drops the next batch.</td></tr>'
        )
        summary_line = f'0 active codes listed right now &middot; Updated {esc(codes_data["updated"])}'

    alt_rows = "".join(
        f'<tr><td><strong>{esc(a["channel"])}</strong></td><td>{esc(a["reward"])}</td><td>{esc(a["requirement"])}</td><td>{esc(a["availability"])}</td></tr>'
        for a in codes_data["free_alternatives"]
    )
    fac_rows = "".join(
        f'<tr id="{esc(fc["id"])}"><td><strong>{esc(fc["facility"])}</strong></td><td>{esc(fc["access_type"])}</td><td>{esc(fc["universal_code"])}</td><td>{esc(fc["where_to_find"])}</td></tr>'
        for fc in codes_data["facility_codes"]
    )

    fig_lobby = img_tag("/assets/bake-or-die/frames/lobby-classes-nuggets.webp", "Bake or Die lobby view showing the Classes and Gold Nuggets booths with no promo code kiosk visible in this area", loading="eager")
    fig_under = img_tag("/assets/bake-or-die/frames/underground-facility.webp", "Green-lit Underground Facility brick corridor inside Bake or Die", loading="lazy")
    fig_hosp = img_tag("/assets/bake-or-die/frames/hospital-medkits.webp", "First-person gameplay view holding stacked white medical kits on the town street in Bake or Die", loading="lazy")

    if not cs["live"]:
        faq_first = {
            "q": "Why do some websites list working Bake or Die promo codes?",
            "a": "Because Big Bakers has not added a promo code redemption box to Bake or Die, any third-party list claiming free Gold Nugget text codes is unverified or confusing in-game keypad puzzles with social promo codes."
        }
    elif cs["active"]:
        faq_first = {
            "q": "How do I use active Bake or Die promo codes?",
            "a": f"Copy an active developer-listed code from the top table (currently {cs['active_count']} active) and enter it exactly as listed inside the in-game redemption prompt before it expires."
        }
    else:
        faq_first = {
            "q": "Why are there 0 active Bake or Die codes right now?",
            "a": "There are 0 active developer-listed promo codes at the moment. Use free daily login classes, Lobby Daily Quests, Roblox badges, and event shops while waiting for Big Bakers to post new codes."
        }

    faqs = [
        faq_first,
        {
            "q": "Can I reuse a friend's Evergreen 4-digit keypad code?",
            "a": "Only inside the exact same live server run. Every fresh match generates a new randomized 4-digit Evergreen code beside the elevator at the back of the Doomberry boss arena."
        },
        {
            "q": "Where do I put the Floppy Disk from the Mutated Mad Scientist?",
            "a": "Carry the dropped Floppy Disk back to the diner and insert it into the computer in the back room. After the cutscene finishes, the adjacent cabinet opens so you can pick up the Food Factory Keycard."
        }
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Codes & Doors FAQ")

    toc = [
        ("free-rewards", "4 Free Reward Routes"),
        ("facility-codes", "Evergreen, Hospital & Factory Doors"),
        ("evergreen-steps", "Evergreen 4-Digit Code Steps"),
        ("factory-steps", "Food Factory Keycard Steps"),
        ("official-channels", "Where Future Codes Drop"),
        ("faq", "FAQ"),
    ]

    expired_html = ""
    if cs["expired"]:
        exp_rows = "".join(
            f'<tr><td><strong>{esc(e["code"])}</strong></td><td>{esc(e.get("reward", ""))}</td><td>Expired</td></tr>'
            for e in cs["expired"]
        )
        expired_html = (
            '<details class="bod-faq-item" style="margin:12px 0 18px">'
            f'<summary>Expired Codes ({cs["expired_count"]})</summary>'
            '<div class="bod-table-wrap" style="margin:10px 14px 14px"><table class="bod-table bod-table-compact"><thead><tr><th>Code</th><th>Past Reward</th><th>Status</th></tr></thead><tbody>'
            f'{exp_rows}</tbody></table></div></details>\n'
        )

    inner = (
        f'<p><strong>{summary_line}</strong></p>\n'
        '<div class="bod-table-wrap"><table class="bod-table bod-table-compact"><thead><tr><th>Status / Code</th><th>State / Reward</th><th>Verified Details</th></tr></thead><tbody>'
        f'{code_status_row}</tbody></table></div>\n'
        f'{expired_html}'
        f'<figure class="bod-figure">{fig_lobby}<figcaption>Lobby view showing the Classes and Gold Nuggets booths; no promo code redemption kiosk appears in this lobby hub.</figcaption></figure>\n'
        f'{ad_slot("heartopia_in_content", False)}\n'
        '<h2 id="free-rewards">4 Legitimate Free Reward Routes (No Codes Needed)</h2>\n'
        '<p>Instead of chasing fake code lists, collect these guaranteed free rewards already active in-game:</p>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Channel</th><th>Free Reward</th><th>How to Claim</th><th>Availability</th></tr></thead><tbody>'
        f'{alt_rows}</tbody></table></div>\n'
        '<h2 id="facility-codes">In-Game Facility Passcodes &amp; Locked Doors</h2>\n'
        '<p>Many players searching for "Bake or Die codes" actually need the locked map doors—especially the <strong>Evergreen Science Facility keypad</strong>, the <strong>Hospital</strong>, and the <strong>Food Factory</strong>. Here is every lock at a glance:</p>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Facility</th><th>Lock Type</th><th>Static Code?</th><th>Exact Unlock Route</th></tr></thead><tbody>'
        f'{fac_rows}</tbody></table></div>\n'
        f'{ad_slot("heartopia_in_content_2", False)}\n'
        '<h2 id="evergreen-steps">How to Get the Evergreen Science Facility 4-Digit Code</h2>\n'
        '<ol>\n'
        '  <li>Defeat <strong>Evil Chicken</strong> (Day 6) and <strong>Moopocalypse</strong> in the Barn to collect the <strong>Sewer Key</strong>.</li>\n'
        '  <li>Clear the Sewers boss (<strong>King Biggie Cheese</strong>, or <strong>The Gingerbread Man</strong> during the December Christmas event) to unlock the red access doors to the Underground Facility behind the diner.</li>\n'
        '  <li>Push through the Underground Facility until you defeat the <strong>Doomberry</strong> boss.</li>\n'
        '  <li>Check beside the <strong>rear elevator</strong> inside the Doomberry room to read your session\'s randomized 4-digit code.</li>\n'
        '  <li>Ride the elevator up into the <strong>Hospital</strong>, clear every zombie on the second floor to permanently open the ground-floor doors, step outside to the Evergreen gate, and type your 4 digits into the keypad.</li>\n'
        '</ol>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_under}<figcaption>Inside the green-lit Underground Facility brick corridor on the walkthrough route toward the Doomberry arena.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_hosp}<figcaption>Stock medical kits before entering late-game facilities like the Hospital and Evergreen Science Facility.</figcaption></figure>\n'
        '</div>\n'
        '<h2 id="factory-steps">How to Get the Food Factory Keycard</h2>\n'
        '<ol>\n'
        '  <li>Enter the unlocked Evergreen Science Facility and defeat the <strong>Mutated Mad Scientist</strong> boss (see our <a href="/bake-or-die/bosses-locations/">All 8 Bosses Guide</a>).</li>\n'
        '  <li>Pick up the <strong>Floppy Disk</strong> dropped upon defeat.</li>\n'
        '  <li>Return to the diner and insert the Floppy Disk into the <strong>back-room computer</strong> to trigger the story cutscene.</li>\n'
        '  <li>Once the cutscene ends, loot the <strong>Food Factory Keycard</strong> from the unlocked cabinet right beside the computer.</li>\n'
        '  <li>Carry the Keycard to the far left side of the map and swipe the card reader at the Food Factory entrance.</li>\n'
        '</ol>\n'
        '<h2 id="official-channels">Where Official Codes Will Appear First</h2>\n'
        f'<p>If Big Bakers adds a promo code box in a future patch, verified codes will post on the <a href="{esc(pages_data["roblox_url"])}" target="_blank" rel="noopener noreferrer">official Bake or Die Roblox page</a> and the <a href="{esc(pages_data["group_url"])}" target="_blank" rel="noopener noreferrer">Big Bakers Roblox Group</a>. Check back after major updates for refreshed status.</p>\n'
        f'{ad_slot("heartopia_in_content_3", False)}\n'
        f'{faq_html}'
    )
    return render_inner_shell(pages_data, page, inner, toc), [faq_ld]


def render_recipes_page(pages_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    cats = sorted({r["category"] for r in pages_data["recipes"]})
    cat_opts = "".join(f'<option value="{esc(c)}">{esc(c)}</option>' for c in cats)
    rows = []
    for idx_r, r in enumerate(pages_data["recipes"]):
        ic = img_tag(r["icon"], "", loading="lazy", cls="bod-item-icon")
        rows.append(
            f'<tr id="recipe-{esc(r["id"])}" data-slug="{esc(r["id"])}" data-cat="{esc(r["category"])}" data-name="{esc(r["name"])}" data-order="{idx_r}">'
            f'<td><div class="bod-cell-item">{ic}<strong>{esc(r["name"])}</strong></div></td>'
            f'<td><span class="bod-tag">{esc(r["category"])}</span></td>'
            f'<td>{esc(r["source"])}</td>'
            f'<td>{esc(r["slots"])}</td>'
            f'<td><strong>{esc(r["payout"])}</strong></td>'
            f'<td>{esc(r["notes"])}</td></tr>'
        )

    fig_grape = img_tag("/assets/bake-or-die/frames/recipe-inferno-grape-pie.webp", "In-game Recipe Book showing Divine Inferno Grape Pie with Best Price $1,675 and 6-slot recipe", loading="eager")
    fig_pea = img_tag("/assets/bake-or-die/frames/recipe-spicy-green-pea-pie.webp", "In-game Recipe Book showing Divine Spicy Green Pea Pie with Best Price $1,622 and 6-slot recipe", loading="lazy")
    fig_mixer = img_tag("/assets/bake-or-die/frames/mixer-machine.webp", "In-game 0/6 slot Mixer station with side ingredient storage bin", loading="lazy")
    fig_oven = img_tag("/assets/bake-or-die/frames/oven-machine.webp", "Red Oven machine connected to Conveyor Belts on the diner floor", loading="lazy")

    faqs = [
        {
            "q": "What makes a pie sell for more money in Bake or Die?",
            "a": "Three factors scale pie payout: filling all upgraded Mixer slots (scaling from 3 up to 6 slots), mixing rarer ingredients from variant zombies, Sewers, and bosses, and stacking six distinct ingredients for top-rarity Divine combinations."
        },
        {
            "q": "How do I craft Explosive Pies for the Bombastica class?",
            "a": "Combine Explosive Meat dropped by Fire Zombies with at least one other meat type in your Mixer, then bake the batch in the Oven to reload the Kaboom Cannon."
        },
        {
            "q": "Where do I get Auto-Mixer, Conveyor Belts, and Oven Upgrader blueprints?",
            "a": "Defeat King Biggie Cheese in the Sewers for the Auto-Mixer blueprint, loot the Supermarket near Evergreen for the Oven Upgrader blueprint, and clear the Hospital (via the Doomberry elevator) for Conveyor Belts."
        }
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Recipes & Bakery FAQ")

    toc = [
        ("recipe-db", "Searchable Pie & Ingredient Table"),
        ("divine-examples", "6-Slot Divine Pie Examples"),
        ("five-star", "Five Star Flavor Badge"),
        ("automation", "Automated Bakery Chain"),
        ("faq", "FAQ"),
    ]

    inner = (
        '<div class="bod-answer-box">\n'
        '  <p><strong>Best Pie Strategy:</strong> Stop baking single-meat pies after Night 1. Upgrade your Mixer from 3 to 6 slots and mix variant, Sewer, and boss drops—6-slot Divine pies like <strong>Inferno Grape Pie ($1,675)</strong> and <strong>Spicy Green Pea Pie ($1,622)</strong> fund endgame guns far faster than plain Zombie Meat.</p>\n'
        '</div>\n'
        '<h2 id="recipe-db">Searchable Pie &amp; Ingredient Table</h2>\n'
        '<div class="bod-filter-bar" role="region" aria-label="Filter Bake or Die recipes and ingredients">\n'
        '  <div class="bod-filter-field"><label for="recipe-search">Search pie, ingredient, or boss source</label><input id="recipe-search" type="search" placeholder="e.g. Divine, Explosive, Doomberry, Cheese, Yeast"></div>\n'
        f'  <div class="bod-filter-field"><label for="recipe-cat-filter">Category</label><select id="recipe-cat-filter"><option value="ALL">All Categories</option>{cat_opts}</select></div>\n'
        '  <div class="bod-filter-field"><label for="recipe-sort">Sort by</label><select id="recipe-sort"><option value="default">Default (Value / Progression)</option><option value="name">Name (A-Z)</option><option value="category">Category (A-Z)</option></select></div>\n'
        '</div>\n'
        '<div class="bod-filter-actions">\n'
        f'  <span id="recipe-count" class="bod-filter-count" aria-live="polite">Showing {st["recipe_count"]} of {st["recipe_count"]} pies &amp; ingredients</span>\n'
        '  <button type="button" id="recipe-reset" class="bod-btn bod-btn-ghost">Reset Filters</button>\n'
        '</div>\n'
        '<div class="bod-table-wrap"><table id="recipe-table" class="bod-table"><thead><tr><th>Pie / Ingredient</th><th>Category</th><th>Source</th><th>Slots</th><th>Value / Role</th><th>Strategy Notes</th></tr></thead><tbody>'
        f'{"".join(rows)}'
        '<tr id="recipe-empty-row" hidden><td colspan="6">No pies or ingredients match that filter. Click Reset Filters to see the full table.</td></tr>'
        '</tbody></table></div>\n'
        f'{ad_slot("heartopia_in_content", False)}\n'
        '<h2 id="divine-examples">In-Game 6-Slot Divine Pie Payouts</h2>\n'
        '<p>Filling all six Mixer slots with elemental/variant ingredients unlocks Divine-tier Recipe Book entries that break past $1,600 per pie:</p>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_grape}<figcaption>Divine Inferno Grape Pie: in-game Recipe Book Best Price $1,675 across 6 ingredient slots.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_pea}<figcaption>Divine Spicy Green Pea Pie: in-game Recipe Book Best Price $1,622 across 6 ingredient slots.</figcaption></figure>\n'
        '</div>\n'
        '<h2 id="five-star">How to Unlock the Five Star Flavor Badge</h2>\n'
        '<p>The official <strong>Five Star Flavor</strong> Roblox badge requires baking a single pie with <strong>6 unique ingredients</strong>. Follow this reliable mid-game mix:</p>\n'
        '<ol>\n'
        '  <li>Upgrade your Mixer capacity to <strong>6 slots</strong> at the diner.</li>\n'
        '  <li>Gather 6 different items before clicking bake: <strong>Zombie Meat</strong> (standard), <strong>Carrot</strong> or <strong>Yeast</strong> (vegetable zombies), <strong>Banana</strong> or <strong>Tomato</strong> (fruit zombies), <strong>Cheese</strong> (Sewers), <strong>Egg</strong> (Evil Chicken), and <strong>Milk</strong> (Moopocalypse).</li>\n'
        '  <li>Drop one of each into the Mixer and finish baking in the Oven to trigger the badge instantly.</li>\n'
        '</ol>\n'
        f'{ad_slot("heartopia_in_content_2", False)}\n'
        '<h2 id="automation">Automated Pie Factory Blueprint Chain</h2>\n'
        '<p>Once you start chasing the <strong>Master Baker (1,000 pies)</strong> badge or surviving past Night 20, automate baking so you can stay on combat duty:</p>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Station</th><th>Role in Chain</th><th>Where to Unlock Blueprint</th></tr></thead><tbody>\n'
        '  <tr><td><strong>1. Vacuum Backpack</strong></td><td>Sucks corpses directly into inventory for fast Grinder drop-offs</td><td>Defeat <strong>Evil Chicken</strong> (Day 6 Farmyard)</td></tr>\n'
        '  <tr><td><strong>2. Meat Grinder</strong></td><td>Converts corpses into raw pie ingredients</td><td>Built into the diner from Day 1</td></tr>\n'
        '  <tr><td><strong>3. Conveyor Belts</strong></td><td>Links Grinder &rarr; Auto-Mixer &rarr; Oven automatically</td><td>Loot inside the <strong>Hospital</strong> (via Doomberry elevator)</td></tr>\n'
        '  <tr><td><strong>4. Auto-Mixer</strong></td><td>Mixes full batches automatically and stores overflow in side bin</td><td>Defeat <strong>King Biggie Cheese</strong> in the Sewers</td></tr>\n'
        '  <tr><td><strong>5. Oven Upgrader</strong></td><td>Accelerates bake speed and raises output per wave</td><td>Loot inside the <strong>Supermarket</strong> (right side near Evergreen)</td></tr>\n'
        '</tbody></table></div>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_mixer}<figcaption>Upgraded 6-slot Mixer showing ingredient counter and overflow side box.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_oven}<figcaption>Conveyor Belts feeding straight through the Oven cut manual kitchen downtime to near zero.</figcaption></figure>\n'
        '</div>\n'
        f'{ad_slot("heartopia_in_content_3", False)}\n'
        f'{faq_html}'
    )
    return render_inner_shell(pages_data, page, inner, toc), [faq_ld]


def render_bosses_page(pages_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    boss_rows = "".join(
        f'<tr><td><strong>{esc(b["order"])}</strong></td><td><strong>{esc(b["name"])}</strong></td>'
        f'<td>{esc(b["location"])}</td><td>{esc(b["unlocks"])}</td><td>{esc(b["tip"])}</td></tr>'
        for b in pages_data["bosses"]
    )
    perk_rows = "".join(
        f'<tr><td><strong>{esc(p["name"])}</strong></td><td>{esc(p["effect"])}</td><td>{esc(p["location"])}</td><td>{esc(p["cost_note"])}</td></tr>'
        for p in pages_data["perks"]
    )
    bp_rows = "".join(
        f'<tr><td><strong>{esc(x["item"])}</strong></td><td>{esc(x["location"])}</td><td><span class="bod-tag">{esc(x["priority"])}</span></td></tr>'
        for x in pages_data["blueprints"]
    )

    fig_map = img_tag("/assets/bake-or-die/frames/world-map-overview.webp", "Overhead view of the Bake or Die desert town map and road network", loading="eager")
    fig_chicken = img_tag("/assets/bake-or-die/frames/boss-evil-chicken.webp", "Evil Chicken boss fight with health bar in the Bake or Die farmyard", loading="lazy")
    fig_cow = img_tag("/assets/bake-or-die/frames/boss-moopocalypse.webp", "Moopocalypse giant cow boss charging outside the Barn", loading="lazy")
    fig_ferm = img_tag("/assets/bake-or-die/frames/boss-fermented-one.webp", "Glowing green mutated final boss combat inside the Food Factory", loading="lazy")
    fig_train = img_tag("/assets/bake-or-die/frames/boss-christmas-train.webp", "Christmas event train rolling into town for the Night 20 Neo Snowman boss wave", loading="lazy")
    fig_vend = img_tag("/assets/bake-or-die/frames/perk-vending-machine.webp", "In-game DRINKS perk vending machine displaying bottled boosts", loading="lazy")
    fig_guns = img_tag("/assets/bake-or-die/frames/gunsmith-shop.webp", "Interior of the Gunsmith shop with firearms mounted along the display wall", loading="lazy")
    fig_bp = img_tag("/assets/bake-or-die/frames/blueprints-table.webp", "Blueprints Crafting Machine 2000 workbench inside the diner", loading="lazy")

    faqs = [
        {
            "q": "What order should I fight the bosses in Bake or Die?",
            "a": "Follow the unlock chain: 1) Evil Chicken (Day 6 Farmyard) -> 2) Moopocalypse (Barn, drops Sewer Key) -> 3) King Biggie Cheese or Christmas Gingerbread Man (Sewers) -> 4) Doomberry (Underground Facility, reveals 4-digit Evergreen code) -> 5) Mutated Mad Scientist (Evergreen, drops Floppy Disk) -> 6) Grimcrust Supreme -> 7) Dr. Vincent Green / The Fermented One (Food Factory)."
        },
        {
            "q": "When does the Neo Snowman Christmas boss spawn?",
            "a": "The Christmas train rolls into town carrying Neo Snowman starting on Night 20, then returns every 10 nights after that (Night 30, 40, 50, and so on) alongside Zombie Elves and Gingerbread Men."
        },
        {
            "q": "How do you get the Minigun and Raygun?",
            "a": "Buy the Raygun directly inside the Evergreen Science Facility lab (no crafting blueprint needed). Buy the Minigun for $40,000 inside the Food Factory on Floor 1, Room 4—it holds 250 rounds but cannot be upgraded at the Reconstructor."
        }
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Bosses & Locations FAQ")

    toc = [
        ("boss-order", f"All {st['boss_count']} Bosses in Order"),
        ("christmas-boss", "Neo Snowman Train"),
        ("perks", f"All {st['perk_count']} Perk Juices"),
        ("blueprints", "Blueprints, Minigun & Raygun"),
        ("weapons-note", "Upgradeable Guns"),
        ("faq", "FAQ"),
    ]

    inner = (
        '<div class="bod-answer-box">\n'
        '  <p><strong>Boss Order:</strong> Evil Chicken (Day 6) &rarr; Moopocalypse (Barn) &rarr; Sewer Boss &rarr; Doomberry (note 4-digit code) &rarr; Hospital (2F) &rarr; Mad Scientist (Floppy Disk) &rarr; Food Factory (Grimcrust Supreme &rarr; The Fermented One).</p>\n'
        '</div>\n'
        f'<figure class="bod-figure">{fig_map}</figure>\n'
        f'{ad_slot("heartopia_in_content", False)}\n'
        f'<h2 id="boss-order">All {st["boss_count"]} Bosses in Progression Order</h2>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>#</th><th>Boss</th><th>Spawn Location &amp; Timing</th><th>Key Unlocks &amp; Drops</th><th>Combat Tip</th></tr></thead><tbody>'
        f'{boss_rows}</tbody></table></div>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_chicken}<figcaption>Boss 1: Evil Chicken hatches from the giant farmyard egg on Day 6 and unlocks the Vacuum Backpack blueprint.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_cow}<figcaption>Boss 2: Moopocalypse spawns at the Barn next morning, dropping the Sewer Key and opening Speed Juice.</figcaption></figure>\n'
        '</div>\n'
        '<h2 id="christmas-boss">Christmas Event: Neo Snowman &amp; Reworked Sewer Boss</h2>\n'
        '<p>During the December 19 Save Christmas update (shop active through January 16), Santa crashes into town by <strong>Day 5</strong> to start the seasonal questline, the reworked Sewers feature <strong>The Gingerbread Man</strong>, and the holiday train brings <strong>Neo Snowman</strong> starting on <strong>Night 20</strong> (repeating every 10 nights). Sidestep Snowball Charge and scatter on Ice Fall to farm Jingle Bells safely for the <a href="/bake-or-die/classes-tier-list/?class=santa#class-table">Santa class (2,000 Jingle Bells)</a>.</p>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_train}<figcaption>The Christmas event train pulls into town starting on Night 20 and repeats every 10 nights.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_ferm}<figcaption>Endgame Food Factory climax: save healing cooldowns and Revive Kits for The Fermented One.</figcaption></figure>\n'
        '</div>\n'
        f'{ad_slot("heartopia_in_content_2", False)}\n'
        f'<h2 id="perks">All {st["perk_count"]} Perk Juice Locations</h2>\n'
        '<p>Collect these five permanent-for-the-run Perk Juices as you open each map sector:</p>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Perk Juice</th><th>Effect</th><th>Exact Location</th><th>Unlock / Cost Note</th></tr></thead><tbody>'
        f'{perk_rows}</tbody></table></div>\n'
        f'<figure class="bod-figure">{fig_vend}<figcaption>Look for DRINKS vending machines inside the Diner, Convenience Store, Barn, Underground Lab, and Food Factory 3F.</figcaption></figure>\n'
        '<h2 id="blueprints">Blueprints, Raygun, Minigun &amp; Revive Kit Locations</h2>\n'
        '<p>Need the Evergreen keypad or Food Factory Keycard steps? Jump to our <a href="/bake-or-die/codes/#facility-codes">Facility Passcodes &amp; Doors Guide</a>. For crafting blueprints and endgame gear:</p>\n'
        '<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Item / Blueprint</th><th>Where to Find or Buy</th><th>Priority</th></tr></thead><tbody>'
        f'{bp_rows}</tbody></table></div>\n'
        '<div class="bod-fig-grid">\n'
        f'  <figure class="bod-figure">{fig_bp}<figcaption>Deposit wood and metal scrap at the Blueprints Crafting Machine 2000 to build fences, turrets, and automation.</figcaption></figure>\n'
        f'  <figure class="bod-figure">{fig_guns}<figcaption>Gunsmith wall stocks Revolver, Semi-Auto Pistol, Sawed-Off, Pump Shotgun, M1 Grand, SMG, M4, DMR, and Exo Rifle.</figcaption></figure>\n'
        '</div>\n'
        '<h2 id="weapons-note">Which Firearms Can Be Upgraded?</h2>\n'
        '<p>Use the Evergreen Reconstructor to upgrade standard Gunsmith rifles and special weapons—including <strong>Revolver, Semi-Auto Pistol, Sawed-Off, M1 Grand (pierces multiple enemies), SMG, M4, DMR, Exo Rifle, Raygun, and Za Vonderblast&eacute;</strong> (from the Mysterious Traveling Salesman). Note that the <strong>$40,000 Minigun</strong> cannot be upgraded, so pair it with <strong>Pow Pow Juice</strong> and <strong>Pew Pew Juice</strong> instead.</p>\n'
        f'{ad_slot("heartopia_in_content_3", False)}\n'
        f'{faq_html}'
    )
    return render_inner_shell(pages_data, page, inner, toc), [faq_ld]


def render_class_entity_page(pages_data: dict, page: dict, st: dict, class_slug: str) -> tuple[str, list[dict]]:
    cls_item = next((c for c in pages_data["classes"] if c["slug"] == class_slug), pages_data["classes"][0])
    s_a_peers = [c for c in pages_data["classes"] if c["tier"] in ("S", "A") and c["slug"] != class_slug][:6]
    perks = pages_data["perks"]
    bosses = pages_data["bosses"]

    peer_rows = []
    entity_urls = {"santa": "/bake-or-die/santa-class-build/", "mad-scientist": "/bake-or-die/mad-scientist-build/"}
    for c in s_a_peers:
        ic = img_tag(c["icon"], "", loading="lazy", cls="bod-item-icon")
        href = entity_urls.get(c["slug"], f'/bake-or-die/classes-tier-list/?class={esc(c["slug"])}#class-{esc(c["slug"])}')
        peer_rows.append(
            f'<tr><td><div class="bod-cell-item">{ic}<a href="{href}"><strong>{esc(c["name"])}</strong></a></div></td>'
            f'<td><span class="bod-tag bod-tag-tier-{esc(c["tier"])}">{esc(c["tier"])}-Tier</span></td>'
            f'<td>{esc(c["unlock"])}<br><small>{esc(c["cost"])}</small></td>'
            f'<td>{esc(c["role"])}<br><small>{esc(c["weapon"])}</small></td>'
            f'<td>{esc(c["summary"])}</td></tr>'
        )

    perk_rows = "".join(
        f'<tr><td><strong>{esc(p["name"])}</strong></td><td>{esc(p.get("cost_note", ""))}</td><td>{esc(p["location"])}</td><td>{esc(p["effect"])}</td></tr>'
        for p in perks
    )
    boss_rows = "".join(
        f'<tr><td><strong>#{b["order"]} {esc(b["name"])}</strong></td><td>{esc(b["location"])}</td><td>{esc(b["unlocks"])}</td><td>{esc(b["tip"])}</td></tr>'
        for b in bosses
    )

    if class_slug == "santa":
        hero_fig = img_tag("/assets/bake-or-die/frames/class-shop-santa.webp", "Bake or Die class menu highlighting Santa's North Pole Staff, Blizzard freeze, and Snowman summons", loading="eager")
        boss_fig = img_tag("/assets/bake-or-die/frames/boss-christmas-train.webp", "Neo Snowman boss encounter at the Christmas Train event in Bake or Die", loading="lazy")
        playstyle_bullets = (
            '<li><strong>Freeze-first wave control:</strong> Open heavy zombie nights and boss adds with Blizzard so melee swarms stall before reaching the diner door.</li>\n'
            '<li><strong>Christmas Cheer tempo:</strong> Trigger Christmas Cheer whenever teammates drop below 60% HP to restore full health and gain the +30% speed burst for kiting bosses.</li>\n'
            '<li><strong>Snowman wall at Level 3+:</strong> Keep your North Pole Staff upgrading early—fielding up to 10 Snowmen absorbs boss aggro while you haul corpses into the Grinder and bake high-tier pies.</li>\n'
        )
        other_link = '<a href="/bake-or-die/mad-scientist-build/">Mad Scientist (Free Day 30 S-Tier)</a>'
        faqs = [
            {
                "q": "How do you unlock the Santa class in Bake or Die?",
                "a": "Santa costs 2,000 Jingle Bells in the seasonal Christmas Shop (available during the December 19 Christmas Update event window). Farm Jingle Bells through winter rounds and the Christmas Train encounter.",
            },
            {
                "q": "Why is Santa ranked S-Tier in Bake or Die?",
                "a": "Santa combines crowd control, squad sustain, and summons in one starter kit: Blizzard freezes incoming waves, Christmas Cheer restores full HP with +30% ally speed, and Level 3 summons up to 10 Snowmen.",
            },
            {
                "q": "Which Perk Juices pair best with Santa?",
                "a": "Prioritize speed, stamina, and durability juices from the Bosses & Perks locations guide so you can kite late bosses like The Fermented One and Neo Snowman while your Snowmen hold aggro.",
            },
            {
                "q": "How does Santa compare to free Mad Scientist?",
                "a": "Santa brings superior squad healing and wave freezing during the Christmas event, while Mad Scientist costs zero event currency (free at Day 30 daily login) and scales explosive Hand Cannon DPS with Crawler summons.",
            },
        ]
    else:
        hero_fig = img_tag("/assets/bake-or-die/frames/boss-fermented-one.webp", "Endgame boss encounter with Dr. Vincent Green / The Fermented One in Bake or Die", loading="eager")
        boss_fig = img_tag("/assets/bake-or-die/frames/gunsmith-shop.webp", "Bake or Die Gunsmith Shop for pairing endgame firearms and upgrades alongside Mad Scientist", loading="lazy")
        playstyle_bullets = (
            '<li><strong>Zero-cost S-tier unlock:</strong> Claim 30 daily logins to unlock Mad Scientist without spending Gold Nuggets, Rainbow Pies, or seasonal Jingle Bells.</li>\n'
            '<li><strong>Rush Hand Cannon Level 5:</strong> Every upgrade level spikes explosive AoE damage; hitting Level 5 adds summoned Crawler minions that draw boss aggro in tight corridors.</li>\n'
            '<li><strong>Solo boss clearing loop:</strong> Pair Hand Cannon + Crawlers with high-payout Divine pies (<a href="/bake-or-die/recipes/">Recipes Database</a>) to afford Perk Juices and the $40,000 Minigun earlier.</li>\n'
        )
        other_link = '<a href="/bake-or-die/santa-class-build/">Santa (Christmas Event S-Tier)</a>'
        faqs = [
            {
                "q": "How do you unlock Mad Scientist for free in Bake or Die?",
                "a": "Mad Scientist unlocks automatically for free on your Day 30 daily login reward—no Gold Nuggets, Rainbow Pies, or seasonal currency required.",
            },
            {
                "q": "What makes Mad Scientist's Level 5 Hand Cannon S-Tier?",
                "a": "Upgrading the Hand Cannon to Level 5 combines heavy explosive damage with summoned Crawler minions, letting solo players clear mobs and distract bosses at the same time.",
            },
            {
                "q": "Which class should I use before reaching Day 30 for Mad Scientist?",
                "a": "Use Juggernaut (30 Gold Nuggets) or Gunslinger (65 Gold Nuggets) during early logins, claim Scavenger free at Day 15 for base upgrades, and transition directly into Mad Scientist on Day 30.",
            },
            {
                "q": "Can Mad Scientist solo all 8 bosses including Food Factory?",
                "a": "Yes. Once the Hand Cannon reaches Level 5 and you stock Perk Juices plus Divine pie cash for late firearms, Mad Scientist comfortably clears every boss through Dr. Vincent Green / The Fermented One.",
            },
        ]

    faq_html, faq_ld = render_faq_section(faqs, f"{cls_item['name']} Build FAQ")
    toc = [
        ("overview", f"{cls_item['name']} Kit & Unlock"),
        ("perks", f"Best Perk Juices ({len(perks)})"),
        ("boss-route", f"Boss Routing ({len(bosses)} Bosses)"),
        ("compare", "Compare Top S & A-Tier Classes"),
        ("faq", "FAQ"),
    ]
    ic_big = img_tag(cls_item["icon"], "", loading="eager", cls="bod-item-icon")
    inner = (
        f'<div class="bod-callout" id="overview"><div class="bod-cell-item" style="margin-bottom:8px;">{ic_big}<strong>{esc(cls_item["name"])}</strong> '
        f'<span class="bod-tag bod-tag-tier-{esc(cls_item["tier"])}">{esc(cls_item["tier"])}-Tier</span> '
        f'<span class="bod-tag">{esc(cls_item["unlock"])}</span></div>'
        f'<p><strong>Cost:</strong> {esc(cls_item["cost"])} &middot; <strong>Role:</strong> {esc(cls_item["role"])} &middot; <strong>Starter Weapon:</strong> {esc(cls_item["weapon"])}</p>'
        f'<p>{esc(cls_item["summary"])}</p>'
        f'<p><a class="bod-btn" href="/bake-or-die/classes-tier-list/?class={esc(class_slug)}#class-{esc(class_slug)}">Filter {esc(cls_item["name"])} in All {st["class_count"]} Classes</a> '
        f'&middot; Compare with {other_link}</p></div>\n'
        f'<figure class="bod-figure">{hero_fig}<figcaption>{esc(cls_item["name"])} ({esc(cls_item["weapon"])}) overview in Bake or Die.</figcaption></figure>\n'
        f'<ul>{playstyle_bullets}</ul>\n'
        f'{ad_slot("heartopia_in_content", False)}\n'
        f'<h2 id="perks">Best Perk Juices to Pair With {esc(cls_item["name"])}</h2>\n'
        '<p>Invest early Divine pie profits (<a href="/bake-or-die/recipes/">Pie Recipes &amp; Auto Bakery</a>) into these five permanent-run Perk Juices:</p>\n'
        f'<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Perk Juice</th><th>Cost</th><th>Location</th><th>Effect</th></tr></thead><tbody>{perk_rows}</tbody></table></div>\n'
        f'{ad_slot("heartopia_in_content_2", False)}\n'
        f'<h2 id="boss-route">{esc(cls_item["name"])} Boss Order &amp; Facility Routing ({len(bosses)} Bosses)</h2>\n'
        f'<figure class="bod-figure">{boss_fig}<figcaption>Prepare weapon upgrades and Perk Juices before pushing late-game bosses and event encounters.</figcaption></figure>\n'
        f'<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Boss</th><th>Location</th><th>Unlocks</th><th>Combat Tip</th></tr></thead><tbody>{boss_rows}</tbody></table></div>\n'
        f'<h2 id="compare">How {esc(cls_item["name"])} Compares to Other S &amp; A-Tier Classes</h2>\n'
        f'<div class="bod-table-wrap"><table class="bod-table"><thead><tr><th>Class</th><th>Tier</th><th>Unlock &amp; Cost</th><th>Role &amp; Starter</th><th>Verdict</th></tr></thead><tbody>{"".join(peer_rows)}</tbody></table></div>\n'
        f'{ad_slot("heartopia_in_content_3", False)}\n'
        f'{faq_html}'
    )
    byline_extra = f'<span class="bod-badge-pill">{esc(cls_item["tier"])}-Tier Class Build</span>'
    return render_inner_shell(pages_data, page, inner, toc, byline_extra), [faq_ld]


def render_about_page(pages_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    inner = (
        '<div class="bod-answer-box">\n'
        '  <p><strong>Unofficial Fan Section:</strong> This Bake or Die guide hub is published on Heartopia.Life and is not affiliated with, endorsed by, or sponsored by Big Bakers or Roblox Corporation.</p>\n'
        '</div>\n'
        '<h2>What This Section Covers</h2>\n'
        f'<p>Our Bake or Die hub focuses on practical survival and progression tools for active Roblox players: a filterable <a href="/bake-or-die/classes-tier-list/">All {st["class_count"]} Classes Tier List</a>, verified <a href="/bake-or-die/codes/">Codes &amp; Facility Door Routes</a> (Evergreen keypad, Hospital, and Food Factory Keycard), a searchable <a href="/bake-or-die/recipes/">Pie Recipes &amp; Automation Database</a>, and an ordered <a href="/bake-or-die/bosses-locations/">All {st["boss_count"]} Bosses, Perk Juices &amp; Blueprints Walkthrough</a>.</p>\n'
        '<h2>How We Verify Facts</h2>\n'
        '<ul>\n'
        '  <li><strong>Official Roblox APIs:</strong> Experience metadata, player counts, visit totals, update timestamps, and all 6 Roblox badge descriptions are pulled directly from Roblox public game and badge endpoints (Place ID 86479448397834, Universe ID 7488668004).</li>\n'
        '  <li><strong>In-Game Visual Verification:</strong> Recipe prices (such as Divine Inferno Grape Pie at $1,675 and Spicy Green Pea Pie at $1,622), lobby shop layouts, class skill panels, and boss sequences are checked against real gameplay screenshots and patch footage.</li>\n'
        '  <li><strong>Clear Separation of Community Meta:</strong> Class tier rankings and strategy tips are explicitly labeled as community-reported meta rather than official developer rankings, and updated when seasonal patches such as the December 19 Christmas Update land.</li>\n'
        '</ul>\n'
        '<h2>Corrections &amp; Privacy</h2>\n'
        f'<p>Spotted a newly added promo code box, changed Nugget cost, or moved blueprint? Reach us on our <a href="/bake-or-die/contact/">Contact &amp; Corrections page</a>. Hosting, analytics, and ad disclosures for this section are documented in the <a href="/privacy/#bake-or-die">Heartopia.Life Privacy Policy (Bake or Die section)</a>. This About page carries zero advertising scripts.</p>\n'
    )
    return render_inner_shell(pages_data, page, inner), []


def render_contact_page(pages_data: dict, page: dict) -> tuple[str, list[dict]]:
    email = pages_data["contact_email"]
    inner = (
        '<div class="bod-answer-box">\n'
        f'  <p><strong>Editorial Contact:</strong> Email <a href="mailto:{esc(email)}">{esc(email)}</a> with <em>Bake or Die</em> in the subject line for factual corrections, newly launched promo codes, or broken guide links.</p>\n'
        '</div>\n'
        '<h2>What to Include in a Correction</h2>\n'
        '<ul>\n'
        '  <li><strong>Page URL:</strong> Tell us which guide page needs an update (for example <code>/bake-or-die/classes-tier-list/</code> or <code>/bake-or-die/codes/</code>).</li>\n'
        '  <li><strong>Patch Context:</strong> Mention the update name (such as Christmas Update or a new seasonal patch) and what changed in-game.</li>\n'
        '  <li><strong>Exact Detail:</strong> Include the updated Gold Nugget cost, recipe payout, boss spawn day, or official Big Bakers announcement text.</li>\n'
        '</ul>\n'
        '<h2>Scope &amp; Response</h2>\n'
        '<p>Heartopia.Life is an unofficial fan site. We cannot restore lost Roblox accounts, refund Robux, or appeal in-game moderation—for account issues, use official Roblox Support or the Big Bakers Roblox Group. This Contact page loads zero advertising scripts.</p>\n'
    )
    return render_inner_shell(pages_data, page, inner), []


def render_page_html(pages_data: dict, codes_data: dict, page: dict, st: dict,
                     theme_v: str, hub_v: str, app_v: str) -> str:
    slug = page["slug"]
    is_hub = slug == ""
    is_plain = bool(page.get("plain"))
    title = format_text(page["title"], st)
    desc = format_text(page["description"], st)
    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    extra_ld: list[dict] = []
    if is_hub:
        main_html, extra_ld = render_hub_body(pages_data, codes_data, st)
    elif slug == "beginner-guide":
        main_html, extra_ld = render_beginner_page(pages_data, page, st)
    elif slug == "classes-tier-list":
        main_html, extra_ld = render_classes_page(pages_data, page, st)
    elif slug == "codes":
        main_html, extra_ld = render_codes_page(pages_data, codes_data, page, st)
    elif slug == "recipes":
        main_html, extra_ld = render_recipes_page(pages_data, page, st)
    elif slug == "bosses-locations":
        main_html, extra_ld = render_bosses_page(pages_data, page, st)
    elif slug == "santa-class-build":
        main_html, extra_ld = render_class_entity_page(pages_data, page, st, "santa")
    elif slug == "mad-scientist-build":
        main_html, extra_ld = render_class_entity_page(pages_data, page, st, "mad-scientist")
    elif slug == "about":
        main_html, extra_ld = render_about_page(pages_data, page, st)
    elif slug == "contact":
        main_html, extra_ld = render_contact_page(pages_data, page)
    else:
        raise ValueError(f"Unknown slug: {slug}")

    # BreadcrumbList JSON-LD
    if is_hub:
        crumbs_ld = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Bake or Die", "item": canonical},
            ],
        }
    else:
        crumbs_ld = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Bake or Die", "item": SITE + pages_data["hub_url"]},
                {"@type": "ListItem", "position": 2, "name": page["h1"], "item": canonical},
            ],
        }

    ld_blocks = [
        f'<script type="application/ld+json">{json_ld_dump(crumbs_ld)}</script>'
    ] + [
        f'<script type="application/ld+json">{json_ld_dump(obj)}</script>' for obj in extra_ld
    ]

    css_links = [
        f'<link rel="stylesheet" href="/assets/bake-or-die/theme.css?v={theme_v}">'
    ]
    if is_hub:
        css_links.append(f'<link rel="stylesheet" href="/assets/bake-or-die/hub.css?v={hub_v}">')

    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    tail_ad_script = "" if is_plain else ("\n" + AD_UNITS)
    body_cls = "bake-or-die-theme bake-or-die-hub" if is_hub else "bake-or-die-theme bake-or-die-guide"

    raw_html = (
        '<!doctype html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{esc(title)}</title>\n'
        f'<meta name="description" content="{esc(desc)}">\n'
        f'<link rel="canonical" href="{esc(canonical)}">\n'
        '<meta name="robots" content="index, follow, max-image-preview:large">\n'
        '<meta property="og:site_name" content="Heartopia.Life">\n'
        f'<meta property="og:type" content="{"website" if is_hub else "article"}">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(desc)}">\n'
        f'<meta property="og:url" content="{esc(canonical)}">\n'
        f'<meta property="og:image" content="{esc(og_img)}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{esc(title)}">\n'
        f'<meta name="twitter:description" content="{esc(desc)}">\n'
        f'<meta name="twitter:image" content="{esc(og_img)}">\n'
        '<link rel="icon" href="/favicon.ico" sizes="any">\n'
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
        '<meta name="theme-color" content="#14181f">\n'
        f'{"".join(c + chr(10) for c in css_links)}'
        f'{"".join(b + chr(10) for b in ld_blocks)}'
        f'{head_scripts}\n'
        '</head>\n'
        f'<body class="{body_cls}" data-format="{esc(page["format"])}">\n'
        '<a class="skip-link" href="#main">Skip to content</a>\n'
        f'{render_header(pages_data, slug)}\n'
        f'{main_html}\n'
        f'{render_footer(pages_data, st)}\n'
        f'<script defer src="/assets/bake-or-die/app.js?v={app_v}"></script>'
        f'{tail_ad_script}\n'
        '</body>\n'
        '</html>\n'
    )
    return "\n".join(line.rstrip(" \t") for line in raw_html.splitlines()) + "\n"


def render_all_in_memory(pages_data: dict, codes_data: dict, as_of: datetime) -> dict[str, str]:
    st = compute_stats(pages_data, codes_data, as_of)
    theme_v = asset_ver("/assets/bake-or-die/theme.css")
    hub_v = asset_ver("/assets/bake-or-die/hub.css")
    app_v = asset_ver("/assets/bake-or-die/app.js")
    out = {}
    for page in pages_data["pages"]:
        out[page["slug"]] = render_page_html(pages_data, codes_data, page, st, theme_v, hub_v, app_v)
    return out


def run_self_test() -> None:
    as_of_updated = parse_iso_utc(CODES_DATA["updated"] + "T12:00:00Z")
    st = compute_stats(PAGES_DATA, CODES_DATA, as_of_updated)
    if st["class_count"] != 28 or st["badge_count"] != 6 or st["boss_count"] != 8 or st["perk_count"] != 5:
        raise RuntimeError(f"Unexpected baseline counts: {st}")

    # 1. Dynamic count mutation test across classes, recipes & badges (00 §0.2 #5)
    mut_pages = copy.deepcopy(PAGES_DATA)
    mut_pages["classes"].pop()
    mut_pages["recipes"].pop()
    mut_pages["badges"].pop()
    mut_html = render_all_in_memory(mut_pages, CODES_DATA, as_of_updated)
    if "All 27 Classes" not in mut_html[""] or "Showing 27 of 27 classes" not in mut_html["classes-tier-list"]:
        raise RuntimeError("Dynamic class count mutation test failed")
    if "Showing 12 of 12 pies" not in mut_html["recipes"] or "All 5 Official Roblox Badges" not in mut_html["beginner-guide"]:
        raise RuntimeError("Dynamic recipes/badges count mutation test failed")

    # 2. Three-state codes full-site conflict scan across ALL 8 pages incl. FAQ & JSON-LD (08 F1)
    h_not_live = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_updated)
    for slug, doc in h_not_live.items():
        if "data-copy-code=" in doc:
            raise RuntimeError(f"live=False leaked copy button into slug={slug!r}")
    if "not live yet" not in h_not_live["codes"].lower():
        raise RuntimeError("live=False missing unlaunched code phrasing")

    s_zero = copy.deepcopy(CODES_DATA)
    s_zero["live"] = True
    s_zero["codes"] = []
    h_zero = render_all_in_memory(PAGES_DATA, s_zero, as_of_updated)
    for slug, doc in h_zero.items():
        low = doc.lower()
        if "data-copy-code=" in doc or "has not added a promo code redemption box" in low or "does not have an in-game promo code box" in low:
            raise RuntimeError(f"live=True+0 leaked unlaunched/copy text into slug={slug!r}")
    if "0 active codes listed right now" not in h_zero["codes"].lower():
        raise RuntimeError("live=True+0 missing zero-active phrasing")

    s_active = copy.deepcopy(CODES_DATA)
    s_active["live"] = True
    s_active["codes"] = [{
        "code": "BAKEMAS",
        "reward": "50 Gold Nuggets",
        "added": "2026-12-28T10:00:00+02:00",      # 08:00Z
        "expires_at": "2026-12-29T02:00:00+02:00", # 00:00Z
        "review_by": "2027-01-05",
    }]
    before_add = resolve_codes_state(s_active, parse_iso_utc("2026-12-28T07:59:59Z"))
    at_add = resolve_codes_state(s_active, parse_iso_utc("2026-12-28T08:00:00Z"))
    at_exp = resolve_codes_state(s_active, parse_iso_utc("2026-12-29T00:00:00Z"))
    if before_add["active_count"] != 0 or at_add["active_count"] != 1 or at_exp["active_count"] != 0:
        raise RuntimeError("Dual-clock UTC boundary check failed")
    h_active = render_all_in_memory(PAGES_DATA, s_active, parse_iso_utc("2026-12-28T12:00:00Z"))
    for slug, doc in h_active.items():
        low = doc.lower()
        if "has not added a promo code redemption box" in low or "does not have an in-game promo code box" in low or "0 active codes" in low:
            raise RuntimeError(f"live=True+active leaked zero/unlaunched text into slug={slug!r}")
    if 'data-copy-code="BAKEMAS"' not in h_active["codes"] or 'data-copy-code="BAKEMAS"' not in h_active[""]:
        raise RuntimeError("live=True+active missing copy button")

    print(
        f"SELF-TEST PASS: {st['class_count']} classes, {st['recipe_count']} recipes, "
        f"{st['boss_count']} bosses, {st['badge_count']} badges, dual-clock & 3-state scans verified."
    )


def build_all(as_of_dt: datetime) -> None:
    rendered = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_dt)
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_dir = ROOT / "bake-or-die" / slug if slug else ROOT / "bake-or-die"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(rendered[slug], encoding="utf-8", newline="\n")
    print(f"BUILT {len(PAGES_DATA['pages'])} pages under /bake-or-die/ (as_of={as_of_dt.date().isoformat()})")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        run_self_test()
    else:
        if "--as-of-updated" in sys.argv:
            dt = parse_iso_utc(CODES_DATA["updated"] + "T12:00:00Z")
        elif "--as-of" in sys.argv:
            idx = sys.argv.index("--as-of")
            if idx + 1 >= len(sys.argv):
                raise RuntimeError("--as-of requires ISO date/timestamp")
            dt = parse_iso_utc(sys.argv[idx + 1])
        else:
            dt = datetime.now(timezone.utc)
        build_all(dt)
