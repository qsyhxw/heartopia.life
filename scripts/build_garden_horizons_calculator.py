"""Build the Garden Horizons Calculator GAME_HUB section on Heartopia.Life (stdlib-only)."""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
DATA_PATH = ROOT / "data/garden-horizons-calculator-pages.json"
DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))

# Explicit allowlist extraction from reviewed regular reference page (00 §0.2 #7).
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


def esc(value: object) -> str:
    return html_lib.escape(str(value), quote=True)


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


def compute_stats(data: dict) -> dict:
    plants = data["plants"]
    muts = data["mutations"]
    gear = data["gear"]
    shilling_plants = [p for p in plants if p["currency"] == "Shillings"]
    pearl_plants = [p for p in plants if p["currency"] == "Pearls"]
    top_shilling = max(shilling_plants, key=lambda p: p["lush_price"])
    top_pearl = max(pearl_plants, key=lambda p: p["lush_price"])
    top_mut = max(muts, key=lambda m: m["multiplier"])
    codes_recent = data["codes"]["recently_reported"]
    codes_expired = data["codes"]["expired"]
    return {
        "plant_count": len(plants),
        "shilling_count": len(shilling_plants),
        "pearl_count": len(pearl_plants),
        "tba_count": len(data.get("tba_plants", [])),
        "mut_count": len(muts),
        "gear_count": len(gear),
        "top_shilling_name": top_shilling["name"],
        "top_shilling_lush": f"${top_shilling['lush_price']:,}",
        "top_pearl_name": top_pearl["name"],
        "top_pearl_lush": f"{top_pearl['lush_price']:,} Pearls",
        "top_mut_name": top_mut["name"],
        "top_mut_mult": f"{top_mut['multiplier']:g}x",
        "recent_code_count": len(codes_recent),
        "expired_code_count": len(codes_expired),
    }


def fmt(text: str, st: dict) -> str:
    return str(text).format(**st)


def fmt_money(val: int, currency: str) -> str:
    if currency == "Pearls":
        return f"{val:,} Pearls"
    return f"${val:,}"


def render_header(active_slug: str) -> str:
    nav_links = []
    for item in DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == active_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    icon_html = img_tag("/assets/garden-horizons-calculator/promo/game-icon.webp", "", loading="eager", cls="gh-brand-icon")
    return (
        '<a class="gh-skip" href="#main">Skip to content</a>\n'
        '<header class="gh-header">\n'
        '  <div class="gh-header-inner">\n'
        f'    <a class="gh-brand" href="{esc(DATA["hub_url"])}">{icon_html}'
        f'<span class="gh-brand-text"><span class="gh-brand-title">{esc(DATA["brand_title"])}</span>'
        f'<span class="gh-brand-sub">{esc(DATA["subtitle"])}</span></span></a>\n'
        '    <button class="gh-nav-toggle" type="button" data-nav-toggle aria-expanded="false" aria-controls="gh-main-nav">Menu</button>\n'
        f'    <nav id="gh-main-nav" class="gh-nav" data-nav-menu aria-label="Garden Horizons navigation">{"".join(nav_links)}</nav>\n'
        '  </div>\n'
        '</header>'
    )


def render_footer(st: dict) -> str:
    col_tools = []
    col_guides = []
    for p in DATA["pages"]:
        if not p.get("footer"):
            continue
        label = {
            "": "Crop Value Calculator",
            "mutations": f"All {st['mut_count']} Mutations & Combos",
            "plants-tier-list": f"Plants Tier List ({st['plant_count']})",
            "codes": "Codes & Redeem Steps",
            "money-sprinkler-guide": "Money & Sprinkler Method",
            "watermelon-value-guide": "Watermelon Value Guide",
            "cabbage-sprinkler-guide": "Cabbage Sprinkler Guide",
        }.get(p["slug"], p["h1"])
        link = f'<a href="{esc(p["url"])}">{esc(label)}</a>'
        if p["slug"] in {"", "mutations", "plants-tier-list"}:
            col_tools.append(link)
        else:
            col_guides.append(link)

    col_tools.append('<a href="/garden-horizons-calculator/#compare-panel">Side-by-Side Crop Compare</a>')
    col_tools.append('<a href="/garden-horizons-calculator/#formula">Sell Price Formula</a>')
    col_guides.append('<a href="/garden-horizons-calculator/money-sprinkler-guide/#sprinklers">4-Tier Sprinkler Stacking</a>')
    col_guides.append('<a href="/garden-horizons-calculator/money-sprinkler-guide/#forgotten-isle">Forgotten Isle Tools</a>')

    updates_links = "".join(
        f'<a href="{esc(u["href"])}">{esc(fmt(u["title"], st))} ({esc(u["date"])})</a>'
        for u in DATA["latest_updates"]
    )
    official_links = "".join(
        f'<a href="{esc(o["url"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a>'
        for o in DATA["official_links"]
    )

    return (
        '<footer class="site-footer">\n'
        '  <div class="footer-grid">\n'
        '    <div class="footer-brand">\n'
        f'      <strong>{esc(DATA["brand_title"])} Calculator</strong>\n'
        f'      <p>Independent crop value calculator, {st["mut_count"]}-mutation reference, and {st["plant_count"]}-plant database hosted on Heartopia.Life.</p>\n'
        f'      <p>Unofficial fan resource. Not affiliated with {esc(DATA["developer"])} or Roblox Corporation.</p>\n'
        '    </div>\n'
        '    <div class="footer-col">\n'
        '      <h2>Tools &amp; Data</h2>\n'
        f'      {"".join(col_tools)}\n'
        '    </div>\n'
        '    <div class="footer-col">\n'
        '      <h2>Guides &amp; Codes</h2>\n'
        f'      {"".join(col_guides)}\n'
        '    </div>\n'
        '    <div class="footer-col">\n'
        '      <h2>Recent Updates</h2>\n'
        f'      {updates_links}\n'
        f'      <p class="footer-version">Data checked {esc(DATA["updated_short"])}</p>\n'
        '    </div>\n'
        '    <div class="footer-col">\n'
        '      <h2>Official Links</h2>\n'
        f'      {official_links}\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="footer-info">\n'
        '    <div class="footer-info-links">\n'
        '      <a href="/garden-horizons-calculator/about/">About</a>\n'
        '      <a href="/garden-horizons-calculator/contact/">Contact</a>\n'
        '      <a href="/privacy/#garden-horizons-calculator">Privacy</a>\n'
        '      <a href="/#more-games">More games</a>\n'
        '    </div>\n'
        f'    <span>Part of Heartopia.Life &middot; Updated {esc(DATA["updated_short"])}</span>\n'
        '  </div>\n'
        '</footer>'
    )


def render_related(current_slug: str, st: dict) -> str:
    items = [
        ("", "Crop Value Calculator", f"Calculate exact Shillings & Pearls across {st['plant_count']} crops and {st['mut_count']} mutations.", "/assets/garden-horizons-calculator/icons/watermelon.webp"),
        ("mutations", f"All {st['mut_count']} Mutations & Combos", "Weather triggers, Frostbit/Mossy/Muddy recipes, and stacking math.", "/assets/garden-horizons-calculator/icons/starvine.webp"),
        ("plants-tier-list", f"Plants Tier List & {st['plant_count']}-Crop Table", "S-D rankings with seed costs, base weights, Lush prices, and ROI.", "/assets/garden-horizons-calculator/icons/dawn-blossom.webp"),
        ("codes", "Garden Horizons Codes", "Recently listed codes, expired drops, and Settings gear steps.", "/assets/garden-horizons-calculator/icons/cherry.webp"),
        ("money-sprinkler-guide", "Money & Sprinkler Method", "Budget crop breakpoints, 4-tier sprinkler math, and Forgotten Isle.", "/assets/garden-horizons-calculator/icons/cabbage.webp"),
        ("watermelon-value-guide", "Watermelon Value & Sprinkler Profit", "Weight-squared profit tables and best mutations for $2M Mythic Watermelon seeds.", "/assets/garden-horizons-calculator/icons/watermelon.webp"),
        ("cabbage-sprinkler-guide", "Cabbage Sprinkler Farming Guide", "Positive +20% Lush ROI breakpoints and Cabbage vs Bamboo vs Watermelon math.", "/assets/garden-horizons-calculator/icons/cabbage.webp"),
    ]
    cards = []
    for slug, title, desc, icon in items:
        if slug == current_slug:
            continue
        href = DATA["hub_url"] if slug == "" else f'{DATA["hub_url"]}{slug}/'
        cards.append(
            f'<a class="gh-related-card" href="{esc(href)}">'
            f'{img_tag(icon, "", cls="gh-item-icon")}'
            f'<div><strong>{esc(title)}</strong><span>{esc(desc)}</span></div></a>'
        )
    return (
        '<section class="gh-section" aria-labelledby="related-heading">\n'
        '  <h2 id="related-heading">Related Garden Horizons Guides</h2>\n'
        f'  <div class="gh-related-grid">{"".join(cards)}</div>\n'
        '</section>'
    )


def render_faq(faqs: list[tuple[str, str]]) -> tuple[str, dict]:
    details_html = []
    entities = []
    for q, a in faqs:
        details_html.append(
            f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>'
        )
        entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    sec_html = (
        '<section id="faq" class="gh-section" aria-labelledby="faq-heading">\n'
        '  <h2 id="faq-heading">Frequently Asked Questions</h2>\n'
        f'  <div class="gh-faq-list">{"".join(details_html)}</div>\n'
        '</section>'
    )
    schema = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": entities}
    return sec_html, schema


def render_ad_slot(slot_id: str) -> str:
    return f'<div class="gh-ad-slot"><div id="{slot_id}"></div></div>'


def render_shell(
    page: dict,
    main_html: str,
    st: dict,
    *,
    og_image: str,
    schemas: list[dict],
    is_hub: bool = False,
) -> str:
    title = fmt(page["title"], st)
    desc = fmt(page["description"], st)
    canonical = SITE + page["url"]
    theme_v = asset_ver("/assets/garden-horizons-calculator/theme.css")
    app_v = asset_ver("/assets/garden-horizons-calculator/app.js")
    css_links = [
        f'<link rel="stylesheet" href="/assets/garden-horizons-calculator/theme.css?v={theme_v}">'
    ]
    if is_hub:
        hub_v = asset_ver("/assets/garden-horizons-calculator/hub.css")
        css_links.append(f'<link rel="stylesheet" href="/assets/garden-horizons-calculator/hub.css?v={hub_v}">')

    is_plain = bool(page.get("plain"))
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_cls = "garden-horizons-calculator-theme " + ("garden-horizons-calculator-hub" if is_hub else "garden-horizons-calculator-guide")

    ld_section = (
        "\n".join(f'  <script type="application/ld+json">{json_ld_dump(s)}</script>' for s in schemas) + "\n"
        if schemas
        else ""
    )
    ad_footer = "" if is_plain else f"\n{AD_UNITS}"

    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="UTF-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'  <title>{esc(title)}</title>\n'
        f'  <meta name="description" content="{esc(desc)}">\n'
        f'  <link rel="canonical" href="{esc(canonical)}">\n'
        '  <meta property="og:type" content="website">\n'
        f'  <meta property="og:title" content="{esc(title)}">\n'
        f'  <meta property="og:description" content="{esc(desc)}">\n'
        f'  <meta property="og:url" content="{esc(canonical)}">\n'
        f'  <meta property="og:image" content="{esc(SITE + og_image)}">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        '  <link rel="icon" type="image/x-icon" href="/favicon.ico">\n'
        '  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">\n'
        f'  {"".join(css_links)}\n'
        f'  {head_scripts}\n'
        f'{ld_section}'
        "</head>\n"
        f'<body class="{body_cls}" data-format="{esc(page["format"])}">\n'
        f'{render_header(page["slug"])}\n'
        f'<main id="main">\n{main_html}\n</main>\n'
        f'{render_footer(st)}\n'
        f'<script src="/assets/garden-horizons-calculator/app.js?v={app_v}" defer></script>{ad_footer}\n'
        "</body>\n"
        "</html>\n"
    )


