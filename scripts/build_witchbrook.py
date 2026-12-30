"""Build the Witchbrook PRE-HUB section on Heartopia.Life."""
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
DATA = json.loads((ROOT / "data/witchbrook-pages.json").read_text(encoding="utf-8"))

# Explicit allowlist extraction from reviewed regular reference (A04: avoid blind exclusion).
REF_HTML = (ROOT / "loftia/fishing/index.html").read_text(encoding="utf-8")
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

# Dynamic counts derived from single source of truth (00 §0.2 #5).
COVENMATES = DATA["covenmates"]
TOTAL_COVENMATES = len(COVENMATES)
REVEALED_COVENMATES = [c for c in COVENMATES if c["status"] == "revealed"]
UNREVEALED_COVENMATES = [c for c in COVENMATES if c["status"] != "revealed"]
REVEALED_COUNT = len(REVEALED_COVENMATES)
UNREVEALED_COUNT = len(UNREVEALED_COVENMATES)
AREA_GROUPS = DATA["mossport_areas"]
AREA_COUNT = len(AREA_GROUPS)
MAP_MARKERS_COUNT = int(DATA["official_map_markers_count"])
DEV_BLOGS = DATA["dev_blogs"]
UPDATES_COUNT = len(DEV_BLOGS)
OFFICIAL_BLOG_COUNT = sum(1 for b in DEV_BLOGS if b["channel"] == "Official Dev Blog")
STEAM_ONLY_COUNT = sum(1 for b in DEV_BLOGS if b["channel"] == "Steam Announcement")
ORACLE_ISSUES = DATA["oracle_issues"]
ORACLE_COUNT = len(ORACLE_ISSUES)
LANGUAGES = DATA["languages"]
LANG_COUNT = len(LANGUAGES)
STOREFRONTS = DATA["storefronts"]
STORE_COUNT = len(STOREFRONTS)
REGIONAL_PRICES = DATA["regional_eshop_prices"]
REGIONAL_PRICE_COUNT = len(REGIONAL_PRICES)
PENDING_REGIONS = DATA["pending_eshop_regions"]
PENDING_REGION_COUNT = len(PENDING_REGIONS)
MAGIC_SUBJECTS = DATA["magic_subjects"]
SUBJECT_COUNT = len(MAGIC_SUBJECTS)
NON_ROMANCE_NPCS = DATA["non_romance_npcs"]
LATEST_BLOG = DEV_BLOGS[0]
SIMILAR_GAMES = DATA["similar_games"]
SIMILAR_TOTAL = len(SIMILAR_GAMES)
SIMILAR_UPCOMING = [g for g in SIMILAR_GAMES if g["status"] == "upcoming"]
SIMILAR_PLAYABLE = [g for g in SIMILAR_GAMES if g["status"] == "playable"]
SIMILAR_UPCOMING_COUNT = len(SIMILAR_UPCOMING)
SIMILAR_PLAYABLE_COUNT = len(SIMILAR_PLAYABLE)
SIMILAR_COOP_COUNT = sum(1 for g in SIMILAR_GAMES if g["coop"])
SIMILAR_SWITCH_COUNT = sum(1 for g in SIMILAR_GAMES if g["on_switch"])
SIMILAR_DEMO_COUNT = sum(1 for g in SIMILAR_GAMES if g["has_demo"])


def esc(value: str) -> str:
    return html_lib.escape(str(value), quote=True)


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


def img_tag(src: str, alt: str, *, loading: str = "lazy", cls: str = "") -> str:
    w, h = image_dims(src)
    cls_attr = f' class="{esc(cls)}"' if cls else ""
    return f'<img{cls_attr} src="{esc(src)}" width="{w}" height="{h}" alt="{esc(alt)}" loading="{esc(loading)}">'


THEME_CSS = f"/assets/witchbrook/theme.css?v={asset_ver('assets/witchbrook/theme.css')}"
HUB_CSS = f"/assets/witchbrook/hub.css?v={asset_ver('assets/witchbrook/hub.css')}"
FILTER_JS = f"/assets/witchbrook/characters-filter.js?v={asset_ver('assets/witchbrook/characters-filter.js')}"
UPDATES_JS = f"/assets/witchbrook/updates-filter.js?v={asset_ver('assets/witchbrook/updates-filter.js')}"
SIMILAR_JS = f"/assets/witchbrook/similar-filter.js?v={asset_ver('assets/witchbrook/similar-filter.js')}"
CHECKER_JS = f"/assets/witchbrook/preorder-checker.js?v={asset_ver('assets/witchbrook/preorder-checker.js')}"


def page_map() -> dict[str, dict]:
    return {p["slug"]: p for p in DATA["pages"]}


def route_for(slug: str) -> str:
    return f"/witchbrook/{slug}/" if slug else "/witchbrook/"


def fmt_text(template: str) -> str:
    return template.format(
        total=TOTAL_COVENMATES,
        revealed=REVEALED_COUNT,
        unrevealed=UNREVEALED_COUNT,
        areas=AREA_COUNT,
        markers=MAP_MARKERS_COUNT,
        updates=UPDATES_COUNT,
        official_blogs=OFFICIAL_BLOG_COUNT,
        steam_only=STEAM_ONLY_COUNT,
        oracle=ORACLE_COUNT,
        langs=LANG_COUNT,
        similar_total=SIMILAR_TOTAL,
        similar_upcoming=SIMILAR_UPCOMING_COUNT,
        similar_playable=SIMILAR_PLAYABLE_COUNT,
        stores=STORE_COUNT,
        regional_prices=REGIONAL_PRICE_COUNT,
        subjects=SUBJECT_COUNT,
    )


def render_nav(current_slug: str) -> str:
    links = []
    for item in DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        links.append(f'<a href="{item["href"]}"{cur}>{esc(item["label"])}</a>')
    return "".join(links)


def render_footer() -> str:
    updated = DATA["updated"]
    guide_links = "".join(
        f'<li><a href="{route_for(p["slug"])}">{esc(p["h1"])}</a></li>'
        for p in DATA["pages"]
        if p.get("footer")
    )
    recent_pages = sorted(
        [p for p in DATA["pages"] if p.get("footer") and p["slug"]],
        key=lambda p: p["updated"],
        reverse=True,
    )[:3]
    recent_links = "".join(
        f'<li><a href="{route_for(p["slug"])}">{esc(p["h1"])}</a> <small>({esc(p["updated"])})</small></li>'
        for p in recent_pages
    )
    official_links = "".join(
        f'<li><a href="{esc(o["url"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in DATA["official_links"]
    )
    return (
        '<footer class="site-footer" data-reg="witchbrook">'
        '<div class="wb-footer-inner">'
        '<div class="wb-footer-grid">'
        '<div class="wb-footer-brand">'
        "<strong>Witchbrook Guides</strong>"
        f"<p>Pre-launch coverage of Witchbrook College (Gone Gold), {UPDATES_COUNT} official developer updates ({OFFICIAL_BLOG_COUNT} dev blogs + {STEAM_ONLY_COUNT} Steam First Look), {AREA_COUNT} grouped Mossport areas ({MAP_MARKERS_COUNT} official map markers), {REVEALED_COUNT} revealed covenmates, and online co-op rules.</p>"
        "<p>Unofficial fan section published by Heartopia.Life. Not affiliated with Chucklefish or Robotality.</p>"
        "</div>"
        f'<div class="wb-footer-col"><h3>Core Guides</h3><ul>{guide_links}</ul></div>'
        f'<div class="wb-footer-col"><h3>Recently Updated</h3><ul>{recent_links}</ul></div>'
        f'<div class="wb-footer-col"><h3>Official Resources</h3><ul>{official_links}</ul></div>'
        "</div>"
        '<div class="wb-footer-bottom">'
        f"<span>Section updated {esc(updated)} · {esc(DATA['milestone_status'])} · Launch {esc(DATA['release_short'])}</span>"
        '<nav class="wb-footer-info" aria-label="Witchbrook section information">'
        '<a href="/witchbrook/about/">About</a>'
        '<a href="/witchbrook/contact/">Contact</a>'
        '<a href="/privacy/#witchbrook">Privacy</a>'
        '<a href="/#more-games">More games</a>'
        "</nav>"
        "</div>"
        "</div>"
        "</footer>"
    )


def render_related(slugs: list[str]) -> str:
    pm = page_map()
    cards = []
    for s in slugs:
        p = pm[s]
        cards.append(
            f'<a class="wb-related-card" href="{route_for(s)}">'
            f"<strong>{esc(p['h1'])}</strong>"
            f"<span>{esc(p['description'])}</span>"
            "</a>"
        )
    return (
        '<section class="wb-related" aria-labelledby="related-heading">'
        '<h2 id="related-heading">Related Witchbrook Guides</h2>'
        f'<div class="wb-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def strip_tags(raw_html: str) -> str:
    text = re.sub(r"<[^>]+>", "", raw_html)
    return html_lib.unescape(re.sub(r"\s+", " ", text)).strip()


def render_faq_block(faqs: list[dict[str, str]], heading: str = "Frequently Asked Questions") -> str:
    items = "".join(
        f"<details><summary>{esc(item['q'])}</summary><p>{item['a_html']}</p></details>"
        for item in faqs
    )
    return f'<section id="faq" class="wb-faq"><h2>{esc(heading)}</h2>{items}</section>'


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
                "acceptedAnswer": {"@type": "Answer", "text": strip_tags(item["a_html"])},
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
            {
                "@type": "ListItem",
                "position": 1,
                "name": "Witchbrook",
                "item": f"{SITE}/witchbrook/",
            },
            {
                "@type": "ListItem",
                "position": 2,
                "name": page["h1"],
                "item": url,
            },
        ],
    }


def clean_trailing_ws(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.splitlines()) + "\n"


def render_shell(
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
    nav_html = render_nav(slug)

    css_links = [f'<link rel="stylesheet" href="{THEME_CSS}">']
    for href in extra_css or []:
        css_links.append(f'<link rel="stylesheet" href="{href}">')

    schema_tags = "".join(
        '<script type="application/ld+json">'
        + json.dumps(s, ensure_ascii=False).replace("<", "\\u003c")
        + "</script>"
        for s in schemas
    )

    body_classes = ["witchbrook-theme"]
    if slug == "":
        body_classes.append("witchbrook-hub")
    elif not page.get("plain"):
        body_classes.extend(["witchbrook-guide", "guide-layout"])
    else:
        body_classes.append("witchbrook-info")

    head_scripts = REGULAR_HEAD_SCRIPTS if include_ads else UMAMI_GA_SCRIPTS
    tail_scripts = "".join(extra_scripts or [])
    if include_ads:
        tail_scripts += AD_UNITS

    lifecycle_attr = '' if page.get("plain") else ' data-lifecycle="pre-release"'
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
        f'<body class="{" ".join(body_classes)}" data-format="{esc(page["format"])}"{lifecycle_attr}>\n'
        '<a class="wb-skip" href="#main">Skip to content</a>\n'
        '<header class="wb-header"><div class="wb-header-inner">'
        f'<a class="wb-brand" href="/witchbrook/">Witchbrook<small>{esc(DATA["subtitle"])}</small></a>'
        f'<nav class="wb-nav" aria-label="Witchbrook navigation">{nav_html}</nav>'
        f'<details class="wb-mobile-nav"><summary>Menu</summary><nav aria-label="Witchbrook mobile navigation">{nav_html}</nav></details>'
        "</div></header>\n"
        f'<main id="main" class="wb-main">\n{main_html}\n</main>\n'
        f"{render_footer()}\n"
        f"{tail_scripts}\n"
        "</body>\n"
        "</html>\n"
    )
    return clean_trailing_ws(raw)


def hub_faqs() -> list[dict[str, str]]:
    names = ", ".join(c["name"] for c in REVEALED_COVENMATES)
    return [
        {
            "q": "Can you pre-order Witchbrook digitally or physically right now?",
            "a_html": 'No. As of December 31, 2026, digital pre-orders are not live on Steam, Nintendo eShop (Switch or Switch 2), PlayStation Store, or Xbox Store—only Wishlist buttons are active. Physical Standard and Collector\'s Editions arrive after the January 28, 2027 digital launch, with platforms and pre-order dates still unannounced. See the <a href="/witchbrook/preorder-editions/">Witchbrook Pre-Order, Price &amp; Editions Guide</a>.',
        },
        {
            "q": "When is the Witchbrook release date and has it gone gold?",
            "a_html": f"On December 16, 2026, Chucklefish confirmed that Witchbrook had passed console certification and <strong>gone gold</strong>, locking its simultaneous digital launch for <strong>{esc(DATA['release_date'])}</strong> across PC (Steam), Nintendo Switch, Nintendo Switch 2, PlayStation 5, Xbox One, and Xbox Series X|S. Read the full timeline in the <a href=\"/witchbrook/dev-updates/\">Witchbrook Dev Updates tracker</a>.",
        },
        {
            "q": "How much does Witchbrook cost and which Xbox Game Pass tiers list it?",
            "a_html": f"Chucklefish announced a <strong>{esc(DATA['price_usd'])}</strong> digital launch price, and {REGIONAL_PRICE_COUNT} Nintendo eShop markets already list identical Switch 1 and Switch 2 prices (including $24.99 USD, $29.99 CAD, ¥2,980 JPY, MX$422.00 MXN, and R$ 83,99 BRL), while EUR, GBP, Steam, PS5, and Xbox regional prices remain unpublished. On Microsoft platforms, Xbox Store lists Xbox Play Anywhere and Coming to Game Pass for <strong>PC Game Pass</strong> (PC only) and <strong>Xbox Game Pass Ultimate</strong>. See the <a href=\"/witchbrook/preorder-editions/#regional-pricing\">regional pricing &amp; 5-store buying guide</a>.",
        },
        {
            "q": "Does Witchbrook have local couch co-op or split-screen?",
            "a_html": 'No. Witchbrook supports 1–4 player online co-op only and does not include local same-screen split-screen. Read the <a href="/witchbrook/co-op-multiplayer/">Witchbrook Co-Op &amp; Crossplay Guide</a> for cottage unlocks, progression rules, Xbox Play Anywhere saves, and Switch 1/Switch 2 crossplay.',
        },
        {
            "q": "Is there a Witchbrook demo or Early Access listing right now?",
            "a_html": "No public playable demo and no Early Access listing appear on Steam (AppID 1846700) or console storefronts as of December 31, 2026. All pages in this section track official pre-launch information.",
        },
        {
            "q": "How many romanceable characters are in Witchbrook?",
            "a_html": f'Witchbrook lists {TOTAL_COVENMATES} romanceable covenmate slots with no gender restrictions, and romance is optional. {REVEALED_COUNT} characters are introduced so far ({esc(names)}), with {UNREVEALED_COUNT} slot still marked Coming soon. Browse birthdays, homes, and portraits in the <a href="/witchbrook/characters-romance/">Characters &amp; Romance Guide</a>.',
        },
        {
            "q": "Will Witchbrook run on Mac, Linux, Mobile, or Steam Deck?",
            "a_html": 'No Mac, Linux, PS4, iOS, or Android builds are announced; Steam lists Windows 10+ (64-bit), a quad-core CPU, 8 GB RAM, and a 4 GB VRAM DX11 GPU as minimum specs. The developers stated the game runs well through Proton on Steam Deck, while formal Valve Steam Deck verification status remains pending. See <a href="/witchbrook/co-op-multiplayer/#pc-specs">PC &amp; Steam Deck specs</a>.',
        },
        {
            "q": "What upcoming games like Witchbrook launch in 2027, and what can I play now?",
            "a_html": f'Confirmed 2027 releases include Monsterest (Feb 15, 2027 EA), Petal Runner (Mar 8, 2027), Grave Seasons (Mar 9, 2027, Game Pass), Neverway (2027), and co-op RPG My Time at Evershine (2027), with Wylde Society, Kitori Academy, and Haunted Chocolatier still TBA. Meanwhile, Songs of Glimmerwick, Moonlight Peaks, and Fields of Mistria 1.0 are already playable. Filter all {SIMILAR_TOTAL} titles in our <a href="/witchbrook/games-like-witchbrook/">Games Like Witchbrook Database</a>.',
        },
    ]


