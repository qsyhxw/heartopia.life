"""Build the Cozy Game Restoration GAME_HUB section on Heartopia.Life (stdlib only)."""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
SECTION = "cozy-game-restoration"
DATA_PATH = ROOT / "data/cozy-game-restoration-pages.json"


def load_data() -> dict:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


# Explicit allowlist extraction from reviewed regular reference (00 §0.2 #7).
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

UMAMI_GA_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG])
REGULAR_HEAD_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG, NITRO_QUEUE, NITRO_LOADER])

BRAND_SVG = (
    '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none">'
    '<rect x="3" y="4" width="18" height="16" rx="2" stroke="#fffaf0" stroke-width="2"/>'
    '<rect x="6" y="7" width="12" height="6" rx="1" fill="#f4c668"/>'
    '<path d="M7 16h4M15 16h2" stroke="#fffaf0" stroke-width="2" stroke-linecap="round"/>'
    "</svg>"
)


def esc(value: str) -> str:
    return html_lib.escape(str(value), quote=True)


def clean_trailing_ws(text: str) -> str:
    lines = [line.rstrip(" \t") for line in text.replace("\r\n", "\n").split("\n")]
    return "\n".join(lines).rstrip("\n") + "\n"


def asset_ver(rel_path: str) -> str:
    path = ROOT / rel_path
    if not path.is_file():
        raise FileNotFoundError(f"Missing static asset: {rel_path}")
    raw = path.read_bytes()
    if path.suffix.lower() in {".css", ".js", ".json", ".svg"}:
        raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:10]


def image_dims(rel_path: str) -> tuple[int, int]:
    """Read real pixel dimensions for WebP/PNG using stdlib only (CI zero-dependency rule)."""
    path = ROOT / rel_path.lstrip("/")
    if not path.is_file():
        raise FileNotFoundError(f"Missing image asset: {rel_path}")
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        w, h = struct.unpack(">II", data[16:24])
        return w, h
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
    raise ValueError(f"Unsupported or corrupt image header: {rel_path}")


def img_tag(src: str, alt: str, *, loading: str = "lazy", cls: str = "", force_w: int | None = None, force_h: int | None = None) -> str:
    w, h = image_dims(src)
    if force_w is not None:
        w = force_w
    if force_h is not None:
        h = force_h
    cls_attr = f' class="{esc(cls)}"' if cls else ""
    return f'<img{cls_attr} src="{esc(src)}" width="{w}" height="{h}" alt="{esc(alt)}" loading="{esc(loading)}">'


def route_for(slug: str) -> str:
    return f"/{SECTION}/{slug}/" if slug else f"/{SECTION}/"


def counts_of(data: dict) -> dict[str, int]:
    achs = data["achievements"]
    return {
        "tools_count": len(data["tools"]),
        "rarity_count": len(data["rarities"]),
        "shelf_stat_count": len(data["shelf_stats"]),
        "console_count": len(data["consoles"]),
        "ach_count": len(achs),
        "ach_cleaning": sum(1 for a in achs if a["category"] == "cleaning"),
        "ach_economy": sum(1 for a in achs if a["category"] == "economy"),
        "ach_console_sets": sum(1 for a in achs if a["category"] == "console-sets"),
        "ach_lore": sum(1 for a in achs if a["category"] == "lore"),
        "ach_grinding": sum(1 for a in achs if a["category"] == "grinding"),
        "ach_endgame": sum(1 for a in achs if a["category"] == "endgame"),
        "platform_count": len(data["platforms"]),
        "price_region_count": len(data["prices"]),
        "lang_count": len(data["languages"]),
        "patch_count": len(data["patch_timeline"]),
        "mods_count": len(data["mods"]),
        "guide_page_count": sum(1 for p in data["pages"] if not p.get("plain")),
    }


def fmt(template: str, counts: dict[str, int]) -> str:
    return template.format(**counts)


def render_nav(data: dict, current_slug: str) -> str:
    links = []
    for item in data["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    return "".join(links)


def render_footer(data: dict, counts: dict[str, int]) -> str:
    core_pages = [p for p in data["pages"] if p.get("footer")]
    guide_links = "".join(
        f'<li><a href="{route_for(p["slug"])}">{esc(p["h1"])}</a></li>'
        for p in core_pages
    )
    recent_links = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["title"])}</a> <small>({esc(u["date"])})</small></li>'
        for u in data["latest_updates"]
    )
    official_links = "".join(
        f'<li><a href="{esc(o["url"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in data["official_links"]
    )
    return (
        f'<footer class="site-footer" data-reg="{SECTION}">'
        '<div class="cgr-footer-inner">'
        '<div class="footer-grid">'
        '<div class="footer-brand">'
        "<strong>Cozy Game Restoration Guides</strong>"
        f"<p>Workbench guides covering all {counts['tools_count']} tools, scratch and disassembly fixes, {counts['rarity_count']} rarity tiers, {counts['shelf_stat_count']} shelf stats, {counts['console_count']} retro consoles, and all {counts['ach_count']} Steam achievements.</p>"
        "<p>Unofficial fan section published by Heartopia.Life. Not affiliated with Parasol Corp.</p>"
        "</div>"
        f'<div class="footer-col"><h2>Core Guides</h2><ul>{guide_links}</ul></div>'
        f'<div class="footer-col"><h2>Recently Updated</h2><ul>{recent_links}</ul></div>'
        f'<div class="footer-col"><h2>Official Links</h2><ul>{official_links}</ul></div>'
        "</div>"
        '<div class="footer-bottom">'
        f"<span>Updated {esc(data['updated'])} · {esc(data['patch_version'])} · Released {esc(data['release_short'])}</span>"
        '<nav class="footer-info" aria-label="Cozy Game Restoration section information">'
        f'<a href="/{SECTION}/about/">About</a>'
        f'<a href="/{SECTION}/contact/">Contact</a>'
        f'<a href="/privacy/#{SECTION}">Privacy</a>'
        '<a href="/#more-games">More games</a>'
        "</nav>"
        "</div>"
        "</div>"
        "</footer>"
    )


def render_related(data: dict, slugs: list[str]) -> str:
    pm = {p["slug"]: p for p in data["pages"]}
    cards = []
    for s in slugs:
        p = pm[s]
        cards.append(
            f'<a class="cgr-related-card" href="{route_for(s)}">'
            f"<strong>{esc(p['h1'])}</strong>"
            f"<span>{esc(p['description'])}</span>"
            "</a>"
        )
    return (
        '<section class="cgr-related" aria-labelledby="related-heading">'
        '<h2 id="related-heading">Related Cozy Game Restoration Guides</h2>'
        f'<div class="cgr-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_faq_block(faqs: list[dict[str, str]], heading: str = "Frequently Asked Questions") -> str:
    items = []
    for item in faqs:
        items.append(
            f"<details><summary>{esc(item['q'])}</summary>"
            f'<p class="cgr-faq-ans">{esc(item["a"])}</p></details>'
        )
    return f'<section id="faq" class="cgr-faq"><h2>{esc(heading)}</h2>{"".join(items)}</section>'


def faq_schema(url: str, faqs: list[dict[str, str]]) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "@id": f"{url}#faq",
        "url": url,
        "inLanguage": "en",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"],
                "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
            }
            for item in faqs
        ],
    }


def breadcrumb_schema(page: dict) -> dict:
    url = SITE + route_for(page["slug"])
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Cozy Game Restoration", "item": f"{SITE}/{SECTION}/"},
            {"@type": "ListItem", "position": 2, "name": page["h1"], "item": url},
        ],
    }


def render_shell(
    data: dict,
    counts: dict[str, int],
    page: dict,
    main_html: str,
    *,
    schemas: list[dict],
    extra_css: list[str] | None = None,
    extra_scripts: list[str] | None = None,
    include_ads: bool = True,
) -> str:
    slug = page["slug"]
    canonical = SITE + route_for(slug)
    og_image = SITE + page["og_image"]
    og_type = "website" if slug == "" else "article"
    nav_html = render_nav(data, slug)

    theme_css = f"/assets/{SECTION}/theme.css?v={asset_ver(f'assets/{SECTION}/theme.css')}"
    css_links = [f'<link rel="stylesheet" href="{theme_css}">']
    for href in extra_css or []:
        css_links.append(f'<link rel="stylesheet" href="{href}">')

    schema_tags = "".join(
        '<script type="application/ld+json">'
        + json.dumps(s, ensure_ascii=False).replace("<", "\\u003c")
        + "</script>"
        for s in schemas
    )

    body_classes = ["cgr-theme"]
    if slug == "":
        body_classes.append("cgr-hub")
    elif not page.get("plain"):
        body_classes.extend(["cgr-guide", "guide-layout"])
    else:
        body_classes.append("cgr-info")

    head_scripts = REGULAR_HEAD_SCRIPTS if include_ads else UMAMI_GA_SCRIPTS
    tail_scripts = "".join(extra_scripts or [])
    if include_ads:
        tail_scripts += AD_UNITS

    raw = (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>{esc(page['title'])}</title>\n"
        f'<meta name="description" content="{esc(page["description"])}">\n'
        f'<link rel="canonical" href="{canonical}">\n'
        f'<meta property="og:title" content="{esc(page["title"])}">\n'
        f'<meta property="og:description" content="{esc(page["description"])}">\n'
        f'<meta property="og:type" content="{og_type}">\n'
        f'<meta property="og:url" content="{canonical}">\n'
        f'<meta property="og:image" content="{og_image}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '<link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">\n'
        '<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">\n'
        + "\n".join(css_links)
        + "\n"
        + head_scripts
        + "\n"
        + schema_tags
        + "\n</head>\n"
        f'<body class="{" ".join(body_classes)}" data-format="{esc(page["format"])}">\n'
        '<a class="cgr-skip" href="#main">Skip to content</a>\n'
        '<header class="cgr-header"><div class="cgr-header-inner">'
        f'<a class="cgr-brand" href="/{SECTION}/">'
        f'<span class="cgr-brand-mark">{BRAND_SVG}</span>'
        f'<span class="cgr-brand-text"><span class="cgr-brand-title">Cozy Game Restoration</span><span class="cgr-brand-sub">{esc(data["subtitle"])}</span></span>'
        "</a>"
        f'<nav class="cgr-nav" aria-label="Cozy Game Restoration navigation">{nav_html}</nav>'
        f'<details class="cgr-mobile-nav"><summary>Menu</summary><nav aria-label="Cozy Game Restoration mobile navigation">{nav_html}</nav></details>'
        "</div></header>\n"
        f'<main id="main" class="cgr-main">\n{main_html}\n</main>\n'
        f"{render_footer(data, counts)}\n"
        f"{tail_scripts}\n"
        "</body>\n"
        "</html>\n"
    )
    return clean_trailing_ws(raw)


