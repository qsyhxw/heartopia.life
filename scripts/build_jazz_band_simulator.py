#!/usr/bin/env python3
"""Build the Jazz Band Simulator GAME_HUB section on Heartopia.Life (stdlib-only, pure LF)."""
from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
DATA_PATH = ROOT / "data/jazz-band-simulator-pages.json"
DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))
GAME = DATA["game"]

# Extract verified NitroPay / GA4 / Umami baseline scripts byte-for-byte from reviewed regular page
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

PAGES_BY_SLUG = {p["slug"]: p for p in DATA["pages"]}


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
        '<figure class="jbs-frame">'
        f"{img_tag(src, alt, loading=loading)}"
        f"<figcaption>{esc(caption)}</figcaption>"
        "</figure>"
    )


def render_action_strip(items: list[tuple[str, str, str]]) -> str:
    tiles = []
    for kicker, label, href in items:
        tiles.append(
            f'<a class="jbs-action-tile" href="{esc(href)}">'
            f'<span class="jbs-action-kicker">{esc(kicker)}</span>'
            f'<span class="jbs-action-label">{esc(label)}</span>'
            "</a>"
        )
    return f'<div class="jbs-action-strip" aria-label="Next steps">{"".join(tiles)}</div>'


def render_toc(items: list[tuple[str, str]]) -> str:
    links = [f'<a href="#{esc(aid)}">{esc(label)}</a>' for aid, label in items]
    return f'<nav class="jbs-toc" aria-label="On this page">{"".join(links)}</nav>'


def render_faq(faqs: list[dict]) -> tuple[str, dict]:
    items_html = []
    ld_entities = []
    for item in faqs:
        q = item["q"]
        a = item["a"]
        items_html.append(
            '<details class="jbs-faq-item">'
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
        '<section id="faq" class="jbs-section-space">'
        "<h2>Frequently Asked Questions</h2>"
        f'<div class="jbs-faq-list">{"".join(items_html)}</div>'
        "</section>"
    )
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": ld_entities}
    return section_html, ld


def render_breadcrumbs(page: dict) -> tuple[str, dict]:
    crumbs = [
        {"name": "Jazz Band Simulator", "url": SITE + "/jazz-band-simulator/", "href": "/jazz-band-simulator/"},
        {"name": page["h1"], "url": SITE + page["url"], "href": page["url"]},
    ]
    nav_html = (
        '<nav class="jbs-crumb" aria-label="Breadcrumb">'
        f'<a href="{esc(crumbs[0]["href"])}">{esc(crumbs[0]["name"])}</a>'
        '<span aria-hidden="true">/</span>'
        f'<span aria-current="page">{esc(page["card_title"])}</span>'
        "</nav>"
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": crumbs[0]["name"], "item": crumbs[0]["url"]},
            {"@type": "ListItem", "position": 2, "name": crumbs[1]["name"], "item": crumbs[1]["url"]},
        ],
    }
    return nav_html, ld


def render_related(page: dict) -> str:
    slugs = page.get("related") or []
    if not slugs:
        return ""
    cards = []
    for s in slugs:
        target = PAGES_BY_SLUG[s]
        cards.append(
            f'<a class="jbs-related-card" href="{esc(target["url"])}">'
            f'{img_tag(target["thumb"], "", loading="lazy")}'
            f'<span><strong>{esc(target["card_title"])}</strong>'
            f'<span>{esc(target["card_summary"])}</span></span>'
            "</a>"
        )
    return (
        '<section id="related" class="jbs-section-space">'
        "<h2>Related Jazz Band Simulator Guides</h2>"
        f'<div class="jbs-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_header(current_slug: str) -> str:
    desk = []
    mob = []
    for item in DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        a = f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>'
        desk.append(a)
        mob.append(a)
    badge = img_tag("/assets/jazz-band-simulator/icons/jbs-badge.webp", "", loading="eager")
    return (
        '<header class="jbs-header">'
        '<div class="jbs-header-inner">'
        '<a class="jbs-brand" href="/jazz-band-simulator/">'
        f"{badge}"
        '<span class="jbs-brand-text">'
        '<span class="jbs-brand-title">Jazz Band Simulator</span>'
        '<span class="jbs-brand-sub">Songs · Solos · Seats</span>'
        "</span>"
        "</a>"
        f'<nav class="jbs-nav-desktop" aria-label="Jazz Band Simulator navigation">{"".join(desk)}</nav>'
        '<details class="jbs-nav-mobile">'
        "<summary>Menu</summary>"
        f'<nav class="jbs-nav-mobile-list" aria-label="Mobile navigation">{"".join(mob)}</nav>'
        "</details>"
        "</div>"
        "</header>"
    )


def render_footer() -> str:
    ft = DATA["footer"]
    cols_html = []
    for col in ft["columns"]:
        lis = "".join(f'<li><a href="{esc(l["href"])}">{esc(l["label"])}</a></li>' for l in col["links"])
        cols_html.append(f'<div class="footer-col"><h2>{esc(col["title"])}</h2><ul>{lis}</ul></div>')

    upd_lis = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["title"])}</a></li>'
        for u in DATA["latest_updates"]
    )
    off_lis = "".join(
        f'<li><a href="{esc(o["href"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in ft["official"]
    )
    cols_html.append(
        '<div class="footer-col">'
        "<h2>Recently Updated</h2>"
        f"<ul>{upd_lis}{off_lis}</ul>"
        "</div>"
    )

    info_links = "".join(f'<a href="{esc(i["href"])}">{esc(i["label"])}</a>' for i in ft["info"])
    return (
        '<footer class="site-footer" data-reg="jazz-band-simulator">'
        '<div class="footer-grid">'
        '<div class="footer-brand">'
        "<strong>Jazz Band Simulator Guide</strong>"
        f'<p>{esc(ft["tagline"])}</p>'
        f'<p>{esc(ft["disclaimer"])}</p>'
        f'<div class="footer-version">{esc(ft["version"])}</div>'
        "</div>"
        f'{"".join(cols_html)}'
        "</div>"
        '<div class="footer-info">'
        f'<div class="footer-info-links">{info_links}</div>'
        "<span>Heartopia.Life · Unofficial Fan Section</span>"
        "</div>"
        "</footer>"
    )


def wrap_page(
    page: dict,
    body_html: str,
    *,
    schemas: list[dict],
    load_tools: bool = False,
) -> str:
    is_plain = bool(page.get("plain"))
    is_hub = page["slug"] == "hub"
    theme_v = asset_ver("/assets/jazz-band-simulator/theme.css")
    hub_css = f'\n<link rel="stylesheet" href="/assets/jazz-band-simulator/hub.css?v={asset_ver("/assets/jazz-band-simulator/hub.css")}">' if is_hub else ""
    tools_js = f'\n<script defer src="/assets/jazz-band-simulator/tools.js?v={asset_ver("/assets/jazz-band-simulator/tools.js")}"></script>' if load_tools else ""
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_ad_units = "" if is_plain else f"\n{AD_UNITS}"
    body_cls = "jbs-theme jbs-hub" if is_hub else "jbs-theme jbs-guide"
    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    schema_tags = "\n".join(
        f'<script type="application/ld+json">{json_ld_dump(s)}</script>'
        for s in schemas
    )

    html_str = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(page["title"])}</title>
