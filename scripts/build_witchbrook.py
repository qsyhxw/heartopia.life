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

# Inherit exact analytics & NitroPay blocks from the reviewed regular guide reference.
REF_HTML = (ROOT / "loftia/fishing/index.html").read_text(encoding="utf-8")
REF_SCRIPTS = re.findall(r"<script\b[^>]*>[\s\S]*?</script>", REF_HTML, re.I)

UMAMI_GA_SCRIPTS = "\n".join(
    block
    for block in REF_SCRIPTS
    if "application/ld+json" not in block
    and "nitroAds" not in block
    and "nitropay.com" not in block
)
REGULAR_HEAD_SCRIPTS = "\n".join(
    block
    for block in REF_SCRIPTS
    if "application/ld+json" not in block
    and "createAd('heartopia_anchor'" not in block
)
AD_UNITS = next(
    block for block in REF_SCRIPTS if "createAd('heartopia_anchor'" in block
)

assert "ads-2368.js" in REGULAR_HEAD_SCRIPTS, "Missing NitroPay loader"
assert "G-FRJ91G3VRR" in UMAMI_GA_SCRIPTS, "Missing GA4 script"
assert "stats.megabonk.org" in UMAMI_GA_SCRIPTS, "Missing Umami script"


def esc(value: str) -> str:
    return html_lib.escape(str(value), quote=True)


def asset_ver(rel_path: str) -> str:
    raw = (ROOT / rel_path).read_bytes()
    return hashlib.sha256(raw).hexdigest()[:10]


THEME_CSS = f"/assets/witchbrook/theme.css?v={asset_ver('assets/witchbrook/theme.css')}"
HUB_CSS = f"/assets/witchbrook/hub.css?v={asset_ver('assets/witchbrook/hub.css')}"
FILTER_JS = f"/assets/witchbrook/characters-filter.js?v={asset_ver('assets/witchbrook/characters-filter.js')}"


def page_map() -> dict[str, dict]:
    return {p["slug"]: p for p in DATA["pages"]}