def build_hub(data: dict, counts: dict[str, int], page: dict) -> str:
    hub_css = f"/assets/{SECTION}/hub.css?v={asset_ver(f'assets/{SECTION}/hub.css')}"
    entries_html = []
    for idx, entry in enumerate(data["hub_entries"]):
        loading = "eager" if idx < 2 else "lazy"
        cls = "cgr-entry-card cgr-entry-lead" if entry.get("lead") else "cgr-entry-card"
        thumb_img = img_tag(entry["thumb"], entry["alt"], loading=loading, cls="cgr-entry-thumb")
        icon_img = img_tag(entry["icon"], "", loading=loading, cls="cgr-entry-icon", force_w=40, force_h=40)
        body = (
            '<div class="cgr-entry-body">'
            '<div class="cgr-entry-head">'
            f"{icon_img}"
            f'<div><div class="cgr-entry-kicker">{esc(entry["kicker"])}</div>'
            f'<div class="cgr-entry-title">{esc(fmt(entry["title"], counts))}</div></div>'
            "</div>"
            f'<p class="cgr-entry-desc">{esc(fmt(entry["summary"], counts))}</p>'
            '<div class="cgr-entry-cta">Open guide &rarr;</div>'
            "</div>"
        )
        entries_html.append(f'<a class="{cls}" href="{esc(entry["href"])}">{thumb_img}{body}</a>')

    patch_items = "".join(
        f'<li><span class="cgr-patch-date">{esc(p["date"])}</span><strong>{esc(p["title"])}:</strong> {esc(p["note"])}</li>'
        for p in data["patch_timeline"][:4]
    )

    console_pills = "".join(
        f'<a class="cgr-console-pill" href="/{SECTION}/consoles-collection/#console-{esc(c["name"].lower())}">'
        f'<strong>{esc(c["name"])}</strong><span>{esc(c["homage"])} · {esc(c["media"])}</span></a>'
        for c in data["consoles"]
    )

    updates_html = "".join(
        f'<a class="cgr-update-card" href="{esc(u["href"])}">'
        f'<small>{esc(u["date"])}</small>'
        f'<strong>{esc(u["title"])}</strong>'
        f'<span>{esc(u["summary"])}</span></a>'
        for u in data["latest_updates"]
    )

    rarity_strip = "".join(
        f'<span class="{esc(r["css"])}">{esc(r["tier"])}</span>'
        for r in data["rarities"]
    )

    faqs = [
        {
            "q": "How do you fix scratches in Cozy Game Restoration?",
            "a": "Apply Polish (toolbar slot 7) onto scratched plastic or optical discs, then buff the area with a clean Cotton Tip or Toothbrush and wipe off leftover residue. Use the UV Torch or the unlockable UV Lamp to spot remaining hairline scratches that hold back a 100% rating.",
            "link_href": f"/{SECTION}/tools-cleaning/#scratches-99",
            "link_label": "Read the full scratch & 99% cleaning checklist",
        },
        {
            "q": "How do you get Rare and Legendary games faster?",
            "a": "Expand your display shelf slots and fill them with your highest-rarity cleaned games while placing at least two matching genres side by side. Since Patch v1.02, Rare tier progression no longer requires completing three full shelf unlocks, and hovering over a cartridge previews Tomorrow's Rarity shifts.",
            "link_href": f"/{SECTION}/shelves-rarity-money/#rarity-tiers",
            "link_label": "See all 5 rarity tiers and 11 shelf bonuses",
        },
        {
            "q": "Why is the Cozy Game Restoration demo gone from Steam?",
            "a": "Parasol Corp ran two time-limited demos before launch—the June 2026 Steam Next Fest Demo (146,000 downloads) and the October 1 Final Demo—and retired the demo listing after the November 4, 2026 full Steam release. As of December 23, 2026, Steam shows no active demo download.",
            "link_href": f"/{SECTION}/platforms-faq/#demo-status",
            "link_label": "Check platform, pricing, and demo status",
        },
        {
            "q": "Does Cozy Game Restoration use AI art or assets?",
            "a": "No. The Steam store page carries no AI-generated content disclosure, and Parasol Corp confirmed on the Steam forums that no AI was used—all game artwork comes from CC0 assets, commissioned work, and out-of-copyright public domain sources such as 1920s comics.",
            "link_href": f"/{SECTION}/platforms-faq/#ai-vs-restory",
            "link_label": "Read the zero-AI check and ReStory comparison",
        },
        {
            "q": "Is Cozy Game Restoration on Nintendo Switch, PS5, Xbox, or Mobile?",
            "a": "No. As of December 23, 2026, Cozy Game Restoration is only available on Windows PC and macOS via Steam, with an official Steam Deck Playable rating. No Switch, Switch 2, PlayStation, Xbox, iOS, or Android ports have been announced.",
            "link_href": f"/{SECTION}/platforms-faq/",
            "link_label": "View full platform & Steam Deck compatibility",
        },
        {
            "q": "How do you change wallpaper and end the day in Cozy Game Restoration?",
            "a": "To change your collection room wallpaper, click the small paintbrush icon directly underneath the display shelf on the right side. To end the current workday and receive tomorrow's mystery parcels, click the door exit icon in the top-right corner.",
            "link_href": f"/{SECTION}/shelves-rarity-money/#room-controls",
            "link_label": "Open room customization & daily loop controls",
        },
        {
            "q": "Does Cozy Game Restoration support Steam Workshop or mods?",
            "a": "Cozy Game Restoration does not have Steam Workshop integration as of December 27, 2026, but the game runs on Unity Mono (URP) and supports community BepInEx 5.4.23.6 mods hosted on Nexus Mods and GitHub—including Real Games, Cozy Tweaks, Collector Orders, and Cozy Tool Boost.",
            "link_href": f"/{SECTION}/mods/",
            "link_label": "Open the full Mods & BepInEx 5 setup guide",
        },
    ]

    main_html = f"""
<section class="cgr-hero-band">
  <div class="cgr-hero-inner">
    <div>
      <p class="cgr-hero-kicker">
        <span class="cgr-hero-tag">Unofficial Fan Wiki</span>
        <span class="cgr-hero-status">PC &amp; macOS (Steam) · $14.99 ($11.99 sale) · {esc(data['patch_version'])} · Updated {esc(data['updated'])}</span>
      </p>
      <h1>{esc(page['h1'])}</h1>
      <p class="cgr-hero-lead">Practical workbench references for Parasol Corp's retro cartridge restoration sim: all {counts['tools_count']} tools, Dec 25 default-branch rotation gizmo hotfix &amp; Beta disassembly rules, {counts['rarity_count']} rarity tiers and {counts['shelf_stat_count']} shelf bonuses, all {counts['ach_count']} Steam achievements, and verified Steam Deck Playable details.</p>
      <div class="cgr-hero-actions">
        <a class="cgr-btn-primary" href="/{SECTION}/tools-cleaning/">Tools &amp; Disassembly</a>
        <a class="cgr-btn-secondary" href="/{SECTION}/achievements/">All {counts['ach_count']} Achievements</a>
      </div>
      <div class="cgr-stat-ribbon" aria-label="Key Cozy Game Restoration facts">
        <div class="cgr-stat-tile"><strong>{data['catalog_titles']} / {data['catalog_variants']}</strong><span>Titles &amp; PAL/NTSC carts</span></div>
        <div class="cgr-stat-tile"><strong>{counts['console_count']} Consoles</strong><span>Carts &amp; optical discs</span></div>
        <div class="cgr-stat-tile"><strong>{counts['ach_count']} Steam</strong><span>Verified achievements</span></div>
        <div class="cgr-stat-tile"><strong>{counts['tools_count']} Tools</strong><span>Incl. Beta Screwdriver (9)</span></div>
      </div>
    </div>
    <div class="cgr-hero-frame">
      {img_tag('/assets/cozy-game-restoration/promo/hero-workbench.webp', 'Golden Super16 Story Of Hats Hourglass cartridge being restored with a cotton tip on the sunny wooden workbench', loading='eager')}
      <div class="cgr-hero-rarity-strip" aria-label="Five in-game rarity tiers">{rarity_strip}</div>
    </div>
  </div>
</section>

<div class="cgr-hub-shell">
  <section id="guides" data-hub-entries="true" aria-labelledby="guides-heading">
    <h2 id="guides-heading">Workbench Guides &amp; Databases</h2>
    <div class="cgr-bento-grid">{"".join(entries_html)}</div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section id="patch-preview" aria-labelledby="patch-preview-heading">
    <h2 id="patch-preview-heading">Dec 25 Patch Snapshot &amp; Retro Console Index</h2>
    <div class="cgr-preview-split">
      <div class="cgr-preview-panel">
        <h3>Latest Official Patch Notes ({esc(data['patch_short'])})</h3>
        <ul class="cgr-patch-list">{patch_items}</ul>
        <p style="margin:12px 0 0;font-size:0.9rem;">Need the 5-step Steam beta opt-in, save compatibility rules, screwdriver hotkey, and 50% unassembled penalty? Jump to <a href="/{SECTION}/tools-cleaning/#disassembly">Cartridge Disassembly &amp; Beta Branch Rollback</a>.</p>
      </div>
      <div class="cgr-preview-panel">
        <h3>All {counts['console_count']} Fictional Retro Consoles</h3>
        <div class="cgr-console-pills">{console_pills}</div>
        <p style="margin:0;font-size:0.88rem;color:#58483a;">Includes {data['catalog_titles']} unique titles across PAL and NTSC regions ({data['catalog_variants']} total collectible variants) and {esc(data['quest_count_label'])} calendar decoration quests. Official store listing: <a href="https://store.steampowered.com/app/3581230/Cozy_Game_Restoration/" rel="noopener noreferrer" target="_blank">Steam AppID 3581230</a>.</p>
      </div>
    </div>
  </section>

  <section id="latest-updates" aria-labelledby="updates-heading">
    <h2 id="updates-heading">Latest Guide Updates</h2>
    <div class="cgr-updates-grid">{updates_html}</div>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section id="quick-loop" class="cgr-prose" aria-labelledby="loop-heading">
    <h2 id="loop-heading">Core Restoration Loop &amp; Controls at a Glance</h2>
    <p>Every workday in Cozy Game Restoration follows a zero-timer loop: unwrap sealed mystery parcels on your workbench, peel stickers and remove four graded grime layers (<strong>Dirt</strong>, <strong>Stickers</strong>, <strong>Ink &amp; Adhesive</strong>, and <strong>Scratches</strong>), then either display the restored copy on your shelf for passive tool/economy multipliers or sell duplicates to fund upgrades and higher-rarity deliveries. Official details are published on the <a href="https://cozygamerestoration.com/" rel="noopener noreferrer" target="_blank">Cozy Game Restoration website</a>.</p>
    <div class="cgr-table-wrap">
      <table>
        <thead>
          <tr><th>Action</th><th>Keyboard / Mouse Control</th><th>Controller / Steam Deck</th></tr>
        </thead>
        <tbody>
          <tr><td><strong>Pan, Zoom &amp; Rotate</strong></td><td>WASD to pan; Shift + W/S or scroll wheel to zoom; click rotation gizmo arrow to spin 90&deg; (Dec 25 default branch)</td><td>L1 pan toggle (fixed in Demo Update 2) &amp; sticks</td></tr>
          <tr><td><strong>Cycle Tools</strong></td><td>Z key to cycle; Key 9 jumps directly to Screwdriver (Steam beta branch, Patch 1.07)</td><td>D-pad Up / Down to cycle tools</td></tr>
          <tr><td><strong>Continuous Clean Toggle</strong></td><td>TAB key (also toggleable in Options / Accessibility)</td><td>Square (PlayStation) / X (Xbox)</td></tr>
          <tr><td><strong>Clean Saturated Tool</strong></td><td>Swipe grey Cotton Tip or flashing Toothbrush on yellow sponge</td><td>Move cursor to upper-right sponge tray</td></tr>
          <tr><td><strong>End Workday / Wallpaper</strong></td><td>Click top-right Door icon to end day; paintbrush under shelf for wallpaper</td><td>Navigate HUD icons with controller cursor</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  {render_faq_block(faqs, 'Cozy Game Restoration FAQ')}
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
</div>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[faq_schema(SITE + route_for(""), faqs)],
        extra_css=[hub_css],
        include_ads=True,
    )


def build_tools(data: dict, counts: dict[str, int], page: dict) -> str:
    tool_rows = "".join(
        f'<tr><td><strong>{t["slot"]}</strong></td><td><strong>{esc(t["name"])}</strong></td>'
        f'<td>{esc(t["hotkey"])}</td><td>{esc(t["best_for"])}</td><td>{esc(t["maintenance"])}</td></tr>'
        for t in data["tools"]
    )
    faqs = [
        {
            "q": "How do you get rid of scratches on cartridges and discs?",
            "a": "Select Polish (toolbar slot 7), apply it over the scratched surface, and scrub with a clean Cotton Tip or Toothbrush. On GameFriend cartridges and optical discs (GreyBox1 and Nebula), sweep with the UV Torch or UV Lamp afterward to catch thin scratches near corners and inner rings.",
        },
        {
            "q": "Can you upgrade tools in Cozy Game Restoration?",
            "a": "Yes. The November 26 Tools Store update added 4 unlockable Cotton Tip and Brush variants inside the Booklet's Tools tab (for example, the official Tools tab preview shows Cotton Tip Deep Clean at LVL2: $50.00). Each tool trades off Cleaning Power, Capacity, and Surface Area, and shelf bonuses multiply those base bars in green.",
        },
        {
            "q": "What is the hotkey for the Screwdriver, and how do you clean internal chipsets?",
            "a": "On the Steam public beta branch (Patch 1.07), the Screwdriver is bound to key 9. Unscrew the rear casing to reveal the PCB chipset, then use Polish on metal Corrosion and Isopropyl solvent on liquid Leaks. Always re-assemble the shell before saving or shelving to avoid the 50% value penalty.",
        },
        {
            "q": "Where did Cartridge Disassembly and the Screwdriver go on December 24?",
            "a": "On December 24, 2026, developer Adam rolled back the default Steam branch to outside-the-cart cleaning only and moved Cartridge Disassembly to a public beta branch (and updated the Dec 21 announcement on Dec 25 to reflect Beta Branch status). Opt in via Steam Library -> Cog -> Properties -> Game Versions & Betas -> beta; saves remain cross-compatible in both directions. Note that the Dec 25 default-branch minor bugfix (easier rotation gizmo handles with click-arrow 90-degree spins and Galaxis16 side-peg liquid masks) does not apply its gizmo update to the beta branch yet and will sync in the new year.",
        },
    ]

    main_html = f"""
<nav class="cgr-breadcrumb" aria-label="Breadcrumb">
  <a href="/{SECTION}/">Cozy Game Restoration</a><span>&rsaquo;</span>
  <span>Tools, Scratches &amp; Disassembly</span>
</nav>
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-red">{esc(data['patch_version'])}</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · All {counts['tools_count']} workbench tools + Tools Store &amp; Disassembly</span>
</p>
<h1>{esc(page['h1'])}</h1>

<div class="cgr-answer-box">
  <p><strong>Match the tool to the grime layer:</strong> <strong>Heat Gun + Tweezers</strong> for stickers, <strong>Isopropyl</strong> for ink, glue, and PCB leaks, and <strong>Polish</strong> for scratches and metal corrosion. Unlock 4 Tools Store variants in the <strong>Booklet &rarr; Tools tab</strong>. As of <strong>December 25, 2026</strong>, the default Steam branch runs outside-only cleaning plus a minor hotfix (easier rotation gizmo handles with click-arrow <strong>90&deg; spins</strong> and a Galaxis16 side-peg liquid mask fix), while Cartridge Disassembly and the <strong>Screwdriver (key 9)</strong> live on Steam's public <strong><code>beta</code></strong> branch with cross-compatible saves (the gizmo change syncs to <code>beta</code> in the new year).</p>
</div>

<div class="cgr-table-wrap">
  <table>
    <thead>
      <tr><th>Problem Layer</th><th>Best Tool Pairing</th><th>Key Tip</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>Scratches &amp; Corrosion</strong></td><td>Polish (slot 7) + Brush / Cotton Tip</td><td>Scan with UV Torch or UV Lamp for hairline scuffs</td></tr>
      <tr><td><strong>Ink, Glue &amp; PCB Leaks</strong></td><td>Isopropyl (slot 8) + Toothbrush / Cotton Tip</td><td>Wipe grey Cotton Tip or flashing Brush on yellow sponge</td></tr>
      <tr><td><strong>Stickers &amp; Disassembly</strong></td><td>Heat Gun + Tweezers / Screwdriver (key 9)</td><td>Always re-assemble screws to avoid the 50% value penalty</td></tr>
    </tbody>
  </table>
