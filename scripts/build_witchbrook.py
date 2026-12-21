"""Build the Witchbrook PRE-HUB section on Heartopia.Life."""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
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

# Dynamic counts derived from single source of truth (A02).
COVENMATES = DATA["covenmates"]
TOTAL_COVENMATES = len(COVENMATES)
REVEALED_COVENMATES = [c for c in COVENMATES if c["status"] == "revealed"]
UNREVEALED_COVENMATES = [c for c in COVENMATES if c["status"] != "revealed"]
REVEALED_COUNT = len(REVEALED_COVENMATES)
UNREVEALED_COUNT = len(UNREVEALED_COVENMATES)
AREA_GROUPS = DATA["mossport_areas"]
AREA_COUNT = len(AREA_GROUPS)
MAP_MARKERS_COUNT = int(DATA["official_map_markers_count"])
LAUNCH_LANGUAGES = DATA["launch_languages"]
LAUNCH_LANGUAGES_COUNT = len(LAUNCH_LANGUAGES)
COOP_COTTAGES = DATA["coop_cottages"]
DEV_UPDATES = DATA["dev_updates"]


def esc(value: str) -> str:
    return html_lib.escape(str(value), quote=True)


def asset_ver(rel_path: str) -> str:
    raw = (ROOT / rel_path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:10]


