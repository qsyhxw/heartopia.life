"""Build the Decorate a Cake GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/decorate-a-cake-pages.json"
CODES_PATH = ROOT / "data/decorate-a-cake-codes.json"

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
                })
                continue
            rev_raw = entry.get("review_by")
            if rev_raw and as_of.date() > date.fromisoformat(str(rev_raw)[:10]):
                needs_review += 1
            active.append(entry)

    return {
        "live": live,
        "active": active,
        "active_count": len(active),
        "expired": expired,
        "expired_count": len(expired),
        "needs_review": needs_review,
        "updated": codes_data["updated"],
        "updated_long": codes_data["updated_long"],
        "as_of_date": as_of.date().isoformat(),
    }


def compute_stats(pages_data: dict, codes_data: dict, as_of: datetime) -> dict:
    cs = resolve_codes_state(codes_data, as_of)
    active_passes = [p for p in pages_data["game_passes"] if p.get("for_sale")]
    tool_count = len(pages_data["decorating_tools"])

    if not cs["live"]:
        codes_card_desc = "Promo code redemption is not live yet. Track official BrickSand Cakes releases and starter cash tips."
        codes_faq_answer = "Decorate a Cake does not have an active promo code box live right now. Check the official Roblox page for updates."
        hub_meta_codes = "official code status"
        codes_meta_desc = "Track Decorate a Cake Roblox promo code status, see where official drops post, avoid fake codes, and follow the opening Bakery Floor spend plan."
        floor_funding_note = "buy as soon as you earn your first $10"
        counter_cost_label = "Early Cash"
        footer_spend_label = "Starter Cash Spend Plan"
        latest_codes_title = "Decorate a Cake Promo Code Status & Starter Cash Plan"
        latest_codes_summary = "Tracks official BrickSand Cakes code box status, fake code warnings (25KLIKES, Cake Off strings), and early Bakery Floor spending."
    elif cs["active_count"] == 0:
        codes_card_desc = f"0 active codes listed right now ({cs['expired_count']} expired). See where the top-left Ticket box sits and how to spot fake codes."
        codes_faq_answer = f"There are 0 active Decorate a Cake codes listed as of {cs['updated_long']}. Watch the official Roblox experience description for the next milestone drop."
        hub_meta_codes = "0 active codes tracked"
        codes_meta_desc = "Check Decorate a Cake Roblox code status (0 active right now), review expired codes, skip fake strings, and follow the $10 Bakery Floor opener."
        floor_funding_note = "buy right after your first starter cake sale"
        counter_cost_label = "Early Cash"
        footer_spend_label = "Starter Cash Spend Plan"
        latest_codes_title = "Decorate a Cake Codes Tracker (0 Active) & Starter Spend Plan"
        latest_codes_summary = "Monitors BrickSand Cakes code drops, expired archives, fake code warnings (25KLIKES, Cake Off strings), and immediate $10 Bakery Floor priority."
    else:
        first = cs["active"][0]
        if cs["active_count"] == 1:
            codes_card_desc = f"1 active code ({first['code']} for {first['reward']}), exact Ticket button steps, fake code warnings, and starter cash spend order."
            codes_faq_answer = f"The confirmed active Decorate a Cake code on BrickSand Cakes' official Roblox description is {first['code']} for {first['reward']} as of {cs['updated_long']}. No other official codes are listed on the experience page right now."
            hub_meta_codes = f"active {first['code']} code ({first['reward']})"
            codes_meta_desc = f"Copy active Decorate a Cake Roblox codes ({first['code']} for {first['reward']}), find the top-left Ticket button, avoid fake codes, and spend starter cash smartly."
            floor_funding_note = f"buy right after redeeming {first['code']}"
            counter_cost_label = f"Early Cash (covered by {first['code']})"
            footer_spend_label = f"Starter {first['reward']} Spend Plan"
            latest_codes_title = f"Decorate a Cake Codes & Starter {first['reward']} Spend Plan"
            latest_codes_summary = f"Confirmed active {first['code']} code ({first['reward']}), Ticket menu location, fake code warnings (25KLIKES, Cake Off strings), and Bakery Floor priority."
        else:
            joined = ", ".join(c["code"] for c in cs["active"][:3])
            codes_card_desc = f"{cs['active_count']} active codes ({joined}) with one-click copy, Ticket menu steps, and starter cash priorities."
            codes_faq_answer = f"There are {cs['active_count']} confirmed active Decorate a Cake codes listed as of {cs['updated_long']}, including {joined}."
            hub_meta_codes = f"{cs['active_count']} active codes ({joined})"
            codes_meta_desc = f"Copy {cs['active_count']} active Decorate a Cake Roblox codes ({joined}), find the top-left Ticket button, avoid fake codes, and spend starter cash smartly."
            floor_funding_note = f"buy right after redeeming {first['code']}"
            counter_cost_label = f"Early Cash (covered by {first['code']})"
            footer_spend_label = "Starter Cash Spend Plan"
            latest_codes_title = f"Decorate a Cake Codes ({cs['active_count']} Active) & Starter Spend Plan"
            latest_codes_summary = f"Confirmed active codes ({joined}), Ticket menu location, fake code warnings, and immediate Bakery Floor spend."

    return {
        "codes": cs,
        "tool_count": tool_count,
        "active_pass_count": len(active_passes),
        "milestone_count": len(pages_data["bakery_milestones"]),
        "hud_count": len(pages_data["hud_menus"]),
        "quest_count": len(pages_data["daily_quests"]),
        "codes_card_desc": codes_card_desc,
        "codes_faq_answer": codes_faq_answer,
        "hub_meta_codes": hub_meta_codes,
        "codes_meta_desc": codes_meta_desc,
        "floor_funding_note": floor_funding_note,
        "counter_cost_label": counter_cost_label,
        "footer_spend_label": footer_spend_label,
        "latest_codes_title": latest_codes_title,
        "latest_codes_summary": latest_codes_summary,
    }


def render_sub(text: str, st: dict) -> str:
    return (
        text.replace("{tool_count}", str(st["tool_count"]))
        .replace("{active_pass_count}", str(st["active_pass_count"]))
        .replace("{codes_card_desc}", st["codes_card_desc"])
        .replace("{codes_faq_answer}", st["codes_faq_answer"])
        .replace("{hub_meta_codes}", st["hub_meta_codes"])
        .replace("{codes_meta_desc}", st["codes_meta_desc"])
        .replace("{floor_funding_note}", st["floor_funding_note"])
        .replace("{counter_cost_label}", st["counter_cost_label"])
    )


def ad_slot_html(slot_id: str, is_plain: bool) -> str:
    if is_plain:
        return ""
    return f'<div class="dac-ad-slot"><div id="{esc(slot_id)}"></div></div>'


def render_header(pages_data: dict, active_slug: str) -> str:
    nav_links = []
    for item in pages_data["nav"]:
        cur = ' aria-current="page"' if item["slug"] == active_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    brand_icon = img_tag("/assets/decorate-a-cake/icons/game-icon.webp", "", loading="eager", cls="dac-brand-icon")
    return (
        '<a class="dac-skip-link" href="#main-content">Skip to content</a>\n'
        '<header class="dac-header">\n'
        '  <div class="dac-header-inner">\n'
        f'    <a class="dac-brand" href="{esc(pages_data["hub_url"])}">\n'
        f'      {brand_icon}\n'
        '      <span class="dac-brand-text">\n'
        f'        <span class="dac-brand-title">{esc(pages_data["brand_title"])}</span>\n'
        f'        <span class="dac-brand-sub">{esc(pages_data["subtitle"])}</span>\n'
        '      </span>\n'
        '    </a>\n'
        '    <button type="button" class="dac-menu-btn" data-dac-menu-btn aria-expanded="false" aria-controls="dac-primary-nav">Menu</button>\n'
        '    <nav id="dac-primary-nav" class="dac-nav" data-dac-nav aria-label="Decorate a Cake guides">\n'
        '      ' + "\n      ".join(nav_links) + '\n'
        '    </nav>\n'
        '  </div>\n'
        '</header>'
    )


def resolve_updates(pages_data: dict, st: dict) -> list[dict]:
    items = []
    for u in pages_data["latest_updates"]:
        if u["href"] == "/decorate-a-cake/codes/":
            items.append({
                "date": u["date"],
                "title": st["latest_codes_title"],
                "href": u["href"],
                "summary": st["latest_codes_summary"],
            })
        else:
            items.append(u)
    return items


def render_footer(pages_data: dict, st: dict) -> str:
    updates_li = "\n".join(
        f'          <li><a href="{esc(u["href"])}">{esc(u["title"])}</a></li>'
        for u in resolve_updates(pages_data, st)[:3]
    )
    return (
        '<footer class="site-footer">\n'
        '  <div class="footer-inner">\n'
        '    <div class="footer-grid">\n'
        '      <div class="footer-brand">\n'
        f'        <strong>{esc(pages_data["brand_title"])} Guide Hub</strong>\n'
        f'        <p>Unofficial fan guides for Roblox {esc(pages_data["game"])} on Heartopia.Life. Not affiliated with or endorsed by {esc(pages_data["developer"])} or Roblox Corporation.</p>\n'
        f'        <span class="footer-version">{esc(pages_data["patch_label"])} · Updated {esc(pages_data["updated"])}</span>\n'
        '      </div>\n'
        '      <div class="footer-col">\n'
        '        <h2>Core Guides</h2>\n'
        '        <ul>\n'
        '          <li><a href="/decorate-a-cake/">Guide Home</a></li>\n'
        '          <li><a href="/decorate-a-cake/codes/">Active Codes &amp; Redeem</a></li>\n'
        '          <li><a href="/decorate-a-cake/beginner-guide/">Beginner &amp; 48 Upgrades</a></li>\n'
        f'          <li><a href="/decorate-a-cake/decorating-guide/">All {st["tool_count"]} Decorating Tools</a></li>\n'
        f'          <li><a href="/decorate-a-cake/cash-rebirth-gamepasses/">{st["active_pass_count"]} Game Passes &amp; Calculator</a></li>\n'
        '        </ul>\n'
        '      </div>\n'
        '      <div class="footer-col">\n'
        '        <h2>Quick Jumps</h2>\n'
        '        <ul>\n'
        f'          <li><a href="/decorate-a-cake/codes/#first-1000-plan">{esc(st["footer_spend_label"])}</a></li>\n'
        '          <li><a href="/decorate-a-cake/beginner-guide/#bakery-milestones">48-Step Bakery Milestones</a></li>\n'
        '          <li><a href="/decorate-a-cake/decorating-guide/?cat=Toppings#tools-table">Starter vs Locked Toppings</a></li>\n'
        '          <li><a href="/decorate-a-cake/decorating-guide/#daily-quests">Daily Rewards Quests</a></li>\n'
        '          <li><a href="/decorate-a-cake/cash-rebirth-gamepasses/#cash-calculator">Cash Multiplier Calculator</a></li>\n'
        '        </ul>\n'
        '      </div>\n'
        '      <div class="footer-col">\n'
        '        <h2>Latest &amp; Official</h2>\n'
        '        <ul>\n'
        f'{updates_li}\n'
        f'          <li><a href="{esc(pages_data["roblox_url"])}" target="_blank" rel="noopener noreferrer">Official Roblox Experience</a></li>\n'
        f'          <li><a href="{esc(pages_data["group_url"])}" target="_blank" rel="noopener noreferrer">BrickSand Cakes Group</a></li>\n'
        '        </ul>\n'
        '      </div>\n'
        '    </div>\n'
        '    <div class="footer-info">\n'
        '      <span>Heartopia.Life · Independent Roblox bakery guide archive</span>\n'
        '      <div class="footer-info-links">\n'
        '        <a href="/decorate-a-cake/about/">About</a>\n'
        '        <a href="/decorate-a-cake/contact/">Contact</a>\n'
        '        <a href="/privacy/#decorate-a-cake">Privacy</a>\n'
        '        <a href="/#more-games">More games</a>\n'
        '      </div>\n'
        '    </div>\n'
        '  </div>\n'
        '</footer>'
    )


def render_related(pages_data: dict, page: dict, st: dict) -> str:
    by_slug = {p["slug"]: p for p in pages_data["pages"]}
    cards = []
    for rel_slug in page.get("related", []):
        target = by_slug.get(rel_slug)
        if not target:
            continue
        cards.append(
            f'<a class="dac-related-card" href="{esc(target["url"])}">'
            f'<strong>{esc(target["h1"])}</strong>'
            f'<span>{esc(render_sub(target["description"], st))}</span>'
            '</a>'
        )
    return (
        '<section class="dac-section" id="related-guides">\n'
        '  <h2>Related Decorate a Cake Guides</h2>\n'
        '  <div class="dac-related-grid">\n'
        '    ' + "\n    ".join(cards) + '\n'
        '  </div>\n'
        '</section>'
    )


def render_faq_section(faqs: list[dict], heading: str = "Frequently Asked Questions") -> tuple[str, dict]:
    items_html = []
    ld_entities = []
    for item in faqs:
        q = item["q"].strip()
        a = item["a"].strip()
        items_html.append(
            '<details class="dac-faq-item">'
            f'<summary>{esc(q)}</summary>'
            f'<p>{esc(a)}</p>'
            '</details>'
        )
        ld_entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    sec_html = (
        '<section class="dac-section" id="faq">\n'
        f'  <h2>{esc(heading)}</h2>\n'
        '  <div class="dac-faq-list">\n'
        '    ' + "\n    ".join(items_html) + '\n'
        '  </div>\n'
        '</section>'
    )
    ld_obj = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": ld_entities}
    return sec_html, ld_obj


def render_breadcrumb(page: dict) -> tuple[str, dict]:
    if page["slug"] == "":
        return "", {}
    html_part = (
        '<nav class="dac-breadcrumb" aria-label="Breadcrumb">'
        '<a href="/decorate-a-cake/">Decorate a Cake</a>'
        '<span aria-hidden="true">/</span>'
        f'<span>{esc(page["h1"])}</span>'
        '</nav>'
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Decorate a Cake", "item": SITE + "/decorate-a-cake/"},
            {"@type": "ListItem", "position": 2, "name": page["h1"], "item": SITE + page["url"]},
        ],
    }
    return html_part, ld


# ==================== PAGE BODY RENDERERS ====================

def render_hub_body(pages_data: dict, codes_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    cs = st["codes"]
    snap = pages_data["stats_snapshot"]
    hero_img = img_tag(
        "/assets/decorate-a-cake/promo/hero-piping.webp",
        "Decorate a Cake official strawberry piping art on a mint bakery counter",
        loading="eager",
    )

    if cs["live"] and cs["active_count"] > 0:
        first_code = cs["active"][0]
        hero_code_block = (
            '<div class="dac-hero-code-bar">\n'
            '  <div class="dac-hero-code-meta">\n'
            f'    <small>{cs["active_count"]} Active Code{"s" if cs["active_count"] > 1 else ""} · <span class="dac-nowrap">Updated {esc(cs["updated"])}</span></small>\n'
            f'    <strong>{esc(first_code["code"])} — {esc(first_code["reward"])}</strong>\n'
            '  </div>\n'
            f'  <button type="button" class="dac-btn dac-copy-btn" data-copy-code="{esc(first_code["code"])}" data-copy-label="Copy Code">Copy Code</button>\n'
            '</div>'
        )
    elif cs["live"]:
        hero_code_block = (
            '<div class="dac-hero-code-bar">\n'
            '  <div class="dac-hero-code-meta">\n'
            f'    <small>Code Status · <span class="dac-nowrap">Updated {esc(cs["updated"])}</span></small>\n'
            '    <strong>0 active codes listed right now</strong>\n'
            '  </div>\n'
            '  <a class="dac-btn dac-btn-outline dac-copy-btn" href="/decorate-a-cake/codes/">Check Log</a>\n'
            '</div>'
        )
    else:
        hero_code_block = (
            '<div class="dac-hero-code-bar">\n'
            '  <div class="dac-hero-code-meta">\n'
            f'    <small>Code Status · <span class="dac-nowrap">Updated {esc(cs["updated"])}</span></small>\n'
            '    <strong>Code box not live yet</strong>\n'
            '  </div>\n'
            '  <a class="dac-btn dac-btn-outline dac-copy-btn" href="/decorate-a-cake/codes/">Status</a>\n'
            '</div>'
        )

    # Hub entry cards (6 cards with real in-game icons)
    cards_html = []
    for c in pages_data["hub_cards"]:
        cls = "dac-entry-card is-featured" if c.get("featured") else "dac-entry-card"
        ic = img_tag(c["icon"], "", loading="eager" if c.get("featured") else "lazy", cls="dac-entry-icon")
        title_str = render_sub(c["title"], st)
        desc_str = render_sub(c["desc"], st)
        cards_html.append(
            f'<a class="{cls}" href="{esc(c["href"])}">\n'
            '  <div class="dac-entry-top">\n'
            f'    {ic}\n'
            '    <div class="dac-entry-title-wrap">\n'
            f'      <span class="dac-entry-badge">{esc(c["badge"])}</span>\n'
            f'      <strong>{esc(title_str)}</strong>\n'
            '    </div>\n'
            '  </div>\n'
            f'  <p>{esc(desc_str)}</p>\n'
            '</a>'
        )

    # Codes mini table in data preview
    if cs["live"] and cs["active_count"] > 0:
        code_rows = "\n".join(
            f'<tr><td><span class="dac-code-chip">{esc(c["code"])}</span></td>'
            f'<td>{esc(c["reward"])}</td>'
            f'<td><button type="button" class="dac-btn dac-copy-btn" data-copy-code="{esc(c["code"])}" data-copy-label="Copy">Copy</button></td></tr>'
            for c in cs["active"]
        )
        codes_preview_html = (
            '<div class="dac-table-wrap"><table class="dac-table">'
            '<thead><tr><th>Code</th><th>Reward</th><th>Action</th></tr></thead>'
            f'<tbody>{code_rows}</tbody></table></div>'
        )
    elif cs["live"]:
        codes_preview_html = '<p><strong>0 active codes listed right now.</strong> Check back after the next BrickSand Cakes update.</p>'
    else:
        codes_preview_html = '<p><strong>Code redemption is not live yet.</strong> Check the codes tracker for official announcements.</p>'

    # Top 3 value ON-SALE game passes preview (A03: filter by for_sale)
    pass_minis = []
    for gp in [p for p in pages_data["game_passes"] if p.get("for_sale")][:3]:
        ic = img_tag(gp["icon"], "", loading="lazy")
        pass_minis.append(
            '<div class="dac-pass-mini">'
            f'{ic}'
            '<div class="dac-pass-mini-body">'
            f'<strong>{esc(gp["name"])} · {esc(gp["efficiency_tier"])}</strong>'
            f'<span>{esc(gp["cash_mult_note"])}</span>'
            '</div>'
            f'<span class="dac-pass-price">{gp["price_robux"]} R$</span>'
            '</div>'
        )

    updates_html = "\n".join(
        f'<a class="dac-update-card" href="{esc(u["href"])}">'
        f'<span class="dac-update-date">{esc(u["date"])}</span>'
        f'<strong>{esc(u["title"])}</strong>'
        f'<span>{esc(u["summary"])}</span>'
        '</a>'
        for u in resolve_updates(pages_data, st)
    )

    hub_faqs = []
    for f in pages_data["hub_faq"]:
        q_txt = f["q"]
        a_txt = render_sub(f["a"], st)
        if not (cs["live"] and cs["active_count"] > 0):
            if "Where do I redeem codes" in q_txt:
                a_txt = (
                    "Promo code redemption is not live yet; check the official Roblox experience page for updates."
                    if not cs["live"]
                    else "Skip the opening cutscene or finish your first cake, then click the Ticket icon in the top-left row between the Settings gear and speech bubble. Enter the next official code once BrickSand Cakes publishes one and press REDEEM."
                )
            elif "first with the $1,000" in q_txt:
                q_txt = "What should I buy first in Decorate a Cake?"
                a_txt = "Buy the $10 Bakery Floor as soon as you earn your first $10 for its +900% Cake Value boost, then unlock your Sell Counter, early display stands, and Bakery Progress steps toward Glossy frosting at 4/48."
        hub_faqs.append({"q": q_txt, "a": a_txt})
    faq_html, faq_ld = render_faq_section(hub_faqs, "Decorate a Cake Quick FAQ")

    body = (
        '<main id="main-content" class="dac-hub-main">\n'
        '  <section class="dac-hero-band">\n'
        '    <div class="dac-hero-inner">\n'
        '      <div class="dac-hero-copy">\n'
        '        <div class="dac-status-strip">\n'
        '          <span class="dac-pill dac-pill-unofficial">Unofficial Guide</span>\n'
        f'          <span class="dac-pill dac-pill-mint">{esc(pages_data["platform"])}</span>\n'
        f'          <span class="dac-pill dac-pill-soft">{esc(pages_data["price"])} · {esc(pages_data["patch_label"])} · <span class="dac-nowrap">Updated {esc(pages_data["updated"])}</span></span>\n'
        '        </div>\n'
        f'        <h1>{esc(page["h1"])}</h1>\n'
        '        <p class="dac-hero-sub">Build a 48-step bakery from $0 in BrickSand Cakes\' Roblox simulator: copy active cash codes, unlock Glossy frosting and the second floor faster, master all 6 workbench tabs, and calculate stacked Game Pass payouts.</p>\n'
        '        <div class="dac-hero-actions">\n'
        '          <a class="dac-btn" href="/decorate-a-cake/codes/">Get Active Codes</a>\n'
        '          <a class="dac-btn dac-btn-mint" href="/decorate-a-cake/beginner-guide/">48-Step Bakery Path</a>\n'
        '          <a class="dac-btn dac-btn-outline" href="/decorate-a-cake/cash-rebirth-gamepasses/#cash-calculator">Cash Calculator</a>\n'
        '        </div>\n'
        '        <div class="dac-hero-metrics">\n'
        f'          <div class="dac-metric"><strong>{pages_data["bakery_total_steps"]}</strong><span>Bakery Upgrades</span></div>\n'
        f'          <div class="dac-metric"><strong>{st["tool_count"]}</strong><span>Workbench Tools</span></div>\n'
        f'          <div class="dac-metric"><strong>{st["active_pass_count"]}</strong><span>Active Passes</span></div>\n'
        f'          <div class="dac-metric"><strong>{esc(snap["visits"])}</strong><span>Roblox Visits</span></div>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div class="dac-hero-visual">\n'
        '        <div class="dac-hero-frame">\n'
        f'          {hero_img}\n'
        f'          {hero_code_block}\n'
        '        </div>\n'
        '      </div>\n'
        '    </div>\n'
        '  </section>\n'
        '  <div class="dac-hub-body">\n'
        '    <section data-hub-entries>\n'
        '      <div class="dac-entries-head">\n'
        '        <h2>Start With What You Need Right Now</h2>\n'
        '        <p>Every Decorate a Cake guide, filterable workbench index, and payout tool in one hub.</p>\n'
        '      </div>\n'
        '      <div class="dac-entries-grid">\n'
        '        ' + "\n        ".join(cards_html) + '\n'
        '      </div>\n'
        '    </section>\n'
        f'    {ad_slot_html("heartopia_in_content", False)}\n'
        '    <div class="dac-preview-grid">\n'
        '      <div class="dac-preview-box">\n'
        '        <h2>Live Codes &amp; Opening Minute Priority</h2>\n'
        f'        <p>{"Redeem via the top-left Ticket icon next to Settings, then spend $10 immediately on the Bakery Floor for +900% Cake Value." if (cs["live"] and cs["active_count"] > 0) else ("No active promo codes are listed right now; sell your starter cake and spend your first $10 on the Bakery Floor for +900% Cake Value." if cs["live"] else "Promo code redemption is not live yet; sell your starter cake and buy the $10 Bakery Floor first for +900% Cake Value.")}</p>\n'
        f'        {codes_preview_html}\n'
        '        <p><a class="dac-btn dac-btn-outline" href="/decorate-a-cake/codes/">Full Redeem Steps &amp; Fake Code Check</a></p>\n'
        '      </div>\n'
        '      <div class="dac-preview-box">\n'
        f'        <h2>Top-Value Game Passes ({st["active_pass_count"]} On Sale)</h2>\n'
        '        <p>Ranked by Robux-to-cash return from official Roblox Game Pass pricing.</p>\n'
        '        <div class="dac-pass-mini-list">\n'
        '          ' + "\n          ".join(pass_minis) + '\n'
        '        </div>\n'
        f'        <p><a class="dac-btn dac-btn-mint" href="/decorate-a-cake/cash-rebirth-gamepasses/">Compare All {st["active_pass_count"]} Passes &amp; Open Calculator</a></p>\n'
        '      </div>\n'
        '    </div>\n'
        f'    {ad_slot_html("heartopia_in_content_2", False)}\n'
        '    <section class="dac-section" id="latest-updates">\n'
        '      <h2>Latest Guide Updates</h2>\n'
        '      <div class="dac-updates-list">\n'
        f'        {updates_html}\n'
        '      </div>\n'
        '    </section>\n'
        '    <section class="dac-section" id="about-game">\n'
        '      <h2>About Decorate a Cake on Roblox</h2>\n'
        f'      <p>Created by {esc(pages_data["developer"])} (Place ID {esc(pages_data["place_id"])}) and updated on {esc(snap["last_game_update"])}, Decorate a Cake is a 6-player cozy bakery tycoon. You frost, pipe, drizzle, and top custom cakes on a 6-tab workbench, fill your personal Cakes collection, sell creations to visiting customers, and expand through {pages_data["bakery_total_steps"]} Bakery Progress milestones up to a second floor and Rebirth resets.</p>\n'
        f'      <p>Play directly on the <a href="{esc(pages_data["roblox_url"])}" target="_blank" rel="noopener noreferrer">official Decorate a Cake Roblox page</a> or check group announcements in the <a href="{esc(pages_data["group_url"])}" target="_blank" rel="noopener noreferrer">BrickSand Cakes Roblox community</a> ({esc(snap["group_members"])} members).</p>\n'
        '    </section>\n'
        f'    {ad_slot_html("heartopia_in_content_3", False)}\n'
        f'    {faq_html}\n'
        '  </div>\n'
        '</main>'
    )
    return body, [faq_ld]


def render_codes_body(pages_data: dict, codes_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    cs = st["codes"]
    bc_html, bc_ld = render_breadcrumb(page)

    review_suffix = " · Verification due" if cs["needs_review"] > 0 else ""
    if not cs["live"]:
        status_line = f"Code redemption is not live yet · Updated {cs['updated_long']}"
        table_rows = '<tr><td>None live yet</td><td>Waiting for official code box</td><td>—</td><td>—</td></tr>'
        codes_lead = "Track official BrickSand Cakes promo code status, verify where code announcements post, and follow the opening Bakery Floor spend plan."
        redeem_step4 = "When BrickSand Cakes enables an in-game code box, enter an active official code in all caps into the input field."
        redeem_step5 = "Press the redeem button to claim the listed reward directly into your bakery cash balance."
        modal_caption = "In-game Codes popup interface layout (code redemption is currently marked inactive in this build)."
        spend_heading = "Opening Cash Priority (Without Active Codes)"
        spend_intro = "You spawn with $0 and a free green Decorating Station. Decorate and sell your starter cake first, then prioritize these high-ROI upgrades:"
        faq_case_a = "When active promo codes are live, enter them in exact uppercase with no leading or trailing spaces before pressing REDEEM."
    elif cs["active_count"] == 0:
        status_line = f"0 active codes listed right now · {cs['expired_count']} expired · Updated {cs['updated_long']}{review_suffix}"
        table_rows = '<tr><td>None active</td><td>Watch official Roblox description</td><td>—</td><td>—</td></tr>'
        codes_lead = "Check current Decorate a Cake code status, see the expired archive, avoid fake code strings, and follow the fastest $0-to-$10 Bakery Floor opener."
        redeem_step4 = "Once BrickSand Cakes publishes a new code on the official Roblox page, type or paste it in all caps into the white input field."
        redeem_step5 = "Press the green <strong>REDEEM</strong> button; valid active codes display a confirmation line under the box and credit your green cash bar."
        modal_caption = "The in-game Codes popup window: open it from the top-left Ticket button once new active codes drop."
        spend_heading = "Opening Cash Priority (When 0 Codes Are Active)"
        spend_intro = "With no active promo code listed right now, start on your free Decorating Station, sell your first cake, and reinvest in this exact order:"
        faq_case_a = "Yes. Whenever a new official code is live, enter it in exact uppercase with no extra spaces before clicking REDEEM."
    else:
        first_c = cs["active"][0]
        joined_codes = ", ".join(c["code"] for c in cs["active"])
        plural = "s" if cs["active_count"] > 1 else ""
        status_line = f"{cs['active_count']} active code{plural} · {cs['expired_count']} expired · Updated {cs['updated_long']}{review_suffix}"
        rows = []
        for c in cs["active"]:
            listed_txt = c.get("listed_label") or str(c["added"])[:10]
            rows.append(
                '<tr>'
                f'<td><span class="dac-code-chip">{esc(c["code"])}</span></td>'
                f'<td><strong>{esc(c["reward"])}</strong><br><small>{esc(c["source_note"])}</small></td>'
                f'<td>{esc(listed_txt)}</td>'
                f'<td><button type="button" class="dac-btn dac-copy-btn" data-copy-code="{esc(c["code"])}" data-copy-label="Copy">Copy</button></td>'
                '</tr>'
            )
        table_rows = "\n".join(rows)
        if cs["active_count"] == 1:
            codes_lead = f"Copy every confirmed BrickSand Cakes promo code (currently {first_c['code']} for {first_c['reward']}), locate the top-left Ticket button, and spend your starter cash on the +900% Bakery Floor first."
            redeem_step4 = f'Type or paste <code>{esc(first_c["code"])}</code> in all caps into the white input field inside the Codes popup.'
            redeem_step5 = f'Press the green <strong>REDEEM</strong> button; the game confirms with <code>Code {esc(first_c["code"])} redeemed!</code> and adds {esc(first_c["reward"])} straight to your green cash bar.'
            faq_case_a = f'Yes. Enter {first_c["code"]} in all capital letters with no leading or trailing spaces, then click REDEEM until the green confirmation message appears under the box.'
        else:
            codes_lead = f"Copy all {cs['active_count']} confirmed BrickSand Cakes promo codes ({joined_codes}), locate the top-left Ticket button, and spend your starter cash on the +900% Bakery Floor first."
            redeem_step4 = f'Type or paste each active code (such as <code>{esc(first_c["code"])}</code>) in all caps into the white input field inside the Codes popup.'
            redeem_step5 = f'Press the green <strong>REDEEM</strong> button; each valid code confirms under the box and credits its reward (for example, <code>{esc(first_c["code"])}</code> adds {esc(first_c["reward"])}).'
            faq_case_a = f'Yes. Enter each active code ({joined_codes}) in all capital letters with no leading or trailing spaces, then click REDEEM until the confirmation message appears under the box.'
        modal_caption = f'The in-game Codes popup window: type {first_c["code"]} in all caps and press REDEEM for {first_c["reward"]}.'
        spend_heading = f'Best Way to Spend Your {first_c["reward"]} Starter Boost'
        spend_intro = "You spawn with $0 and a free green Decorating Station. Do not waste your starter cash on cosmetic extras before unlocking your core bakery multipliers:"

    expired_html = (
        '<p>There are currently <strong>0 expired Decorate a Cake codes</strong> recorded. Once BrickSand Cakes retires a code, it moves into this archive so you do not waste time re-typing it.</p>'
        if cs["expired_count"] == 0
        else '<div class="dac-table-wrap"><table class="dac-table"><thead><tr><th>Expired Code</th><th>Former Reward</th><th>Expired (UTC)</th></tr></thead><tbody>'
        + "".join(f'<tr><td><code>{esc(e["code"])}</code></td><td>{esc(e["reward"])}</td><td>{esc(e.get("expired_on", "Retired"))}</td></tr>' for e in cs["expired"])
        + '</tbody></table></div>'
    )

    rumor_rows = "\n".join(
        f'<tr><td><code>{esc(r["code"])}</code></td><td><span class="dac-badge dac-badge-warn">{esc(r["status"])}</span></td><td>{esc(r["note"])}</td></tr>'
        for r in codes_data["unverified_rumors"]
    )

    f_modal = img_tag("/assets/decorate-a-cake/frames/codes-redeem-modal.webp", "In-game Decorate a Cake Codes popup showing the code input box and green REDEEM button", loading="eager")
    f_hud = img_tag("/assets/decorate-a-cake/frames/starter-plot-ui.webp", "Top-left Decorate a Cake HUD showing the Ticket icon between the Settings gear and speech bubble", loading="lazy")
    f_floor = img_tag("/assets/decorate-a-cake/frames/bakery-floor-upgrade.webp", "Bakery Floor upgrade pad costing $10 with +900% Cake Value floating above it", loading="lazy")

    faqs = [
        {"q": "What is the working Decorate a Cake code right now?", "a": st["codes_faq_answer"]},
        {"q": "Why is the Ticket codes icon not showing when I first spawn?", "a": "Finish or skip the brief opening cutscene and complete the starter decorating prompt first. Once free movement begins, the Ticket button sits on the top-left bar between the Settings gear and the speech bubble."},
        {"q": "Are Decorate a Cake codes case-sensitive?", "a": faq_case_a},
        {"q": "Do Cake Off codes like STRAWBERRYSHORTCAKE work in Decorate a Cake?", "a": "No. Cake Off is a separate Roblox game by Flipping Frogs. Only codes issued by BrickSand Cakes work inside Decorate a Cake."}
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Decorate a Cake Codes FAQ")

    if not cs["live"]:
        redeem_steps_html = (
            '    <ol>\n'
            f'      <li>Open the <a href="{esc(pages_data["roblox_url"])}" target="_blank" rel="noopener noreferrer">Decorate a Cake Roblox page</a> (BrickSand Cakes, Place ID {esc(pages_data["place_id"])}) and check the description for official code box launch notes.</li>\n'
            '      <li>Skip the opening cutscene or sell your starter cake so the normal top-left HUD bar appears.</li>\n'
            '      <li>Once BrickSand Cakes activates promo code redemption, look for the Ticket button beside the Settings gear on the top-left bar.</li>\n'
            f'      <li>{redeem_step4}</li>\n'
            f'      <li>{redeem_step5}</li>\n'
            '    </ol>\n'
        )
    else:
        redeem_steps_html = (
            '    <ol>\n'
            f'      <li>Launch <a href="{esc(pages_data["roblox_url"])}" target="_blank" rel="noopener noreferrer">Decorate a Cake on Roblox</a> (BrickSand Cakes, Place ID {esc(pages_data["place_id"])}).</li>\n'
            '      <li>Skip the opening cutscene or decorate and sell your very first starter cake to unlock normal HUD controls.</li>\n'
            '      <li>Click the <strong>Ticket icon</strong> in the top-left row, directly between the Settings gear and the speech bubble icon.</li>\n'
            f'      <li>{redeem_step4}</li>\n'
            f'      <li>{redeem_step5}</li>\n'
            '    </ol>\n'
        )

    body = (
        '<main id="main-content" class="dac-main">\n'
        f'  {bc_html}\n'
        '  <header class="dac-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="dac-meta-line">Heartopia.Life · Updated {esc(cs["updated_long"])} · {esc(pages_data["patch_label"])}</p>\n'
        f'    <p class="dac-lead">{esc(codes_lead)}</p>\n'
        '  </header>\n'
        '  <div class="dac-answer-box">\n'
        f'    <span class="dac-answer-kicker">{esc(status_line)}</span>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table">\n'
        '        <thead><tr><th>Code</th><th>Reward &amp; Listing</th><th>Verified</th><th>Copy</th></tr></thead>\n'
        f'        <tbody>{table_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </div>\n'
        '  <nav class="dac-toc" aria-label="On this page">\n'
        '    <a href="#how-to-redeem">How to Redeem</a>\n'
        '    <a href="#first-1000-plan">Starter Spend Plan</a>\n'
        '    <a href="#fake-codes">Fake &amp; Wrong-Game Codes</a>\n'
        '    <a href="#expired-codes">Expired Codes</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        f'  {ad_slot_html("heartopia_in_content", False)}\n'
        '  <section class="dac-section" id="how-to-redeem">\n'
        '    <h2>How to Redeem Decorate a Cake Codes</h2>\n'
        f'{redeem_steps_html}'
        '    <figure class="dac-figure">\n'
        f'      {f_modal}\n'
        f'      <figcaption>{esc(modal_caption)}</figcaption>\n'
        '    </figure>\n'
        '    <figure class="dac-figure">\n'
        f'      {f_hud}\n'
        '      <figcaption>Starter plot HUD showing the top-left Ticket button next to Settings and the initial Bakery Progress 1/48 bar.</figcaption>\n'
        '    </figure>\n'
        '  </section>\n'
        f'  {ad_slot_html("heartopia_in_content_2", False)}\n'
        '  <section class="dac-section" id="first-1000-plan">\n'
        f'    <h2>{esc(spend_heading)}</h2>\n'
        f'    <p>{esc(spend_intro)}</p>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table">\n'
        '        <thead><tr><th>Order</th><th>Purchase</th><th>Cost</th><th>Why Buy It First</th></tr></thead>\n'
        '        <tbody>\n'
        '          <tr><td>1</td><td><strong>Bakery Floor (Step 2/48)</strong></td><td>$10</td><td>Immediately grants <strong>+900% Cake Value</strong> (10x base payout), paying for itself on the very next cake.</td></tr>\n'
        '          <tr><td>2</td><td><strong>Sell Counter &amp; Display Stand</strong></td><td>Early Cash</td><td>Lets NPC customers purchase your completed cakes continuously and builds your Offline $/day income.</td></tr>\n'
        '          <tr><td>3</td><td><strong>Push to Step 4/48</strong></td><td>Remaining Cash</td><td>Unlocks <strong>Frosting: Glossy Finish</strong> automatically and opens additional display stands and bakers.</td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <figure class="dac-figure">\n'
        f'      {f_floor}\n'
        '      <figcaption>Step onto the $10 Bakery Floor pad first to trigger the +900% Cake Value boost early in your session.</figcaption>\n'
        '    </figure>\n'
        '    <p>Continue with the full <a href="/decorate-a-cake/beginner-guide/">48-Step Bakery Progression Guide</a> or model how +900% stacks with Game Passes in the <a href="/decorate-a-cake/cash-rebirth-gamepasses/#cash-calculator">Cash Multiplier Calculator</a>.</p>\n'
        '  </section>\n'
        '  <section class="dac-section" id="fake-codes">\n'
        '    <h2>Unverified &amp; Wrong-Game Codes to Skip</h2>\n'
        '    <p>Several code roundups and short videos mix in unannounced milestone guesses or codes from completely different Roblox baking games. Avoid these strings:</p>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table">\n'
        '        <thead><tr><th>String</th><th>Status</th><th>Why It Fails</th></tr></thead>\n'
        f'        <tbody>{rumor_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section class="dac-section" id="expired-codes">\n'
        '    <h2>Expired Codes &amp; Where New Codes Drop</h2>\n'
        f'    {expired_html}\n'
        f'    <p>BrickSand Cakes publishes official promo codes directly in the <a href="{esc(pages_data["roblox_url"])}" target="_blank" rel="noopener noreferrer">Decorate a Cake Roblox experience description</a> alongside major updates (last updated {esc(pages_data["stats_snapshot"]["last_game_update"])}). Bookmark this page for updated reward checks without scrolling through unverified social lists.</p>\n'
        '  </section>\n'
        f'  {ad_slot_html("heartopia_in_content_3", False)}\n'
        f'  {faq_html}\n'
        f'  {render_related(pages_data, page, st)}\n'
        '</main>'
    )
    return body, [bc_ld, faq_ld]


def render_beginner_body(pages_data: dict, codes_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)

    milestone_rows = "\n".join(
        f'<tr><td><strong>{esc(m["step"])}</strong></td><td>{esc(m["name"])}</td><td>{esc(render_sub(m["cost"], st))}</td><td>{esc(render_sub(m["effect"], st))}</td></tr>'
        for m in pages_data["bakery_milestones"]
    )
    hud_rows = "\n".join(
        f'<tr><td><strong>{esc(h["name"])}</strong></td><td>{esc(h["side"])}</td><td>{esc(h["purpose"])}</td></tr>'
        for h in pages_data["hud_menus"]
    )

    f1 = img_tag("/assets/decorate-a-cake/frames/starter-plot-ui.webp", "Empty starter bakery plot with Bakery Progress 1/48, Offline $0/day, and the free Decorating Station", loading="eager")
    f2 = img_tag("/assets/decorate-a-cake/frames/bakery-floor-upgrade.webp", "Purchasing the $10 Bakery Floor upgrade for +900% Cake Value", loading="lazy")
    f3 = img_tag("/assets/decorate-a-cake/frames/bakery-progress-glossy.webp", "Bakery Progress 4/48 showing the Glossy Finish unlock banner and x2 Goldify display option", loading="lazy")
    f4 = img_tag("/assets/decorate-a-cake/frames/bakery-second-floor-hud.webp", "Bakery Progress 22/48 with pink spiral staircase to the second floor, 7 left HUD buttons, and Daily Rewards", loading="lazy")

    cs = st["codes"]
    if cs["live"] and cs["active_count"] > 0:
        fc = cs["active"][0]
        step1_html = f'<li><strong>Redeem <code>{esc(fc["code"])}</code> immediately</strong> via the top-left Ticket icon for {esc(fc["reward"])} (<a href="/decorate-a-cake/codes/">exact steps here</a>).</li>'
        mistake1_tail = f'Redeem <code>{esc(fc["code"])}</code> and step on the floor pad first.'
        note_tail = f'Redeem <code>{esc(fc["code"])}</code> first so you clear the floor and opening counter regardless of minor balance tweaks.'
    else:
        step1_html = '<li><strong>Check current code status</strong> (<a href="/decorate-a-cake/codes/">Codes tracker</a>) and sell one starter cake on your free Decorating Station to earn your first $10.</li>'
        mistake1_tail = 'Save your very first $10 from selling a starter cake and step on the floor pad immediately.'
        note_tail = 'Sell your starter cake and prioritize the Bakery Floor pad first regardless of minor balance tweaks.'

    faqs = [
        {"q": "How do I stop other players from standing on my cake while I decorate?", "a": "Public servers hold up to 6 players and official Roblox settings currently have private servers disabled (createVipServersAllowed: false). If someone blocks your camera on your stand, open the Roblox server list sorted by Ascending player count and join a 1–2 player public server instead."},
        {"q": "How does Offline Cash ($/day) work in Decorate a Cake?", "a": "Your Offline $/day tracker under the top Bakery Progress bar grows as you place cakes, unlock display stands, and hire bakers. Pairing active displays with the 40 Robux Rebirth Master pass multiplies offline baker and cake income by 1.5x."},
        {"q": "When do I unlock Glossy Frosting and the Second Floor?", "a": "Glossy Finish unlocks automatically via the in-game milestone banner at Bakery Progress 4/48. Continuing through display stands, cafe tables, and structural upgrades builds the spiral staircase to the second floor by 22/48."},
        {"q": "What does x2 Goldify on a display stand do?", "a": "x2 Goldify is a paid stand boost (shown at 29 Robux in our Dec 2026 gameplay capture) that doubles the payout value of a displayed cake. Skip it on early tutorial cakes and reserve paid Robux for permanent passes like Rebirth Master (40 R$) first."}
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Beginner & Bakery Progression FAQ")

    body = (
        '<main id="main-content" class="dac-main">\n'
        f'  {bc_html}\n'
        '  <header class="dac-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="dac-meta-line">Heartopia.Life · Updated {esc(pages_data["updated_long"])} · {esc(pages_data["patch_label"])}</p>\n'
        '    <p class="dac-lead">Go from an empty $0 plot to a two-story bakery with key milestones along the 48-step progress bar, all 9 HUD menus, Daily Rewards shortcuts, and quiet-server tips.</p>\n'
        '  </header>\n'
        '  <div class="dac-answer-box">\n'
        '    <span class="dac-answer-kicker">First 30 Minutes Action Plan</span>\n'
        '    <ol>\n'
        f'      {step1_html}\n'
        '      <li><strong>Buy the $10 Bakery Floor (Step 2/48)</strong> before touching optional decor—it multiplies cake payout by <strong>+900% Cake Value</strong>.</li>\n'
        '      <li><strong>Finish one fast high-star cake</strong> using <em>Cover Cake</em> in Frosting, a quick Star piping border, and free Cherry/Strawberry toppings, then click <strong>FINISH</strong>.</li>\n'
        '      <li><strong>Unlock the Sell Counter &amp; Display Stands</strong> so NPC buyers keep clearing cakes and raising your <code>Offline: $/day</code> rate.</li>\n'
        '      <li><strong>Hit Bakery Progress 4/48</strong> to unlock <strong>Frosting: Glossy Finish</strong> and claim your right-side <strong>Daily Rewards</strong> tasks (such as 5+ Cherry toppings).</li>\n'
        '      <li><strong>Claim Free! gifts and Wheel spins</strong> on the left HUD while pushing structural upgrades toward the 22/48 spiral staircase and 48/48 Rebirth threshold.</li>\n'
        '    </ol>\n'
        '  </div>\n'
        '  <nav class="dac-toc" aria-label="On this page">\n'
        '    <a href="#core-loop">Core Gameplay Loop</a>\n'
        '    <a href="#bakery-milestones">Key Bakery Milestones</a>\n'
        '    <a href="#hud-menus">All 9 HUD Menus Explained</a>\n'
        '    <a href="#common-mistakes">Common Beginner Mistakes</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        f'  {ad_slot_html("heartopia_in_content", False)}\n'
        '  <section class="dac-section" id="core-loop">\n'
        '    <h2>Core Gameplay Loop: Decorate, Display, Upgrade, Rebirth</h2>\n'
        '    <p>Every session in Decorate a Cake follows a tight four-stage tycoon loop. Walk up to your green <strong>DECORATE</strong> stand to open the 6-tab cake workbench (Frosting, Piping, Drizzle, Toppings, Crumbs, Cake). Watch the top-right <strong>READY TO FINISH!</strong> star meter as you layer colors and toppings, then press <strong>FINISH</strong> to log the cake in your collection and place it on a display stand for customers to buy.</p>\n'
        '    <figure class="dac-figure">\n'
        f'      {f1}\n'
        '      <figcaption>Starting plot at Bakery Progress 1/48 with $0 cash, Offline $0/day, and the glowing DECORATE arrow pointing to your free turntable.</figcaption>\n'
        '    </figure>\n'
        '    <p>Reinvest cash strictly into green upgrade pads until your income snowballs. Each completed pad advances the top <strong>Bakery Progress (X/48)</strong> meter, unlocking fresh finishes, extra tables, bakers that earn while you are offline, and eventually the second floor. Check the <a href="/decorate-a-cake/decorating-guide/">Decorating Tools Database</a> to see every free vs unlockable workbench option.</p>\n'
        '  </section>\n'
        f'  {ad_slot_html("heartopia_in_content_2", False)}\n'
        '  <section class="dac-section" id="bakery-milestones">\n'
        '    <h2>Key Bakery Progress Milestones (48-Step Bar)</h2>\n'
        '    <p>Rather than spreading funds randomly across expensive decor, aim for these key progression breakpoints verified across live gameplay builds:</p>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table">\n'
        '        <thead><tr><th>Progress</th><th>Milestone</th><th>Cost / Trigger</th><th>Gameplay Impact</th></tr></thead>\n'
        f'        <tbody>{milestone_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <figure class="dac-figure">\n'
        f'      {f2}\n'
        '      <figcaption>Step 2/48 Bakery Floor pad ($10) displaying the +900% Cake Value multiplier—the single biggest early jump in the game.</figcaption>\n'
        '    </figure>\n'
        '    <figure class="dac-figure">\n'
        f'      {f3}\n'
        '      <figcaption>Reaching Bakery Progress 4/48 triggers the Glossy Finish unlock banner alongside a paid x2 Goldify display boost (29 Robux shown in capture).</figcaption>\n'
        '    </figure>\n'
        '    <div class="dac-note">\n'
        f'      <strong>Pricing note:</strong> Earlier December builds showed a $20 tag on the Bakery Floor, while current late-December builds display $10 for the same +900% Cake Value boost. {note_tail}\n'
        '    </div>\n'
        '  </section>\n'
        '  <section class="dac-section" id="hud-menus">\n'
        '    <h2>All 9 HUD Menus &amp; Side Buttons Explained</h2>\n'
        '    <p>Once your bakery expands past the opening tutorial, both side bars fill with progression menus. Here is what each button actually opens:</p>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table">\n'
        '        <thead><tr><th>Menu Button</th><th>Position</th><th>What It Does</th></tr></thead>\n'
        f'        <tbody>{hud_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <figure class="dac-figure">\n'
        f'      {f4}\n'
        '      <figcaption>Mid-game bakery at Progress 22/48 showing the pink spiral staircase, all 7 left HUD menus (Shop through Rebirth), and right-side Daily Rewards.</figcaption>\n'
        '    </figure>\n'
        '  </section>\n'
        '  <section class="dac-section" id="common-mistakes">\n'
        '    <h2>5 Common Beginner Mistakes (And Fast Fixes)</h2>\n'
        '    <ul>\n'
        f'      <li><strong>Baking before buying the $10 Bakery Floor:</strong> Without the +900% Cake Value floor, early cakes pay a fraction of their real value. {mistake1_tail}</li>\n'
        '      <li><strong>Hand-painting base frosting slowly:</strong> Press <strong>Cover Cake</strong> in the Frosting tab to coat the entire sponge evenly in one click, then add two-tone accents or piping on top.</li>\n'
        '      <li><strong>Ignoring right-side Daily Rewards:</strong> Quests like <em>5+ Cherry toppings</em> or <em>15+ toppings</em> can be cleared in 20 seconds using starter fruits while you are already decorating.</li>\n'
        '      <li><strong>Fighting trolls on crowded 6-player servers:</strong> Because private servers are currently disabled on Roblox (<code>createVipServersAllowed: false</code>), sort the Roblox server list by Ascending player count and hop into a 1–2 player public server whenever someone stands on your turntable.</li>\n'
        '      <li><strong>Buying Speedy Shoes before Rebirth Master:</strong> Walk speed feels nice on the second floor, but <a href="/decorate-a-cake/cash-rebirth-gamepasses/">Rebirth Master (40 Robux)</a> costs one-fifth as much and boosts both active and offline income by 1.5x.</li>\n'
        '    </ul>\n'
        '  </section>\n'
        f'  {ad_slot_html("heartopia_in_content_3", False)}\n'
        f'  {faq_html}\n'
        f'  {render_related(pages_data, page, st)}\n'
        '</main>'
    )
    return body, [bc_ld, faq_ld]


def render_decorating_body(pages_data: dict, codes_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)

    cat_icons = {
        "Frosting": "/assets/decorate-a-cake/icons/game-icon.webp",
        "Piping": "/assets/decorate-a-cake/icons/pass-golden-cakes.webp",
        "Drizzle": "/assets/decorate-a-cake/icons/ui-bakery-badge.webp",
        "Toppings": "/assets/decorate-a-cake/icons/ui-cherry-topping.webp",
        "Crumbs": "/assets/decorate-a-cake/icons/pass-billboard.webp",
        "Cake": "/assets/decorate-a-cake/icons/pass-vip.webp",
        "Special Modes": "/assets/decorate-a-cake/icons/ui-codes-ticket.webp",
    }

    categories = sorted({t["category"] for t in pages_data["decorating_tools"]})
    cat_opts = '<option value="all">All tabs</option>' + "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in categories
    )

    tool_rows = []
    for idx_t, t in enumerate(pages_data["decorating_tools"], 1):
        unlock_low = t["unlock"].lower()
        ugroup = "Free" if ("free" in unlock_low or "starter" in unlock_low or "always" in unlock_low) else "Unlock"
        ic = img_tag(cat_icons.get(t["category"], "/assets/decorate-a-cake/icons/game-icon.webp"), "", loading="lazy", cls="dac-cell-icon")
        badge_cls = "dac-badge dac-badge-active" if ugroup == "Free" else "dac-badge dac-badge-tier"
        tool_rows.append(
            f'<tr id="tool-{esc(t["slug"])}" data-slug="{esc(t["slug"])}" data-name="{esc(t["name"])}" data-order="{idx_t}" data-cat="{esc(t["category"])}" data-unlock-group="{ugroup}">'
            f'<td><div class="dac-cell-entity">{ic}<strong>{esc(t["name"])}</strong></div></td>'
            f'<td>{esc(t["category"])}</td>'
            f'<td><span class="{badge_cls}">{esc(t["unlock"])}</span></td>'
            f'<td>{esc(t["controls"])}</td>'
            f'<td>{esc(t["best_use"])}</td>'
            '</tr>'
        )
    tool_rows.append(
        '<tr id="dac-tool-empty" hidden><td colspan="5">No workbench tools match that filter. Click Reset to view all entries.</td></tr>'
    )

    quest_rows = "\n".join(
        f'<tr><td><strong>{esc(q["task"])}</strong></td><td>{esc(q["how_to_clear"])}</td></tr>'
        for q in pages_data["daily_quests"]
    )

    f_frost = img_tag("/assets/decorate-a-cake/frames/workbench-frosting-panel.webp", "Decorate a Cake 6-tab Frosting panel with Cover Cake, Matte/Glossy/Shimmer finishes, and READY TO FINISH star meter", loading="eager")
    f_pipe = img_tag("/assets/decorate-a-cake/frames/workbench-piping-borders.webp", "Piping tab showing Star, Rosette, Shell, Pearl, Frost Snow Rosette nozzles, Size and Spacing sliders, and BORDERS button", loading="lazy")
    f_top = img_tag("/assets/decorate-a-cake/frames/workbench-toppings-bar.webp", "Toppings toolbar showing starter Cherry and Strawberry alongside locked Blueberry, Choc Chip, and Gumdrop slots", loading="lazy")

    faqs = [
        {"q": "How do you frost a whole cake quickly without missing spots?", "a": "Open the Frosting tab (Tab 1), pick any color from the 12-color swatch grid, and click the green Cover Cake button under the Size slider to coat the entire cake evenly in one tap."},
        {"q": "How do you get the Frost Snow Rosette piping nozzle for free?", "a": "Toggle the CHRISTMAS FREE / CHRISTMAS ON switch along the top of the decorating workbench. That activates the seasonal Frost Snow Rosette nozzle inside the Piping tab without spending Robux."},
        {"q": "How do you clear the 5+ Cherry toppings and 15+ toppings Daily Rewards fast?", "a": "Cherry and Strawberry are both unlocked from minute one in the Toppings tab. Tap Cherry 5 or more times on any frosted cake for the Cherry quest, or scatter 15+ combined Strawberries and Cherries before pressing FINISH."},
        {"q": "Why does the top-right estimate show different cash numbers on different cakes?", "a": "The READY TO FINISH! estimate reflects your star rating plus your active bakery multipliers (such as the +900% Bakery Floor, progression tier, and Game Passes), so late-game screenshots show much higher figures than a brand-new $0 plot."}
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Decorating Workbench & 5-Star FAQ")

    body = (
        '<main id="main-content" class="dac-main">\n'
        f'  {bc_html}\n'
        '  <header class="dac-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="dac-meta-line">Heartopia.Life · Updated {esc(pages_data["updated_long"])} · {st["tool_count"]} Workbench Entries</p>\n'
        '    <p class="dac-lead">Search and filter every tool across all 6 decorating tabs—Frosting, Piping, Drizzle, Toppings, Crumbs, and Cake—plus free Christmas tools, BORDERS trim, and Daily Rewards shortcuts.</p>\n'
        '  </header>\n'
        '  <div class="dac-answer-box">\n'
        '    <span class="dac-answer-kicker">Quick 5-Star Decorating Order</span>\n'
        '    <p>Start in <strong>Frosting</strong> and tap <strong>Cover Cake</strong> for instant full coverage, switch to <strong>Piping</strong> with <strong>BORDERS</strong> or the free Star nozzle, add <strong>Drizzle</strong> or <strong>Crumbs</strong>, then place <strong>Toppings</strong> until the top-right <strong>READY TO FINISH!</strong> meter climbs to 4–5 stars before clicking <strong>FINISH</strong>.</p>\n'
        '  </div>\n'
        '  <section class="dac-section" id="tools-database">\n'
        f'    <h2>Searchable Workbench Database ({st["tool_count"]} Entries)</h2>\n'
        '    <div class="dac-filters">\n'
        '      <div class="dac-filter-field">\n'
        '        <label for="dac-tool-search">Search tools, nozzles &amp; toppings</label>\n'
        '        <input id="dac-tool-search" type="search" placeholder="e.g. Glossy, Cherry, Pearl, Borders...">\n'
        '      </div>\n'
        '      <div class="dac-filter-field">\n'
        '        <label for="dac-tool-cat">Workbench Tab</label>\n'
        f'        <select id="dac-tool-cat">{cat_opts}</select>\n'
        '      </div>\n'
        '      <div class="dac-filter-field">\n'
        '        <label for="dac-tool-unlock">Access</label>\n'
        '        <select id="dac-tool-unlock">\n'
        '          <option value="all">All access</option>\n'
        '          <option value="Free">Starter / Free</option>\n'
        '          <option value="Unlock">Unlockable</option>\n'
        '        </select>\n'
        '      </div>\n'
        '      <div class="dac-filter-field">\n'
        '        <label for="dac-tool-sort">Sort by</label>\n'
        '        <select id="dac-tool-sort" data-sort>\n'
        '          <option value="default">Workbench Order</option>\n'
        '          <option value="free-first">Starter / Free First</option>\n'
        '          <option value="name-asc">Name (A–Z)</option>\n'
        '        </select>\n'
        '      </div>\n'
        '      <button type="button" id="dac-tool-reset" class="dac-btn dac-btn-outline">Reset</button>\n'
        '    </div>\n'
        f'    <p id="dac-tool-count" class="dac-filter-status" aria-live="polite">Showing {st["tool_count"]} of {st["tool_count"]} workbench entries</p>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table" id="tools-table">\n'
        '        <thead><tr><th>Tool / Option</th><th>Tab</th><th>Unlock</th><th>Controls</th><th>Best Use</th></tr></thead>\n'
        '        <tbody>\n'
        '          ' + "\n          ".join(tool_rows) + '\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <nav class="dac-toc" aria-label="On this page">\n'
        '    <a href="#tools-database">Workbench Database</a>\n'
        '    <a href="#frosting-piping">Frosting &amp; Piping Visuals</a>\n'
        '    <a href="#toppings-christmas">Toppings &amp; Free Christmas Pack</a>\n'
        '    <a href="#daily-quests">Daily Rewards Quests</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        f'  {ad_slot_html("heartopia_in_content", False)}\n'
        '  <section class="dac-section" id="frosting-piping">\n'
        '    <h2>Frosting Finishes, Piping Nozzles &amp; BORDERS</h2>\n'
        '    <p>The Frosting panel includes 12 base colors, a brush <strong>Size</strong> slider, a one-click <strong>Cover Cake</strong> fill button, an <strong>Erase</strong> tool, and three finish textures: <strong>Matte</strong> (starter), <strong>Glossy</strong> (unlocked at <a href="/decorate-a-cake/beginner-guide/#bakery-milestones">Bakery Progress 4/48</a>), and <strong>Shimmer</strong>. Rotate your cake with the on-screen arrows and pinch or scroll to zoom before piping edges.</p>\n'
        '    <figure class="dac-figure">\n'
        f'      {f_frost}\n'
        '      <figcaption>Full 6-tab Frosting workbench showing Matte/Glossy/Shimmer finishes, Cover Cake, MAGIC ICING, and the top-right READY TO FINISH! preview (payout values vary by your active multipliers).</figcaption>\n'
        '    </figure>\n'
        '    <p>In the <strong>Piping</strong> tab, you begin with the <strong>Star</strong> nozzle and unlock <strong>Rosette</strong>, <strong>Shell</strong>, and <strong>Pearl</strong> tips as you progress. Use the <strong>Spacing</strong> slider to tighten swirl rings or tap <strong>BORDERS</strong> along the top bar for fast symmetrical edging.</p>\n'
        '    <figure class="dac-figure">\n'
        f'      {f_pipe}\n'
        '      <figcaption>Piping workbench with CHRISTMAS ON active, revealing Star, Rosette, Shell, Pearl, and the free Frost Snow Rosette nozzle alongside Size, Spacing, and BORDERS (estimated cash preview reflects active multipliers).</figcaption>\n'
        '    </figure>\n'
        '  </section>\n'
        f'  {ad_slot_html("heartopia_in_content_2", False)}\n'
        '  <section class="dac-section" id="toppings-christmas">\n'
        '    <h2>Starter Toppings, Unlockables &amp; Free Seasonal Toggles</h2>\n'
        '    <p><strong>Strawberry</strong> and <strong>Cherry</strong> are available immediately at zero cost, while <strong>Blueberry</strong>, <strong>Choc Chip</strong>, <strong>Gumdrop</strong>, and <strong>Sparkle Candle</strong> unlock as you expand your bakery. Adjust the <strong>Size</strong> slider (starting at 1.0x) to mix larger centerpiece fruit with tighter border garnishes.</p>\n'
        '    <figure class="dac-figure">\n'
        f'      {f_top}\n'
        '      <figcaption>Toppings toolbar showing starter Strawberry and Cherry unlocked next to Blueberry, Choc Chip, and Gumdrop slots.</figcaption>\n'
        '    </figure>\n'
        '    <p>Always check the top workbench strip for <strong>CHRISTMAS FREE</strong> (which enables festive items like Frost Snow Rosette at zero Robux) and <strong>MAGIC ICING</strong> for multi-color icing effects. Use <strong>Undo</strong> or <strong>Clear</strong> instead of <strong>Discard</strong> whenever you want to redo one layer without restarting the base.</p>\n'
        '  </section>\n'
        '  <section class="dac-section" id="daily-quests">\n'
        '    <h2>Daily Rewards Quests Speed-Clear Table</h2>\n'
        '    <p>Check the right-side <strong>DAILY REWARDS</strong> box before entering the workbench so one cake knocks out multiple objectives at once:</p>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table">\n'
        '        <thead><tr><th>Observed Daily Objective</th><th>Fastest Way to Clear</th></tr></thead>\n'
        f'        <tbody>{quest_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '    <p>Once your cakes consistently hit 4–5 stars, boost their cash payout further with the <a href="/decorate-a-cake/cash-rebirth-gamepasses/">Game Passes &amp; Rebirth Cash Calculator</a>.</p>\n'
        '  </section>\n'
        f'  {ad_slot_html("heartopia_in_content_3", False)}\n'
        f'  {faq_html}\n'
        f'  {render_related(pages_data, page, st)}\n'
        '</main>'
    )
    return body, [bc_ld, faq_ld]


def render_passes_body(pages_data: dict, codes_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)

    active_passes = [gp for gp in pages_data["game_passes"] if gp.get("for_sale")]
    pass_rows = []
    for idx_p, gp in enumerate(active_passes, 1):
        ic = img_tag(gp["icon"], "", loading="eager", cls="dac-cell-icon")
        pass_rows.append(
            f'<tr id="pass-{esc(gp["slug"])}" data-slug="{esc(gp["slug"])}" data-rank="{idx_p}" data-price="{gp["price_robux"]}">'
            f'<td><div class="dac-cell-entity">{ic}<strong>{esc(gp["name"])}</strong></div></td>'
            f'<td><strong>{gp["price_robux"]} R$</strong></td>'
            f'<td><span class="dac-badge dac-badge-tier">{esc(gp["efficiency_tier"])}</span></td>'
            f'<td>{esc(gp["official_desc"])}</td>'
            f'<td>{esc(gp["value_verdict"])}</td>'
            '</tr>'
        )
    pass_rows.append(
        '<tr id="dac-pass-empty" hidden><td colspan="5">No Game Passes match your search term.</td></tr>'
    )

    unlisted_cards = []
    for up in pages_data["unlisted_passes"]:
        ic = img_tag(up["icon"], "", loading="lazy", cls="dac-cell-icon")
        unlisted_cards.append(
            '<div class="dac-mini-card">'
            f'<div class="dac-cell-entity">{ic}<div><h3>{esc(up["name"])} (Not For Sale)</h3>'
            f'<p><strong>Official API text:</strong> {esc(up["official_desc"])}</p></div></div>'
            f'<p style="margin-top:8px">{esc(up["note"])}</p>'
            '</div>'
        )

    f_glossy = img_tag("/assets/decorate-a-cake/frames/bakery-progress-glossy.webp", "In-game bakery display showing x2 Goldify boost beside the cake stand", loading="lazy")
    f_hud = img_tag("/assets/decorate-a-cake/frames/bakery-second-floor-hud.webp", "Left HUD Rebirth and Shop icons alongside right-side 1.5x Cash and Daily Rewards", loading="lazy")

    faqs = [
        {"q": "Which Decorate a Cake Game Pass should I buy first?", "a": "Buy Rebirth Master (40 Robux) first. It delivers 1.5x cash from both cakes and automated bakers—including offline income—and explicitly stacks with your Rebirths, giving five times better per-Robux efficiency than VIP (200 Robux)."},
        {"q": "Is Golden Cakes worth 240 Robux?", "a": "Golden Cakes turns every 5th cake sold into a 3x payout, which averages out to a 1.40x long-term multiplier across every 5 cakes. Because it costs 240 Robux, pick up Rebirth Master (40 R$), Billboard (25 R$), and VIP (200 R$) before buying Golden Cakes."},
        {"q": "Can I buy the Steal Cakes Game Pass in Decorate a Cake?", "a": "No. Official Roblox Game Pass metadata lists Steal Cakes as not for sale with the developer note Oven experiment only, so it cannot be purchased in the live shop right now."},
        {"q": "Does Rebirth Master really work while offline?", "a": "Yes. Its official Roblox pass description confirms that you earn 1.5x cash from your cakes and bakers even while offline, forever, and that the bonus stacks with your rebirths."}
    ]
    faq_html, faq_ld = render_faq_section(faqs, "Game Passes, Rebirth & Cash FAQ")

    body = (
        '<main id="main-content" class="dac-main">\n'
        f'  {bc_html}\n'
        '  <header class="dac-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="dac-meta-line">Heartopia.Life · Updated {esc(pages_data["updated_long"])} · {st["active_pass_count"]} Active Official Game Passes</p>\n'
        '    <p class="dac-lead">Compare every live Decorate a Cake Roblox Game Pass by Robux cost and payout return, plan Rebirth and offline baker income, and run stacked multipliers in our live calculator.</p>\n'
        '  </header>\n'
        '  <div class="dac-answer-box">\n'
        '    <span class="dac-answer-kicker">Best Robux Buy Order</span>\n'
        '    <p><strong>1. Rebirth Master (40 R$)</strong> for 1.5x active, baker, and offline cash &rarr; <strong>2. Billboard (25 R$)</strong> for +50% customer speed &rarr; <strong>3. VIP (200 R$)</strong> for +50% cake cash &rarr; <strong>4. Golden Cakes (240 R$)</strong> or <strong>Greedy Customers (140 R$)</strong> &rarr; <strong>Skip Speedy Shoes (200 R$)</strong> until income passes are done.</p>\n'
        '  </div>\n'
        '  <section class="dac-section" id="passes-table">\n'
        f'    <h2>All {st["active_pass_count"]} On-Sale Game Passes Compared</h2>\n'
        '    <p>Prices and exact benefit wording below are pulled from the official Roblox Game Passes catalog for BrickSand Cakes (Universe 10777317895) on December 29, 2026:</p>\n'
        '    <div class="dac-filters">\n'
        '      <div class="dac-filter-field">\n'
        '        <label for="dac-pass-search">Filter Game Passes</label>\n'
        '        <input id="dac-pass-search" type="search" placeholder="e.g. offline, golden, VIP, 40...">\n'
        '      </div>\n'
        '      <div class="dac-filter-field">\n'
        '        <label for="dac-pass-sort">Sort by</label>\n'
        '        <select id="dac-pass-sort" data-sort>\n'
        '          <option value="value">Recommended Buy Order</option>\n'
        '          <option value="price-asc">Price: Low to High (Robux)</option>\n'
        '          <option value="price-desc">Price: High to Low (Robux)</option>\n'
        '        </select>\n'
        '      </div>\n'
        '    </div>\n'
        f'    <p id="dac-pass-count" class="dac-filter-status" aria-live="polite">Showing {st["active_pass_count"]} of {st["active_pass_count"]} on-sale Game Passes</p>\n'
        '    <div class="dac-table-wrap">\n'
        '      <table class="dac-table" id="passes-table-grid">\n'
        '        <thead><tr><th>Game Pass</th><th>Price</th><th>Value Tier</th><th>Official Effect</th><th>Buying Verdict</th></tr></thead>\n'
        '        <tbody>\n'
        '          ' + "\n          ".join(pass_rows) + '\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <nav class="dac-toc" aria-label="On this page">\n'
        '    <a href="#passes-table">All 6 Active Game Passes</a>\n'
        '    <a href="#cash-calculator">Cash Multiplier Calculator</a>\n'
        '    <a href="#rebirth-offline">Rebirth, Bakers &amp; x2 Goldify</a>\n'
        '    <a href="#steal-cakes">Unlisted Steal Cakes Status</a>\n'
        '    <a href="#faq">FAQ</a>\n'
        '  </nav>\n'
        f'  {ad_slot_html("heartopia_in_content", False)}\n'
        f'  {ad_slot_html("heartopia_in_content_2", False)}\n'
        '  <section class="dac-section" id="cash-calculator">\n'
        '    <h2>Cake Cash Multiplier &amp; Game Pass ROI Calculator</h2>\n'
        '    <p>Test how the <strong>$10 in-game cash Bakery Floor (+900% / 10x)</strong>, optional <strong>x2 Goldify (29 R$ per stand boost in Dec 2026 capture)</strong>, your <strong>Rebirth multiplier</strong>, and permanent cash Game Passes combine under a multiplicative model based on each pass\'s official effect wording.</p>\n'
        '    <form id="dac-cash-calc" class="dac-calc-grid" onsubmit="return false;">\n'
        '      <div class="dac-calc-card">\n'
        '        <h3>1. Base Cake &amp; Multipliers</h3>\n'
        '        <div class="dac-filter-field" style="margin-bottom:12px">\n'
        '          <label for="calc-base">Unboosted Base Cake Value ($)</label>\n'
        '          <input id="calc-base" type="number" min="1" max="1000000000000" step="10" value="100">\n'
        '        </div>\n'
        '        <div class="dac-filter-field" style="margin-bottom:12px">\n'
        '          <label for="calc-rebirth-mult">Your Rebirth / Shop Multiplier (1.0 = No Rebirth)</label>\n'
        '          <input id="calc-rebirth-mult" type="number" min="1" max="1000000" step="0.5" value="1">\n'
        '        </div>\n'
        '        <div class="dac-check-list">\n'
        '          <label class="dac-check-item"><input type="checkbox" id="calc-floor" checked><span><strong>Bakery Floor (+900% Cake Value)</strong> — $10 in-game cash (10x base)</span></label>\n'
        '          <label class="dac-check-item"><input type="checkbox" id="calc-rebirth-master" checked><span><strong>Rebirth Master (40 R$)</strong> — 1.5x cakes &amp; bakers (incl. offline)</span></label>\n'
        '          <label class="dac-check-item"><input type="checkbox" id="calc-vip"><span><strong>VIP (200 R$)</strong> — +50% cash per cake sold (1.5x)</span></label>\n'
        '          <label class="dac-check-item"><input type="checkbox" id="calc-greedy"><span><strong>Greedy Customers (140 R$)</strong> — +25% customer payment (1.25x)</span></label>\n'
        '          <label class="dac-check-item"><input type="checkbox" id="calc-golden"><span><strong>Golden Cakes (240 R$)</strong> — Every 5th cake pays 3x (1.40x avg across 5 equal cakes)</span></label>\n'
        '          <label class="dac-check-item"><input type="checkbox" id="calc-goldify"><span><strong>x2 Goldify Stand (29 R$ per capture)</strong> — Paid stand boost doubling displayed cake payout (2.0x)</span></label>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div class="dac-calc-card">\n'
        '        <h3>2. Estimated Payout Summary</h3>\n'
        '        <div class="dac-calc-results" aria-live="polite">\n'
        '          <div class="dac-stat-box"><span class="dac-stat-label">Standard Cake</span><span class="dac-stat-val" id="out-single">$1,500</span></div>\n'
        '          <div class="dac-stat-box"><span class="dac-stat-label">5th Cake (Golden)</span><span class="dac-stat-val" id="out-fifth">$1,500</span></div>\n'
        '          <div class="dac-stat-box"><span class="dac-stat-label">5-Cake Average</span><span class="dac-stat-val" id="out-avg">$1,500</span></div>\n'
        '          <div class="dac-stat-box"><span class="dac-stat-label">Effective Multiplier</span><span class="dac-stat-val" id="out-mult">15x</span></div>\n'
        '        </div>\n'
        '        <p class="dac-filter-status" style="margin-top:14px" id="out-robux">40 Robux selected (permanent passes)</p>\n'
        '        <div class="dac-note">\n'
        '          <strong>Model note:</strong> Estimates apply each pass\'s official published percentage multiplicatively, and Golden Cakes 1.40x assumes five equal-value base cakes (7x total payout per 5 cakes). Permanent Game Pass totals are shown separately from the 29 R$ x2 Goldify stand boost observed in our Dec 2026 capture. Exact in-game rounding or stacking order can change with developer balance patches.\n'
        '        </div>\n'
        '      </div>\n'
        '    </form>\n'
        '  </section>\n'
        '  <section class="dac-section" id="rebirth-offline">\n'
        '    <h2>Free-to-Play Cash Farming &amp; Paid Boost Boundaries</h2>\n'
        '    <p>You do not need Robux to reach millions in Decorate a Cake. Focus on four free income engines in order (keeping optional Robux boosts like the 29 R$ x2 Goldify stand separate):</p>\n'
        '    <ol>\n'
        f'      <li><strong>{"Redeem <code>" + esc(st["codes"]["active"][0]["code"]) + "</code> + " if (st["codes"]["live"] and st["codes"]["active_count"] > 0) else ""}Buy $10 Bakery Floor:</strong> Immediately unlocks the +900% Cake Value baseline (<a href="/decorate-a-cake/codes/">Codes page</a>).</li>\n'
        '      <li><strong>Stack Daily Rewards + 1.5x Cash boosts:</strong> Clear quick right-HUD tasks while your display stands sell cakes continuously.</li>\n'
        '      <li><strong>Unlock Automated Bakers &amp; Display Capacity:</strong> Advancing toward 48/48 raises your <code>Offline: $/day</code> meter so you return to large cash piles every session.</li>\n'
        '      <li><strong>Use the Left-HUD Rebirth Menu:</strong> Once your bakery hits milestone upgrades, Rebirthing compounds future runs permanently.</li>\n'
        '    </ol>\n'
        '    <figure class="dac-figure">\n'
        f'      {f_glossy}\n'
        '      <figcaption>Display stand with the optional paid x2 Goldify boost (29 Robux shown in capture) beside Bakery Progress 4/48.</figcaption>\n'
        '    </figure>\n'
        '    <figure class="dac-figure">\n'
        f'      {f_hud}\n'
        '      <figcaption>Left-HUD Rebirth and Shop menus paired with right-side 1.5x Cash and Daily Rewards boosters.</figcaption>\n'
        '    </figure>\n'
        '  </section>\n'
        '  <section class="dac-section" id="steal-cakes">\n'
        '    <h2>What Happened to the Steal Cakes Game Pass?</h2>\n'
        '    <p>Players browsing external Roblox catalogs sometimes spot a 7th pass titled <strong>Steal Cakes</strong>. Official Roblox catalog data clarifies its exact status:</p>\n'
        '    ' + "\n    ".join(unlisted_cards) + '\n'
        '  </section>\n'
        f'  {ad_slot_html("heartopia_in_content_3", False)}\n'
        f'  {faq_html}\n'
        f'  {render_related(pages_data, page, st)}\n'
        '</main>'
    )
    return body, [bc_ld, faq_ld]


def render_about_body(pages_data: dict, page: dict, st: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    body = (
        '<main id="main-content" class="dac-main">\n'
        f'  {bc_html}\n'
        '  <header class="dac-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="dac-meta-line">Heartopia.Life · Updated {esc(pages_data["updated_long"])}</p>\n'
        '  </header>\n'
        '  <section class="dac-section">\n'
        '    <h2>Affiliation &amp; Scope</h2>\n'
        f'    <p>This Decorate a Cake section on Heartopia.Life is an independent, unofficial fan guide hub. It is not affiliated with, sponsored by, or endorsed by {esc(pages_data["developer"])}, HawesDoesIt, or Roblox Corporation. All game names, icons, and screenshots remain the property of their respective owners.</p>\n'
        f'    <p>This hub strictly covers Roblox <strong>Decorate a Cake</strong> (Place ID {esc(pages_data["place_id"])}, Universe ID {esc(pages_data["universe_id"])}) and does not mix codes or mechanics from unrelated experiences such as Cake Off or Make a Cake.</p>\n'
        '  </section>\n'
        '  <section class="dac-section">\n'
        '    <h2>How We Verify Facts &amp; Updates</h2>\n'
        f'    <p>Game metadata, active promo code strings, server limits, and all {st["active_pass_count"]} on-sale Game Pass prices are checked directly against public Roblox API endpoints and the official experience listing. In-game workbench tabs, key observed Bakery Progress milestones along the 48-step bar (such as Step 1/48 starter plot, Step 2/48 $10 Bakery Floor, Step 4/48 Glossy unlock, and the Step 22/48 second floor), HUD buttons, and Daily Rewards examples are cross-checked against live gameplay captures.</p>\n'
        f'    <p>Current verified baseline: <strong>{esc(pages_data["patch_label"])}</strong> (reviewed {esc(pages_data["updated_long"])}). When a patch adds new codes, changes upgrade prices, or releases seasonal tools, affected JSON data sources are updated and rebuilt across every hub table.</p>\n'
        '  </section>\n'
        '  <section class="dac-section">\n'
        '    <h2>Corrections &amp; Privacy</h2>\n'
        f'    <p>Spot an expired code, new Bakery Progress unlock, or changed Game Pass price? Send details through our <a href="/decorate-a-cake/contact/">Contact page</a> or email <a href="mailto:{esc(pages_data["contact_email"])}">{esc(pages_data["contact_email"])}</a>. Privacy and analytics disclosures for this section are covered under the <a href="/privacy/#decorate-a-cake">Heartopia.Life Privacy Policy</a>.</p>\n'
        '  </section>\n'
        '</main>'
    )
    return body, [bc_ld]


def render_contact_body(pages_data: dict, page: dict) -> tuple[str, list[dict]]:
    bc_html, bc_ld = render_breadcrumb(page)
    email = pages_data["contact_email"]
    body = (
        '<main id="main-content" class="dac-main">\n'
        f'  {bc_html}\n'
        '  <header class="dac-page-head">\n'
        f'    <h1>{esc(page["h1"])}</h1>\n'
        f'    <p class="dac-meta-line">Heartopia.Life · Updated {esc(pages_data["updated_long"])}</p>\n'
        '  </header>\n'
        '  <section class="dac-section">\n'
        '    <h2>Send a Decorate a Cake Correction or Update</h2>\n'
        f'    <p>Email our editorial team directly at <a href="mailto:{esc(email)}">{esc(email)}</a> with <strong>Decorate a Cake</strong> in the subject line. Include the page URL and what changed in-game so we can verify and update the hub quickly.</p>\n'
        '    <ul>\n'
        '      <li><strong>Codes updates:</strong> New official BrickSand Cakes promo codes or expired strings.</li>\n'
        '      <li><strong>Bakery Progress changes:</strong> Adjusted pad prices (such as Bakery Floor), new milestones past 48/48, or new buildings.</li>\n'
        '      <li><strong>Workbench &amp; Game Passes:</strong> Newly unlocked frosting finishes, piping nozzles, toppings, seasonal packs, or Robux price revisions.</li>\n'
        '    </ul>\n'
        '  </section>\n'
        '  <section class="dac-section">\n'
        '    <h2>Support Boundaries</h2>\n'
        f'    <p>We are an independent guide site and cannot access Roblox accounts, refund Robux Game Passes, or restore lost game saves. For account or billing support, contact Roblox Support or {esc(pages_data["developer"])} directly through the official Roblox experience page.</p>\n'
        '  </section>\n'
        '</main>'
    )
    return body, [bc_ld]


def render_page_html(pages_data: dict, codes_data: dict, page: dict, st: dict, theme_v: str, hub_v: str, app_v: str) -> str:
    slug = page["slug"]
    is_plain = bool(page.get("plain"))
    canonical = SITE + page["url"]
    og_image = SITE + page["og_image"]

    if slug == "":
        main_html, ld_blocks = render_hub_body(pages_data, codes_data, page, st)
        body_cls = "decorate-a-cake-theme decorate-a-cake-hub"
        extra_css = f'  <link rel="stylesheet" href="/assets/decorate-a-cake/hub.css?v={hub_v}">\n'
    elif slug == "codes":
        main_html, ld_blocks = render_codes_body(pages_data, codes_data, page, st)
        body_cls = "decorate-a-cake-theme decorate-a-cake-guide"
        extra_css = ""
    elif slug == "beginner-guide":
        main_html, ld_blocks = render_beginner_body(pages_data, codes_data, page, st)
        body_cls = "decorate-a-cake-theme decorate-a-cake-guide"
        extra_css = ""
    elif slug == "decorating-guide":
        main_html, ld_blocks = render_decorating_body(pages_data, codes_data, page, st)
        body_cls = "decorate-a-cake-theme decorate-a-cake-guide"
        extra_css = ""
    elif slug == "cash-rebirth-gamepasses":
        main_html, ld_blocks = render_passes_body(pages_data, codes_data, page, st)
        body_cls = "decorate-a-cake-theme decorate-a-cake-guide"
        extra_css = ""
    elif slug == "about":
        main_html, ld_blocks = render_about_body(pages_data, page, st)
        body_cls = "decorate-a-cake-theme decorate-a-cake-guide"
        extra_css = ""
    elif slug == "contact":
        main_html, ld_blocks = render_contact_body(pages_data, page)
        body_cls = "decorate-a-cake-theme decorate-a-cake-guide"
        extra_css = ""
    else:
        raise RuntimeError(f"Unknown page slug: {slug}")

    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    tail_ad_script = "" if is_plain else f"\n{AD_UNITS}"
    ld_html = "\n".join(
        f'  <script type="application/ld+json">{json_ld_dump(obj)}</script>'
        for obj in ld_blocks if obj
    )
    if ld_html:
        ld_html = "\n" + ld_html

    desc_text = render_sub(page["description"], st)
    raw_html = (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '  <meta charset="UTF-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'  <title>{esc(page["title"])}</title>\n'
        f'  <meta name="description" content="{esc(desc_text)}">\n'
        f'  <link rel="canonical" href="{esc(canonical)}">\n'
        f'  <meta property="og:title" content="{esc(page["title"])}">\n'
        f'  <meta property="og:description" content="{esc(desc_text)}">\n'
        f'  <meta property="og:url" content="{esc(canonical)}">\n'
        '  <meta property="og:type" content="website">\n'
        f'  <meta property="og:image" content="{esc(og_image)}">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        '  <link rel="icon" href="/favicon.ico" sizes="any">\n'
        '  <link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '  <link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
        f'  <link rel="stylesheet" href="/assets/decorate-a-cake/theme.css?v={theme_v}">\n'
        f'{extra_css}'
        f'{head_scripts}{ld_html}\n'
        '</head>\n'
        f'<body class="{body_cls}" data-format="{esc(page["format"])}">\n'
        f'{render_header(pages_data, slug)}\n'
        f'{main_html}\n'
        f'{render_footer(pages_data, st)}\n'
        f'<script defer src="/assets/decorate-a-cake/app.js?v={app_v}"></script>'
        f'{tail_ad_script}\n'
        '</body>\n'
        '</html>\n'
    )
    return "\n".join(line.rstrip(" \t") for line in raw_html.splitlines()) + "\n"


def render_all_in_memory(pages_data: dict, codes_data: dict, as_of: datetime) -> dict[str, str]:
    st = compute_stats(pages_data, codes_data, as_of)
    theme_v = asset_ver("/assets/decorate-a-cake/theme.css")
    hub_v = asset_ver("/assets/decorate-a-cake/hub.css")
    app_v = asset_ver("/assets/decorate-a-cake/app.js")
    out = {}
    for page in pages_data["pages"]:
        out[page["slug"]] = render_page_html(pages_data, codes_data, page, st, theme_v, hub_v, app_v)
    return out


def run_self_test() -> None:
    as_of_updated = parse_iso_utc(CODES_DATA["updated"] + "T12:00:00Z")
    st = compute_stats(PAGES_DATA, CODES_DATA, as_of_updated)
    expected_active = len(CODES_DATA["codes"])
    if st["tool_count"] != 24 or st["active_pass_count"] != 6 or st["codes"]["active_count"] != expected_active:
        raise RuntimeError(f"Unexpected baseline stats: {st}")

    # 1. Dynamic count + top-3 for_sale toggle mutation test (00 §0.2 #5, A03)
    mut_pages = copy.deepcopy(PAGES_DATA)
    mut_pages["decorating_tools"].pop()
    mut_pages["game_passes"][0]["for_sale"] = False  # Toggle #1 pass Rebirth Master off-sale!
    mut_html = render_all_in_memory(mut_pages, CODES_DATA, as_of_updated)
    if "All 23 Decorating Tools" not in mut_html[""] or "Showing 23 of 23 workbench entries" not in mut_html["decorating-guide"]:
        raise RuntimeError("Dynamic tool count mutation test failed")
    if "All 5 Game Passes" not in mut_html[""] or "All 5 On-Sale Game Passes Compared" not in mut_html["cash-rebirth-gamepasses"]:
        raise RuntimeError("Dynamic pass count mutation test failed")
    if 'id="pass-rebirth-master"' in mut_html["cash-rebirth-gamepasses"] or "Rebirth Master · S (Best Value)" in mut_html[""]:
        raise RuntimeError("for_sale=False #1 pass leaked into rendered pass table or hub preview")

    # 2. Three-state codes & full-7-page zero-residue scans (08 F1, B03, A03)
    h_active = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_updated)
    for c in CODES_DATA["codes"]:
        if f'data-copy-code="{c["code"]}"' not in h_active["codes"] or f'data-copy-code="{c["code"]}"' not in h_active[""]:
            raise RuntimeError(f"Active {c['code']} copy button missing")

    s_zero = copy.deepcopy(CODES_DATA)
    s_zero["codes"] = []
    s_zero["expired"] = [{"code": "OLD100", "reward": "$100 Cash", "expired_on": "2026-12-01"}]
    h_zero = render_all_in_memory(PAGES_DATA, s_zero, as_of_updated)
    for slug, doc in h_zero.items():
        if "data-copy-code=" in doc:
            raise RuntimeError(f"Zero-active leaked copy button into {slug!r}")
        if "RELEASE" in doc or "$1,000" in doc or "Redeem via the top-left Ticket" in doc:
            raise RuntimeError(f"Zero-active leaked stale RELEASE/$1,000/Redeem prompt into {slug!r}")
    if "0 active codes listed right now" not in h_zero["codes"].lower() or "OLD100" not in h_zero["codes"]:
        raise RuntimeError("Zero-active missing zero phrasing or expired archive fidelity")

    s_not_live = copy.deepcopy(CODES_DATA)
    s_not_live["live"] = False
    h_nl = render_all_in_memory(PAGES_DATA, s_not_live, as_of_updated)
    for slug, doc in h_nl.items():
        if "data-copy-code=" in doc or "RELEASE" in doc or "$1,000" in doc or "Redeem via the top-left Ticket" in doc:
            raise RuntimeError(f"live=False leaked active code text into {slug!r}")
    if "not live yet" not in h_nl["codes"].lower() or "Click the <strong>Ticket icon</strong>" in h_nl["codes"]:
        raise RuntimeError("live=False missing not-live phrasing or still instructs clicking Ticket icon")

    # 3. Multi-code + review_by overdue + UTC cross-day expiry boundary test (A03)
    s_timed = copy.deepcopy(CODES_DATA)
    s_timed["expired"] = [{"code": "LEGACY", "reward": "$50 Cash", "expired_on": "2026-11-20"}]
    s_timed["codes"] = [
        {
            "code": "FROST2027",
            "reward": "$2,500 Cash",
            "source_note": "Official test 1",
            "added": "2026-12-29T10:00:00+02:00",       # 08:00Z
            "expires_at": "2026-12-30T01:00:00+02:00",  # 2026-12-29T23:00Z (cross-day UTC!)
            "review_by": "2026-12-28",                  # overdue on 2026-12-29
        },
        {
            "code": "CAKEPARTY",
            "reward": "$500 Cash",
            "source_note": "Official test 2",
            "added": "2026-12-29T08:00:00Z",
            "expires_at": None,
            "review_by": "2027-01-15",
        },
    ]
    b_add = resolve_codes_state(s_timed, parse_iso_utc("2026-12-29T07:59:59Z"))
    a_add = resolve_codes_state(s_timed, parse_iso_utc("2026-12-29T08:00:00Z"))
    a_exp = resolve_codes_state(s_timed, parse_iso_utc("2026-12-29T23:00:00Z"))
    if b_add["active_count"] != 0 or a_add["active_count"] != 2 or a_add["needs_review"] != 1:
        raise RuntimeError(f"Dual-clock multi-code/review_by boundary failed: {b_add} / {a_add}")
    if a_exp["active_count"] != 1 or a_exp["expired_count"] != 2:
        raise RuntimeError(f"Dual-clock cross-day UTC expiry failed: {a_exp}")
    if a_exp["expired"][-1]["expired_on"] != "2026-12-29":
        raise RuntimeError(f"Expected UTC expired_on 2026-12-29, got {a_exp['expired'][-1]}")
    h_multi = render_all_in_memory(PAGES_DATA, s_timed, parse_iso_utc("2026-12-29T12:00:00Z"))
    if "2 active codes" not in h_multi["codes"] or "Verification due" not in h_multi["codes"]:
        raise RuntimeError("Multi-code pluralization or review_by warning missing")
    if "LEGACY" not in h_multi["codes"]:
        raise RuntimeError("Historical expired code missing in multi-code replay")

    print(
        f"SELF-TEST PASS: {st['tool_count']} tools, {st['active_pass_count']} passes, "
        f"{st['codes']['active_count']} active code, dual-clock UTC, review_by, for_sale & 3-state scans verified."
    )


def build_all(as_of_dt: datetime) -> None:
    rendered = render_all_in_memory(PAGES_DATA, CODES_DATA, as_of_dt)
    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_dir = ROOT / "decorate-a-cake" / slug if slug else ROOT / "decorate-a-cake"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(rendered[slug], encoding="utf-8", newline="\n")
    print(f"BUILT {len(PAGES_DATA['pages'])} pages under /decorate-a-cake/ (as_of={as_of_dt.date().isoformat()})")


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