</div>

<section id="all-tools">
  <h2>All {counts['tools_count']} Workbench Tools &amp; Shortcuts</h2>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Slot</th><th>Tool</th><th>Shortcut</th><th>Best Used For</th><th>Maintenance &amp; Key Tip</th></tr>
      </thead>
      <tbody>{tool_rows}</tbody>
    </table>
  </div>
</section>

<nav class="cgr-toc" aria-label="On this page">
  <a href="#scratches-99">Fix Scratches &amp; 99% Stuck</a>
  <a href="#tools-store">Tools Store Upgrades</a>
  <a href="#disassembly">Screwdriver &amp; Disassembly</a>
  <a href="#sticker-order">Recommended Clean Order</a>
  <a href="#faq">FAQ</a>
</nav>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="scratches-99" class="cgr-prose">
  <h2>How to Fix Scratches &amp; Escape 95–99% Cleaning Locks</h2>
  <p>Scratches are the single most common reason a clean stalls below S-rank. Unlike loose dust, wiping a scratched shell or optical disc with a bare Cotton Tip barely moves the Scratches bar. Follow this exact sequence:</p>
  <ol>
    <li><strong>Clear dirt, stickers, and glue first</strong> so debris does not mask thin scuff lines underneath.</li>
    <li><strong>Switch to Polish (slot 7)</strong> and coat scratched regions on plastic shells, GameFriend cartridges, or GreyBox1 / Nebula discs.</li>
    <li><strong>Buff with a specialized Brush or Cotton Tip</strong>, watching the Cleaning Power &rarr; Scratches bar in the Booklet Tools tab (switching tools mid-clean is intended for heavy scratches).</li>
    <li><strong>Sweep with UV Torch (slot 6) or UV Lamp</strong>: the UV Torch leaves a glowing trail (~10 seconds base, extended by shelf Power bonuses), while the early-game <strong>UV Lamp unlock</strong> (added Dec 21) permanently illuminates a selected layer such as Dirt or Scratches.</li>
    <li><strong>Verify all four layers reach 99%+</strong>: Autocomplete only triggers when <em>every</em> layer (Dirt, Stickers, Ink &amp; Adhesive, and Scratches) hits 99% or higher—if you prefer full manual control, toggle Autocomplete in Accessibility settings.</li>
    <li><strong>Wipe away excess liquid and zoom out</strong>: rotate the cartridge fully to inspect edges, recessed Super16 slots, and Galaxis16 side fins, and always dab off leftover solvent or polish before finishing.</li>
  </ol>
  <div class="cgr-media-pair">
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/tweezers-stickers-super16.webp', 'Tweezers peeling a barcode sticker off a golden Super16 Story Of Hats cartridge next to the yellow sponge and green bin', loading='eager')}
      <figcaption>Peel layered stickers cleanly with Tweezers (slot 2) after warming stubborn decals with the Heat Gun.</figcaption>
    </figure>
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/toothbrush-marker-grooves.webp', 'Purple and white toothbrush scrubbing marker ink and edge grooves on a Super Good Boys Super16 cartridge', loading='lazy')}
      <figcaption>Use the Patch 4-buffed Toothbrush (slot 4) for marker ink, seams, and cartridge ridges; wipe on the yellow sponge when the back flashes.</figcaption>
    </figure>
  </div>
</section>

<section id="tools-store" class="cgr-prose">
  <h2>Tools Store Upgrades &amp; Stat Bars (Power, Capacity, Surface Area)</h2>
  <p>Introduced in the November 26 Tools Store update, the Booklet's Tools tab lets you purchase and equip <strong>4 unlockable variants</strong> across Cotton Tips and Brushes using a balanced trade-off design rather than one strictly dominant endgame tool. Each tool displays three core stats:</p>
  <ul>
    <li><strong>Cleaning Power (split into 3 sub-bars):</strong> Separate ratings for <em>Dirt</em>, <em>Ink &amp; Adhesive</em>, and <em>Scratches</em>. Brushes specialize in Ink &amp; Adhesive and gain stronger scaling as your display shelf grows.</li>
    <li><strong>Capacity:</strong> How much grime a tool absorbs before turning grey or flashing and requiring a wipe on the yellow sponge.</li>
    <li><strong>Surface Area:</strong> The physical contact footprint per stroke—narrow deep-clean tips reach tight seams, while wide sponge heads clear broad flat shells rapidly.</li>
  </ul>
  <p>Yellow segments represent the tool's base stat, while <strong>green extensions show your active shelf multiplier</strong>. Because shelves multiply base values, stacking Surface Area bonuses on your <a href="/{SECTION}/shelves-rarity-money/">collection shelves</a> produces a dramatic green boost on wide sponge tools.</p>
  <div class="cgr-media-pair">
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/tools-store-deep-clean.webp', 'Booklet Tools Store interface displaying Cotton Tip Deep Clean with yellow base and green shelf bonus bars and LVL2 $50.00 upgrade button', loading='lazy')}
      <figcaption>Booklet Tools tab showing Cotton Tip Deep Clean with split Cleaning Power bars and LVL2 upgrade cost ($50.00 in-game example).</figcaption>
    </figure>
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/tools-store-shelf-green-bar.webp', 'Wide sponge cleaning tool in the Tools Store showing a large green shelf-bonus multiplier stacked on top of its yellow Surface Area bar', loading='lazy')}
      <figcaption>Wide sponge tool demonstrating how green shelf multipliers stack disproportionately onto high base Surface Area.</figcaption>
    </figure>
  </div>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="disassembly" class="cgr-prose">
  <h2>Full Cartridge Disassembly, Screwdriver (Key 9) &amp; Dec 24–25 Branch Split</h2>
  <div class="cgr-callout">
    <strong>Live Branch Split (Updated December 25, 2026):</strong> Per the <a href="https://store.steampowered.com/app/3581230/Cozy_Game_Restoration/" rel="noopener noreferrer" target="_blank">official Steam announcements</a>, the <strong>default branch</strong> runs outside-only cleaning and received a <strong>December 25 minor bugfix</strong> fixing Galaxis16 side-peg liquid masks and making rotation gizmo handles easier to grab (with click-arrow <strong>90&deg; spins</strong>). <strong>Full Cartridge Disassembly (Patch 1.07)</strong> lives on Steam's public <strong><code>beta</code></strong> branch (the original Dec 21 announcement was also updated on Dec 25 to mark Beta Branch availability). Note that the <code>beta</code> branch does <em>not</em> include the Dec 25 gizmo rotation update yet—developer Adam plans to sync features in the new year. <strong>Save data is compatible between both branches</strong>, with automatic backup if a mismatch occurs.
  </div>
  <h3>How to Enable the Cartridge Disassembly Beta Branch on Steam</h3>
  <ol>
    <li>Open <strong>Cozy Game Restoration</strong> in your Steam Library and click the <strong>cog (Manage) icon</strong>.</li>
    <li>Select <strong>Properties</strong> from the menu.</li>
    <li>Open the <strong>Game Versions &amp; Betas</strong> tab.</li>
    <li>Select the <strong><code>beta</code></strong> branch from the dropdown. If <code>beta</code> does not appear right away, restart the Steam client on PC/Mac—or put your Steam Deck to sleep and wake it up again to refresh branch metadata.</li>
    <li>Let Steam download the beta build and launch. You can revert to the default branch at any time without losing your save progress.</li>
  </ol>
  <p>Once you opt into the <strong><code>beta</code></strong> branch, the <strong>Screwdriver (slot 9, hotkey 9)</strong> is unlocked immediately with no extra purchase:</p>
  <ol>
    <li><strong>Unscrew the rear casing:</strong> Select Screwdriver (press <strong>9</strong>), remove the back screws, and use the <strong>Hand tool</strong> to separate the front shell, back shell, and internal PCB chipset.</li>
    <li><strong>Match the right chemical to internal damage:</strong> Every game seed generates a region-consistent chipset layout, while dirt, corrosion, and leaks roll per copy. Use <strong>Polish</strong> to remove <em>metal Corrosion</em> and <strong>Isopropyl</strong> to clear <em>liquid Leaks</em>. Rarer cartridges carry thicker internal grime that saturates tools quickly.</li>
    <li><strong>Toggle UV Lamp if stuck on internal dirt:</strong> The early-game UV Lamp highlights remaining grime across interior shell plastics and PCB boards (Patch 1.07 also softened final-percent calculations to eliminate pixel hunting).</li>
    <li><strong>Always re-assemble before saving or leaving:</strong> Saving or exiting mid-clean while a cartridge is disassembled applies a <strong>50% value debuff</strong> and blocks shelf placement—any shelved cartridge left unassembled is automatically removed from the shelf.</li>
  </ol>
  <div class="cgr-media-pair">
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/disassembly-screwdriver.webp', 'Orange screwdriver removing a rear screw from a black SEGUL cartridge with all 9 toolbar icons visible on the left', loading='lazy')}
      <figcaption>Screwdriver (slot 9 / key 9) opening a rear shell screw with the Assembly percentage tracker visible on the right.</figcaption>
    </figure>
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/disassembly-chipset-internals.webp', 'Disassembled red Cauldron Creatures GameFriend cartridge laid out into PCB chipset, rear shell, and front shell on the workbench', loading='lazy')}
      <figcaption>Disassembled GameFriend cartridge exposing its internal PCB—use Polish for metal corrosion and Isopropyl for leaks.</figcaption>
    </figure>
  </div>
  <figure class="cgr-figure">
    {img_tag('/assets/cozy-game-restoration/frames/uv-lamp-upgrade.webp', 'UV Lamp active in UV Dirt mode illuminating hidden grime patches across an opened cartridge shell and green circuit board', loading='lazy')}
    <figcaption>UV Lamp upgrade in UV: DIRT mode highlighting stubborn interior grime before reassembly.</figcaption>
  </figure>
</section>

<section id="sticker-order" class="cgr-prose">
  <h2>Fastest S-Rank Restoration Order (Step-by-Step)</h2>
  <ol>
    <li><strong>Sweep loose peanuts:</strong> Clear blocking packing peanuts with the Heat Gun or feed them to the green Bin-osaur bin (also builds <a href="/{SECTION}/achievements/#ach-bio-degradable">Bio Degradable &amp; Om nom</a>).</li>
    <li><strong>Heat + Peel stickers:</strong> Briefly warm heavy StickerBomb decals with the Heat Gun, then lift corners with Tweezers.</li>
    <li><strong>Dry-brush broad dirt &amp; grooves:</strong> Use a wide Cotton Tip on flat areas and the Toothbrush on cartridge seams and Galaxis16 fins, wiping on the yellow sponge as soon as they turn grey or flash.</li>
    <li><strong>Dissolve ink &amp; adhesive:</strong> Apply Isopropyl solvent over marker scribbles and sticker glue, then lift cleanly with a Brush or fresh Cotton Tip.</li>
    <li><strong>Polish scratches &amp; UV scan:</strong> Apply Polish to scuffs and disc rings, scan both faces with UV Torch / UV Lamp, and re-assemble any opened screws before confirming restoration.</li>
  </ol>
  <figure class="cgr-figure">
    {img_tag('/assets/cozy-game-restoration/frames/cotton-tip-label-grime.webp', 'Cotton tip lifting thick grime off the golden Super16 Story Of Hats label during early restoration', loading='lazy')}
    <figcaption>Working one face systematically with a clean Cotton Tip prevents smearing dirt back across finished artwork.</figcaption>
  </figure>
</section>

