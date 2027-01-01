"""Build the Jumping Bunny GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/jumping-bunny-pages.json"
PAGES_DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))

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
        '<figure class="jb-frame">'
        f"{img_tag(src, alt, loading=loading)}"
        f"<figcaption>{esc(caption)}</figcaption>"
        "</figure>"
    )


def render_faq(faqs: list[dict]) -> tuple[str, dict]:
    items_html = []
    ld_entities = []
    for item in faqs:
        q = item["q"]
        a = item["a"]
        items_html.append(
            '<details class="jb-faq-item">'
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
        '<section id="faq" class="jb-section">'
        "<h2>Frequently Asked Questions</h2>"
        f'<div class="jb-faq-list">{"".join(items_html)}</div>'
        "</section>"
    )
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": ld_entities,
    }
    return section_html, faq_ld


def render_breadcrumbs(page: dict) -> tuple[str, dict]:
    items = [
        {"name": "Jumping Bunny", "url": "/jumping-bunny/"},
    ]
    if page["slug"]:
        items.append({"name": page["h1"], "url": page["url"]})
    li_html = []
    ld_items = []
    for idx, item in enumerate(items, start=1):
        if idx < len(items):
            li_html.append(f'<li><a href="{esc(item["url"])}">{esc(item["name"])}</a></li><li aria-hidden="true">/</li>')
        else:
            li_html.append(f'<li aria-current="page">{esc(item["name"])}</li>')
        ld_items.append({
            "@type": "ListItem",
            "position": idx,
            "name": item["name"],
            "item": SITE + item["url"],
        })
    nav_html = f'<nav aria-label="Breadcrumb"><ol class="jb-breadcrumbs">{"".join(li_html)}</ol></nav>'
    bc_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": ld_items,
    }
    return nav_html, bc_ld


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in PAGES_DATA["nav"]:
        is_current = item["slug"] == current_slug
        # Highlight Worlds nav item when on snowy-summit or crystal-caves
        if item["slug"] == "hoppy-hills" and current_slug in {"hoppy-hills", "snowy-summit", "crystal-caves"}:
            is_current = True
        curr_attr = ' aria-current="page"' if is_current else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{curr_attr}>{esc(item["label"])}</a>')
    brand_icon = img_tag("/assets/jumping-bunny/promo/icon-bunny.webp", "", loading="eager", cls="jb-brand-icon")
    return f"""<header class="jb-header">
  <div class="jb-header-inner">
    <a class="jb-brand" href="/jumping-bunny/">
      {brand_icon}
      <span class="jb-brand-text">
        <span class="jb-brand-name">{esc(PAGES_DATA["brand_title"])}</span>
        <span class="jb-brand-sub">{esc(PAGES_DATA["subtitle"])}</span>
      </span>
    </a>
    <button type="button" id="jb-menu-btn" class="jb-menu-btn" aria-expanded="false" aria-controls="jb-nav">Menu</button>
    <nav id="jb-nav" class="jb-nav" aria-label="Jumping Bunny navigation">
      {"".join(nav_links)}
    </nav>
  </div>
</header>"""


def render_footer() -> str:
    ft = PAGES_DATA["footer"]
    cols_html = []
    for col in ft["columns"]:
        links = "".join(f'<li><a href="{esc(l["href"])}">{esc(l["label"])}</a></li>' for l in col["links"])
        cols_html.append(f'<div class="footer-col"><h2>{esc(col["title"])}</h2><ul>{links}</ul></div>')

    updates_links = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["title"])} ({esc(u["date"])})</a></li>'
        for u in PAGES_DATA["latest_updates"]
    )
    official_links = "".join(
        f'<li><a href="{esc(o["href"])}" target="_blank" rel="noopener noreferrer">{esc(o["label"])}</a></li>'
        for o in ft["official"]
    )
    info_links = "".join(
        f'<li><a href="{esc(i["href"])}">{esc(i["label"])}</a></li>'
        for i in ft["info"]
    )
    return f"""<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-grid">
      <div class="footer-brand">
        <p class="footer-brand-title">{esc(PAGES_DATA["brand_title"])} Guide</p>
        <p>{esc(ft["tagline"])}</p>
        <p class="footer-disclaimer">{esc(ft["disclaimer"])}</p>
      </div>
      {"".join(cols_html)}
      <div class="footer-col">
        <h2>Recent Updates &amp; Official</h2>
        <ul>
          {updates_links}
          {official_links}
        </ul>
        <p class="footer-version">{esc(PAGES_DATA["version_label"])} · Updated {esc(PAGES_DATA["updated"])}</p>
      </div>
    </div>
    <div class="footer-bottom">
      <ul class="footer-info">{info_links}</ul>
      <p class="footer-copy">Part of Heartopia.Life · Unofficial {esc(PAGES_DATA["game"])} Wiki</p>
    </div>
  </div>
</footer>"""


def render_related(slugs: list[str]) -> str:
    by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    cards = []
    for s in slugs:
        p = by_slug[s]
        cards.append(
            f'<a class="jb-related-card" href="{esc(p["url"])}">'
            f'<span class="jb-related-title">{esc(p["h1"])}</span>'
            f'<span class="jb-related-desc">{esc(p["description"])}</span>'
            "</a>"
        )
    return (
        '<section id="related-guides" class="jb-section">'
        "<h2>Related Jumping Bunny Guides</h2>"
        f'<div class="jb-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_action_strip(items: list[tuple[str, str, bool]]) -> str:
    chips = []
    for label, href, is_primary in items:
        cls = "jb-action-chip jb-action-chip--primary" if is_primary else "jb-action-chip"
        chips.append(f'<a class="{cls}" href="{esc(href)}">{esc(label)}</a>')
    return f'<nav class="jb-action-strip" aria-label="Next steps">{"".join(chips)}</nav>'


def wrap_page(page: dict, main_html: str, *, json_lds: list[dict] | None = None, is_hub: bool = False) -> str:
    theme_v = asset_ver("assets/jumping-bunny/theme.css")
    app_v = asset_ver("assets/jumping-bunny/app.js")
    hub_css = ""
    if is_hub:
        hub_v = asset_ver("assets/jumping-bunny/hub.css")
        hub_css = f'\n  <link rel="stylesheet" href="/assets/jumping-bunny/hub.css?v={hub_v}">'

    is_plain = bool(page.get("plain"))
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_end_ads = "" if is_plain else f"\n{AD_UNITS}"
    body_cls = "jumping-bunny-theme jumping-bunny-hub" if is_hub else "jumping-bunny-theme jumping-bunny-guide"
    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    ld_blocks = []
    for ld in (json_lds or []):
        ld_blocks.append(f'  <script type="application/ld+json">{json_ld_dump(ld)}</script>')
    ld_html = ("\n" + "\n".join(ld_blocks)) if ld_blocks else ""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(page["title"])}</title>
  <meta name="description" content="{esc(page["description"])}">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="article">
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
  <link rel="icon" type="image/x-icon" href="/favicon.ico">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
  <link rel="stylesheet" href="/assets/jumping-bunny/theme.css?v={theme_v}">{hub_css}
{head_scripts}{ld_html}
</head>
<body class="{body_cls}" data-format="{esc(page["data_format"])}">
  <a class="jb-skip" href="#main-content">Skip to content</a>
{render_header(page["slug"])}
{main_html}
{render_footer()}
  <script defer src="/assets/jumping-bunny/app.js?v={app_v}"></script>{body_end_ads}
</body>
</html>
"""
    return html.replace("\r\n", "\n")