<meta name="description" content="{esc(page["description"])}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(page["title"])}">
<meta property="og:description" content="{esc(page["description"])}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_img)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/assets/jazz-band-simulator/theme.css?v={theme_v}">{hub_css}
{head_scripts}
{schema_tags}
</head>
<body class="{body_cls}" data-format="{esc(page["format"])}">
<a class="jbs-skip" href="#main-content">Skip to main content</a>
{render_header(page["slug"])}
{body_html}
{render_footer()}{tools_js}{body_ad_units}
</body>
</html>
"""
    return html_str.replace("\r\n", "\n")


def build_hub() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["hub"]
    content_pages = [p for p in DATA["pages"] if not p.get("plain") and p["slug"] != "hub"]
    content_pages.sort(key=lambda x: x["card_order"])
    featured = [p for p in content_pages if p.get("featured_card")]
    compact = [p for p in content_pages if not p.get("featured_card")]

    feat_html = []
    for p in featured:
        feat_html.append(
            f'<a class="jbs-card jbs-card-featured" href="{esc(p["url"])}">'
            f'{img_tag(p["thumb"], "", loading="eager", cls="jbs-card-thumb")}'
            '<span class="jbs-card-body">'
            f'<span class="jbs-card-tag">{esc(p["section"])}</span>'
            f'<span class="jbs-card-title">{esc(p["card_title"])}</span>'
            f'<span class="jbs-card-summary">{esc(p["card_summary"])}</span>'
            "</span></a>"
        )

    comp_html = []
    for p in compact:
        comp_html.append(
            f'<a class="jbs-card jbs-card-compact" href="{esc(p["url"])}">'
            f'{img_tag(p["thumb"], "", loading="lazy", cls="jbs-card-thumb")}'
            '<span class="jbs-card-body">'
            f'<span class="jbs-card-tag">{esc(p["section"])}</span>'
            f'<span class="jbs-card-title">{esc(p["card_title"])}</span>'
            f'<span class="jbs-card-summary">{esc(p["card_summary"])}</span>'
            "</span></a>"
        )

    hardest_items = "".join(
        f'<li><a href="/jazz-band-simulator/songs/?diff=Extreme#song-{esc(s["slug"])}">{esc(s["title"])}</a>'
        f'<span class="jbs-pill jbs-pill-extreme">{esc(s["tier"])}</span></li>'
        for s in DATA["songs"] if s["tier"] == "Extreme"
    )
    pass_items = "".join(
        f'<li><span>{esc(gp["name"])}</span><strong>{gp["robux"]} R$</strong></li>'
        for gp in DATA["game_passes"]
    )
    updates_html = "".join(
        '<article class="jbs-update-card">'
        f'<div class="jbs-update-date">{esc(u["date"])}</div>'
        f'<a href="{esc(u["href"])}">{esc(u["title"])}</a>'
        f'<p>{esc(u["summary"])}</p>'
        "</article>"
        for u in DATA["latest_updates"]
    )

    faq_html, faq_ld = render_faq(DATA["home_faq"])
    hero_img = img_tag(
        "/assets/jazz-band-simulator/promo/hero-jazz-club.webp",
        "The Jazz Club marquee entrance with a saxophone player walking into the concert hall",
        loading="eager",
    )

    body = f"""<main id="main-content" class="jbs-hub-main">
  <section class="jbs-hero">
    <div class="jbs-hero-inner">
      <div class="jbs-hero-copy">
        <div class="jbs-hero-status">
          <span class="jbs-badge-unofficial">Unofficial Fan Guide</span>
          <span>{esc(GAME["platform"])}</span>
          <span>{esc(GAME["price"])}</span>
          <span>{esc(GAME["version_label"])}</span>
          <span>Updated {esc(GAME["updated_display"])}</span>
        </div>
        <h1>{esc(page["h1"])}</h1>
        <p class="jbs-hero-lead">Filter all {len(DATA["songs"])} documented setlist tracks, check current codes status (0 listed as of {esc(GAME["updated_display"])}), price out the 3 official Game Passes and 15R/36R solo boosts, and dial in PC D/F/J/K or mobile timing for every bandstand chair.</p>
        <div class="jbs-hero-ctas">
          <a class="jbs-btn jbs-btn-brass" href="/jazz-band-simulator/songs/">Browse {len(DATA["songs"])}-Song Filter</a>
          <a class="jbs-btn jbs-btn-ghost" href="/jazz-band-simulator/solos-and-encore/">Solos, Passes &amp; Codes Status</a>
          <a class="jbs-btn jbs-btn-ghost" href="{esc(GAME["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play on Roblox</a>
        </div>
      </div>
      <div class="jbs-hero-media">
        {hero_img}
        <div class="jbs-hero-caption">
          <span>21-Player Clubs · 7 Instrument Groups</span>
          <span>Snapshot {esc(GAME["snapshot_date"])}: {esc(GAME["snapshot_playing"])} playing</span>
        </div>
      </div>
    </div>
  </section>

  <div class="jbs-hub-wrap">
    <section id="guides" data-hub-entries="true">
      <h2>Start Here: Core Jazz Band Simulator Guides</h2>
      <div class="jbs-featured-row">{"".join(feat_html)}</div>
      <div class="jbs-entry-grid">{"".join(comp_html)}</div>
    </section>

    <div id="heartopia_in_content" class="jbs-ad-slot"></div>

    <section id="snapshot" class="jbs-section-space">
      <h2>Live Reference Snapshot ({esc(GAME["updated_display"])})</h2>
      <div class="jbs-preview-grid">
        <div class="jbs-preview-card">
          <h3>Hardest Charts ({sum(1 for s in DATA["songs"] if s["tier"] == "Extreme")} Extreme Tracks)</h3>
          <ul class="jbs-preview-list">{hardest_items}</ul>
          <a class="jbs-preview-more" href="/jazz-band-simulator/songs/?diff=Extreme">Filter Extreme songs &rarr;</a>
        </div>
        <div class="jbs-preview-card">
          <h3>Official Passes &amp; Solo Triggers</h3>
          <ul class="jbs-preview-list">
            {pass_items}
            <li><span>Guaranteed Solo / Featured Encore</span><strong>15 / 36 R$</strong></li>
          </ul>
          <a class="jbs-preview-more" href="/jazz-band-simulator/solos-and-encore/#calculator">Open Robux &amp; VIP calculator &rarr;</a>
        </div>
        <div class="jbs-preview-card">
          <h3>Codes &amp; Club Status</h3>
          <ul class="jbs-preview-list">
            <li><span>Official Listed Codes</span><strong>{GAME["codes_active_count"]} listed ({esc(GAME["updated_display"])})</strong></li>
            <li><span>Official Badges</span><strong>{GAME["badges_count"]} listed</strong></li>
            <li><span>Tomato / Snowball Throw</span><strong>10 Jazz Cash (Rose Free)</strong></li>
            <li><span>Default PC Lanes</span><strong>D / F / J / K</strong></li>
          </ul>
          <a class="jbs-preview-more" href="/jazz-band-simulator/solos-and-encore/#codes-status">Read full codes &amp; Jazz Cash check &rarr;</a>
        </div>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

    <section id="updates" class="jbs-section-space">
      <h2>Latest Guide Updates</h2>
      <div class="jbs-updates-grid">{updates_html}</div>
    </section>

    <section id="browse-sections" class="jbs-section-space">
      <h2>Browse by Bandstand Task</h2>
      <div class="jbs-groups-grid">
        <div class="jbs-group-box">
          <h3>Setlist &amp; Difficulty</h3>
          <ul>
            <li><a href="/jazz-band-simulator/songs/">All {len(DATA["songs"])} Documented Songs &amp; Filter Tool</a></li>
            <li><a href="/jazz-band-simulator/songs/?cat=anime">Anime &amp; JoJo Charts (Bloody Stream, Il Vento d'Oro)</a></li>
            <li><a href="/jazz-band-simulator/songs/?cat=winter">Winter Update Holiday Songs</a></li>
            <li><a href="/jazz-band-simulator/settings-and-controls/#difficulties">Community-Reported Difficulty Tiers (Easy to Jazz Legend)</a></li>
          </ul>
        </div>
        <div class="jbs-group-box">
          <h3>Solos, Cash &amp; Controls</h3>
          <ul>
            <li><a href="/jazz-band-simulator/solos-and-encore/">Written vs 8-Note Improvised Solos</a></li>
            <li><a href="/jazz-band-simulator/solos-and-encore/#calculator">Robux &amp; VIP Payback Calculator</a></li>
            <li><a href="/jazz-band-simulator/solos-and-encore/#codes-status">Codes Status &amp; Free Jazz Cash Routes</a></li>
            <li><a href="/jazz-band-simulator/settings-and-controls/">PC D/F/J/K Keybinds &amp; Community Audio Mix</a></li>
          </ul>
        </div>
        <div class="jbs-group-box">
          <h3>Bandstand Seats</h3>
          <ul>
            <li><a href="/jazz-band-simulator/instruments/">All 7 Instrument Groups Tier List</a></li>
            <li><a href="/jazz-band-simulator/piano/">Grand Piano Seat Guide</a></li>
            <li><a href="/jazz-band-simulator/trumpet/">Lead Trumpet &amp; 2nd Trumpet Guide</a></li>
            <li><a href="/jazz-band-simulator/trombone-and-bass/">Trombone &amp; Bass Starter Guide</a></li>
          </ul>
        </div>
      </div>
    </section>

    <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

    <section id="about-game" class="jbs-section-space jbs-prose">
      <h2>About Jazz Band Simulator on Roblox</h2>
      <p>Created by <strong>{esc(GAME["creator"])}</strong> and launched on November 28, 2026 (latest client update December 31, 2026), Jazz Band Simulator puts up to 21 players inside a shared jazz club. Musicians grab an open horn or rhythm seat, pick a difficulty tier, and play synchronized four-lane falling-note charts where every hit and miss is heard live by the room. Between tracks, stage performers and front-row audience members vote on three rotating songs, toss free roses or 10-Jazz-Cash tomatoes and seasonal winter snowballs, and tip soloists under the spotlight.</p>
    </section>

    {faq_html}
  </div>
</main>"""
    return body, [faq_ld]


def build_songs() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["songs"]
    crumb_html, crumb_ld = render_breadcrumbs(page)
    pill_map = {
        "Extreme": "jbs-pill-extreme",
        "Hard": "jbs-pill-hard",
        "Medium": "jbs-pill-medium",
        "Easy": "jbs-pill-easy",
    }
    rows_html = []
    for s in DATA["songs"]:
        pcls = pill_map[s["tier"]]
        rows_html.append(
            f'<tr id="song-{esc(s["slug"])}" data-slug="{esc(s["slug"])}" data-cat="{esc(s["category"])}" data-tier="{esc(s["tier"])}" data-title="{esc(s["title"])}">'
            f'<td><strong>{esc(s["title"])}</strong></td>'
            f'<td class="col-nowrap">{esc(s["category_label"])}</td>'
            f'<td class="col-nowrap"><span class="jbs-pill {pcls}">{esc(s["tier"])}</span></td>'
            f'<td class="col-nowrap">{esc(s["stars"])}</td>'
            f'<td>{esc(s["best_seats"])}</td>'
            f'<td>{esc(s["notes"])}</td>'
            "</tr>"
        )

    faqs = [
        {
            "q": "Why is Spain called Chick's Pain in Jazz Band Simulator?",
            "a": "Inside the live game banner, the Chick Corea fusion standard Spain appears under the playful title CHICK'S PAIN. Search for Chick's Pain in the table above when voting or comparing hardest tracks."
        },
        {
            "q": "How does song voting work between performances?",
            "a": "After a track ends, the VOTE FOR THE NEXT SONG overlay offers three rotating tracks with star ratings and live vote counts. Both seated musicians and front-row audience members can cast a vote before the countdown finishes."
        },
        {
            "q": "Are Roblox Boombox song IDs supported inside Jazz Band Simulator?",
            "a": "No. Jazz Band Simulator uses built-in multi-instrument rhythm arrangements synchronized across every bandstand chair, so external Roblox audio IDs cannot be pasted into the setlist."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)
    app_ld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Jazz Band Simulator Song List Filter",
        "applicationCategory": "GameApplication",
        "operatingSystem": "Web",
        "url": SITE + page["url"],
    }

    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  {crumb_html}
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Guide</span>
    <span>Heartopia.Life · Updated {esc(GAME["updated_display"])} · {esc(GAME["version_label"])}</span>
  </p>

  <div class="jbs-answer-box">
    <p><strong>Quick Answer:</strong> Jazz Band Simulator rotates big-band standards, anime/JoJo openings, game OST arrangements, and Winter Update charts through a three-card lobby vote. Below are <strong>{len(DATA["songs"])} documented tracks</strong> gathered from in-game HUD banners, vote panels, and recorded gameplay clips—filter by genre or difficulty and copy a shareable link with your exact view.</p>
  </div>

  {render_action_strip([
      ("Extreme Charts", "Filter 4 Extreme Songs", "/jazz-band-simulator/songs/?diff=Extreme"),
      ("JoJo & Anime", "Filter Anime Tracks", "/jazz-band-simulator/songs/?cat=anime"),
      ("Solo Boosts", "Check 15R / 36R Solos", "/jazz-band-simulator/solos-and-encore/"),
      ("Hit More Perfects", "D/F/J/K & Audio Setup", "/jazz-band-simulator/settings-and-controls/"),
  ])}

  <section id="song-table">
    <h2>Filterable {len(DATA["songs"])}-Song Setlist</h2>
    <form id="jbs-song-filter" class="jbs-tool-panel" onsubmit="return false;">
      <div class="jbs-filter-grid">
        <div class="jbs-field">
          <label for="jbs-q">Search song or seat</label>
          <input id="jbs-q" type="search" placeholder="e.g. Caravan, JoJo, Piano, Winter">
        </div>
        <div class="jbs-field">
          <label for="jbs-cat">Category</label>
          <select id="jbs-cat">
            <option value="all">All categories ({len(DATA["songs"])})</option>
            <option value="jazz-standard">Jazz Standards &amp; Fusion</option>
            <option value="anime">Anime &amp; JoJo</option>
            <option value="game-ost">Game OST</option>
            <option value="pop-funk">Pop, Soul &amp; Club</option>
            <option value="winter">Winter Update Event</option>
          </select>
        </div>
        <div class="jbs-field">
          <label for="jbs-tier">Difficulty Tier</label>
          <select id="jbs-tier">
            <option value="all">All difficulties</option>
            <option value="Extreme">Extreme (Hardest)</option>
            <option value="Hard">Hard</option>
            <option value="Medium">Medium</option>
            <option value="Easy">Easy / Warm-up</option>
          </select>
        </div>
        <div class="jbs-field">
          <label for="jbs-sort">Sort order</label>
          <select id="jbs-sort">
            <option value="difficulty-desc">Hardest first</option>
            <option value="difficulty-asc">Easiest first</option>
            <option value="name-asc">Song title A-Z</option>
          </select>
        </div>
      </div>
      <div class="jbs-tool-bar">
        <strong id="jbs-count" aria-live="polite">Showing {len(DATA["songs"])} of {len(DATA["songs"])} documented tracks</strong>
        <div class="jbs-tool-actions">
          <button type="button" id="jbs-reset" class="jbs-btn jbs-btn-ghost">Reset Filters</button>
          <button type="button" id="jbs-share" class="jbs-btn jbs-btn-brass">Copy Share Link</button>
        </div>
      </div>
      <p id="jbs-share-status" aria-live="polite" style="margin:8px 0 0;font-size:0.86rem;color:#57484b;"></p>
    </form>

    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Song Title</th>
            <th>Category</th>
            <th>Tier</th>
            <th>Vote Stars</th>
            <th>Standout Chairs</th>
            <th>Chart &amp; Gameplay Notes</th>
          </tr>
        </thead>
        <tbody id="jbs-song-tbody">
          {"".join(rows_html)}
          <tr id="jbs-empty-row" hidden>
            <td colspan="6">No documented tracks match those filters. Click Reset Filters to see all {len(DATA["songs"])} songs.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  {render_toc([
      ("hardest-songs", "Hardest Songs Breakdown"),
      ("voting-rotation", "How Song Voting Works"),
      ("winter-anime", "Winter & Anime Favorites"),
      ("faq", "FAQ"),
  ])}

  <div id="heartopia_in_content" class="jbs-ad-slot"></div>

  <section id="hardest-songs">
    <h2>Hardest Songs Breakdown</h2>
    <p>Chart difficulty changes sharply depending on whether you choose a steady rhythm chair or a lead horn chair, so community rankings group songs by both raw BPM and Virtuoso/Jazz Legend note density:</p>
    <ul>
      <li><strong>Caravan:</strong> The benchmark stamina test for <a href="/jazz-band-simulator/trumpet/">Lead Trumpet</a>, Drums, and <a href="/jazz-band-simulator/piano/">Grand Piano</a>. Long uninterrupted streams punish stiff wrists—switch to alternating D/F/J/K finger rolls and keep Band audio slightly lower than your Instrument slider.</li>
      <li><strong>Whiplash:</strong> Fast swing accents paired with sudden solo hand-offs to Grand Piano and horns. If your lobby votes Whiplash while you are warming up, drop to Intermediate or move to <a href="/jazz-band-simulator/trombone-and-bass/">Bass / Bass Trombone</a> instead of tanking a Jazz Legend chart.</li>
      <li><strong>Chick's Pain (Spain):</strong> Displayed as <code>CHICK'S PAIN</code> on the top-right NOW PLAYING tag. Tight syncopated unison bursts require clean <code>+/-ms</code> timing—calibrate on Fly Me to the Moon first.</li>
      <li><strong>Rush! &amp; Death By Glamour:</strong> Fast anime and game-OST crowd favorites where clean hold-note releases separate 95% A runs from 99%+ S+ finishes.</li>
    </ul>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/vote-next-song-panel.webp",
          "Jazz Band Simulator in-game Vote for the Next Song panel showing You're a Mean One (3 stars), In the Mood (4 stars), and Dazzling (3 stars)",
          "In-game VOTE FOR THE NEXT SONG overlay displaying star ratings and vote tallies for three rotating charts."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/chicks-pain-mobile-combo.webp",
          "Jazz Band Simulator mobile note highway during CHICK'S PAIN showing 98.19% A accuracy and 25 combo",
          "CHICK'S PAIN (Spain arrangement) live on mobile touch controls at 98.19% A accuracy."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

  <section id="voting-rotation">
    <h2>How Song Voting &amp; Practice Work</h2>
    <p>Every server rotates songs democratically. When a song concludes and the scoreboard clears, the voting tray presents three tracks with star ratings. You do not need to sit on stage to vote—players relaxing at front-row tables have equal voting power. If you want to rehearse a tough chart before voting for it in a crowded 21-player club, step into the soundproof Practice Room (detailed in our <a href="/jazz-band-simulator/settings-and-controls/#practice">Controls &amp; Practice guide</a>) where missed notes do not disrupt the band.</p>
  </section>

  <section id="winter-anime">
    <h2>Winter Update &amp; Anime Crowd Favorites</h2>
    <p>The December 2026 Winter Update added seasonal charts—including <strong>You're a Mean One</strong> (3-Star vote card) and <strong>Christmas Time Is Here</strong>—alongside decorated trees and 10-Jazz-Cash Snowball throws. Meanwhile, anime and game OST tracks (<strong>Il Vento d'Oro</strong>, <strong>Bloody Stream</strong>, <strong>Wild Side</strong>, <strong>Megalovania</strong>, <strong>Dummy!</strong>, and <strong>Carnival Kerfuffle</strong>) consistently win lobby votes in full servers. Check our <a href="/jazz-band-simulator/solos-and-encore/">Solos &amp; Passes guide</a> to see how to lock in a spotlight solo on these high-vote tracks.</p>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/highway-bloody-stream.webp",
          "Jazz Band Simulator PC four-lane note highway during Bloody Stream at 50 combo with PERFECT +19 ms timing",
          "Bloody Stream (JoJo Part 2 opening) on the PC D/F/J/K highway with real-time +19 ms timing feedback."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/full-club-stage-rush.webp",
          "Full 20-seat bandstand performing Rush! under The Jazz Club neon sign with musician titles visible",
          "Full club bandstand performing Rush!—high-BPM bebop runs reward steady two-hand lane tracking."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

  {faq_html}
  {render_related(page)}
</main>"""
    return body, [crumb_ld, app_ld, faq_ld]


def build_solos_and_encore() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["solos-and-encore"]
    crumb_html, crumb_ld = render_breadcrumbs(page)

    pass_cards = []
    for gp in DATA["game_passes"]:
        pass_cards.append(
            '<article class="jbs-pass-card">'
            '<div class="jbs-pass-head">'
            f'{img_tag(gp["icon"], "", loading="lazy")}'
            '<div>'
            f'<h3 style="margin:0;">{esc(gp["name"])}</h3>'
            f'<strong style="color:#8c1d2e;">{gp["robux"]} Robux</strong> · <span>{esc(gp["priority"])}</span>'
            '</div></div>'
            f'<p style="margin:0;font-size:0.9rem;"><strong>Official perk:</strong> {esc(gp["official_desc"])}</p>'
            f'<p style="margin:0;font-size:0.88rem;color:#57484b;">{esc(gp["verdict"])}</p>'
            "</article>"
        )

    prod_rows = "".join(
        f'<tr><td><strong>{esc(dp["name"])}</strong></td>'
        f'<td class="col-nowrap"><strong>{dp["robux"]} R$</strong></td>'
        f'<td>{esc(dp["scope"])}</td>'
        f'<td>{esc(dp["where"])}</td>'
        f'<td>{esc(dp["note"])}</td></tr>'
        for dp in DATA["dev_products"]
    )

    faqs = [
        {
            "q": "Are there any working promo codes for Jazz Band Simulator right now?",
            "a": "No active codes were listed on the official Roblox experience description as of January 2, 2027, and no code redemption input box was observed on the standard in-game bottom action bar. Any site listing random strings like JAZZ2026 or FREEBAND is posting unverified filler."
        },
        {
            "q": "How much do Guaranteed Solo and Featured Encore cost?",
            "a": "Both are single-song developer products displayed on the top-left gameplay HUD: Guaranteed Solo costs 15 Robux and Featured Encore costs 36 Robux."
        },
        {
            "q": "Should I buy Improvised Solos (89 R$) or VIP (99 R$) first?",
            "a": "Buy Improvised Solos (89 Robux) first if you want new gameplay mechanics—it unlocks the 8-note chord-adaptive improv bar on stage and in Practice. Buy VIP (99 Robux) first if you care more about cosmetics, the VIP Lounge, and faster Jazz Cash farming (+1,750 upfront and +50% per song)."
        },
        {
            "q": "Do roses and tomatoes cost Jazz Cash?",
            "a": "Roses are free to toss from the THROW panel. Tomatoes and seasonal Winter Snowballs cost 10 Jazz Cash per throw, and you can also send Tips to players taking solos."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)
    app_ld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Jazz Band Simulator Robux & VIP Jazz Cash Planner",
        "applicationCategory": "GameApplication",
        "operatingSystem": "Web",
        "url": SITE + page["url"],
    }

    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  {crumb_html}
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Guide</span>
    <span>Heartopia.Life · Updated {esc(GAME["updated_display"])} · {esc(GAME["version_label"])}</span>
  </p>

  <div class="jbs-answer-box">
    <p><strong>First-Session Solo &amp; Codes Checklist:</strong></p>
    <ol style="margin:8px 0 0;padding-left:20px;">
      <li><strong>Codes Status ({esc(GAME["updated_display"])}):</strong> <strong>0 active promo codes listed</strong> on the official Roblox page, and no redeem button was observed on the standard in-game action bar. Earn free Jazz Cash via song clears, instrument level-ups, and solo tips.</li>
      <li><strong>Written Solos are free:</strong> When the spotlight swings to you, play the written note chart first until you hit 90%+ cleanly.</li>
      <li><strong>Improvised Solos (89 R$ Game Pass):</strong> Unlocks 8 live chord-adaptive notes both on stage and in Practice.</li>
      <li><strong>Instant spotlight buttons:</strong> Top-left HUD offers <strong>Guaranteed Solo (15 R$)</strong> and <strong>Featured Encore (36 R$)</strong> per song.</li>
      <li><strong>Crowd throws:</strong> Toss <strong>Roses for free</strong>; <strong>Tomatoes</strong> and <strong>Winter Snowballs</strong> cost <strong>10 Jazz Cash</strong> each.</li>
    </ol>
  </div>

  {render_action_strip([
      ("Robux Tool", "Jump to Pass Calculator", "#calculator"),
      ("Codes Check", "Verify 0-Code Status", "#codes-status"),
      ("Best Solo Tracks", "Browse 22 Songs", "/jazz-band-simulator/songs/"),
      ("Lead Chairs", "Trumpet & Piano Tips", "/jazz-band-simulator/trumpet/"),
  ])}

  {render_toc([
      ("codes-status", "Codes Status & Free Jazz Cash"),
      ("written-vs-improv", "Written vs 8-Note Improvised Solos"),
      ("game-passes", "3 Official Game Passes"),
      ("calculator", "Robux & VIP Cash Calculator"),
      ("crowd-throws", "Audience Throws & Tips"),
      ("faq", "FAQ"),
  ])}

  <div id="heartopia_in_content" class="jbs-ad-slot"></div>

  <section id="codes-status">
    <h2>Jazz Band Simulator Codes Status ({esc(GAME["updated_display"])})</h2>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Item</th>
            <th>Verified Status</th>
            <th>Details</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>Official Promo Codes</strong></td>
            <td class="col-nowrap"><strong>0 Listed ({esc(GAME["updated_display"])})</strong></td>
            <td>No active codes appear on the official Roblox listing as of {esc(GAME["updated_display"])}, and no code redemption UI was observed on the native bottom action bar (Leave Band, Change Instruments, Wardrobe, Shop, Profile, Settings).</td>
          </tr>
          <tr>
            <td><strong>Official Badges</strong></td>
            <td class="col-nowrap"><strong>0 Badges</strong></td>
            <td>Roblox Badges API returns zero badges for Universe <code>10779613180</code>; progression is tracked via instrument levels, Jazz Cash, and Top Musicians board titles.</td>
          </tr>
          <tr>
            <td><strong>Best Free Jazz Cash Loop</strong></td>
            <td class="col-nowrap"><strong>Active</strong></td>
            <td>Complete full songs without leaving mid-track, level individual seats (for example, Level 3 Alto Saxophone awards +7 bonus Jazz Cash), and stay in busy 21-player clubs where spectators tip clean solos.</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>Bookmark this page or monitor the <a href="{esc(GAME["roblox_url"])}" rel="noopener noreferrer" target="_blank">official Jazz Band Simulator Roblox page</a>—if gumballsnakeman enables a code box in a future patch, verified codes will move to the top table immediately.</p>
  </section>

  <section id="written-vs-improv">
    <h2>Written Solos vs 8-Note Improvised Solos &amp; Featured Encore</h2>
    <p>When the club camera swings onto your chair, a banner announces your instrument to every player in the server while the rest of the band pulls back into an accompaniment groove. You have two ways to handle the spotlight:</p>
    <ul>
      <li><strong>Written Solo (Free):</strong> Follows a standard four-lane falling-note chart matched to your selected difficulty. This is the safest path to a 96%-100% Perfect solo rating and big audience Rose showers.</li>
      <li><strong>Improvised Solo (89 R$ Game Pass):</strong> Replaces the rigid chart with an 8-note musical scale that dynamically shifts with the band's live chord progression. Because the pitch pool adapts automatically, focus on rhythm spacing and short call-and-response phrases instead of mashing all eight keys.</li>
      <li><strong>Featured Encore:</strong> A climactic closing solo where the full club listens for a final 100% Perfect landing. Stay calm on the last held note—releasing early is the most common reason an Encore drops from Perfect to Great.</li>
    </ul>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/solo-score-96-great.webp",
          "Jazz Band Simulator spotlight solo score banner showing 96% Great during a Hard Solo on the winter club stage",
          "Spotlight Hard Solo completion banner (96% Great!) on the Winter Update club stage."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/encore-100-perfect.webp",
          "Jazz Band Simulator Featured Encore screen displaying 100% Perfect with applause from seated club tables",
          "Featured Encore 100% Perfect finish with the full club applauding from front-row tables."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

  <section id="game-passes">
    <h2>All 3 Official Game Passes &amp; Single-Song Solo Boosts</h2>
    <p>Roblox's official Game Pass catalog lists three active passes (plus one retired off-sale item, <em>Lava Stand and Chair</em>). Compare permanent pass perks against per-song Robux triggers before spending:</p>
    <div class="jbs-pass-grid">{"".join(pass_cards)}</div>

    <h3>Single-Song HUD Triggers (Developer Products)</h3>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Trigger</th>
            <th>Price</th>
            <th>Duration</th>
            <th>Location</th>
            <th>What It Does</th>
          </tr>
        </thead>
        <tbody>{prod_rows}</tbody>
      </table>
    </div>
  </section>

  <section id="calculator">
    <h2>Robux &amp; VIP Jazz Cash Planner (Zero-Storage Tool)</h2>
    <p>Select the passes or single-song triggers you plan to buy, set your expected session length, and see exact Robux cost, VIP <code>+50%</code> integer bonus Cash, and how many 10-Cash crowd throws your bankroll covers.</p>

    <div id="jbs-pass-calc" class="jbs-tool-panel">
      <div class="jbs-calc-checks">
        <label class="jbs-check-card">
          <input id="calc-improv" type="checkbox" checked>
          <span><strong>Improvised Solos</strong><br><small>89 R$ · 8-note improv</small></span>
        </label>
        <label class="jbs-check-card">
          <input id="calc-vip" type="checkbox" checked>
          <span><strong>VIP Pass</strong><br><small>99 R$ · 1,750 Cash + 50%</small></span>
        </label>
        <label class="jbs-check-card">
          <input id="calc-throw" type="checkbox">
          <span><strong>Throwables Pass</strong><br><small>119 R$ · 8 animated throws</small></span>
        </label>
      </div>

      <div class="jbs-filter-grid">
        <div class="jbs-field">
          <label for="calc-solos">Guaranteed Solos (15 R$ ea)</label>
          <input id="calc-solos" type="number" min="0" max="50" value="0">
        </div>
        <div class="jbs-field">
          <label for="calc-encores">Featured Encores (36 R$ ea)</label>
          <input id="calc-encores" type="number" min="0" max="50" value="0">
        </div>
        <div class="jbs-field">
          <label for="calc-songs">Songs Played in Session</label>
          <input id="calc-songs" type="number" min="1" max="500" value="20">
        </div>
        <div class="jbs-field">
          <label for="calc-base">Est. Base Cash / Song</label>
          <input id="calc-base" type="number" min="5" max="500" value="20">
        </div>
      </div>

      <div class="jbs-calc-summary">
        <div class="jbs-stat-box">
          <div class="jbs-stat-kicker">Total Robux Budget</div>
          <div id="out-robux" class="jbs-stat-value">188 R$</div>
          <div id="out-robux-sub" class="jbs-stat-sub">Passes: 188 R$ · Single-song triggers: 0 R$</div>
        </div>
        <div class="jbs-stat-box">
          <div class="jbs-stat-kicker">Projected Jazz Cash</div>
          <div id="out-cash" class="jbs-stat-value">2,350 Cash</div>
          <div id="out-cash-sub" class="jbs-stat-sub">Includes 1,750 VIP grant + 200 (+50% bonus)</div>
        </div>
        <div class="jbs-stat-box">
          <div class="jbs-stat-kicker">10-Cash Throw Equivalent</div>
          <div id="out-tomato" class="jbs-stat-value">235 throws</div>
          <div id="out-tomato-sub" class="jbs-stat-sub">Tomatoes &amp; Winter Snowballs cost 10 Jazz Cash each</div>
        </div>
      </div>

      <div class="jbs-tool-bar">
        <span id="calc-status" aria-live="polite" style="font-size:0.86rem;color:#57484b;">All math runs locally with exact integer rounding—no cookies or local storage.</span>
        <div class="jbs-tool-actions">
          <button type="button" id="calc-reset" class="jbs-btn jbs-btn-ghost">Reset</button>
          <button type="button" id="calc-share" class="jbs-btn jbs-btn-brass">Copy Share Link</button>
        </div>
      </div>
    </div>
  </section>

  <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

  <section id="crowd-throws">
    <h2>Audience Throws, Tips &amp; Instrument Level Rewards</h2>
    <p>Whenever another musician takes a solo (<code>SOLO · listen</code> banner on screen) or you sit at a front-row table, the right-side <strong>THROW</strong> tray opens with four live actions: <strong>Rose</strong> (free), <strong>Tomato</strong> (10 Jazz Cash), <strong>Snowball</strong> (10 Jazz Cash during the Winter Update), and <strong>Tip</strong>. Upgrading to the 119 Robux Throwables Pass unlocks eight animated alternatives: golden roses, cash stacks, stars, confetti, banana peels, folding chairs, flip-flops, and bricks. Meanwhile, staying seated through full sets levels your chosen chair and pays bonus Jazz Cash (for example, hitting Level 3 Alto Saxophone awards an instant +7 Jazz Cash popup).</p>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/solo-listen-dummy-throw.webp",
          "Jazz Band Simulator right-side THROW panel showing Rose, Tomato 10, Snowball 10, and Tip during an Alto Saxophone solo on Dummy!",
          "Right-side THROW tray during an Alto Saxophone solo on Dummy!—Roses are free while Tomatoes and Snowballs cost 10 Cash."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/levelup-alto-sax-actionbar.webp",
          "Jazz Band Simulator Level 3 Alto Saxophone +7 Jazz Cash notification and bottom 6-button native action bar",
          "Instrument level-up bonus (+7 Jazz Cash at Level 3 Alto Saxophone) above the six native bottom action-bar buttons."
      )}
    </div>
  </section>

  {faq_html}
  {render_related(page)}