def build_hub(page: dict) -> str:
    lead_card = DATA["hub_cards"][0]
    rest_cards = DATA["hub_cards"][1:]
    rest_cards_html = "".join(
        f'<a class="wb-index-row" href="{esc(c["href"])}">'
        f'<span class="wb-index-num">{idx:02d}</span>'
        f'{img_tag(c["thumb"], c["alt"], loading="eager")}'
        f'<div class="wb-index-body"><strong>{esc(c["title"])}</strong><span>{esc(fmt_text(c["summary"]))}</span></div>'
        f'<span class="wb-index-arrow" aria-hidden="true">&rarr;</span>'
        "</a>"
        for idx, c in enumerate(rest_cards, start=2)
    )
    roster_pills = "".join(
        f'<a class="wb-coven-chip" href="/witchbrook/characters-romance/">'
        f'<img src="{esc(c["portrait"])}" width="40" height="40" alt="{esc(c["name"])} official character portrait" loading="eager">'
        f'<span><strong>{esc(c["name"])}</strong><small>{esc(c["birthday"])}</small></span>'
        "</a>"
        for c in REVEALED_COVENMATES
    )
    faqs = hub_faqs()
    lang_str = ", ".join(LANGUAGES)
    main_html = f"""
<section class="wb-college-stage" aria-label="Witchbrook launch overview">
  <div class="wb-stage-in">
    <div class="wb-stage-copy">
      <p class="wb-stage-kicker">
        <span class="wb-crest-tag">Gone Gold · Pre-Release Information</span>
        <span>Updated {esc(DATA['updated'])} · Mossport Enrollment</span>
      </p>
      <h1>{esc(page['h1'])}</h1>
      <p class="wb-stage-lead">Chucklefish &amp; Robotality's seaside magic-school life-sim RPG passed console certification and <strong>went gold</strong> for its <strong>{esc(DATA['release_date'])}</strong> digital launch at <strong>{esc(DATA['price_usd'])}</strong>, with Day One Xbox Game Pass and 1–4 player online co-op.</p>
      <div class="wb-fact-strip" aria-label="Witchbrook launch snapshot">
        <div><span>Release</span><strong>{esc(DATA['release_short'])}</strong></div>
        <div><span>Price</span><strong>{esc(DATA['price_usd'])} · Game Pass</strong></div>
        <div><span>Platforms</span><strong>PC · Switch 1/2 · PS5 · Xbox</strong></div>
        <div><span>Co-Op</span><strong>1–4 Online (No Split)</strong></div>
      </div>
      <div class="wb-hero-actions">
        <a class="wb-stage-btn-primary" href="/witchbrook/preorder-editions/">Pre-Order, Price &amp; Stores</a>
        <a class="wb-stage-btn-secondary" href="/witchbrook/gameplay-classes/">Gameplay &amp; Magic Classes</a>
      </div>
    </div>
    <figure class="wb-stage-frame">
      <span class="wb-frame-seal">Mossport · {LANG_COUNT} Languages</span>
      {img_tag('/assets/witchbrook/college-bridge.webp', 'A student witch flying on a broom across the stone bridge in front of Witchbrook College', loading='eager')}
    </figure>
  </div>
</section>

<div class="wb-coven-wrap">
  <section class="wb-coven-strip" aria-labelledby="roster-preview-heading">
    <div class="wb-coven-head">
      <div>
        <h2 id="roster-preview-heading">{REVEALED_COUNT} of {TOTAL_COVENMATES} Revealed Covenmates</h2>
        <p>Gender-unrestricted romance in Mossport ({UNREVEALED_COUNT} final slot still unrevealed on witchbrook.com).</p>
      </div>
      <a class="wb-coven-all" href="/witchbrook/characters-romance/">All {TOTAL_COVENMATES} profiles &rarr;</a>
    </div>
    <div class="wb-coven-rail">{roster_pills}</div>
  </section>
</div>

<div class="wb-hub-body">
<section class="wb-grimoire-section" data-hub-entries aria-label="Core Witchbrook guides">
  <div class="wb-grimoire-spread wb-cards">
    <a class="wb-lead-scroll" href="{esc(lead_card['href'])}">
      <div class="wb-lead-media">{img_tag(lead_card['thumb'], lead_card['alt'], loading='eager')}</div>
      <div class="wb-lead-copy">
        <span class="wb-lead-tag">01 · Buying &amp; Store Status</span>
        <strong>{esc(lead_card['title'])}</strong>
        <p>{esc(fmt_text(lead_card['summary']))}</p>
        <span class="wb-lead-cta">Check all {STORE_COUNT} stores &rarr;</span>
      </div>
    </a>
    <div class="wb-index-list">
      {rest_cards_html}
    </div>
  </div>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="latest-updates">
  <h2>Latest Pre-Launch Updates</h2>
  <ul class="wb-updates-list">
    <li><span class="wb-update-date">2026-12-31</span><span>Re-verified all {STORE_COUNT} storefronts across 16 Nintendo eShop markets plus Steam, Xbox, and PS Store (including Brazil at <strong>R$ 83,99 BRL</strong> on Switch 1 &amp; 2 eShop while Steam/PS5/Xbox Brazil and Eurozone incl. Portugal remain unpriced), and added a shareable <a href="/witchbrook/preorder-editions/#buying-checker">Platform &amp; Regional Price Checker</a>.</span></li>
    <li><span class="wb-update-date">2026-12-29</span><span>Verified official Nintendo eShop regional pricing across <strong>{REGIONAL_PRICE_COUNT} live markets</strong> ($24.99 USD, $29.99 CAD, ¥2,980 JPY, MX$422.00 MXN, R$ 83,99 BRL, COP, CLP, ARS, and PEN—identical on Switch 1 &amp; Switch 2) in the <a href="/witchbrook/preorder-editions/#regional-pricing">Pre-Order &amp; Regional Pricing Guide</a>.</span></li>
    <li><span class="wb-update-date">2026-12-23</span><span>Published the <a href="/witchbrook/preorder-editions/">Pre-Order, Price &amp; Editions Guide</a> auditing all {STORE_COUNT} official storefronts plus the <a href="/witchbrook/gameplay-classes/">Gameplay &amp; Magic Classes Guide</a> and <a href="/witchbrook/games-like-witchbrook/">18-Title Games Like Witchbrook Database</a>.</span></li>
    <li><span class="wb-update-date">2026-12-21</span><span>Published the <a href="/witchbrook/dev-updates/">Witchbrook Dev Updates &amp; Oracle Tracker</a> covering the Dec 16 Gone Gold announcement, all {UPDATES_COUNT} official developer updates ({OFFICIAL_BLOG_COUNT} dev blogs on witchbrook.com + {STEAM_ONLY_COUNT} Steam First Look), {ORACLE_COUNT} Witchbrook Oracle issues, and {LANG_COUNT} launch languages.</span></li>
  </ul>
</section>

<section id="release-platforms">
  <h2>Release Date, Price, Languages &amp; Platform Summary</h2>
  <p>On December 16, 2026, Chucklefish confirmed that Witchbrook had passed console certification and gone gold ahead of its <strong>{esc(DATA['release_date'])}</strong> launch at {esc(DATA['price_usd'])} ({REGIONAL_PRICE_COUNT} Nintendo eShop markets—including Canada at $29.99 CAD, Japan at ¥2,980 JPY, Mexico at MX$422.00 MXN, and Brazil at R$ 83,99 BRL—already list Switch 1/2 pricing while Eurozone incl. Spain/Portugal and GBP remain unpublished), with Xbox Store listing Coming to Game Pass (PC only &amp; Ultimate) and Xbox Play Anywhere. Digital pre-orders are not open on any store yet, and physical Standard and Collector's editions arrive after digital launch. Use the <a href="/witchbrook/preorder-editions/#buying-checker">interactive Platform &amp; Regional Price Checker</a> or visit the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">Witchbrook Steam Store page</a> to wishlist.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Detail</th><th>Confirmed Status</th><th>Notes</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Development Status</strong></td><td>Gone Gold (confirmed Dec 16, 2026)</td><td>Chucklefish confirmed console certification had passed; final pre-launch work covers bug fixes and localization review. <a href="/witchbrook/dev-updates/">Full dev log</a>.</td></tr>
        <tr><td><strong>Release Date</strong></td><td>{esc(DATA['release_date'])}</td><td>Simultaneous digital launch across PC and consoles.</td></tr>
        <tr><td><strong>Digital Price</strong></td><td>{esc(DATA['price_usd'])}</td><td>Physical Standard and Collector's editions follow post-launch (platforms TBD).</td></tr>
        <tr><td><strong>Platforms</strong></td><td>PC (Steam), Switch, Switch 2, PS5, Xbox One, Xbox Series X|S</td><td>Day One on Xbox Game Pass for PC and Xbox consoles.</td></tr>
        <tr><td><strong>Launch Languages ({LANG_COUNT})</strong></td><td>{esc(lang_str)}</td><td>Korean and Russian joined the launch roster in the Aug 2026 dev blog.</td></tr>
        <tr><td><strong>Multiplayer</strong></td><td>1–4 Player Online Co-Op</td><td>No local split-screen; typically unlocks within a couple of in-game days after college enrollment and starting your witch business; Switch 1/2 crossplay confirmed, cross-vendor matrix pending. <a href="/witchbrook/co-op-multiplayer/">Full breakdown</a>.</td></tr>
        <tr><td><strong>PC Minimum Specs</strong></td><td>Windows 10+ 64-bit, Quad-core CPU, 8 GB RAM, DX11 GPU (4 GB VRAM), 2 GB storage</td><td>No native Mac/Linux builds planned; developers report good Proton performance on Steam Deck (Valve badge pending).</td></tr>
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="magic-classes">
  <h2>Magic Classes, Merits &amp; Daily Loop</h2>
  <p>Daily life in Mossport balances Witchbrook College lessons, practical assignments, cottage upkeep, and running a witch delivery business (with Year 1 taking roughly 40–50 hours in studio playtests). Read the <a href="/witchbrook/gameplay-classes/">full Gameplay, Classes &amp; Customization Guide</a> for exam unlocks, Arcane Arts Demon Hunting, and the 11-layer character creator.</p>
  <div class="wb-card-grid">
    <div class="wb-card"><h3>Alchemy</h3><p>Forage Mossport flora and fauna to brew herbal teas, topical salves, and advanced potions.</p></div>
    <div class="wb-card"><h3>Astrology</h3><p>Nighttime Observatory sessions centered on constellation tracking and mana-based telescope exercises.</p></div>
    <div class="wb-card"><h3>Tarot &amp; Divination</h3><p>Daytime Observatory classes teaching tarot readings to advise townsfolk on love, travel, and finance.</p></div>
    <div class="wb-card"><h3>Rituals &amp; Arcane Arts</h3><p>Higher-tier studies covering ritual circles and demons, unlocked after passing Semester 1 and 2 exams.</p></div>
  </div>
</section>

<section id="stardew-comparison">
  <h2>Witchbrook vs Stardew Valley: Key Differences</h2>
  <p>Although Chucklefish originally published Stardew Valley, Witchbrook is developed in-house with Robotality around magic college academics and town life rather than industrial crop farming.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Feature</th><th>Witchbrook</th><th>Stardew Valley</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Core Fantasy</strong></td><td>Seaside magic college &amp; town slice-of-life in Mossport</td><td>Rural farming, livestock &amp; homesteading in Pelican Town</td></tr>
        <tr><td><strong>Progression Loop</strong></td><td>Classes, College Merits, semester exams, witch errands</td><td>High-volume agriculture, artisan processing, mine combat</td></tr>
        <tr><td><strong>Home Base</strong></td><td>Shadbrook Cottage, greenhouse garden &amp; 3 unlockable Yew Lane cottages</td><td>Large multi-acre farm plot with barns and sheds</td></tr>
        <tr><td><strong>Travel</strong></td><td>Foot, town bus, moped, and licensed broomstick flight</td><td>Foot, horse, minecarts, warp totems, and boat</td></tr>
        <tr><td><strong>Art &amp; Camera</strong></td><td>Detailed isometric pixel art with dynamic lighting</td><td>Classic top-down 2D pixel art</td></tr>
        <tr><td><strong>Co-Op</strong></td><td>1–4 player online co-op (no local split-screen)</td><td>Up to 4–8 players online and local split-screen on select platforms</td></tr>
      </tbody>
    </table>
  </div>
  <p>Looking for more options while waiting for January 28? Filter all {SIMILAR_TOTAL} verified 2027 releases and playable magic life sims in our <a href="/witchbrook/games-like-witchbrook/">Upcoming &amp; Playable Games Like Witchbrook Database</a>.</p>
</section>

<section id="launch-plan">
  <h2>Planned Post-Launch Updates</h2>
  <p>After Witchbrook releases on {esc(DATA['release_date'])}, planned updates for this section cover the 11th covenmate profile once introduced, live patch notes, verified gift preference tables, semester exam walkthroughs, broomstick license unlock steps, and live town shop hours.</p>
</section>

{render_faq_block(faqs, 'Witchbrook Pre-Launch FAQ')}

<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
</div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[faq_schema(SITE + route_for(""), faqs)],
        extra_css=[HUB_CSS],
        include_ads=True,
    )


def build_dev_updates(page: dict) -> str:
    cat_counts = {
        "milestone": sum(1 for b in DEV_BLOGS if b["category"] == "milestone"),
        "systems": sum(1 for b in DEV_BLOGS if b["category"] == "systems"),
        "world": sum(1 for b in DEV_BLOGS if b["category"] == "world"),
    }
    blog_rows = "".join(
        f'<tr data-date="{esc(b["date"])}" data-category="{esc(b["category"])}" data-channel="{esc(b["channel"])}">'
        f'<td><strong>{esc(b["date"])}</strong><br><small>{esc(b["channel"])}</small></td>'
        f'<td><strong>{esc(b["title"])}</strong></td>'
        f'<td><span class="wb-tag wb-tag-{"yes" if b["category"] == "milestone" else "tbd"}">{esc(b["category_label"])}</span></td>'
        f'<td>{esc(b["summary"])}</td>'
        "</tr>"
        for b in DEV_BLOGS
    )
    oracle_rows = "".join(
        "<tr>"
        f'<td><strong>{esc(o["issue"])}</strong></td>'
        f'<td>{esc(o["in_world_date"])}</td>'
        f'<td><strong>{esc(o["title"])}</strong></td>'
        f'<td>{esc(o["highlights"])}</td>'
        "</tr>"
        for o in ORACLE_ISSUES
    )
    lang_str = ", ".join(LANGUAGES)
    faqs = [
        {
            "q": "What is the latest Witchbrook dev update?",
            "a_html": 'The latest official update is <strong>Dev Blog: Multiplayer in Mossport</strong>, published on <strong>December 16, 2026</strong>. On that date, Chucklefish confirmed Witchbrook had passed console certification and gone gold, introduced Ann Cotton, Vivi Barcenas, and Klaus Landry, and published a full Q&amp;A covering multiplayer cottages, progression, and co-op romance rules.',
        },
        {
            "q": "Will Witchbrook be delayed again past January 28, 2027?",
            "a_html": "Chucklefish previously shifted Witchbrook out of its Winter 2025 target in October 2025, then locked January 28, 2027 in October 2026. On December 16, 2026, the studio confirmed the game had passed console certification and gone gold, leaving only final bug fixes and localization review ahead of launch.",
        },
        {
            "q": "Has The Witchbrook Oracle Issue #6 been released yet?",
            "a_html": f"No. As of December 21, 2026, the official Witchbrook website lists {ORACLE_COUNT} published issues of The Witchbrook Oracle (Issue #1 through Issue #5: The Quiet Side of Summer). The 11th covenmate slot is also still marked Coming soon.",
        },
        {
            "q": "Does Witchbrook use generative AI?",
            "a_html": "No generative AI disclosure appears on Witchbrook's official Steam store page (AppID 1846700). Chucklefish and Robotality emphasize handcrafted pixel art across their dev blogs, including 1,300 hand-drawn animation frames for the 11-layer clothing creator.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Dev Updates</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Gone Gold · Pre-Release</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · Latest Dev Blog: {esc(LATEST_BLOG['date'])} · Pre-release information</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Latest Witchbrook dev update ({esc(LATEST_BLOG['date'])}): Chucklefish confirmed Witchbrook has passed console certification and officially gone gold</strong>, locking its <strong>{esc(DATA['release_date'])}</strong> launch at {esc(DATA['price_usd'])} (Day One Xbox Game Pass). The December 16 <em>Multiplayer in Mossport</em> blog also detailed all 3 co-op cottages, character-tied progression, and co-op romance exclusivity.</p>
  <p>Between March 2025 and December 2026, Chucklefish and Robotality have published <strong>{UPDATES_COUNT} official developer updates</strong> ({OFFICIAL_BLOG_COUNT} dev blogs on witchbrook.com plus {STEAM_ONLY_COUNT} Steam First Look announcement) alongside <strong>{ORACLE_COUNT} issues of The Witchbrook Oracle</strong>.</p>
</div>

<p class="wb-scroll-hint">Swipe table horizontally to check development status, editions, and counts.</p>
<div class="wb-table-wrap">
  <table>
    <thead>
      <tr><th>Tracker Item</th><th>Current Official Status (Checked {esc(page['updated'])})</th><th>Details</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>Build Milestone</strong></td><td><span class="wb-tag wb-tag-yes">Gone Gold</span></td><td>On December 16, 2026, Chucklefish confirmed that Witchbrook had passed console certification and gone gold; studio completing final bug fixes and localization review.</td></tr>
      <tr><td><strong>Latest Dev Blog</strong></td><td><strong>{esc(LATEST_BLOG['date'])}</strong> — {esc(LATEST_BLOG['title'])}</td><td>Covers Gone Gold confirmation, Ann/Vivi/Klaus reveals, and full online co-op Q&amp;A.</td></tr>
      <tr><td><strong>Official Update Archive</strong></td><td><strong>{UPDATES_COUNT} official developer updates</strong></td><td>{OFFICIAL_BLOG_COUNT} dev blogs on witchbrook.com (Jun 2025 – Dec 2026) + {STEAM_ONLY_COUNT} Steam First Look announcement (Mar 27, 2025).</td></tr>
      <tr><td><strong>Witchbrook Oracle</strong></td><td><strong>{ORACLE_COUNT} issues live</strong></td><td>Issues #1–#5 published on witchbrook.com; Issue #6 has not been released yet.</td></tr>
      <tr><td><strong>Launch Languages</strong></td><td><strong>{LANG_COUNT} languages confirmed</strong></td><td>{esc(lang_str)}.</td></tr>
      <tr><td><strong>Physical Editions</strong></td><td>Standard &amp; Collector's Editions</td><td>Confirmed in development to launch after the January 28, 2027 digital release; specific physical platforms to be announced later.</td></tr>
      <tr><td><strong>Playable Demo / AI</strong></td><td>No Steam demo · No AI disclosure</td><td>No public demo on Steam (AppID 1846700); no generative AI disclosure listed on the Steam store page.</td></tr>
    </tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#latest-dev-update">Dec 16 Gone Gold Highlights</a>
  <a href="#dev-blog-archive">All {UPDATES_COUNT} Official Updates</a>
  <a href="#witchbrook-oracle">{ORACLE_COUNT} Witchbrook Oracle Issues</a>
  <a href="#languages-editions">Languages &amp; Physical Editions</a>
  <a href="#faq">FAQ</a>
</nav>

<figure class="wb-figure">
  {img_tag('/assets/witchbrook/gone-gold-celebration.webp', 'Golden celebration scene inside Witchbrook showing a crowned character seated at a table surrounded by golden ducks, trophies, coins, and gift boxes', loading='eager')}
  <figcaption>Official celebration scene shared with the December 16, 2026 announcement confirming Witchbrook has gone gold.</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="latest-dev-update">
  <h2>December 16, 2026 Dev Update: Gone Gold &amp; Multiplayer Breakdown</h2>
  <p>The final major pre-launch blog from Chucklefish and Robotality answered the most common pre-release questions ahead of January 28, 2027:</p>
  <ul>
    <li><strong>Gone Gold confirmation:</strong> On December 16, 2026, Chucklefish confirmed console certification had passed across launch platforms; remaining pre-launch work focuses on bug fixes and final localization review.</li>
    <li><strong>Quick multiplayer unlock:</strong> Online co-op (up to 4 players) unlocks quickly for most players—typically within a couple of in-game days once you enroll at Witchbrook College and open your witch business. Full rules are broken down in our <a href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Crossplay Guide</a>.</li>
    <li><strong>Three unlockable cottages &amp; solo permits:</strong> Inviting friends permanently unlocks the <strong>Sunroom</strong>, <strong>Overlook</strong>, and <strong>Waterwheel</strong> cottages on the host's land; solo players can still construct them by buying building permits from the College shop.</li>
    <li><strong>Telekinesis co-op decorating:</strong> Both host and guest players can cast the telekinesis spell during multiplayer sessions to rearrange furniture inside cottages.</li>
    <li><strong>Character vs host-world saves:</strong> Academic progress, Knowledge Collection, relationship stats, held inventory, and money travel with your character across worlds, while calendar date, cottages, and witch business progress stay attached to the host's world.</li>
    <li><strong>Co-op romance exclusivity:</strong> Multiple friends can date the same <a href="/witchbrook/characters-romance/">covenmate</a>, but once one player starts <strong>Going Steady</strong> with them, that character locks off from other players in that host world.</li>
  </ul>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/telekinesis-coop-decor.webp', 'Two Witchbrook co-op players holding glowing wands indoors to move living-room furniture with telekinesis while a red moped sits outside along the dirt road', loading='lazy')}
    <figcaption>Host and guest players using the telekinesis spell together to furnish a cottage interior (Dec 16, 2026 dev blog).</figcaption>
  </figure>
</section>

<section id="dev-blog-archive">
  <h2>Complete Official Developer Updates Timeline ({UPDATES_COUNT} Posts)</h2>
  <p>Search or filter all <strong>{UPDATES_COUNT} official developer updates</strong>—comprising the {OFFICIAL_BLOG_COUNT} dev blogs archived on the <a href="https://www.witchbrook.com/blog/" rel="noopener noreferrer" target="_blank">official Witchbrook Dev Blog</a> (using witchbrook.com dates) plus the {STEAM_ONLY_COUNT} March 27, 2025 Steam First Look announcement.</p>

  <div class="wb-filter-bar filter-bar" role="region" aria-label="Filter and sort official Witchbrook developer updates">
    <div class="wb-filter-field">
      <label for="wb-upd-search">Search updates, features, or characters</label>
      <input id="wb-upd-search" type="search" placeholder="e.g. Gone Gold, PS5, Korean, 11-layer, Waterwheel...">
    </div>
    <div class="wb-filter-field">
      <label for="wb-upd-cat">Topic category</label>
      <select id="wb-upd-cat">
        <option value="all">All {UPDATES_COUNT} updates</option>
        <option value="milestone">Milestones &amp; Release ({cat_counts['milestone']})</option>
        <option value="systems">Gameplay &amp; Systems ({cat_counts['systems']})</option>
        <option value="world">World &amp; Characters ({cat_counts['world']})</option>
      </select>
    </div>
    <div class="wb-filter-field">
      <label for="wb-upd-sort">Sort order</label>
      <select id="wb-upd-sort">
        <option value="newest">Newest first (2026 → 2025)</option>
        <option value="oldest">Oldest first (2025 → 2026)</option>
      </select>
    </div>
    <button id="wb-upd-reset" type="button" class="wb-filter-reset">Clear filter</button>
  </div>
  <p id="wb-upd-count" class="wb-filter-status" role="status" aria-live="polite">Showing {UPDATES_COUNT} of {UPDATES_COUNT} official developer updates.</p>
  <div id="wb-upd-empty" class="wb-empty-state" hidden>
    <span>No official developer updates match your search or category filter.</span>
    <button id="wb-upd-empty-reset" type="button" class="wb-filter-reset">Show all {UPDATES_COUNT}</button>
  </div>

  <p class="wb-scroll-hint">Swipe table horizontally to read confirmed takeaways from each official update.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Date &amp; Channel</th><th>Official Post</th><th>Category</th><th>Key Confirmed Details</th></tr>
      </thead>
      <tbody id="wb-upd-tbody">{blog_rows}</tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="witchbrook-oracle">
  <h2>The Witchbrook Oracle Archive ({ORACLE_COUNT} Published Issues)</h2>
  <p><strong>The Witchbrook Oracle</strong> is Mossport's illustrated in-world student newspaper edited by covenmate Eli Ivers. As of December 21, 2026, <strong>{ORACLE_COUNT} issues</strong> are published on the <a href="https://www.witchbrook.com/oracle/" rel="noopener noreferrer" target="_blank">official Witchbrook Oracle page</a>—Issue #6 has not dropped yet.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Issue</th><th>In-World Season</th><th>Headline</th><th>Featured Stories &amp; Lore</th></tr>
      </thead>
      <tbody>{oracle_rows}</tbody>
    </table>
  </div>
</section>

<section id="languages-editions">
  <h2>Confirmed Launch Languages, Physical Editions &amp; Studio Notes</h2>
  <div class="wb-card-grid">
    <div class="wb-card">
      <h3>{LANG_COUNT} Confirmed Launch Languages</h3>
      <p>{esc(lang_str)}. Final text batches reached translation teams in August 2026, with final localization QA continuing ahead of launch.</p>
    </div>
    <div class="wb-card">
      <h3>Digital &amp; Post-Launch Physical</h3>
      <p>Digital release is {esc(DATA['price_usd'])} across PC, Switch, Switch 2, PS5 (co-ported with PlayEveryWare), and Xbox (Game Pass Day One). Physical Standard and Collector's Editions arrive after digital launch, with exact physical platforms to be announced later.</p>
    </div>
    <div class="wb-card">
      <h3>Handcrafted Art &amp; Customization</h3>
      <p>Steam lists no generative AI disclosure on the store page. The character creator supports 11 simultaneous clothing layers (plus hair, fringes, and facial hair) totaling 1,300 hand-drawn animation frames.</p>
    </div>
  </div>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/winter-broom-coop.webp', 'Three Witchbrook co-op players named Rafe, Rory, and Niamh flying brooms down a snowy evening street in Chester Farm while business requests appear at top left', loading='lazy')}
    <figcaption>Winter evening broom flight in online co-op near Chester Farm showing active witch business delivery objectives at top left.</figcaption>
  </figure>
  <p>Wait until {esc(DATA['release_date'])} or want something to play right now? Browse {SIMILAR_TOTAL} verified 2027 upcoming releases and playable alternatives in our <a href="/witchbrook/games-like-witchbrook/">Games Like Witchbrook Database</a>.</p>
</section>

{render_faq_block(faqs, 'Witchbrook Dev Updates FAQ')}
{render_related(page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        extra_scripts=[f'<script src="{UPDATES_JS}" defer></script>'],
        include_ads=True,
    )


def build_preorder_editions(page: dict) -> str:
    store_rows = "".join(
        f'<tr data-platform="{esc(s["id"])}" data-label="{esc(s["platform"])}" '
        f'data-status="{esc(s["preorder_status"])}" data-price="{esc(s["price_display"])}" '
        f'data-size="{esc(s["file_size"])}" data-online="{esc(s["online_sub"])}" '
        f'data-highlights="{esc(s["highlights"])}">'
        f"<td><strong>{esc(s['platform'])}</strong></td>"
        f"<td>{esc(s['preorder_status'])}</td>"
        f"<td>{esc(s['price_display'])}</td>"
        f"<td>{esc(s['file_size'])}</td>"
        f"<td>{esc(s['highlights'])}</td>"
        "</tr>"
        for s in STOREFRONTS
    )
    regional_rows = "".join(
        f'<tr data-region="{esc(r["code"])}" data-label="{esc(r["region"])}" '
        f'data-currency="{esc(r["currency"])}" data-eshop-price="{esc(r["switch1_price"])}" '
        f'data-notes="{esc(r["notes"])}">'
        f"<td><strong>{esc(r['region'])}</strong></td>"
        f"<td><strong>{esc(r['switch1_price'])} {esc(r['currency'])}</strong></td>"
        f"<td>{esc(r['notes'])}</td>"
        "</tr>"
        for r in REGIONAL_PRICES
    )
    platform_options = "".join(
        f'<option value="{esc(s["id"])}">{esc(s["platform"])}</option>'
        for s in STOREFRONTS
    )
    region_options = "".join(
        f'<option value="{esc(r["code"])}">{esc(r["region"])} ({esc(r["switch1_price"])} {esc(r["currency"])} eShop)</option>'
        for r in REGIONAL_PRICES
    ) + "".join(
        f'<option value="{esc(r["code"])}" data-label="{esc(r["region"])}" '
        f'data-currency="{esc(r["currency"])}" data-notes="{esc(r["notes"])}">'
        f'{esc(r["region"])} ({esc(r["currency"])} — pending)</option>'
        for r in PENDING_REGIONS
    )
    default_store = next((s for s in STOREFRONTS if s["id"] == "switch2"), STOREFRONTS[0])
    default_region = REGIONAL_PRICES[0]
    faqs = [
        {
            "q": "Can you pre-order Witchbrook on Steam, Switch, PS5, or Xbox?",
            "a_html": "No. As of December 31, 2026, none of the five official digital storefronts (Steam, Nintendo Switch eShop, Nintendo Switch 2 eShop, PlayStation Store, or Xbox Store) list active digital pre-orders or pre-order bonuses. All five currently offer Wishlist or coming-soon tracking ahead of the January 28, 2027 digital launch.",
        },
        {
            "q": "How much does Witchbrook cost and are regional prices confirmed?",
            "a_html": f"Chucklefish announced a $24.99 USD digital launch price, and as of December 31, 2026, {REGIONAL_PRICE_COUNT} official Nintendo eShop markets display identical prices for Switch 1 and Switch 2: $24.99 USD, $29.99 CAD, ¥2,980 JPY, MX$422.00 MXN, R$ 83,99 BRL, $72.999,00 COP, $19.999,00 CLP, $38.720,00 ARS (pre-local-tax), and S/79,99 PEN. Eurozone (EUR, including Spain, Portugal, Germany, and France), UK (GBP), Australia (AUD), New Zealand (NZD), Steam, PS5, and Xbox storefronts have not published regional prices yet.",
        },
        {
            "q": "When can you pre-order the Witchbrook physical Standard or Collector's Edition?",
            "a_html": "Physical Standard and Collector's Editions are confirmed in development to arrive after the January 28, 2027 digital launch so they do not impact the release schedule. As of December 31, 2026, Chucklefish has not announced physical pre-order dates, retail partners, prices, or target platforms.",
        },
        {
            "q": "Which Xbox Game Pass tiers list Witchbrook, and does it support Xbox Play Anywhere?",
            "a_html": "Witchbrook is confirmed for Day One on Xbox Game Pass, and the official Microsoft Store listing specifies Coming to Game Pass under PC only (PC Game Pass) and Ultimate (Xbox Game Pass Ultimate)—not Essential or Premium. The same store listing confirms Xbox Play Anywhere, Smart Delivery, and Xbox cloud saves across PC, Xbox One, Xbox Series X|S, and supported handhelds.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Pre-Order, Price &amp; Editions</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Gone Gold · Pre-Release</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · All {STORE_COUNT} official stores &amp; {REGIONAL_PRICE_COUNT} priced eShop markets · Pre-release information</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>As of December 31, 2026, no digital or physical pre-orders are open for Witchbrook.</strong> All {STORE_COUNT} official stores offer <strong>Wishlist</strong> tracking only ahead of the <strong>{esc(DATA['release_date'])}</strong> digital launch (<strong>{esc(DATA['price_usd'])}</strong> announced, with <strong>{REGIONAL_PRICE_COUNT} Nintendo eShop markets</strong> already showing live Switch 1 &amp; Switch 2 prices including <strong>$29.99 CAD</strong>, <strong>¥2,980 JPY</strong>, <strong>MX$422.00 MXN</strong>, and <strong>R$ 83,99 BRL</strong>, while Eurozone EUR, GBP, Steam, PS5, and Xbox regional prices remain unpublished). Physical Standard and Collector's Editions launch post-release with platforms and dates TBD.</p>
</div>

<p class="wb-scroll-hint">Swipe table horizontally to compare live status, pricing, file size, and features across all {STORE_COUNT} stores.</p>
<div class="wb-table-wrap">
  <table id="storefronts-table">
    <thead>
      <tr><th>Storefront / Platform</th><th>Live Status (Dec 31)</th><th>Price / Access</th><th>File Size</th><th>Verified Storefront &amp; Official Notes</th></tr>
    </thead>
    <tbody>{store_rows}</tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#buying-checker">Platform &amp; Region Checker</a>
  <a href="#which-version">Which Version to Buy</a>
  <a href="#storefront-proof">Storefront Status Checks</a>
  <a href="#physical-editions">Physical &amp; Collector's Editions</a>
  <a href="#regional-pricing">Regional Prices &amp; Release Time</a>
  <a href="#unsupported-platforms">Not Listed &amp; Pitfalls</a>
  <a href="#faq">FAQ</a>
</nav>

<figure class="wb-figure">
  {img_tag('/assets/witchbrook/store-nintendo-switch2.webp', 'Official Nintendo US eShop page for Witchbrook on Nintendo Switch 2 showing Digital edition, $24.99 price, heart wishlist icon, and disabled Releases 1/28/27 button', loading='eager')}
  <figcaption>Nintendo Switch 2 US eShop listing showing $24.99 Digital pricing (matching Switch 1) and the inactive Releases 1/28/27 button.</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="buying-checker">
  <h2>Platform &amp; Regional Price Checker (Shareable)</h2>
  <p>Select your platform and region to verify current storefront pricing, online co-op subscription requirements, and download size as of December 31, 2026, or copy a direct link for co-op friends.</p>
  <div class="wb-filter-bar filter-bar" role="region" aria-label="Check Witchbrook platform and regional storefront pricing">
    <div class="wb-filter-field">
      <label for="wb-buy-platform">Platform / Storefront</label>
      <select id="wb-buy-platform">{platform_options}</select>
    </div>
    <div class="wb-filter-field">
      <label for="wb-buy-region">Region / Currency</label>
      <select id="wb-buy-region">{region_options}</select>
    </div>
    <div class="wb-checker-actions">
      <button id="wb-buy-share" type="button" class="wb-share-btn">Copy Share Link</button>
      <button id="wb-buy-reset" type="button" class="wb-filter-reset">Reset</button>
    </div>
  </div>
  <div class="wb-checker-result" role="status" aria-live="polite">
    <h3 id="wb-buy-out-title">{esc(default_store['platform'])} — {esc(default_region['region'])}</h3>
    <div class="wb-checker-grid">
      <div class="wb-checker-item"><span>Current Official Price</span><strong id="wb-buy-out-price">{esc(default_region['switch1_price'])} {esc(default_region['currency'])} (Live on Nintendo eShop; Switch 1 &amp; 2 identical)</strong></div>
      <div class="wb-checker-item"><span>Storefront Status</span><strong id="wb-buy-out-status">{esc(default_store['preorder_status'])}</strong></div>
      <div class="wb-checker-item"><span>Online Co-Op &amp; Access</span><strong id="wb-buy-out-sub">{esc(default_store['online_sub'])}</strong></div>
      <div class="wb-checker-item"><span>Download / Storage</span><strong id="wb-buy-out-size">{esc(default_store['file_size'])}</strong></div>
    </div>
    <p id="wb-buy-out-note" class="wb-checker-note">{esc(default_region['notes'])} {esc(default_store['highlights'])}</p>
    <p id="wb-buy-share-status" class="wb-share-status" aria-live="polite"></p>
  </div>
</section>

<section id="which-version">
  <h2>Which Platform Version Should You Buy?</h2>
  <p>Chucklefish announced a <strong>{esc(DATA['price_usd'])}</strong> digital baseline (with {REGIONAL_PRICE_COUNT} Nintendo eShop markets already priced and EUR, GBP, Steam, PS5, and Xbox regional prices still pending), so the best edition depends on whether you want Game Pass access, shared PC+Xbox ownership, Steam Deck portability, or Switch 2 120 Hz TV output:</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Your Setup</th><th>Recommended Version</th><th>Why It Wins</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>PC + Xbox / Game Pass Ultimate</strong></td><td><strong>Xbox / Microsoft Store</strong></td><td>Confirmed for Day One on Xbox Game Pass, with the Microsoft Store subscriptions box listing <strong>PC Game Pass</strong> (<em>PC only</em>) and <strong>Xbox Game Pass Ultimate</strong>. Buying digitally unlocks <strong>Xbox Play Anywhere</strong> (Xbox One, Series X|S, Windows PC, and supported handhelds) with shared Xbox cloud saves and Smart Delivery.</td></tr>
        <tr><td><strong>PC / Steam Deck / Family Sharing</strong></td><td><strong>PC (Steam)</strong></td><td>No extra online subscription for <a href="/witchbrook/co-op-multiplayer/">1–4 player co-op</a>, supports Steam Cloud and Steam Family Sharing, and developers report smooth Proton performance on Steam Deck (official Valve verification pending).</td></tr>
        <tr><td><strong>Nintendo Switch 2 Owner</strong></td><td><strong>Nintendo Switch 2 eShop</strong></td><td>Lists the same <strong>$24.99</strong> US eShop price and <strong>1.2 GB</strong> estimated footprint as Switch 1, adds native <strong>120 Hz TV output</strong> on compatible displays, supports Nintendo Account family-group lending, and pairs with developer-confirmed Day One Switch 1 crossplay.</td></tr>
        <tr><td><strong>Nintendo Switch 1 / Switch Lite</strong></td><td><strong>Nintendo Switch eShop</strong></td><td>$24.99 USD ($29.99 CAD / ¥2,980 JPY / MX$422 MXN / R$ 83,99 BRL) digital price, 1.2 GB estimated size, supports Handheld mode on <strong>Nintendo Switch Lite</strong> (standard Switch Lite notice applies for features requiring detachable Joy-Con), and is listed as <strong>Supported on Nintendo Switch 2</strong> for backward compatibility. Note: Switch 1 and Switch 2 are separate eShop listings and no upgrade-pack policy has been announced.</td></tr>
        <tr><td><strong>PlayStation 5 / Remote Play</strong></td><td><strong>PlayStation Store (PS5)</strong></td><td>PS5 digital launch with Remote Play support; requires PS Plus for online co-op (optional if playing solo). No PS4 version has been announced.</td></tr>
        <tr><td><strong>Cartridge / Boxed Collector</strong></td><td><strong>Wait for Physical Announcement</strong></td><td>Hold off until Chucklefish reveals physical Standard &amp; Collector's Edition platforms, contents, and retail partners—or play digitally via Game Pass at launch while waiting.</td></tr>
      </tbody>
    </table>
  </div>
</section>

<section id="storefront-proof">
  <h2>Official Storefront Checks: Wishlist &amp; Subscription Rules</h2>
  <ul>
    <li><strong>PC (Steam):</strong> Open the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">official Steam Store page</a> to click <em>Add to your wishlist</em>. Steam currently shows <em>Planned Release Date: Jan 28, 2027</em> with no Pre-Purchase button and no demo listed.</li>
    <li><strong>Nintendo Switch 1 &amp; Switch 2:</strong> Both US listings on the <a href="https://www.nintendo.com/us/store/products/witchbrook-switch-2/" rel="noopener noreferrer" target="_blank">Nintendo US eShop</a> (separate entries for Switch 1 and Switch 2) display <strong>$24.99</strong>, a <strong>1.2 GB</strong> estimated file size, Nintendo Account family-group lending, and NSO Save Data Cloud, with the release button inactive until January 28, 2027.</li>
    <li><strong>Xbox &amp; Windows PC:</strong> Visit the <a href="https://www.xbox.com/en-US/games/store/witchbrook/9P54Q8W3TF4W" rel="noopener noreferrer" target="_blank">Xbox Store listing</a> to wishlist or verify your tier. Alongside official Day One Xbox Game Pass confirmation, the store's <em>Coming to these subscriptions</em> section explicitly lists <strong>PC only</strong> (PC Game Pass) and <strong>Ultimate</strong> (Xbox Game Pass Ultimate)—not Essential or Premium.</li>
    <li><strong>PlayStation 5:</strong> Search <em>Witchbrook</em> on the PlayStation Store (US concept ID <code>10016633</code>) to add it to your Wishlist. The US PlayStation Store lists Remote Play support and PS Plus for online co-op.</li>
  </ul>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/store-xbox-gamepass.webp', 'Official Xbox US Store page for Witchbrook displaying Coming to Game Pass, Optimized for Xbox Series X|S, Smart Delivery, Xbox Play Anywhere, Get Game Pass Coming to Ultimate, and Add to Wishlist buttons', loading='lazy')}
    <figcaption>Xbox Store header showing Coming to Game Pass, Optimized for Xbox Series X|S, Smart Delivery, Xbox Play Anywhere, Get Game Pass (Coming to Ultimate), and Add to Wishlist.</figcaption>
  </figure>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/store-ps5-wishlist.webp', 'Official US PlayStation Store page for Witchbrook showing Announced status, Add to Wishlist button, Releases on 1/28/2027 07:00 AM EST timestamp, PS Plus online requirement, and Remote Play support', loading='lazy')}
    <figcaption>US PlayStation Store listing showing Announced / Add to Wishlist status and a 1/28/2027 07:00 AM EST (12:00 PM UTC) timestamp on that storefront.</figcaption>
  </figure>
  <figure class="wb-figure wb-figure-compact">
    {img_tag('/assets/witchbrook/store-steam-wishlist.webp', 'Official Steam store coming-soon notice for Witchbrook reading Planned Release Date Jan 28, 2027 and Add to your wishlist', loading='lazy')}
    <figcaption>Steam coming-soon panel showing wishlist-only status with no Pre-Purchase option.</figcaption>
  </figure>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="physical-editions">
  <h2>Physical Standard &amp; Collector's Editions: What Is Confirmed</h2>
  <p>In the October 28, 2026 release date announcement (<a href="/witchbrook/dev-updates/">tracked in our Dev Updates archive</a>), Chucklefish confirmed both a <strong>Physical Standard Edition</strong> and a <strong>Physical Collector's Edition</strong>:</p>
  <ul>
    <li><strong>Post-launch timing:</strong> Chucklefish stated physical editions will arrive a little while <em>after</em> the initial digital release to avoid impacting the release schedule and ensure they feel special for physical media collectors.</li>
    <li><strong>Platforms still TBD:</strong> Chucklefish has not announced which platforms will receive physical copies—or how Nintendo Switch 2 physical media will be packaged.</li>
    <li><strong>Contents &amp; pricing still TBD:</strong> As of December 31, 2026, no boxed MSRP, collector's contents, retail partner, or physical pre-order window has been announced. Avoid paying early on unofficial key resellers or placeholder pre-order pages.</li>
  </ul>
</section>

<section id="regional-pricing">
  <h2>Regional Pricing ({REGIONAL_PRICE_COUNT} Live eShop Markets), Pre-Load &amp; Release Time</h2>
  <p>Official Nintendo eShop price feeds re-checked on December 31, 2026 confirm identical Switch 1 and Switch 2 digital prices across <strong>{REGIONAL_PRICE_COUNT} markets</strong> in the Americas and Japan (including Brazil at <strong>R$ 83,99 BRL</strong>), while Eurozone (incl. Spain, Portugal, Germany, and France), UK, Australian, New Zealand, Steam, PlayStation 5, and Xbox storefronts have not published regional pricing yet:</p>
  <p class="wb-scroll-hint">Swipe table horizontally to check Switch 1 and Switch 2 official eShop prices by region.</p>
  <div class="wb-table-wrap">
    <table id="regional-prices-table">
      <thead>
        <tr><th>Region</th><th>Switch 1 &amp; Switch 2 eShop</th><th>Verified Storefront Notes (Dec 31)</th></tr>
      </thead>
      <tbody>{regional_rows}</tbody>
    </table>
  </div>
  <ul>
    <li><strong>Eurozone (Spain, Portugal, Germany, France), UK, Australia &amp; New Zealand still unpriced:</strong> Official Nintendo eShop product pages are live across Europe (including Spain and Portugal), the UK, Australia, and New Zealand as unreleased listings, but as of December 31, 2026 none display a final EUR, GBP, AUD, or NZD price yet. Treat third-party estimates (such as &euro;24.99) as unconfirmed until the official storefront updates.</li>
    <li><strong>Steam, PS5 &amp; Xbox regional pricing (incl. Brazil &amp; Portugal):</strong> Steam (US/BR/PT/ES/MX/GB), PlayStation Store (US &amp; Brazil pt-BR), and Xbox Store (US/BR/PT/ES/MX) do not display regional purchase prices yet—note that any EUR, BRL, or MXN prices visible near the Xbox Store header belong to Xbox Game Pass subscription tiers rather than Witchbrook's standalone purchase price.</li>
    <li><strong>Unlock time note:</strong> As of December 31, 2026, only the <strong>US PlayStation Store</strong> page displays an exact timestamp (<strong>January 28, 2027 at 07:00 AM EST / 12:00 PM UTC</strong> on the US PlayStation Store only). Steam, Nintendo eShop, and Xbox have not yet published a global unlock schedule—do not assume the US PS Store hour applies to every storefront until Chucklefish publishes a launch-time map.</li>
    <li><strong>Pre-load &amp; download size:</strong> No digital pre-load window has been announced as of December 31, 2026. Expect a compact download: Nintendo US eShop lists <strong>1.2 GB</strong> (estimated) on both Switch 1 and Switch 2, and Steam requires <strong>2 GB</strong> of free storage.</li>
  </ul>
</section>

<section id="unsupported-platforms">
  <h2>Not Listed at Launch &amp; Common Buying Pitfalls</h2>
  <div class="wb-card-grid">
    <div class="wb-card">
      <h3>No Mobile (iOS / Android)</h3>
      <p>No Android, iOS, or iPad version of Witchbrook has been announced. Any site offering a "Witchbrook APK" or "free mobile download" is unofficial and unsafe.</p>
    </div>
    <div class="wb-card">
      <h3>No PS4, Native Mac, Linux, or Epic</h3>
      <p>PlayStation lists PS5 only (no PS4). PC storefronts announced so far are Steam and Microsoft Store (Windows 10+ 64-bit), with no native macOS, Linux, or Epic Games Store build announced.</p>
    </div>
    <div class="wb-card">
      <h3>Gone Gold Launch Status (No EA / DLC Listed)</h3>
      <p>On December 16, 2026, Chucklefish confirmed Witchbrook passed console certification and went gold for its January 28, 2027 digital launch; no Early Access listing, public demo, or paid DLC is listed as of December 31, 2026.</p>
    </div>
  </div>
</section>

{render_faq_block(faqs, 'Witchbrook Pre-Order & Editions FAQ')}
{render_related(page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        extra_scripts=[f'<script src="{CHECKER_JS}" defer></script>'],
        include_ads=True,
    )


def build_gameplay_classes(page: dict) -> str:
    subject_rows = "".join(
        "<tr>"
        f"<td><strong>{esc(m['subject'])}</strong></td>"
        f"<td>{esc(m['location'])}</td>"
        f"<td>{esc(m['unlock_stage'])}</td>"
        f"<td>{esc(m['skills'])}</td>"
        "</tr>"
        for m in MAGIC_SUBJECTS
    )
    faqs = [
        {
            "q": "Does Witchbrook have combat or Demon Hunting?",
            "a_html": "Official Steam descriptions and dev blogs confirm that Witchbrook's Arcane Arts classes cover rituals and Demon Hunting, co-op players on-screen together share Knowledge Collection discoveries when banishing a demon, and the Thorn Woods are reserved for Journeyman-ranked witches. Detailed encounter mechanics have not been demonstrated ahead of the January 28, 2027 launch.",
        },
        {
            "q": "Can you play as a male character in Witchbrook?",
            "a_html": "Yes. In the Express Yourself! dev blog, Senior Artist Jade Evans confirmed there are no gender restrictions on character creation or fashion: every hairstyle, fringe, facial hair option, and piece of clothing can be mixed freely regardless of gender.",
        },
        {
            "q": "How long is Witchbrook to beat?",
            "a_html": "In the Life at Witchbrook dev blog, the developers noted that playing through the first in-game year took around 40 to 50 hours in internal playtests depending on playstyle. After graduation, players can continue as postgrads to finish the Knowledge Collection, improve exam grades, and expand their witch business.",
        },
        {
            "q": "Are there pets in Witchbrook?",
            "a_html": "You start with Fable, your late aunt's greedy cottage familiar who helps kick off your witch business, and you can pet dogs around Mossport for Wellbeing bonuses. Wild animals also visit your garden with gifts and later attract magical critters, though a separate equippable pet-taming system has not been formally detailed pre-launch.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Gameplay, Classes &amp; Customization</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Gone Gold · Pre-Release</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · Official dev blog mechanics · Pre-release information</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Witchbrook pairs Witchbrook College classes and exams with running your own witch delivery business in Mossport.</strong> Studio playtests put Year 1 at roughly <strong>40–50 hours</strong> with open postgrad play, and character creation is <strong>100% gender-free</strong> across 11 clothing layers.</p>
</div>

<section id="year-1-loop">
  <h2>Your Year 1 Gameplay Loop (6 Core Steps)</h2>
  <ol>
    <li><strong>Move into Shadbrook Cottage &amp; enroll:</strong> Inherit your late aunt's two-story cottage, meet her greedy familiar <strong>Fable</strong>, and join <strong>Professor Carlyle's</strong> coven at Witchbrook College.</li>
    <li><strong>Run your Witch Business to fund tuition:</strong> Take requests from Mossport residents, craft teas, salves, or potions, deliver orders by moped (or broom after earning your license), and run a stall at the <strong>Sunday Market</strong>.</li>
    <li><strong>Pay for classes &amp; finish weekly assignments:</strong> Use business earnings to attend Alchemy, Tarot, Astrology, and later Arcane Arts lessons; consult townsfolk and borrow school library books (return them on time) to earn <strong>College Merits</strong> for the college shop and exam entry.</li>
    <li><strong>Build your Knowledge Collection &amp; sit exams:</strong> Track discovered herbs, growth times, and recipes in your Knowledge Collection, practice in coven mock-exam study groups, and use your earned Merits to enter semester exams—where your marks depend on accumulated knowledge.</li>
    <li><strong>Learn new spells &amp; unlock dangerous zones:</strong> Each completed exam entitles you to one-on-one spell tuition from Professor Carlyle—expanding beyond your starter <strong>Telekinesis</strong> wand spell to ingredient guidance, broom flight, and Journeyman access to the <strong>Thorn Woods</strong>.</li>
    <li><strong>Protect your Wellbeing &amp; renovate home:</strong> Pet dogs, walk in nature, hang out with <a href="/witchbrook/characters-romance/">covenmates</a>, and decorate your cottage and herb garden for daily income, deal, relationship, and exam bonuses.</li>
  </ol>
</section>

<nav class="toc" aria-label="On this page">
  <a href="#year-1-loop">Year 1 Loop</a>
  <a href="#magic-curriculum">{SUBJECT_COUNT} Magic Disciplines</a>
  <a href="#combat-demon-hunting">Demon Hunting &amp; Thorn Woods</a>
  <a href="#character-creation">11-Layer Character Creator</a>
  <a href="#cottage-garden">Cottage, Garden &amp; Fable</a>
  <a href="#game-length">Playtime &amp; Postgrad</a>
  <a href="#faq">FAQ</a>
</nav>

<figure class="wb-figure">
  {img_tag('/assets/witchbrook/alchemy-class.webp', 'Professor Wixx addressing students inside the Witchbrook College Alchemy Laboratory beside a golden cauldron, herb shelves, and wooden workbenches', loading='eager')}
  <figcaption>Professor Wixx leading a practical demonstration inside the Witchbrook College Alchemy Laboratory.</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="magic-curriculum">
  <h2>{SUBJECT_COUNT} Confirmed Magic Disciplines, Exams &amp; Spells</h2>
  <p>Magic in Mossport is taught as a practical vocation rather than an innate bloodline. Passing exams in earlier semesters unlocks advanced classes, higher academic ranks (from Apprentice toward Journeyman), and private spell lessons with Professor Carlyle:</p>
  <p class="wb-scroll-hint">Swipe table horizontally to compare classroom locations, unlock timing, and skills.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Discipline</th><th>Campus Location</th><th>Unlock Stage</th><th>Confirmed Gameplay &amp; Uses</th></tr>
      </thead>
      <tbody>{subject_rows}</tbody>
    </table>
  </div>
  <ul>
    <li><strong>Starter wand spell (Telekinesis):</strong> Immediately available once you get your wand—used to lift and rearrange heavy cottage furniture in solo or <a href="/witchbrook/co-op-multiplayer/">online co-op</a>.</li>
    <li><strong>Exam-unlocked spells:</strong> Confirmed examples include ingredient-tracking guidance spells, licensed broomstick flight across <a href="/witchbrook/mossport-map/">Mossport</a>, and higher-rank ritual and demon-banishing studies.</li>
    <li><strong>Wellbeing bonuses:</strong> Tallied at the end of every in-game day. Staying out too late or upsetting friends lowers Wellbeing, while petting dogs, nature walks, and socializing grant higher income, better shop deals, extra gifts, and stronger exam performance.</li>
  </ul>
</section>

<section id="combat-demon-hunting">
  <h2>Combat, Demon Hunting &amp; Thorn Woods: What Is Confirmed</h2>
  <p>Witchbrook centers on magic-college life simulation, crafting, and social RPG progression, alongside two supernatural danger systems confirmed in official Steam descriptions and dev blogs:</p>
  <ul>
    <li><strong>Arcane Arts &amp; Demon Hunting:</strong> Passing Semester 1 and 2 exams opens Arcane Arts classes—described in the <em>Back to School</em> dev blog as "the realm of rituals and demons." The December 16 co-op blog also confirms that co-op players on-screen together share Knowledge Collection discoveries when banishing a demon.</li>
    <li><strong>Thorn Woods (Journeyman-only danger zone):</strong> Steam's official overview warns that the Thorn Woods beyond Mossport Trails are strictly for Journeyman-ranked witches with nerves of steel.</li>
    <li><strong>Pre-launch boundary:</strong> Chucklefish has not yet released an uncut Demon Hunting gameplay walkthrough ahead of the {esc(DATA['release_short'])} release, so exact encounter controls and difficulty rules remain to be documented at launch.</li>
  </ul>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/ritual-circle.webp', 'Two witches standing inside a glowing green pentagram ritual circle in the Arcane Arts classroom beside a green-flame fireplace and broom racks', loading='lazy')}
    <figcaption>An Arcane Arts ritual circle session inside Witchbrook College, unlocked after passing Semester 1 and 2 exams.</figcaption>
  </figure>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="character-creation">
  <h2>Character Creation: Play as Male, 11 Clothing Layers &amp; Calico Fashion</h2>
  <p>Detailed in the November 2025 <em>Express Yourself!</em> dev blog by Senior Artist Jade Evans, Witchbrook's character creator is completely <strong>gender-unrestricted</strong>:</p>
  <ul>
    <li><strong>Can you play as male?</strong> Yes. Any player can freely combine hairstyles, separate fringes (bangs), facial hair, skin tones, and all clothing silhouettes with zero gender locks.</li>
    <li><strong>11 simultaneous clothing layers:</strong> Wear up to 11 clothing and accessory layers at once (not counting hair, fringes, and facial hair), animated across <strong>1,300+ hand-drawn 2D frames</strong> in 8 isometric directions.</li>
    <li><strong>60+ base garments with RGB recoloring:</strong> Five dynamic clothing masks ("dress" top, shirt, trousers, long skirt, short skirt) project 60+ base designs—from vests and corsets to biker jackets—with custom RGB palette swapping.</li>
    <li><strong>Mossport Salon &amp; Calico boutique:</strong> Change hair, hair color, or facial hair anytime at Mossport's salon, and browse curated clothing brands (such as the gothic line <strong>Labyrinthe</strong>) at <strong>Calico</strong>, where covenmate Hana Satō works part-time.</li>
  </ul>
</section>

<section id="cottage-garden">
  <h2>Shadbrook Cottage Renovation, Gardens, Outbuildings &amp; Critters</h2>
  <p>Your late aunt's two-story fixer-upper along Yew Lane doubles as your craft workshop, botanical garden, and social hub:</p>
  <ul>
    <li><strong>Harbour Home furniture shop:</strong> Run by dad-and-daughter shopkeepers <strong>Justin and Violet</strong> in the Docklands, stocking daily rotating furniture sets in multiple colourways, wallpapers (per wall), flooring (per room), rugs, pillars, and individually toggleable floor and desk lamps.</li>
    <li><strong>Grid clutter &amp; Telekinesis decorating:</strong> Stack books and trinkets on shelves using a placement grid, hang posters and seasonal wreaths on walls, and move pieces effortlessly with your Telekinesis spell.</li>
    <li><strong>Wild Flower garden shop &amp; beekeeping:</strong> Buy planters, seeds, tileable paths, fences, and decor (from cozy homesteads to gothic cemeteries) at Wild Flower. Letting wildflowers expand naturally keeps beehives happy and makes the resulting honey even sweeter.</li>
    <li><strong>Greenhouse &amp; placeable huts:</strong> Unlock a <strong>Greenhouse</strong> outbuilding to grow seasonal herbs out of season year-round, plus additional huts that bring College tools onto your own land.</li>
    <li><strong>Familiar &amp; wildlife (pets note):</strong> Your greedy cottage familiar <strong>Fable</strong> anchors the opening storyline, town dogs can be petted for Wellbeing, wild animals visit your garden with friendship gifts, and later on magical critters may make your garden home.</li>
  </ul>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/cottage-garden.webp', 'Student witch in a straw hat casting a raincloud spell over raised flower beds next to a wooden glass greenhouse in the Shadbrook Cottage garden', loading='lazy')}
    <figcaption>Tending raised herb planters beside the unlockable Greenhouse outbuilding at Shadbrook Cottage.</figcaption>
  </figure>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/cottage-interior.webp', 'Two-story Shadbrook Cottage interior showing a kitchen at left and a student casting a wand telekinesis spell with a hand cursor to arrange living-room armchairs', loading='lazy')}
    <figcaption>Rearranging living-room furniture inside the two-story Shadbrook Cottage using the Telekinesis wand spell.</figcaption>
  </figure>
</section>

<section id="game-length">
  <h2>How Long to Beat Witchbrook, Free Time &amp; Postgrad Mode</h2>
  <p>According to Chucklefish's June 2026 development update, internal playtests of the <strong>first in-game year alone took around 40–50 hours</strong> depending on how deeply you engage with clubs, festivals, birdwatching, bug-catching, fishing, cooking contests, and covenmate visual-novel storylines.</p>
  <p>Graduation does not end your save: you can stay on as a <strong>postgrad witch</strong> to complete every entry in the Knowledge Collection, retake exams for higher marks, and keep growing your Mossport witch business. Ready to check pricing and storefront availability? Head to our <a href="/witchbrook/preorder-editions/">Pre-Order, Price &amp; Editions Guide</a>, compare alternatives in our <a href="/witchbrook/games-like-witchbrook/">Games Like Witchbrook Database</a>, or visit the <a href="https://www.witchbrook.com/" rel="noopener noreferrer" target="_blank">official Witchbrook website</a>.</p>
</section>

{render_faq_block(faqs, 'Witchbrook Gameplay & Classes FAQ')}
{render_related(page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_characters(page: dict) -> str:
    rows = []
    for idx, c in enumerate(COVENMATES):
        tag = (
            '<span class="wb-tag wb-tag-yes">Revealed</span>'
            if c["status"] == "revealed"
            else '<span class="wb-tag wb-tag-tbd">Coming Soon</span>'
        )
        search_blob = f"{c['name']} {c['birthday']} {c['home']} {c['details']}".lower()
        rows.append(
            f'<tr data-order="{idx}" data-name="{esc(c["name"])}" data-season="{c["season_order"]}" data-status="{esc(c["status"])}" data-search="{esc(search_blob)}">'
            f'<td><div class="wb-char-cell">'
            f'<img class="wb-char-avatar" src="{esc(c["portrait"])}" width="48" height="48" alt="{esc(c["name"])} official character portrait" loading="lazy">'
            f'<strong>{esc(c["name"])}</strong></div></td>'
            f"<td>{tag}</td>"
            f"<td>{esc(c['birthday'])}</td>"
            f"<td>{esc(c['home'])}</td>"
            f"<td>{esc(c['details'])}</td>"
            "</tr>"
        )
    npc_rows = "".join(
        "<tr>"
        f"<td><strong>{esc(n['name'])}</strong></td>"
        f"<td>{esc(n['role'])}</td>"
        f"<td>{esc(n['where'])}</td>"
        f"<td>{esc(n['details'])}</td>"
        "</tr>"
        for n in NON_ROMANCE_NPCS
    )
    faqs = [
        {
            "q": "How many romanceable characters are in Witchbrook?",
            "a_html": f"Chucklefish lists {TOTAL_COVENMATES} romanceable covenmate slots on witchbrook.com. {REVEALED_COUNT} are officially introduced with portraits, birthdays, and addresses, while {UNREVEALED_COUNT} slot remains marked Coming soon.",
        },
        {
            "q": "Are romance options gender-locked in Witchbrook?",
            "a_html": 'No. You can date any of the 11 covenmates regardless of gender, and player character creation itself has zero gender locks across hair, facial hair, and clothing. See our <a href="/witchbrook/gameplay-classes/#character-creation">11-layer character creator breakdown</a>.',
        },
        {
            "q": "Is marriage confirmed in Witchbrook?",
            "a_html": "Not yet. Official dev blogs confirm dates, confessions, Going Steady exclusive relationships, and breakups via Post Office stationery cards, while a formal marriage system has not been officially confirmed ahead of the January 28, 2027 launch.",
        },
        {
            "q": "Can two co-op players date the same character?",
            "a_html": 'Two players can both ask the same covenmate out on dates, but as soon as one player enters Going Steady with them, that covenmate locks off from other players in that host world. You cannot Go Steady with another multiplayer friend, though you can share a cottage or bed. See the <a href="/witchbrook/co-op-multiplayer/#coop-dating-rules">Co-Op &amp; Crossplay Guide</a>.',
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Characters &amp; Romance</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill">Pre-Release Information</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · Data: {esc(DATA['data_version'])}</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Witchbrook has {TOTAL_COVENMATES} romanceable covenmate slots</strong>, and <strong>{REVEALED_COUNT} have been officially introduced</strong>: Hana Satō, Eli Ivers, Cormac Fitzroy, Pip Marin, Evadne Gladwin, Leif Blomgren, Kiara Chandra, Vivi Barcenas, Klaus Landry, and <strong>Ann Cotton</strong>. One final covenmate slot is still marked Coming soon. Romance is optional and unrestricted by gender.</p>
  <p>Exact gift preference tables, heart thresholds, and hourly schedules are planned for post-launch updates once verified in the live {esc(DATA['release_short'])} build.</p>
</div>

<div class="wb-filter-bar filter-bar" role="region" aria-label="Filter and sort Witchbrook romanceable characters">
  <div class="wb-filter-field">
    <label for="wb-char-search">Search name, birthday, or address</label>
    <input id="wb-char-search" type="search" placeholder="e.g. Sato, Ann Cotton, Winter, Adelard...">
  </div>
  <div class="wb-filter-field">
    <label for="wb-char-status">Reveal status</label>
    <select id="wb-char-status">
      <option value="all">All {TOTAL_COVENMATES} covenmate slots</option>
      <option value="revealed">Revealed ({REVEALED_COUNT})</option>
      <option value="unrevealed">Coming soon ({UNREVEALED_COUNT})</option>
    </select>
  </div>
  <div class="wb-filter-field">
    <label for="wb-char-sort">Sort order</label>
    <select id="wb-char-sort">
      <option value="default">Official roster order</option>
      <option value="name-asc">Name (A–Z)</option>
      <option value="birthday-asc">Birthday (Spring → Winter)</option>
      <option value="status">Reveal status</option>
    </select>
  </div>
  <button id="wb-char-reset" type="button" class="wb-filter-reset">Clear filter</button>
</div>
<p id="wb-char-count" class="wb-filter-status" role="status" aria-live="polite">Showing {TOTAL_COVENMATES} of {TOTAL_COVENMATES} romanceable covenmate slots.</p>
<div id="wb-char-empty" class="wb-empty-state" hidden>
  <span>No covenmates match your current search or filter.</span>
  <button id="wb-char-empty-reset" type="button" class="wb-filter-reset">Show all {TOTAL_COVENMATES}</button>
</div>

<p class="wb-scroll-hint">Swipe table horizontally to view birthdays, home addresses, and profiles.</p>
<div class="wb-table-wrap">
  <table>
    <thead>
      <tr><th>Covenmate</th><th>Status</th><th>Birthday</th><th>Home Address</th><th>Official Profile</th></tr>
    </thead>
    <tbody id="wb-char-tbody">{"".join(rows)}</tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#romance-mechanics">How Romance Works</a>
  <a href="#date-cards">Post Office Date Cards</a>
  <a href="#coop-dating">Co-Op Dating Rules</a>
  <a href="#npc-faculty-customization">Faculty, NPCs &amp; Marriage</a>
  <a href="#faq">FAQ</a>
</nav>

<figure class="wb-figure">
  {img_tag('/assets/witchbrook/calico-romance.webp', 'Interior apartment above Calico in Mossport showing a heart reaction icon above a pink-haired classmate', loading='eager')}
  <figcaption>Heart reaction during a visit to Hana's apartment above Calico in Mossport.</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="romance-mechanics">
  <h2>How Dating and Friendship Work in Mossport</h2>
  <p>Every covenmate and resident follows a real-time routine that shifts with time of day, weather, and season across <a href="/witchbrook/mossport-map/">Mossport</a>.</p>
  <ul>
    <li><strong>Track classmates on your map:</strong> In-game map icons help locate covenmates as they move between classes, shifts, and home addresses.</li>
    <li><strong>No forced romance:</strong> Staying platonic unlocks full friendships without gating college graduation or core story events.</li>
    <li><strong>Personal storylines:</strong> Each covenmate progresses on their own timeline into hangouts, sleepovers, and character-specific arcs.</li>
  </ul>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/college-hallway.webp', 'Witchbrook College North Hallway with stained-glass windows and students chatting on benches', loading='lazy')}
    <figcaption>Students mingling along the stained-glass North Hallway inside Witchbrook College.</figcaption>
  </figure>
</section>

<section id="date-cards">
  <h2>Post Office Cards, Planning Dates &amp; Going Steady</h2>
  <p>Witchbrook uses a dedicated <strong>stationery card system</strong> to manage relationship milestones:</p>
  <ol>
    <li><strong>Send cards for milestones:</strong> Send specialized cards to invite classmates on dates, confess romantic feelings, confirm "going steady" status, or break up cleanly if you change direction.</li>
    <li><strong>Customize your dates:</strong> Pick venues around Mossport—from seaside strolls to cozy cafés—producing tailored date outcomes that can go smoothly or turn awkward.</li>
    <li><strong>Combine gifts with shared time:</strong> Daily conversation, gifts, and seasonal events raise bond progress alongside formal date cards.</li>
  </ol>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="coop-dating">
  <h2>Romance &amp; Going Steady Rules in 4-Player Co-Op</h2>
  <p>The December 16, 2026 <a href="/witchbrook/dev-updates/#latest-dev-update">Multiplayer in Mossport dev blog</a> confirmed how romance works when playing <a href="/witchbrook/co-op-multiplayer/">online co-op</a>:</p>
  <ul>
    <li><strong>First to Go Steady locks the covenmate:</strong> Multiple friends can ask the same covenmate out on dates, but once one player begins <strong>Going Steady</strong> with them, that covenmate becomes locked off from other players in that host world.</li>
    <li><strong>No player-to-player Going Steady:</strong> You can only Go Steady with covenmates, not other multiplayer friends—though friends can live in the same cottage and share a bed.</li>
    <li><strong>Guest relationships across worlds:</strong> Relationship points travel with your character when joining a friend's world, while your Going Steady status stays tied to the world where you first entered it. If your favored covenmate is single in the host's world and your relationship points qualify, you can ask them to Go Steady there right away.</li>
  </ul>
</section>

<section id="npc-faculty-customization">
  <h2>Confirmed Non-Romance NPCs, Marriage Status &amp; Player Gender Freedom</h2>
  <p>Beyond the {TOTAL_COVENMATES} romanceable covenmates, official pages and dev blogs have introduced key college faculty, shopkeepers, and your cottage familiar (with 4 more College characters and 10 more Mossport residents still marked <em>coming soon</em> on witchbrook.com):</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Character</th><th>Role</th><th>Location</th><th>Confirmed Details</th></tr>
      </thead>
      <tbody>{npc_rows}</tbody>
    </table>
  </div>
  <ul>
    <li><strong>Marriage status:</strong> Official pre-launch announcements confirm dating, confessions, <strong>Going Steady</strong>, and breakups; a post-graduation marriage system has not been officially announced as of December 23, 2026.</li>
    <li><strong>Play as any gender:</strong> You can freely create male, female, or gender-nonconforming witches with unrestricted hairstyles, facial hair, and 11 clothing layers—see the <a href="/witchbrook/gameplay-classes/#character-creation">Gameplay &amp; Customization Guide</a>.</li>
  </ul>
</section>

{render_faq_block(faqs, 'Characters & Romance FAQ')}
{render_related(page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        extra_scripts=[f'<script src="{FILTER_JS}" defer></script>'],
        include_ads=True,
    )


def build_coop(page: dict) -> str:
    faqs = [
        {
            "q": "Does Witchbrook have local couch co-op or split-screen on Switch or PC?",
            "a_html": "No. Witchbrook supports 1–4 player online co-op only and does not include local same-screen split-screen or couch co-op on any platform.",
        },
        {
            "q": "Can Nintendo Switch 1 and Nintendo Switch 2 players play Witchbrook together?",
            "a_html": "Yes. Developer updates confirmed Day One crossplay between Nintendo Switch and Nintendo Switch 2, with each player needing their own console, game copy, and Nintendo Switch Online subscription.",
        },
        {
            "q": "Is full crossplay between PC, PS5, Xbox, and Switch confirmed?",
            "a_html": "Switch 1 to Switch 2 Day One crossplay is explicitly confirmed, while exact cross-vendor pairing rules (such as Steam with PS5 or Switch) have not yet been published in a full official crossplay FAQ. Avoid buying mismatched platforms solely for cross-vendor co-op until Chucklefish publishes the complete launch matrix.",
        },
        {
            "q": "Can I keep playing my Witchbrook character if the multiplayer host is offline?",
            "a_html": "Yes. You cannot enter a host's world while they are offline, but your character's academic progress, Knowledge Collection, relationship points, inventory, and money carry with your character so you can continue playing solo on your own save calendar.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Co-Op &amp; Crossplay</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Updated for Dec 16 Dev Blog</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · Pre-release information, subject to final launch build</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Witchbrook supports 1–4 player online co-op on every launch platform, with NO local couch co-op or split-screen.</strong> For most players, multiplayer typically unlocks within a couple of in-game days after enrolling at Witchbrook College and opening your witch business. Day One crossplay between <strong>Nintendo Switch and Nintendo Switch 2</strong> is confirmed, while full cross-vendor pairings remain unconfirmed.</p>
</div>

<p class="wb-scroll-hint">Swipe table horizontally to check subscription and crossplay status per platform.</p>
<div class="wb-table-wrap">
  <table>
    <thead>
      <tr><th>Platform</th><th>Price / Access</th><th>Online Co-Op &amp; Subscription</th><th>Couch Split-Screen</th><th>Crossplay Status</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>PC (Steam)</strong></td><td>{esc(DATA['price_usd'])} (separate from PC Game Pass)</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · No extra sub</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Cross-vendor matrix TBD</span></td></tr>
      <tr><td><strong>PC (Xbox Game Pass)</strong></td><td>Day One Game Pass (Xbox Store lists PC only &amp; Ultimate · Play Anywhere)</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Active PC Game Pass / Ultimate</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Xbox Play Anywhere &amp; Cross-Gen</span> · Cross-vendor TBD</td></tr>
      <tr><td><strong>Nintendo Switch 2</strong></td><td>{esc(DATA['price_usd'])} digital (1.2 GB · 120 Hz TV)</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires NSO</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 1 Confirmed (Day 1)</span></td></tr>
      <tr><td><strong>Nintendo Switch</strong></td><td>{esc(DATA['price_usd'])} digital (1.2 GB)</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires NSO</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 2 Confirmed (Day 1)</span></td></tr>
      <tr><td><strong>Xbox Series X|S &amp; One</strong></td><td>{esc(DATA['price_usd'])} digital · Day One Game Pass Ultimate (Smart Delivery)</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Owned copy requires Xbox Game Pass Essential, Premium, or Ultimate for console online play</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Xbox Play Anywhere &amp; Cross-Gen</span> · Cross-vendor TBD</td></tr>
      <tr><td><strong>PlayStation 5</strong></td><td>{esc(DATA['price_usd'])} digital (Remote Play supported)</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires PS Plus</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Cross-vendor matrix TBD</span></td></tr>
    </tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#unlock-multiplayer">How to Unlock &amp; Join</a>
  <a href="#couch-coop">Couch Co-Op Verdict</a>
  <a href="#yew-lane">3 Co-Op Cottages</a>
  <a href="#progression-rules">Character vs Host Saves</a>
  <a href="#coop-dating-rules">Co-Op Dating &amp; Offline Host</a>
  <a href="#cross-save">Cross-Save &amp; Play Anywhere</a>
  <a href="#switch-crossplay">Switch 1/2 Setup</a>
  <a href="#pc-specs">PC &amp; Steam Deck</a>
  <a href="#faq">FAQ</a>
</nav>

<figure class="wb-figure wb-figure-compact">
  {img_tag('/assets/witchbrook/steam-coop-features.webp', 'Official Witchbrook Steam store feature list showing Single-player, Online Co-op, Steam Cloud, Family Sharing, and Full Controller Support for Xbox and PlayStation controllers', loading='eager')}
  <figcaption>Official Steam store capability panel confirming Online Co-op and full Xbox/PlayStation controller support, with no Local Co-op or Split-Screen tag.</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="unlock-multiplayer">
  <h2>How to Unlock &amp; Start Multiplayer</h2>
  <p>Per the December 16, 2026 <a href="/witchbrook/dev-updates/#latest-dev-update">Multiplayer in Mossport dev blog</a>, online co-op opens quickly for most players—typically within a couple of in-game days:</p>
  <ol>
    <li><strong>Enroll at Witchbrook College</strong> and complete the opening introduction.</li>
    <li><strong>Start your witch business</strong> in Mossport to unlock hosting options.</li>
    <li><strong>Invite friends or open your lobby:</strong> Hosts can invite up to 3 guests directly, or toggle <strong>Invite Only</strong> off in the Multiplayer Session screen so Steam friends can join from their Friend List.</li>
  </ol>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/multiplayer-session-ui.webp', 'Witchbrook in-game Multiplayer Session lobby UI showing four player slots named Claire, Mildred, Jade, and Bean with Invite Only toggle and End Session, Kick, View Profile, and Back buttons', loading='lazy')}
    <figcaption>In-game Multiplayer Session menu displaying four player slots, the Invite Only toggle, and host moderation controls.</figcaption>
  </figure>
</section>

<section id="couch-coop">
  <h2>Local Couch Co-Op Verdict</h2>
  <p>Witchbrook does not include same-screen split-screen or single-device local co-op on PC, Switch, Switch 2, PS5, or Xbox. Two people playing together in the same room need <strong>two separate devices and two copies of the game</strong> (or Game Pass access on supported PC/Xbox hardware) connected online.</p>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/coop-festival.webp', 'Online co-op players including Josh, Millie, and Ethan gathering at a Mossport market with stalls and the Dough Bros truck', loading='lazy')}
    <figcaption>Online co-op players with visible nameplates exploring a seasonal Mossport market together.</figcaption>
  </figure>
  <p>Need local split-screen or an active co-op magic life sim before {esc(DATA['release_short'])}? Filter all {SIMILAR_COOP_COUNT} verified co-op titles in our <a href="/witchbrook/games-like-witchbrook/">Games Like Witchbrook Database</a>.</p>
</section>

<section id="yew-lane">
  <h2>3 Multiplayer Cottages: Sunroom, Overlook &amp; Waterwheel</h2>
  <p>Inviting friends expands your residential plot around <strong>Shadbrook Cottage along Yew Lane</strong> with three dedicated cottages: <strong>Sunroom</strong>, <strong>Overlook</strong>, and <strong>Waterwheel</strong>.</p>
  <ul>
    <li><strong>Permanent unlock on the host's land:</strong> Each additional player permanently unlocks their cottage in the host's world as soon as they join, and those cottages stay built even if you later play offline solo.</li>
    <li><strong>Flexible living arrangements:</strong> Guests can move into separate cottages or bunk together inside a single house.</li>
    <li><strong>Available for solo players too:</strong> Playing solo and want the extra cottages? Purchase a <strong>building permit from the College shop</strong> on campus to construct them yourself.</li>
    <li><strong>Shared telekinesis decorating:</strong> Both host and guest players can cast the <strong>telekinesis spell</strong> during multiplayer sessions to move furniture and furnish cottages freely.</li>
  </ul>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/yew-lane-cottages-map.webp', 'In-game Mossport map centered on Shadbrook Cottage and Yew Lane showing three additional multiplayer cottages nestled beside the stream west of Chester Farm', loading='lazy')}
    <figcaption>Expanded player lands around Shadbrook Cottage and Yew Lane showing the three extra co-op cottages along the creek.</figcaption>
  </figure>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/waterwheel-cottage-winter.webp', 'Snow-covered Waterwheel cottage in Witchbrook during winter showing its stone facade, wooden upper terrace, and large timber waterwheel beside the stream', loading='lazy')}
    <figcaption>The Waterwheel multiplayer cottage in winter—unlocked via co-op or a solo College shop building permit.</figcaption>
  </figure>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="progression-rules">
  <h2>What Carries With Your Character vs Stays in the Host's World</h2>
  <p>Witchbrook splits multiplayer saves cleanly between portable character progress and host-owned world state:</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>System</th><th>Tied To</th><th>Confirmed Co-Op Rule (Dec 16 Dev Blog)</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>College Classes, Exams &amp; Graduation</strong></td><td><span class="wb-tag wb-tag-yes">Character</span></td><td>Personal progression you keep across worlds; attend classes individually, pass your own exams, and earn the "Study with a friend" bonus when studying together.</td></tr>
        <tr><td><strong>Knowledge Collection</strong></td><td><span class="wb-tag wb-tag-yes">Character (shared on-screen)</span></td><td>Foraging, crafting new magical items, or banishing a demon shares discovered knowledge with all co-op players currently on-screen with you.</td></tr>
        <tr><td><strong>Held Inventory, Money &amp; Relationship Points</strong></td><td><span class="wb-tag wb-tag-yes">Character</span></td><td>Your wallet, held items, and <a href="/witchbrook/characters-romance/">covenmate</a> relationship stats travel with your character when returning to solo play or joining another world.</td></tr>
        <tr><td><strong>Calendar Date &amp; Season</strong></td><td><span class="wb-tag wb-tag-tbd">Host World</span></td><td>Time matches whichever world you load into. Visiting a friend in Winter does not advance your solo save's calendar date when you return offline.</td></tr>
        <tr><td><strong>Witch Business &amp; Dropbox Earnings</strong></td><td><span class="wb-tag wb-tag-tbd">Host World</span></td><td>Team up to name the business, craft orders, and deliver requests to rank up the host's business; earnings arrive in the dropbox for players to split—or take.</td></tr>
        <tr><td><strong>Cottages &amp; Yew Lane Layout</strong></td><td><span class="wb-tag wb-tag-tbd">Host World</span></td><td>Sunroom, Overlook, and Waterwheel cottages belong to the host's land permanently once unlocked.</td></tr>
        <tr><td><strong>Festival Mini-Games &amp; Tokens</strong></td><td><span class="wb-tag wb-tag-tbd">Team Pool + Personal Spend</span></td><td>Events like Halloween trick-or-treating pool tokens toward team goals, but event shop purchases only spend the tokens you personally accrued.</td></tr>
      </tbody>
    </table>
  </div>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/study-session-ui.webp', 'Witchbrook Study Session UI showing New Knowledge, Merits Earned, and the Study with a friend bonus slot', loading='lazy')}
    <figcaption>In-game Study Session notebook displaying the dedicated bonus slot for studying with a friend.</figcaption>
  </figure>
</section>

<section id="coop-dating-rules">
  <h2>Co-Op Dating Exclusivity &amp; Playing When the Host Is Offline</h2>
  <ul>
    <li><strong>Going Steady locks a covenmate per host world:</strong> Multiple friends can ask the same <a href="/witchbrook/characters-romance/">covenmate</a> on dates, but the moment one player begins <strong>Going Steady</strong> with them, that covenmate locks off from all other players in that world.</li>
    <li><strong>Guest Going Steady behavior:</strong> Your relationship points carry into a friend's world, while Going Steady status only applies in the host world where you first entered it. If that covenmate is still single in your friend's world, adequate points let you ask them to Go Steady immediately.</li>
    <li><strong>Friends cannot Go Steady with each other:</strong> Going Steady is limited to NPC covenmates, though multiplayer friends can share a cottage and even the same bed.</li>
    <li><strong>Multiple save slots &amp; offline hosts:</strong> Witchbrook supports multiple characters on separate save slots. If a friend hosting your shared world is offline, you cannot enter their world without them—but you can load that same character directly into single-player mode on your own solo calendar date.</li>
  </ul>
</section>

<section id="cross-save">
  <h2>Cross-Save, Xbox Play Anywhere &amp; Cloud Sync Status</h2>
  <p>Verified storefront listings on December 23, 2026 confirm ecosystem-level cloud saves, while full cross-vendor cross-save (such as moving a Steam save onto PS5 or Nintendo Switch) has not been announced:</p>
  <ul>
    <li><strong>Xbox Play Anywhere (Xbox + Windows PC):</strong> Official Microsoft Store specs confirm <strong>Xbox Play Anywhere</strong>, <strong>Smart Delivery</strong>, <strong>Xbox cloud saves</strong>, and <strong>Xbox cross-platform / cross-gen multiplayer</strong> across Xbox One, Xbox Series X|S, Windows PC, and supported Windows handhelds.</li>
    <li><strong>Nintendo Switch &amp; Switch 2:</strong> Both US eShop pages confirm <strong>Nintendo Switch Online Save Data Cloud</strong> and <strong>Nintendo Account family-group lending</strong>; Switch 1 builds are officially listed as supported on Switch 2.</li>
    <li><strong>Steam &amp; PlayStation 5:</strong> Steam supports <strong>Steam Cloud</strong> and <strong>Family Sharing</strong>, while PS5 supports <strong>Remote Play</strong>. Need help choosing a storefront or checking pre-order status? Read our <a href="/witchbrook/preorder-editions/">Pre-Order, Price &amp; Editions Guide</a>.</li>
  </ul>
</section>

<section id="switch-crossplay">
  <h2>Nintendo Switch &amp; Switch 2 Co-Op Checklist</h2>
  <p>Nintendo Switch and Nintendo Switch 2 players can join the same online <a href="/witchbrook/mossport-map/">Mossport</a> session from Day One. Exact console invite menus have not been shown pre-launch, but the required hardware and subscriptions are clear:</p>
  <ol>
    <li><strong>Separate consoles:</strong> Two Switch 1 units, two Switch 2 units, or one of each.</li>
    <li><strong>Individual game copies:</strong> Each console requires its own {esc(DATA['price_usd'])} digital copy (physical edition platforms have not been announced yet).</li>
    <li><strong>Nintendo Switch Online:</strong> Active NSO memberships are required for online co-op on Nintendo hardware.</li>
  </ol>
</section>

<section id="pc-specs">
  <h2>PC Requirements &amp; Steam Deck Status</h2>
  <p>On the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">official Steam store page</a>, Witchbrook lists <strong>Windows 10+ (64-bit)</strong>, a quad-core CPU, <strong>8 GB RAM</strong>, a DirectX 11 GPU with at least <strong>4 GB VRAM</strong>, and <strong>2 GB available storage</strong> as minimum requirements. Native Mac and Linux builds are not planned; the developers stated the game runs well through Proton on Steam Deck, though official Valve Steam Deck Verification status is still pending.</p>
  <figure class="wb-figure wb-figure-compact">
    {img_tag('/assets/witchbrook/steam-pc-specs.webp', 'Official Witchbrook Steam system requirements panel listing Windows 10 64-bit, Quad-core CPU, 8 GB RAM, 4 GB VRAM DX11 GPU, and 2 GB storage', loading='lazy')}
    <figcaption>Steam store PC system requirements panel for Witchbrook (AppID 1846700).</figcaption>
  </figure>
</section>

{render_faq_block(faqs, 'Co-Op & Crossplay FAQ')}
{render_related(page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_map(page: dict) -> str:
    area_rows = "".join(
        "<tr>"
        f"<td><strong>{esc(a['area'])}</strong></td>"
        f"<td>{esc(a['zone'])}</td>"
        f"<td>{esc(a['official_markers'])}</td>"
        f"<td>{esc(a['activities'])}</td>"
        "</tr>"
        for a in AREA_GROUPS
    )
    faqs = [
        {
            "q": "Where can I open the official interactive Map of Mossport?",
            "a_html": 'Chucklefish hosts the official clickable preview at <a href="https://www.witchbrook.com/map-of-mossport/" rel="noopener noreferrer" target="_blank">witchbrook.com/map-of-mossport/</a>, featuring 15 interactive place markers from Witchbrook College in the north down to Corallina Bay and the southern coast.',
        },
        {
            "q": "Are all illustrated areas on the Map of Mossport playable?",
            "a_html": "Yes. The official Map of Mossport page states that every colored illustrated area on the map is playable, while deeper woodland areas open as your academic rank increases.",
        },
        {
            "q": "What travel methods are confirmed for getting around Mossport?",
            "a_html": "Official previews confirm four ways to traverse Mossport: walking on foot, riding the local town bus, driving a moped, and flying a broomstick after earning a broom license.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Mossport Map</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill">Pre-Release Information</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · {AREA_COUNT} grouped areas / {MAP_MARKERS_COUNT} official markers</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Every colored area on the <a href="https://www.witchbrook.com/map-of-mossport/" rel="noopener noreferrer" target="_blank">Official Map of Mossport</a> is playable</strong>, spanning north to south from Witchbrook College to the southern beaches and harbour.</p>
</div>

<figure class="wb-figure">
  {img_tag('/assets/witchbrook/mossport-map-overview.webp', 'Official illustrated Map of Mossport showing Witchbrook College and lakes at top, green Shadhollow woodland to the west, central town streets, and Parasol Sands beach and docks at the south', loading='eager')}
  <figcaption>Official illustrated Map of Mossport overview (witchbrook.com): Witchbrook College sits in the north, Shadhollow Forest and farm plots lie west, downtown streets run through the center, and Parasol Sands and the docks line the south coast.</figcaption>
</figure>

<nav class="toc" aria-label="On this page">
  <a href="#districts">{AREA_COUNT} Area Groups</a>
  <a href="#college-rooms">College Rooms</a>
  <a href="#travel-modes">Travel Modes</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="districts">
  <h2>Mossport Map Directory ({AREA_COUNT} Grouped Areas &amp; {MAP_MARKERS_COUNT} Official Markers)</h2>
  <p>Chucklefish does not split Mossport into rigid numbered administrative districts; instead, the official interactive map highlights <strong>{MAP_MARKERS_COUNT} named places</strong>. For quick pre-launch reference, the table below organizes all {MAP_MARKERS_COUNT} official markers and nearby landmarks into <strong>{AREA_COUNT} north-to-south area groups</strong>.</p>
  <p class="wb-scroll-hint">Swipe table horizontally to read official map markers and activities.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Area Group</th><th>Map Orientation</th><th>Official Markers &amp; Landmarks</th><th>Confirmed Activities</th></tr>
      </thead>
      <tbody>{area_rows}</tbody>
    </table>
  </div>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/parasol-sands-beach.webp', 'A wooden painter\'s deck with easels and deck chairs overlooking the golden beach at Parasol Sands in southern Mossport', loading='lazy')}
    <figcaption>The painter's deck overlooking the beach at Parasol Sands along Mossport's south coast (official witchbrook.com preview).</figcaption>
  </figure>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="college-rooms">
  <h2>Inside Witchbrook College Campus</h2>
  <p>Positioned at the northern crest of the map, <strong>Witchbrook College</strong> contains five official campus locations and serves as a daily gathering spot for <a href="/witchbrook/characters-romance/">covenmates</a>:</p>
  <ul>
    <li><strong>Lecture Theatre:</strong> Main tiered hall where solo and <a href="/witchbrook/co-op-multiplayer/">co-op</a> students attend core college classes.</li>
    <li><strong>Alchemy Laboratory:</strong> Practical workstations for brewing teas, salves, and potions.</li>
    <li><strong>Astronomy Tower / Observatory:</strong> Hosts daytime Tarot &amp; Divination lessons and nighttime Astrology star reading.</li>
    <li><strong>Arcane Arts Classroom:</strong> Advanced ritual and arcane magic studies unlocked after passing Semester 1 and 2 exams.</li>
    <li><strong>North Hallway &amp; Study Lounge:</strong> Stained-glass corridors and library seating where studying consumes less spirit.</li>
  </ul>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="travel-modes">
  <h2>Confirmed Mossport Travel Methods</h2>
  <p>Official trailers and developer blogs confirm four ways to move between campus, downtown shops, forests, and beaches. Exact unlock timings for the bus and moped have not yet been detailed pre-launch.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Travel Mode</th><th>Confirmed Requirement</th><th>Role Around Mossport</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>On Foot</strong></td><td>Default movement</td><td>Campus interiors, foraging woodland paths, and browsing Market Row shops.</td></tr>
        <tr><td><strong>Town Bus</strong></td><td>Local Mossport transit</td><td>Public bus routes running along central town streets.</td></tr>
        <tr><td><strong>Moped</strong></td><td>Confirmed road vehicle</td><td>Fast street travel for witch business errands across paved roads.</td></tr>
        <tr><td><strong>Broomstick</strong></td><td>Requires broom license</td><td>High-speed flight across Mossport and broom races in online co-op.</td></tr>
      </tbody>
    </table>
  </div>
  <figure class="wb-figure">
    {img_tag('/assets/witchbrook/mossport-street-transit.webp', 'Busy Mossport town street showing a local bus, a student riding a moped, pedestrians, and cafe tables', loading='lazy')}
    <figcaption>Local Mossport bus and moped rider on a central town street (official witchbrook.com preview).</figcaption>
  </figure>
</section>

{render_faq_block(faqs, 'Mossport Map FAQ')}
{render_related(page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        include_ads=True,
    )


def build_about(page: dict) -> str:
    # 02 §5.1: plain trust pages omit breadcrumbs / related blocks and never load ads.
    main_html = f"""
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Unofficial Fan Section</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · <a href="/witchbrook/">Back to Witchbrook Hub</a></span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p>This Witchbrook section is an independent, unofficial guide hub published on Heartopia.Life. It is not affiliated with, endorsed by, or connected to Chucklefish or Robotality.</p>
</div>
<section>
  <h2>Editorial Scope and Verification</h2>
  <p>Ahead of Witchbrook's {esc(DATA['release_date'])} release, facts in this section—Gone Gold confirmation, all {UPDATES_COUNT} official developer updates ({OFFICIAL_BLOG_COUNT} dev blogs on witchbrook.com plus {STEAM_ONLY_COUNT} Steam First Look announcement), {ORACLE_COUNT} Witchbrook Oracle issues, {LANG_COUNT} launch languages, platforms, pricing, Steam minimum specs, the {REVEALED_COUNT} officially revealed covenmates, the {MAP_MARKERS_COUNT} official Map of Mossport markers, and online co-op rules—come from official Chucklefish announcements, witchbrook.com, Steam (AppID 1846700), and verified multi-source reports.</p>
  <p>We keep confirmed pre-launch facts separate from unverified post-launch details. Gift tables, heart thresholds, live shop schedules, and exam solutions will only be published after verification in the live release build.</p>
