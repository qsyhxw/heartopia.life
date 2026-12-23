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
        f'<body class="{" ".join(body_classes)}" data-format="{esc(page["format"])}" data-lifecycle="pre-release">\n'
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
            "q": "When is the Witchbrook release date and has it gone gold?",
            "a_html": f"On December 16, 2026, Chucklefish confirmed that Witchbrook had passed console certification and <strong>gone gold</strong>, locking its simultaneous digital launch for <strong>{esc(DATA['release_date'])}</strong> across PC (Steam), Nintendo Switch, Nintendo Switch 2, PlayStation 5, Xbox One, and Xbox Series X|S. Read the full timeline in the <a href=\"/witchbrook/dev-updates/\">Witchbrook Dev Updates tracker</a>.",
        },
        {
            "q": "How much does Witchbrook cost and is it on Xbox Game Pass?",
            "a_html": f"Digital launch pricing is <strong>{esc(DATA['price_usd'])}</strong> across all platforms, and the game launches Day One on Xbox Game Pass for PC and Xbox consoles. See the <a href=\"/witchbrook/co-op-multiplayer/\">platforms and co-op matrix</a> for subscription details.",
        },
        {
            "q": "Does Witchbrook have local couch co-op or split-screen?",
            "a_html": 'No. Witchbrook supports 1–4 player online co-op only and does not include local same-screen split-screen. Read the <a href="/witchbrook/co-op-multiplayer/">Witchbrook Co-Op &amp; Crossplay Guide</a> for cottage unlocks, progression rules, and Switch 1/Switch 2 crossplay.',
        },
        {
            "q": "Is there a Witchbrook demo on Steam right now?",
            "a_html": "No public playable demo is listed on Steam (AppID 1846700) as of December 21, 2026. All pages in this section track official pre-launch information.",
        },
        {
            "q": "How many romanceable characters are in Witchbrook?",
            "a_html": f'Witchbrook lists {TOTAL_COVENMATES} romanceable covenmate slots with no gender restrictions, and romance is optional. {REVEALED_COUNT} characters are introduced so far ({esc(names)}), with {UNREVEALED_COUNT} slot still marked Coming soon. Browse birthdays, homes, and portraits in the <a href="/witchbrook/characters-romance/">Characters &amp; Romance Guide</a>.',
        },
        {
            "q": "Will Witchbrook run on Mac, Linux, or Steam Deck?",
            "a_html": 'Native Mac and Linux builds are not planned; Steam lists Windows 10+ (64-bit), a quad-core CPU, 8 GB RAM, and a 4 GB VRAM DX11 GPU as minimum specs. The developers stated the game runs well through Proton on Steam Deck, while formal Valve Steam Deck verification status remains pending. See <a href="/witchbrook/co-op-multiplayer/#pc-specs">PC &amp; Steam Deck specs</a>.',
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
        <a class="wb-stage-btn-primary" href="/witchbrook/dev-updates/">Dev Updates &amp; Gone Gold</a>
        <a class="wb-stage-btn-secondary" href="/witchbrook/characters-romance/">{REVEALED_COUNT} Revealed Covenmates</a>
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
        <span class="wb-lead-tag">01 · Featured Pre-Launch Tracker</span>
        <strong>{esc(lead_card['title'])}</strong>
        <p>{esc(fmt_text(lead_card['summary']))}</p>
        <span class="wb-lead-cta">Open tracker &rarr;</span>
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
    <li><span class="wb-update-date">2026-12-23</span><span>Published the <a href="/witchbrook/games-like-witchbrook/">Upcoming &amp; Playable Games Like Witchbrook Database</a> comparing {SIMILAR_TOTAL} verified titles ({SIMILAR_UPCOMING_COUNT} upcoming 2027+ releases and {SIMILAR_PLAYABLE_COUNT} playable now) with Switch, co-op, price, and free demo filters.</span></li>
    <li><span class="wb-update-date">2026-12-21</span><span>Published the <a href="/witchbrook/dev-updates/">Witchbrook Dev Updates &amp; Oracle Tracker</a> covering the Dec 16 Gone Gold announcement, all {UPDATES_COUNT} official developer updates ({OFFICIAL_BLOG_COUNT} dev blogs on witchbrook.com + {STEAM_ONLY_COUNT} Steam First Look), {ORACLE_COUNT} Witchbrook Oracle issues, and {LANG_COUNT} launch languages.</span></li>
    <li><span class="wb-update-date">2026-12-21</span><span>Expanded the <a href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Crossplay Guide</a> with Dec 16 official multiplayer rules: Sunroom, Overlook, and Waterwheel cottages, solo building permits, telekinesis decorating, character vs host-world progression, and offline host behavior.</span></li>
    <li><span class="wb-update-date">2026-12-21</span><span>Updated the <a href="/witchbrook/characters-romance/">Characters &amp; Romance Database</a> with Dec 16 co-op Going Steady exclusivity rules plus expanded Vivi Barcenas and Klaus Landry profiles.</span></li>
  </ul>
</section>

<section id="release-platforms">
  <h2>Release Date, Price, Languages &amp; Platform Summary</h2>
  <p>On December 16, 2026, Chucklefish confirmed that Witchbrook had passed console certification and gone gold ahead of its <strong>{esc(DATA['release_date'])}</strong> launch at {esc(DATA['price_usd'])} with Day One Xbox Game Pass access. Physical Standard and Collector's editions follow post-launch (specific physical platforms to be announced later). Visit the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">Witchbrook Steam Store page</a> to wishlist or follow launch updates.</p>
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
  <p>Daily life in Mossport balances Witchbrook College lessons, practical assignments, cottage upkeep, and running a witch delivery business. Attending classes earns <strong>College Merits</strong> used to sit semester exams, unlock spells, and advance academic rank from Apprentice toward Journeyman.</p>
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
    faqs = [
        {
            "q": "How many romanceable characters are in Witchbrook?",
            "a_html": f"Chucklefish lists {TOTAL_COVENMATES} romanceable covenmate slots on witchbrook.com. {REVEALED_COUNT} are officially introduced with portraits, birthdays, and addresses, while {UNREVEALED_COUNT} slot remains marked Coming soon.",
        },
        {
            "q": "Are romance options gender-locked in Witchbrook?",
            "a_html": "No. You can date any of the 11 covenmates regardless of gender, or stay platonic friends without blocking main story progression.",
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
      <tr><td><strong>PC (Xbox Game Pass)</strong></td><td>Day One on PC Game Pass / Game Pass Ultimate</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Active PC Game Pass / Ultimate</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Xbox ecosystem / cross-vendor TBD</span></td></tr>
      <tr><td><strong>Nintendo Switch 2</strong></td><td>{esc(DATA['price_usd'])} digital</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires NSO</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 1 Confirmed (Day 1)</span></td></tr>
      <tr><td><strong>Nintendo Switch</strong></td><td>{esc(DATA['price_usd'])} digital</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires NSO</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 2 Confirmed (Day 1)</span></td></tr>
      <tr><td><strong>Xbox Series X|S &amp; One</strong></td><td>{esc(DATA['price_usd'])} digital · Day One on Game Pass Ultimate</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Owned copy requires Xbox Game Pass Essential, Premium, or Ultimate for console online play</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Cross-vendor matrix TBD</span></td></tr>
      <tr><td><strong>PlayStation 5</strong></td><td>{esc(DATA['price_usd'])} digital</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires PS Plus</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Cross-vendor matrix TBD</span></td></tr>
    </tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#unlock-multiplayer">How to Unlock &amp; Join</a>
  <a href="#couch-coop">Couch Co-Op Verdict</a>
  <a href="#yew-lane">3 Co-Op Cottages</a>
  <a href="#progression-rules">Character vs Host Saves</a>
  <a href="#coop-dating-rules">Co-Op Dating &amp; Offline Host</a>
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
    <li><a href="/witchbrook/dev-updates/">Dev Updates, Dev Blogs &amp; Oracle Tracker</a> — filterable archive of all {UPDATES_COUNT} official developer updates ({OFFICIAL_BLOG_COUNT} dev blogs + {STEAM_ONLY_COUNT} Steam First Look), {ORACLE_COUNT} Witchbrook Oracle issues, and studio milestones.</li>
    <li><a href="/witchbrook/characters-romance/">Characters &amp; Romance Database</a> — searchable roster of {TOTAL_COVENMATES} covenmate slots ({REVEALED_COUNT} revealed) with portraits, birthdays, addresses, and co-op Going Steady rules.</li>
    <li><a href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Crossplay Guide</a> — 1–4 player online co-op, Sunroom/Overlook/Waterwheel cottages, character vs host progression, Switch 1/2 crossplay, and Steam specs.</li>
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
        '<a href="/witchbrook/" class="flex items-center gap-4 rounded-xl bg-white p-4 mt-4" style="max-width:560px">'
        '<img src="/assets/witchbrook/thumb-characters.webp" alt="Witchbrook apartment above Calico in Mossport" width="120" height="68" loading="lazy" style="width:120px;height:68px;object-fit:cover;border-radius:8px">'
        f'<span><strong>Witchbrook</strong><br>{esc(DATA["release_short"])} launch (Gone Gold), {UPDATES_COUNT} official dev updates, {REVEALED_COUNT} romance options &amp; online co-op</span>'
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
            new_text, count = re.subn(r"(</section>)(<!-- END LOFTIA RECOMMENDATION -->)", lambda m: card + m.group(1) + m.group(2), text, count=1)
        else:
            new_text, count = re.subn(r'(<section id="more-games"[\s\S]*?)(</section>)', lambda m: m.group(1) + card + m.group(2), text, count=1)
    if count != 1:
        raise RuntimeError(f"Expected 1 More games injection on root index.html, got {count}")
    path.write_text(new_text.replace("\n", nl), encoding="utf-8", newline="")


def update_sitemap() -> None:
    path = ROOT / "sitemap.xml"
    raw_bytes = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")
    # Clean only /witchbrook/ entries and reinsert exact set, preserving all other sections untouched.
    wb_re = re.compile(r"[ \t]*<url>\s*<loc>https://heartopia\.life/witchbrook/[^<]*</loc>[\s\S]*?</url>\s*", re.M)
    text = wb_re.sub("", text)
    entries = []
    for p in DATA["pages"]:
        url = SITE + route_for(p["slug"])
        priority = "0.8" if p["slug"] == "" else ("0.5" if p.get("plain") else "0.7")
        entries.append(
            "    <url>\n"
            f"        <loc>{url}</loc>\n"
            f"        <lastmod>{p['updated']}</lastmod>\n"
            "        <changefreq>weekly</changefreq>\n"
            f"        <priority>{priority}</priority>\n"
            "    </url>\n"
        )
    text = text.replace("</urlset>", "".join(entries) + "</urlset>")
    ET.fromstring(text)
    path.write_text(text.replace("\n", nl), encoding="utf-8", newline="")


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
        target.write_text(out_html, encoding="utf-8", newline="\n")
    update_root_more_games()
    update_sitemap()
    print(
        f"Built {len(DATA['pages'])} Witchbrook pages "
        f"({UPDATES_COUNT} official updates = {OFFICIAL_BLOG_COUNT} dev blogs + {STEAM_ONLY_COUNT} Steam First Look, "
        f"{ORACLE_COUNT} Oracle issues, {REVEALED_COUNT}/{TOTAL_COVENMATES} covenmates, {AREA_COUNT} area groups/{MAP_MARKERS_COUNT} markers) "
        "and synced More games + sitemap."
    )


if __name__ == "__main__":
    main()