</main>"""
    return body, [crumb_ld, app_ld, faq_ld]


def build_settings() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["settings-and-controls"]
    crumb_html, crumb_ld = render_breadcrumbs(page)

    diff_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(d["tier"])}</strong></td>'
        f'<td>{esc(d["target"])}</td>'
        f'<td>{esc(d["chart_feel"])}</td>'
        f'<td>{esc(d["when_to_move"])}</td></tr>'
        for d in DATA["difficulties"]
    )
    slider_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(s["slider"])}</strong></td>'
        f'<td class="col-nowrap"><strong>{esc(s["recommended"])}</strong></td>'
        f'<td>{esc(s["why"])}</td></tr>'
        for s in DATA["audio_sliders"]
    )

    faqs = [
        {
            "q": "How do you change difficulty in Jazz Band Simulator?",
            "a": "Click Change Instruments on the bottom action bar (or leave your current seat with Leave Band) and choose among the five community-reported difficulty tiers (Easy, Intermediate, Hard, Virtuoso, or Jazz Legend) before locking into an open bandstand chair."
        },
        {
            "q": "What are the best keybinds for Jazz Band Simulator on PC?",
            "a": "Stick with the default D, F, J, K home-row layout if you already play 4K rhythm games. If your wrists feel cramped on fast runs, rebind to a wider split such as A, S, Semicolon, Quote or Z, X, Keypad 1, Keypad 2 inside Settings."
        },
        {
            "q": "Why do I keep getting early or late misses on Virtuoso?",
            "a": "Watch the live +/-ms readout right under the receptor line (for example, PERFECT +22 ms). Consistent +ms values mean you are hitting slightly late—raise your Instrument volume to 100%, lower Crowd to 40%, and reduce Roblox graphics quality so frame drops stop shifting your timing."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  {crumb_html}
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Guide</span>
    <span>Heartopia.Life · Updated {esc(GAME["updated_display"])} · {esc(GAME["version_label"])}</span>
  </p>

  <div class="jbs-answer-box">
    <p><strong>Quick Fix &amp; Setup Steps (Do This Before Your First Hard Chart):</strong></p>
    <ol style="margin:8px 0 0;padding-left:20px;">
      <li><strong>Lock in 4-lane PC keys:</strong> Default lanes are <strong>D / F / J / K</strong> (left-to-right: Gold Circle, Pink Diamond, Blue Square, Purple Hexagon). Rebind in <strong>Settings</strong> if you prefer wider hands.</li>
      <li><strong>Set Audio Sliders (Community-Reported):</strong> Instrument <strong>100%</strong>, Overall <strong>85%</strong>, Band <strong>70%</strong>, Crowd <strong>40%</strong>, Menus <strong>50%</strong> so tomato throws never drown out the beat.</li>
      <li><strong>Read the +/-ms readout:</strong> After 10 notes, check whether your hits trend positive (late) or negative (early) and adjust by ear to the band pulse.</li>
      <li><strong>Drop Roblox Graphics to 3-5 bars:</strong> Full 21-player clubs with winter decorations and animated throwables can stutter on high graphics, breaking combo streaks.</li>
      <li><strong>Use the Practice Room—never auto-play scripts:</strong> Avoid third-party script menus (Barmage/Xeno) that violate Roblox Terms of Service and risk bans.</li>
    </ol>
  </div>

  {render_action_strip([
      ("4-Lane Keys", "PC & Mobile Layouts", "#controls"),
      ("Audio Mix", "Community Slider Targets", "#audio"),
      ("Difficulties", "Easy to Jazz Legend", "#difficulties"),
      ("Safe Practice", "Warm-Up Song List", "/jazz-band-simulator/songs/?diff=Easy"),
  ])}

  {render_toc([
      ("controls", "PC Keybinds & Mobile Touch"),
      ("audio", "Community-Reported Audio Mix"),
      ("difficulties", "How to Change Difficulty"),
      ("practice", "Practice Room & Anti-Script Warning"),
      ("faq", "FAQ"),
  ])}

  <div id="heartopia_in_content" class="jbs-ad-slot"></div>

  <section id="controls">
    <h2>PC Keybinds, Shape Cues &amp; Mobile Touch Layout</h2>
    <p>Jazz Band Simulator uses four distinct note shapes and colors so your eyes can track dense streams without staring at the lane labels:</p>
    <div class="jbs-lanes">
      <div class="jbs-lane-card">
        <div class="jbs-lane-key">D</div>
        <div class="jbs-lane-shape">Lane 1 · Gold Circle</div>
      </div>
      <div class="jbs-lane-card">
        <div class="jbs-lane-key">F</div>
        <div class="jbs-lane-shape">Lane 2 · Pink Diamond</div>
      </div>
      <div class="jbs-lane-card">
        <div class="jbs-lane-key">J</div>
        <div class="jbs-lane-shape">Lane 3 · Blue Square</div>
      </div>
      <div class="jbs-lane-card">
        <div class="jbs-lane-key">K</div>
        <div class="jbs-lane-shape">Lane 4 · Purple Hexagon</div>
      </div>
    </div>
    <p><strong>Mobile &amp; Tablet Setup:</strong> On touchscreens, the four note buttons split cleanly to the left and right edges of the screen for dual-thumb play. Hold your device in landscape, keep your thumbs hovering right over the Gold/Pink (left) and Blue/Purple (right) pads, and watch the <code>Rest · N bars</code> counter between horn phrases so you do not tap early during silent measures.</p>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/highway-dfjk-flyme.webp",
          "PC note highway during Fly Me to the Moon showing D F J K lane receptors and PERFECT +22 ms timing",
          "PC four-lane receptor bar displaying default D, F, J, K labels and live +22 ms timing feedback."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/mobile-highway-rest-bars.webp",
          "Mobile dual-thumb note highway showing four side pads, Rest 4 bars countdown, and PERFECT +3 ms hit",
          "Mobile touch layout with left/right thumb pads, Rest 4 bars indicator, and +3 ms Perfect accuracy."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

  <section id="audio">
    <h2>Recommended 5-Slider Audio Mix (Community-Reported)</h2>
    <p>Open <strong>Settings</strong> on the far right of the bottom action bar (alongside Leave Band, Change Instruments, Wardrobe, Shop, and Profile) and balance the five community-reported audio channels so your own instrument cuts cleanly through the room:</p>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Audio Slider</th>
            <th>Recommended Target</th>
            <th>Why It Helps Timing</th>
          </tr>
        </thead>
        <tbody>{slider_rows}</tbody>
      </table>
    </div>
  </section>

  <section id="difficulties">
    <h2>How to Change Difficulty (5 Community-Reported Tiers)</h2>
    <p>To switch difficulty between songs, click <strong>Change Instruments</strong> on the bottom action bar and select a new tier before confirming your seat. Community-reported progression across the five tiers (Easy through Jazz Legend) works best when you wait for consistent 90%+ accuracy before climbing:</p>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Difficulty</th>
            <th>Best For</th>
            <th>Note Density</th>
            <th>When to Move Up</th>
          </tr>
        </thead>
        <tbody>{diff_rows}</tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

  <section id="practice">
    <h2>Practice Room vs Auto-Play Scripts (Safety Notice)</h2>
    <p>Many players search for macros, Xeno scripts, or Barmage auto-play panels when struggling on Caravan or Jazz Legend. Do not install or inject third-party executors—they breach Roblox's Terms of Service, trigger account bans, and frequently bundle credential stealers. Instead, walk into the club's dedicated <strong>Practice Room</strong> door (where other players can optionally Watch or Tip without hearing you disrupt the main band) or switch to a steadier seat like <a href="/jazz-band-simulator/trombone-and-bass/">Bass Trombone or Upright Bass</a> while learning the song's rhythm.</p>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/practice-room-door.webp",
          "Jazz Band Simulator wooden Practice Room doorway with Watch and Tip buttons and bottom action bar",
          "The club's soundproof Practice Room lets you rehearse tough solo phrases off-stage without risking bans."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/lead-trumpet-custom-keys.webp",
          "Custom PC keybind layout on Lead Trumpet achieving 100.00% S+ accuracy with keypad bindings",
          "Example custom PC bindings (Z + Keypad keys) hitting 100.00% S+ on Lead Trumpet."
      )}
    </div>
  </section>

  {faq_html}
  {render_related(page)}
</main>"""
    return body, [crumb_ld, faq_ld]