</section>
<section>
  <h2>Current Coverage</h2>
  <ul>
    <li><a href="/witchbrook/">Witchbrook Guide &amp; Wiki Hub</a> — Gone Gold status, launch schedule, pricing, languages, classes, and Stardew Valley comparison.</li>
    <li><a href="/witchbrook/preorder-editions/">Pre-Order Status, Price &amp; Editions Guide</a> — live check of all {STORE_COUNT} official storefronts, $24.99 USD pricing, Switch 1/2 eShop specs, Xbox Play Anywhere &amp; Game Pass tiers, and physical editions.</li>
    <li><a href="/witchbrook/gameplay-classes/">Gameplay, Magic Classes, Combat &amp; Customization Guide</a> — official 40–50 hour Year 1 loop, {SUBJECT_COUNT} magic disciplines, Arcane Arts Demon Hunting, 11-layer gender-free character creator, and cottage renovation.</li>
    <li><a href="/witchbrook/dev-updates/">Dev Updates, Dev Blogs &amp; Oracle Tracker</a> — filterable archive of all {UPDATES_COUNT} official developer updates ({OFFICIAL_BLOG_COUNT} dev blogs + {STEAM_ONLY_COUNT} Steam First Look), {ORACLE_COUNT} Witchbrook Oracle issues, and studio milestones.</li>
    <li><a href="/witchbrook/characters-romance/">Characters &amp; Romance Database</a> — searchable roster of {TOTAL_COVENMATES} covenmate slots ({REVEALED_COUNT} revealed) with portraits, birthdays, addresses, faculty NPCs, and co-op Going Steady rules.</li>
    <li><a href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Crossplay Guide</a> — 1–4 player online co-op, Sunroom/Overlook/Waterwheel cottages, Xbox Play Anywhere cross-save, Switch 1/2 crossplay, and Steam specs.</li>
    <li><a href="/witchbrook/mossport-map/">Mossport Map &amp; Travel Guide</a> — illustrated official map overview, {AREA_COUNT} grouped areas, and confirmed travel modes.</li>
    <li><a href="/witchbrook/games-like-witchbrook/">Upcoming &amp; Playable Games Like Witchbrook</a> — searchable comparison database of {SIMILAR_TOTAL} verified titles ({SIMILAR_UPCOMING_COUNT} upcoming 2027+ releases and {SIMILAR_PLAYABLE_COUNT} playable now) filtered by Switch support, co-op, pricing, and free demos.</li>
  </ul>