def build_hub(page: dict) -> str:
    s = PAGES_DATA["stats_snapshot"]
    featured_cards = [c for c in PAGES_DATA["hub_cards"] if c.get("featured")]
    regular_cards = [c for c in PAGES_DATA["hub_cards"] if not c.get("featured")]

    def render_card(c: dict, featured: bool) -> str:
        cls = "jb-hub-card jb-hub-card--featured" if featured else "jb-hub-card"
        icon_html = img_tag(c["icon"], "", loading="eager" if featured else "lazy", cls="jb-hub-card-icon")
        return (
            f'<a id="{esc(c["id"])}" class="{cls}" href="{esc(c["href"])}">'
            f"{icon_html}"
            '<span class="jb-hub-card-body">'
            f'<span class="jb-hub-card-badge">{esc(c["badge"])}</span>'
            f'<span class="jb-hub-card-title">{esc(c["title"])}</span>'
            f'<span class="jb-hub-card-desc">{esc(c["desc"])}</span>'
            "</span></a>"
        )

    featured_html = "".join(render_card(c, True) for c in featured_cards)
    regular_html = "".join(render_card(c, False) for c in regular_cards)

    updates_html = "".join(
        '<article class="jb-update-card">'
        f'<span class="jb-update-date">{esc(u["date"])}</span>'
        f'<h3><a href="{esc(u["href"])}">{esc(u["title"])}</a></h3>'
        f'<p>{esc(u["summary"])}</p>'
        "</article>"
        for u in PAGES_DATA["latest_updates"]
    )

    worlds_html = "".join(
        f'<a class="jb-world-tile" href="{esc(w["url"])}">'
        f'{img_tag(w["frame"], w["frame_alt"], loading="lazy")}'
        '<span class="jb-world-tile-body">'
        f'<span class="jb-world-tile-title">World {w["world_num"]}: {esc(w["name"])}</span>'
        f'<span class="jb-world-tile-meta">{esc(w["champion_rate"])} · {esc(w["released"])}</span>'
        f'<span class="jb-world-tile-desc">{esc(w["focus"])}</span>'
        "</span></a>"
        for w in PAGES_DATA["worlds"]
    )

    hero_img = img_tag(
        "/assets/jumping-bunny/promo/hero-winter-slide.webp",
        "Pink and yellow bunnies sliding down a snowy ice slope toward metal spikes in Jumping Bunny on Roblox",
        loading="eager",
    )

    faq_html, faq_ld = render_faq(page["faqs"])
    web_ld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": page["title"],
        "url": SITE + page["url"],
        "description": page["description"],
        "dateModified": PAGES_DATA["updated"],
    }

    main_html = f"""<main id="main-content">
  <section class="jb-hero-band">
    <div class="jb-hero-inner">
      <div class="jb-hero-copy">
        <div class="jb-status-pill">
          <span class="jb-status-tag">Unofficial Wiki</span>
          <span>Roblox · {esc(PAGES_DATA["price"])} · {esc(PAGES_DATA["version_label"])}</span>
          <span class="jb-status-date">Updated {esc(PAGES_DATA["updated"])}</span>
        </div>
        <h1>{esc(page["h1"])}</h1>
        <p class="jb-hero-lead">Roll for momentum, time edge jumps, and stick mid-air landings across all 4 Story islands and 6 Party Mode games in SLSX&rsquo;s physics platformer. Use our verified PC controls HUD, world clear-rate routes, and zero-storage 15-badge tracker.</p>
        <div class="jb-hero-ctas">
          <a class="jb-btn jb-btn--primary" href="/jumping-bunny/badges-and-tracker/">Open 15-Badge Tracker</a>
          <a class="jb-btn jb-btn--blue" href="/jumping-bunny/controls-and-beginner-guide/">PC Controls &amp; Starter Route</a>
          <a class="jb-btn" href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Play on Roblox</a>
        </div>
        <div class="jb-kpi-strip">
          <div class="jb-kpi"><strong>{esc(s["playing"])}</strong><span>Playing ({esc(s["captured_utc"])})</span></div>
          <div class="jb-kpi"><strong>{esc(s["worlds_count"])} Worlds</strong><span>Hoppy to Tropic</span></div>
          <div class="jb-kpi"><strong>{esc(s["party_modes_count"])} Modes</strong><span>5 Arcade + DM</span></div>
          <div class="jb-kpi"><strong>{esc(s["active_codes"])} Codes</strong><span>Free Winter Gift</span></div>
        </div>
      </div>
      <div class="jb-hero-media">
        <div class="jb-hero-art-card">
          {hero_img}
          <div class="jb-funnel-preview">
            <div class="jb-funnel-head">
              <span class="jb-funnel-title">Official Past-Day Badge Win Rates (Jan 2)</span>
              <a class="jb-funnel-link" href="/jumping-bunny/badges-and-tracker/?cat=champions#badge-database">Filter Champions &rarr;</a>
            </div>
            <div class="jb-funnel-rows">
              <div class="jb-funnel-step"><strong>50.2%</strong><span>1-1 Clear</span></div>
              <div class="jb-funnel-step"><strong>11.8%</strong><span>World 1 Champ</span></div>
              <div class="jb-funnel-step"><strong>1.7%</strong><span>World 2 Champ</span></div>
              <div class="jb-funnel-step"><strong>0.2%</strong><span>World 3 Champ</span></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <div class="jb-hub-main">
    <section id="quick-guides" data-hub-entries>
      <div class="jb-hub-section-head">
        <h2>Core Guides &amp; Interactive Tools</h2>
        <p>8 verified entry points covering every live world, minigame, badge, and free unlock</p>
      </div>
      <div class="jb-featured-row">
        {featured_html}
      </div>
      <div class="jb-entries-grid">
        {regular_html}
      </div>
    </section>

    <div id="heartopia_in_content" class="jb-ad-slot"></div>

    <section id="worlds-overview" class="jb-section">
      <h2>All 4 Story Islands at a Glance</h2>
      <p>Jumping Bunny&rsquo;s title tag <code>[1-4]</code> tracks four distinct Story islands released between December 9 and December 19, 2026. Pick your current island below for obstacle breakdowns and official badge drop-off data.</p>
      <div class="jb-worlds-grid">
        {worlds_html}
      </div>
    </section>

    <section id="latest-updates" class="jb-section">
      <h2>Latest Verified Updates &amp; Patch Notes</h2>
      <div class="jb-updates-grid">
        {updates_html}
      </div>
    </section>

    <div id="heartopia_in_content_2" class="jb-ad-slot"></div>

    <section id="game-facts" class="jb-section">
      <h2>Jumping Bunny Quick Facts &amp; Official Links</h2>
      <div class="jb-table-wrap">
        <table class="jb-table">
          <thead>
            <tr><th>Field</th><th>Live Value</th></tr>
          </thead>
          <tbody>
            <tr><td class="col-nowrap"><strong>Developer / Group</strong></td><td><a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">{esc(PAGES_DATA["developer"])}</a> ({esc(s["group_members"])} members)</td></tr>
            <tr><td class="col-nowrap"><strong>Platforms &amp; Server Size</strong></td><td>{esc(PAGES_DATA["platform"])} · Up to {s["max_players"]} players per server ({s["party_max_players"]} in Party Mode)</td></tr>
            <tr><td class="col-nowrap"><strong>Activity Snapshot ({esc(s["captured_utc"])})</strong></td><td>{esc(s["playing"])} concurrent · {esc(s["visits"])} visits · {esc(s["favorites"])} favorites · {esc(s["likes_pct"])} positive rating</td></tr>
            <tr><td class="col-nowrap"><strong>Promo Codes &amp; Freebies</strong></td><td>0 active text codes; free Santa Hat + Frozen Carrot unlocked via <a href="/jumping-bunny/codes-and-free-rewards/#winter-gift">Winter Gift (5 levels + SLSX group)</a></td></tr>
          </tbody>
        </table>
      </div>
    </section>

    {faq_html}
  </div>
</main>"""

    return wrap_page(page, main_html, json_lds=[web_ld, faq_ld], is_hub=True)


def build_controls(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    pc_rows = "".join(
        f'<tr><td class="col-nowrap"><code>{esc(c["key"])}</code></td>'
        f'<td class="col-nowrap"><strong>{esc(c["action"])}</strong></td>'
        f'<td>{esc(c["note"])}</td></tr>'
        for c in PAGES_DATA["controls_pc"]
    )
    plat_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(p["platform"])}</strong></td>'
        f'<td>{esc(p["movement"])}</td><td>{esc(p["jump"])}</td><td>{esc(p["grab"])}</td><td>{esc(p["extra"])}</td></tr>'
        for p in PAGES_DATA["controls_platforms"]
    )

    action_strip = render_action_strip([
        ("Track 15 Badges", "/jumping-bunny/badges-and-tracker/", True),
        ("World 1: Hoppy Hills", "/jumping-bunny/hoppy-hills/", False),
        ("Free Winter Gift", "/jumping-bunny/codes-and-free-rewards/#winter-gift", False),
        ("Party Mode 5 Games", "/jumping-bunny/party-mode-and-minigames/", False),
    ])

    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · {esc(PAGES_DATA["version_label"])}</p>
</div>

<div class="jb-answer-box answer-box">
  <span class="jb-answer-label">First 15 Minutes — 6 Steps to Master Movement</span>
  <ol>
    <li><strong>Join the SLSX group &amp; like the game</strong> alongside clearing 5 Story levels to work toward the free <em>Winter Gift</em> (Santa Hat and Frozen Carrot Skin in Customize).</li>
    <li><strong>Roll before every wide gap</strong> with <code>A/D</code> (or Left/Right) rather than jumping from a standstill; momentum decides jump distance.</li>
    <li><strong>Leap off the platform lip</strong> with <code>W / Space / Up</code> for long pits, or jump a split-second earlier when landing on narrow ledges.</li>
    <li><strong>Rotate in mid-air</strong> using <code>A/D</code> so your bunny&rsquo;s white feet point straight down before touchdown; flat-back landings cause full-body tumbles.</li>
    <li><strong>Hold <code>E / S / Down / LMB</code> to Grab</strong> orange carrots marked with downward arrows and pull co-op teammates back from cliff edges.</li>
    <li><strong>Tap <code>R</code> to Respawn immediately</strong> after a hopeless tumble instead of wasting 10 seconds rolling down a pit.</li>
  </ol>
</div>

{action_strip}

<nav class="jb-toc" aria-label="On this page">
  <a href="#pc-keybinds">PC Controls HUD</a>
  <a href="#platform-controls">Controller &amp; Mobile</a>
  <a href="#physics-loop">Momentum &amp; Landing Rules</a>
  <a href="#coop-grabs">Co-Op Grab &amp; Carrot Tips</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="pc-keybinds" class="jb-section">
  <h2>Complete PC Controls HUD (Verified Live In-Game)</h2>
  <p>Jumping Bunny displays a collapsible bottom-left tips list inside Story levels. Below are all seven active PC bindings captured directly from live Hoppy Hills gameplay.</p>
  {figure_frame(
      "/assets/jumping-bunny/frames/controls-hud-hoppy.webp",
      "Jumping Bunny Hoppy Hills 1-1 live gameplay showing the bottom-left PC controls HUD, Winter Set 1/5 top banner, and three co-op prank buttons on the top right",
      "Live Hoppy Hills 1-1 HUD: full PC controls (bottom left), Winter Set 1/5 progress banner (top center), and co-op action buttons (top right).",
      loading="eager",
  )}
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>PC Keys</th><th>Action</th><th>How to Use It Effectively</th></tr>
      </thead>
      <tbody>{pc_rows}</tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content" class="jb-ad-slot"></div>