def render_breadcrumb(page: dict, st: dict) -> tuple[str, dict]:
    h1_text = fmt(page["h1"], st)
    crumbs = [
        ("Garden Horizons Calculator", SITE + DATA["hub_url"]),
        (h1_text, SITE + page["url"]),
    ]
    html = (
        '<nav class="gh-crumb" aria-label="Breadcrumb">'
        f'<a href="{esc(DATA["hub_url"])}">Garden Horizons Calculator</a>'
        f'<span aria-hidden="true">/</span><span>{esc(h1_text)}</span></nav>'
    )
    schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx, "name": name, "item": url}
            for idx, (name, url) in enumerate(crumbs, start=1)
        ],
    }
    return html, schema


# ==================== PAGE 1: HUB + INTERACTIVE CALCULATOR ====================
def build_hub(page: dict, st: dict) -> str:
    hero_img = img_tag(
        "/assets/garden-horizons-calculator/promo/hero-crystal-garden.webp",
        "Garden Horizons Roblox official artwork showing a farmer discovering a glowing blue crystal plant",
        loading="eager",
    )
    calc_icon = img_tag(DATA["plants"][0]["icon"], "", loading="eager", cls="gh-calc-selected-icon")
    calc_icon = calc_icon.replace("<img ", '<img id="calc-crop-icon" ', 1)

    compact_plants = [
        {
            "id": p["id"],
            "name": p["name"],
            "rarity": p["rarity"],
            "harvest_type": p["harvest_type"],
            "currency": p["currency"],
            "buy_price": p["buy_price"],
            "base_price": p["base_price"],
            "base_weight": p["base_weight"],
            "source": p["source"],
            "icon": p["icon"],
        }
        for p in DATA["plants"]
    ]
    compact_muts = [
        {"id": m["id"], "name": m["name"], "multiplier": m["multiplier"], "trigger": m["trigger"]}
        for m in DATA["mutations"]
    ]
    calc_json = json_ld_dump({"plants": compact_plants, "mutations": compact_muts})

    entry_cards = []
    for c in DATA["hub_cards"]:
        entry_cards.append(
            f'<a class="gh-entry-card" href="{esc(fmt(c["href"], st))}">'
            f'{img_tag(c["icon"], "", cls="gh-entry-icon")}'
            f'<span class="gh-entry-body"><strong>{esc(fmt(c["title"], st))}</strong>'
            f'<span>{esc(fmt(c["desc"], st))}</span></span></a>'
        )

    # Dynamic top-5 Shilling + top-2 Pearl preview from single source of truth
    top_shillings = [p for p in DATA["plants"] if p["currency"] == "Shillings"][:4]
    top_pearls = [p for p in DATA["plants"] if p["currency"] == "Pearls"][:2]
    preview_rows = []
    for p in top_shillings + top_pearls:
        preview_rows.append(
            f'<div class="gh-preview-item"><div class="gh-preview-left">'
            f'{img_tag(p["icon"], "", cls="gh-item-icon")}'
            f'<div><strong><a href="/garden-horizons-calculator/?crop={esc(p["id"])}#workbench">{esc(p["name"])}</a></strong>'
            f' <span class="gh-badge gh-rarity-{esc(p["rarity"])}">{esc(p["rarity"])}</span>'
            f'<div style="font-size:0.8rem;color:var(--gh-muted)">Base {esc(fmt_money(p["base_price"], p["currency"]))} &middot; {p["base_weight"]} kg &middot; {esc(p["harvest_type"].title())}</div></div></div>'
            f'<div class="gh-preview-val">{esc(fmt_money(p["lush_price"], p["currency"]))} Lush</div></div>'
        )

    updates_html = "".join(
        f'<li><span class="gh-update-date">{esc(u["date"])}</span>'
        f'<a href="{esc(u["href"])}">{esc(fmt(u["title"], st))}</a></li>'
        for u in DATA["latest_updates"]
    )

    faqs = [
        (
            "How does the Garden Horizons sell price formula work?",
            "Every harvest payout multiplies Base Price by (Weight / Base Weight) squared, then multiplies by Ripening (1.0x-3.0x), Color Variant (1x None, 2x Silver, 5x Gold), and your stacked Mutation Multiplier. Multiple mutations stack additively using Sum(multipliers) + 1 - n, so Shocked (4.5x) plus Starstruck (6.5x) yields 10.0x.",
        ),
        (
            "Do Gold and Lush multiply or add together in Garden Horizons?",
            "Gold (5x) and Lush (3x) multiply together for a 15x combined variant multiplier, not 8x. Older calculators that add 5 + 3 understate Gold Lush payouts by nearly half.",
        ),
        (
            "Does ripeness advance while offline in Garden Horizons?",
            "No. Plants and fruit grow while you are offline, but the ripening timer from Unripe to Ripened (2.4x base growth time) and Ripened to Lush (7.2x base growth time) only ticks while you stay in-game.",
        ),
        (
            "Why does this calculator show a price range for the same weight?",
            "Garden Horizons displays fruit weight rounded to two decimal places, so a crop shown as 0.10 kg can actually weigh between 0.095 kg and 0.105 kg. Because weight is squared in the formula, this calculator displays both the exact midpoint and the +/-0.005 kg rounding range.",
        ),
        (
            "What is the highest mutation multiplier in Garden Horizons?",
            f"{st['top_mut_name']} is the highest single verified mutation at {st['top_mut_mult']} (triggered by the DJ Kine event), followed by Meteoric, Salad, and Banned at 10x each. Among regular weather cycles, Starstruck (6.5x) and Muddy (5x combo) lead.",
        ),
        (
            "Is Garden Horizons still playable and updated on Roblox?",
            f"Yes, Garden Horizons (Dawn Digital) remains publicly playable on Roblox as of {DATA['updated_long']}. Its last client update was {DATA['last_game_update']}, so core crop prices, mutation multipliers, and Forgotten Isle Pearl mechanics have remained stable.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    hero_band = (
        '<div class="gh-hero-band">\n'
        '  <div class="gh-hero-inner">\n'
        '    <div class="gh-hero-top">\n'
        '      <div class="gh-hero-copy">\n'
        '        <span class="gh-eyebrow">Unofficial Fan Tool &middot; Roblox</span>\n'
        f'        <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'        <p class="gh-status-line"><span>Roblox &middot; Free to Play</span><span>{st["plant_count"]} Plants ({st["shilling_count"]} Shillings + {st["pearl_count"]} Pearls)</span><span>{st["mut_count"]} Mutations</span><span>Updated {esc(DATA["updated_short"])}</span></p>\n'
        f'        <p class="gh-hero-desc">Price any harvest before you sell at the Stand or Forgotten Isle. Combines exact integer-scaled math, Gold &times; Lush multiplicative variants, additive mutation stacking, and +/-0.005 kg rounding bounds.</p>\n'
        '        <div class="gh-hero-actions">\n'
        '          <a class="gh-btn gh-btn-gold" href="#out-price">Jump to Estimate</a>\n'
        f'          <a class="gh-btn gh-btn-ghost" href="/garden-horizons-calculator/plants-tier-list/">All {st["plant_count"]} Plants</a>\n'
        '        </div>\n'
        '      </div>\n'
        f'      <div class="gh-hero-art">{hero_img}</div>\n'
        '    </div>\n'
        '  </div>\n'
        '</div>\n'
        '<section id="workbench" class="gh-workbench-wrap" aria-labelledby="workbench-heading">\n'
        '  <div class="gh-calc-shell">\n'
        '    <div class="gh-calc-header">\n'
        '      <div class="gh-calc-header-left">\n'
        f'        {calc_icon}\n'
        '        <div>\n'
        '          <h2 id="workbench-heading" class="gh-calc-title">Interactive Crop Value &amp; ROI Workbench</h2>\n'
        '          <p id="calc-crop-meta" class="gh-calc-sub">Select a crop, weight, stage, variant, and mutations below.</p>\n'
        '        </div>\n'
        '      </div>\n'
        '        <div class="gh-calc-tabs" role="tablist" aria-label="Calculator mode">\n'
        '          <button id="tab-single" class="gh-tab-btn" type="button" role="tab" aria-selected="true" aria-controls="single-panel">Single Crop</button>\n'
        '          <button id="tab-compare" class="gh-tab-btn" type="button" role="tab" aria-selected="false" aria-controls="compare-panel">Side-by-Side Compare</button>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div id="single-panel" class="gh-calc-body" role="tabpanel" aria-labelledby="tab-single">\n'
        '        <div class="gh-calc-controls">\n'
        '          <div class="gh-calc-row">\n'
        '            <div class="gh-field"><label for="calc-search">Search Plant</label><input id="calc-search" type="search" placeholder="Carrot, Watermelon, Dawn..."></div>\n'
        '            <div class="gh-field"><label for="calc-rarity">Rarity</label><select id="calc-rarity"><option value="all">All Rarities</option><option value="common">Common</option><option value="uncommon">Uncommon</option><option value="rare">Rare</option><option value="epic">Epic</option><option value="legendary">Legendary</option><option value="mythic">Mythic</option></select></div>\n'
        '            <div class="gh-field"><label for="calc-harvest">Harvest</label><select id="calc-harvest"><option value="all">Single &amp; Multi</option><option value="single">Single Harvest</option><option value="multi">Multi Harvest</option></select></div>\n'
        '            <div class="gh-field"><label for="calc-currency">Economy</label><select id="calc-currency"><option value="all">Shillings &amp; Pearls</option><option value="Shillings">Mainland (Shillings)</option><option value="Pearls">Forgotten Isle (Pearls)</option></select></div>\n'
        '          </div>\n'
        '          <div class="gh-calc-row">\n'
        f'            <div class="gh-field"><label for="calc-crop">Plant (<span id="calc-crop-count">{st["plant_count"]} crops</span>)</label><select id="calc-crop"></select></div>\n'
        '            <div class="gh-field"><label for="calc-weight">Harvest Weight (kg)</label><input id="calc-weight" type="number" step="0.001" min="0.001" max="5000" value="1.1"></div>\n'
        '            <div class="gh-field"><label for="calc-qty">Quantity</label><input id="calc-qty" type="number" step="1" min="1" max="9999" value="1"></div>\n'
        '          </div>\n'
        '          <div class="gh-mut-actions">\n'
        '            <span style="font-size:0.82rem;font-weight:700;color:var(--gh-deep)">WEIGHT PRESETS</span>\n'
        '            <div class="gh-pill-group">\n'
        '              <button class="gh-mini-btn" type="button" data-wt-mult="1">Avg (1x)</button>\n'
        '              <button class="gh-mini-btn" type="button" data-wt-mult="1.5">1.5x Weight</button>\n'
        '              <button class="gh-mini-btn" type="button" data-wt-mult="2">2x (4x Value)</button>\n'
        '              <button class="gh-mini-btn" type="button" data-wt-mult="3">3x Giant (9x)</button>\n'
        '            </div>\n'
        '          </div>\n'
        '          <div class="gh-calc-row">\n'
        '            <div class="gh-field">\n'
        '              <label>Ripening Stage (<span id="calc-ripen-val">3.00x (Lush)</span>)</label>\n'
        '              <div class="gh-pill-group">\n'
        '                <button class="gh-pill" type="button" data-stage="Unripe" data-stage-mult="1.0" aria-pressed="false">Unripe 1.0x</button>\n'
        '                <button class="gh-pill" type="button" data-stage="Ripened" data-stage-mult="2.0" aria-pressed="false">Ripened 2.0x</button>\n'
        '                <button class="gh-pill" type="button" data-stage="Lush" data-stage-mult="3.0" aria-pressed="true">Lush 3.0x</button>\n'
        '              </div>\n'
        '              <input id="calc-ripen-slider" type="range" min="1.0" max="3.0" step="0.05" value="3.0" aria-label="Exact ripening multiplier">\n'
        '            </div>\n'
        '            <div class="gh-field">\n'
        '              <label>Color Variant (Multiplicative)</label>\n'
        '              <div class="gh-pill-group">\n'
        '                <button class="gh-pill" type="button" data-color-mult="1" aria-pressed="true">None (1x)</button>\n'
        '                <button class="gh-pill" type="button" data-color-mult="2" aria-pressed="false">Silver (2x)</button>\n'
        '                <button class="gh-pill" type="button" data-color-mult="5" aria-pressed="false">Gold (5x)</button>\n'
        '              </div>\n'
        '            </div>\n'
        '          </div>\n'
        '          <div>\n'
        '            <div class="gh-mut-actions">\n'
        f'              <span style="font-size:0.82rem;font-weight:700;color:var(--gh-deep)">MUTATIONS ({st["mut_count"]} VERIFIED &middot; ADDITIVE STACKING)</span>\n'
        '              <div class="gh-pill-group">\n'
        '                <button class="gh-mini-btn" type="button" data-mut-preset="starstruck,shocked">Starstruck + Shocked</button>\n'
        '                <button class="gh-mini-btn" type="button" data-mut-preset="party,meteoric">Party + Meteoric</button>\n'
        '                <button id="btn-mut-clear" class="gh-mini-btn" type="button">Clear</button>\n'
        '              </div>\n'
        '            </div>\n'
        '            <div id="calc-mut-grid" class="gh-mut-grid" aria-label="Mutation toggles"></div>\n'
        '          </div>\n'
        '        </div>\n'
        '        <div class="gh-calc-output gh-calc-preview" aria-live="polite">\n'
        '          <div class="gh-result-hero">\n'
        '            <p class="gh-result-label">Estimated Sell Value</p>\n'
        '            <p id="out-price" class="gh-result-price">$810,000</p>\n'
        '            <p id="out-range" class="gh-result-range">Weight rounding range calculated live.</p>\n'
        '          </div>\n'
        '          <div class="gh-stat-grid">\n'
        '            <div class="gh-stat-box"><span>Total Multiplier</span><strong id="out-mult">3.00x</strong></div>\n'
        '            <div class="gh-stat-box"><span>Mutation Stack</span><strong id="out-mut">1.00x (0 active)</strong></div>\n'
        '            <div class="gh-stat-box"><span>Net Profit vs Seed</span><strong id="out-profit">-</strong></div>\n'
        '            <div class="gh-stat-box"><span>Return on Seed (ROI)</span><strong id="out-roi">-</strong></div>\n'
        '          </div>\n'
        '          <div id="out-formula" class="gh-formula-note">Formula updates live as you adjust weight, stage, variant, or mutations.</div>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div id="compare-panel" class="gh-compare-grid" role="tabpanel" aria-labelledby="tab-compare" hidden>\n'
        '        <div class="gh-compare-col">\n'
        '          <div class="gh-field"><label for="cmp-crop-a">Crop A</label><select id="cmp-crop-a"></select></div>\n'
        '          <p id="cmp-out-a" style="margin:0;font-weight:700;color:var(--gh-deep)"></p>\n'
        '        </div>\n'
        '        <div class="gh-compare-col">\n'
        '          <div class="gh-field"><label for="cmp-crop-b">Crop B</label><select id="cmp-crop-b"></select></div>\n'
        '          <p id="cmp-out-b" style="margin:0;font-weight:700;color:var(--gh-deep)"></p>\n'
        '        </div>\n'
        '        <div class="gh-field" style="grid-column:1 / -1;max-width:220px"><label for="cmp-qty">Harvest Count</label><input id="cmp-qty" type="number" min="1" max="9999" value="1"></div>\n'
        '        <div id="cmp-verdict" class="gh-compare-verdict">Pick two crops to compare payouts under your active stage, variant, and mutation stack.</div>\n'
        '      </div>\n'
        '    </div>\n'
        f'    <script id="gh-calc-data" type="application/json">{calc_json}</script>\n'
        '  </div>\n'
        '</section>'
    )

    hub_body = (
        '<div class="gh-hub-main">\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section aria-labelledby="hub-tools-heading">\n'
        '    <h2 id="hub-tools-heading" style="font-family:\'GH Display\',system-ui,sans-serif;color:var(--gh-deep);margin:0 0 12px">Garden Horizons Tools &amp; Guides</h2>\n'
        f'    <div class="gh-entry-grid" data-hub-entries>{"".join(entry_cards)}</div>\n'
        '  </section>\n'
        '  <div class="gh-hub-split">\n'
        '    <section class="gh-section" style="margin-bottom:0" aria-labelledby="top-crops-heading">\n'
        '      <h2 id="top-crops-heading">Highest Lush Value Crops Preview</h2>\n'
        f'      <p>Top base-weight Lush (3x) payouts across Shillings and Forgotten Isle Pearls. Click any crop to load it into the workbench, or open the <a href="/garden-horizons-calculator/plants-tier-list/">full {st["plant_count"]}-plant database</a>.</p>\n'
        f'      <div class="gh-preview-list">{"".join(preview_rows)}</div>\n'
        '    </section>\n'
        '    <section class="gh-section" style="margin-bottom:0" aria-labelledby="updates-heading">\n'
        '      <h2 id="updates-heading">Latest Section Updates</h2>\n'
        f'      <ul class="gh-update-list">{updates_html}</ul>\n'
        '      <h3>Game Status Snapshot</h3>\n'
        f'      <p><strong>Developer:</strong> {esc(DATA["developer"])} (Roblox)<br>'
        f'      <strong>Public launch:</strong> {esc(DATA["release_date"])}<br>'
        f'      <strong>Latest client update:</strong> {esc(DATA["last_game_update"])}</p>\n'
        f'      <p><a class="gh-btn gh-btn-ghost" href="{esc(DATA["official_links"][0]["url"])}" rel="noopener noreferrer" target="_blank">Open Official Roblox Page</a></p>\n'
        '    </section>\n'
        '  </div>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="formula" class="gh-section" aria-labelledby="formula-heading">\n'
        '    <h2 id="formula-heading">How the Garden Horizons Sell Price Formula Works</h2>\n'
        '    <div class="gh-answer-box"><strong>Exact Formula:</strong> Final Price = floor(Base Price &times; (Weight / Base Weight)&sup2; &times; Ripening &times; Color Variant &times; Mutation Stack)</div>\n'
        '    <div class="gh-card-grid">\n'
        '      <div class="gh-card"><h3>1. Weight Squared</h3><p>Doubling a fruit\'s average weight quadruples its sell price (2&sup2; = 4x). Stack Basic, Turbo, and Super Sprinklers before planting single-harvest crops to push giant rolls.</p></div>\n'
        '      <div class="gh-card"><h3>2. Ripening &times; Variant</h3><p>Lush (3x) multiplies with Silver (2x) for 6x or Gold (5x) for 15x. Always hold a Gold crop until Lush while staying online, since ripeness pauses offline.</p></div>\n'
        '      <div class="gh-card"><h3>3. Additive Mutations</h3><p>Stacked mutations follow Sum(multipliers) + 1 - n. Combining Starstruck (6.5x) and Shocked (4.5x) produces 10.0x, which then multiplies with your Gold Lush factor.</p></div>\n'
        '    </div>\n'
        '    <p>See every weather trigger and combo recipe on the <a href="/garden-horizons-calculator/mutations/">Mutations List</a>, or follow budget breakpoints in the <a href="/garden-horizons-calculator/money-sprinkler-guide/">Money &amp; Sprinkler Guide</a>.</p>\n'
        '  </section>\n'
        ""
        f'  {faq_html}\n'
        '</div>'
    )

    schemas = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Garden Horizons Calculator",
            "url": SITE + page["url"],
            "applicationCategory": "GameApplication",
            "operatingSystem": "Web",
            "description": fmt(page["description"], st),
        },
        faq_schema,
    ]
    return render_shell(
        page,
        hero_band + "\n" + hub_body,
        st,
        og_image="/assets/garden-horizons-calculator/promo/hero-crystal-garden.webp",
        schemas=schemas,
        is_hub=True,
    )