def route_for(slug: str) -> str:
    return f"/witchbrook/{slug}/" if slug else "/witchbrook/"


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
    anchor_links = (
        '<li><a href="/witchbrook/#release-platforms">Release Date &amp; Platforms</a></li>'
        '<li><a href="/witchbrook/#magic-classes">Magic Classes &amp; Exams</a></li>'
        '<li><a href="/witchbrook/#stardew-comparison">Witchbrook vs Stardew Valley</a></li>'
        '<li><a href="/witchbrook/#faq">Pre-Launch FAQ</a></li>'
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
        "<p>Pre-launch coverage of Witchbrook College, Mossport districts, covenmate romance mechanics, and online co-op rules.</p>"
        "<p>Unofficial fan section published by Heartopia.Life. Not affiliated with Chucklefish or Robotality.</p>"
        "</div>"
        f'<div class="wb-footer-col"><h3>Core Guides</h3><ul>{guide_links}</ul></div>'
        f'<div class="wb-footer-col"><h3>Quick Topics</h3><ul>{anchor_links}</ul></div>'
        f'<div class="wb-footer-col"><h3>Official Resources</h3><ul>{official_links}</ul></div>'
        "</div>"
        '<div class="wb-footer-bottom">'
        f"<span>Section updated {esc(updated)} · Pre-launch build (Launches Jan 28, 2027)</span>"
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


def render_faq_block(faqs: list[dict[str, str]], heading: str = "Frequently Asked Questions") -> str:
    items = "".join(
        f"<details><summary>{esc(item['q'])}</summary><p>{esc(item['a'])}</p></details>"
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
        f'<body class="{" ".join(body_classes)}" data-format="{esc(page["format"])}">\n'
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


def build_hub(page: dict) -> str:
    cards_html = "".join(
        f'<a class="wb-task-card" href="{esc(c["href"])}">'
        f'<img src="{esc(c["thumb"])}" width="480" height="270" alt="{esc(c["alt"])}" loading="eager">'
        f'<div class="wb-task-card-body"><strong>{esc(c["title"])}</strong><span>{esc(c["summary"])}</span></div>'
        "</a>"
        for c in DATA["hub_cards"]
    )
    roster_pills = "".join(
        f'<div class="wb-roster-pill"><strong>{esc(c["name"])}</strong><small>{esc(c["location"])}</small></div>'
        for c in DATA["covenmates"]
        if c["status"] == "revealed"
    )
    main_html = f"""
<section class="wb-hero" aria-label="Witchbrook launch overview">
  <div class="wb-hero-copy">
    <p class="wb-meta-line">
      <span class="wb-pill">Pre-Launch · Unofficial</span>
      <span>Heartopia.Life · Updated {esc(DATA['updated'])} · Info subject to launch build</span>
    </p>
    <h1>{esc(page['h1'])}</h1>
    <p class="wb-hero-lead">Witchbrook is Chucklefish and Robotality's seaside magic-school life-sim RPG set in Mossport. It has not released yet: digital launch is set for <strong>January 28, 2027</strong> at <strong>$24.99 USD</strong>, with Day One Xbox Game Pass and 1–4 player online co-op.</p>
    <table class="wb-glance-table" aria-label="Witchbrook launch snapshot">
      <tbody>
        <tr><th>Release</th><td>Jan 28, 2027 (No Steam Demo)</td></tr>
        <tr><th>Price</th><td>$24.99 · Xbox Game Pass Day One</td></tr>
        <tr><th>Platforms</th><td>PC, Switch, Switch 2, PS5, Xbox</td></tr>
        <tr><th>Co-Op</th><td>1–4 Online · No Couch Split-Screen</td></tr>
      </tbody>
    </table>
    <div class="wb-hero-actions">
      <a class="wb-btn" href="/witchbrook/characters-romance/">All 11 Romance Options</a>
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
    <h2 id="roster-preview-heading">9 of 11 Romanceable Covenmates Revealed</h2>
    <a href="/witchbrook/characters-romance/">Open searchable character database &rarr;</a>
  </div>
  <p>Romance is optional and unrestricted by gender. Two final student slots remain under wraps until launch day.</p>
  <div class="wb-roster-pills">{roster_pills}</div>
</section>

<section id="latest-updates">
  <h2>Latest Pre-Launch Updates</h2>
  <ul class="wb-updates-list">
    <li><span class="wb-update-date">2026-12-15</span><span>Launched the <a href="/witchbrook/characters-romance/">Characters &amp; Romance Database</a> covering all 9 revealed covenmates, Post Office date cards, and co-op romance rules.</span></li>
    <li><span class="wb-update-date">2026-12-15</span><span>Published the <a href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Crossplay Matrix</a> confirming 1–4 player online multiplayer, Switch 1/Switch 2 crossplay, and no local split-screen.</span></li>
    <li><span class="wb-update-date">2026-12-15</span><span>Added the <a href="/witchbrook/mossport-map/">Mossport Map &amp; Travel Guide</a> detailing all 9 confirmed town and college districts from Witchbrook College to Harbour.</span></li>
  </ul>
</section>

<section id="release-platforms">
  <h2>Release Date, Price &amp; Platform Summary</h2>
  <p>Chucklefish revealed the <strong>January 28, 2027</strong> digital release date alongside pricing and Day One subscription access. Physical Standard and Collector's editions will arrive after the digital launch. Check the official <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">Witchbrook Steam Store page</a> to wishlist or track pre-load notices.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Detail</th><th>Confirmed Status</th><th>Notes for Launch</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Release Date</strong></td><td>January 28, 2027</td><td>Simultaneous digital launch across PC and consoles.</td></tr>
        <tr><td><strong>Digital Price</strong></td><td>$24.99 USD</td><td>Standard and Collector's physical editions follow post-launch.</td></tr>
        <tr><td><strong>Platforms</strong></td><td>PC (Steam), Switch, Switch 2, PS5, Xbox One, Xbox Series X|S</td><td>Day One on Xbox Game Pass (PC &amp; Xbox consoles).</td></tr>
        <tr><td><strong>Multiplayer</strong></td><td>1–4 Player Online Co-Op</td><td>No local couch split-screen; Switch 1/Switch 2 crossplay confirmed. <a href="/witchbrook/co-op-multiplayer/">Full rules</a>.</td></tr>
        <tr><td><strong>PC Minimum Specs</strong></td><td>Windows 10+ 64-bit, Quad-core CPU, 8 GB RAM, DX11 GPU (4 GB VRAM), 2 GB storage</td><td>No native Mac/Linux builds planned; runs via Proton on Steam Deck.</td></tr>
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="magic-classes">
  <h2>Magic Classes, Merits &amp; Daily Loop</h2>
  <p>Your daily schedule in Mossport balances college lessons, practical assignments, personal cottage upkeep, and running a witch delivery business. Attending classes earns <strong>College Merits</strong> used to sit semester exams, unlock new spells, and advance from Apprentice toward Journeyman rank—opening deeper areas such as woodland trails.</p>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/alchemy-class.webp" width="1280" height="720" alt="Professor Wixx instructing students inside the Witchbrook College Alchemy Laboratory" loading="lazy">
    <figcaption>Alchemy Laboratory practical session at Witchbrook College (official Steam preview).</figcaption>
  </figure>
  <div class="wb-card-grid">
    <div class="wb-card"><h3>Alchemy</h3><p>Forage local Mossport flora and fauna to brew herbal teas, topical salves, and advanced potions.</p></div>
    <div class="wb-card"><h3>Astrology</h3><p>Nighttime classes in the Observatory featuring constellation tracking and mana-based telescope exercises.</p></div>
    <div class="wb-card"><h3>Tarot &amp; Divination</h3><p>Daytime Observatory lessons teaching tarot readings to advise townsfolk on love, travel, and finance.</p></div>
    <div class="wb-card"><h3>Rituals &amp; Arcane Arts</h3><p>Higher-tier studies covering ritual circles and demons, unlocked after passing Semester 1 and 2 exams.</p></div>
  </div>
</section>

<section id="stardew-comparison">
  <h2>Witchbrook vs Stardew Valley: Key Differences</h2>
  <p>Although Chucklefish originally published Stardew Valley, Witchbrook is developed in-house with Robotality around magic college academics rather than industrial crop farming.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Feature</th><th>Witchbrook</th><th>Stardew Valley</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Core Fantasy</strong></td><td>Seaside magic college &amp; city slice-of-life in Mossport</td><td>Rural farming, livestock &amp; homesteading in Pelican Town</td></tr>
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
  <h2>What This Section Adds on Launch Day</h2>
  <p>Once Witchbrook goes live on January 28, 2027, this hub will expand immediately with the final 2 covenmate profiles, complete gift preference tables, semester exam walkthroughs, broomstick license unlock steps, and live town shop hours—plus direct updates from the <a href="https://www.witchbrook.com/" rel="noopener noreferrer" target="_blank">official Witchbrook site</a>.</p>
</section>

{render_faq_block(DATA['hub_faqs'], 'Witchbrook Pre-Launch FAQ')}

<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
"""
    return render_shell(
        page,
        main_html,
        schemas=[faq_schema(SITE + route_for(""), DATA["hub_faqs"])],
        extra_css=[HUB_CSS],
        include_ads=True,
    )


def build_characters(page: dict) -> str:
    rows = []
    for c in DATA["covenmates"]:
        tag = (
            '<span class="wb-tag wb-tag-yes">Revealed</span>'
            if c["status"] == "revealed"
            else '<span class="wb-tag wb-tag-tbd">Launch Reveal</span>'
        )
        search_blob = f"{c['name']} {c['role']} {c['location']} {c['details']}".lower()
        rows.append(
            f'<tr data-status="{esc(c["status"])}" data-search="{esc(search_blob)}">'
            f"<td><strong>{esc(c['name'])}</strong></td>"
            f"<td>{tag}</td>"
            f"<td>{esc(c['role'])}</td>"
            f"<td>{esc(c['location'])}</td>"
            f"<td>{esc(c['details'])}</td>"
            "</tr>"
        )
    faqs = [
        {
            "q": "How many romanceable characters are in Witchbrook?",
            "a": "Chucklefish confirmed 11 romanceable student covenmates in total. Nine have been named ahead of launch, and the final two remain unrevealed until January 28, 2027.",
        },
        {
            "q": "Are romance options gender-locked in Witchbrook?",
            "a": "No. You can pursue any of the 11 covenmates regardless of gender, or stay purely platonic friends without locking yourself out of main story progression.",
        },
        {
            "q": "Can two co-op players date the same character?",
            "a": "Yes. Official multiplayer previews confirm that friends in the same online co-op world can pursue covenmates independently, including competing for the same romance candidate.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Characters &amp; Romance</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill">Pre-Launch Info</span>
  <span>Heartopia.Life · Updated {esc(DATA['updated'])} · Subject to Jan 28, 2027 launch build</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Witchbrook has 11 romanceable covenmates</strong>—all fellow students at Witchbrook College—and <strong>9 have been officially named</strong>: Hana Satō, Eli Ivers, Cormac Fitzroy, Pip Marin, Evadne Gladwin, Leif Blomgren, Kiara Chandra, Vivi Barcenas, and Klaus Landry. Romance is completely optional and has no gender restrictions.</p>
  <p>Exact gift favorite lists, heart thresholds, and hourly NPC schedules will be filled in immediately after the January 28, 2027 launch.</p>
</div>

<div class="wb-filter-bar filter-bar" role="region" aria-label="Filter Witchbrook romanceable characters">
  <div class="wb-filter-field">
    <label for="wb-char-search">Search name, role, or Mossport location</label>
    <input id="wb-char-search" type="search" placeholder="e.g. Hana, Calico, Forest, Harbour...">
  </div>
  <div class="wb-filter-field">
    <label for="wb-char-status">Reveal status</label>
    <select id="wb-char-status">
      <option value="all">All 11 covenmate slots</option>
      <option value="revealed">Revealed (9)</option>
      <option value="unrevealed">Unrevealed until launch (2)</option>
    </select>
  </div>
  <button id="wb-char-reset" type="button" class="wb-filter-reset">Clear filter</button>
</div>
<p id="wb-char-count" class="wb-filter-status">Showing 11 of 11 romanceable covenmate slots.</p>

<div class="wb-table-wrap">
  <table>
    <thead>
      <tr><th>Covenmate</th><th>Status</th><th>Role / Archetype</th><th>Known Hangout</th><th>Pre-Launch Profile</th></tr>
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
  <img src="/assets/witchbrook/calico-romance.webp" width="1280" height="720" alt="Interior apartment above the Calico shop in Mossport with a heart reaction icon above a pink-haired covenmate" loading="eager">
  <figcaption>Heart reaction during a private visit above Calico in Mossport (official Steam preview).</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="romance-mechanics">
  <h2>How Dating and Friendship Work in Mossport</h2>
  <p>Every covenmate and townsfolk NPC follows an independent real-time routine that shifts with the time of day, weather, and season. Rather than standing in one fixed tile all week, students attend lectures, work part-time shifts, and wander around <a href="/witchbrook/mossport-map/">Mossport's districts</a>.</p>
  <ul>
    <li><strong>Track classmates on your map:</strong> In-game map markers (including character icons) help locate specific covenmates while they move through daily routines.</li>
    <li><strong>No forced romance:</strong> Keeping relationships platonic unlocks full friendships without cutting off college graduation or core story events.</li>
    <li><strong>Individual pacing:</strong> Each covenmate opens up along their own character storyline, progressing into deeper hangouts and sleepovers as trust grows.</li>
  </ul>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/college-hallway.webp" width="1280" height="720" alt="Witchbrook College North Hallway with stained-glass windows and students chatting on benches" loading="lazy">
    <figcaption>Daily student mingling along the stained-glass hallway inside Witchbrook College.</figcaption>
  </figure>
</section>

<section id="date-cards">
  <h2>Post Office Cards, Planning Dates &amp; Going Steady</h2>
  <p>Witchbrook replaces generic bouquet gifting with a dedicated <strong>stationery card system</strong> detailed in Chucklefish's developer blogs on the <a href="https://www.witchbrook.com/" rel="noopener noreferrer" target="_blank">official Witchbrook website</a>:</p>
  <ol>
    <li><strong>Send cards for milestones:</strong> Use specialized cards to invite classmates out, confess romantic feelings, confirm "going steady" status, or end a relationship cleanly if you change direction.</li>
    <li><strong>Customize your dates:</strong> Pick where to meet around Mossport—from seaside strolls at Parasol Sands to cozy town cafés—leading to tailored date outcomes that can go smoothly or turn delightfully awkward.</li>
    <li><strong>Combine gifts with shared time:</strong> Daily conversation, thoughtful gifts, and attending events together build bond progress alongside formal date cards.</li>
  </ol>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="coop-dating">
  <h2>Romance in 4-Player Online Co-Op</h2>
  <p>If you enroll alongside friends in <a href="/witchbrook/co-op-multiplayer/">Witchbrook online co-op</a>, relationship tracking remains personal rather than locked to the host. Every player can court covenmates independently, and friends can even chase the same romance candidate for lighthearted rivalry while sharing Mossport.</p>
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
            "a": "No. Witchbrook does not support local split-screen or same-console couch co-op on any platform. Multiplayer is online-only for 1 to 4 players.",
        },
        {
            "q": "Can Nintendo Switch 1 and Nintendo Switch 2 players play Witchbrook together?",
            "a": "Yes. Chucklefish confirmed crossplay between Nintendo Switch and Nintendo Switch 2 from launch day, provided each player owns a copy and holds an active Nintendo Switch Online membership.",
        },
        {
            "q": "Do co-op friends share a single house in Witchbrook?",
            "a": "No. Going online expands the land around Shadbrook Cottage along Yew Lane so each joining friend gets their own cozy cottage and garden to decorate.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Co-Op &amp; Crossplay</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill">Pre-Launch Info</span>
  <span>Heartopia.Life · Updated {esc(DATA['updated'])} · Subject to Jan 28, 2027 launch build</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Yes, Witchbrook has 1–4 player online co-op from Day One—but NO local couch co-op or split-screen.</strong> Every friend playing together needs their own system and copy of the game. Crossplay is confirmed, including seamless Day One crossplay between Nintendo Switch and Nintendo Switch 2.</p>
</div>

<div class="wb-table-wrap">
  <table>
    <thead>
      <tr><th>Platform</th><th>Launch Date</th><th>Price / Access</th><th>Online Co-Op</th><th>Couch Split-Screen</th><th>Crossplay</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>PC (Steam)</strong></td><td>Jan 28, 2027</td><td>$24.99</td><td><span class="wb-tag wb-tag-yes">1–4 Players</span></td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Supported</span></td></tr>
      <tr><td><strong>Nintendo Switch 2</strong></td><td>Jan 28, 2027</td><td>$24.99</td><td><span class="wb-tag wb-tag-yes">1–4 Players (NSO)</span></td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 1 &amp; Crossplay</span></td></tr>
      <tr><td><strong>Nintendo Switch</strong></td><td>Jan 28, 2027</td><td>$24.99</td><td><span class="wb-tag wb-tag-yes">1–4 Players (NSO)</span></td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Switch 2 &amp; Crossplay</span></td></tr>
      <tr><td><strong>Xbox Series X|S &amp; One</strong></td><td>Jan 28, 2027</td><td>$24.99 · Game Pass Day One</td><td><span class="wb-tag wb-tag-yes">1–4 Players</span></td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Supported</span></td></tr>
      <tr><td><strong>PlayStation 5</strong></td><td>Jan 28, 2027</td><td>$24.99</td><td><span class="wb-tag wb-tag-yes">1–4 Players (PS Plus)</span></td><td><span class="wb-tag wb-tag-no">No</span></td><td><span class="wb-tag wb-tag-yes">Supported</span></td></tr>
    </tbody>
  </table>
</div>

<nav class="toc" aria-label="On this page">
  <a href="#couch-coop">Couch Co-Op Verdict</a>
  <a href="#switch-crossplay">Switch 1 &amp; Switch 2 Setup</a>
  <a href="#yew-lane">What Is Shared vs Individual</a>
  <a href="#pc-specs">PC &amp; Steam Deck Specs</a>
  <a href="#faq">FAQ</a>
</nav>

<figure class="wb-figure">
  <img src="/assets/witchbrook/coop-festival.webp" width="1280" height="720" alt="Online co-op players named Josh, Millie, and Ethan gathering at a Mossport market with stalls and the Dough Bros truck" loading="eager">
  <figcaption>Online co-op players with visible nameplates exploring a seasonal Mossport market together.</figcaption>
</figure>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="couch-coop">
  <h2>Why There Is No Local Couch Co-Op</h2>
  <p>Witchbrook is built around an open, living coastal town where up to four players roam separate districts of <a href="/witchbrook/mossport-map/">Mossport</a> simultaneously—attending different classes, decorating their own cottages, or visiting NPCs on independent schedules. Because of that structure, same-screen split-screen and single-device couch co-op are not supported.</p>
  <p>If two people want to play together in the same living room, plan for <strong>two consoles or PCs and two copies of Witchbrook</strong> (or use Xbox Game Pass on PC/Xbox to lower household entry cost).</p>
</section>

<section id="switch-crossplay">
  <h2>Nintendo Switch &amp; Switch 2 Co-Op Requirements</h2>
  <p>If one player upgrades to Nintendo Switch 2 while a friend stays on the original Nintendo Switch, both can still join the same Mossport session on January 28, 2027. Prepare three items before launch:</p>
  <ol>
    <li><strong>Separate consoles:</strong> Two Switch 1 units, two Switch 2 units, or one of each.</li>
    <li><strong>Individual game copies:</strong> Each console needs its own digital ($24.99) or post-launch physical copy.</li>
    <li><strong>Nintendo Switch Online:</strong> Active NSO subscriptions are required for online sessions on Nintendo hardware.</li>
  </ol>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="yew-lane">
  <h2>What Co-Op Players Share vs Keep Separate</h2>
  <p>Joining a friend's world transforms the neighborhood around <strong>Shadbrook Cottage along Yew Lane</strong>, opening extra cottages and gardens so every player has personal space while collaborating across campus.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>System</th><th>Shared or Individual?</th><th>How It Works in Co-Op</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Town &amp; Events</strong></td><td>Shared</td><td>Explore Mossport, attend seasonal festivals, and race brooms through parks together.</td></tr>
        <tr><td><strong>Housing (Yew Lane)</strong></td><td>Individual cottages in a shared lane</td><td>The land along Yew Lane expands to give each visiting witch their own customizable cottage and garden.</td></tr>
        <tr><td><strong>Witch Business</strong></td><td>Shared collaboration</td><td>Team up on magical deliveries and errands to grow your business together.</td></tr>
        <tr><td><strong>Classes &amp; Study Bonuses</strong></td><td>Individual progress, co-op bonus</td><td>Sit together in lectures and study with friends to trigger the co-op study bonus shown in the Study Session notebook.</td></tr>
        <tr><td><strong>Romance &amp; Covenmates</strong></td><td>Individual (can overlap)</td><td>Friends can pursue separate <a href="/witchbrook/characters-romance/">covenmates</a> or playfully compete for the same romance option.</td></tr>
      </tbody>
    </table>
  </div>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/lecture-hall-coop.webp" width="1280" height="720" alt="Online players Jess, Milo, and Nora seated together inside the Witchbrook College lecture theatre" loading="lazy">
    <figcaption>Multiple co-op students attending a lecture together inside Witchbrook College.</figcaption>
  </figure>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/study-session-ui.webp" width="1280" height="720" alt="Witchbrook Study Session UI showing New Knowledge, Merits Earned, and the Study with a friend bonus slot" loading="lazy">
    <figcaption>The in-game Study Session notebook highlights a dedicated bonus for studying with a friend.</figcaption>
  </figure>
</section>

<section id="pc-specs">
  <h2>PC Requirements &amp; Steam Deck Notes</h2>
  <p>According to the <a href="https://store.steampowered.com/app/1846700/Witchbrook/" rel="noopener noreferrer" target="_blank">official Steam store page</a>, Witchbrook requires <strong>Windows 10+ (64-bit)</strong>, a quad-core CPU, <strong>8 GB RAM</strong>, a DirectX 11 GPU with at least <strong>4 GB VRAM</strong>, and <strong>2 GB free storage</strong>. Native Mac and Linux ports are not planned, though the developers note the game runs well through Proton on Steam Deck.</p>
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
        f"<td>{esc(a['key_spots'])}</td>"
        f"<td>{esc(a['activities'])}</td>"
        "</tr>"
        for a in DATA["mossport_areas"]
    )
    faqs = [
        {
            "q": "Where can I view the official Witchbrook interactive map?",
            "a": "Chucklefish hosts an illustrated clickable preview of Mossport at witchbrook.com/map-of-mossport/, showing playable areas from Witchbrook College in the north down to Mossport Harbour in the south.",
        },
        {
            "q": "Are all illustrated areas on the Map of Mossport playable?",
            "a": "Yes. Chucklefish confirmed that all colored illustrated districts on the official Mossport map are playable locations, though certain outer areas unlock as your academic rank rises.",
        },
        {
            "q": "How do you fast-travel or move across Mossport?",
            "a": "You can explore on foot, ride the local town bus network, zip through streets on a moped, and fly on a broomstick once you earn your broom license.",
        },
    ]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Mossport Map</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill">Pre-Launch Info</span>
  <span>Heartopia.Life · Updated {esc(DATA['updated'])} · Subject to Jan 28, 2027 launch build</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p><strong>Mossport runs north to south from Witchbrook College to the Harbour</strong>, and every colored district on the <a href="https://www.witchbrook.com/map-of-mossport/" rel="noopener noreferrer" target="_blank">Official Map of Mossport</a> is playable.</p>
</div>

<figure class="wb-figure">
  <img src="/assets/witchbrook/shadhollow-trails.webp" width="1280" height="720" alt="Wooden bridge over a stream with autumn foliage, waterfall, and a Mossport trail map sign in Shadhollow Forest" loading="eager">
  <figcaption>Shadhollow Forest bridge and roadside Mossport trail map board (official Steam preview).</figcaption>
</figure>

<nav class="toc" aria-label="On this page">
  <a href="#districts">All Confirmed Districts</a>
  <a href="#college-rooms">Witchbrook College Rooms</a>
  <a href="#travel-modes">Broomstick, Moped &amp; Bus Travel</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="districts">
  <h2>Mossport Districts: North to South Directory</h2>
  <p>Mossport blends a lively coastal town with forested outskirts and seaside beaches. While exact shop opening hours and collectible coordinates arrive at launch, all nine major regions below are confirmed across the official map and developer updates.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>District</th><th>Map Zone</th><th>Confirmed Landmarks</th><th>Key Activities</th></tr>
      </thead>
      <tbody>{area_rows}</tbody>
    </table>
  </div>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/coastal-cove.webp" width="1280" height="720" alt="A witch casting magic along a spiral sandy coastal cove surrounded by rocky cliffs near Parasol Sands" loading="lazy">
    <figcaption>Exploring a tidal cove along Mossport's southern coastline.</figcaption>
  </figure>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot"></div>

<section id="college-rooms">
  <h2>Inside Witchbrook College Campus</h2>
  <p>Sitting at the northern crest of Mossport, <strong>Witchbrook College</strong> houses both day and night courses plus campus hangouts for <a href="/witchbrook/characters-romance/">covenmates</a>:</p>
  <ul>
    <li><strong>Lecture Theatre:</strong> Main tiered hall where solo and <a href="/witchbrook/co-op-multiplayer/">co-op</a> students attend core college lessons.</li>
    <li><strong>Alchemy Laboratory:</strong> Practical workstations for teas, salves, and potion demonstrations.</li>
    <li><strong>Astronomy Tower / Observatory:</strong> Hosts daytime Tarot &amp; Divination classes and nighttime Astrology star reading.</li>
    <li><strong>Arcane Arts Classroom &amp; Ritual Space:</strong> Advanced magic and ritual studies unlocked after Semester 1 and 2 exams.</li>
    <li><strong>North Hallway &amp; Study Lounge:</strong> Stained-glass corridors and cozy library seating where studying consumes less spirit.</li>
  </ul>
</section>

<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

<section id="travel-modes">
  <h2>Getting Around Mossport: Travel Methods</h2>
  <p>Because Mossport spans campus hills, downtown streets, forests, and beaches, unlocking faster transit cuts commute time between classes and errands.</p>
  <div class="wb-table-wrap">
    <table>
      <thead>
        <tr><th>Travel Mode</th><th>Availability</th><th>Best Use</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>On Foot</strong></td><td>Day 1</td><td>Indoor campus navigation, foraging Shadhollow Forest paths, and window-shopping on High Street.</td></tr>
        <tr><td><strong>Town Bus</strong></td><td>Early game</td><td>Direct loops linking main town stops without draining personal resources.</td></tr>
        <tr><td><strong>Moped</strong></td><td>Early to mid game</td><td>Fast street travel for witch business deliveries across Mossport roads.</td></tr>
        <tr><td><strong>Broomstick</strong></td><td>Requires broom license</td><td>High-speed flight across town and friendly broom races in online co-op.</td></tr>
      </tbody>
    </table>
  </div>
  <figure class="wb-figure">
    <img src="/assets/witchbrook/college-bridge.webp" width="1280" height="720" alt="Witch riding a broomstick across the arched stone bridge leading to Witchbrook College gates" loading="lazy">
    <figcaption>Broomstick flight across the Witchbrook College entrance bridge once your license is earned.</figcaption>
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
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>About</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Unofficial Fan Section</span>
  <span>Heartopia.Life · Updated {esc(DATA['updated'])}</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p>This Witchbrook section is an independent, unofficial guide hub published on Heartopia.Life. It is not affiliated with, endorsed by, or connected to Chucklefish or Robotality.</p>
</div>
<section>
  <h2>Editorial Scope and Verification</h2>
  <p>Before Witchbrook releases on January 28, 2027, every fact published in this section—release dates, platform availability, pricing, PC minimum specifications, revealed covenmate profiles, Mossport districts, and online co-op rules—comes directly from official Chucklefish announcements, developer blogs, the Steam store listing (AppID 1846700), and verified multi-source previews.</p>
  <p>We separate confirmed pre-launch facts from post-launch details. Gift tables, heart thresholds, exact shop schedules, and semester exam solutions will only be published after the live launch build is verified.</p>
</section>
<section>
  <h2>Current Coverage</h2>
  <ul>
    <li><a href="/witchbrook/">Witchbrook Guide &amp; Wiki Hub</a> — launch schedule, pricing, classes, and Stardew Valley comparison.</li>
    <li><a href="/witchbrook/characters-romance/">Characters &amp; Romance Database</a> — searchable roster of all 11 covenmate slots and card-based dating rules.</li>
    <li><a href="/witchbrook/co-op-multiplayer/">Co-Op &amp; Crossplay Guide</a> — 1–4 player online co-op, no local split-screen confirmation, and Switch 1/Switch 2 crossplay.</li>
    <li><a href="/witchbrook/mossport-map/">Mossport Map &amp; Travel Guide</a> — north-to-south district breakdown and travel unlocks.</li>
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
        schemas=[breadcrumb_schema(page)],
        include_ads=False,
    )


def build_contact(page: dict) -> str:
    email = DATA["contact_email"]
    main_html = f"""
<nav class="wb-breadcrumb" aria-label="Breadcrumb">
  <a href="/witchbrook/">Witchbrook</a><span class="sep">&rsaquo;</span>
  <span>Contact</span>
</nav>
<p class="wb-meta-line">
  <span class="wb-pill wb-pill-emerald">Editorial Contact</span>
  <span>Heartopia.Life · Updated {esc(DATA['updated'])}</span>
</p>
<h1>{esc(page['h1'])}</h1>
<div class="wb-answer-box">
  <p>Email <a href="mailto:{esc(email)}"><strong>{esc(email)}</strong></a> for Witchbrook guide corrections, newly revealed covenmate details, broken links, or layout issues on Heartopia.Life.</p>
</div>
<section>
  <h2>What You Can Report</h2>
  <ul>
    <li><strong>Factual updates:</strong> Release-date changes, new regional pricing, Steam Deck verification updates, or newly announced covenmates.</li>
    <li><strong>Post-launch guide requests:</strong> Specific quests, exam puzzles, gift preferences, or co-op bugs you want documented after January 28, 2027.</li>
    <li><strong>Website bugs:</strong> Broken tables, mobile display problems, or search filter issues anywhere under <code>/witchbrook/</code>.</li>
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
        schemas=[breadcrumb_schema(page)],
        include_ads=False,
    )


def update_root_more_games() -> None:
    card = (
        '<!-- WITCHBROOK CARD -->'
        '<a href="/witchbrook/" class="flex items-center gap-4 rounded-xl bg-white p-4 mt-4" style="max-width:560px">'
        '<img src="/assets/witchbrook/thumb-characters.webp" alt="Witchbrook apartment above Calico in Mossport" width="120" height="68" loading="lazy" style="width:120px;height:68px;object-fit:cover;border-radius:8px">'
        '<span><strong>Witchbrook</strong><br>Jan 28, 2027 launch, 11 romance options, online co-op &amp; Mossport map</span>'
        '</a>'
        '<!-- END WITCHBROOK CARD -->'
    )
    path = ROOT / "index.html"
    raw = path.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    text = re.sub(r"<!-- WITCHBROOK CARD -->.*?<!-- END WITCHBROOK CARD -->", "", text, flags=re.S)
    assert 'id="more-games"' in text, "Missing #more-games section on root index.html"
    text = re.sub(
        r'(<section id="more-games"[\s\S]*?)(</section>)',
        lambda m: m.group(1) + card + m.group(2),
        text,
        count=1,
    )
    path.write_text(text.replace("\n", nl), encoding="utf-8", newline="")


def update_sitemap() -> None:
    path = ROOT / "sitemap.xml"
    raw = path.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    for p in DATA["pages"]:
        url = SITE + route_for(p["slug"])
        if f"<loc>{url}</loc>" not in text:
            priority = "0.8" if p["slug"] == "" else ("0.5" if p.get("plain") else "0.7")
            entry = (
                "    <url>\n"
                f"        <loc>{url}</loc>\n"
                f"        <lastmod>{p['updated']}</lastmod>\n"
                "        <changefreq>weekly</changefreq>\n"
                f"        <priority>{priority}</priority>\n"
                "    </url>\n"
            )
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
        out_html = builders[slug](page)
        target = ROOT / "witchbrook" / (f"{slug}/index.html" if slug else "index.html")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(out_html, encoding="utf-8", newline="\n")
    update_root_more_games()
    update_sitemap()
    print(f"Built {len(DATA['pages'])} Witchbrook pages and updated More games + sitemap.")


if __name__ == "__main__":
    main()