<section id="platform-controls" class="jb-section">
  <h2>Controller &amp; Mobile Control Comparison</h2>
  <p>SLSX lists Controller Support in official updates alongside 20-player servers and up to 8-player Party Mode lobbies. PC keybinds below are verified from the live HUD, while console/mobile prompts adapt to your active Roblox input device.</p>
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>Platform</th><th>Roll / Air Rotate</th><th>Jump</th><th>Grab</th><th>Extra Controls</th></tr>
      </thead>
      <tbody>{plat_rows}</tbody>
    </table>
  </div>
</section>

<section id="physics-loop" class="jb-section">
  <h2>Core Physics Loop: Rolling, Edge Leaps &amp; Tumble Recovery</h2>
  {figure_frame(
      "/assets/jumping-bunny/frames/hoppy-hills-gap-jump.webp",
      "Yellow and purple bunnies jumping across a Hoppy Hills pit while rotating their bodies mid-air to land feet-first",
      "Mid-air rotation across a Hoppy Hills gap: level your bunny's feet underneath you before touching down on the far ledge.",
  )}
  <div class="jb-grid-2">
    <div class="jb-mini-card">
      <h3>Edge Leap vs. Early Jump</h3>
      <p>Use an <strong>edge leap</strong> (jumping right off the grass lip at full roll speed) to clear wide pits in Hoppy Hills 1-5 through 1-10. Switch to an <strong>early jump</strong> when a spike cluster sits right after a narrow landing pad in <a href="/jumping-bunny/snowy-summit/">Snowy Summit</a>.</p>
    </div>
    <div class="jb-mini-card">
      <h3>Recovering From a Bad Tumble</h3>
      <p>When your head or back hits the ground first, stop mashing jump blindly. Roll gently in one direction to rock onto your feet, tap Jump once upright, or press <code>R</code> if you are sliding uncontrollably toward spikes.</p>
    </div>
  </div>
</section>

<div id="heartopia_in_content_2" class="jb-ad-slot"></div>

<section id="coop-grabs" class="jb-section">
  <h2>Co-Op Grab Mechanics, Carrots &amp; Prank Buttons</h2>
  {figure_frame(
      "/assets/jumping-bunny/frames/coop-carrot-grab.webp",
      "Four bunnies in pink, yellow, and purple suits grabbing each other and an orange carrot marked by a downward arrow in Hoppy Hills",
      "Co-op carrot grab in Hoppy Hills: hold E, S, Down, or Left Mouse Button to latch onto carrots or anchor teammates.",
  )}
  <ul>
    <li><strong>Orange Arrow Carrots:</strong> Each level hides or elevates a bonus carrot marked with an orange indicator arrow. Grab it with <code>E / S / Down / LMB</code> and carry it toward the finish to boost your stage medal record.</li>
    <li><strong>Cliff Rescues:</strong> In co-op runs, one bunny can anchor on flat grass while holding Grab to catch a falling teammate and swing them back up.</li>
    <li><strong>Co-Op Prank Buttons (Top Right):</strong> Live servers show three optional Robux prank triggers—<code>Boom a Friend</code>, <code>Shrink a Friend</code>, and <code>Nuke a Server</code>—plus a <code>Pull [Player]</code> rescue button (49 Robux) when spectating. You do not need any paid button to clear all four islands.</li>
  </ul>
  <p>Ready to launch? Jump straight into the <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">official Jumping Bunny Roblox experience</a> and start with <a href="/jumping-bunny/hoppy-hills/">World 1 Hoppy Hills (1-1 to 1-10)</a>.</p>
</section>