# ==================== PAGE 2: MUTATIONS DATABASE (F4) ====================
def build_mutations(page: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, st)
    rows = []
    for idx, m in enumerate(DATA["mutations"], start=1):
        lush_mult = m["multiplier"] * 3.0
        gold_lush = m["multiplier"] * 15.0
        rows.append(
            f'<tr id="mut-{esc(m["id"])}" data-slug="{esc(m["id"])}" data-order="{idx}" '
            f'data-name="{esc(m["name"])}" data-val="{m["multiplier"]}" '
            f'data-category="{esc(m["category"])}" data-rarity="{esc(m["rarity"])}">'
            f'<td><strong>{esc(m["name"])}</strong></td>'
            f'<td><strong>{m["multiplier"]:g}x</strong></td>'
            f'<td><span class="gh-badge gh-rarity-{esc(m["rarity"])}">{esc(m["rarity"].replace("-", " "))}</span></td>'
            f'<td>{esc(m["category"].title())}</td>'
            f'<td>{esc(m["trigger"])}</td>'
            f'<td>{lush_mult:g}x / {gold_lush:g}x</td>'
            f'<td><a href="/garden-horizons-calculator/?mut={esc(m["id"])}#workbench">Test</a></td>'
            "</tr>"
        )

    combo_cards = "".join(
        f'<div class="gh-card"><h3>{esc(c["result"])} ({esc(c["multiplier"])})</h3>'
        f'<p><strong>Recipe:</strong> {esc(c["ingredients"])}</p>'
        f'<p style="margin-top:6px">{esc(c["notes"])}</p></div>'
        for c in DATA["combos"]
    )

    unv_note = ""
    if DATA.get("unverified_mutations"):
        names = ", ".join(m["name"] for m in DATA["unverified_mutations"])
        unv_note = f"<p><strong>Excluded unverified entry:</strong> {esc(names)} (Black Hole trigger) lacks a confirmed multiplier across sources and is kept out of numeric calculations until verified.</p>"

    weather_img = img_tag(
        "/assets/garden-horizons-calculator/frames/weather-mutation-garden.webp",
        "Overcast weather over a Garden Horizons Roblox farm plot where crops gain weather mutations",
        loading="lazy",
    )

    faqs = [
        (
            "How do multiple mutations stack in Garden Horizons?",
            "Mutations stack additively with the formula Sum(multipliers) + 1 - n. For example, Meteoric (10x) plus Foggy (1.25x) equals 10 + 1.25 + 1 - 2 = 10.25x.",
        ),
        (
            "What are the three craftable combo mutations?",
            "Frostbit (3.5x) combines Soaked + Snowy, Mossy (3.5x) combines Foggy + Chilled, and Muddy (5x) combines Flooded + Sandy.",
        ),
        (
            "Which weather mutation gives the highest regular multiplier?",
            "Outside admin events like DJ Kine (Party 11.5x) or Beam Clash (Salad/Banned 10x), Meteor Shower grants Meteoric (10x), followed by Starfall (Starstruck 6.5x) and Thunderstorm (Shocked 4.5x).",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    main_html = (
        '<div class="gh-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="gh-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="gh-byline">Heartopia.Life &middot; Updated {esc(DATA["updated_long"])} &middot; {st["mut_count"]} Verified Multipliers</p>\n'
        f'    <p class="gh-lead">All {st["mut_count"]} verified Garden Horizons mutations ranked from <strong>{st["top_mut_name"]} ({st["top_mut_mult"]})</strong> down to 1.25x Foggy and Soaked, with weather triggers, combo recipes, and exact additive stacking math. Use <strong>Test</strong> on any row to open it directly in the <a href="/garden-horizons-calculator/#workbench">Crop Calculator</a>.</p>\n'
        '  </div>\n'
        '  <nav class="gh-toc" aria-label="Page sections">'
        '    <a href="#mutation-table">All 22 Mutations Table</a>'
        '    <a href="#combos">3 Combo Recipes</a>'
        '    <a href="#stacking-math">Stacking Formula &amp; Examples</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="mutation-table" class="gh-section" data-filter-table="mutations">\n'
        f'    <h2>All {st["mut_count"]} Verified Garden Horizons Mutations</h2>\n'
        '    <div class="gh-filters">\n'
        '      <div class="gh-field"><label for="mut-search">Search Mutation or Trigger</label><input id="mut-search" type="search" data-table-search placeholder="Starstruck, Rain, Combo..."></div>\n'
        '      <div class="gh-field"><label for="mut-cat">Category</label><select id="mut-cat" data-table-filter="category"><option value="all">All Categories</option><option value="weather">Weather</option><option value="combo">Combo</option><option value="special">Special / Event</option></select></div>\n'
        '      <div class="gh-field"><label for="mut-rarity">Rarity</label><select id="mut-rarity" data-table-filter="rarity"><option value="all">All Rarities</option><option value="common">Common</option><option value="uncommon">Uncommon</option><option value="rare">Rare</option><option value="very-rare">Very Rare</option><option value="extreme">Extreme</option></select></div>\n'
        '      <div class="gh-field"><label for="mut-sort">Sort By</label><select id="mut-sort" data-table-sort><option value="val-desc">Multiplier: High to Low</option><option value="val-asc">Multiplier: Low to High</option><option value="name-asc">Name: A to Z</option></select></div>\n'
        '    </div>\n'
        '    <div class="gh-count-bar"><span data-table-count aria-live="polite"></span><button class="gh-mini-btn" type="button" data-table-reset>Reset Filters</button></div>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Mutation</th><th>Multiplier</th><th>Rarity</th><th>Type</th><th>Weather / Event Trigger</th><th>With Lush / Gold Lush</th><th>Calculator</th></tr></thead>\n'
        f'        <tbody>{"".join(rows)}<tr data-empty-row hidden><td colspan="7">No mutations match your current filters. Click Reset Filters to view all {st["mut_count"]} entries.</td></tr></tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    {unv_note}\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="combos" class="gh-section">\n'
        '    <h2>3 Natural Weather Combo Mutations</h2>\n'
        '    <p>Keep high-value crops planted across overlapping weather windows to upgrade low-tier rolls into combo mutations before harvesting:</p>\n'
        f'    <div class="gh-card-grid">{combo_cards}</div>\n'
        f'    <figure class="gh-figure">{weather_img}<figcaption>Active weather cycles apply mutations directly to planted beds; holding Soaked or Flooded crops into Snow or Sandstorm unlocks Frostbit and Muddy.</figcaption></figure>\n'
        '  </section>\n'
        '  <section id="stacking-math" class="gh-section">\n'
        '    <h2>Additive Stacking Formula &amp; Worked Examples</h2>\n'
        '    <div class="gh-answer-box"><strong>Stacking Rule:</strong> Mutation Total = Sum(all selected multipliers) + 1 - n, where n is the number of active mutations. Ripening (up to 3x Lush) and Color Variant (2x Silver or 5x Gold) multiply outside that sum.</div>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Mutation Combo</th><th>Additive Formula</th><th>Mutation Total</th><th>With Lush (3x)</th><th>With Gold Lush (15x)</th><th>Try Live</th></tr></thead>\n'
        '        <tbody>\n'
        '          <tr><td>Shocked (4.5x) + Starstruck (6.5x)</td><td>4.5 + 6.5 + 1 - 2</td><td><strong>10.0x</strong></td><td>30.0x</td><td>150.0x</td><td><a href="/garden-horizons-calculator/?mut=shocked,starstruck#workbench">Load</a></td></tr>\n'
        '          <tr><td>Meteoric (10x) + Foggy (1.25x)</td><td>10 + 1.25 + 1 - 2</td><td><strong>10.25x</strong></td><td>30.75x</td><td>153.75x</td><td><a href="/garden-horizons-calculator/?mut=meteoric,foggy#workbench">Load</a></td></tr>\n'
        '          <tr><td>Party (11.5x) + Meteoric (10x)</td><td>11.5 + 10 + 1 - 2</td><td><strong>20.5x</strong></td><td>61.5x</td><td>307.5x</td><td><a href="/garden-horizons-calculator/?mut=party,meteoric#workbench">Load</a></td></tr>\n'
        '          <tr><td>Muddy (5x) + Shocked (4.5x) + Starstruck (6.5x)</td><td>5 + 4.5 + 6.5 + 1 - 3</td><td><strong>14.0x</strong></td><td>42.0x</td><td>210.0x</td><td><a href="/garden-horizons-calculator/?mut=muddy,shocked,starstruck#workbench">Load</a></td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        ""
        f'  {faq_html}\n'
        f'  {render_related("mutations", st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        st,
        og_image="/assets/garden-horizons-calculator/frames/weather-mutation-garden.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== PAGE 3: PLANTS TIER LIST + 67-CROP DATABASE (F3 + F4) ====================
def build_plants_tier(page: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, st)
    by_tier = {"S": [], "A": [], "B": [], "C": [], "D": []}
    for p in DATA["plants"]:
        by_tier.setdefault(p["tier"], []).append(p)

    tier_rows = []
    for tkey in ("S", "A", "B", "C", "D"):
        chips = "".join(
            f'<a class="gh-tier-chip" href="#crop-{esc(p["id"])}">'
            f'{img_tag(p["icon"], "", cls="gh-item-icon")}<span>{esc(p["name"])}</span></a>'
            for p in by_tier[tkey]
        )
        tier_rows.append(
            f'<div class="gh-tier-row"><div class="gh-tier-label gh-tier-{tkey.lower()}">{tkey}</div>'
            f'<div class="gh-tier-items">{chips}</div></div>'
        )

    db_rows = []
    entity_pages = {"watermelon": "/garden-horizons-calculator/watermelon-value-guide/", "cabbage": "/garden-horizons-calculator/cabbage-sprinkler-guide/"}
    for idx, p in enumerate(DATA["plants"], start=1):
        seed_str = f"${p['buy_price']:,}" if p["buy_price"] > 0 else p["source"]
        roi_str = f"{p['roi_pct']:+.1f}%" if p["roi_pct"] is not None else "0 seed cost"
        name_cell = (
            f'<a href="{entity_pages[p["id"]]}"><strong>{esc(p["name"])}</strong></a>'
            if p["id"] in entity_pages
            else f'<span>{esc(p["name"])}</span>'
        )
        db_rows.append(
            f'<tr id="crop-{esc(p["id"])}" data-slug="{esc(p["id"])}" data-order="{idx}" '
            f'data-name="{esc(p["name"])}" data-val="{p["lush_price"]}" data-cost="{p["buy_price"]}" '
            f'data-rarity="{esc(p["rarity"])}" data-harvest="{esc(p["harvest_type"])}" '
            f'data-currency="{esc(p["currency"])}" data-tier="{esc(p["tier"])}">'
            f'<td><span class="gh-item-cell">{img_tag(p["icon"], "", cls="gh-item-icon")}{name_cell}</span></td>'
            f'<td><strong>{esc(p["tier"])}</strong></td>'
            f'<td><span class="gh-badge gh-rarity-{esc(p["rarity"])}">{esc(p["rarity"])}</span></td>'
            f'<td>{esc(p["harvest_type"].title())}</td>'
            f'<td>{esc(seed_str)}</td>'
            f'<td>{esc(fmt_money(p["base_price"], p["currency"]))}</td>'
            f'<td><strong>{esc(fmt_money(p["lush_price"], p["currency"]))}</strong></td>'
            f'<td>{p["base_weight"]} kg</td>'
            f'<td>{esc(roi_str)}</td>'
            f'<td><a href="/garden-horizons-calculator/?crop={esc(p["id"])}#workbench">Calc</a></td>'
            "</tr>"
        )

    orchard_img = img_tag(
        "/assets/garden-horizons-calculator/frames/multi-harvest-orchard.webp",
        "Mature multi-harvest orchard plot in Garden Horizons with fruit-bearing trees",
        loading="lazy",
    )

    tba_html = ""
    if DATA.get("tba_plants"):
        items = ", ".join(x["name"] for x in DATA["tba_plants"])
        tba_html = f"<p><strong>Unverified TBA entry excluded from numeric sorting:</strong> {esc(items)} (base value and weight are still unconfirmed).</p>"

    faqs = [
        (
            "Which Garden Horizons plant has the highest Lush base sell price?",
            f"On the Shillings mainland, {st['top_shilling_name']} leads at {st['top_shilling_lush']} per Lush harvest at average weight. On The Forgotten Isle, Lunar Plant (660 Pearls Lush) and Isle Relic Tree (510 Pearls Lush, multi-harvest) anchor Pearl farming.",
        ),
        (
            "Why are Carrot, Onion, and Beetroot ranked lower than Mythics despite high ROI?",
            "Early single-harvest crops deliver the fastest percentage return (Carrot 350% ROI, Onion 230%, Beetroot 140%) when your capital is under $5,000, but their raw Shilling profit per plot caps out quickly compared to Sprinkler-boosted Cabbage, Bamboo, Watermelon, and endgame multi-harvest trees.",
        ),
        (
            "How do I calculate custom weights for any plant in this list?",
            "Click Calc on any row in the database table below to open the Garden Horizons Calculator with that plant preloaded, then enter your exact in-game weight in kg and toggle active mutations.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    main_html = (
        '<div class="gh-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="gh-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="gh-byline">Heartopia.Life &middot; Updated {esc(DATA["updated_long"])} &middot; Community-Reported Rankings &middot; Ranked for Lush Profit &amp; Scaling</p>\n'
        f'    <p class="gh-lead">Click any plant chip in the S-D grid to jump directly to its full row in the sortable {st["plant_count"]}-crop table, or hit <strong>Calc</strong> to price custom weights and mutations in the <a href="/garden-horizons-calculator/#workbench">Crop Calculator</a>.</p>\n'
        '  </div>\n'
        f'  <div class="tier-grid" aria-label="Garden Horizons plant tier list">{"".join(tier_rows)}</div>\n'
        '  <nav class="gh-toc" aria-label="Page sections">'
        '    <a href="#goal-picks">Best Picks by Goal</a>'
        f'    <a href="#plant-database">All {st["plant_count"]} Plants Table</a>'
        '    <a href="#tier-notes">Tier Breakdown</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="goal-picks" class="gh-section">\n'
        '    <h2>Best Plants by Farming Goal</h2>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Goal</th><th>Best Picks</th><th>Why They Win</th><th>Trade-Off</th></tr></thead>\n'
        '        <tbody>\n'
        '          <tr><td>Fast Early Capital (&lt;$5K)</td><td>Carrot, Onion, Beetroot</td><td>Highest single-harvest ROI (140%-350%) and quick Lush cycles.</td><td>Must replant every harvest; low raw ceiling late-game.</td></tr>\n'
        '          <tr><td>Sprinkler Single-Harvest Flips</td><td>Cabbage, Bamboo, Watermelon</td><td>Massive base values ($60k-$250k) scale 4x-9x with weight squared.</td><td>High seed prices ($150k-$2M); protect with Favoriting Tool.</td></tr>\n'
        '          <tr><td>Passive Multi-Harvest Income</td><td>Cherry, Mango, Pineapple, Dawn Blossom</td><td>Regrow multiple fruits per tree without rebuying seeds.</td><td>High upfront cost or Seed Pack RNG to unlock.</td></tr>\n'
        '          <tr><td>Forgotten Isle Pearl Farming</td><td>Isle Relic Tree, Lunar Plant, Geode Bloom</td><td>Top Pearl payouts (270-660 Pearls Lush) with zero Shilling cost.</td><td>Requires Scimitar, GoldScimitar, or Pickaxe upgrades from Capt\' Roger.</td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="plant-database" class="gh-section" data-filter-table="plants">\n'
        f'    <h2>All {st["plant_count"]} Plants Database (Shillings &amp; Pearls)</h2>\n'
        '    <div class="gh-filters">\n'
        '      <div class="gh-field"><label for="pl-search">Search Plant or Source</label><input id="pl-search" type="search" data-table-search placeholder="Dawn Blossom, Cabbage, Isle..."></div>\n'
        '      <div class="gh-field"><label for="pl-rarity">Rarity</label><select id="pl-rarity" data-table-filter="rarity"><option value="all">All Rarities</option><option value="mythic">Mythic</option><option value="legendary">Legendary</option><option value="epic">Epic</option><option value="rare">Rare</option><option value="uncommon">Uncommon</option><option value="common">Common</option></select></div>\n'
        '      <div class="gh-field"><label for="pl-harvest">Harvest Type</label><select id="pl-harvest" data-table-filter="harvest"><option value="all">Single &amp; Multi</option><option value="single">Single Harvest</option><option value="multi">Multi Harvest</option></select></div>\n'
        '      <div class="gh-field"><label for="pl-cur">Economy</label><select id="pl-cur" data-table-filter="currency"><option value="all">Shillings &amp; Pearls</option><option value="Shillings">Shillings</option><option value="Pearls">Pearls</option></select></div>\n'
        '      <div class="gh-field"><label for="pl-sort">Sort By</label><select id="pl-sort" data-table-sort><option value="val-desc">Lush Price: High to Low</option><option value="val-asc">Lush Price: Low to High</option><option value="cost-desc">Seed Cost: High to Low</option><option value="name-asc">Name: A to Z</option></select></div>\n'
        '    </div>\n'
        '    <div class="gh-count-bar"><span data-table-count aria-live="polite"></span><button class="gh-mini-btn" type="button" data-table-reset>Reset Filters</button></div>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Plant</th><th>Tier</th><th>Rarity</th><th>Harvest</th><th>Seed / Source</th><th>Base (1x)</th><th>Lush (3x)</th><th>Avg Wt</th><th>Lush ROI</th><th>Tool</th></tr></thead>\n'
        f'        <tbody>{"".join(db_rows)}<tr data-empty-row hidden><td colspan="10">No plants match your current filter selection.</td></tr></tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    {tba_html}\n'
        '  </section>\n'
        '  <section id="tier-notes" class="gh-section">\n'
        '    <h2>Why Top Tiers Separate Single and Multi-Harvest Crops</h2>\n'
        '    <p><strong>S-Tier</strong> combines the highest single-harvest payout ceilings (Watermelon $750k Lush, Bamboo $210k Lush, Cabbage $180k Lush) with top multi-harvest trees (Pineapple, Stellar Blossom, Bluelight Orchid, Dawn Blossom, Octobranch, Cherry) and the Mythic Isle Relic Tree.</p>\n'
        '    <p><strong>A-Tier &amp; B-Tier</strong> hold your core progression workhorses: Beetroot (0.09 kg base weight) and Wheat (0.03 kg base weight) bridge mid-game capital, while Apple, Rose, Banana, Plum, and Potato sustain passive income once you transition off constant replanting.</p>\n'
        f'    <figure class="gh-figure">{orchard_img}<figcaption>Multi-harvest orchards remove recurring seed costs and let weather mutations accumulate across multiple fruit slots per tree.</figcaption></figure>\n'
        '  </section>\n'
        ""
        f'  {faq_html}\n'
        f'  {render_related("plants-tier-list", st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        st,
        og_image="/assets/garden-horizons-calculator/frames/multi-harvest-orchard.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== PAGE 4: CODES (F1) ====================
def build_codes(page: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, st)
    recent_rows = []
    for c in DATA["codes"]["recently_reported"]:
        badge_cls = "gh-status-warn"
        recent_rows.append(
            f'<tr><td><code>{esc(c["code"])}</code></td>'
            f'<td>{esc(c["reward"])}</td>'
            f'<td><span class="gh-badge {badge_cls}">{esc(c["status"])}</span></td>'
            f'<td>{esc(c["added"])}</td>'
            f'<td><button class="gh-copy-btn" type="button" data-copy-code="{esc(c["code"])}">Copy</button></td></tr>'
        )

    expired_rows = []
    for c in DATA["codes"]["expired"]:
        expired_rows.append(
            f'<tr><td><code>{esc(c["code"])}</code></td>'
            f'<td>{esc(c["reward"])}</td>'
            f'<td>{esc(c["added"])}</td>'
            f'<td>{esc(c["note"])}</td></tr>'
        )

    codes_ui_img = img_tag(
        "/assets/garden-horizons-calculator/frames/settings-codes-input.webp",
        "Garden Horizons Settings menu displaying the Codes text box beneath Low Detail Mode and the orange submit arrow",
        loading="lazy",
    )
    gear_btn_img = img_tag(
        "/assets/garden-horizons-calculator/frames/molly-gear-shop.webp",
        "Garden Horizons gameplay HUD showing the Settings gear icon in the top-left corner alongside Seeds, Your Garden, and Sell buttons",
        loading="lazy",
    )

    faqs = [
        (
            "Where is the Codes button in Garden Horizons?",
            "There is no standalone Twitter or bird button on the main HUD. Click the Settings gear icon in the top-left corner, scroll down past Low Detail Mode, paste your code into the Codes box, and click the orange arrow button.",
        ),
        (
            "Why did a Garden Horizons code say invalid or fail to redeem?",
            "Three causes cover almost every failure: you have not finished the opening tutorial yet, the code has expired after an older milestone, or it is a group-locked code such as DAWN or DAWNFRUIT that required joining the Dawn Digital Roblox group.",
        ),
        (
            "Have new Garden Horizons codes been released recently?",
            f"Dawn Digital's latest client update on Roblox was {DATA['last_game_update']}, so no new holiday or patch codes have been confirmed since then. Test WEAREBACK first, and check the official Dawn Digital group page whenever a new patch drops.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    main_html = (
        '<div class="gh-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="gh-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="gh-byline">Heartopia.Life &middot; Updated {esc(DATA["updated_long"])} &middot; {st["recent_code_count"]} recently listed &middot; {st["expired_code_count"]} expired archived</p>\n'
        f'    <p class="gh-lead">Copy the most recently listed Garden Horizons codes below. Because the game\'s latest client update was {esc(DATA["last_game_update"])}, live redemption availability varies by code; always try <code>WEAREBACK</code> first after finishing the tutorial.</p>\n'
        '  </div>\n'
        '  <div class="gh-table-wrap" style="margin-bottom:20px">\n'
        '    <table class="gh-table">\n'
        '      <thead><tr><th>Code</th><th>Reward</th><th>Status (Dec 2026)</th><th>Listed</th><th>Copy</th></tr></thead>\n'
        f'      <tbody>{"".join(recent_rows)}</tbody>\n'
        '    </table>\n'
        '  </div>\n'
        '  <nav class="gh-toc" aria-label="Page sections">'
        '    <a href="#how-to-redeem">How to Redeem</a>'
        '    <a href="#expired-codes">Expired Codes</a>'
        '    <a href="#troubleshooting">Codes Not Working</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="how-to-redeem" class="gh-section">\n'
        '    <h2>How to Redeem Codes in Garden Horizons</h2>\n'
        '    <ol class="gh-steps">\n'
        '      <li>Launch <a href="https://www.roblox.com/games/130594398886540/Garden-Horizons" rel="noopener noreferrer" target="_blank">Garden Horizons on Roblox</a> and complete the opening tutorial first.</li>\n'
        '      <li>Click the <strong>Settings gear icon</strong> in the top-left HUD bar.</li>\n'
        '      <li>Scroll down to the bottom of the Settings menu beneath <strong>Low Detail Mode</strong> until you see the <strong>Codes</strong> field.</li>\n'
        '      <li>Paste a code in exact uppercase letters and click the orange arrow button on the right to claim your Shillings, seed packs, or sprinklers.</li>\n'
        '    </ol>\n'
        f'    <figure class="gh-figure">{codes_ui_img}<figcaption>Scroll to the bottom of Settings below Low Detail Mode to reach the Codes input box and orange submit arrow.</figcaption></figure>\n'
        f'    <figure class="gh-figure">{gear_btn_img}<figcaption>The Settings gear button sits in the top-left corner of the Roblox HUD, not inside a separate Twitter icon.</figcaption></figure>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="expired-codes" class="gh-section">\n'
        '    <h2>Expired Garden Horizons Codes Archive</h2>\n'
        '    <p>These earlier launch and milestone codes have expired across trackers and will return an invalid message:</p>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Code</th><th>Former Reward</th><th>Added</th><th>Notes</th></tr></thead>\n'
        f'        <tbody>{"".join(expired_rows)}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section id="troubleshooting" class="gh-section">\n'
        '    <h2>Fixing Code Redemption Issues &amp; Where New Codes Post</h2>\n'
        '    <ul>\n'
        '      <li><strong>Tutorial gate:</strong> Brand-new accounts must finish the starter planting tutorial before the Settings code box accepts submissions.</li>\n'
        '      <li><strong>Group requirement:</strong> Historical Dawn Digital codes (<code>DAWN</code>, <code>DAWNFRUIT</code>) required joining the <a href="https://www.roblox.com/communities/460048752/Dawn-Digital" rel="noopener noreferrer" target="_blank">Dawn Digital Roblox Group</a> and rejoining a server.</li>\n'
        '      <li><strong>Exact casing &amp; trailing spaces:</strong> Codes are uppercase; use the Copy button above so mobile keyboards do not append an extra space.</li>\n'
        '      <li><strong>Spend free Shillings smartly:</strong> Put bonus starter cash into high-ROI early crops or sprinklers using the <a href="/garden-horizons-calculator/money-sprinkler-guide/">Money &amp; Sprinkler Guide</a> and verify harvest payouts in the <a href="/garden-horizons-calculator/#workbench">Crop Calculator</a>.</li>\n'
        '    </ul>\n'
        '  </section>\n'
        ""
        f'  {faq_html}\n'
        f'  {render_related("codes", st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        st,
        og_image="/assets/garden-horizons-calculator/frames/settings-codes-input.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== PAGE 5: MONEY, SPRINKLERS & FORGOTTEN ISLE (F8) ====================
def build_money_guide(page: dict, st: dict) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, st)
    budget_rows = "".join(
        f'<tr><td><strong>{esc(b["budget"])}</strong></td>'
        f'<td><a href="/garden-horizons-calculator/?crop={esc(b["crop_id"])}#workbench">{esc(b["crop"])}</a></td>'
        f'<td>{esc(b["seed_cost"])}</td><td>{esc(b["lush_sell"])}</td>'
        f'<td>{esc(b["profit"])}</td><td><strong>{esc(b["roi"])}</strong></td>'
        f'<td>{esc(b["advice"])}</td></tr>'
        for b in DATA["budget_tiers"]
    )

    mainland_gear = [g for g in DATA["gear"] if g["currency"] == "Shillings"]
    pearl_gear = [g for g in DATA["gear"] if g["currency"] == "Pearls"]

    mainland_rows = "".join(
        f'<tr><td><strong>{esc(g["name"])}</strong></td>'
        f'<td><span class="gh-badge gh-rarity-{esc(g["rarity"])}">{esc(g["rarity"])}</span></td>'
        f'<td>{"Free" if not g["price"] else f"${g["price"]:,}"}</td>'
        f'<td>{esc(g["effect"])}</td></tr>'
        for g in mainland_gear
    )
    pearl_rows = "".join(
        f'<tr><td><strong>{esc(g["name"])}</strong></td>'
        f'<td><span class="gh-badge gh-rarity-{esc(g["rarity"])}">{esc(g["rarity"])}</span></td>'
        f'<td>{"Free (Starter)" if not g["price"] else f"{g["price"]:,} Pearls"}</td>'
        f'<td>{esc(g["effect"])}</td></tr>'
        for g in pearl_gear
    )

    bills_img = img_tag(
        "/assets/garden-horizons-calculator/frames/bills-seed-shop.webp",
        "Bill's Seed Shop stall in Garden Horizons where mainland seeds restock every five minutes",
        loading="lazy",
    )
    plot_img = img_tag(
        "/assets/garden-horizons-calculator/frames/starter-garden-plot.webp",
        "Starter garden beds in Garden Horizons with early-game crops planted across tilled rows",
        loading="lazy",
    )
    molly_img = img_tag(
        "/assets/garden-horizons-calculator/frames/molly-gear-shop.webp",
        "Molly's Gear Shop stall displaying watering cans and sprinklers in Garden Horizons",
        loading="lazy",
    )

    faqs = [
        (
            "Do different sprinkler tiers stack in Garden Horizons?",
            "Yes. Different sprinkler tiers stack multiplicatively when placed on the same bed (Basic 1.3x + Turbo 1.6x + Super 2.0x + Super Watering Can 2.0x = up to 8.32x growth and 5.4x fruit size). Two sprinklers of the same tier do not stack.",
        ),
        (
            "Do sprinklers speed up ripening from Unripe to Lush?",
            "No. Sprinklers accelerate crop growth and increase fruit weight, which multiplies sell value quadratically, but ripening from Unripe to Ripened (2.4x base growth) and Lush (7.2x base growth) only ticks while you stay online.",
        ),
        (
            "When should I switch from single-harvest to multi-harvest plants?",
            "Stay on single-harvest flips (Carrot -> Onion -> Beetroot -> Wheat) until you hold enough capital to buy Apple ($7k), Rose ($10k), and Banana ($30k) trees without emptying your seed bank. Once you afford Sprinklers, pair Cabbage/Bamboo/Watermelon flips with endgame multi-harvest orchards.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    main_html = (
        '<div class="gh-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="gh-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="gh-byline">Heartopia.Life &middot; Updated {esc(DATA["updated_long"])} &middot; Complete Progression &amp; {st["gear_count"]}-Tool Reference</p>\n'
        '    <p class="gh-lead">Follow this first-30-minute route to snowball Shillings fast, stack four sprinkler tiers to exploit weight-squared payouts, and unlock Forgotten Isle Pearl tools without wasting currency. Jump directly into crop-specific profit breakdowns for <a href="/garden-horizons-calculator/cabbage-sprinkler-guide/">Cabbage ($150k seed)</a> and <a href="/garden-horizons-calculator/watermelon-value-guide/">Watermelon ($2M seed)</a>, or preload combos in the <a href="/garden-horizons-calculator/?crop=cabbage&amp;mut=shocked,starstruck#workbench">Crop Calculator</a>.</p>\n'
        '  </div>\n'
        '  <div class="gh-answer-box">\n'
        '    <strong>First 30 Minutes Action Plan:</strong>\n'
        '    <ol class="gh-steps" style="margin-bottom:0">\n'
        '      <li>Buy out <strong>Carrot ($20)</strong> stacks at Bill\'s Seed Shop (restocks every 5 minutes) and let them hit <strong>Lush (3x)</strong> for $90 (+350% ROI).</li>\n'
        '      <li>Upgrade into <strong>Onion ($200 &rarr; $660 Lush)</strong> as soon as you clear $500, then pivot to <strong>Beetroot ($2,500 &rarr; $6,000 Lush)</strong>.</li>\n'
        '      <li>Stay online while valuable beds ripen; offline time grows fruit but freezes the Unripe &rarr; Ripened &rarr; Lush timer.</li>\n'
        '      <li>Buy your first <strong>Basic Sprinkler ($15k)</strong> and <strong>Favoriting Tool ($80k)</strong> from Molly\'s Gear Shop so you never misclick a Gold or Starstruck fruit.</li>\n'
        '      <li>Transition into multi-harvest trees (<strong>Apple, Rose, Banana, Cherry</strong>) while running Sprinkler-boosted <strong>Cabbage, Bamboo, and Watermelon</strong> flips.</li>\n'
        '    </ol>\n'
        '  </div>\n'
        '  <nav class="gh-toc" aria-label="Page sections">'
        '    <a href="#budget-route">Best Crops by Budget</a>'
        '    <a href="#sprinklers">4-Tier Sprinkler Method</a>'
        '    <a href="#mainland-gear">Molly\'s Gear Shop (11)</a>'
        '    <a href="#forgotten-isle">Forgotten Isle Tools (6)</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="budget-route" class="gh-section">\n'
        '    <h2>Best Crops by Budget &amp; Single-to-Multi Breakpoints</h2>\n'
        '    <p>Bill\'s Seed Shop rotates inventory every five minutes. Match your current Shillings balance to the highest-velocity crop below and verify custom weights in the <a href="/garden-horizons-calculator/#workbench">Crop Value Calculator</a>:</p>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Budget</th><th>Target Crop</th><th>Seed Cost</th><th>Lush Sell</th><th>Net Profit</th><th>ROI</th><th>Why It Works</th></tr></thead>\n'
        f'        <tbody>{budget_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <figure class="gh-figure">{bills_img}<figcaption>Check Bill\'s Seed Shop every 5-minute restock cycle to stockpile high-ROI single-harvest seeds and rare tree stock.</figcaption></figure>\n'
        f'    <figure class="gh-figure">{plot_img}<figcaption>Fill early tilled rows with Carrot, Onion, and Beetroot before dedicating permanent tiles to multi-harvest fruit trees.</figcaption></figure>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="sprinklers" class="gh-section">\n'
        '    <h2>The 4-Tier Sprinkler Stacking Method</h2>\n'
        '    <p>Because sell value scales with <strong>(Weight / Base Weight)&sup2;</strong>, increasing fruit size is the single most reliable multiplier you control without waiting on rare weather. Place one of each sprinkler tier on the exact same tile <strong>before</strong> planting single-harvest seeds or harvesting multi-harvest trees:</p>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Equipment</th><th>Price</th><th>Growth Boost</th><th>Fruit Size Boost</th><th>Duration / Notes</th></tr></thead>\n'
        '        <tbody>\n'
        '          <tr><td><strong>Basic Sprinkler</strong></td><td>$15,000</td><td>1.3x</td><td>1.2x</td><td>5 min &middot; 8-stud radius</td></tr>\n'
        '          <tr><td><strong>Turbo Sprinkler</strong></td><td>$60,000</td><td>1.6x</td><td>1.5x</td><td>10 min &middot; 12-stud radius</td></tr>\n'
        '          <tr><td><strong>Super Sprinkler</strong></td><td>$100,000</td><td>2.0x</td><td>2.0x</td><td>15 min &middot; 16-stud radius</td></tr>\n'
        '          <tr><td><strong>Super Watering Can</strong></td><td>$1,000,000</td><td>2.0x (15%/use)</td><td>1.5x</td><td>5 uses per pack &middot; 6-stud radius</td></tr>\n'
        '          <tr><td><strong>All 4 Stacked Together</strong></td><td>$1,175,000 total</td><td><strong>8.32x</strong></td><td><strong>5.4x</strong></td><td>Same-tier duplicates do not stack; overlap 1 of each.</td></tr>\n'
        '        </tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <figure class="gh-figure">{molly_img}<figcaption>Molly\'s Gear Shop sells all mainland watering cans, sprinklers, the Favoriting Tool, Trowel, and Magnifying Glass.</figcaption></figure>\n'
        '  </section>\n'
        '  <section id="mainland-gear" class="gh-section">\n'
        f'    <h2>Molly\'s Gear Shop — All {len(mainland_gear)} Mainland Tools</h2>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Tool</th><th>Rarity</th><th>Price (Shillings)</th><th>Function</th></tr></thead>\n'
        f'        <tbody>{mainland_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section id="forgotten-isle" class="gh-section">\n'
        f'    <h2>The Forgotten Isle — Capt\' Roger\'s {len(pearl_gear)} Pearl Tools</h2>\n'
        f'    <p>The Forgotten Isle runs a separate Pearl economy with {st["pearl_count"]} wild resource plants (from Cactus up to Lunar Plant and Isle Relic Tree). Upgrade your Cutting and Mining tiers at Capt\' Roger\'s dockside stand to unlock higher-tier Pearl nodes; compare all {st["pearl_count"]} Pearl crops in the <a href="/garden-horizons-calculator/plants-tier-list/?currency=Pearls#plant-database">Plants Database</a>.</p>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Tool</th><th>Rarity</th><th>Price (Pearls)</th><th>Nodes Unlocked &amp; Damage</th></tr></thead>\n'
        f'        <tbody>{pearl_rows}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        ""
        f'  {faq_html}\n'
        f'  {render_related("money-sprinkler-guide", st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        st,
        og_image="/assets/garden-horizons-calculator/frames/molly-gear-shop.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== SINGLE-ENTITY CROP PROFIT GUIDES (WATERMELON / CABBAGE) ====================
def build_crop_entity_page(page: dict, st: dict, crop_id: str) -> str:
    crumb_html, crumb_schema = render_breadcrumb(page, st)
    pmap = {p["id"]: p for p in DATA["plants"]}
    crop = pmap[crop_id]
    peers = [pmap[pid] for pid in ("watermelon", "bamboo", "cabbage", "pineapple", "dawn-blossom") if pid in pmap]
    base_p = int(crop["base_price"])
    buy_p = int(crop["buy_price"])
    lush_p = int(crop["lush_price"])
    bw = float(crop["base_weight"])
    grow_min = int(crop["grow_seconds"]) // 60

    # Exact integer-floored weight x multiplier profit table (matches app.js BigInt math)
    wt_multipliers = [
        ("1.0x (Average)", 1.0),
        ("1.5x (Basic + Turbo)", 1.5),
        ("2.0x (Stacked Sprinklers)", 2.0),
        ("2.5x (Heavy Sprinkler Roll)", 2.5),
        ("3.0x (Huge Sprinkler Roll)", 3.0),
    ]
    wt_rows = []
    for lbl, wm in wt_multipliers:
        wt_kg = round(bw * wm, 3)
        wf = wm * wm
        lush_val = int(base_p * wf * 3)
        gold_lush_val = int(base_p * wf * 15)
        shock_star_val = int(base_p * wf * 3 * 10)
        meteor_fog_val = int(base_p * wf * 3 * 10.25)
        net_lush = lush_val - buy_p
        net_str = f"+${net_lush:,}" if net_lush >= 0 else f"-${abs(net_lush):,}"
        wt_rows.append(
            f'<tr><td><strong>{esc(lbl)}</strong> ({wt_kg:g} kg)</td>'
            f'<td>{wf:g}x</td>'
            f'<td><strong>${lush_val:,}</strong> ({esc(net_str)})</td>'
            f'<td>${gold_lush_val:,}</td>'
            f'<td>${shock_star_val:,}</td>'
            f'<td>${meteor_fog_val:,}</td></tr>'
        )

    combo_presets = [
        ("Shocked + Starstruck (10.0x)", "shocked,starstruck", 10.0),
        ("Meteoric + Foggy (10.25x)", "meteoric,foggy", 10.25),
        ("Muddy + Shocked + Starstruck (14.0x)", "muddy,shocked,starstruck", 14.0),
        ("Party + Meteoric (20.5x)", "party,meteoric", 20.5),
    ]
    combo_rows = []
    for cname, mut_q, mmult in combo_presets:
        avg_lush = int(base_p * 3 * mmult)
        wt2_lush = int(base_p * 4 * 3 * mmult)
        wt2_gold = int(base_p * 4 * 15 * mmult)
        combo_rows.append(
            f'<tr><td><strong>{esc(cname)}</strong></td>'
            f'<td>${avg_lush:,}</td>'
            f'<td><strong>${wt2_lush:,}</strong></td>'
            f'<td>${wt2_gold:,}</td>'
            f'<td><a href="/garden-horizons-calculator/?crop={esc(crop_id)}&amp;mut={esc(mut_q)}#workbench">Load in Calc</a></td></tr>'
        )

    peer_rows = []
    for pr in peers:
        seed_txt = f"${pr['buy_price']:,}" if pr["buy_price"] > 0 else pr["source"]
        roi_txt = f"{pr['roi_pct']:+.1f}%" if pr["roi_pct"] is not None else "0 seed cost"
        peer_rows.append(
            f'<tr><td><span class="gh-item-cell">{img_tag(pr["icon"], "", cls="gh-item-icon")}<strong>{esc(pr["name"])}</strong></span></td>'
            f'<td>{esc(pr["rarity"].title())}</td>'
            f'<td>{esc(pr["harvest_type"].title())}</td>'
            f'<td>{esc(seed_txt)}</td>'
            f'<td><strong>${pr["lush_price"]:,}</strong></td>'
            f'<td>{pr["base_weight"]} kg</td>'
            f'<td>{esc(roi_txt)}</td>'
            f'<td><a href="/garden-horizons-calculator/?crop={esc(pr["id"])}#workbench">Calc</a></td></tr>'
        )

    other_slug = "cabbage-sprinkler-guide" if crop_id == "watermelon" else "watermelon-value-guide"
    other_label = "Cabbage Sprinkler Guide" if crop_id == "watermelon" else "Watermelon Value Guide"

    if crop_id == "watermelon":
        strategy_note = (
            f"At average weight ({bw} kg) with zero mutations, Watermelon sells for ${lush_p:,} Lush against its ${buy_p:,} seed cost ({crop['roi_pct']:+.1f}% ROI). "
            "Never plant Watermelon bare without Sprinklers: because weight scales quadratically, a 2.0x Sprinkler weight roll alone lifts Lush sell value to $3,000,000 (+$1,000,000 net before any weather mutation), and stacking Shocked + Starstruck (10x) pushes a 2x-weight Lush fruit to $30,000,000."
        )
    else:
        strategy_note = (
            f"Cabbage is the safest entry point into Sprinkler flipping because even an unmutated average-weight ({bw} kg) Lush harvest sells for ${lush_p:,} against a ${buy_p:,} seed cost ({crop['roi_pct']:+.1f}% ROI). "
            "Once Basic + Turbo + Super Sprinklers double its weight to 2.2 kg, Lush value jumps 4x to $720,000 (+$570,000 net), and holding through Shocked + Starstruck (10x) turns a single bed into $7,200,000."
        )

    faqs = [
        (
            f"What is the exact base and Lush sell price of {crop['name']} in Garden Horizons?",
            f"{crop['name']} has a base (Unripe) value of ${base_p:,} and a Lush (3x) value of ${lush_p:,} at its {bw} kg average weight, with a seed price of ${buy_p:,} at {crop['source']}.",
        ),
        (
            f"Why do Sprinklers matter so much for {crop['name']} profit?",
            f"Sell price scales with (weight / {bw})^2. Doubling {crop['name']} weight to {round(bw * 2, 3):g} kg multiplies its payout by 4x (to ${base_p * 12:,} Lush), and tripling weight multiplies payout by 9x (to ${base_p * 27:,} Lush) before weather mutations.",
        ),
        (
            f"Which weather mutations pay the most on {crop['name']}?",
            f"Among regular weather events, Meteoric (10x) + Foggy (1.25x) yields 10.25x (${int(base_p * 3 * 10.25):,} at average weight Lush), while Shocked (4.5x) + Starstruck (6.5x) yields 10.0x (${base_p * 30:,} average Lush) and stacks cleanly with Muddy (5x) to 14.0x.",
        ),
        (
            f"How do I price my exact {crop['name']} weight in kg?",
            f"Click any Load in Calc link on this page to open the Garden Horizons Calculator preloaded with {crop['name']}, then enter your exact 2-decimal in-game kg weight and toggle active mutations or Gold/Silver variant.",
        ),
    ]
    faq_html, faq_schema = render_faq(faqs)

    molly_img = img_tag(
        "/assets/garden-horizons-calculator/frames/molly-gear-shop.webp",
        "Molly's Gear Shop in Garden Horizons selling Basic, Turbo, and Super Sprinklers for weight-squared crop farming",
        loading="lazy",
    )
    weather_img = img_tag(
        "/assets/garden-horizons-calculator/frames/weather-mutation-garden.webp",
        f"Garden Horizons farm beds absorbing weather mutations to multiply {crop['name']} Lush sell prices",
        loading="lazy",
    )

    main_html = (
        '<div class="gh-wrap">\n'
        f'  {crumb_html}\n'
        '  <div class="gh-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="gh-byline">Heartopia.Life &middot; Updated {esc(DATA["updated_long"])} &middot; {esc(crop["rarity"].title())} Single-Harvest &middot; Tier {esc(crop["tier"])}</p>\n'
        f'    <div class="gh-answer-box"><span class="gh-item-cell" style="margin-bottom:8px;">{img_tag(crop["icon"], "", cls="gh-item-icon")}<strong>{esc(crop["name"])} Snapshot:</strong> Seed ${buy_p:,} &middot; Base ${base_p:,} &middot; Lush (3x) ${lush_p:,} &middot; Avg Weight {bw} kg &middot; Grow Time {grow_min} min</span>'
        f'<p style="margin:6px 0 0;">{esc(strategy_note)}</p>'
        f'<p style="margin:10px 0 0;"><a class="gh-btn" href="/garden-horizons-calculator/?crop={esc(crop_id)}&amp;mut=shocked,starstruck#workbench">Open {esc(crop["name"])} in Calculator</a> '
        f'<a class="gh-mini-btn" href="/garden-horizons-calculator/{other_slug}/">Compare: {esc(other_label)}</a> '
        f'<a class="gh-mini-btn" href="/garden-horizons-calculator/plants-tier-list/#crop-{esc(crop_id)}">View in {st["plant_count"]}-Crop Table</a></p></div>\n'
        '  </div>\n'
        '  <nav class="gh-toc" aria-label="Page sections">'
        '    <a href="#weight-table">Weight-Squared Profit Table</a>'
        '    <a href="#mutation-combos">Best Mutation Combos</a>'
        '    <a href="#crop-compare">Compare S-Tier Crops</a>'
        '    <a href="#faq">FAQ</a>'
        '  </nav>\n'
        f'  {render_ad_slot("heartopia_in_content")}\n'
        '  <section id="weight-table" class="gh-section">\n'
        f'    <h2>{esc(crop["name"])} Weight-Squared Payout &amp; Net Profit Table</h2>\n'
        f'    <p>Every value below follows the exact integer-floored formula <code>Base (${base_p:,}) x (Weight / {bw})^2 x Ripening x Variant x Mutations</code>. Net profit subtracts the ${buy_p:,} seed cost:</p>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Weight Roll</th><th>Weight Factor</th><th>Lush 3x (Net vs Seed)</th><th>Gold Lush (15x)</th><th>Lush + Shocked/Star (30x)</th><th>Lush + Meteor/Fog (30.75x)</th></tr></thead>\n'
        f'        <tbody>{"".join(wt_rows)}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <figure class="gh-figure">{molly_img}<figcaption>Stack different sprinkler tiers (Basic + Turbo + Super) on {esc(crop["name"])} beds to push fruit weight past 2.0x before harvesting.</figcaption></figure>\n'
        '  </section>\n'
        f'  {render_ad_slot("heartopia_in_content_2")}\n'
        '  <section id="mutation-combos" class="gh-section">\n'
        f'    <h2>Best Weather Mutation Combos for {esc(crop["name"])}</h2>\n'
        f'    <p>Protect mature {esc(crop["name"])} fruits with the Favoriting Tool while waiting for Thunderstorm, Starfall, or Meteor Shower cycles. Click <strong>Load in Calc</strong> on any combo to test custom weights live:</p>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Mutation Stack</th><th>Avg Weight Lush</th><th>2.0x Weight Lush</th><th>2.0x Weight Gold Lush</th><th>Calculator Preset</th></tr></thead>\n'
        f'        <tbody>{"".join(combo_rows)}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        f'    <figure class="gh-figure">{weather_img}<figcaption>Hold Lush {esc(crop["name"])} through overlapping weather events so additive multipliers compound with Sprinkler weight scaling.</figcaption></figure>\n'
        '  </section>\n'
        '  <section id="crop-compare" class="gh-section">\n'
        f'    <h2>{esc(crop["name"])} vs Top S-Tier Money Crops</h2>\n'
        '    <div class="gh-table-wrap">\n'
        '      <table class="gh-table">\n'
        '        <thead><tr><th>Crop</th><th>Rarity</th><th>Harvest</th><th>Seed Cost</th><th>Lush (3x)</th><th>Avg Wt</th><th>Bare Lush ROI</th><th>Tool</th></tr></thead>\n'
        f'        <tbody>{"".join(peer_rows)}</tbody>\n'
        '      </table>\n'
        '    </div>\n'
        '  </section>\n'
        f'  {faq_html}\n'
        f'  {render_related(page["slug"], st)}\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        st,
        og_image="/assets/garden-horizons-calculator/frames/molly-gear-shop.webp",
        schemas=[crumb_schema, faq_schema],
    )


# ==================== TRUST PAGES: ABOUT & CONTACT (ZERO ADS) ====================
def build_about(page: dict, st: dict) -> str:
    main_html = (
        '<div class="gh-wrap gh-prose">\n'
        '  <div class="gh-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="gh-byline">Heartopia.Life &middot; Updated {esc(DATA["updated_long"])}</p>\n'
        f'    <p class="gh-lead">This dedicated section on Heartopia.Life provides an independent player toolset for the Roblox gardening game Garden Horizons by {esc(DATA["developer"])}.</p>\n'
        '  </div>\n'
        '  <section class="gh-section">\n'
        '    <h2>Unofficial Fan Resource Statement</h2>\n'
        f'    <p>Heartopia.Life is an independent gaming guide publisher and is not affiliated with, endorsed by, or sponsored by {esc(DATA["developer"])} or Roblox Corporation. All game names, crop names, and visual assets belong to their respective owners.</p>\n'
        '    <h2>Data Coverage &amp; Verification Method</h2>\n'
        f'    <p>Our calculator and reference tables track <strong>{st["plant_count"]} verified plants</strong> ({st["shilling_count"]} Shillings mainland crops and {st["pearl_count"]} Forgotten Isle Pearl nodes), <strong>{st["mut_count"]} verified mutation multipliers</strong>, <strong>{st["gear_count"]} mainland and island tools</strong>, and archived Roblox codes.</p>\n'
        '    <p>Values are cross-checked against official Roblox experience metadata (Place ID 130594398886540), gameplay recordings, and multiple community databases. Entries with unconfirmed numbers (such as TBA plants or unverified event multipliers) are excluded from numeric calculations rather than guessed. Formula math uses exact integer scaling so floating-point rounding drift never alters floored Shilling or Pearl totals.</p>\n'
        '    <h2>Section Scope &amp; Corrections</h2>\n'
        '    <p>This section covers the interactive <a href="/garden-horizons-calculator/">Crop Value Calculator</a>, <a href="/garden-horizons-calculator/mutations/">Mutations List</a>, <a href="/garden-horizons-calculator/plants-tier-list/">Plants Tier List &amp; Database</a>, <a href="/garden-horizons-calculator/codes/">Codes Archive</a>, and <a href="/garden-horizons-calculator/money-sprinkler-guide/">Money &amp; Sprinkler Guide</a>. If Dawn Digital pushes a balance patch or new seed pack, let us know via the <a href="/garden-horizons-calculator/contact/">Contact page</a>.</p>\n'
        '  </section>\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        st,
        og_image="/assets/garden-horizons-calculator/promo/hero-crystal-garden.webp",
        schemas=[],
    )


def build_contact(page: dict, st: dict) -> str:
    email = DATA["contact_email"]
    main_html = (
        '<div class="gh-wrap gh-prose">\n'
        '  <div class="gh-page-head">\n'
        f'    <h1>{esc(fmt(page["h1"], st))}</h1>\n'
        f'    <p class="gh-byline">Heartopia.Life &middot; Updated {esc(DATA["updated_long"])}</p>\n'
        '    <p class="gh-lead">Send Garden Horizons crop value corrections, newly confirmed mutation multipliers, or expired code updates directly to the editorial team.</p>\n'
        '  </div>\n'
        '  <section class="gh-section">\n'
        '    <h2>Editorial Email</h2>\n'
        f'    <p>Reach us at <a href="mailto:{esc(email)}">{esc(email)}</a> with <strong>Garden Horizons</strong> in the subject line.</p>\n'
        '    <h2>Helpful Details to Include</h2>\n'
        '    <ul>\n'
        '      <li><strong>Crop value or weight mismatch:</strong> Plant name, exact displayed weight (kg), ripening stage, color variant, active mutations, and observed sell value.</li>\n'
        '      <li><strong>New or expired codes:</strong> The exact uppercase code string, reward text, and whether Roblox group membership was required.</li>\n'
        '      <li><strong>Patch updates:</strong> Link to the official Dawn Digital announcement or patch note summary.</li>\n'
        '    </ul>\n'
        '    <p>For site-wide privacy details, review the <a href="/privacy/#garden-horizons-calculator">Heartopia.Life Privacy Policy</a>, or return to the <a href="/garden-horizons-calculator/">Garden Horizons Calculator</a>.</p>\n'
        '  </section>\n'
        '</div>'
    )
    return render_shell(
        page,
        main_html,
        st,
        og_image="/assets/garden-horizons-calculator/promo/hero-crystal-garden.webp",
        schemas=[],
    )


def run_self_test() -> None:
    st = compute_stats(DATA)
    assert st["plant_count"] == 66, f"Expected 66 verified plants (excluding TBA), got {st['plant_count']}"
    assert st["shilling_count"] == 56, f"Expected 56 Shilling plants, got {st['shilling_count']}"
    assert st["pearl_count"] == 10, f"Expected 10 Pearl plants, got {st['pearl_count']}"
    assert st["tba_count"] == 2, f"Expected 2 TBA excluded plants (Pomaganit & Grape), got {st['tba_count']}"
    assert st["mut_count"] == 22, f"Expected 22 verified mutations, got {st['mut_count']}"
    assert st["gear_count"] == 17, f"Expected 17 gear items, got {st['gear_count']}"
    pids = [p["id"] for p in DATA["plants"]]
    assert len(pids) == len(set(pids)), "Duplicate plant IDs"
    assert "pomegranate" not in pids and "grape" not in pids, "TBA plants must not enter verified calculator list"
    mids = [m["id"] for m in DATA["mutations"]]
    assert len(mids) == len(set(mids)), "Duplicate mutation IDs"
    # Verify exact Lush math = 3 * base_price for every plant
    for p in DATA["plants"]:
        assert p["lush_price"] == p["base_price"] * 3, f"Lush mismatch for {p['id']}"
        assert (ROOT / p["icon"].lstrip("/")).is_file(), f"Missing icon for {p['id']}"
    # Verify exact corrected weights & prices vs old game.guide bugs
    pmap = {p["id"]: p for p in DATA["plants"]}
    assert pmap["beetroot"]["base_weight"] == 0.09, "Beetroot base weight must be 0.09 kg"
    assert pmap["wheat"]["base_weight"] == 0.03, "Wheat base weight must be 0.03 kg"
    assert pmap["banana"]["base_price"] == 750, "Banana base price must be 750"
    assert pmap["orange"]["base_price"] == 1800, "Orange base price must be 1800"
    print(
        f"SELF-TEST PASS: {st['plant_count']} plants ({st['shilling_count']} Shillings, {st['pearl_count']} Pearls), "
        f"{st['mut_count']} mutations, {st['gear_count']} gear items, 0 duplicates, all icons present."
    )


def build_all() -> None:
    st = compute_stats(DATA)
    builders = {
        "": build_hub,
        "mutations": build_mutations,
        "plants-tier-list": build_plants_tier,
        "codes": build_codes,
        "money-sprinkler-guide": build_money_guide,
        "watermelon-value-guide": lambda p, s: build_crop_entity_page(p, s, "watermelon"),
        "cabbage-sprinkler-guide": lambda p, s: build_crop_entity_page(p, s, "cabbage"),
        "about": build_about,
        "contact": build_contact,
    }
    for page in DATA["pages"]:
        slug = page["slug"]
        out_dir = ROOT / "garden-horizons-calculator" / slug if slug else ROOT / "garden-horizons-calculator"
        out_dir.mkdir(parents=True, exist_ok=True)
        html = builders[slug](page, st).replace("\r\n", "\n")
        (out_dir / "index.html").write_text(html, encoding="utf-8", newline="\n")
    print(f"BUILT {len(DATA['pages'])} pages under /garden-horizons-calculator/")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        run_self_test()
    else:
        build_all()