</section>
<section>
  <h2>Corrections and Privacy</h2>
  <p>Spot an outdated pre-launch detail or broken link? Reach our editors via the <a href="/witchbrook/contact/">Witchbrook Contact page</a>. For analytics, hosting, and advertising disclosures covering this section, read the <a href="/privacy/#witchbrook">Heartopia.Life Privacy Policy (Witchbrook section)</a>.</p>
</section>
"""
    return render_shell(
        page,
        main_html,
        schemas=[],
        include_ads=False,
    )


def build_contact(page: dict) -> str:
    email = DATA["contact_email"]
    main_html = f"""
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Editorial Contact</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · <a href="/witchbrook/">Back to Witchbrook Hub</a></span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p>Email <a href="mailto:{esc(email)}"><strong>{esc(email)}</strong></a> for Witchbrook guide corrections, newly introduced covenmate details, broken links, or layout issues on Heartopia.Life.</p>
</div>
<section>
  <h2>What You Can Report</h2>
  <ul>
    <li><strong>Factual updates:</strong> Release-date changes, new dev blogs, Witchbrook Oracle Issue #6, the 11th covenmate reveal, confirmed cross-vendor crossplay details, or Steam Deck verification updates.</li>
    <li><strong>Post-launch guide requests:</strong> Specific quests, exam puzzles, gift preferences, or co-op bugs to cover after {esc(DATA['release_date'])}.</li>
    <li><strong>Website bugs:</strong> Broken tables, mobile display problems, or search/sort filter issues anywhere under <code>/witchbrook/</code>.</li>
  </ul>