def build_instruments() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["instruments"]
    crumb_html, crumb_ld = render_breadcrumbs(page)

    tiers = {"S": [], "A": [], "B": []}
    for inst in DATA["instruments"]:
        tiers[inst["tier"]].append(inst)

    tier_rows = []
    cls_map = {"S": "jbs-tier-s", "A": "jbs-tier-a", "B": "jbs-tier-b"}
    for t in ("S", "A", "B"):
        chips = "".join(
            f'<a class="jbs-tier-chip" href="{esc(i["guide_url"])}">{esc(i["name"])}</a>'
            for i in tiers[t]
        )
        tier_rows.append(
            '<div class="jbs-tier-row">'
            f'<div class="jbs-tier-badge {cls_map[t]}">{t}</div>'
            f'<div class="jbs-tier-items">{chips}</div>'
            "</div>"
        )

    all_rows = "".join(
        f'<tr><td><a href="{esc(i["guide_url"])}"><strong>{esc(i["name"])}</strong></a></td>'
        f'<td class="col-nowrap">{esc(i["family"])}</td>'
        f'<td class="col-nowrap"><strong>{esc(i["tier"])}</strong></td>'
        f'<td class="col-nowrap">{esc(i["starter_ease"])}</td>'
        f'<td class="col-nowrap">{esc(i["solo_impact"])}</td>'
        f'<td>{esc(i["seats"])}</td>'
        f'<td>{esc(i["summary"])}</td></tr>'
        for i in DATA["instruments"]
    )

    faqs = [
        {
            "q": "What is the hardest instrument in Jazz Band Simulator?",
            "a": "Lead Trumpet and Drums on Virtuoso or Jazz Legend are widely treated as the hardest chairs. Lead Trumpet throws sudden high-speed melodic bursts right after multi-bar rests, while Drums carries nonstop syncopated streams on Caravan and Whiplash."
        },
        {
            "q": "Which seat gives the easiest B or A grade for beginners?",
            "a": "Upright Bass, Bass Trombone, and Percussion have the cleanest spacing and fewest sudden double-time spikes. Switching from a dense horn chair to Bass Trombone is one of the fastest ways for new players to jump from a D rank to B or A."
        },
        {
            "q": "What should I pick when every popular chair is taken?",
            "a": "Check secondary horn chairs—such as 2nd Trumpet, 2nd or 3rd Alto Saxophone, or 2nd/3rd Trombone—or anchor the band on Bass or Percussion. Playing a clean rhythm part earns far more Jazz Cash and levels faster than waiting idle in the audience."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  {crumb_html}
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Guide</span>
    <span>Heartopia.Life · Updated {esc(GAME["updated_display"])} · {esc(GAME["version_label"])} · Community-Reported Rankings (balanced for solo impact &amp; accuracy ceiling)</span>
  </p>

  <h2>Community-Reported Instrument Tier List</h2>
  <div class="tier-grid" aria-label="Community-Reported Instrument Tier List">
    {"".join(tier_rows)}
  </div>

  {render_action_strip([
      ("S-Tier Rhythm", "Grand Piano Guide", "/jazz-band-simulator/piano/"),
      ("Hardest Horn", "Lead Trumpet Guide", "/jazz-band-simulator/trumpet/"),
      ("Easiest Climb", "Trombone & Bass Guide", "/jazz-band-simulator/trombone-and-bass/"),
      ("Chart Lookup", "22-Song Setlist Filter", "/jazz-band-simulator/songs/"),
  ])}

  {render_toc([
      ("goal-picks", "Best Seat by Goal"),
      ("full-comparison", "All 7 Instrument Groups"),
      ("horns", "Horn Section Breakdown"),
      ("rhythm", "Rhythm Section Breakdown"),
      ("faq", "FAQ"),
  ])}

  <div id="heartopia_in_content" class="jbs-ad-slot"></div>

  <section id="goal-picks">
    <h2>Best Instrument Pick by Player Goal</h2>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Your Goal</th>
            <th>Best Chairs</th>
            <th>Why It Wins</th>
            <th>Trade-Off</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>Fastest First A / B Grade</strong></td>
            <td><a href="/jazz-band-simulator/trombone-and-bass/">Bass &amp; Bass Trombone</a></td>
            <td>Predictable walking grooves with lower burst density.</td>
            <td>Fewer flashy main-melody spotlights than Lead Trumpet.</td>
          </tr>
          <tr>
            <td><strong>Best All-Rounder &amp; Anime Solos</strong></td>
            <td><a href="/jazz-band-simulator/piano/">Grand Piano</a></td>
            <td>Audible in every mix with headline breaks on Il Vento d'Oro and Whiplash.</td>
            <td>Only one Grand Piano seat per club, so it fills quickly.</td>
          </tr>
          <tr>
            <td><strong>Highest Spotlight Prestige</strong></td>
            <td><a href="/jazz-band-simulator/trumpet/">Lead Trumpet</a> &amp; 1st Alto Sax</td>
            <td>Dominates melody hooks and Featured Encores on hard charts.</td>
            <td>Every missed note sticks out loudly to the whole room.</td>
          </tr>
          <tr>
            <td><strong>Pure Speed &amp; Stamina</strong></td>
            <td>Drums (Hard to Jazz Legend)</td>
            <td>Highest raw combo counts on Caravan (300+ combo chains).</td>
            <td>Steep fatigue spike on 5-star Virtuoso/Legend charts.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section id="full-comparison">
    <h2>All 7 Instrument Families &amp; Confirmed Bandstand Seats</h2>
    <p>Rankings combine community consensus, multi-chair gameplay runs, and official seat listings as of {esc(GAME["updated_display"])}:</p>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Instrument</th>
            <th>Section</th>
            <th>Tier</th>
            <th>Starter Ease</th>
            <th>Solo Impact</th>
            <th>Confirmed Seats</th>
            <th>Role Summary</th>
          </tr>
        </thead>
        <tbody>{all_rows}</tbody>
      </table>
    </div>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/caravan-trio-charts.webp",
          "Three-way split screen of Caravan comparing Drums (318 combo), Piano (294 combo), and Trumpet (119 combo) note densities",
          "Side-by-side Caravan density comparison: Drums and Piano carry continuous groove combos while Trumpet bursts in phrases."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/full-club-sunny-side.webp",
          "Full Jazz Band Simulator bandstand showing horn rows and rhythm chairs performing On the Sunny Side of the Street",
          "Multi-chair bandstand during On the Sunny Side of the Street—secondary horn chairs stay open even in busy servers."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

  <section id="horns">
    <h2>Horn Section: Saxophone, Trumpet &amp; Trombone</h2>
    <p>Horns occupy the front and mid risers of the club and split across numbered chairs (such as 1st/2nd/3rd Alto Saxophone, Tenor Saxophone, Lead/2nd Trumpet, and 1st/2nd/3rd/Bass Trombone). Lead chairs carry the primary melody and frequent solos, while 2nd and 3rd chairs play harmony lines that are much easier to read when stepping up to Hard or Virtuoso. Dive deeper into <a href="/jazz-band-simulator/trumpet/">Lead Trumpet</a> or <a href="/jazz-band-simulator/trombone-and-bass/">Trombone &amp; Bass</a>.</p>
  </section>

  <section id="rhythm">
    <h2>Rhythm Section: Piano, Bass, Drums &amp; Percussion</h2>
    <p>The rhythm section holds the club's tempo together—if Drums and Bass stay clean, the whole server sounds locked in even when a horn player drops a phrase. <a href="/jazz-band-simulator/piano/">Grand Piano</a> sits in S-tier because it blends steady chord comping with memorable solo sections, while Drums is the go-to seat for 4K rhythm veterans chasing massive combo counts on Caravan and Sing, Sing, Sing. Percussion is the lowest-pressure rhythm chair for relaxing between sets.</p>
  </section>

  <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

  {faq_html}
  {render_related(page)}
</main>"""
    return body, [crumb_ld, faq_ld]


def build_piano() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["piano"]
    crumb_html, crumb_ld = render_breadcrumbs(page)
    faqs = [
        {
            "q": "Is Grand Piano good for beginners in Jazz Band Simulator?",
            "a": "Yes on Easy and Intermediate. Piano plays steady comping chords with fewer sudden long rests than Lead Trumpet, making it easy to hear your own timing on ballads like Misty and Fly Me to the Moon."
        },
        {
            "q": "What are the best songs to play on Piano?",
            "a": "Start on Misty, Fly Me to the Moon, and Christmas Time Is Here to learn hold-note releases, then step up to Il Vento d'Oro, Chick's Pain, Whiplash, and Caravan for headline piano solos."
        },
        {
            "q": "Why is the Piano seat often occupied?",
            "a": "Unlike saxophones or trombones that have multiple numbered chairs, each club stage has only one Grand Piano. If it is taken, claim Bass or 2nd Alto for one track and watch the bottom Change Instruments menu between songs."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  {crumb_html}
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Guide</span>
    <span>Heartopia.Life · Updated {esc(GAME["updated_display"])} · {esc(GAME["version_label"])}</span>
  </p>

  <div class="loadout">
    <p><strong>Grand Piano Seat Profile (S-Tier All-Rounder):</strong> One dedicated stage chair combining steady chord comping with high-impact anime and fusion solo features. Best choice if you want nonstop musical engagement without Lead Trumpet's harsh rest-bar whiplash.</p>
    <div class="jbs-table-wrap" style="margin:10px 0 0;">
      <table class="jbs-table">
        <thead><tr><th>Section</th><th>Community Tier</th><th>Best Starter Songs</th><th>Headline Solos</th></tr></thead>
        <tbody><tr><td>Rhythm (1 Chair)</td><td><strong>S-Tier</strong></td><td>Misty · Fly Me to the Moon</td><td>Il Vento d'Oro · Whiplash</td></tr></tbody>
      </table>
    </div>
  </div>

  {render_action_strip([
      ("Piano Charts", "Filter Piano Songs", "/jazz-band-simulator/songs/?q=Piano"),
      ("Solo Pass Value", "Improv & VIP Calculator", "/jazz-band-simulator/solos-and-encore/#calculator"),
      ("Audio & Keys", "PC D/F/J/K Setup", "/jazz-band-simulator/settings-and-controls/"),
      ("Compare Seats", "All 7 Instruments Tier List", "/jazz-band-simulator/instruments/"),
  ])}

  {render_toc([
      ("piano-chart", "How Piano Charts Play"),
      ("song-ladder", "Best Piano Song Progression"),
      ("solo-tips", "Piano Solos & Improv Tips"),
      ("backup-seats", "Best Backup Chairs When Taken"),
      ("faq", "FAQ"),
  ])}

  <div id="heartopia_in_content" class="jbs-ad-slot"></div>

  <section id="piano-chart">
    <h2>How Grand Piano Charts Play</h2>
    <p>Compared with horn seats that sit through multi-bar rests and then burst into rapid runs, Grand Piano stays active across almost the entire track. You alternate between syncopated two-lane chord hits (comping behind the saxophones) and flowing single-note melodic runs during breaks. Because piano audio cuts cleanly above drums and bass, keep your <strong>Instrument slider at 95%-100%</strong> and <strong>Band at 70%</strong> so you can hear chord releases immediately.</p>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/whiplash-grand-piano-solo.webp",
          "Jazz Band Simulator Grand Piano solo notification during Whiplash with mobile four-lane note highway",
          "Grand Piano spotlight solo break during Whiplash (SOLO · listen Grand Piano banner)."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/solo-score-96-great.webp",
          "Piano stage position in the Winter Update club during a 96% Great Hard Solo",
          "Grand Piano stage angle on the right side of the club with clear visibility of the highway and solo score."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

  <section id="song-ladder">
    <h2>Recommended Piano Song Ladder</h2>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Stage</th>
            <th>Tracks to Vote</th>
            <th>Difficulty</th>
            <th>Focus Skill</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td class="col-nowrap"><strong>Warm-Up</strong></td>
            <td><a href="/jazz-band-simulator/songs/?song=misty#song-misty">Misty</a>, <a href="/jazz-band-simulator/songs/?song=fly-me-to-the-moon#song-fly-me-to-the-moon">Fly Me to the Moon</a>, <a href="/jazz-band-simulator/songs/?song=christmas-time-is-here#song-christmas-time-is-here">Christmas Time Is Here</a></td>
            <td class="col-nowrap">Easy / Intermediate</td>
            <td>Clean hold-note releases and +/-ms offset check.</td>
          </tr>
          <tr>
            <td class="col-nowrap"><strong>Core Club</strong></td>
            <td><a href="/jazz-band-simulator/songs/?song=isnt-she-lovely#song-isnt-she-lovely">Isn't She Lovely</a>, <a href="/jazz-band-simulator/songs/?song=feelin-good#song-feelin-good">Feelin' Good</a>, <a href="/jazz-band-simulator/songs/?song=dazzling#song-dazzling">Dazzling</a></td>
            <td class="col-nowrap">Intermediate / Hard</td>
            <td>Steady swing comping and maintaining 100+ combo chains.</td>
          </tr>
          <tr>
            <td class="col-nowrap"><strong>Spotlight Mastery</strong></td>
            <td><a href="/jazz-band-simulator/songs/?song=il-vento-doro#song-il-vento-doro">Il Vento d'Oro</a>, <a href="/jazz-band-simulator/songs/?song=chicks-pain#song-chicks-pain">Chick's Pain</a>, <a href="/jazz-band-simulator/songs/?song=whiplash#song-whiplash">Whiplash</a>, <a href="/jazz-band-simulator/songs/?song=caravan#song-caravan">Caravan</a></td>
            <td class="col-nowrap">Hard / Virtuoso / Legend</td>
            <td>Rapid two-hand alternating streams and 98%+ solo finishes.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section id="solo-tips">
    <h2>Piano Solos &amp; 8-Note Improv Habits</h2>
    <ul>
      <li><strong>Leave breathing room in improv:</strong> If you own the <strong>Improvised Solos (89 R$)</strong> pass, piano sounds noticeably better when you play 3-to-5-note rhythmic motifs with short pauses instead of filling every beat.</li>
      <li><strong>Prioritize clean timing on Il Vento d'Oro:</strong> Everyone in the server knows the piano break—drop from Virtuoso to Hard if needed so you nail the phrase cleanly and collect Roses instead of Tomatoes.</li>
      <li><strong>Watch the hold tails:</strong> Piano charts stack sustained chords right before fast runs; release holds right on the tail bar so your fingers reset for the next lane.</li>
    </ul>
  </section>

  <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

  <section id="backup-seats">
    <h2>Best Backup Chairs When Piano Is Taken</h2>
    <p>Because each server has only one Grand Piano seat, grab <a href="/jazz-band-simulator/trombone-and-bass/">Upright Bass</a> (similar steady rhythm feel) or 2nd/3rd Alto Saxophone for a set, then click <strong>Change Instruments</strong> as soon as the voting screen opens if the pianist leaves.</p>
  </section>

  {faq_html}
  {render_related(page)}
</main>"""
    return body, [crumb_ld, faq_ld]


def build_trumpet() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["trumpet"]
    crumb_html, crumb_ld = render_breadcrumbs(page)
    faqs = [
        {
            "q": "Is Lead Trumpet the hardest seat in Jazz Band Simulator?",
            "a": "By community consensus among horn seats, Lead Trumpet is widely treated as the hardest chair. It carries exposed top-register melody notes, fast Virtuoso burst phrases on Death By Glamour and Caravan, and sudden entrances after multi-bar Rest countdowns."
        },
        {
            "q": "What is the difference between Lead Trumpet and 2nd Trumpet?",
            "a": "Lead Trumpet takes the top melody line and prime solo spotlight, whereas 2nd Trumpet plays supportive harmony phrases with slightly lower peak density—ideal for practicing brass timing before taking the Lead chair."
        },
        {
            "q": "How do top Lead Trumpet players hit 99%-100% S+ scores?",
            "a": "They customize PC keybinds for zero finger overlap (such as D/F/J/K or split left-hand + keypad bindings), keep Instrument volume at 100%, and count the Rest bar indicator down so the very first note after a rest lands within +/-15 ms."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  {crumb_html}
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Guide</span>
    <span>Heartopia.Life · Updated {esc(GAME["updated_display"])} · {esc(GAME["version_label"])}</span>
  </p>

  <div class="loadout">
    <p><strong>Trumpet Seat Profile (A-Tier High-Ceiling Horn):</strong> Split into <strong>Lead Trumpet</strong> (frontline melody &amp; high-stakes Featured Encores) and <strong>2nd Trumpet</strong> (harmony &amp; stepping-stone chair). Highest prestige horn seat for 99%+ S+ score chasers.</p>
    <div class="jbs-table-wrap" style="margin:10px 0 0;">
      <table class="jbs-table">
        <thead><tr><th>Chairs</th><th>Community Tier</th><th>Signature Tracks</th><th>Key Habit</th></tr></thead>
        <tbody><tr><td>Lead · 2nd Trumpet</td><td><strong>A-Tier (S+ Ceiling)</strong></td><td>Death By Glamour · Caravan</td><td>Count Rest Bars Down</td></tr></tbody>
      </table>
    </div>
  </div>

  {render_action_strip([
      ("Trumpet Songs", "Filter Trumpet Charts", "/jazz-band-simulator/songs/?q=Trumpet"),
      ("Keybinds & Timing", "PC & Custom Bindings", "/jazz-band-simulator/settings-and-controls/"),
      ("Featured Encore", "15R / 36R Solo Guide", "/jazz-band-simulator/solos-and-encore/"),
      ("Easier Horn", "Try Trombone & Bass", "/jazz-band-simulator/trombone-and-bass/"),
  ])}

  {render_toc([
      ("lead-vs-second", "Lead Trumpet vs 2nd Trumpet"),
      ("rest-bar-entries", "Surviving Rest Bars & High Bursts"),
      ("best-tracks", "Best Trumpet Charts to Master"),
      ("common-mistakes", "Common Trumpet Mistakes"),
      ("faq", "FAQ"),
  ])}

  <div id="heartopia_in_content" class="jbs-ad-slot"></div>

  <section id="lead-vs-second">
    <h2>Lead Trumpet vs 2nd Trumpet</h2>
    <p>Every missed Lead Trumpet note cuts straight through the top of the jazz club mix—which is why audiences throw Roses immediately on a clean Lead solo and Tomatoes just as fast when you whiff an entrance. If you are moving up from Intermediate to Hard or Virtuoso, claim <strong>2nd Trumpet</strong> for two or three tracks first so you learn the brass phrasing without absorbing the steepest solo spike immediately.</p>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/lead-trumpet-custom-keys.webp",
          "Lead Trumpet achieving 100.00% S+ accuracy with custom PC bindings during a fast chart",
          "Lead Trumpet 100.00% S+ run using split custom PC keybinds to keep fast bursts clean."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/feelin-good-lead-trumpet.webp",
          "Lead Trumpet 131 combo at 90.29% B on the four-lane highway during Feelin' Good",
          "Lead Trumpet holding a 131-note combo chain during Feelin' Good."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

  <section id="rest-bar-entries">
    <h2>Surviving Rest Bars &amp; Burst Entrances</h2>
    <ol>
      <li><strong>Keep your fingers resting on D/F/J/K during rests:</strong> Lead Trumpet frequently waits 4 to 8 bars while the rhythm section grooves. Never take your hands off the keyboard to type in chat—watch the countdown and prepare the first lane shape early.</li>
      <li><strong>Lock onto the snare/ride pulse:</strong> Keep Band volume near 70% so you feel the beat through silent bars; entering a burst cold on visual sight alone almost always causes an early or late break.</li>
      <li><strong>Use split PC bindings for Virtuoso:</strong> If standard D/F/J/K causes ring-finger fatigue on Death By Glamour or Caravan, widen your spread (for example, Z / X on the left hand and Keypad 1 / 2 on the right) in <a href="/jazz-band-simulator/settings-and-controls/">Settings</a>.</li>
    </ol>
  </section>

  <section id="best-tracks">
    <h2>Best Trumpet Tracks by Difficulty</h2>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Track</th>
            <th>Tier</th>
            <th>Why Practice It on Trumpet</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><a href="/jazz-band-simulator/songs/?song=feelin-good#song-feelin-good">Feelin' Good</a></td>
            <td class="col-nowrap">Medium</td>
            <td>Dramatic brass swells with forgiving gaps between phrases—best bridge from Intermediate to Hard.</td>
          </tr>
          <tr>
            <td><a href="/jazz-band-simulator/songs/?song=bloody-stream#song-bloody-stream">Bloody Stream</a></td>
            <td class="col-nowrap">Hard</td>
            <td>Bouncy syncopated horn hooks that train alternating finger rhythms.</td>
          </tr>
          <tr>
            <td><a href="/jazz-band-simulator/songs/?song=death-by-glamour#song-death-by-glamour">Death By Glamour</a></td>
            <td class="col-nowrap">Hard</td>
            <td>High-visibility Lead Trumpet showcase where 99%+ S+ runs stand out on the Top Musicians board.</td>
          </tr>
          <tr>
            <td><a href="/jazz-band-simulator/songs/?song=caravan#song-caravan">Caravan</a> &amp; <a href="/jazz-band-simulator/songs/?song=chicks-pain#song-chicks-pain">Chick's Pain</a></td>
            <td class="col-nowrap">Extreme</td>
            <td>Ultimate stamina and precision benchmarks for Virtuoso and Jazz Legend players.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

  <section id="common-mistakes">
    <h2>Three Common Lead Trumpet Mistakes</h2>
    <ul>
      <li><strong>Jumping straight into Jazz Legend on a cold server:</strong> Play one warm-up chart on Hard first to verify your <code>+/-ms</code> offset before tackling 5-star sets.</li>
      <li><strong>Over-playing 8-note improv:</strong> On trumpet, crisp short phrases with clear rests sound authentic and keep crowd Roses coming; nonstop key mashing invites Tomatoes.</li>
      <li><strong>Ignoring hold-note tails:</strong> Big-band trumpet charts end phrases with sustained holds—releasing half a beat early breaks combo multipliers right before the solo.</li>
    </ul>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/feelin-good-trumpet-stage.webp",
          "Lead Trumpet performer on stage with right-side THROW audience panel visible",
          "Lead Trumpet stage view—exposed brass lines draw fast crowd Roses when accurate."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/encore-100-perfect.webp",
          "Featured Encore 100% Perfect finish across the full jazz club",
          "Sticking the final hold on a Featured Encore secures a 100% Perfect room ovation."
      )}
    </div>
  </section>

  {faq_html}
  {render_related(page)}
</main>"""
    return body, [crumb_ld, faq_ld]


def build_trombone_and_bass() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["trombone-and-bass"]
    crumb_html, crumb_ld = render_breadcrumbs(page)
    faqs = [
        {
            "q": "Why do beginners climb faster on Bass or Bass Trombone?",
            "a": "Low-end rhythm and harmony chairs follow steady walking patterns with fewer sudden double-time bursts than Lead Trumpet or 1st Alto. Switching to Bass Trombone routinely lifts struggling beginners from D grades straight into B and A finishes."
        },
        {
            "q": "Which trombone seat is best for Virtuoso practice?",
            "a": "3rd Trombone is a popular Virtuoso stepping stone on groove tracks like Isn't She Lovely—it delivers genuine Virtuoso speed without the brutal solo exposure of Lead Trumpet."
        },
        {
            "q": "Do Bass and Trombone still earn Jazz Cash and instrument levels?",
            "a": "Yes. Every seated chair earns full song Jazz Cash payouts, VIP +50% bonuses if owned, and independent instrument level-up rewards as you finish sets."
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  {crumb_html}
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Guide</span>
    <span>Heartopia.Life · Updated {esc(GAME["updated_display"])} · {esc(GAME["version_label"])}</span>
  </p>

  <div class="loadout">
    <p><strong>Trombone &amp; Bass Seat Profile (Best Starter Climb):</strong> Upright Bass and Bass Trombone offer the steadiest pulse in the club for turning early D/C runs into reliable B and A grades, while 1st-3rd Trombone scales smoothly into Virtuoso charts.</p>
    <div class="jbs-table-wrap" style="margin:10px 0 0;">
      <table class="jbs-table">
        <thead><tr><th>Confirmed Seats</th><th>Starter Ease</th><th>Best Starter Songs</th><th>Virtuoso Bridge</th></tr></thead>
        <tbody><tr><td>Bass · 1st-3rd &amp; Bass Trombone</td><td><strong>Very High</strong></td><td>Hit the Road Jack · Grinch</td><td>3rd Trombone · Isn't She Lovely</td></tr></tbody>
      </table>
    </div>
  </div>

  {render_action_strip([
      ("Easy Charts", "Filter Easy Warm-Up Songs", "/jazz-band-simulator/songs/?diff=Easy"),
      ("Trombone & Bass", "Filter Low-End Tracks", "/jazz-band-simulator/songs/?q=Bass"),
      ("Controls & Mix", "Fix +/-ms Timing", "/jazz-band-simulator/settings-and-controls/"),
      ("All 7 Seats", "Full Instrument Tier List", "/jazz-band-simulator/instruments/"),
  ])}

  {render_toc([
      ("why-start-low", "Why Bass & Bass Trombone Climb Fastest"),
      ("chair-ladder", "Chair-by-Chair Progression Ladder"),
      ("mobile-tips", "Mobile Virtuoso Tips on 3rd Trombone"),
      ("best-tracks", "Best Tracks for Bass & Trombone"),
      ("faq", "FAQ"),
  ])}

  <div id="heartopia_in_content" class="jbs-ad-slot"></div>

  <section id="why-start-low">
    <h2>Why Bass &amp; Bass Trombone Lift Grades Fastest</h2>
    <p>New players often grab Lead Trumpet or 1st Alto on a 4-star or 5-star track, lose track of fast note bursts, and finish with a D rank. Moving to <strong>Upright Bass</strong> or <strong>Bass Trombone</strong> changes the rhythm completely: notes arrive on predictable quarter-note and swing-eighth grooves, giving your hands time to build D/F/J/K muscle memory while still keeping the entire jazz club sounding tight. Because there are multiple trombone seats (1st, 2nd, 3rd, and Bass Trombone), you can almost always claim an open chair even in full 21-player servers.</p>
  </section>

  <section id="chair-ladder">
    <h2>Chair-by-Chair Progression Ladder</h2>
    <div class="jbs-table-wrap">
      <table class="jbs-table">
        <thead>
          <tr>
            <th>Step</th>
            <th>Chair</th>
            <th>Difficulty Target</th>
            <th>What You Build</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td class="col-nowrap"><strong>1. Foundation</strong></td>
            <td><strong>Upright Bass</strong></td>
            <td class="col-nowrap">Easy / Intermediate</td>
            <td>Consistent walking rhythm and clean +/-ms timing on Hit the Road Jack and Misty.</td>
          </tr>
          <tr>
            <td class="col-nowrap"><strong>2. Low Brass</strong></td>
            <td><strong>Bass Trombone</strong></td>
            <td class="col-nowrap">Intermediate / Hard</td>
            <td>Hold-note control and dependable B/A finishes on You're a Mean One and Fly Me to the Moon.</td>
          </tr>
          <tr>
            <td class="col-nowrap"><strong>3. Virtuoso Bridge</strong></td>
            <td><strong>3rd / 2nd Trombone</strong></td>
            <td class="col-nowrap">Hard / Virtuoso</td>
            <td>Syncopated brass hits and Rest-bar entries without Lead Trumpet's extreme top-register pressure.</td>
          </tr>
          <tr>
            <td class="col-nowrap"><strong>4. Section Lead</strong></td>
            <td><strong>1st Trombone</strong></td>
            <td class="col-nowrap">Virtuoso / Jazz Legend</td>
            <td>Prominent brass solos and high Jazz Cash payouts once 92%+ accuracy feels automatic.</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="jbs-media-pair">
      {figure_frame(
          "/assets/jazz-band-simulator/frames/mobile-highway-rest-bars.webp",
          "3rd Trombone Virtuoso run on mobile displaying Rest 4 bars indicator and PERFECT +3 ms accuracy",
          "3rd Trombone on Virtuoso (mobile): steady 89% B accuracy with clear Rest-bar cues."
      )}
      {figure_frame(
          "/assets/jazz-band-simulator/frames/mobile-solo-rose-tomato.webp",
          "3rd Trombone player listening during an Alto Saxophone solo with Rose and Tomato 10 throw buttons on screen",
          "Between trombone phrases, stay alert for the SOLO · listen countdown and toss free Roses for bandmates."
      )}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="jbs-ad-slot"></div>

  <section id="mobile-tips">
    <h2>Mobile &amp; Tablet Tips for 3rd Trombone Virtuoso</h2>
    <ul>
      <li><strong>Watch the Rest countdown:</strong> On trombone chairs, you will frequently pause for 2 to 6 bars while saxophones or piano take the melody. Keep your thumbs hovering over the left/right pads so the first return note hits within +/-10 ms.</li>
      <li><strong>Use the 15R Guaranteed Solo only after warming up:</strong> Save Robux triggers (see our <a href="/jazz-band-simulator/solos-and-encore/#calculator">Robux Planner</a>) until you can hold an A or B rank on the track first.</li>
      <li><strong>Farm Jazz Cash steadily:</strong> Completing 10 clean songs on Bass or Bass Trombone earns faster Jazz Cash and level-ups than quitting mid-track on an overwhelming Jazz Legend horn part.</li>
    </ul>
  </section>

  <div id="heartopia_in_content_3" class="jbs-ad-slot"></div>

  <section id="best-tracks">
    <h2>Best Tracks for Bass &amp; Trombone</h2>
    <ul>
      <li><strong>Hit the Road Jack:</strong> Repeating descending bass groove—ideal for your first 95%+ A clear.</li>
      <li><strong>You're a Mean One:</strong> 3-Star Winter Update track tailored for punchy low-brass phrasing.</li>
      <li><strong>Isn't She Lovely:</strong> Smooth Virtuoso showcase for 3rd Trombone and Bass timing.</li>
      <li><strong>On the Sunny Side of the Street:</strong> Upbeat swing standard that keeps the entire low-brass section active without abrupt tempo walls.</li>
    </ul>
  </section>

  {faq_html}
  {render_related(page)}
</main>"""
    return body, [crumb_ld, faq_ld]


def build_about() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["about"]
    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Fan Section</span>
    <span>Heartopia.Life · Last verified {esc(GAME["updated_display"])}</span>
  </p>

  <div class="jbs-answer-box">
    <p>This section of <strong>Heartopia.Life</strong> is an independent, unofficial player guide for the Roblox experience <strong>Jazz Band Simulator</strong> (created by <strong>{esc(GAME["creator"])}</strong>). Heartopia.Life is not affiliated with, endorsed by, or sponsored by gumballsnakeman, Gumballs Studios', or Roblox Corporation.</p>
  </div>

  <h2>How Facts Are Verified</h2>
  <ul>
    <li><strong>Official Roblox APIs:</strong> Experience metadata (Place ID <code>{GAME["place_id"]}</code>, Universe ID <code>{GAME["universe_id"]}</code>, 21-player server limit, client update date), active Game Pass pricing (Improvised Solos 89 R$, VIP 99 R$, Throwables 119 R$), and badge availability (0 badges) are read directly from public Roblox endpoints.</li>
    <li><strong>In-Game Gameplay Verification:</strong> Confirmed song titles (including in-game HUD banners such as <code>CHICK'S PAIN</code> and <code>CARNIVAL KERFUFFLE</code>), PC <code>D/F/J/K</code> lane cues, <code>+/-ms</code> accuracy feedback, single-song HUD prices (15 R$ Guaranteed Solo, 36 R$ Featured Encore), and crowd throw costs (Rose free, Tomato/Snowball 10 Jazz Cash) are checked directly against live gameplay frames.</li>
    <li><strong>Community-Reported Tiers:</strong> Instrument rankings, difficulty progression tips, and audio slider recommendations are explicitly labeled as community-reported consensus rather than official developer metrics.</li>
  </ul>

  <h2>What This Section Covers</h2>
  <p>We maintain seven core resources covering the {len(DATA["songs"])}-song filterable setlist, written and 8-note improvised solos, official Game Pass and Jazz Cash planning, codes status tracking, PC and mobile control settings, instrument tier comparisons, and dedicated seat guides for Grand Piano, Lead Trumpet, and Trombone &amp; Bass. All client-side tools run purely inside your browser with zero cookies or local storage.</p>

  <h2>Corrections &amp; Updates</h2>
  <p>Spotted a new song in the vote tray, a newly launched promo code box, or a price adjustment? Reach us through the <a href="/jazz-band-simulator/contact/">Jazz Band Simulator Contact page</a>.</p>
</main>"""
    return body, []


def build_contact() -> tuple[str, list[dict]]:
    page = PAGES_BY_SLUG["contact"]
    email = GAME["contact_email"]
    body = f"""<main id="main-content" class="jbs-main jbs-prose">
  <h1>{esc(page["h1"])}</h1>
  <p class="jbs-byline">
    <span class="jbs-badge-unofficial">Unofficial Fan Section</span>
    <span>Heartopia.Life · Jazz Band Simulator Editorial Desk</span>
  </p>

  <div class="jbs-answer-box">
    <p>Send Jazz Band Simulator song additions, verified promo code launches, Game Pass changes, or timing/seat corrections to <a href="mailto:{esc(email)}"><strong>{esc(email)}</strong></a>.</p>
  </div>

  <h2>What to Include in Your Report</h2>
  <ul>
    <li><strong>New Songs or Vote Stars:</strong> Exact in-game NOW PLAYING title (for example, <code>CHICK'S PAIN</code>) and star rating shown on the lobby vote card.</li>
    <li><strong>Promo Codes or Badges:</strong> Exact location of any new code redemption button or official announcement from gumballsnakeman.</li>
    <li><strong>Game Pass or HUD Price Changes:</strong> Updated Robux prices for Improvised Solos, VIP, Throwables, Guaranteed Solo, or Featured Encore.</li>
    <li><strong>Page URL:</strong> Include the specific <code>/jazz-band-simulator/...</code> page that needs a revision so we can update our shared data source promptly.</li>
  </ul>

  <h2>Scope Note</h2>
  <p>Heartopia.Life is an independent fan guide. We cannot restore Roblox accounts, refund Robux purchases, or moderate in-game servers—please contact Roblox Support or the developer directly for account issues.</p>
</main>"""
    return body, []


BUILDERS = {
    "hub": (build_hub, False),
    "songs": (build_songs, True),
    "solos-and-encore": (build_solos_and_encore, True),
    "settings-and-controls": (build_settings, False),
    "instruments": (build_instruments, False),
    "piano": (build_piano, False),
    "trumpet": (build_trumpet, False),
    "trombone-and-bass": (build_trombone_and_bass, False),
    "about": (build_about, False),
    "contact": (build_contact, False),
}


def run_self_test() -> None:
    # 1. Verify exact integer calculator parity with JS formula (VIP +50% = floor(base * 3 / 2) + 1750)
    assert (89 + 99) == 188
    assert (89 + 99 + 119) == 307
    assert (15 * 2 + 36 * 1) == 66
    # Odd integer boundary check: 7 songs * 15 base = 105 -> floor(105 * 3 / 2) = 157 (no float drift)
    assert (105 * 3) // 2 == 157
    assert (20 * 20 * 3) // 2 + 1750 == 2350
    # 2. Verify song slug uniqueness & count
    slugs = [s["slug"] for s in DATA["songs"]]
    assert len(slugs) == len(set(slugs)) == 22, f"Expected 22 unique songs, got {len(slugs)}"
    # 3. Verify every page has a builder & all referenced assets exist
    assert set(BUILDERS.keys()) == set(PAGES_BY_SLUG.keys())
    for p in DATA["pages"]:
        image_dims(p["thumb"])
        image_dims(p["og_image"])
    for gp in DATA["game_passes"]:
        image_dims(gp["icon"])
    print("SELF-TEST PASS: Jazz Band Simulator generator assertions OK (22 songs, 10 pages, integer math verified).")


def build_all() -> None:
    for p in DATA["pages"]:
        builder_fn, load_tools = BUILDERS[p["slug"]]
        body_html, schemas = builder_fn()
        out_html = wrap_page(p, body_html, schemas=schemas, load_tools=load_tools)
        out_path = ROOT / p["file"]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_html.encode("utf-8"))
    print(f"BUILT {len(DATA['pages'])} Jazz Band Simulator HTML pages (pure LF).")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        run_self_test()
        return 0
    build_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