THEME_CSS = f"/assets/witchbrook/theme.css?v={asset_ver('assets/witchbrook/theme.css')}"
HUB_CSS = f"/assets/witchbrook/hub.css?v={asset_ver('assets/witchbrook/hub.css')}"
FILTER_JS = f"/assets/witchbrook/characters-filter.js?v={asset_ver('assets/witchbrook/characters-filter.js')}"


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
    recent_pages = [p for p in DATA["pages"] if p.get("footer") and p["slug"]][:3]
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
        f"<p>Pre-launch coverage of Witchbrook College, {AREA_COUNT} grouped Mossport areas ({MAP_MARKERS_COUNT} official map markers), {REVEALED_COUNT} revealed covenmates, and online co-op rules.</p>"
        "<p>Unofficial fan section published by Heartopia.Life. Not affiliated with Chucklefish or Robotality.</p>"
        "</div>"
        f'<div class="wb-footer-col"><h3>Core Guides</h3><ul>{guide_links}</ul></div>'
        f'<div class="wb-footer-col"><h3>Recently Updated</h3><ul>{recent_links}</ul></div>'
        f'<div class="wb-footer-col"><h3>Official Resources</h3><ul>{official_links}</ul></div>'
        "</div>"
        '<div class="wb-footer-bottom">'
        f"<span>Section updated {esc(updated)} · Pre-launch ({esc(DATA['release_short'])})</span>"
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

    lifecycle_attr = "" if page.get("plain") else ' data-lifecycle="pre-release"'
    return (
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


def hub_faqs() -> list[dict[str, str]]:
    names = ", ".join(c["name"] for c in REVEALED_COVENMATES)
    cottages_text = ", ".join(COOP_COTTAGES)
    return [
        {
            "q": "What is the latest Witchbrook development update — has the game gone gold?",
            "a_html": f'Yes. In the December 16, 2026 official dev blog ("Multiplayer in Mossport"), Chucklefish and Robotality confirmed that Witchbrook has <strong>gone gold</strong> and passed console certification ahead of its <strong>{esc(DATA["release_date"])}</strong> release, with remaining pre-launch work focused on bug fixes and localization review. The update also detailed 4-player online co-op rules, the {len(COOP_COTTAGES)} unlockable cottages ({esc(cottages_text)}), and character profiles for Ann, Vivi, and Klaus.',
        },
        {
            "q": "When is the Witchbrook release date?",
            "a_html": f"Chucklefish and Robotality locked a simultaneous digital launch on <strong>{esc(DATA['release_date'])}</strong> across PC (Steam), Nintendo Switch, Nintendo Switch 2, PlayStation 5, Xbox One, and Xbox Series X|S, with physical Standard and Collector's editions planned after digital release.",
        },
        {
            "q": "How much does Witchbrook cost and is it on Xbox Game Pass?",
            "a_html": f"Digital launch pricing is <strong>{esc(DATA['price_usd'])}</strong> across all platforms, and the game launches Day One on Xbox Game Pass for PC and Xbox consoles. See the <a href=\"/witchbrook/co-op-multiplayer/\">platforms and co-op matrix</a> for subscription details.",
        },
        {
            "q": "Does Witchbrook have local couch co-op or split-screen?",
            "a_html": 'No. Witchbrook supports 1–4 player online co-op only and does not include local same-screen split-screen. Read the <a href="/witchbrook/co-op-multiplayer/">Witchbrook Co-Op &amp; Crossplay Guide</a> for hosting unlock timing, cottage unlocks, Switch 1/Switch 2 rules, and progression carry-over.',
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
    ]


def build_hub(page: dict) -> str:
    cards_html = "".join(
        f'<a class="wb-task-card" href="{esc(c["href"])}">'
        f'<img src="{esc(c["thumb"])}" width="480" height="270" alt="{esc(c["alt"])}" loading="eager">'
        f'<div class="wb-task-card-body"><strong>{esc(c["title"])}</strong><span>{esc(fmt_text(c["summary"]))}</span></div>'
        "</a>"
        for c in DATA["hub_cards"]
    )
    roster_pills = "".join(
        f'<div class="wb-roster-pill">'
        f'<img src="{esc(c["portrait"])}" width="32" height="32" alt="{esc(c["name"])} official character portrait" loading="lazy">'
        f'<span><strong>{esc(c["name"])}</strong><small>{esc(c["birthday"])}</small></span>'
        "</div>"
        for c in REVEALED_COVENMATES
    )
    dev_rows = "".join(
        "<tr>"
        f"<td><strong>{esc(item['date'])}</strong></td>"
        f"<td><strong>{esc(item['title'])}</strong></td>"
        f"<td>{esc(item['summary'])}</td>"
        "</tr>"
        for item in DEV_UPDATES
    )
    languages_str = ", ".join(LAUNCH_LANGUAGES)
    faqs = hub_faqs()
    main_html = f"""
<section class="wb-hero" aria-label="Witchbrook launch overview">
  <div class="wb-hero-copy">
    <p class="wb-meta-line">
      <span class="wb-pill">Pre-Launch · Gone Gold</span>
      <span>Heartopia.Life · Updated {esc(page['updated'])} · Pre-release information, subject to change</span>
    </p>
    <h1>{esc(page['h1'])}</h1>
    <p class="wb-hero-lead">Witchbrook is Chucklefish and Robotality's seaside magic-school life-sim RPG set in Mossport. The game has officially <strong>gone gold</strong> ahead of its <strong>{esc(DATA['release_date'])}</strong> digital launch at <strong>{esc(DATA['price_usd'])}</strong>, with Day One Xbox Game Pass, {LAUNCH_LANGUAGES_COUNT} launch languages, and 1–4 player online co-op.</p>
    <table class="wb-glance-table" aria-label="Witchbrook launch snapshot">
      <tbody>
        <tr><th>Status</th><td>Gone Gold (Dec 16, 2026) · No Steam Demo</td></tr>
        <tr><th>Release</th><td>{esc(DATA['release_short'])} · {esc(DATA['price_usd'])} · Game Pass Day One</td></tr>
        <tr><th>Platforms</th><td>PC (Steam), Switch, Switch 2, PS5, Xbox</td></tr>
        <tr><th>Co-Op</th><td>1–4 Online · No Couch Split-Screen</td></tr>
      </tbody>
    </table>
    <div class="wb-hero-actions">
      <a class="wb-btn" href="/witchbrook/characters-romance/">{REVEALED_COUNT} Revealed Covenmates</a>
      <a class="wb-btn wb-btn-secondary" href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Switch 2 Rules</a>
    </div>
  </div>
  <figure class="wb-hero-media">
    <img src="/assets/witchbrook/college-bridge.webp" width="1280" height="720" alt="A student witch flying on a broom across the stone bridge in front of Witchbrook College" loading="eager">
  </figure>
</section>

<section aria-label="Core Witchbrook guides">
  <p class="wb-section-kicker">Core Pre-Launch Guides</p>
  <div class="wb-task-grid wb-cards">{cards_html}</div>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section class="wb-preview-band" aria-labelledby="roster-preview-heading">
  <div class="wb-preview-header">
    <h2 id="roster-preview-heading">{REVEALED_COUNT} of {TOTAL_COVENMATES} Romanceable Covenmates Revealed</h2>
    <a href="/witchbrook/characters-romance/">Open searchable character database &rarr;</a>
  </div>
  <p>Romance is optional and unrestricted by gender. {REVEALED_COUNT} covenmates have official profiles, birthdays, and addresses; {UNREVEALED_COUNT} final slot is still marked Coming soon on witchbrook.com.</p>
  <div class="wb-roster-pills">{roster_pills}</div>
</section>

<section id="latest-updates">
  <h2>Latest Pre-Launch Updates</h2>
  <ul class="wb-updates-list">
    <li><span class="wb-update-date">2026-12-21</span><span>Incorporated the Dec 16 official <em>Multiplayer in Mossport</em> dev blog: added the <strong>Gone Gold</strong> milestone timeline, {LAUNCH_LANGUAGES_COUNT} launch languages, full <a href="/witchbrook/co-op-multiplayer/">co-op cottages &amp; character vs host-world progression rules</a>, and updated <a href="/witchbrook/characters-romance/#coop-dating">co-op Going Steady lock rules</a>.</span></li>
    <li><span class="wb-update-date">2026-12-15</span><span>Updated the <a href="/witchbrook/characters-romance/">Characters &amp; Romance Database</a> with all {REVEALED_COUNT} officially revealed covenmates (including Ann Cotton), birthdays, home addresses, and official portraits.</span></li>
    <li><span class="wb-update-date">2026-12-15</span><span>Added the <a href="/witchbrook/mossport-map/">Mossport Map &amp; Travel Guide</a> featuring the official illustrated Mossport map overview and {AREA_COUNT} grouped areas covering all {MAP_MARKERS_COUNT} official map markers.</span></li>
  </ul>
</section>

<section id="development-update">
  <h2>Witchbrook Development Update &amp; Milestone Timeline</h2>
  <p><strong>Development status: Gone Gold.</strong> On December 16, 2026, Chucklefish and co-developer Robotality confirmed that Witchbrook passed console certification across all launch platforms, locking in the <strong>{esc(DATA['release_date'])}</strong> launch window with final pre-release work limited to bug fixes and localization checks. Read the full <a href="https://www.witchbrook.com/multiplayer-in-mossport/" rel="noopener noreferrer" target="_blank">official Multiplayer in Mossport dev blog</a> for the complete studio Q&amp;A.</p>
  <p class="wb-scroll-hint">Swipe table horizontally to read all {len(DEV_UPDATES)} major official dev blog milestones.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Date</th><th>Official Milestone / Dev Blog</th><th>Key Confirmed Details</th></tr>
      </thead>
      <tbody>{dev_rows}</tbody>
    </table>
  </div>
</section>

<section id="release-platforms">
  <h2>Release Date, Price &amp; Platform Summary</h2>
  <p>Chucklefish confirmed the <strong>{esc(DATA['release_date'])}</strong> digital release date alongside {esc(DATA['price_usd'])} pricing and Day One Xbox Game Pass availability. Physical Standard and Collector's editions follow post-launch. Visit the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">Witchbrook Steam Store page</a> to wishlist or track pre-load updates.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Detail</th><th>Confirmed Status</th><th>Notes</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Development Status</strong></td><td>{esc(DATA['dev_status'])}</td><td>Final pre-launch polish focused on bug fixes and localization review; no further delay expected.</td></tr>
        <tr><td><strong>Release Date</strong></td><td>{esc(DATA['release_date'])}</td><td>Simultaneous digital launch across PC and consoles.</td></tr>
        <tr><td><strong>Digital Price</strong></td><td>{esc(DATA['price_usd'])}</td><td>Physical Standard and Collector's editions follow post-launch.</td></tr>
        <tr><td><strong>Platforms</strong></td><td>PC (Steam), Switch, Switch 2, PS5, Xbox One, Xbox Series X|S</td><td>Day One on Xbox Game Pass for PC and Xbox consoles.</td></tr>
        <tr><td><strong>Launch Languages ({LAUNCH_LANGUAGES_COUNT})</strong></td><td>{esc(languages_str)}</td><td>Confirmed on Steam (AppID 1846700) and the official release announcement.</td></tr>
        <tr><td><strong>Multiplayer</strong></td><td>1–4 Player Online Co-Op</td><td>No local split-screen; unlocks after enrollment &amp; starting your witch business; Switch 1/2 crossplay confirmed, full cross-vendor matrix pending. <a href="/witchbrook/co-op-multiplayer/">Full breakdown</a>.</td></tr>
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
        <tr><td><strong>Home Base</strong></td><td>Shadbrook Cottage &amp; customizable greenhouse garden</td><td>Large multi-acre farm plot with barns and sheds</td></tr>
        <tr><td><strong>Travel</strong></td><td>Foot, town bus, moped, and licensed broomstick flight</td><td>Foot, horse, minecarts, warp totems, and boat</td></tr>
        <tr><td><strong>Art &amp; Camera</strong></td><td>Detailed isometric pixel art with dynamic lighting</td><td>Classic top-down 2D pixel art</td></tr>
        <tr><td><strong>Co-Op</strong></td><td>1–4 player online co-op (no local split-screen)</td><td>Up to 4–8 players online and local split-screen on select platforms</td></tr>
      </tbody>
    </table>
  </div>
</section>

<section id="launch-plan">
  <h2>Planned Post-Launch Updates</h2>
  <p>After Witchbrook releases on {esc(DATA['release_date'])}, planned updates for this section cover the 11th covenmate profile once introduced, verified gift preference tables, semester exam walkthroughs, broomstick license unlock steps, and live town shop hours.</p>
</section>

{render_faq_block(faqs, 'Witchbrook Pre-Launch FAQ')}

<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[faq_schema(SITE + route_for(""), faqs)],
        extra_css=[HUB_CSS],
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
            "a_html": 'Two players can both ask the same covenmate out on dates, but once one player starts Going Steady with that character, that covenmate locks off from every other player in that host world. You cannot Go Steady with another player friend, though you can share a cottage. See the <a href="/witchbrook/co-op-multiplayer/#yew-lane">Co-Op Progression &amp; Dating Rules</a>.',
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Characters &amp; Romance</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill">Pre-Release Info</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · Pre-release information, subject to change · Data: {esc(DATA['data_version'])}</span>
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
  <img src="/assets/witchbrook/calico-romance.webp" width="1280" height="720" alt="Interior apartment above Calico in Mossport showing a heart reaction icon above a pink-haired classmate" loading="eager">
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
    <img src="/assets/witchbrook/college-hallway.webp" width="1280" height="720" alt="Witchbrook College North Hallway with stained-glass windows and students chatting on benches" loading="lazy">
    <figcaption>Students mingling along the stained-glass North Hallway inside Witchbrook College.</figcaption>
  </figure>
</section>

<section id="date-cards">
  <h2>Post Office Cards, Planning Dates &amp; Going Steady</h2>
  <p>Witchbrook uses a dedicated <strong>stationery card system</strong> sold at Mossport's post office—with both classic stationery and rotating seasonal designs—to manage relationship milestones:</p>
  <ol>
    <li><strong>Send cards for milestones:</strong> Send specialized cards to invite classmates on dates, confirm "Going Steady" status (which unlocks relationship privileges like sleepovers), or break up cleanly if you change direction.</li>
    <li><strong>Plan two-activity dates with 200+ chatter spots:</strong> Choose two activities around Mossport for each date and pay attention to over 200 world "date chatter" moments along the way to gauge whether your partner is enjoying the outing—dates can end warmly or awkwardly at drop-off.</li>
    <li><strong>Combine gifts with shared time:</strong> Daily conversation, gifts, and seasonal events build bond points; each covenmate has distinct relationship thresholds before opening up.</li>
  </ol>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="coop-dating">
  <h2>Romance in 4-Player Online Co-Op</h2>
  <p>In <a href="/witchbrook/co-op-multiplayer/">Witchbrook online co-op</a>, relationship stats stay tied to your individual character across worlds, but <strong>Going Steady is exclusive per host world</strong>:</p>
  <ul>
    <li><strong>Same-covenmate rivalry:</strong> Multiple players can date the same covenmate at the same time, but the moment one player enters <strong>Going Steady</strong> with that covenmate, they lock off from all other players in that host world.</li>
    <li><strong>Player-to-player romance:</strong> You can only Go Steady with an NPC covenmate—not with another multiplayer friend—though players can live in the same cottage and even share a bed.</li>
    <li><strong>Visiting as a Guest:</strong> Your relationship points carry over into a friend's world, while your Going Steady status only applies in the host world where you first entered it. If your preferred covenmate is still single in the Host's world and your points are high enough, you can ask them to Go Steady there right away.</li>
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
    cottages_str = ", ".join(COOP_COTTAGES)
    faqs = [
        {
            "q": "Does Witchbrook have local couch co-op or split-screen on Switch or PC?",
            "a_html": "No. Witchbrook supports 1–4 player online co-op only and does not include local same-screen split-screen or couch co-op on any platform.",
        },
        {
            "q": "When does multiplayer unlock and do co-op players each get a cottage?",
            "a_html": f"Online co-op unlocks within a couple of in-game days once you enroll at Witchbrook College and start your witch business. Each extra player permanently unlocks a dedicated cottage in the Host's lands ({esc(cottages_str)}), and solo players can also construct them by buying a building permit at the College shop.",
        },
        {
            "q": "Can I keep playing my character if the co-op Host is offline?",
            "a_html": "You cannot enter a Host's world while they are offline, but your character is stored independently and can continue in solo mode—returning to your last solo date and season while keeping all college progress, Knowledge Collection, relationship points, inventory, and money earned in co-op.",
        },
        {
            "q": "Can Nintendo Switch 1 and Nintendo Switch 2 players play Witchbrook together?",
            "a_html": "Yes. Developer updates confirmed Day One crossplay between Nintendo Switch and Nintendo Switch 2, with each player needing their own console, game copy, and Nintendo Switch Online subscription.",
        },
        {
            "q": "Is full crossplay between PC, PS5, Xbox, and Switch confirmed?",
            "a_html": "Switch 1 to Switch 2 Day One crossplay is explicitly confirmed, while exact cross-vendor pairing rules (such as Steam with PS5 or Switch) have not yet been published in a full official crossplay FAQ. Avoid buying mismatched platforms solely for cross-vendor co-op until Chucklefish publishes the complete launch matrix.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Co-Op &amp; Crossplay</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill">Pre-Release Info · Gone Gold</span>
  <span>Heartopia.Life · Updated {esc(page['updated'])} · Pre-release information, subject to change for Jan 28, 2027 launch</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Witchbrook supports 1–4 player online co-op on every launch platform, with NO local couch co-op or split-screen.</strong> Online co-op unlocks within a few in-game days after enrolling at Witchbrook College and opening your witch business. Day One crossplay between <strong>Nintendo Switch and Nintendo Switch 2</strong> is confirmed, while full cross-vendor crossplay pairings (PC/PS5/Xbox/Switch) have not yet been itemized in an official launch FAQ.</p>
</div>

<p class="wb-scroll-hint">Swipe table horizontally to check subscription and crossplay status per platform.</p>
<div class="wb-table-wrap">
  <table>
    <thead>
      <tr><th>Platform</th><th>Price / Access</th><th>Online Co-Op &amp; Subscription</th><th>Couch Split-Screen</th><th>Crossplay Status</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>PC (Steam)</strong></td><td>{esc(DATA['price_usd'])} (separate from PC Game Pass)</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · No extra sub</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Cross-vendor matrix TBD</span></td></tr>
      <tr><td><strong>PC (Xbox Game Pass)</strong></td><td>Day One on PC Game Pass / Ultimate</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Game Pass active</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Xbox ecosystem / cross-vendor TBD</span></td></tr>
      <tr><td><strong>Nintendo Switch 2</strong></td><td>{esc(DATA['price_usd'])}</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires NSO</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 1 Confirmed (Day 1)</span></td></tr>
      <tr><td><strong>Nintendo Switch</strong></td><td>{esc(DATA['price_usd'])}</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires NSO</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 2 Confirmed (Day 1)</span></td></tr>
      <tr><td><strong>Xbox Series X|S &amp; One</strong></td><td>{esc(DATA['price_usd'])} · Day One Game Pass</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires Xbox Game Pass Core/Standard/Ultimate</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Cross-vendor matrix TBD</span></td></tr>
      <tr><td><strong>PlayStation 5</strong></td><td>{esc(DATA['price_usd'])}</td><td><span class="wb-tag wb-tag-yes">1–4 Online</span> · Requires PS Plus</td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-tbd">Cross-vendor matrix TBD</span></td></tr>
    </tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#couch-coop">Couch Co-Op &amp; Store Features</a>
  <a href="#how-to-start">How to Unlock &amp; Join</a>
  <a href="#switch-crossplay">Switch 1 &amp; Switch 2 Setup</a>
  <a href="#yew-lane">Cottages, Progression &amp; Dating</a>
  <a href="#offline-saves">Offline Play &amp; Save Slots</a>
  <a href="#pc-specs">PC &amp; Steam Deck Specs</a>
  <a href="#faq">FAQ</a>
</nav>

<figure class="wb-figure wb-figure-compact">
  <img src="/assets/witchbrook/steam-coop-features.webp" width="396" height="263" alt="Official Witchbrook Steam store feature list showing Single-player, Online Co-op, Steam Cloud, Family Sharing, and Full Controller Support for Xbox and PlayStation controllers" loading="eager">
  <figcaption>Official Steam store capability panel confirming Online Co-op and full Xbox/PlayStation controller support, with no Local Co-op or Split-Screen tag.</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="couch-coop">
  <h2>Local Couch Co-Op Verdict</h2>
  <p>Witchbrook does not include same-screen split-screen or single-device local co-op on PC, Switch, Switch 2, PS5, or Xbox. Two people playing together in the same room need <strong>two separate devices and two copies of the game</strong> (or Game Pass access on supported PC/Xbox hardware) connected online.</p>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/coop-festival.webp" width="1280" height="720" alt="Online co-op players including Josh, Millie, and Ethan gathering at a Mossport market with stalls and the Dough Bros truck" loading="lazy">
    <figcaption>Online co-op players with visible nameplates exploring a seasonal Mossport market together.</figcaption>
  </figure>
</section>

<section id="how-to-start">
  <h2>How to Unlock and Start Online Co-Op</h2>
  <p>Multiplayer unlocks quickly—typically within a couple of in-game days—once two story milestones are complete:</p>
  <ol>
    <li><strong>Complete early setup:</strong> Officially enroll at Witchbrook College and open your witch business.</li>
    <li><strong>Host or open your lobby:</strong> As Host, send direct invites to up to 3 friends, or switch off <strong>invite only</strong> so Guest players can join straight from your Steam Friend List.</li>
    <li><strong>Bring an existing character:</strong> Guests join using their own character save, carrying personal academic progress, Knowledge Collection, relationship stats, inventory, and money into the Host's world.</li>
  </ol>
</section>

<section id="switch-crossplay">
  <h2>Nintendo Switch &amp; Switch 2 Co-Op Checklist</h2>
  <p>Nintendo Switch and Nintendo Switch 2 players can join the same online Mossport session from Day One. Exact console invite menus are not yet shown pre-launch, but the required hardware and subscriptions are clear:</p>
  <ol>
    <li><strong>Separate consoles:</strong> Two Switch 1 units, two Switch 2 units, or one of each.</li>
    <li><strong>Individual game copies:</strong> Each console requires its own {esc(DATA['price_usd'])} digital copy (or post-launch physical copy).</li>
    <li><strong>Nintendo Switch Online:</strong> Active NSO memberships are required for online co-op on Nintendo hardware.</li>
  </ol>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="yew-lane">
  <h2>Cottages, Character vs Host-World Progression &amp; Co-Op Rules</h2>
  <p>Each extra friend who joins permanently unlocks one of {len(COOP_COTTAGES)} named cottages on the player lands alongside Shadbrook Cottage along Yew Lane: the <strong>Sunroom</strong>, <strong>Overlook</strong>, and <strong>Waterwheel</strong> cottages. Guests can claim separate cottages or bunk together in one, and unlocked cottages stay in the Host's world even when playing solo later. Solo players can also build them by purchasing a <strong>building permit from the College shop</strong>. Both Host and Guests can redecorate cottages live in co-op using the <strong>telekinesis spell</strong> to move furniture.</p>
  <p class="wb-scroll-hint">Swipe table horizontally to compare what follows your character vs what stays in the Host's world.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>System</th><th>Tied To</th><th>Confirmed Co-Op Behavior</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Cottages ({esc(cottages_str)})</strong></td><td>Host World</td><td>Permanently unlocked on the Host's land when friends join; Guests can live separately or bunk together, and anyone can redecorate using telekinesis. Solo players unlock them via a College shop building permit.</td></tr>
        <tr><td><strong>College, Exams &amp; Graduation</strong></td><td>Your Character</td><td>Every player must attend classes, pass exams, and graduate individually; progress carries over when visiting another world.</td></tr>
        <tr><td><strong>Knowledge &amp; Study Bonuses</strong></td><td>Your Character (Co-Op Share)</td><td>Foraging, crafting new magical items, or banishing demons shares Knowledge with all players on-screen at the time, plus a dedicated bonus for studying together.</td></tr>
        <tr><td><strong>Witch Business &amp; Earnings</strong></td><td>Host World</td><td>Business name, requests, crafting, deliveries, and rank belong to the Host's world; payouts go to a shared dropbox that players can split equally (or take outright).</td></tr>
        <tr><td><strong>Inventory, Money &amp; Relationship Points</strong></td><td>Your Character</td><td>Held inventory, earned money, and NPC relationship stats travel with your character between solo and Guest sessions.</td></tr>
        <tr><td><strong>In-Game Date &amp; Season</strong></td><td>Host World</td><td>Time follows whichever world you are currently inside; returning to your solo file loads your last solo date while keeping character progress earned in co-op.</td></tr>
        <tr><td><strong>Festivals &amp; Event Tokens</strong></td><td>Shared Goal / Personal Spend</td><td>Team mini-games such as Halloween trick-or-treating pool tokens toward team goals, but event shop items can only be bought with tokens you personally accrued.</td></tr>
        <tr><td><strong>Romance &amp; Going Steady</strong></td><td>Host World Lock</td><td>Friends can pursue the same <a href="/witchbrook/characters-romance/#coop-dating">covenmate</a>, but once one player starts <strong>Going Steady</strong>, that covenmate locks off from everyone else in that host world. Going Steady applies only in the world where it began, and players cannot Go Steady with each other (though they can share a cottage or bed).</td></tr>
      </tbody>
    </table>
  </div>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/study-session-ui.webp" width="1280" height="720" alt="Witchbrook Study Session UI showing New Knowledge, Merits Earned, and the Study with a friend bonus slot" loading="lazy">
    <figcaption>In-game Study Session notebook displaying the dedicated bonus slot for studying with a friend.</figcaption>
  </figure>
</section>

<section id="offline-saves">
  <h2>Offline Play &amp; Multiple Character Save Slots</h2>
  <p>If your co-op Host is offline, you cannot load into their world without them. However, Witchbrook supports <strong>multiple character save slots</strong>, and your Guest character always remains playable in single player:</p>
  <ul>
    <li><strong>Continue solo anytime:</strong> Loading your Guest character into single player resumes your own solo calendar date and season without losing the academic progress, Knowledge Collection, relationship stats, inventory, or money you earned in your friend's world.</li>
    <li><strong>Separate solo vs co-op characters:</strong> Because time, cottages, and business rank stay tied to each Host's world, keeping one character slot for solo play and a second character slot for your regular co-op group prevents mismatched pacing.</li>
  </ul>
</section>

<section id="pc-specs">
  <h2>PC Requirements &amp; Steam Deck Status</h2>
  <p>On the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">official Steam store page</a>, Witchbrook lists <strong>Windows 10+ (64-bit)</strong>, a quad-core CPU, <strong>8 GB RAM</strong>, a DirectX 11 GPU with at least <strong>4 GB VRAM</strong>, and <strong>2 GB available storage</strong> as minimum requirements. Native Mac and Linux builds are not planned; the developers stated the game runs well through Proton on Steam Deck, though official Valve Steam Deck Verification status is still pending.</p>
  <figure class="wb-figure wb-figure-compact">
    <img src="/assets/witchbrook/steam-pc-specs.webp" width="780" height="191" alt="Official Witchbrook Steam system requirements panel listing Windows 10 64-bit, Quad-core CPU, 8 GB RAM, 4 GB VRAM DX11 GPU, and 2 GB storage" loading="lazy">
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
  <span class="wb-pill">Pre-Release Info</span>
  <span>Updated {esc(page['updated'])} · Subject to change · {AREA_COUNT} areas / {MAP_MARKERS_COUNT} markers</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Every colored area on the <a href="https://www.witchbrook.com/map-of-mossport/" rel="noopener noreferrer" target="_blank">Official Map of Mossport</a> is playable</strong>, spanning north to south from Witchbrook College to the southern beaches and harbour.</p>
</div>

<figure class="wb-figure">
  <img src="/assets/witchbrook/mossport-map-overview.webp" width="1200" height="864" alt="Official illustrated Map of Mossport showing Witchbrook College and lakes at top, green Shadhollow woodland to the west, central town streets, and Parasol Sands beach and docks at the south" loading="eager">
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
    <img src="/assets/witchbrook/parasol-sands-beach.webp" width="1280" height="720" alt="A wooden painter's deck with easels and deck chairs overlooking the golden beach at Parasol Sands in southern Mossport" loading="lazy">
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
    <img src="/assets/witchbrook/mossport-street-transit.webp" width="1280" height="720" alt="Busy Mossport town street showing a local bus, a student riding a moped, pedestrians, and cafe tables" loading="lazy">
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
  <p>Ahead of Witchbrook's {esc(DATA['release_date'])} release, facts in this section—release dates, platforms, pricing, Steam minimum specs, the {REVEALED_COUNT} officially revealed covenmates, the {MAP_MARKERS_COUNT} official Map of Mossport markers, and online co-op rules—come from official Chucklefish announcements, witchbrook.com, Steam (AppID 1846700), and verified multi-source reports.</p>
  <p>We keep confirmed pre-launch facts separate from unverified post-launch details. Gift tables, heart thresholds, live shop schedules, and exam solutions will only be published after verification in the live release build.</p>
</section>
<section>
  <h2>Current Coverage</h2>
  <ul>
    <li><a href="/witchbrook/">Witchbrook Guide &amp; Wiki Hub</a> — launch schedule, pricing, classes, and Stardew Valley comparison.</li>
    <li><a href="/witchbrook/characters-romance/">Characters &amp; Romance Database</a> — searchable roster of {TOTAL_COVENMATES} covenmate slots ({REVEALED_COUNT} revealed) with portraits, birthdays, and addresses.</li>
    <li><a href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Crossplay Guide</a> — 1–4 player online co-op, no local split-screen confirmation, Switch 1/2 crossplay, and Steam specs.</li>
    <li><a href="/witchbrook/mossport-map/">Mossport Map &amp; Travel Guide</a> — illustrated official map overview, {AREA_COUNT} grouped areas, and confirmed travel modes.</li>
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
    <li><strong>Factual updates:</strong> Release-date changes, the 11th covenmate reveal, confirmed cross-vendor crossplay details, or Steam Deck verification updates.</li>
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
        f'<span><strong>Witchbrook</strong><br>{esc(DATA["release_short"])} launch, {REVEALED_COUNT} revealed romance options, online co-op &amp; Mossport map</span>'
        '</a>'
        '<!-- END WITCHBROOK CARD -->'
    )
    path = ROOT / "index.html"
    raw_bytes = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw_bytes else "\n"
    raw = raw_bytes.decode("utf-8")
    text = raw.replace("\r\n", "\n")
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
    raw = raw_bytes.decode("utf-8")
    text = raw.replace("\r\n", "\n")
    for p in DATA["pages"]:
        url = SITE + route_for(p["slug"])
        priority = "0.8" if p["slug"] == "" else ("0.5" if p.get("plain") else "0.7")
        entry = (
            "    <url>\n"
            f"        <loc>{url}</loc>\n"
            f"        <lastmod>{p['updated']}</lastmod>\n"
            "        <changefreq>weekly</changefreq>\n"
            f"        <priority>{priority}</priority>\n"
            "    </url>\n"
        )
        block_re = re.compile(rf"[ \t]*<url>\s*<loc>{re.escape(url)}</loc>[\s\S]*?</url>\s*", re.M)
        if block_re.search(text):
            text = block_re.sub(entry, text, count=1)
        else:
            text = text.replace("</urlset>", entry + "</urlset>")
    ET.fromstring(text)
    path.write_text(text.replace("\n", nl), encoding="utf-8", newline="")


def main() -> None:
    builders = {
        "": build_hub,
        "characters-romance": build_characters,
        "co-op-multiplayer": build_coop,
        "mossport-map": build_map,
        "about": build_about,
        "contact": build_contact,
    }
    for page in DATA["pages"]:
        slug = page["slug"]
        out_html = "\n".join(line.rstrip() for line in builders[slug](page).splitlines()) + "\n"
        target = ROOT / "witchbrook" / (f"{slug}/index.html" if slug else "index.html")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(out_html, encoding="utf-8", newline="\n")
    update_root_more_games()
    update_sitemap()
    print(
        f"Built {len(DATA['pages'])} Witchbrook pages "
        f"({REVEALED_COUNT}/{TOTAL_COVENMATES} covenmates, {AREA_COUNT} area groups/{MAP_MARKERS_COUNT} markers) "
        "and synced More games + sitemap."
    )


if __name__ == "__main__":
    main()