</section>
<section>
  <h2>Official Game Support Notice</h2>
  <p>Heartopia.Life is an unofficial fan site and cannot assist with Steam purchases, console pre-orders, Game Pass access, or in-game technical tickets. For official game support, visit the <a href="https://www.witchbrook.com/" rel="noopener noreferrer" target="_blank">official Witchbrook website</a>.</p>
</section>
"""
    return render_shell(
        page,
        main_html,
        schemas=[],
        include_ads=False,
    )


def update_root_more_games() -> None:
    card = (
        '<!-- WITCHBROOK CARD -->'
        '<a href="/witchbrook/" class="card-hover flex items-center gap-4 rounded-xl bg-white p-4 border border-cozy-peach/30">'
        '<img src="/assets/witchbrook/thumb-characters.webp" alt="Witchbrook apartment above Calico in Mossport" width="120" height="68" loading="lazy" class="shrink-0" style="width:120px;height:68px;object-fit:cover;border-radius:8px">'
        f'<span class="min-w-0"><strong class="block text-cozy-bark">Witchbrook</strong><span class="block text-sm text-cozy-wood mt-1">{esc(DATA["release_short"])} launch (Gone Gold), {UPDATES_COUNT} official dev updates, {REVEALED_COUNT} romance options &amp; online co-op</span></span>'
        '</a>'
        '<!-- END WITCHBROOK CARD -->'
    )
    path = ROOT / "index.html"
    raw_bytes = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")
    card_re = re.compile(r"<!-- WITCHBROOK CARD -->.*?<!-- END WITCHBROOK CARD -->", flags=re.S)
    if card_re.search(text):
        new_text, count = card_re.subn(lambda _: card, text, count=1)
    else:
        marker = "<!-- END LOFTIA RECOMMENDATION -->"
        if marker in text:
            new_text, count = re.subn(r"((?:</div></div>)?</section>)(<!-- END LOFTIA RECOMMENDATION -->)", lambda m: card + m.group(1) + m.group(2), text, count=1)
        else:
            new_text, count = re.subn(r'(<section id="more-games"[\s\S]*?)((?:</div></div>)?</section>)', lambda m: m.group(1) + card + m.group(2), text, count=1)
    if count != 1:
        raise RuntimeError(f"Expected 1 More games injection on root index.html, got {count}")
    path.write_bytes(new_text.replace("\n", nl).encode("utf-8"))


def update_sitemap() -> None:
    path = ROOT / "sitemap.xml"
    raw_bytes = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")
    # In-place order-preserving rewrite with monotonic lastmod preservation (00 §0.2 #9).
    wb_re = re.compile(r"[ \t]*<url>\s*<loc>(https://heartopia\.life/witchbrook/[^<]*)</loc>[\s\S]*?</url>[ \t]*\n?", re.M)
    existing_lastmod: dict[str, str] = {}
    for m in wb_re.finditer(text):
        lm_m = re.search(r"<lastmod>(\d{4}-\d{2}-\d{2})</lastmod>", m.group(0))
        if lm_m:
            existing_lastmod[m.group(1)] = lm_m.group(1)
    first_match = wb_re.search(text)
    insert_at = first_match.start() if first_match else text.rfind("</urlset>")
    entries = []
    for p in DATA["pages"]:
        url = SITE + route_for(p["slug"])
        priority = "0.8" if p["slug"] == "" else ("0.5" if p.get("plain") else "0.7")
        lastmod = max(p["updated"], existing_lastmod.get(url, ""))
        entries.append(
            "    <url>\n"
            f"        <loc>{url}</loc>\n"
            f"        <lastmod>{lastmod}</lastmod>\n"
            "        <changefreq>weekly</changefreq>\n"
            f"        <priority>{priority}</priority>\n"
            "    </url>\n"
        )
    block = "".join(entries)
    if first_match:
        placeholder = "__WB_SITEMAP_SLOT__"
        new_text = wb_re.sub(placeholder, text, count=1)
        new_text = wb_re.sub("", new_text)
        new_text = new_text.replace(placeholder, block, 1)
    else:
        new_text = text[:insert_at] + block + text[insert_at:]
    ET.fromstring(new_text)
    if new_text != text:
        path.write_bytes(new_text.replace("\n", nl).encode("utf-8"))


def build_similar_games(page: dict) -> str:
    rows = []
    for idx, g in enumerate(SIMILAR_GAMES):
        status_cls = "wb-tag-upcoming" if g["status"] == "upcoming" else "wb-tag-yes"
        coop_cls = "wb-tag-yes" if g["coop"] else "wb-tag-tbd"
        demo_badge = '<span class="wb-tag wb-tag-yes">Free Demo</span>' if g["has_demo"] else '<span class="wb-tag wb-tag-tbd">No Demo</span>'
        rows.append(
            f'<tr id="game-{esc(g["slug"])}" data-order="{idx}" data-name="{esc(g["name"])}" '
            f'data-status="{esc(g["status"])}" data-coop="{"yes" if g["coop"] else "no"}" '
            f'data-switch="{"yes" if g["on_switch"] else "no"}" data-demo="{"yes" if g["has_demo"] else "no"}" '
            f'data-date-sort="{esc(g["date_sort"])}" data-price-sort="{g["price_sort"]}" '
            f'data-tags="{esc(g["tags"])}">'
            f'<td><div class="wb-game-cell">'
            f'{img_tag(g["thumb"], g["alt"], loading="eager" if idx < 4 else "lazy", cls="wb-game-thumb")}'
            f'<div class="wb-game-meta"><strong>{esc(g["name"])}</strong><small>{esc(g["developer"])}</small></div>'
            f'</div></td>'
            f'<td><span class="wb-tag {status_cls}">{esc(g["status_label"])}</span><br><small>{esc(g["release_date"])}</small></td>'
            f'<td>{esc(g["platforms"])}</td>'
            f'<td><span class="wb-tag {coop_cls}">{esc(g["coop_label"])}</span><div class="wb-sub-tags">{demo_badge}</div></td>'
            f'<td><strong>{esc(g["price"])}</strong></td>'
            f'<td>{esc(g["pillar"])}</td>'
            "</tr>"
        )

    upcoming_cards = "".join(
        '<article class="wb-card">'
        f'<h3><a href="#game-{esc(g["slug"])}">{esc(g["name"])}</a> — {esc(g["release_date"])}</h3>'
        f'<p><strong>{esc(g["platforms"])}</strong> · {esc(g["coop_label"])}{" · Free Steam Demo" if g["has_demo"] else ""}</p>'
        f'<p>{esc(g["blurb"])}</p>'
        "</article>"
        for g in SIMILAR_UPCOMING
    )

    playable_2026 = [g for g in SIMILAR_PLAYABLE if g["date_sort"] >= "2025-09-01"]
    playable_classic = [g for g in SIMILAR_PLAYABLE if g["date_sort"] < "2025-09-01"]

    recent_cards = "".join(
        '<article class="wb-card">'
        f'<h3><a href="#game-{esc(g["slug"])}">{esc(g["name"])}</a> ({esc(g["release_date"])} · {esc(g["price"])})</h3>'
        f'<p><strong>{esc(g["platforms"])}</strong> · {esc(g["coop_label"])}{" · Free Demo" if g["has_demo"] else ""}</p>'
        f'<p>{esc(g["blurb"])}</p>'
        "</article>"
        for g in playable_2026
    )

    classic_cards = "".join(
        '<article class="wb-card">'
        f'<h3><a href="#game-{esc(g["slug"])}">{esc(g["name"])}</a> ({esc(g["price"])})</h3>'
        f'<p><strong>{esc(g["platforms"])}</strong> · {esc(g["coop_label"])}{" · Free Demo" if g["has_demo"] else ""}</p>'
        f'<p>{esc(g["blurb"])}</p>'
        "</article>"
        for g in playable_classic
    )

    faqs = [
        {
            "q": "What are the best upcoming games like Witchbrook launching in 2027?",
            "a_html": f'Among {SIMILAR_UPCOMING_COUNT} unreleased titles tracked here, five have confirmed 2027 dates or windows: Monsterest (Feb 15, 2027 Steam EA), Petal Runner (Mar 8, 2027), Grave Seasons (Mar 9, 2027, Day One Xbox Game Pass), Neverway (2027), and online co-op RPG My Time at Evershine (2027). Wylde Society, Kitori Academy, and Haunted Chocolatier remain TBA without locked release dates.',
        },
        {
            "q": "Are Moonlight Peaks and Songs of Glimmerwick still upcoming?",
            "a_html": "No. Older roundups still list them as coming soon, but both already launched in 2026: Moonlight Peaks released on July 6, 2026 on Steam (followed by Nintendo Switch, Switch 2, PS5, and Android) with a free demo, and Songs of Glimmerwick launched on Steam on September 30, 2026 with a free demo.",
        },
        {
            "q": "What are the best games like Witchbrook on Nintendo Switch right now?",
            "a_html": "For playable Nintendo Switch witch and magic life sims today, pick Wylde Flowers (story-led modern coven and broom flight), Moonlight Peaks (supernatural farming and potions, also on Switch 2), Little Witch in the Woods (pixel-art apprentice witch, released on Switch in Sep 2026), or Fae Farm and Sun Haven if you want fantasy farming.",
        },
        {
            "q": "Which games like Witchbrook support online or couch co-op?",
            "a_html": f'Out of {SIMILAR_TOTAL} tracked titles, {SIMILAR_COOP_COUNT} support multiplayer: Fae Farm (1–4 online), Sun Haven (up to 8 online on PC), Witchspire (PC Early Access co-op), Stardew Valley (online plus local split-screen, which Witchbrook lacks), and upcoming 2027 RPG My Time at Evershine (online and LAN co-op). Check our <a href="/witchbrook/co-op-multiplayer/">Witchbrook Co-Op Guide</a> for Mossport\'s exact 1–4 player rules.',
        },
    ]

    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Games Like Witchbrook</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Pre-Release Information</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · {SIMILAR_TOTAL} verified games ({SIMILAR_UPCOMING_COUNT} upcoming 2027+ · {SIMILAR_PLAYABLE_COUNT} playable now)</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>With Witchbrook gone gold for {esc(DATA['release_date'])} ({esc(DATA['price_usd'])} / Game Pass), {SIMILAR_UPCOMING_COUNT} upcoming games share its cozy pixel-art, magic-school, or supernatural town DNA</strong>—led in 2027 by <strong>Grave Seasons</strong> (Mar 9, Game Pass), <strong>Petal Runner</strong> (Mar 8), <strong>Monsterest</strong> (Feb 15 EA), <strong>Neverway</strong> (2027), and co-op RPG <strong>My Time at Evershine</strong> (2027), plus TBA picks <strong>Kitori Academy</strong>, <strong>Wylde Society</strong>, and <strong>Haunted Chocolatier</strong>.</p>
  <p>If you want something to play tonight while waiting, <strong>Songs of Glimmerwick</strong>, <strong>Moonlight Peaks</strong>, <strong>Fields of Mistria 1.0</strong>, and <strong>REKA 1.0</strong> all launched in 2026 despite older lists still calling them upcoming.</p>
</div>

<div class="wb-filter-bar filter-bar" role="region" aria-label="Search and sort games like Witchbrook">
  <div class="wb-filter-field">
    <label for="wb-sim-search">Search game, platform, or vibe</label>
    <input id="wb-sim-search" type="search" placeholder="e.g. Switch, Game Pass, Demo, co-op, magic school, pixel...">
  </div>
  <div class="wb-filter-field">
    <label for="wb-sim-sort">Sort order</label>
    <select id="wb-sim-sort">
      <option value="timeline">Recommended (Upcoming → Playable)</option>
      <option value="newest">Release date (Newest first)</option>
      <option value="price-asc">Steam price (Lowest first)</option>
      <option value="name">Title (A–Z)</option>
    </select>
  </div>
  <button id="wb-sim-reset" type="button" class="wb-filter-reset">Clear filter</button>
</div>

<div class="wb-chip-bar" role="group" aria-label="Quick filters for games like Witchbrook">
  <button type="button" class="wb-chip is-active" data-sim-filter="all" aria-pressed="true">All ({SIMILAR_TOTAL})</button>
  <button type="button" class="wb-chip" data-sim-filter="upcoming" aria-pressed="false">Upcoming 2027+ ({SIMILAR_UPCOMING_COUNT})</button>
  <button type="button" class="wb-chip" data-sim-filter="playable" aria-pressed="false">Playable Now ({SIMILAR_PLAYABLE_COUNT})</button>
  <button type="button" class="wb-chip" data-sim-filter="coop" aria-pressed="false">Online Co-Op ({SIMILAR_COOP_COUNT})</button>
  <button type="button" class="wb-chip" data-sim-filter="switch" aria-pressed="false">Nintendo Switch / 2 ({SIMILAR_SWITCH_COUNT})</button>
  <button type="button" class="wb-chip" data-sim-filter="demo" aria-pressed="false">Free Demo ({SIMILAR_DEMO_COUNT})</button>
</div>

<p id="wb-sim-count" class="wb-filter-status" role="status" aria-live="polite">Showing {SIMILAR_TOTAL} of {SIMILAR_TOTAL} verified games like Witchbrook.</p>
<div id="wb-sim-empty" class="wb-empty-state" hidden>
  <span>No games match your search and filter combination.</span>
  <button id="wb-sim-empty-reset" type="button" class="wb-filter-reset">Show all {SIMILAR_TOTAL}</button>
</div>

<p class="wb-scroll-hint">Swipe table horizontally to compare release dates, Switch support, co-op, Steam prices, and demos.</p>
<div class="wb-table-wrap">
  <table id="games-database">
    <thead>
      <tr><th>Game &amp; Developer</th><th>Status &amp; Date</th><th>Confirmed Platforms</th><th>Co-Op &amp; Demo</th><th>Steam Price</th><th>Closest Witchbrook Pillar</th></tr>
    </thead>
    <tbody id="wb-sim-tbody">{"".join(rows)}</tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#best-picks">Best Pick by Mood</a>
  <a href="#upcoming-2027">{SIMILAR_UPCOMING_COUNT} Upcoming 2027+ Releases</a>
  <a href="#playable-now">{SIMILAR_PLAYABLE_COUNT} Playable Now</a>
  <a href="#key-comparisons">Witchbrook vs Moonlight Peaks &amp; Haunted Chocolatier</a>
  <a href="#faq">FAQ</a>
</nav>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="best-picks">
  <h2>Which Game Should You Pick First?</h2>
  <p>Witchbrook combines four distinct hooks—magic college classes, isometric pixel art, online co-op, and town romance—so no single game replaces all four. Pick based on what you want most before Witchbrook opens on the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">official Steam store page</a>:</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>What You Want Most</th><th>Play Right Now</th><th>Wishlist for 2027+</th><th>Why It Fits</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Magic school classes &amp; campus life</strong></td><td><a href="#game-songs-of-glimmerwick">Songs of Glimmerwick</a> ($24.99, Demo)</td><td><a href="#game-kitori-academy">Kitori Academy</a> (TBA)</td><td>Both center on being an apprentice student taking classes and tending campus gardens rather than pure farming.</td></tr>
        <tr><td><strong>Cozy pixel-art witch &amp; town romance</strong></td><td><a href="#game-fields-of-mistria">Fields of Mistria</a> ($13.99) or <a href="#game-little-witch-in-the-woods">Little Witch in the Woods</a> ($19.99)</td><td><a href="#game-grave-seasons">Grave Seasons</a> (Mar 9, 2027)</td><td>Fields of Mistria wins on pixel romance depth; Little Witch in the Woods nails the apprentice-witch potion routine.</td></tr>
        <tr><td><strong>Online co-op with friends</strong></td><td><a href="#game-sun-haven">Sun Haven</a> (PC up to 8) or <a href="#game-fae-farm">Fae Farm</a> (1–4)</td><td><a href="#game-my-time-at-evershine">My Time at Evershine</a> (2027)</td><td>Active magical co-op today; if you need couch split-screen instead, pick <a href="#game-stardew-valley">Stardew Valley</a>.</td></tr>
        <tr><td><strong>Nintendo Switch / Switch 2 handheld play</strong></td><td><a href="#game-wylde-flowers">Wylde Flowers</a> or <a href="#game-moonlight-peaks">Moonlight Peaks</a></td><td><a href="#game-grave-seasons">Grave Seasons</a> / <a href="#game-neverway">Neverway</a></td><td>Wylde Flowers gives full voice-acted coven witchcraft on Switch; Moonlight Peaks adds native Switch 2 support and a free Switch demo.</td></tr>
        <tr><td><strong>Zero-cost test tonight (Free Demo)</strong></td><td><a href="#game-moonlight-peaks">Moonlight Peaks</a> / <a href="#game-songs-of-glimmerwick">Songs of Glimmerwick</a> / <a href="#game-reka">REKA</a></td><td><a href="#game-petal-runner">Petal Runner</a> / <a href="#game-neverway">Neverway</a> / <a href="#game-monsterest">Monsterest</a></td><td>All six offer live free demos on Steam right now—useful while Witchbrook has no public demo.</td></tr>
      </tbody>
    </table>
  </div>
</section>

<section id="upcoming-2027">
  <h2>{SIMILAR_UPCOMING_COUNT} Upcoming Games Like Witchbrook (2027 &amp; TBA Watchlist)</h2>
  <p>Every title below is verified unreleased ahead of the 2027 launch calendar. Five carry confirmed 2027 release dates or windows, while three high-demand magic and supernatural sims remain TBA. Check our <a href="/witchbrook/dev-updates/">Witchbrook Dev Updates tracker</a> if you are comparing launch timelines against January 28, 2027.</p>
  <div class="wb-card-grid">{upcoming_cards}</div>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="playable-now">
  <h2>{SIMILAR_PLAYABLE_COUNT} Playable Games Like Witchbrook Right Now</h2>
  <h3>6 Recent 2025–2026 Releases (Often Mislabeled as Upcoming)</h3>
  <p>Many search results still list these titles as "coming soon," but Steam and console store checks confirm all six are already live to play today:</p>
  <div class="wb-card-grid">{recent_cards}</div>

  <h3>4 Proven Switch &amp; Co-Op Classics</h3>
  <p>If you want a finished multiplayer or Nintendo Switch backup while waiting for <a href="/witchbrook/characters-romance/">Mossport's 11 covenmates</a> and <a href="/witchbrook/mossport-map/">seaside map</a>, these four hold up best:</p>
  <div class="wb-card-grid">{classic_cards}</div>
</section>

<section id="key-comparisons">
  <h2>Witchbrook vs Moonlight Peaks vs Haunted Chocolatier</h2>
  <p>Two of the most searched head-to-head matchups around Witchbrook are <strong>Moonlight Peaks</strong> (now playable) and ConcernedApe's <strong>Haunted Chocolatier</strong> (confirmed still undated on the <a href="https://www.hauntedchocolatier.net/faq/" rel="noopener noreferrer" target="_blank">official Haunted Chocolatier FAQ</a>). For Stardew Valley differences, see the <a href="/witchbrook/#stardew-comparison">Witchbrook vs Stardew Valley table</a> on our hub.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Feature</th><th>Witchbrook</th><th>Moonlight Peaks</th><th>Haunted Chocolatier</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Release Status</strong></td><td>Jan 28, 2027 (Gone Gold)</td><td>Out Now (Jul 6, 2026 Steam; Switch/2 &amp; PS5)</td><td>TBA (No release date or Steam page)</td></tr>
        <tr><td><strong>Core Fantasy</strong></td><td>Magic college classes, witch errands &amp; seaside town life</td><td>Vampire farming by moonlight, potions &amp; supernatural town</td><td>Running a haunted castle chocolate shop with action-RPG combat</td></tr>
        <tr><td><strong>Visual Style</strong></td><td>Detailed isometric 2.5D pixel art</td><td>Stylized 3D gothic cozy art</td><td>Top-down 2D pixel art</td></tr>
        <tr><td><strong>Multiplayer</strong></td><td>1–4 online co-op (no split-screen)</td><td>Single-player only</td><td>Single-player focus</td></tr>
        <tr><td><strong>Playable Demo</strong></td><td>No Steam demo</td><td>Free demo on Steam &amp; Switch</td><td>No demo</td></tr>
        <tr><td><strong>Steam Price</strong></td><td>{esc(DATA['price_usd'])} (Day One Game Pass)</td><td>$34.99</td><td>TBD</td></tr>
      </tbody>
    </table>
  </div>
</section>

{render_faq_block(faqs, 'Games Like Witchbrook FAQ')}
{render_related(page['related'])}
<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_css=["/assets/guide-article-layout.css"],
        extra_scripts=[f'<script src="{SIMILAR_JS}" defer></script>'],
        include_ads=True,
    )


def main() -> None:
    builders = {
        "": build_hub,
        "preorder-editions": build_preorder_editions,
        "gameplay-classes": build_gameplay_classes,
        "games-like-witchbrook": build_similar_games,
        "dev-updates": build_dev_updates,
        "characters-romance": build_characters,
        "co-op-multiplayer": build_coop,
        "mossport-map": build_map,
        "about": build_about,
        "contact": build_contact,
    }
    for page in DATA["pages"]:
        slug = page["slug"]
        out_html = builders[slug](page)
        target = ROOT / "witchbrook" / (f"{slug}/index.html" if slug else "index.html")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(out_html.encode("utf-8"))
    update_root_more_games()
    update_sitemap()
    print(
        f"Built {len(DATA['pages'])} Witchbrook pages "
        f"({STORE_COUNT} storefronts, {SUBJECT_COUNT} magic subjects, {SIMILAR_TOTAL} similar games, "
        f"{UPDATES_COUNT} official updates = {OFFICIAL_BLOG_COUNT} dev blogs + {STEAM_ONLY_COUNT} Steam First Look, "
        f"{ORACLE_COUNT} Oracle issues, {REVEALED_COUNT}/{TOTAL_COVENMATES} covenmates, {AREA_COUNT} area groups/{MAP_MARKERS_COUNT} markers) "
        "and synced More games + sitemap."
    )


if __name__ == "__main__":
    main()