{render_faq_block(faqs, 'Tools & Disassembly FAQ')}
{render_related(data, page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_shelves(data: dict, counts: dict[str, int], page: dict) -> str:
    rarity_rows = "".join(
        f'<tr><td><span class="cgr-badge {esc(r["css"])}">{esc(r["tier"])}</span></td>'
        f'<td>{esc(r["unlock_note"])}</td><td>{esc(r["cleaning_profile"])}</td></tr>'
        for r in data["rarities"]
    )
    stat_rows = "".join(
        f'<tr><td><strong>{esc(s["stat"])}</strong></td><td>{esc(s["group"])}</td><td>{esc(s["effect"])}</td></tr>'
        for s in data["shelf_stats"]
    )
    faqs = [
        {
            "q": "How do you increase rarity and get Rare or Legendary games?",
            "a": "Unlock additional shelf slots and place your highest-rarity cleaned cartridges onto the display shelves. Check the Tomorrow's Rarity panel on the right side of the collection room while hovering over cartridges—since Patch v1.02, breaking into Rare tiers no longer requires three full shelf unlocks.",
        },
        {
            "q": "How do you change wallpaper and add furniture to the collection room?",
            "a": "Click the small paintbrush icon directly underneath the display shelf on the right side to open wallpaper customization. To place posters, plants, or furniture unlocked from quests, click the circular mounting dots around the walls and desk.",
        },
        {
            "q": "How do you end the day and get new mystery parcels?",
            "a": "Click the door exit icon in the upper-right corner of the collection room HUD. Ending the day advances the in-game calendar, updates weather price modifiers, and delivers fresh mystery parcels to your doorstep based on Tomorrow's Rarity odds.",
        },
        {
            "q": "How do you check which games are duplicates before selling?",
            "a": "Open the Booklet inventory icon (changed from a backpack to a book icon in Patch 3) and use the built-in filters to sort by ID, Rarity, Genre, Duplicates, On Shelf Status, or Cleaning Rank. Patch 1.07 also fixed duplicate flags so selling a spare immediately updates remaining copies.",
        },
    ]

    main_html = f"""
<nav class="cgr-breadcrumb" aria-label="Breadcrumb">
  <a href="/{SECTION}/">Cozy Game Restoration</a><span>&rsaquo;</span>
  <span>Rarity, Shelves, Money &amp; Room</span>
</nav>
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-wood">Progression &amp; Economy</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · {counts['rarity_count']} Rarity Tiers · {counts['shelf_stat_count']} Shelf Bonuses</span>
</p>
<h1>{esc(page['h1'])}</h1>

<div class="cgr-answer-box">
  <p><strong>Shelves drive both Tomorrow's Rarity and tool multipliers:</strong> place your highest-rarity games on shelves with <strong>2+ same-genre neighbors</strong>, click the <strong>small paintbrush icon below the right side of the shelf</strong> to change wallpaper, and click the <strong>top-right Door icon</strong> to end the day.</p>
</div>

<figure class="cgr-figure cgr-lead-figure">
  {img_tag('/assets/cozy-game-restoration/frames/shelf-bonuses-rarity-room.webp', 'Collection room shelf display with Tomorrow Rarity five tiers and 11 active shelf multipliers on the right, weather modifiers top-left, and top-right HUD icons', loading='eager')}
  <figcaption>In-game collection room example showing Tomorrow's Rarity (5 tiers), all 11 active shelf multipliers, weather price modifiers (top-left), and HUD icons (paintbrush below the right shelf edge; door exit top-right). Patch v1.02 later removed the cosmetic Collection Value readout at bottom-right.</figcaption>
</figure>

<section id="rarity-tiers" class="cgr-prose">
  <h2>All {counts['rarity_count']} Rarity Tiers &amp; How to Unlock Rare / Legendary Drops</h2>
  <nav class="cgr-toc" aria-label="On this page">
    <a href="#rarity-tiers">{counts['rarity_count']} Rarity Tiers</a>
    <a href="#shelf-bonuses">{counts['shelf_stat_count']} Shelf Bonuses</a>
    <a href="#money-weather">Money &amp; Weather Loops</a>
    <a href="#room-controls">Wallpaper, Furniture &amp; End Day</a>
    <a href="#faq">FAQ</a>
  </nav>
  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
  <p>Unlike pure RNG loot boxes, incoming parcel rarities in Cozy Game Restoration are visibly governed by the <strong>Tomorrow's Rarity</strong> breakdown on the right side of your shelf screen. Patch v1.02 rebalanced this progression so you break into <strong>RARE</strong> drops much earlier without needing three completely unlocked shelves, and added live hover previews showing exactly how swapping a cartridge shifts your stats.</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Official Tier</th><th>How to Reach It</th><th>Cleaning &amp; Tool Impact</th></tr>
      </thead>
      <tbody>{rarity_rows}</tbody>
    </table>
  </div>
  <p><strong>Practical rarity climb:</strong> Replace <em>Regular</em> shelf copies with <em>Uncommon</em> games as soon as you restore them, unlock new shelf slots whenever cash allows, and prioritize cartridges that contribute <strong>RARITY</strong> percentage on hover. Once you reach Rare and Epic tiers, grab the early-game UV Lamp and higher-capacity tools from our <a href="/{SECTION}/tools-cleaning/#tools-store">Tools Store guide</a> so thicker grime does not slow your sessions.</p>
</section>

<section id="shelf-bonuses" class="cgr-prose">
  <h2>All {counts['shelf_stat_count']} Shelf Bonuses &amp; Same-Genre Adjacency Combos</h2>
  <p>Placing restored games on your shelves does far more than display them—every shelf slot feeds into <strong>{counts['shelf_stat_count']} active multipliers</strong>. To maximize output, group <strong>two or more games of the same genre side-by-side</strong> on the same shelf row to activate genre adjacency bonuses, and watch the hover popup confirm how connections change your totals.</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Shelf Stat</th><th>Category</th><th>Gameplay Effect</th></tr>
      </thead>
      <tbody>{stat_rows}</tbody>
    </table>
  </div>
  <p><strong>Pro tip for fast tool scaling:</strong> Because <em>Capacity</em>, <em>Cleaning Power</em>, and <em>Surface Area</em> act as multipliers on your equipped tool's base bars (shown in green in the Booklet Tools tab), pairing a high Surface Area shelf layout with a wide sponge brush dramatically cuts per-cartridge cleaning time when grinding <a href="/{SECTION}/achievements/">Advanced Restorer (50 cleans) and Ultra (50 S-rank Legendaries)</a>.</p>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="money-weather" class="cgr-prose">
  <h2>How to Make Money Faster (Grades, Weather &amp; Duplicates)</h2>
  <ol>
    <li><strong>Avoid low grades on pricey parcels:</strong> An unfinished clean can sell below your purchase cost (in the official Nebula disc example below, a Grade D copy bought for $22.32 appraises at $20.09—a $2.23 loss). Pushing all four layers to 99%+ triggers Demo Patch 6 Autocomplete and maximizes your clean rating and profit margin.</li>
    <li><strong>Check the top-left weather forecast each day:</strong> Daily weather shifts genre purchase/sale modifiers (such as <code>+ADVENTURE GENRE PURCHASE PRICE</code> / <code>-FIGHTING GENRE PURCHASE PRICE</code>). Buy discounted genres when cheap and sell matching duplicates when market conditions favor them.</li>
    <li><strong>Stack Discount &amp; Console $ shelf bonuses:</strong> Reducing parcel cost via <em>Discount</em> while boosting <em>SUPER16 $ / GREYBOX1 $ / NEBULA $</em> compounds profit on every daily batch.</li>
    <li><strong>Sell duplicates safely with inventory filters:</strong> Open the Booklet inventory screen and filter by <strong>Duplicates</strong> + <strong>On Shelf Status</strong> + <strong>Cleaning Rank</strong> so you only sell lower-grade spares while keeping your highest-rarity copy for shelf bonuses and Dex progress. Note that Patch 3 fixed the Dex so sold games stay registered permanently.</li>
  </ol>
  <div class="cgr-media-pair">
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/restoration-grade-nebula-disc.webp', 'Game Restored summary screen for Fireball Spam + AirJumping III showing Dirt, Stickers, Ink and Scratches percentages, Grade D stamp, and $22.32 purchase price versus $20.09 market value', loading='lazy')}
      <figcaption>Restoration summary example: incomplete cleaning (Grade D) drops market value below the parcel's purchase price.</figcaption>
    </figure>
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/mystery-parcel-unboxing.webp', 'Sealed cardboard mystery parcel with blue Rare sticker and boxing-glove icon label on the sunny desk during tape peeling', loading='lazy')}
      <figcaption>Mystery parcels show exterior rarity tags (such as the blue Rare sticker) and icon decals before unboxing.</figcaption>
    </figure>
  </div>
</section>

<section id="room-controls" class="cgr-prose">
  <h2>How to Change Wallpaper, Place Furniture &amp; End the Day</h2>
  <p>Several room controls sit quietly on the minimalist HUD and are easy to miss during your first hour:</p>
  <div class="cgr-card-grid">
    <div class="cgr-card">
      <h3>Change Wallpaper</h3>
      <p>In the collection room, look directly <strong>underneath the bottom display shelf on the right side</strong> for a small <strong>paintbrush icon</strong>. Click it to swap unlocked wall styles.</p>
    </div>
    <div class="cgr-card">
      <h3>Add Furniture, Plants &amp; Posters</h3>
      <p>Complete calendar and collection quests (over 300 quests such as holding 4 sci-fi games on a target date) to open gift boxes, then click the <strong>grey placement dots</strong> on the walls and desk to equip decorations.</p>
    </div>
    <div class="cgr-card">
      <h3>End the Day (Next Day)</h3>
      <p>Click the <strong>Door / Exit icon</strong> in the top-right corner of the room HUD to close out the workday, advance the calendar, and spawn tomorrow's parcel deliveries.</p>
    </div>
    <div class="cgr-card">
      <h3>Adjust Lighting &amp; Open Booklet</h3>
      <p>Drag the <strong>sun slider</strong> on the top bar to change afternoon sunlight angles across your shelves, and click the <strong>Book icon</strong> (updated from a backpack in Patch 3) to access your Dex, inventory filters, and Tools Store.</p>
    </div>
  </div>
</section>

{render_faq_block(faqs, 'Shelves, Rarity & Room FAQ')}
{render_related(data, page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_achievements(data: dict, counts: dict[str, int], page: dict) -> str:
    filter_js = f"/assets/{SECTION}/achievements-filter.js?v={asset_ver(f'assets/{SECTION}/achievements-filter.js')}"
    cat_labels = {
        "cleaning": "Cleaning",
        "economy": "Economy",
        "console-sets": "Console Sets",
        "lore": "Lore Notes",
        "grinding": "Workspace Grind",
        "endgame": "Endgame & 100%",
    }
    rows = []
    for a in data["achievements"]:
        icon_html = img_tag(a["icon"], "", loading="lazy", cls="cgr-ach-icon", force_w=44, force_h=44)
        rows.append(
            f'<tr id="ach-{esc(a["slug"])}" data-slug="{esc(a["slug"])}" '
            f'data-category="{esc(a["category"])}" data-rate="{a["global_percent"]:.2f}" '
            f'data-name="{esc(a["name"])}" data-order="{a["order"]}">'
            f'<td><div class="cgr-ach-cell">{icon_html}<strong>{esc(a["name"])}</strong></div></td>'
            f'<td>{esc(a["description"])}</td>'
            f'<td><span class="cgr-badge cgr-rarity-regular">{esc(cat_labels[a["category"]])}</span></td>'
            f'<td><strong>{a["global_percent"]:.2f}%</strong></td>'
            f'<td>{esc(a["tip"])}</td>'
            "</tr>"
        )

    faqs = [
        {
            "q": "How many achievements are in Cozy Game Restoration?",
            "a": f"Cozy Game Restoration has exactly {counts['ach_count']} official Steam achievements, introduced in Patch v1.02 on November 9, 2026. Progress completed before v1.02 unlocks retroactively when you load your save.",
        },
        {
            "q": "How do you unlock Bio Degradable (Destroy 1000 peanuts)?",
            "a": "Mystery parcels spill packing peanuts across your workbench every time you unbox a game. Use the Heat Gun to sweep peanuts around and feed or destroy them during every parcel opening rather than ignoring them so you build toward 1,000 steadily across a 108-game run.",
        },
        {
            "q": "What counts toward the Om nom (Feed 250 items to the bin) achievement?",
            "a": "Drag peeled price stickers, torn tape strips, wrapping scraps, and loose packing peanuts into the green toothed Bin-osaur bin in the upper-right workspace. The bin plays a chomping audio cue each time it eats an item.",
        },
        {
            "q": "What is the rarest achievement in Cozy Game Restoration?",
            "a": "Ultra (collect 50 Legendary games with an S-rank clean) is the rarest achievement at 0.30% global Steam completion as of December 23, 2026, followed by the 108-game Prestige completion (0.80%) and individual console full-set achievements (0.80%–1.40%).",
        },
    ]

    main_html = f"""
<nav class="cgr-breadcrumb" aria-label="Breadcrumb">
  <a href="/{SECTION}/">Cozy Game Restoration</a><span>&rsaquo;</span>
  <span>Achievements &amp; 100% Guide</span>
</nav>
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-red">All {counts['ach_count']} Steam Achievements</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · Steam global unlock snapshot (Dec 23, 2026)</span>
</p>
<h1>{esc(page['h1'])}</h1>

<div class="cgr-answer-box">
  <p><strong>Cozy Game Restoration features {counts['ach_count']} Steam achievements (added in Patch v1.02)</strong> spanning cleaning milestones ({counts['ach_cleaning']}), sales ({counts['ach_economy']}), {counts['ach_console_sets']} full console sets, {counts['ach_lore']} story-note chains (<em>Echoes from the past</em>), {counts['ach_grinding']} workspace grinds (<em>Bio Degradable</em> &amp; <em>Om nom</em>), and {counts['ach_endgame']} endgame targets (<em>Legendary</em>, <em>Prestige</em>, and <em>Ultra</em>).</p>
</div>

<section id="all-achievements">
<h2>Filter All {counts['ach_count']} Steam Achievements</h2>
<div class="cgr-filter-bar" role="region" aria-label="Filter Cozy Game Restoration achievements">
  <div class="cgr-filter-field">
    <label for="cgr-ach-search">Search achievement name, console, or requirement</label>
    <input id="cgr-ach-search" type="search" placeholder="e.g. peanuts, Super16, Ultra, Echoes, bin, 50...">
  </div>
  <div class="cgr-filter-field">
    <label for="cgr-ach-sort">Sort order</label>
    <select id="cgr-ach-sort">
      <option value="rate-desc">Most unlocked first (Global %)</option>
      <option value="rate-asc">Rarest first (Global %)</option>
      <option value="order">Official Steam order (1–{counts['ach_count']})</option>
      <option value="name">Title (A–Z)</option>
    </select>
  </div>
  <button id="cgr-ach-reset" type="button" class="cgr-filter-reset">Reset</button>
</div>

<div class="cgr-chip-bar" role="group" aria-label="Filter achievements by category">
  <button type="button" class="cgr-chip is-active" data-ach-filter="all" aria-pressed="true">All ({counts['ach_count']})</button>
  <button type="button" class="cgr-chip" data-ach-filter="cleaning" aria-pressed="false">Cleaning ({counts['ach_cleaning']})</button>
  <button type="button" class="cgr-chip" data-ach-filter="economy" aria-pressed="false">Economy ({counts['ach_economy']})</button>
  <button type="button" class="cgr-chip" data-ach-filter="console-sets" aria-pressed="false">Console Sets ({counts['ach_console_sets']})</button>
  <button type="button" class="cgr-chip" data-ach-filter="lore" aria-pressed="false">Lore Notes ({counts['ach_lore']})</button>
  <button type="button" class="cgr-chip" data-ach-filter="grinding" aria-pressed="false">Peanuts &amp; Bin ({counts['ach_grinding']})</button>
  <button type="button" class="cgr-chip" data-ach-filter="endgame" aria-pressed="false">Endgame ({counts['ach_endgame']})</button>
</div>

<p id="cgr-ach-count" class="cgr-filter-status" role="status" aria-live="polite">Showing {counts['ach_count']} of {counts['ach_count']} official Steam achievements.</p>
<div id="cgr-ach-empty" class="cgr-empty-state" hidden>
  <span>No achievements match your current search or category filter.</span>
  <button id="cgr-ach-empty-reset" type="button" class="cgr-filter-reset">Show all {counts['ach_count']}</button>
</div>

<p class="cgr-scroll-hint">Swipe table horizontally on mobile to view global Steam unlock percentages and completion tips.</p>
<div class="cgr-table-wrap">
  <table id="achievements-table">
    <thead>
      <tr><th>Achievement</th><th>Official Requirement</th><th>Category</th><th>Steam %</th><th>Fastest Unlock Strategy</th></tr>
    </thead>
    <tbody id="cgr-ach-tbody">{"".join(rows)}</tbody>
  </table>
</div>
</section>

<nav class="cgr-toc" aria-label="On this page">
  <a href="#grinding-tips">Bio Degradable &amp; Om nom</a>
  <a href="#lore-notes">Echoes from the Past</a>
  <a href="#endgame-100">Prestige &amp; Ultra S-Rank Route</a>
  <a href="#faq">FAQ</a>
</nav>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="grinding-tips" class="cgr-prose">
  <h2>How to Finish Bio Degradable (1,000 Peanuts) &amp; Om nom (250 Bin Items)</h2>
  <p>Two of the most searched achievements—<strong>Bio Degradable</strong> (12.80% unlocked) and <strong>Om nom</strong> (13.00% unlocked)—reward tidy unboxing habits rather than late-game luck:</p>
  <ul>
    <li><strong>Bio Degradable (Destroy 1000 peanuts):</strong> Packing peanuts spill from every delivered mystery parcel. Make a habit of clearing loose peanuts off the desk with the Heat Gun and disposing of them on every parcel rather than working around clutter; over 50–108 restorations, you will clear 1,000 naturally without dedicated grinding.</li>
    <li><strong>Om nom (Feed 250 items to the bin):</strong> Drop peeled price tags, StickerBomb strips, tape, and loose peanuts straight into the green toothed <strong>Bin-osaur</strong> bin in the upper-right workspace. Demo Patch 3 added audible crunch feedback whenever Bin-osaur eats packing peanuts, making it easy to verify each feed registers.</li>
  </ul>
  <figure class="cgr-figure">
    {img_tag('/assets/cozy-game-restoration/frames/achievements-v102-banner.webp', 'Official Cozy Game Restoration Steam post-game summary banner displaying Scrub scrub, Seasoned restorer, Goodbye, Advanced restorer, Legendary, and Off to a good home achievements', loading='lazy')}
    <figcaption>Official v1.02 Steam achievement showcase (static snapshot captured from Steam Web API on Dec 23, 2026).</figcaption>
  </figure>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="lore-notes" class="cgr-prose">
  <h2>Echoes from the Past 1.1–4.1 (Found Story Notes)</h2>
  <p>Four sequential achievements track assembling complete stories from handwritten notes tucked inside delivered parcels. Check inside every parcel flap after removing the cartridge so you never leave a stray note behind before closing the unboxing screen. Completion rates taper cleanly from <strong>12.80%</strong> (Story 1) to <strong>2.20%</strong> (Story 4).</p>
</section>

<section id="endgame-100" class="cgr-prose">
  <h2>100% Roadmap: All 6 Console Sets, Prestige (108) &amp; Ultra (50 S-Rank Legendaries)</h2>
  <ol>
    <li><strong>Push shelf Rarity first:</strong> Prioritize unlocking shelf slots and stacking high-rarity games to unlock <a href="/{SECTION}/shelves-rarity-money/#rarity-tiers">Rare, Epic, and Legendary parcel odds</a> as early as possible.</li>
    <li><strong>Track missing sets in the Dex:</strong> Use the Booklet Dex (which stays populated even after you sell duplicates and shows your highest-rarity best copy since Patch 1.07) to target missing <a href="/{SECTION}/consoles-collection/">Super16, Silicon64, Galaxis16, GreyBox1, GameFriend, and Nebula</a> titles for the 6 console set achievements and <strong>Prestige</strong> (all 108 unique titles).</li>
    <li><strong>Optimize for Ultra (0.30%):</strong> For 50 S-rank Legendary cleans, equip high-Power / high-Surface-Area tools from the <a href="/{SECTION}/tools-cleaning/#tools-store">Tools Store</a>, pair them with green shelf multipliers, and keep the UV Lamp unlocked so tiny Legendary corner scratches never knock a cart down to A-rank.</li>
  </ol>
</section>

{render_faq_block(faqs, 'Achievements FAQ')}
{render_related(data, page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        extra_scripts=[f'<script src="{filter_js}" defer></script>'],
        include_ads=True,
    )


def build_consoles(data: dict, counts: dict[str, int], page: dict) -> str:
    console_rows = "".join(
        f'<tr id="console-{esc(c["name"].lower())}"><td><strong>{esc(c["name"])}</strong></td>'
        f'<td>{esc(c["homage"])}</td><td>{esc(c["media"])}</td>'
        f'<td>{esc(c["achievement"])}</td><td>{esc(c["cleaning_quirk"])}</td></tr>'
        for c in data["consoles"]
    )
    faqs = [
        {
            "q": "How many total games and variants are in Cozy Game Restoration?",
            "a": f"The game includes {data['catalog_titles']} distinct retro-inspired titles across {counts['console_count']} fictional console families. Every title has both PAL and NTSC regional variants, bringing the full collectible pool to {data['catalog_variants']} distinct cartridge/disc variations across {counts['rarity_count']} rarity tiers.",
        },
        {
            "q": "Do sold games disappear from your Dex collection?",
            "a": "No. Patch 3 (November 12, 2026) fixed an early launch bug that removed sold cartridges from the Dex. Once restored, titles stay logged in your Dex permanently, and Patch 1.07 updated the Dex to display the best version of the highest rarity you own.",
        },
        {
            "q": "Which fictional consoles use discs instead of cartridges?",
            "a": "GreyBox1 (inspired by the PlayStation 1) and Nebula (inspired by the Sega Saturn) use optical discs rather than plastic cartridges. Discs emphasize Polish scratch removal and sticker adhesive cleanup instead of cartridge shell disassembly.",
        },
    ]

    main_html = f"""
<nav class="cgr-breadcrumb" aria-label="Breadcrumb">
  <a href="/{SECTION}/">Cozy Game Restoration</a><span>&rsaquo;</span>
  <span>Consoles, 108 Titles &amp; References</span>
</nav>
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-teal">{counts['console_count']} Retro Consoles · {data['catalog_titles']} Titles ({data['catalog_variants']} PAL/NTSC)</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · {esc(data['patch_version'])}</span>
</p>
<h1>{esc(page['h1'])}</h1>

<div class="cgr-answer-box">
  <p><strong>Cozy Game Restoration features {data['catalog_titles']} original homage titles (216 total PAL &amp; NTSC regional variants) split across {counts['console_count']} retro hardware families:</strong> four cartridge systems (<strong>Super16</strong>, <strong>Silicon64</strong>, <strong>Galaxis16</strong>, <strong>GameFriend</strong>) and two optical disc consoles (<strong>GreyBox1</strong>, <strong>Nebula</strong>). Completing each console family unlocks its dedicated Steam set achievement, and logging all {data['catalog_titles']} titles unlocks <em>Prestige</em>.</p>
</div>

<div class="cgr-table-wrap">
  <table>
    <thead>
      <tr><th>In-Game Console</th><th>Real-World Inspiration</th><th>Media Type</th><th>Set Achievement</th><th>Key Cleaning Quirk</th></tr>
    </thead>
    <tbody>{console_rows}</tbody>
  </table>
</div>

<nav class="cgr-toc" aria-label="On this page">
  <a href="#verified-references">Verified Retro References</a>
  <a href="#regional-dex">PAL/NTSC &amp; Dex Tracking</a>
  <a href="#console-cleaning">Cartridge vs Disc Care</a>
  <a href="#faq">FAQ</a>
</nav>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="verified-references" class="cgr-prose">
  <h2>Verified Classic Game References &amp; Parody Publishers</h2>
  <p>Every cartridge label blends 1980s–early 2000s nostalgia with playful parody publishers like <strong>Spagetto</strong> and <strong>SEGUL</strong>. Below are directly inspected titles visible across official workbench builds, showing how label jokes, shell colors, and regional codes mirror classic eras. Players on PC who prefer restoring authentic retro box art and real game titles can also swap the parody catalog using the <a href="/{SECTION}/mods/#best-mods">Real Games community mod</a>.</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>In-Game Title</th><th>Console &amp; Details</th><th>Classic Era Nod</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Story Of Hats: Hourglass</strong></td><td>Super16 · Gold metallic cartridge, 1991 Spagetto, USA &amp; NTSC-J labels</td><td>Gold Zelda-era cartridges paired with adventure-classic typography</td></tr>
        <tr><td><strong>Cauldron Creatures: Earth Version</strong></td><td>GameFriend · Red translucent/solid shell, &ldquo;LINK TO SPIRIT VERSION TO BIND ALL 150&rdquo;</td><td>Original 150-monster Game Boy Red/Blue dual-version RPGs</td></tr>
        <tr><td><strong>Fireball Spam + AirJumping III</strong></td><td>Nebula · 1998 PAL Fighting disc, SEGUL branding</td><td>Late-90s 2D arcade fighter ports on Sega Saturn</td></tr>
        <tr><td><strong>Terry Armwrap's Punch Fest!</strong></td><td>Super16 · Grey cartridge, Spagetto seal</td><td>Classic 8-bit/16-bit boxing titles like Punch-Out!!</td></tr>
        <tr><td><strong>Super Good Boys</strong></td><td>Super16 · Grey cartridge with cartoon canine hero cover</td><td>16-bit mascot platformers on SNES</td></tr>
      </tbody>
    </table>
  </div>
  <div class="cgr-media-pair">
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/gamefriend-cauldron-creatures.webp', 'Red GameFriend cartridge titled Cauldron Creatures Earth Version with Link to Spirit Version to Bind All 150 print', loading='eager')}
      <figcaption>GameFriend handheld homage: Cauldron Creatures Earth Version (&ldquo;Bind All 150&rdquo;).</figcaption>
    </figure>
    <figure class="cgr-figure">
      {img_tag('/assets/cozy-game-restoration/frames/super16-punch-fest-cart.webp', 'Grey Super16 cartridge Terry Armwrap Punch Fest being cleaned with a cotton tip on the workbench', loading='lazy')}
      <figcaption>Super16 grey shell example: Terry Armwrap's Punch Fest! with Spagetto seal and marker ink.</figcaption>
    </figure>
  </div>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="regional-dex" class="cgr-prose">
  <h2>How the 108-Title / 216-Variant Dex &amp; 300+ Quests Work</h2>
  <ul>
    <li><strong>PAL &amp; NTSC variants:</strong> Every one of the {data['catalog_titles']} titles can roll in regional variants (bringing total variations to {data['catalog_variants']}), complete with region-specific label stamps (such as <code>PRSL-AD-USA</code> vs <code>NTSC-J</code> / <code>PAL</code>) and consistent per-game PCB chipsets when disassembled.</li>
    <li><strong>Dex persistence (Patch 3 &amp; 1.07):</strong> Selling duplicates no longer erases Dex credit. As of Patch 1.07, the Dex highlights the best cleaned version of the highest rarity you own for each title, making it straightforward to audit missing entries toward the 6 <a href="/{SECTION}/achievements/?category=console-sets">Console Set achievements</a>.</li>
    <li><strong>300+ Calendar &amp; Genre Quests:</strong> Quests ask for shelf targets such as collecting three puzzle games or displaying four sci-fi games on a specific calendar date (for example, November 7), rewarding gift boxes full of posters, plants, and room cosmetics.</li>
  </ul>
</section>

<section id="console-cleaning" class="cgr-prose">
  <h2>Cartridge vs. Optical Disc Cleaning Differences</h2>
  <p>Because each console shape uses distinct geometry and shaders, adjust your tool pick by hardware family (see full breakdown in <a href="/{SECTION}/tools-cleaning/">Tools &amp; Disassembly</a>):</p>
  <ul>
    <li><strong>Galaxis16 &amp; Super16 cartridges:</strong> Use the Toothbrush along notched side fins and recessed finger grooves where wide Cotton Tips skip dirt. On December 25, 2026, a default-branch minor bugfix also patched Galaxis16 liquid masks on the side peg.</li>
    <li><strong>GameFriend cartridges:</strong> The November 26 update enlarged tiny corner scratches on GameFriend shells, but a quick UV Torch pass around the label border still prevents 98% stalls.</li>
    <li><strong>GreyBox1 &amp; Nebula discs:</strong> Expect thicker base dirt (rebalanced Nov 26) and higher scratch weight; apply Polish thoroughly across reflective rings and check Legendary disc shaders carefully under UV.</li>
  </ul>
  <figure class="cgr-figure">
    {img_tag('/assets/cozy-game-restoration/frames/restoration-grade-nebula-disc.webp', 'Restored Nebula optical disc Fireball Spam + AirJumping III showing PAL 1998 Fighting Rare metadata on the right', loading='lazy')}
    <figcaption>Optical disc example (Nebula): note the four-layer breakdown on the left and regional/genre metadata on the right.</figcaption>
  </figure>
</section>

{render_faq_block(faqs, 'Consoles & Collection FAQ')}
{render_related(data, page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_platforms(data: dict, counts: dict[str, int], page: dict) -> str:
    plat_rows = "".join(
        f'<tr><td><strong>{esc(p["platform"])}</strong></td>'
        f'<td><span class="cgr-badge {esc(p["css"])}">{esc(p["status"])}</span></td>'
        f'<td>{esc(p["details"])}</td></tr>'
        for p in data["platforms"]
    )
    price_rows = "".join(
        f'<tr><td><strong>{esc(pr["region"])}</strong></td><td>{esc(pr["base"])}</td>'
        f'<td><strong>{esc(pr["sale"])}</strong></td><td>{esc(pr["discount"])}</td></tr>'
        for pr in data["prices"]
    )
    langs_str = ", ".join(data["languages"])

    faqs = [
        {
            "q": "Is Cozy Game Restoration Steam Deck Verified or Playable?",
            "a": "Valve's official compatibility rating is Steam Deck Playable (not Verified). Default controller configuration and performance pass Valve's checks, while two Playable warnings apply: some in-game controller glyphs do not match Deck buttons and some interface text is small. Valve also pushed an OLED two-finger touchscreen fix to SteamOS Beta (confirmed Nov 30).",
        },
        {
            "q": "Does Cozy Game Restoration support Steam Cloud saves and controllers?",
            "a": "Yes. Steam Cloud saves launched on November 30, 2026 across Windows, macOS, and Steam Deck, and save files remain cross-compatible between the default branch and the December 24 Cartridge Disassembly beta branch (with auto-backup on mismatch). Full controller support—including DualShock, DualSense, and Xbox controllers—plus Mouse-Only and Playable without Timed Input accessibility options are built in.",
        },
        {
            "q": "How long does it take to beat Cozy Game Restoration?",
            "a": "Rough community playtime estimates suggest 4 to 6 hours to experience the main cleaning, shelf, and decoration loop, and 6 to 12+ hours if you aim for all 108 Dex titles, 6 console sets, and endgame Legendary S-rank achievements.",
        },
        {
            "q": "Should you buy Cozy Game Restoration or ReStory first?",
            "a": "Choose Cozy Game Restoration ($14.99 base, PC & Mac, Steam Deck Playable, zero AI artwork) if you want no-timer retro cartridge/disc cleaning plus shelf-stat progression and room decorating. Choose ReStory (Windows PC, Apple Silicon macOS, Steam Deck Verified, plus iOS & Android launched Dec 21, 2026) if you prefer 2000s electronics repair stories—note that ReStory's studio stated no generative AI was used in the game itself and replaced outsourced Steam community background art that sparked controversy; both games also share an official Steam bundle.",
        },
    ]

    main_html = f"""
<nav class="cgr-breadcrumb" aria-label="Breadcrumb">
  <a href="/{SECTION}/">Cozy Game Restoration</a><span>&rsaquo;</span>
  <span>Platforms, Steam Deck, Demo &amp; vs ReStory</span>
</nav>
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-wood">Official Steam Store Audit</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · AppID {data['steam_appid']} · {counts['lang_count']} Languages</span>
</p>
<h1>{esc(page['h1'])}</h1>

<div class="cgr-answer-box">
  <p><strong>Cozy Game Restoration is available exclusively on Steam for Windows PC and macOS (Apple Silicon &amp; Intel) at $14.99 USD ($11.99 during the -20% sale through January 4, 2027).</strong> It holds an official <strong>Steam Deck Playable</strong> rating, supports <strong>Steam Cloud</strong> and <strong>{counts['lang_count']} languages</strong>, has <strong>no active demo</strong> post-launch, and uses <strong>zero AI artwork</strong> per Parasol Corp's official statement.</p>
</div>

<div class="cgr-table-wrap">
  <table>
    <thead>
      <tr><th>Platform</th><th>Status (Dec 2026)</th><th>Official Details &amp; Notes</th></tr>
    </thead>
    <tbody>{plat_rows}</tbody>
  </table>
</div>

<nav class="cgr-toc" aria-label="On this page">
  <a href="#pricing-specs">4-Region Pricing &amp; Specs</a>
  <a href="#steam-deck">Steam Deck Playable &amp; OLED Fix</a>
  <a href="#demo-status">Why the Demo Is Gone</a>
  <a href="#engine-stores">Engine, Stores &amp; Save Files</a>
  <a href="#ai-vs-restory">Zero-AI Check &amp; vs ReStory</a>
  <a href="#faq">FAQ</a>
</nav>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="pricing-specs" class="cgr-prose">
  <h2>Official 4-Region Steam Pricing, Specs &amp; {counts['lang_count']} Languages</h2>
  <p>Direct checks on the <a href="https://store.steampowered.com/app/3581230/Cozy_Game_Restoration/" rel="noopener noreferrer" target="_blank">official Steam store page (AppID 3581230)</a> confirm four regional prices (plus the optional <em>Cozy Game Restoration Soundtrack</em> DLC at $4.99 and official co-bundles with <em>Dressmaker</em>, <em>Cast n Chill</em>, and <em>ReStory</em>):</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Store Region</th><th>Standard Price</th><th>Current Sale Price</th><th>Promotion Window</th></tr>
      </thead>
      <tbody>{price_rows}</tbody>
    </table>
  </div>
  <p>Picking up the official Steam co-bundle with <em>Dressmaker</em>? For deeper mechanics and quick lookup tables in Dressmaker, see the <a href="https://dressmakergame.com/">Dressmaker Guide</a>.</p>
  <figure class="cgr-figure">
    {img_tag('/assets/cozy-game-restoration/store-ui/steam-store-features-en.webp', 'English Steam store page for Cozy Game Restoration showing -20% $11.99 sale price until January 4, Windows and macOS icons, bundles, Steam Cloud, controller support, 22 languages, and Steam Deck Playable badge', loading='eager')}
    <figcaption>English Steam store verification (Dec 23, 2026): -20% Winter Sale pricing through Jan 4, Windows/macOS builds, 22 languages, and Steam Deck Playable badge.</figcaption>
  </figure>
  <p><strong>Supported Languages ({counts['lang_count']} total):</strong> {esc(langs_str)}.</p>
  <p><strong>Playtime expectation (community estimates):</strong> Expect roughly <strong>4–6 hours</strong> to experience core tools, shelf bonuses, and quests, or <strong>6–12+ hours</strong> to complete all 108 Dex titles and chase the 20 Steam <a href="/{SECTION}/achievements/">achievements</a>.</p>
</section>

<section id="steam-deck" class="cgr-prose">
  <h2>Steam Deck Compatibility Breakdown (Playable) &amp; OLED Touchscreen Fix</h2>
  <p>Valve's Steam Deck compatibility API classifies Cozy Game Restoration as <strong>Playable (Category 2)</strong> rather than Verified:</p>
  <ul>
    <li><strong>Passing checks:</strong> Default controller configuration is fully functional, and default graphics settings run performantly on Deck hardware.</li>
    <li><strong>Two Playable warnings:</strong> Some on-screen button prompts do not match native Steam Deck glyphs, and certain small UI labels can be difficult to read on the handheld screen.</li>
    <li><strong>Steam Deck OLED touchscreen fix (Nov 30 update):</strong> If your OLED Deck stops responding to touch inputs after two fingers touch the screen (which effectively glued the left mouse button down), Valve pushed a touchscreen fix to the <strong>SteamOS Beta branch</strong>—developer Adam confirmed on November 30 that this fixed the issue in his OLED testing.</li>
    <li><strong>Sleep/resume &amp; Beta branch refresh tip:</strong> Use Save &amp; Exit after finishing a restoration before putting your Deck into long sleep, and rely on Steam Cloud (live since Nov 30) to sync progress between PC, Mac, and Deck. If you opt into the Dec 24 Cartridge Disassembly <code>beta</code> branch and it does not show up under <em>Properties &rarr; Game Versions &amp; Betas</em>, put your Steam Deck to sleep and wake it up again to refresh Steam branch metadata (see <a href="/{SECTION}/tools-cleaning/#disassembly">full 5-step beta instructions</a>).</li>
  </ul>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="demo-status" class="cgr-prose">
  <h2>Why Is the Cozy Game Restoration Demo Gone?</h2>
  <p>Players searching for <code>cozy game restoration demo gone</code> are running into Parasol Corp's planned pre-launch demo retirement. The studio ran a hugely popular Steam Next Fest Demo (24th most-played demo with 146,000 downloads, sunset on June 27, 2026) followed by a 7-game Final Demo on October 1, 2026. After the full game launched on November 4, 2026, the demo listing was removed from Steam, with no active public demo listed as of December 27, 2026. Official news and future test announcements are posted on the <a href="https://cozygamerestoration.com/" rel="noopener noreferrer" target="_blank">Cozy Game Restoration website</a>.</p>
</section>

<section id="engine-stores" class="cgr-prose">
  <h2>Game Engine, Storefronts (GOG / itch.io / GeForce NOW) &amp; Save Paths</h2>
  <p>Several store and technical questions come up frequently before buying or backing up progress:</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Topic</th><th>Status (Dec 2026)</th><th>Details</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Game Engine</strong></td><td>Unity (URP / Mono)</td><td>Built on Unity Universal Render Pipeline with a Mono scripting backend, which enables <a href="/{SECTION}/mods/">BepInEx 5 community mods</a> on PC.</td></tr>
        <tr><td><strong>Early Access?</strong></td><td>No — Full 1.0 Release</td><td>Launched as a full commercial release on November 4, 2026 (not Early Access), with ongoing post-launch updates and an optional Steam <code>beta</code> branch for Cartridge Disassembly.</td></tr>
        <tr><td><strong>GOG / itch.io / Epic</strong></td><td>Steam Only</td><td>Not sold on GOG (listed only on community Dreamlist voting), itch.io, or Epic Games Store; Steam AppID 3581230 is the sole official storefront.</td></tr>
        <tr><td><strong>GeForce NOW / VR / iPad</strong></td><td>Not Supported</td><td>No native GeForce NOW catalog listing, no VR mode, and no iPad / iOS release.</td></tr>
        <tr><td><strong>Local Save Paths</strong></td><td>Steam Cloud + Local</td><td>Windows: <code>%USERPROFILE%\\AppData\\LocalLow\\Parasol Corp\\GameRestoration_URP\\</code> &middot; macOS: <code>~/Library/Application Support/dev.ParasolCorp.CozyGameRestoration/</code>. See our <a href="/{SECTION}/mods/#save-backup">save backup checklist</a> before installing mods.</td></tr>
      </tbody>
    </table>
  </div>
</section>

<section id="ai-vs-restory" class="cgr-prose">
  <h2>Does Cozy Game Restoration Use AI? &amp; Cozy Game Restoration vs. ReStory</h2>
  <p>Much of the search curiosity around AI usage stems from genre overlap with <strong>ReStory: Chill Electronics Repairs</strong> (Mandragora / tinyBuild). ReStory's studio later explained that generative AI appeared in outsourced Steam community background assets—stating the game itself did not use generative AI and replacing those backgrounds. By contrast, <strong>Cozy Game Restoration</strong> lists no Steam AI disclosure, and developer ParasolAdam explicitly confirmed on Steam Discussions that <strong>no AI was used</strong>—artwork consists of CC0 assets, commissioned illustrations, and out-of-copyright public domain pieces (such as 1920s comics).</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Comparison Point</th><th>Cozy Game Restoration</th><th>ReStory: Chill Electronics Repairs</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Developer / Publisher</strong></td><td>Parasol Corp (solo indie studio, Melbourne)</td><td>Mandragora / tinyBuild</td></tr>
        <tr><td><strong>Core Focus</strong></td><td>Tactile unboxing, cleaning &amp; disassembling 108 retro game cartridges/discs + shelf stats &amp; room decorating</td><td>Chill retro electronics repair shop focused on diagnosing/fixing vintage gadgets &amp; narrative orders</td></tr>
        <tr><td><strong>Pressure / Fail State</strong></td><td>Zero timers, zero fail states, short-session friendly</td><td>Repair-shop order loop with diagnostic steps</td></tr>
        <tr><td><strong>Platforms (as of Dec 23, 2026)</strong></td><td>Windows PC &amp; macOS (Intel/Apple Silicon) on Steam; <strong>Steam Deck Playable</strong></td><td>Windows PC &amp; Apple Silicon macOS on Steam (<strong>Steam Deck Verified</strong>), plus <strong>iOS &amp; Android</strong> (launched Dec 21, 2026)</td></tr>
        <tr><td><strong>AI Artwork Status</strong></td><td>Developer confirmed <strong>no AI used</strong> (CC0, commissioned &amp; public domain art)</td><td>Studio stated no generative AI in the game itself; acknowledged generative AI in outsourced Steam community backgrounds and replaced them</td></tr>
        <tr><td><strong>Best For</strong></td><td>Players who love cartridge nostalgia, shelf-synergy optimization &amp; ASMR cleaning</td><td>Players who want broader vintage electronics tinkering, mobile/Deck Verified play &amp; shop-story orders</td></tr>
      </tbody>
    </table>
  </div>
</section>

{render_faq_block(faqs, 'Platforms, Demo & Buying FAQ')}
{render_related(data, page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_mods(data: dict, counts: dict[str, int], page: dict) -> str:
    mod_rows = "".join(
        f'<tr><td><strong>{esc(m["name"])}</strong><br><small>{esc(m["author"])}</small></td>'
        f'<td>{esc(m["category"])}</td>'
        f'<td>{esc(m["host"])}</td>'
        f'<td>{esc(m["requirements"])}</td>'
        f'<td>{esc(m["key_features"])}</td></tr>'
        for m in data["mods"]
    )
    faqs = [
        {
            "q": "Does Cozy Game Restoration have Steam Workshop support?",
            "a": "No. Steam store metadata for AppID 3581230 does not include Steam Workshop as of December 27, 2026. Community mods are distributed externally on Nexus Mods and GitHub and loaded through BepInEx 5 (Unity Mono).",
        },
        {
            "q": "Which version of BepInEx works with Cozy Game Restoration?",
            "a": "Use BepInEx 5.4.23.6 for Windows x64 (BepInEx_win_x64_5.4.23.6.zip, Unity Mono LTS). Do not install BepInEx 6 pre-releases or IL2CPP builds, because Cozy Game Restoration uses the Unity Mono backend and current plugins target BepInEx 5.",
        },
        {
            "q": "Do Cozy Game Restoration mods work on Steam Deck or macOS?",
            "a": "On Steam Deck (Proton), Windows BepInEx 5 mods work when you extract the files next to CozyGameRestoration.exe and add WINEDLLOVERRIDES=\"winhttp=n,b\" %command% to Steam Launch Options. On macOS, BepInEx 5.4.23.6 ships a universal build (BepInEx_macos_universal_5.4.23.6.zip), but current Nexus mods are packaged and tested primarily for Windows x64, so compatibility varies per mod.",
        },
        {
            "q": "Will installing mods delete my save or break on the December 24 Beta branch?",
            "a": "BepInEx plugins such as Cozy Tool Boost and modern Real Games builds do not overwrite base Steam files, and you can revert by removing the plugin DLL or running Verify Integrity of Game Files. However, mods like Collector Orders write extra tables into your save file and major branch changes (default branch vs. the December 24 Cartridge Disassembly beta branch) can break older plugins, so always back up your save folder first.",
        },
    ]

    main_html = f"""
<nav class="cgr-breadcrumb" aria-label="Breadcrumb">
  <a href="/{SECTION}/">Cozy Game Restoration</a><span>&rsaquo;</span>
  <span>Mods &amp; BepInEx 5 Setup</span>
</nav>
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-red">Unity Mono · BepInEx 5.4.23.6</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · {counts['mods_count']} Verified Community Mods</span>
</p>
<h1>{esc(page['h1'])}</h1>

<div class="cgr-answer-box">
  <p><strong>Cozy Game Restoration has no official Steam Workshop yet, but PC and Steam Deck players can install {counts['mods_count']} verified community mods via Nexus Mods and BepInEx 5.4.23.6 (Unity Mono x64).</strong> Standout picks are <strong>Real Games</strong> (swaps parody carts for real retro classics), <strong>Cozy Tweaks</strong> (faster animations, searchable inventory, F10 menu), <strong>Collector Orders</strong> (buy missing Dex games to clean), and <strong>Cozy Tool Boost</strong> (customizable tool power and S-rank price multipliers).</p>
</div>

<div class="cgr-table-wrap">
  <table>
    <thead>
      <tr><th>Modding Aspect</th><th>Current Status (Dec 27, 2026)</th><th>Actionable Rule</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>Steam Workshop</strong></td><td>Not Supported (AppID 3581230)</td><td>Download mods manually from <a href="https://www.nexusmods.com/cozygamerestoration/mods" rel="noopener noreferrer" target="_blank">Nexus Mods (Cozy Game Restoration)</a> or GitHub.</td></tr>
      <tr><td><strong>Required Loader</strong></td><td>BepInEx 5.4.23.6 (Unity Mono x64)</td><td>Grab <code>BepInEx_win_x64_5.4.23.6.zip</code> from <a href="https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.6" rel="noopener noreferrer" target="_blank">BepInEx GitHub Releases</a> (never BepInEx 6 / IL2CPP).</td></tr>
      <tr><td><strong>Install Root</strong></td><td>Next to <code>CozyGameRestoration.exe</code></td><td>Extract <code>winhttp.dll</code>, <code>doorstop_config.ini</code>, and <code>BepInEx/</code> in the game root—not inside <code>CozyGameRestoration_Data</code>.</td></tr>
      <tr><td><strong>Steam Deck / Proton</strong></td><td>Supported via Launch Option</td><td>Add <code>WINEDLLOVERRIDES=&quot;winhttp=n,b&quot; %command%</code> in Steam Properties.</td></tr>
    </tbody>
  </table>
</div>

<nav class="cgr-toc" aria-label="On this page">
  <a href="#best-mods">All {counts['mods_count']} Verified Mods</a>
  <a href="#bepinex-install">BepInEx 5.4.23.6 Setup</a>
  <a href="#deck-macos">Steam Deck &amp; macOS</a>
  <a href="#save-backup">Save File Backup</a>
  <a href="#troubleshooting">Fixes &amp; Branch Notes</a>
  <a href="#faq">FAQ</a>
</nav>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="best-mods" class="cgr-prose">
  <h2>All {counts['mods_count']} Verified Cozy Game Restoration Mods (Nexus &amp; GitHub)</h2>
  <p>The active modding ecosystem focuses on three goals: replacing the 108 fictional parody titles with authentic retro releases, speeding up repetitive animations and inventory scrolling, and cutting endgame Dex grind for the 6 <a href="/{SECTION}/consoles-collection/">retro console families</a>.</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Mod &amp; Author</th><th>Category</th><th>Host</th><th>Requirements / Path</th><th>What It Changes</th></tr>
      </thead>
      <tbody>{mod_rows}</tbody>
    </table>
  </div>
  <figure class="cgr-figure">
    {img_tag('/assets/cozy-game-restoration/frames/real-games-mod-gameboy.webp', 'Real Games community mod running in Cozy Game Restoration showing a GameFriend cartridge with an authentic Game Boy Mega Man IV label being cleaned with a toothbrush', loading='eager')}
    <figcaption>Real Games mod in action: parody catalog entries swap to real retro labels such as Game Boy Mega Man IV on a GameFriend shell (frame via Nenorock 11, Dec 2026).</figcaption>
  </figure>
  <h3>Which Mods Should You Pair Together?</h3>
  <ul>
    <li><strong>For authentic nostalgia:</strong> Install <strong>Real Games</strong> first (if you used an older version, run Steam <em>Verify integrity of game files</em> before extracting the current BepInEx-based package).</li>
    <li><strong>For faster daily loops &amp; 108-title completion:</strong> Pair <strong>Cozy Tweaks</strong> (press <strong>F10</strong> in-game for the dark config panel) with <strong>Collector Orders</strong> (requires Cozy Tweaks v0.5.2+) so you can spend earned cash to order specific missing rarities and regions without skipping the actual cleaning gameplay.</li>
    <li><strong>For faster heavy-grime cleanup:</strong> Add <strong>Cozy Tool Boost</strong> (<code>CozyToolBoost.dll</code> from GitHub <code>Kartones/cozy-cart-boost-plugin</code>) and tune multipliers in <code>BepInEx/config/local.cozygame.toolboost.cfg</code> between <code>0.1</code> and <code>20</code>. Because a <code>x2.5</code> radius cleans roughly <code>x6.25</code> area per stroke, keep dirt absorption boosted (default <code>x6</code>) so tools do not saturate instantly.</li>
  </ul>
</section>

<section id="bepinex-install" class="cgr-prose">
  <h2>How to Install BepInEx 5.4.23.6 &amp; Mods (Windows PC)</h2>
  <p>Because Cozy Game Restoration is built on Unity Universal Render Pipeline (URP) with a Mono runtime, follow this exact sequence for clean plugin loading:</p>
  <ol>
    <li><strong>Back up your save folder first</strong> (exact Windows and macOS paths are listed under <a href="#save-backup">Save File Locations</a> below).</li>
    <li><strong>Open the game root folder:</strong> In Steam Library, right-click <strong>Cozy Game Restoration</strong> &rarr; <strong>Manage</strong> &rarr; <strong>Browse local files</strong>. Confirm you can see <code>CozyGameRestoration.exe</code>.</li>
    <li><strong>Download BepInEx 5.4.23.6 (Windows x64):</strong> From the official BepInEx GitHub Releases page, select <code>BepInEx_win_x64_5.4.23.6.zip</code> (avoid <code>win_x86</code>, BepInEx 6 pre-releases, or IL2CPP packages).</li>
    <li><strong>Extract into the game root:</strong> Unzip directly beside <code>CozyGameRestoration.exe</code> so <code>winhttp.dll</code>, <code>doorstop_config.ini</code>, and the <code>BepInEx</code> folder sit in the top directory—never inside <code>CozyGameRestoration_Data</code>.</li>
    <li><strong>Generate plugin folders:</strong> Launch the game once through Steam, reach the main menu, and close it. BepInEx creates <code>BepInEx/plugins/</code>, <code>BepInEx/config/</code>, and <code>BepInEx/LogOutput.log</code>.</li>
    <li><strong>Drop in mod DLLs or folders:</strong> Copy each mod as instructed (for example, <code>BepInEx/plugins/CozyTweaks/CozyTweaks.dll</code> or <code>BepInEx/plugins/CozyToolBoost.dll</code>). For <strong>Real Games</strong>, extract its zip directly beside <code>CozyGameRestoration.exe</code> because its archive already bundles the required loader structure.</li>
    <li><strong>Verify load status:</strong> Launch the game and press <strong>F10</strong> (for Cozy Tweaks) or open <code>BepInEx/LogOutput.log</code> to confirm your plugins initialized cleanly (for example, <code>Cozy Tool Boost loaded</code>).</li>
  </ol>
  <pre class="cgr-code-block"><code>Cozy Game Restoration/
├── CozyGameRestoration.exe
├── CozyGameRestoration_Data/        (do NOT put BepInEx here)
├── doorstop_config.ini
├── winhttp.dll
└── BepInEx/
    ├── config/                      (e.g. local.cozygame.toolboost.cfg)
    ├── LogOutput.log                (check here if a mod fails to load)
    └── plugins/
        ├── CozyTweaks/CozyTweaks.dll
        └── CozyToolBoost.dll</code></pre>
  <figure class="cgr-figure">
    {img_tag('/assets/cozy-game-restoration/frames/bepinex-v54236-assets.webp', 'Official BepInEx v5.4.23.6 GitHub Releases assets table listing BepInEx_win_x64_5.4.23.6.zip, BepInEx_macos_universal_5.4.23.6.zip, and BepInEx_linux_x64_5.4.23.6.zip', loading='lazy')}
    <figcaption>BepInEx v5.4.23.6 official release files: pick BepInEx_win_x64_5.4.23.6.zip for Windows PC and Steam Deck Proton.</figcaption>
  </figure>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="deck-macos" class="cgr-prose">
  <h2>Steam Deck Launch Options &amp; macOS Mod Limits</h2>
  <ul>
    <li><strong>Steam Deck / Linux (Proton):</strong> Install the Windows x64 BepInEx and mod files into the Steam library folder in Desktop Mode, then open Steam &rarr; <strong>Cozy Game Restoration</strong> &rarr; <strong>Properties</strong> &rarr; <strong>General</strong> &rarr; <strong>Launch Options</strong> and enter:
      <pre class="cgr-code-block"><code>WINEDLLOVERRIDES=&quot;winhttp=n,b&quot; %command%</code></pre>
      Without that override, Proton ignores <code>winhttp.dll</code> and launches the unmodded game. If you also play handheld, see our <a href="/{SECTION}/platforms-faq/#steam-deck">Steam Deck Playable &amp; OLED touchscreen guide</a>.</li>
    <li><strong>macOS (Intel &amp; Apple Silicon):</strong> While BepInEx <code>5.4.23.6</code> ships a native universal macOS package (<code>BepInEx_macos_universal_5.4.23.6.zip</code>) with Apple Silicon arm64 plugin-loading fixes, Windows <code>winhttp.dll</code> archives (including Real Games and Cozy Tweaks pre-packages) do not hook macOS automatically. macOS users must either use the BepInEx universal Unix runner (<code>run_bepinex.sh</code>) and verify each DLL's macOS compatibility or run the Windows build via a compatibility layer.</li>
  </ul>
</section>

<section id="save-backup" class="cgr-prose">
  <h2>Save File Locations &amp; Backup Before Modding</h2>
  <p>Copy your save directory to a separate backup folder before installing mods that touch inventory or order databases (such as <strong>Collector Orders</strong>, which adds a <code>cozytweaks_collector_orders</code> table inside your save):</p>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Operating System</th><th>Local Save Directory</th><th>Cloud Sync</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Windows PC</strong></td><td><code>%USERPROFILE%\\AppData\\LocalLow\\Parasol Corp\\GameRestoration_URP\\</code></td><td>Steam Cloud (live since Nov 30, 2026)</td></tr>
        <tr><td><strong>macOS</strong></td><td><code>~/Library/Application Support/dev.ParasolCorp.CozyGameRestoration/</code></td><td>Steam Cloud</td></tr>
      </tbody>
    </table>
  </div>
  <p>On Windows, press <strong>Win + R</strong>, paste <code>%USERPROFILE%\\AppData\\LocalLow\\Parasol Corp\\GameRestoration_URP</code>, and hit Enter to jump straight to your saves. If you want to test mods safely without syncing experimental changes across devices, temporarily disable Steam Cloud in Steam <em>Properties &rarr; General</em> until you confirm everything loads cleanly.</p>
</section>

<section id="troubleshooting" class="cgr-prose">
  <h2>Troubleshooting Mods, Dec 24–25 Branch Splits &amp; Trainers</h2>
  <div class="cgr-table-wrap">
    <table>
      <thead>
        <tr><th>Symptom</th><th>Likely Cause</th><th>Fix</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Mods do nothing on launch (no LogOutput.log)</strong></td><td>Extracted inside <code>CozyGameRestoration_Data</code>, used BepInEx 6 / IL2CPP, or missed Proton override on Steam Deck</td><td>Move <code>winhttp.dll</code> + <code>BepInEx/</code> beside <code>CozyGameRestoration.exe</code>, switch to <code>BepInEx_win_x64_5.4.23.6.zip</code>, and verify <code>WINEDLLOVERRIDES=&quot;winhttp=n,b&quot; %command%</code> on Deck.</td></tr>
        <tr><td><strong>Mod broke after Dec 24–25 updates</strong></td><td>Mismatch between the default branch (outside-only cleaning + Dec 25 rotation gizmo) and the Steam <code>beta</code> branch (Full Cartridge Disassembly)</td><td>Check which Steam branch each mod targets before updating; see <a href="/{SECTION}/tools-cleaning/#disassembly">how the Dec 24–25 branch split works</a>.</td></tr>
        <tr><td><strong>Collector Orders will not appear</strong></td><td>Missing or outdated Cozy Tweaks dependency</td><td>Install or update <strong>Cozy Tweaks v0.5.2+</strong> first, then check the <strong>F10</strong> menu.</td></tr>
        <tr><td><strong>Clean uninstall needed</strong></td><td>Old asset files or conflicting plugin DLLs</td><td>Delete the plugin DLL from <code>BepInEx/plugins/</code> (or remove <code>winhttp.dll</code> + <code>BepInEx/</code>) and run Steam <em>Properties &rarr; Installed Files &rarr; Verify integrity of game files</em>.</td></tr>
      </tbody>
    </table>
  </div>
  <p><strong>BepInEx mods vs. third-party trainers:</strong> Community BepInEx plugins adjust gameplay rules and artwork directly inside Unity without subscription walls. Third-party trainer overlays (such as WeMod or Wand) are separate Windows memory-editing apps that toggle money, instant quest completion, or forced Legendary boxes—use manual save backups before experimenting with either option, especially when chasing the <a href="/{SECTION}/achievements/">20 Steam achievements</a>.</p>
</section>

{render_faq_block(faqs, 'Mods & BepInEx FAQ')}
{render_related(data, page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_about(data: dict, counts: dict[str, int], page: dict) -> str:
    main_html = f"""
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-wood">Section Information</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · {esc(data['patch_short'])}</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="cgr-answer-box">
  <p><strong>This Cozy Game Restoration section is an independent, unofficial fan guide hub published by Heartopia.Life.</strong> We are not affiliated with, endorsed by, or connected to Parasol Corp or Valve.</p>
</div>
<section class="cgr-prose">
  <h2>What This Section Covers</h2>
  <p>Our {counts['guide_page_count']} guides track Cozy Game Restoration (Steam AppID {data['steam_appid']}, released {esc(data['release_date'])}) across its active post-launch patches, including all {counts['tools_count']} workbench tools, the November 26 Tools Store update, the December 21–25 Full Cartridge Disassembly Beta branch split and default-branch hotfix, all {counts['rarity_count']} rarity tiers and {counts['shelf_stat_count']} shelf bonuses, all {counts['console_count']} fictional retro consoles, all {counts['ach_count']} official Steam achievements, and verified Windows/macOS/Steam Deck compatibility.</p>

  <h2>How Facts Are Verified</h2>
  <ul>
    <li><strong>Official store &amp; patch records:</strong> Pricing across four regions, language lists ({counts['lang_count']} languages), Steam Cloud status, Valve's Steam Deck Playable breakdown, and patch mechanics come directly from Steam Web API endpoints and official Steam Community announcements by Parasol Corp.</li>
    <li><strong>Steam achievement snapshot:</strong> All {counts['ach_count']} achievement names, requirements, official icons, and global unlock percentages are captured as a static snapshot from Steam's public achievement statistics on December 23, 2026 (rather than live-polled per page load).</li>
    <li><strong>Direct gameplay UI inspection:</strong> Shelf multipliers, rarity tier names (Regular through Legendary), Tools Store stat bars, and cartridge homages are verified directly from official gameplay captures rather than third-party summaries.</li>
  </ul>

  <h2>Corrections &amp; Updates</h2>
  <p>Because Cozy Game Restoration is receiving active post-launch updates—such as moving Cartridge Disassembly to a public Steam Beta branch on December 24 while polishing controls—please reach out via our <a href="/{SECTION}/contact/">section contact page</a> if a patch alters tool behavior, pricing, or platform support.</p>
</section>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[],
        include_ads=False,
    )


def build_contact(data: dict, counts: dict[str, int], page: dict) -> str:
    email = data["contact_email"]
    main_html = f"""
<p class="cgr-meta-line">
  <span class="cgr-pill cgr-pill-wood">Section Contact</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])}</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="cgr-answer-box">
  <p><strong>Email our editors at <a href="mailto:{esc(email)}">{esc(email)}</a></strong> to report patch changes, tool balance updates, Steam Deck compatibility shifts, or corrections for the Cozy Game Restoration section on Heartopia.Life.</p>
</div>
<section class="cgr-prose">
  <h2>Helpful Reports to Send</h2>
  <ul>
    <li><strong>Patch &amp; branch updates:</strong> Changes to Cartridge Disassembly Beta availability, new Tools Store unlocks, or hotkeys after {esc(data['patch_version'])}.</li>
    <li><strong>Platform &amp; pricing changes:</strong> New Nintendo Switch, Switch 2, PlayStation, or Xbox announcements, Steam Deck Verified status changes, or ended sale windows.</li>
    <li><strong>Catalog &amp; achievement fixes:</strong> New Steam achievements, corrected console set notes, or Dex tracking changes.</li>
  </ul>
  <p>This is an unofficial fan guide section; for save-file recovery, bug reports, or purchase support, contact Parasol Corp through the official Steam Discussions or Discord listed in our footer.</p>
</section>
"""
    return render_shell(
        data,
        counts,
        page,
        main_html,
        schemas=[],
        include_ads=False,
    )


def update_root_more_games(data: dict, counts: dict[str, int]) -> None:
    index_path = ROOT / "index.html"
    raw_bytes = index_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")

    card = (
        f'<!-- COZY GAME RESTORATION CARD --><a href="/{SECTION}/" class="card-hover flex items-center gap-4 rounded-xl bg-white p-4 border border-cozy-peach/30">'
        f'<img src="/assets/{SECTION}/promo/card-thumb.webp" alt="Cozy Game Restoration retro cartridge workbench" width="120" height="68" loading="lazy" class="shrink-0" style="width:120px;height:68px;object-fit:cover;border-radius:8px">'
        f'<span class="min-w-0"><strong class="block text-cozy-bark">Cozy Game Restoration</strong><span class="block text-sm text-cozy-wood mt-1">{counts["tools_count"]} tools, scratch &amp; disassembly fixes, 5 rarity tiers &amp; {counts["ach_count"]} achievements</span></span>'
        "</a><!-- END COZY GAME RESTORATION CARD -->"
    )
    pattern = re.compile(r"<!-- COZY GAME RESTORATION CARD -->.*?<!-- END COZY GAME RESTORATION CARD -->", re.S)
    if pattern.search(text):
        new_text, n = pattern.subn(card, text, count=1)
        if n != 1:
            raise RuntimeError("Failed to update existing Cozy Game Restoration More games card")
    else:
        anchor = "</div></div></section><!-- END LOFTIA RECOMMENDATION -->"
        if anchor not in text:
            anchor = "</section><!-- END LOFTIA RECOMMENDATION -->"
        if anchor not in text:
            raise RuntimeError("Root index.html missing #more-games end marker")
        new_text = text.replace(anchor, card + anchor, 1)

    if new_text != text:
        index_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def update_privacy_notice(data: dict) -> None:
    priv_path = ROOT / "privacy/index.html"
    raw_bytes = priv_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")

    section_block = (
        f'            <section id="{SECTION}" class="mt-8">\n'
        '                <h2 class="font-display text-xl font-bold mb-3">15. Cozy Game Restoration Section Privacy Notice</h2>\n'
        '                <p class="text-cozy-wood leading-relaxed">\n'
        f'                    Pages under <code>/{SECTION}/</code> operate under this same Heartopia.Life Privacy Policy, including Cloudflare hosting/performance telemetry, Google Analytics (GA4), self-hosted Umami analytics, and NitroPay advertising on regular guide pages. The Cozy Game Restoration About and Contact pages (<code>/{SECTION}/about/</code> and <code>/{SECTION}/contact/</code>) do not load advertising scripts, and the achievements search and category filter runs locally in your browser without sending personal data to external servers.\n'
        "                </p>\n"
        "            </section>"
    )
    pattern = re.compile(
        rf'            <section id="{re.escape(SECTION)}"[^>]*>[\s\S]*?</section>',
        re.S,
    )
    if pattern.search(text):
        new_text, n = pattern.subn(section_block, text, count=1)
        if n != 1:
            raise RuntimeError("Failed to update Cozy Game Restoration privacy notice")
    else:
        anchor = "\n        </article>"
        if anchor not in text:
            raise RuntimeError("privacy/index.html missing </article> anchor")
        new_text = text.replace(anchor, "\n\n" + section_block + anchor, 1)

    if new_text != text:
        priv_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def merge_sitemap_text(text: str, data: dict) -> str:
    # Remove existing /cozy-game-restoration/ entries in-place, preserving insertion index
    # and never regressing existing <lastmod> dates (monotonic forward-only protection).
    prefix = f"{SITE}/{SECTION}/"
    url_block_re = re.compile(r"\s*<url>\s*<loc>([^<]+)</loc>[\s\S]*?</url>", re.S)
    lastmod_re = re.compile(r"<lastmod>\s*(\d{4}-\d{2}-\d{2})\s*</lastmod>")
    matches = list(url_block_re.finditer(text))
    cgr_matches = [m for m in matches if m.group(1).strip().startswith(prefix)]

    existing_lastmod: dict[str, str] = {}
    for m in cgr_matches:
        loc_key = m.group(1).strip()
        lm_m = lastmod_re.search(m.group(0))
        if lm_m:
            prev = existing_lastmod.get(loc_key, "")
            if lm_m.group(1) > prev:
                existing_lastmod[loc_key] = lm_m.group(1)

    new_blocks = []
    for p in data["pages"]:
        loc = SITE + route_for(p["slug"])
        prio = "0.8" if p["slug"] == "" else ("0.4" if p.get("plain") else "0.7")
        freq = "weekly" if not p.get("plain") else "monthly"
        lastmod = max(existing_lastmod.get(loc, ""), p["updated"])
        new_blocks.append(
            "  <url>\n"
            f"    <loc>{loc}</loc>\n"
            f"    <lastmod>{lastmod}</lastmod>\n"
            f"    <changefreq>{freq}</changefreq>\n"
            f"    <priority>{prio}</priority>\n"
            "  </url>"
        )
    replacement = "\n".join(new_blocks)

    if cgr_matches:
        first_start = cgr_matches[0].start()
        # Strip all existing cgr blocks, then insert replacement at first_start
        parts = []
        cursor = 0
        for m in cgr_matches:
            parts.append(text[cursor:m.start()])
            cursor = m.end()
        parts.append(text[cursor:])
        cleaned = "".join(parts)
        insert_pos = first_start
        new_text = cleaned[:insert_pos] + "\n" + replacement + cleaned[insert_pos:]
    else:
        close_tag = "</urlset>"
        if close_tag not in text:
            raise RuntimeError("sitemap.xml missing </urlset>")
        new_text = text.replace(close_tag, replacement + "\n" + close_tag, 1)

    # Verify valid XML before returning
    ET.fromstring(new_text)
    return new_text


def update_sitemap(data: dict) -> None:
    sm_path = ROOT / "sitemap.xml"
    raw_bytes = sm_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")
    new_text = merge_sitemap_text(text, data)
    if new_text != text:
        sm_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def build_all(data: dict | None = None, *, write_files: bool = True) -> dict[str, str]:
    d = data if data is not None else load_data()
    counts = counts_of(d)
    builders = {
        "": build_hub,
        "tools-cleaning": build_tools,
        "shelves-rarity-money": build_shelves,
        "achievements": build_achievements,
        "consoles-collection": build_consoles,
        "mods": build_mods,
        "platforms-faq": build_platforms,
        "about": build_about,
        "contact": build_contact,
    }
    outputs: dict[str, str] = {}
    for page in d["pages"]:
        slug = page["slug"]
        if slug not in builders:
            raise RuntimeError(f"No builder registered for slug: {slug!r}")
        out_html = builders[slug](d, counts, page)
        rel = f"{SECTION}/{slug}/index.html" if slug else f"{SECTION}/index.html"
        outputs[rel] = out_html
        if write_files:
            target = ROOT / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(out_html.encode("utf-8"))
    if write_files:
        update_root_more_games(d, counts)
        update_privacy_notice(d)
        update_sitemap(d)
    return outputs


def main() -> None:
    d = load_data()
    counts = counts_of(d)
    outputs = build_all(d, write_files=True)
    print(
        f"Built {len(outputs)} Cozy Game Restoration pages "
        f"({counts['tools_count']} tools, {counts['rarity_count']} rarities, "
        f"{counts['shelf_stat_count']} shelf stats, {counts['console_count']} consoles, "
        f"{counts['ach_count']} achievements, {counts['lang_count']} languages) "
        "and synced More games + Privacy + sitemap."
    )


if __name__ == "__main__":
    main()