{faq_html}
{render_related(["hoppy-hills", "party-mode-and-minigames", "codes-and-free-rewards"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_hoppy_hills(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    story_badges = [b for b in PAGES_DATA["badges"] if b["category"] == "story"]
    champ_badge = next(b for b in PAGES_DATA["badges"] if b["slug"] == "hoppy-hills-champion")

    level_notes = {
        "hoppy-hills-1-1": "First momentum roll and basic carrot grab; clears 1/5 on the Winter Set banner.",
        "hoppy-hills-1-2": "Past-day win rate steps down by 10.9 percentage points vs. 1-1; build roll speed before jumping.",
        "hoppy-hills-1-3": "Uneven elevation landings where rotating feet-down prevents roll-offs.",
        "hoppy-hills-1-4": "Steeper rhythm jumps; keep moderate roll speed instead of over-spinning.",
        "hoppy-hills-1-5": "Past-day win rate sits 6.1 percentage points below 1-4; hits the 5-level Winter Set mark.",
        "hoppy-hills-1-6": "Longer sequential gaps that reward chaining two clean upright landings in a row.",
        "hoppy-hills-1-7": "Tighter platforms where jumping slightly earlier leaves safe braking distance.",
        "hoppy-hills-1-8": "Late-world precision gaps (-3.7 pp vs. 1-7); use R to reset fast on mistimed flips.",
        "hoppy-hills-1-9": "High-momentum finale prep; avoid grabbing teammates accidentally during mid-air arcs.",
        "hoppy-hills-1-10": "Final World 1 level (13.2% past-day win rate, 465,812 total awards); finishes World 1 for Champion.",
    }

    rows_html = []
    prev_rate = None
    for b in story_badges:
        delta = "Baseline" if prev_rate is None else f"{b['rate'] - prev_rate:+.1f} pp"
        prev_rate = b["rate"]
        icon = img_tag(b["icon"], "", loading="lazy", cls="jb-item-icon")
        rows_html.append(
            f'<tr>'
            f'<td class="col-nowrap"><span class="jb-icon-cell">{icon}<strong>{esc(b["name"])}</strong></span></td>'
            f'<td class="col-nowrap">{b["awarded"]:,}</td>'
            f'<td class="col-nowrap"><strong>{b["rate"]:.1f}%</strong></td>'
            f'<td class="col-nowrap">{esc(delta)}</td>'
            f'<td>{esc(level_notes[b["slug"]])}</td>'
            f'</tr>'
        )
    champ_icon = img_tag(champ_badge["icon"], "", loading="lazy", cls="jb-item-icon")
    rows_html.append(
        f'<tr class="is-checked">'
        f'<td class="col-nowrap"><span class="jb-icon-cell">{champ_icon}<strong>{esc(champ_badge["name"])}</strong></span></td>'
        f'<td class="col-nowrap">{champ_badge["awarded"]:,}</td>'
        f'<td class="col-nowrap"><strong>{champ_badge["rate"]:.1f}%</strong></td>'
        f'<td class="col-nowrap">World 1 Clear</td>'
        f'<td>Awarded automatically once all 10 Hoppy Hills Story levels (1-1 through 1-10) are finished.</td>'
        f'</tr>'
    )

    action_strip = render_action_strip([
        ("Check Off 1-1 to 1-10", "/jumping-bunny/badges-and-tracker/?cat=story#badge-database", True),
        ("Next: World 2 Snowy Summit", "/jumping-bunny/snowy-summit/", False),
        ("PC Controls HUD", "/jumping-bunny/controls-and-beginner-guide/", False),
        ("Claim Free Winter Gift", "/jumping-bunny/codes-and-free-rewards/#winter-gift", False),
    ])

    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · World 1 Single-Entity Guide</p>
</div>

<div class="jb-answer-box answer-box">
  <span class="jb-answer-label">World 1 Quick Route</span>
  <p><strong>Hoppy Hills</strong> spans 10 Story levels (<code>1-1</code> to <code>1-10</code>): official Roblox past-day win rates step from <strong>50.2%</strong> on <code>1-1</code> to <strong>11.8%</strong> Champion (417,277 total awards). Clear <code>1-1</code> to <code>1-5</code> first for the Winter Set banner.</p>
</div>

{figure_frame(
    "/assets/jumping-bunny/frames/hoppy-hills-gap-jump.webp",
    "Yellow and purple bunnies timing a rolling jump across a grass cliff gap in World 1 Hoppy Hills",
    "Roll into the grass edge for speed, jump at the lip, and rotate feet-down.",
    loading="eager",
)}

<section id="level-funnel" class="jb-section">
  <h2>All 10 Hoppy Hills Levels &amp; Official Badge Metrics (Jan 2 Snapshot)</h2>
  {action_strip}
  <nav class="jb-toc" aria-label="On this page">
    <a href="#level-funnel">1-1 to 1-10 Badge Metrics</a>
    <a href="#three-chokepoints">3 Key Practice Segments</a>
    <a href="#carrot-and-skip">Carrots, Skips &amp; Winter Set</a>
    <a href="#faq">FAQ</a>
  </nav>
  <p>Each World 1 level has its own official Roblox badge. Note Roblox&rsquo;s official metric definitions: <strong>All-Time Awarded</strong> is the cumulative badge count, while <strong>Daily Win Rate</strong> reflects past-day player awards (not a single-cohort conversion funnel). Track your unlocks in our <a href="/jumping-bunny/badges-and-tracker/?cat=story#badge-database">15-badge checklist</a>.</p>
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>Badge / Level</th><th>All-Time Awarded</th><th>Daily Win Rate</th><th>Rate Step (pp)</th><th>Key Focus</th></tr>
      </thead>
      <tbody>{"".join(rows_html)}</tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content" class="jb-ad-slot"></div>

<section id="three-chokepoints" class="jb-section">
  <h2>3 Key Hoppy Hills Segments Where Movement Habits Matter Most</h2>
  <div class="jb-grid-3">
    <div class="jb-mini-card">
      <h3>1. Levels 1-1 to 1-2 (-10.9 pp daily rate)</h3>
      <p>Jumping from a standstill falls short of early wider pits. Hold <code>D / Right</code> briefly to build roll speed before jumping off the grass edge.</p>
    </div>
    <div class="jb-mini-card">
      <h3>2. Levels 1-4 to 1-5 (-6.1 pp daily rate)</h3>
      <p>Over-rotating lands bunnies on their ears and bounces them backward. Use small mid-air taps on <code>A/D</code> to square your feet before touchdown.</p>
    </div>
    <div class="jb-mini-card">
      <h3>3. Levels 1-7 to 1-10 (-9.4 pp span)</h3>
      <p>Consecutive jumps punish rushed recoveries. Pause briefly after landing to stabilize, or team up in co-op so one bunny anchors while grabbing a partner across.</p>
    </div>
  </div>
</section>

<div id="heartopia_in_content_2" class="jb-ad-slot"></div>

<section id="carrot-and-skip" class="jb-section">
  <h2>Bonus Carrots, Winter Set 5/5 &amp; Skip Level Rules</h2>
  {figure_frame(
      "/assets/jumping-bunny/frames/coop-carrot-grab.webp",
      "Co-op bunnies chaining grabs on an orange arrow-marked carrot in Hoppy Hills",
      "Use Grab (E / S / Down / LMB) to secure bonus carrots or stabilize co-op partners across ledges.",
  )}
  <ul>
    <li><strong>Finish 5 Levels + Join SLSX + Like for Winter Gift:</strong> Live Hoppy Hills gameplay displays the <code>Winter Set X/5</code> banner (clear 5 levels + join SLSX), while the Dec 13 update also lists liking the game and claiming in Customize for the free <a href="/jumping-bunny/codes-and-free-rewards/#winter-gift">Santa Hat and Frozen Carrot Skin</a>.</li>
    <li><strong>Skip Level Economics:</strong> Clicking <code>Skip...</code> on a hard late Hoppy Hills level offers an instant skip for <strong>29 Robux</strong> (granting Coin, Carrot, and 2 medals), or you can use one of the 3 skips bundled inside the Storm DJ Starter Pack. Save skips for World 2 or World 3 where clear rates plunge below 2%.</li>
    <li><strong>Next Destination:</strong> Once Hoppy Hills Champion unlocks, head directly into <a href="/jumping-bunny/snowy-summit/">World 2: Snowy Summit Island</a> or launch <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Jumping Bunny on Roblox</a>.</li>
  </ul>
</section>

{faq_html}
{render_related(["snowy-summit", "controls-and-beginner-guide", "badges-and-tracker"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_snowy_summit(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    snowy_badge = next(b for b in PAGES_DATA["badges"] if b["slug"] == "snowy-summit-champion")
    snowy_icon = img_tag(snowy_badge["icon"], "", loading="lazy", cls="jb-item-icon")

    action_strip = render_action_strip([
        ("Check Snowy Champion", "/jumping-bunny/badges-and-tracker/?cat=champions#badge-snowy-summit-champion", True),
        ("Next: World 3 Crystal Caves", "/jumping-bunny/crystal-caves/", False),
        ("Back: World 1 Hoppy Hills", "/jumping-bunny/hoppy-hills/", False),
        ("PC Controls & Rotation", "/jumping-bunny/controls-and-beginner-guide/", False),
    ])

    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · World 2 Single-Entity Guide</p>
</div>

<div class="jb-answer-box answer-box">
  <span class="jb-answer-label">World 2 Quick Route</span>
  <p><strong>Snowy Summit Island</strong> posts a <strong>1.7% past-day win rate</strong> (53,427 total awards as of Jan 2). Follow wooden <strong>red arrow signs</strong> past pine trees and use shorter roll-ups before silver spike clusters.</p>
</div>

{figure_frame(
    "/assets/jumping-bunny/frames/world-snowy-summit.webp",
    "Official Snowy Summit Island in-game screenshot showing a 00:05:85 timer, yellow and pink bunnies flipping over silver spikes beside a snowy pine tree and a red arrow signpost",
    "Clear silver spikes early and read wooden red arrow signs next to pine trees.",
    loading="eager",
)}

<section id="badge-stats" class="jb-section">
  <h2>Snowy Summit Official Milestone Snapshot</h2>
  {action_strip}
  <nav class="jb-toc" aria-label="On this page">
    <a href="#badge-stats">World 2 Difficulty Stats</a>
    <a href="#hazard-breakdown">Spikes, Pine Trees &amp; Red Arrows</a>
    <a href="#landing-drills">4 Champion Clearing Drills</a>
    <a href="#faq">FAQ</a>
  </nav>
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>Official Badge</th><th>World</th><th>All-Time Awarded</th><th>Daily Win Rate (Jan 2)</th><th>Event Date</th></tr>
      </thead>
      <tbody>
        <tr>
          <td class="col-nowrap"><span class="jb-icon-cell">{snowy_icon}<strong>{esc(snowy_badge["name"])}</strong></span></td>
          <td class="col-nowrap">World 2</td>
          <td class="col-nowrap">{snowy_badge["awarded"]:,}</td>
          <td class="col-nowrap"><strong>{snowy_badge["rate"]:.1f}%</strong></td>
          <td class="col-nowrap">2026-12-10</td>
        </tr>
      </tbody>
    </table>
  </div>
  <p>Unlike Hoppy Hills, Snowy Summit awards a single Champion badge for completing the full winter island rather than per-level badges, so consistency across consecutive spike sections is what separates clears from restarts.</p>
</section>

<div id="heartopia_in_content" class="jb-ad-slot"></div>

<section id="hazard-breakdown" class="jb-section">
  <h2>Core World 2 Hazards &amp; Visual Landmarks</h2>
  <div class="jb-grid-3">
    <div class="jb-mini-card">
      <h3>Silver Spike Clusters</h3>
      <p>Spikes sit directly in the middle of snow platforms rather than only at pit edges. Jump slightly earlier with a steeper arc so you clear the full spike base instead of clipping the last point with your feet.</p>
    </div>
    <div class="jb-mini-card">
      <h3>Wooden Red Arrow Signs</h3>
      <p>SLSX placed high-contrast red arrows beside frosty pine trees to mark the intended drop and jump line. Never blindly leap over a tall pine until you verify which side the red arrow points toward.</p>
    </div>
    <div class="jb-mini-card">
      <h3>Speedrun Timer &amp; Momentum</h3>
      <p>The top-right timer (<code>00:05:85</code> in the official preview) encourages fast retries, but first-time Champion runs succeed faster when you brake slightly after landing instead of carrying uncontrolled roll speed into the next trap.</p>
    </div>
  </div>
</section>

<div id="heartopia_in_content_2" class="jb-ad-slot"></div>

<section id="landing-drills" class="jb-section">
  <h2>4 Practical Drills to Join the 1.7% Snowy Summit Champions</h2>
  {figure_frame(
      "/assets/jumping-bunny/frames/controls-hud-hoppy.webp",
      "Jumping Bunny PC controls overlay showing A/D Roll, W/Space/Up Jump, E/S/Down/LMB Grab, and R Respawn bindings",
      "Keep A/D air-rotation micro-taps and instant R respawns sharp before chaining long Snowy Summit spike runs.",
  )}
  <ol>
    <li><strong>Use two-beat rolls before spikes:</strong> Build just enough speed to clear the spike width. Max-speed rolls overshoot short winter ledges and send you head-first into the next gap.</li>
    <li><strong>Level your torso at peak jump height:</strong> Start rotating with <code>A/D</code> at the apex of your jump rather than waiting until you drop near the snow surface.</li>
    <li><strong>Reset cleanly with <code>R</code> on bad bounces:</strong> If a missed landing bounces you sideways near spikes, tap <code>R</code> immediately to save rhythm and avoid tilted recoveries.</li>
    <li><strong>Reserve Level Skips for your single worst stage:</strong> If you own the <a href="/jumping-bunny/codes-and-free-rewards/#game-passes">Storm DJ Starter Pack</a> (3 skips) or plan a 29-Robux skip, save it for the final Snowy Summit bottleneck or <a href="/jumping-bunny/crystal-caves/">World 3 Crystal Caves</a>.</li>
  </ol>
  <p>Jump back into the winter island on the <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">official Jumping Bunny Roblox page</a>, or study the 0.2% <a href="/jumping-bunny/crystal-caves/">Crystal Caves guide</a> next.</p>
</section>

{faq_html}
{render_related(["crystal-caves", "hoppy-hills", "badges-and-tracker"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_crystal_caves(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    crystal_badge = next(b for b in PAGES_DATA["badges"] if b["slug"] == "crystal-caves-champion")
    crystal_icon = img_tag(crystal_badge["icon"], "", loading="lazy", cls="jb-item-icon")

    action_strip = render_action_strip([
        ("Check 0.2% Champion Badge", "/jumping-bunny/badges-and-tracker/?cat=champions#badge-crystal-caves-champion", True),
        ("Jump to Island 4: Tropic Lagoon", "#tropic-lagoon", False),
        ("Back: World 2 Snowy Summit", "/jumping-bunny/snowy-summit/", False),
        ("Try Party Mode Break", "/jumping-bunny/party-mode-and-minigames/", False),
    ])

    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Worlds 3 &amp; 4 Single-Entity Guide</p>
</div>

<div class="jb-answer-box answer-box">
  <span class="jb-answer-label">Worlds 3 &amp; 4 Quick Route</span>
  <p><strong>Crystal Caves</strong> holds Jumping Bunny&rsquo;s rarest badge at a <strong>0.2% past-day win rate</strong> (4,357 total awards as of Jan 2). Keep jump arcs low under overhead minecart tracks, skip risky carrot detours on clear runs, then explore <strong>World 4: Tropic Lagoon</strong>.</p>
</div>

{figure_frame(
    "/assets/jumping-bunny/frames/world-crystal-caves.webp",
    "Official Crystal Caves Island in-game screenshot showing a 00:22:34 timer, dark hexagonal cavern walls, twisting overhead minecart tracks, glowing crystals, floor spikes, and a hidden carrot on a lower-right stone ledge",
    "Stay low under overhead minecart rails and clear floor spikes before chasing the bottom-right carrot.",
    loading="eager",
)}

<section id="crystal-stats" class="jb-section">
  <h2>Crystal Caves Official Rarity &amp; Island Comparison</h2>
  {action_strip}
  <nav class="jb-toc" aria-label="On this page">
    <a href="#crystal-stats">0.2% Badge Snapshot</a>
    <a href="#crystal-strategy">Minecart Tracks &amp; Hidden Carrots</a>
    <a href="#tropic-lagoon">World 4: Tropic Lagoon</a>
    <a href="#faq">FAQ</a>
  </nav>
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>Island</th><th>Event Date</th><th>Official Badge</th><th>All-Time Awarded</th><th>Daily Win Rate (Jan 2)</th></tr>
      </thead>
      <tbody>
        <tr>
          <td class="col-nowrap"><strong>World 3: Crystal Caves</strong></td>
          <td class="col-nowrap">2026-12-12</td>
          <td class="col-nowrap"><span class="jb-icon-cell">{crystal_icon}<strong>{esc(crystal_badge["name"])}</strong></span></td>
          <td class="col-nowrap">{crystal_badge["awarded"]:,}</td>
          <td class="col-nowrap"><strong>{crystal_badge["rate"]:.1f}% (Rarest)</strong></td>
        </tr>
        <tr>
          <td class="col-nowrap"><strong>World 4: Tropic Lagoon</strong></td>
          <td class="col-nowrap">2026-12-19</td>
          <td class="col-nowrap">No badge listed yet</td>
          <td class="col-nowrap">N/A</td>
          <td class="col-nowrap">Tracking updates</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content" class="jb-ad-slot"></div>

<section id="crystal-strategy" class="jb-section">
  <h2>Surviving Crystal Caves: Low Ceilings, Spikes &amp; Carrot Detours</h2>
  <div class="jb-grid-2">
    <div class="jb-mini-card">
      <h3>Respect Overhead Minecart Rails</h3>
      <p>Unlike open-sky jumps in Hoppy Hills and Snowy Summit, Crystal Caves funnels you under twisting overhead minecart tracks and jagged rock overhangs. High panic jumps slam your bunny into the underside of the track and drop you straight onto floor spikes.</p>
    </div>
    <div class="jb-mini-card">
      <h3>Split Clear Runs From Carrot Runs</h3>
      <p>Official cave footage shows bonus carrots sitting on isolated side stone ledges above spike pits. On your first Champion run, skip risky carrot detours completely—lock in the <strong>0.2% Crystal Caves Champion</strong> badge first, then come back for speedrun carrot grabs.</p>
    </div>
  </div>
  <ul>
    <li><strong>Short Controlled Hops:</strong> Build horizontal roll speed on flat cavern stone, then tap Jump cleanly instead of forcing steep vertical launches.</li>
    <li><strong>Read Crystal Clusters as Wall Markers:</strong> Glowing green, blue, and orange crystal clusters mark tight tunnel bends and ledge lips in the dark hexagonal cave walls.</li>
    <li><strong>Co-Op Anchor Advantage:</strong> Bringing one coordinated teammate lets one bunny hold a safe ledge with <code>E / S / Down / LMB</code> while the partner scouts lower carrot drops.</li>
  </ul>
</section>

<div id="heartopia_in_content_2" class="jb-ad-slot"></div>

<section id="tropic-lagoon" class="jb-section">
  <h2>World 4: Tropic Lagoon (4th Story Island)</h2>
  {figure_frame(
      "/assets/jumping-bunny/frames/world-tropic-lagoon.webp",
      "Official Tropic Lagoon 4th Island artwork showing a pink bunny running along a sandy beach while a yellow bunny rides a jet ski across the blue lagoon",
      "Official Tropic Lagoon 4th Island event artwork (launched Dec 19, 2026) featuring sunny beaches and lagoon parkour routes.",
  )}
  <p><strong>Tropic Lagoon</strong> opened on December 19, 2026 as the 4th Story island referenced in the game&rsquo;s <code>[1-4]</code> title tag. Official SLSX release notes highlight four core changes compared with the underground caves:</p>
  <ul>
    <li><strong>Open-Sky Beach Sightlines:</strong> Wide coastal horizons replace the cramped cave ceilings of World 3, letting you return to full-arc momentum jumps.</li>
    <li><strong>Multi-Path Parkour Routes:</strong> Official notes call out new branching paths to explore and master—scout safer main lines before chasing faster shortcut hops.</li>
    <li><strong>Badge Status (Jan 2, 2027):</strong> No Tropic Lagoon Champion badge appears in the Roblox Badges API yet. Our tracker monitors SLSX&rsquo;s API and will add World 4 badges the day they launch.</li>
  </ul>
  <p>Ready for a run? Launch <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Jumping Bunny on Roblox</a> or check all 15 current badges in our <a href="/jumping-bunny/badges-and-tracker/">Progress Tracker</a>.</p>
</section>

{faq_html}
{render_related(["snowy-summit", "badges-and-tracker", "party-mode-and-minigames"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_party_mode(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    party_icon = "/assets/jumping-bunny/icons/badge-party-time.webp"
    power_icon = "/assets/jumping-bunny/icons/pass-storm-dj.webp"
    carrot_icon = "/assets/jumping-bunny/icons/badge-winter-gift.webp"
    ice_icon = "/assets/jumping-bunny/icons/badge-snowy-champion.webp"

    mode_icons = {
        "hot-potato": party_icon,
        "knockout": party_icon,
        "carrot-king": carrot_icon,
        "floor-is-lava": "/assets/jumping-bunny/icons/badge-crystal-champion.webp",
        "ice-breaker": ice_icon,
        "deathmatch": "/assets/jumping-bunny/icons/pass-eclipse-pack.webp",
    }

    rows_html = []
    for idx, m in enumerate(PAGES_DATA["party_modes"], start=1):
        icon = img_tag(mode_icons.get(m["id"], party_icon), "", loading="lazy", cls="jb-item-icon")
        rows_html.append(
            f'<tr data-cat="{esc(m["category"])}" data-order="{idx}" data-name="{esc(m["name"])}">'
            f'<td class="col-nowrap"><span class="jb-icon-cell">{icon}<strong>{esc(m["name"])}</strong></span></td>'
            f'<td class="col-nowrap"><span class="jb-badge-pill jb-badge-pill--blue">{esc(m["category_label"])}</span></td>'
            f'<td class="col-nowrap">{esc(m["players"])}</td>'
            f'<td>{esc(m["goal"])}</td>'
            f'<td>{esc(m["tip"])}</td>'
            f'</tr>'
        )
    for p_idx, pu in enumerate(PAGES_DATA["power_ups"], start=len(PAGES_DATA["party_modes"]) + 1):
        icon = img_tag(power_icon, "", loading="lazy", cls="jb-item-icon")
        rows_html.append(
            f'<tr data-cat="powerup" data-order="{p_idx}" data-name="{esc(pu["name"])}">'
            f'<td class="col-nowrap"><span class="jb-icon-cell">{icon}<strong>{esc(pu["name"])}</strong></span></td>'
            f'<td class="col-nowrap"><span class="jb-badge-pill jb-badge-pill--orange">Deathmatch Bubble</span></td>'
            f'<td class="col-nowrap">Temporary Pickup</td>'
            f'<td>{esc(pu["role"])}</td>'
            f'<td>{esc(pu["use"])}</td>'
            f'</tr>'
        )

    action_strip = render_action_strip([
        ("Check Party Time! Badge", "/jumping-bunny/badges-and-tracker/?cat=party-holiday#badge-party-time", True),
        ("Free Winter Gift Guide", "/jumping-bunny/codes-and-free-rewards/#winter-gift", False),
        ("PC Controls & Grab Keys", "/jumping-bunny/controls-and-beginner-guide/", False),
        ("World 1 Hoppy Hills", "/jumping-bunny/hoppy-hills/", False),
    ])

    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Dec 26 Bunny Arcade Update</p>
</div>

<div class="jb-answer-box answer-box">
  <span class="jb-answer-label">Party Mode Summary</span>
  <p><strong>Party Mode</strong> supports up to <strong>8 players</strong> (you + 7 friends, Quick Play, or bots) across <strong>5 new Bunny Arcade minigames spanning 15 new arenas</strong> (Hot Potato, Knockout, Carrot King, Floor Is Lava, Ice Breaker), plus the 10-round <strong>Deathmatch</strong> mode and its <strong>5 bubble power-ups</strong>. Playing Party Mode for the first time unlocks the <strong>Party Time!</strong> badge (5.7% daily win rate, 210,155 awards).</p>
</div>

{action_strip}

<section id="jb-party-filter" class="jb-tool-panel">
  <h2>Search &amp; Filter All 6 Modes and 5 Power-Ups</h2>
  <div class="jb-filter-bar">
    <div class="jb-filter-field">
      <label for="jb-party-search">Search minigame, rule, or power-up</label>
      <input id="jb-party-search" type="search" placeholder="e.g. Carrot King, Jetpack, 20 seconds...">
    </div>
      <div class="jb-filter-field">
        <label for="jb-party-cat">Category</label>
        <select id="jb-party-cat">
          <option value="all">All Modes &amp; Power-Ups (11)</option>
          <option value="arcade">Bunny Arcade Minigames (5)</option>
          <option value="deathmatch">Deathmatch Core (1)</option>
          <option value="powerup">Deathmatch Power-Ups (5)</option>
        </select>
      </div>
      <div class="jb-filter-field">
        <label for="jb-party-sort">Sort by</label>
        <select id="jb-party-sort">
          <option value="order">Default Group Order</option>
          <option value="az">Name (A to Z)</option>
          <option value="za">Name (Z to A)</option>
        </select>
      </div>
  </div>
  <div class="jb-tool-actions">
    <button type="button" id="jb-party-share" class="jb-btn jb-btn--primary">Copy Share Link</button>
    <button type="button" id="jb-party-reset" class="jb-btn">Reset</button>
    <span id="jb-party-count" class="jb-count-live" aria-live="polite">Showing 11 of 11 modes &amp; power-ups</span>
    <span id="jb-party-share-status" class="jb-share-status" aria-live="polite"></span>
  </div>
  <div id="jb-party-fallback-wrap" class="jb-share-fallback" hidden>
    <input id="jb-party-fallback-input" type="text" readonly aria-label="Shareable URL">
  </div>
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>Mode / Power-Up</th><th>Group</th><th>Format</th><th>Win Rule / Effect</th><th>Practical Strategy</th></tr>
      </thead>
      <tbody id="jb-party-tbody">
        {"".join(rows_html)}
        <tr id="jb-party-empty" hidden><td colspan="5">No matching mode or power-up. Click Reset to view all 11 entries.</td></tr>
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content" class="jb-ad-slot"></div>

<section id="lobby-and-voting" class="jb-section">
  <h2>Quick Play, Private Lobbies, Bots &amp; Arena Voting</h2>
  {figure_frame(
      "/assets/jumping-bunny/frames/party-mode-free-rewards.webp",
      "Jumping Bunny Party Mode artwork showing bunnies bouncing on spring pads with the free Santa Hat and Frozen Carrot Skin",
      "Party Mode blends 8-player lobbies, arena voting, and the free Winter Gift reward banner.",
  )}
  <div class="jb-grid-3">
    <div class="jb-mini-card">
      <h3>Quick Play Queue</h3>
      <p>Hop into public lobbies without waiting for friends. While waiting between matches, you can jump over lobby crates and cast your vote for the next arena out of the 15 Bunny Arcade maps.</p>
    </div>
    <div class="jb-mini-card">
      <h3>Private Host (Up to 8)</h3>
      <p>Host a custom room with up to 7 friends to run private Hot Potato, Knockout, or 10-round Deathmatch tournaments without random server interference.</p>
    </div>
    <div class="jb-mini-card">
      <h3>Bot Practice Mode</h3>
      <p>Practice Carrot King escapes, Jetpack air saves, and Ice Breaker tile routing against AI bots. Note: the official <strong>Party Time!</strong> badge description states &ldquo;Played Party Mode for the first time&rdquo;—if a bot-only room does not trigger it, queue one Quick Play match.</p>
    </div>
  </div>
</section>

<div id="heartopia_in_content_2" class="jb-ad-slot"></div>

<section id="deathmatch-rules" class="jb-section">
  <h2>Deathmatch 10-Round Structure &amp; Power-Up Priority</h2>
  <p>Party Mode Deathmatch pits up to 8 bunnies against each other across <strong>10 rounds with 1 life per round</strong>. Grabbing bubble power-ups decides most late rounds:</p>
  <ol>
    <li><strong>Top Priority — Jetpack &amp; Balloon:</strong> Vertical mobility saves you from accidental ring-outs and gives extra hangtime to rotate feet-down.</li>
    <li><strong>Mid-Round Pressure — Blaster &amp; Stalactite:</strong> Use ranged shots and falling stalactites to disrupt bunnies camping near safe ledges.</li>
    <li><strong>Chaos Breaker — Hot Potato Bomb:</strong> Force clustered rivals to scatter when multiple players contest the center platform.</li>
  </ol>
  <p>Queue into Bunny Arcade on the <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">official Jumping Bunny Roblox page</a>, or check your <a href="/jumping-bunny/badges-and-tracker/">15-badge completion progress</a>.</p>
</section>

{faq_html}
{render_related(["badges-and-tracker", "codes-and-free-rewards", "controls-and-beginner-guide"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_badges_tracker(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    rows_html = []
    for idx, b in enumerate(PAGES_DATA["badges"], start=1):
        icon = img_tag(b["icon"], "", loading="lazy", cls="jb-item-icon")
        pill_cls = {
            "story": "jb-badge-pill jb-badge-pill--green",
            "champions": "jb-badge-pill jb-badge-pill--pink",
            "party-holiday": "jb-badge-pill jb-badge-pill--orange",
        }[b["category"]]
        rows_html.append(
            f'<tr id="badge-{esc(b["slug"])}" data-slug="{esc(b["slug"])}" data-name="{esc(b["name"])}" '
            f'data-cat="{esc(b["category"])}" data-rate="{b["rate"]}" data-order="{idx}">'
            f'<td class="col-nowrap"><label class="jb-check-label" aria-label="Mark {esc(b["name"])} complete">'
            f'<input type="checkbox"></label></td>'
            f'<td class="col-nowrap"><span class="jb-icon-cell">{icon}<strong>{esc(b["name"])}</strong></span></td>'
            f'<td class="col-nowrap"><span class="{pill_cls}">{esc(b["category_label"])}</span></td>'
            f'<td>{esc(b["desc"])}</td>'
            f'<td class="col-nowrap">{b["awarded"]:,}</td>'
            f'<td class="col-nowrap"><strong>{b["rate"]:.1f}%</strong></td>'
            f'<td class="col-nowrap"><a href="{esc(b["guide_url"])}">Guide</a></td>'
            f'</tr>'
        )

    app_ld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Jumping Bunny All 15 Badges Progress Tracker",
        "url": SITE + page["url"],
        "applicationCategory": "GameApplication",
        "operatingSystem": "Any",
        "description": page["description"],
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

    action_strip = render_action_strip([
        ("World 1 Hoppy Hills (11)", "/jumping-bunny/hoppy-hills/", False),
        ("World 2 Snowy (1.7%)", "/jumping-bunny/snowy-summit/", False),
        ("World 3 Crystal (0.2%)", "/jumping-bunny/crystal-caves/", False),
        ("Free Winter Gift (1.9%)", "/jumping-bunny/codes-and-free-rewards/#winter-gift", True),
    ])

    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Official Roblox Badges API (15 Total)</p>
</div>

<div class="jb-answer-box answer-box">
  <span class="jb-answer-label">Zero-Storage Interactive Tracker</span>
  <p>Jumping Bunny lists <strong>15 official badges</strong> (Jan 2 API snapshot): 10 Hoppy Hills levels, 3 World Champions (11.8%, 1.7%, and 0.2% past-day win rates), <strong>Party Time!</strong> (5.7%), and <strong>Winter Gift</strong> (1.9%). Check off your unlocks and click <strong>Copy Share Link</strong>—your active filter and checked badge slugs are encoded directly into the page URL query string (<code>?done=...</code>) with zero cookies or local storage.</p>
</div>

{action_strip}

<section id="badge-database" class="jb-tool-panel">
  <div id="jb-badge-tracker">
    <h2>Interactive 15-Badge Progress Checklist</h2>
    <div class="jb-progress-stats">
      <div class="jb-stat-box"><span class="jb-stat-k">Completed</span><span id="jb-progress-done" class="jb-stat-v">0 / 15</span></div>
      <div class="jb-stat-box"><span class="jb-stat-k">Completion</span><span id="jb-progress-pct" class="jb-stat-v">0%</span></div>
      <div class="jb-stat-box"><span class="jb-stat-k">Next Target</span><span id="jb-progress-next" class="jb-stat-v">Hoppy Hills 1-1</span></div>
    </div>
    <div class="jb-progress-bar-wrap" aria-hidden="true">
      <div id="jb-progress-fill" class="jb-progress-fill"></div>
    </div>
    <div class="jb-filter-bar">
      <div class="jb-filter-field">
        <label for="jb-badge-search">Search badge name or requirement</label>
        <input id="jb-badge-search" type="search" placeholder="e.g. Crystal, Winter, 1-5, Party...">
      </div>
      <div class="jb-filter-field">
        <label for="jb-badge-cat">Category</label>
        <select id="jb-badge-cat">
          <option value="all">All Badges (15)</option>
          <option value="story">Story Levels 1-1 to 1-10 (10)</option>
          <option value="champions">World Champions (3)</option>
          <option value="party-holiday">Party &amp; Holiday (2)</option>
        </select>
      </div>
      <div class="jb-filter-field">
        <label for="jb-badge-sort">Sort by</label>
        <select id="jb-badge-sort">
          <option value="order">Progression Order</option>
          <option value="rarest">Rarest First (0.2% &rarr; 50.2%)</option>
          <option value="common">Most Common First (50.2% &rarr; 0.2%)</option>
        </select>
      </div>
    </div>
    <div class="jb-tool-actions">
      <button type="button" id="jb-badge-share" class="jb-btn jb-btn--primary">Copy Share Link</button>
      <button type="button" id="jb-badge-reset" class="jb-btn">Reset All</button>
      <span id="jb-badge-count" class="jb-count-live" aria-live="polite">Showing 15 of 15 official badges</span>
      <span id="jb-badge-share-status" class="jb-share-status" aria-live="polite"></span>
    </div>
    <div id="jb-badge-fallback-wrap" class="jb-share-fallback" hidden>
      <input id="jb-badge-fallback-input" type="text" readonly aria-label="Shareable tracker URL">
    </div>
    <div class="jb-table-wrap">
      <table class="jb-table">
        <thead>
          <tr><th>Done</th><th>Official Badge</th><th>Category</th><th>Unlock Condition</th><th>All-Time Awarded</th><th>Daily Win Rate</th><th>Route</th></tr>
        </thead>
        <tbody id="jb-badge-tbody">
          {"".join(rows_html)}
          <tr id="jb-badge-empty" hidden><td colspan="7">No badges match that filter. Click Reset All to show all 15 badges.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</section>

<div id="heartopia_in_content" class="jb-ad-slot"></div>

<section id="fastest-order" class="jb-section">
  <h2>Fastest Order to Unlock All 15 Badges</h2>
  <div class="jb-grid-2">
    <div>
      {figure_frame(
          "/assets/jumping-bunny/frames/world-snowy-summit.webp",
          "Snowy Summit Island snow course with silver spikes and red arrow sign",
          "World 2 Snowy Summit Champion (1.7%) is your first major leap after Hoppy Hills.",
      )}
    </div>
    <div>
      {figure_frame(
          "/assets/jumping-bunny/frames/world-crystal-caves.webp",
          "Crystal Caves Island underground tunnel with overhead minecart tracks and hidden carrot",
          "World 3 Crystal Caves Champion (0.2%) is the rarest milestone in the entire game.",
      )}
    </div>
  </div>
  <ol>
    <li><strong>Badges 1–5 (Hoppy Hills 1-1 to 1-5):</strong> Join the <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">SLSX group</a> before starting so clearing 1-5 also completes your 5-level Winter Set quota.</li>
    <li><strong>Badge 6 (Winter Gift — 1.9%):</strong> Open Customize right after 1-5 to claim your free Santa Hat and Frozen Carrot Skin.</li>
    <li><strong>Badge 7 (Party Time! — 5.7%):</strong> Queue one Quick Play or bot Party Mode match.</li>
    <li><strong>Badges 8–13 (Hoppy Hills 1-6 to 1-10 + Hoppy Hills Champion — 11.8%):</strong> Finish the remaining World 1 courses.</li>
    <li><strong>Badges 14–15 (Snowy Summit 1.7% &rarr; Crystal Caves 0.2%):</strong> Tackle the two Champion endurance worlds last using our <a href="/jumping-bunny/snowy-summit/">Snowy Summit</a> and <a href="/jumping-bunny/crystal-caves/">Crystal Caves</a> guides.</li>
  </ol>
</section>

<div id="heartopia_in_content_2" class="jb-ad-slot"></div>

{faq_html}
{render_related(["hoppy-hills", "snowy-summit", "crystal-caves"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, app_ld, faq_ld])


def build_codes_rewards(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faq_html, faq_ld = render_faq(page["faqs"])

    pass_rows = []
    for gp in PAGES_DATA["game_passes"]:
        icon = img_tag(gp["icon"], "", loading="lazy", cls="jb-item-icon")
        price_str = f"{gp['price']:,} Robux" if gp["price"] is not None else "Not for sale"
        pill_cls = "jb-badge-pill jb-badge-pill--green" if gp["status"] == "Live" else "jb-badge-pill"
        pass_rows.append(
            f'<tr>'
            f'<td class="col-nowrap"><span class="jb-icon-cell">{icon}<strong>{esc(gp["name"])}</strong></span></td>'
            f'<td class="col-nowrap"><strong>{esc(price_str)}</strong></td>'
            f'<td class="col-nowrap"><span class="{pill_cls}">{esc(gp["status"])}</span></td>'
            f'<td class="col-nowrap">{esc(gp["type"])}</td>'
            f'<td>{esc(gp["desc"])}</td>'
            f'</tr>'
        )

    live_total = sum(gp["price"] for gp in PAGES_DATA["game_passes"] if gp["status"] == "Live" and gp["price"] is not None)

    action_strip = render_action_strip([
        ("Jump to Free Winter Gift", "#winter-gift", True),
        ("Compare All 10 Passes", "#game-passes", False),
        ("Track Winter Gift Badge", "/jumping-bunny/badges-and-tracker/?cat=party-holiday#badge-winter-gift", False),
        ("Clear 1-1 to 1-5 Fast", "/jumping-bunny/hoppy-hills/", False),
    ])

    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · 0 Active Codes · Free Winter Gift Live</p>
</div>

<div class="jb-answer-box answer-box">
  <span class="jb-answer-label">Live Codes &amp; Free Reward Status</span>
  <p><strong>0 active codes · checked {esc(PAGES_DATA["updated_long"])}.</strong> No verified promo code redemption box or active text codes were found in Jumping Bunny. Instead, claim the official free <strong>Winter Gift</strong> (Santa Hat + Frozen Carrot Skin)—currently at a <strong>1.9% past-day win rate</strong> (60,319 total awards).</p>
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>Channel</th><th>Status</th><th>Reward</th><th>How to Claim</th></tr>
      </thead>
      <tbody>
        <tr>
          <td class="col-nowrap"><strong>Promo Code Box</strong></td>
          <td class="col-nowrap"><span class="jb-badge-pill">0 Active Codes</span></td>
          <td>None found (as of Jan 2, 2027)</td>
          <td>Check the official SLSX Roblox page for updates; ignore unverified code websites.</td>
        </tr>
        <tr class="is-checked">
          <td class="col-nowrap"><strong>Winter Gift (Free)</strong></td>
          <td class="col-nowrap"><span class="jb-badge-pill jb-badge-pill--green">Active Freebie</span></td>
          <td>Santa Hat + Frozen Carrot Skin + Winter Gift Badge</td>
          <td>Join SLSX group + Like game + Clear 5 levels (<code>Winter Set 5/5</code>) &rarr; Customize menu.</td>
        </tr>
      </tbody>
    </table>
  </div>
</div>

{action_strip}

<nav class="jb-toc" aria-label="On this page">
  <a href="#winter-gift">Free Winter Gift (3 Steps)</a>
  <a href="#skip-vs-pack">Skip Level 29 R$ vs. Starter Pack</a>
  <a href="#game-passes">All 10 Official Game Passes</a>
  <a href="#fake-codes">Where Future Codes Drop</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="winter-gift" class="jb-section">
  <h2>How to Claim the Free Winter Gift (Santa Hat &amp; Frozen Carrot)</h2>
  <p>As of the January 2 snapshot, <strong>60,319 accounts</strong> hold the Winter Gift badge (<strong>1.9% past-day win rate</strong>). Official materials list two paired requirements: the Dec 13 Party Mode announcement notes liking the game, joining SLSX, and claiming in Customize, while live gameplay displays a top-center <code>Winter Set X/5</code> progress bar requiring 5 level clears plus joining SLSX.</p>
  <div class="jb-grid-2">
    <div>
      {figure_frame(
          "/assets/jumping-bunny/frames/party-mode-free-rewards.webp",
          "Official Party Mode Free Rewards artwork showing the Santa Hat and ice-encased Frozen Carrot Skin",
          "Both rewards—the Santa Hat and Frozen Carrot Skin—are free once unlocked and equipped in Customize.",
          loading="eager",
      )}
    </div>
    <div>
      {figure_frame(
          "/assets/jumping-bunny/frames/controls-hud-hoppy.webp",
          "Live Hoppy Hills 1-1 screenshot showing the top-center Winter Set 1/5 banner reading Clear 4 more plus join SLSX",
          "Live top-center banner confirms the exact counter: Winter Set 1/5 — Clear 4 more + join SLSX.",
      )}
    </div>
  </div>
  <ol>
    <li><strong>Join &amp; Like:</strong> Open the <a href="{esc(PAGES_DATA["group_url"])}" target="_blank" rel="noopener noreferrer">official SLSX Roblox Community</a> (80,827+ members) and click Join, then leave a Like on the <a href="{esc(PAGES_DATA["roblox_url"])}" target="_blank" rel="noopener noreferrer">Jumping Bunny game page</a>.</li>
    <li><strong>Clear 5 Story Levels:</strong> Beat <a href="/jumping-bunny/hoppy-hills/">Hoppy Hills 1-1 through 1-5</a> until the top-center <code>Winter Set X/5</code> banner hits <code>5/5</code>.</li>
    <li><strong>Claim in Customize:</strong> Rejoin a fresh server if you joined the group mid-session, open the <strong>Customize</strong> menu, claim the holiday reward, and equip the Santa Hat and Frozen Carrot separately.</li>
  </ol>
</section>

<div id="heartopia_in_content" class="jb-ad-slot"></div>

<section id="skip-vs-pack" class="jb-section">
  <h2>In-Run Skip Level (29 Robux) vs. Storm DJ Starter Pack (299 Robux)</h2>
  {figure_frame(
      "/assets/jumping-bunny/frames/skip-level-pull-ui.webp",
      "Live co-op screenshot showing the Skip Level popup priced at 29 Robux with Coin, Carrot, and 2 medals plus the Pull teammate button priced at 49 Robux",
      "Live in-run pricing: Skip level costs 29 Robux (Coin + Carrot + 2 medals), while Pull teammate costs 49 Robux.",
  )}
  <div class="jb-callout jb-callout-ok">
    <strong>Exact Robux Math:</strong> Buying 3 single <code>Skip level</code> popups costs <strong>87 Robux</strong> (<code>3 × 29</code>). The <strong>Storm DJ Starter Pack</strong> costs <strong>299 Robux</strong> and includes 3 Level Skips plus two permanent cosmetics (Storm DJ suit + Pulse Mix carrot), meaning the cosmetic bundle effectively costs <strong>212 Robux</strong> (<code>299 - 87</code>). If you only want to bypass one tough stage, buy a single 29-Robux skip instead of the 299-Robux bundle.
  </div>
</section>

<div id="heartopia_in_content_2" class="jb-ad-slot"></div>

<section id="game-passes" class="jb-section">
  <h2>All 10 Official Game Passes (8 Live + 2 Off-Sale / Retired)</h2>
  <p>Every pass below is read directly from the official Roblox Game Passes API for Universe <code>{esc(PAGES_DATA["universe_id"])}</code>. The 8 currently live passes total <strong>{live_total:,} Robux</strong>, though 6 of them are purely optional developer donations with zero gameplay stats.</p>
  <div class="jb-table-wrap">
    <table class="jb-table">
      <thead>
        <tr><th>Game Pass</th><th>Price</th><th>Status</th><th>Category</th><th>Verified Contents</th></tr>
      </thead>
      <tbody>{"".join(pass_rows)}</tbody>
    </table>
  </div>
</section>

<section id="fake-codes" class="jb-section">
  <h2>Where Future Codes Will Appear &amp; Scam Warning</h2>
  <div class="jb-callout jb-callout-warn">
    <strong>Avoid Fake Code Generators &amp; Scripts:</strong> Because Jumping Bunny currently has 0 active text codes, any YouTube comment or third-party site asking for your Roblox login or offering auto-clear scripts to "unlock codes" is a scam. Never install untrusted scripts on your Roblox account.
  </div>
  <p>SLSX updates Jumping Bunny rapidly (5 official events between December 10 and December 26, 2026, plus a December 31 client update). If SLSX introduces promo codes in a future patch, we will verify them against official Roblox channels before adding a copyable table at the top of this page.</p>
</section>

{faq_html}
{render_related(["badges-and-tracker", "hoppy-hills", "party-mode-and-minigames"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_about(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Independent Fan Hub · Updated {esc(PAGES_DATA["updated_long"])}</p>
</div>

<section class="jb-section">
  <h2>Scope &amp; Independence</h2>
  <p>This Jumping Bunny guide hub is an independent, unofficial player wiki hosted on Heartopia.Life. We are not affiliated with, endorsed by, or sponsored by <strong>{esc(PAGES_DATA["developer"])}</strong> or Roblox Corporation. All game titles, bunny cosmetics, badges, and screenshots belong to their respective owners.</p>
</section>

<section class="jb-section">
  <h2>How Facts, Clear Rates &amp; Controls Are Verified</h2>
  <ul>
    <li><strong>Official Roblox APIs:</strong> Experience metadata (Place <code>{esc(PAGES_DATA["place_id"])}</code>, Universe <code>{esc(PAGES_DATA["universe_id"])}</code>), all 15 official badge icons and completion rates, all 10 Game Pass listings (8 live, 2 off-sale/retired), and all 5 Virtual Event patch notes (Snowy Summit, Crystal Caves, Party Mode, Tropic Lagoon, and Bunny Arcade Minigames) are read directly from Roblox public endpoints.</li>
    <li><strong>Live Gameplay Captures:</strong> In-game PC control bindings (<code>A/D</code> Roll, <code>W/Space/Up</code> Jump, <code>E/S/Down/LMB</code> Grab, <code>R</code> Respawn, <code>Esc/P/Backspace</code> Pause, <code>M</code> Music, <code>Y</code> Hide tips), the <code>Winter Set X/5</code> level requirement banner, and live in-run pricing (29-Robux Skip Level and 49-Robux Pull teammate) are verified directly from gameplay HUD frames.</li>
    <li><strong>Fast Patch Cadence:</strong> Because SLSX ships frequent islands and minigames updates, every page carries its verification date at the top and separates official API data from gameplay strategy tips.</li>
  </ul>
</section>

<section class="jb-section">
  <h2>What This Hub Covers</h2>
  <ul>
    <li><a href="/jumping-bunny/controls-and-beginner-guide/">Controls &amp; Beginner Physics Guide</a> — live PC HUD bindings, controller/mobile parity, and landing recovery.</li>
    <li><a href="/jumping-bunny/hoppy-hills/">World 1: Hoppy Hills (1-1 to 1-10)</a> — full 10-level official clear-rate funnel and Champion guide.</li>
    <li><a href="/jumping-bunny/snowy-summit/">World 2: Snowy Summit</a> — navigating spikes, red arrows, and the 1.7% Champion hurdle.</li>
    <li><a href="/jumping-bunny/crystal-caves/">World 3: Crystal Caves &amp; World 4: Tropic Lagoon</a> — 0.2% Champion cave routing and Island 4 overview.</li>
    <li><a href="/jumping-bunny/party-mode-and-minigames/">Party Mode &amp; 5 New Minigames</a> — filterable guide to all 6 modes across 15 arenas and 5 bubble power-ups.</li>
    <li><a href="/jumping-bunny/badges-and-tracker/">All 15 Badges Progress Tracker</a> — zero-storage URL-shareable completion checklist.</li>
    <li><a href="/jumping-bunny/codes-and-free-rewards/">Codes Status, Free Winter Gift &amp; Game Passes</a> — 0-code verification, 5-level Winter Gift steps, and exact Robux skip math.</li>
  </ul>
  <p>Spotted a new island, a newly released code box, or a changed Robux price? Let us know on the <a href="/jumping-bunny/contact/">Contact page</a>.</p>
</section>
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld])


def build_contact(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    email = PAGES_DATA["contact_email"]
    main_html = f"""<main id="main-content" class="jb-main">
{bc_html}
<div class="jb-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="jb-meta-line">Heartopia.Life · Corrections &amp; Patch Tips · Updated {esc(PAGES_DATA["updated_long"])}</p>
</div>

<section class="jb-section">
  <h2>Direct Editorial Email</h2>
  <p>Send corrections, newly launched Jumping Bunny codes, new Story island details, or badge tracker feedback directly to:</p>
  <p><strong>Email:</strong> <a href="mailto:{esc(email)}">{esc(email)}</a></p>
  <p>This inbox reaches the unofficial Heartopia.Life guide editors. We cannot recover Roblox accounts, moderate SLSX servers, or process Robux refunds.</p>
</section>

<section class="jb-section">
  <h2>Helpful Details to Include</h2>
  <ul>
    <li><strong>New Promo Codes:</strong> Exact code spelling, reward granted, and where the code button appears in the game menu.</li>
    <li><strong>New Islands or Badges:</strong> World name (such as a Tropic Lagoon Champion badge or World 5), release date, and obstacle details.</li>
    <li><strong>Game Pass or Skip Price Changes:</strong> Item name, old vs. new Robux price, and when you saw the change.</li>
    <li><strong>Tracker or Filter Bugs:</strong> Your browser, screen width, and the URL produced by Copy Share Link.</li>
  </ul>
  <p>For privacy details on our zero-storage URL tracker and hosting, read the <a href="/privacy/#jumping-bunny">Jumping Bunny section of our Privacy Policy</a>.</p>
</section>
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld])


BUILDERS = {
    "": build_hub,
    "controls-and-beginner-guide": build_controls,
    "hoppy-hills": build_hoppy_hills,
    "snowy-summit": build_snowy_summit,
    "crystal-caves": build_crystal_caves,
    "party-mode-and-minigames": build_party_mode,
    "badges-and-tracker": build_badges_tracker,
    "codes-and-free-rewards": build_codes_rewards,
    "about": build_about,
    "contact": build_contact,
}


def run_self_test() -> None:
    pages = PAGES_DATA["pages"]
    assert len(pages) == 10, f"Expected 10 pages, got {len(pages)}"
    assert len(PAGES_DATA["hub_cards"]) == 8, "Expected 8 hub cards"
    assert len(PAGES_DATA["worlds"]) == 4, "Expected 4 worlds"
    assert len(PAGES_DATA["party_modes"]) == 6, "Expected 6 party modes"
    assert len(PAGES_DATA["power_ups"]) == 5, "Expected 5 power-ups"
    badges = PAGES_DATA["badges"]
    assert len(badges) == 15, f"Expected 15 badges, got {len(badges)}"
    assert sum(1 for b in badges if b["category"] == "story") == 10, "Expected 10 story badges"
    assert sum(1 for b in badges if b["category"] == "champions") == 3, "Expected 3 champion badges"
    assert sum(1 for b in badges if b["category"] == "party-holiday") == 2, "Expected 2 party/holiday badges"
    passes = PAGES_DATA["game_passes"]
    assert len(passes) == 10, f"Expected 10 game passes, got {len(passes)}"
    live_passes = [p for p in passes if p["status"] == "Live"]
    assert len(live_passes) == 8, f"Expected 8 live passes, got {len(live_passes)}"
    assert sum(p["price"] for p in live_passes) == 62298, "Live passes Robux sum must equal 62,298"
    assert 299 - (3 * 29) == 212, "Storm DJ Starter Pack vs 3 skips math check failed"
    for p in pages:
        assert p["slug"] in BUILDERS, f"Missing builder for {p['slug']}"
        out = BUILDERS[p["slug"]](p)
        assert "\r\n" not in out, f"CRLF in generated {p['slug']}"
        assert len(out) > 2500, f"Unexpectedly short HTML for {p['slug']}"
    print("build_jumping_bunny.py --self-test PASS (10 pages, 15 badges, 10 passes, 62,298 R$ math, LF verified)")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return

    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_path = ROOT / (f"jumping-bunny/{slug}/index.html" if slug else "jumping-bunny/index.html")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        html = BUILDERS[slug](page)
        out_path.write_bytes(html.encode("utf-8"))
        print(f"BUILT {out_path.relative_to(ROOT).as_posix()} ({len(html)} bytes)")


if __name__ == "__main__":
    main()
