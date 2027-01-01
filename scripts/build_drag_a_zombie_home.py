"""Build the Drag a Zombie Home GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/drag-a-zombie-home-pages.json"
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
        '<figure class="dzh-frame">'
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
            '<details class="dzh-faq-item">'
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
        '<section id="faq" class="dzh-section">'
        "<h2>Frequently Asked Questions</h2>"
        f'<div class="dzh-faq-list">{"".join(items_html)}</div>'
        "</section>"
    )
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": ld_entities}
    return section_html, ld


def render_breadcrumbs(page: dict) -> tuple[str, dict]:
    crumbs = [
        {"name": "Drag a Zombie Home", "url": SITE + "/drag-a-zombie-home/", "href": "/drag-a-zombie-home/"},
        {"name": page["h1"], "url": SITE + page["url"], "href": page["url"]},
    ]
    nav_html = (
        '<nav class="dzh-breadcrumbs" aria-label="Breadcrumb">'
        '<a href="/drag-a-zombie-home/">Drag a Zombie Home</a>'
        '<span aria-hidden="true">/</span>'
        f'<span>{esc(page["h1"])}</span>'
        "</nav>"
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx + 1, "name": c["name"], "item": c["url"]}
            for idx, c in enumerate(crumbs)
        ],
    }
    return nav_html, ld


def render_action_strip(items: list[tuple[str, str, str]]) -> str:
    chips = []
    for href, title, sub in items:
        chips.append(
            f'<a class="dzh-action-chip" href="{esc(href)}">'
            f"<strong>{esc(title)}</strong>"
            f"<span>{esc(sub)}</span>"
            "</a>"
        )
    return f'<div class="dzh-action-strip" aria-label="Next step actions">{"".join(chips)}</div>'


def render_related(slugs: list[str]) -> str:
    by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    cards = []
    for s in slugs:
        p = by_slug[s]
        cards.append(
            f'<a class="dzh-related-card" href="{esc(p["url"])}">'
            f'<strong>{esc(p["h1"])}</strong>'
            f'<span>{esc(p["description"])}</span>'
            "</a>"
        )
    return (
        '<section class="dzh-section" aria-label="Related guides">'
        "<h2>Related Drag a Zombie Home Guides</h2>"
        f'<div class="dzh-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in PAGES_DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    mark = img_tag("/assets/drag-a-zombie-home/promo/game-icon.webp", "", loading="eager", cls="dzh-brand-mark")
    return (
        '<header class="dzh-header">'
        '<div class="dzh-header-inner">'
        '<a class="dzh-brand" href="/drag-a-zombie-home/">'
        f"{mark}"
        '<span class="dzh-brand-text">'
        f'<span class="dzh-brand-title">{esc(PAGES_DATA["brand_title"])}</span>'
        f'<span class="dzh-brand-sub">{esc(PAGES_DATA["subtitle"])}</span>'
        "</span>"
        "</a>"
        '<button type="button" id="dzh-menu-btn" class="dzh-menu-btn" aria-expanded="false" aria-controls="dzh-primary-nav">Menu</button>'
        f'<nav id="dzh-primary-nav" class="dzh-nav" aria-label="Drag a Zombie Home navigation">{"".join(nav_links)}</nav>'
        "</div>"
        "</header>"
    )


def render_footer() -> str:
    # 5 blocks, strictly 15-25 links:
    # Col 2 (Core Guides): 4 links
    # Col 3 (Tools & Updates): 3 links + 3 latest updates = 6 links
    # Col 4 (Official & Community): 2 links
    # Bottom bar: 4 links (About, Contact, Privacy anchor, More games)
    # Total = 16 links (cleanly inside 15-25)
    latest_lis = []
    for upd in PAGES_DATA["latest_updates"]:
        latest_lis.append(
            f'<li><a href="{esc(upd["href"])}">{esc(upd["title"])}</a></li>'
        )
    return (
        '<footer class="site-footer">'
        '<div class="dzh-footer-grid">'
        '<div class="dzh-footer-col">'
        f'<h2>{esc(PAGES_DATA["brand_title"])} Guide Hub</h2>'
        "<p>Independent Roblox combat, pen income, weapon skills, and Rebirth reference hosted on Heartopia.Life.</p>"
        f'<p>Unofficial fan guide. Not affiliated with {esc(PAGES_DATA["developer"])} or Roblox Corporation. Data checked {esc(PAGES_DATA["updated_long"])}.</p>'
        "</div>"
        '<div class="dzh-footer-col">'
        "<h3>Core Guides</h3>"
        "<ul>"
        '<li><a href="/drag-a-zombie-home/">Hub Overview</a></li>'
        '<li><a href="/drag-a-zombie-home/beginner-guide/">Beginner Guide &amp; Controls</a></li>'
        '<li><a href="/drag-a-zombie-home/weapons-and-perks/">Weapons, Skills &amp; Perks</a></li>'
        '<li><a href="/drag-a-zombie-home/zombies-and-zones/">Zones, Zombies &amp; Pen Slots</a></li>'
        "</ul>"
        "</div>"
        '<div class="dzh-footer-col">'
        "<h3>Tools &amp; Updates</h3>"
        "<ul>"
        '<li><a href="/drag-a-zombie-home/rebirth-calculator/">Rebirth Income Calculator</a></li>'
        '<li><a href="/drag-a-zombie-home/codes-and-lost-presents/">Codes Status &amp; Lost Presents</a></li>'
        '<li><a href="/drag-a-zombie-home/weapons-and-perks/?cat=perk#gear-database">All 7 Shop Perks</a></li>'
        f'{"".join(latest_lis)}'
        "</ul>"
        "</div>"
        '<div class="dzh-footer-col">'
        "<h3>Official Links</h3>"
        "<ul>"
        f'<li><a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play Drag a Zombie Home on Roblox</a></li>'
        f'<li><a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Press Cult Official Roblox Group</a></li>'
        "</ul>"
        f'<p>Current build: {esc(PAGES_DATA["version_label"])}</p>'
        "</div>"
        "</div>"
        '<div class="dzh-footer-bottom">'
        '<div class="dzh-footer-legal">'
        '<a href="/drag-a-zombie-home/about/">About This Hub</a>'
        '<a href="/drag-a-zombie-home/contact/">Contact Editors</a>'
        '<a href="/privacy/#drag-a-zombie-home">Privacy Policy</a>'
        '<a href="/#more-games">More games</a>'
        "</div>"
        "<span>Heartopia.Life · Unofficial Fan Guide</span>"
        "</div>"
        "</footer>"
    )


def wrap_page(
    page: dict,
    main_html: str,
    *,
    json_lds: list[dict],
    is_hub: bool = False,
) -> str:
    theme_v = asset_ver("/assets/drag-a-zombie-home/theme.css")
    app_v = asset_ver("/assets/drag-a-zombie-home/app.js")
    extra_css = ""
    if is_hub:
        hub_v = asset_ver("/assets/drag-a-zombie-home/hub.css")
        extra_css = f'\n<link rel="stylesheet" href="/assets/drag-a-zombie-home/hub.css?v={hub_v}">'

    is_plain = bool(page.get("plain"))
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_ad_units = "" if is_plain else f"\n{AD_UNITS}"
    body_classes = "dzh-theme dzh-hub" if is_hub else "dzh-theme dzh-guide"

    ld_tags = "\n".join(
        f'<script type="application/ld+json">{json_ld_dump(obj)}</script>'
        for obj in json_lds
    )

    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(page["title"])}</title>
<meta name="description" content="{esc(page["description"])}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(page["title"])}">
<meta property="og:description" content="{esc(page["description"])}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_img)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/assets/drag-a-zombie-home/theme.css?v={theme_v}">{extra_css}
{head_scripts}
{ld_tags}
</head>
<body class="{body_classes}" data-format="{esc(page["format"])}">
<a class="dzh-skip" href="#main-content">Skip to main content</a>
{render_header(page["slug"])}
{main_html}
{render_footer()}
<script defer src="/assets/drag-a-zombie-home/app.js?v={app_v}"></script>{body_ad_units}
</body>
</html>
"""
    return html.replace("\r\n", "\n")


def build_hub(page: dict) -> str:
    s = PAGES_DATA["stats_snapshot"]
    featured_cards = [c for c in PAGES_DATA["hub_cards"] if c.get("featured")]
    secondary_cards = [c for c in PAGES_DATA["hub_cards"] if not c.get("featured")]

    def render_card(c: dict, featured: bool) -> str:
        cls = "dzh-entry-card is-featured" if featured else "dzh-entry-card"
        ic = img_tag(c["icon"], "", loading="eager" if featured else "lazy", cls="dzh-entry-icon")
        return (
            f'<a class="{cls}" href="{esc(c["href"])}">'
            f"{ic}"
            '<span class="dzh-entry-body">'
            f'<span class="dzh-entry-badge">{esc(c["badge"])}</span>'
            f'<span class="dzh-entry-title">{esc(c["title"])}</span>'
            f'<span class="dzh-entry-desc">{esc(c["desc"])}</span>'
            "</span>"
            "</a>"
        )

    updates_html = "".join(
        '<article class="dzh-update-item">'
        f'<span class="dzh-update-date">{esc(u["date"])}</span>'
        f'<a href="{esc(u["href"])}">{esc(u["title"])}</a>'
        f'<p>{esc(u["summary"])}</p>'
        "</article>"
        for u in PAGES_DATA["latest_updates"]
    )

    faq_html, faq_ld = render_faq(PAGES_DATA["home_faq"])
    hero_img = img_tag(
        "/assets/drag-a-zombie-home/promo/hero-winter-drag.webp",
        "Drag a Zombie Home Roblox winter plaza with a greatsword player dragging a $1,000/s Santa-hat zombie past the Christmas tree and shop",
        loading="eager",
        cls="dzh-hero-art",
    )

    main_html = f"""<main id="main-content" class="dzh-hub-main">
<section class="dzh-hero-band">
  <div class="dzh-hero-inner">
    <div class="dzh-hero-copy">
      <div class="dzh-status-pills">
        <span class="dzh-pill dzh-pill-live">Roblox · Free-to-Play</span>
        <span class="dzh-pill dzh-pill-neutral">Updated {esc(PAGES_DATA["updated_long"])}</span>
        <span class="dzh-pill dzh-pill-neutral">Unofficial Fan Wiki</span>
      </div>
      <h1>{esc(page["h1"])}</h1>
      <p class="dzh-hero-lead">Knock zombies out with combo skills, drag them home before they wake up, and stack your pen from $2/s starters to $1.2M Rebirth 1, Lv. 13 Gate brutes, and $7M Greatsword clears.</p>
      <div class="dzh-hero-ctas">
        <a class="dzh-btn dzh-btn-amber" href="/drag-a-zombie-home/rebirth-calculator/">Open Rebirth Calculator</a>
        <a class="dzh-btn dzh-btn-ghost" href="/drag-a-zombie-home/weapons-and-perks/">Browse Weapons &amp; Perks</a>
      </div>
      <div class="dzh-hero-metrics">
        <div class="dzh-metric-box"><strong>{esc(s["playing"])}</strong><span>Playing snapshot</span></div>
        <div class="dzh-metric-box"><strong>{esc(s["visits"])}</strong><span>Total visits</span></div>
        <div class="dzh-metric-box"><strong>{esc(s["rebirth_1_cash"])}</strong><span>Rebirth 1 cash</span></div>
        <div class="dzh-metric-box"><strong>{esc(s["active_codes"])} Codes (Jan 1)</strong><span>No code box · 15-step event</span></div>
      </div>
    </div>
    <div class="dzh-hero-visual">
      {hero_img}
      <div class="dzh-hero-snapshot">
        <strong>Live Snapshot (Jan 1, 2027):</strong> Press <code>1</code> to draw your weapon before clicking. Rebirth 1 requires <strong>$1.2M + Fatty ($68+/s) + Bruiser ($87+/s)</strong>. No code box exists yet—grab the free Santa Hat at 15 presents in Lost Presents.
      </div>
    </div>
  </div>
</section>

<div class="dzh-hub-wrap">
  <section class="dzh-entries-block" data-hub-entries="1">
    <div class="dzh-block-head">
      <h2>Start With Your Current Goal</h2>
      <p>Every guide and interactive tool currently live in this Drag a Zombie Home hub.</p>
    </div>
    <div class="dzh-featured-row">
      {"".join(render_card(c, True) for c in featured_cards)}
    </div>
    <div class="dzh-secondary-grid">
      {"".join(render_card(c, False) for c in secondary_cards)}
    </div>
  </section>

  <div id="heartopia_in_content" class="dzh-ad-slot"></div>

  <section class="dzh-section">
    <h2>Quick-Reference Meta Snapshot</h2>
    <p>Key progression thresholds cross-checked against the January 1, 2027 (01:05 UTC) Press Cult update, official Roblox Game Passes API, and live gameplay footage.</p>
    <div class="dzh-preview-grid">
      <div class="dzh-preview-card">
        <h3>Rebirth 1 Checklist</h3>
        <ul>
          <li><strong>Cash:</strong> $1,200,000 banked</li>
          <li><strong>Fatty:</strong> $68+/s in Misty Forest</li>
          <li><strong>Bruiser:</strong> $87+/s in Misty Forest</li>
          <li><strong>Rewards:</strong> 2x Cash, 2x XP, +1 Pen Slot, 5x XP Rush to Lv. 22</li>
        </ul>
        <a href="/drag-a-zombie-home/rebirth-calculator/?preset=rebirth-1-ready">Load Rebirth 1 preset</a>
      </div>
      <div class="dzh-preview-card">
        <h3>Recommended Weapon Order</h3>
        <ul>
          <li><strong>Starter:</strong> Knuckles + Leaping Kick ($900)</li>
          <li><strong>First Buy:</strong> Dagger ($40,000) for Fatty &amp; Bruiser</li>
          <li><strong>Mid-Late:</strong> Katana skills ($100K-$400K) + Long Dash ($200K)</li>
          <li><strong>Endgame:</strong> Greatsword ($7,000,000) + Drag 2 ($5,000,000)</li>
        </ul>
        <a href="/drag-a-zombie-home/weapons-and-perks/?cat=weapon#gear-database">Filter all 5 weapons</a>
      </div>
      <div class="dzh-preview-card">
        <h3>Codes &amp; Lost Presents Status</h3>
        <ul>
          <li><strong>Working Codes:</strong> 0 (no redemption menu exists)</li>
          <li><strong>Free Santa Hat:</strong> 15 presents from forest red sacks</li>
          <li><strong>Daily Quests:</strong> 450 presents/day (35 ice blocks = 270)</li>
          <li><strong>Event Window:</strong> Ends Jan 19, 2027 (22:00 UTC)</li>
        </ul>
        <a href="/drag-a-zombie-home/codes-and-lost-presents/">See all 15 event steps</a>
      </div>
    </div>
  </section>

  <section class="dzh-section">
    <h2>Latest Hub Updates</h2>
    <div class="dzh-updates-grid">
      {updates_html}
    </div>
  </section>

  <div id="heartopia_in_content_2" class="dzh-ad-slot"></div>

  <section class="dzh-section">
    <h2>About Drag a Zombie Home</h2>
    <p><strong>Drag a Zombie Home</strong> is a free-to-play Roblox combat and tycoon simulation developed by <strong>Press Cult</strong> (released December 5, 2026; weekly content updates; up to 12 players per server). Instead of surviving waves, you stun zombies with weapon combos and parries, press <code>G</code> to drag them back to your base pen, and collect passive cash per second to fund stronger weapons, perks, and Rebirths. <a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Launch Drag a Zombie Home on Roblox</a> or check the <a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Press Cult Roblox Group</a> for weekly patch notes.</p>
  </section>

  <div id="heartopia_in_content_3" class="dzh-ad-slot"></div>

  {faq_html}
</div>
</main>"""

    return wrap_page(page, main_html, json_lds=[faq_ld], is_hub=True)


def build_beginner(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faqs = [
        {
            "q": "Why do my clicks do nothing when I walk up to a zombie?",
            "a": "Press 1 on PC or tap your weapon hotbar slot on mobile before attacking. Your character spawns empty-handed, and left-click only swings after a weapon is equipped."
        },
        {
            "q": "How long does a knocked-out zombie stay on the ground?",
            "a": "A downed zombie with stars above its head stays unconscious for roughly one minute before standing back up. Grab it quickly with G and head straight for your pen."
        },
        {
            "q": "Can other players steal a zombie I just knocked down?",
            "a": "You get a short roughly 10-second grab protection window after dealing the knockout blow. After that timer expires, nearby players can press G and take it if you hesitate."
        },
        {
            "q": "How do you exit Shift Lock on PC?",
            "a": "Press Alt or Caps Lock. In Drag a Zombie Home, the Shift key controls sprinting rather than toggling Shift Lock."
        }
    ]
    faq_html, faq_ld = render_faq(faqs)

    ctrl_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(c["key"])}</strong></td>'
        f'<td>{esc(c["action"])}</td><td>{esc(c["note"])}</td></tr>'
        for c in PAGES_DATA["controls"]
    )

    action_strip = render_action_strip([
        ("/drag-a-zombie-home/rebirth-calculator/?preset=starter-pen", "Run Starter Pen Calc", "Check ETA to $40K Dagger"),
        ("/drag-a-zombie-home/weapons-and-perks/", "Weapons & Perks Order", "What to buy after Knuckles"),
        ("/drag-a-zombie-home/zombies-and-zones/?zone=misty-forest#zone-database", "Misty Forest Targets", "Find $68/s Fatty & $87/s Bruiser"),
        ("/drag-a-zombie-home/codes-and-lost-presents/", "Free Santa Hat (15)", "Grab 450 presents/day"),
    ])

    main_html = f"""<main id="main-content" class="dzh-main">
{bc_html}
<div class="dzh-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="dzh-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · {esc(PAGES_DATA["version_label"])}</p>
</div>

<div class="dzh-answer-box">
  <span class="dzh-answer-kicker">First 30 Minutes Playbook</span>
  <ol>
    <li><strong>Draw your weapon first:</strong> Follow the orange floor arrows out of your base and press <code>1</code> to equip Knuckles before left-clicking.</li>
    <li><strong>Fill all 6 starter pen slots immediately:</strong> Knock out small $2-$3.20/s First Forest zombies until stars spin over their heads, press <code>G</code> to grab, walk into your pen, and press <code>G</code> again to release.</li>
    <li><strong>Buy Leaping Kick ($900) before chasing big targets:</strong> Open the central wooden SHOP booth (<code>E</code>) to unlock your <code>T</code> skill so fights finish faster.</li>
    <li><strong>Move into Misty Forest by Level 5:</strong> Level 5 adds a noticeable movement speed boost; replace $2/s starters (hold <code>E</code> in your pen to sell) with $20-$49/s Misty zombies.</li>
    <li><strong>Skip early cosmetic traps and save $40,000 for Dagger:</strong> Hold off on Triple Jump ($15K) until you buy your first real cash weapon, then hunt Fatty ($68+/s) and Bruiser ($87+/s) for <a href="/drag-a-zombie-home/rebirth-calculator/">Rebirth 1</a>.</li>
  </ol>
</div>

{action_strip}

<nav class="dzh-toc" aria-label="On this page">
  <a href="#controls">PC &amp; Mobile Controls</a>
  <a href="#core-loop">Capture &amp; Cash Loop</a>
  <a href="#combat-parry">Parry, Red Telegraphs &amp; Revive</a>
  <a href="#mistakes">5 Beginner Mistakes</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="controls" class="dzh-section">
  <h2>Complete PC &amp; Mobile Controls</h2>
  <p>The nine core combat and menu bindings below come directly from the official Press Cult Roblox experience description, while the <code>1</code> weapon-equip step and <code>Shift</code> sprint distinction reflect in-game gameplay verification. Mobile players use the dedicated right-hand radial skill ring, dodge shield icon, and grab/drop toggle shown in the combat HUD below.</p>
  <div class="dzh-table-wrap">
    <table class="dzh-table">
      <thead>
        <tr>
          <th class="col-nowrap">PC Key</th>
          <th>Action</th>
          <th>Practical Timing Tip</th>
        </tr>
      </thead>
      <tbody>
        {ctrl_rows}
      </tbody>
    </table>
  </div>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/pen-starter-empty.webp", "Drag a Zombie Home starter base showing empty PEN 0/6 wooden gate and opening forest objective", "Every new save starts at PEN 0/6. Follow the orange path toward the forest and press 1 to draw Knuckles.", loading="eager")}
    {figure_frame("/assets/drag-a-zombie-home/frames/mobile-combat-hud.webp", "Drag a Zombie Home mobile touchscreen HUD with radial skill buttons and red ground attack cone", "Mobile HUD layout places dodge, block, and weapon skills on the right cluster while red ground cones warn of heavy swings.")}
  </div>
</section>

<div id="heartopia_in_content" class="dzh-ad-slot"></div>

<section id="core-loop" class="dzh-section">
  <h2>How Catching, Banking &amp; Leveling Work</h2>
  <p>Your passive cash grows every second your pen holds zombies, and you bank accumulated cash by stepping onto the glowing golden circle right outside your wooden fence. You gain player XP both from knocking zombies out and from locking higher-value zombies into your pen—each level increases base power and health, with extra movement speed arriving at Level 5.</p>
  <ul>
    <li><strong>Watch the ~60-second wake-up timer:</strong> Once stars appear over a zombie, press <code>G</code> right away. Leaving a stunned zombie unattended lets it stand back up at partial health.</li>
    <li><strong>Use your 10-second grab protection:</strong> Dealing the finishing hit reserves grab priority for about 10 seconds so nearby players cannot instantly snatch your kill, but waiting too long opens it to anyone.</li>
    <li><strong>Swap weak earners often:</strong> Walk up to a low-$2/s zombie inside your pen and hold <code>E</code> to sell it once your slots hit 6/6. One Misty Forest Bruiser ($87+/s) out-earns more than 25 starter forest zombies.</li>
    <li><strong>Memorize your base landmark:</strong> Every server assigns up to 12 players around the plaza and upper ledges. Note whether your pen sits near the Santa sleigh, central shop signpost, or upper trampoline ladder so you never waste drag time searching.</li>
  </ul>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/pen-full-income.webp", "Full 6/6 zombie pen earning $178/s with golden $18.6K cash collection pad and Q F R T Z X HUD", "A full 6/6 pen generates cash continuously while you hunt. Step onto the golden pad to bank earnings.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/cash-pad-collect.webp", "Player standing on the golden cash collection circle outside PEN 1/6 in Drag a Zombie Home", "Bank your cash pad before heading into deeper zones—you never lose banked cash or penned zombies on defeat.")}
  </div>
</section>

<section id="combat-parry" class="dzh-section">
  <h2>Combat Survival: Parrying, Red Cones &amp; Self-Revive</h2>
  <p>Misty Forest brutes and Level 13 elites regenerate health rapidly if you run away mid-fight, and heavy strikes can knock out under-leveled players in two hits. Winning cleanly comes down to four habits:</p>
  <ol>
    <li><strong>Dash out of red ground telegraphs:</strong> Whenever a heavy zombie paints a bright red cone or circle on the snow, press <code>Q</code> (Dash) or <code>Ctrl/C</code> (Slide) sideways rather than trading hits.</li>
    <li><strong>Tap F right before impact to Perfect Parry:</strong> Holding block absorbs chip damage, but tapping <code>F</code> right as a melee swing connects triggers a parry that halts the zombie's chain.</li>
    <li><strong>Pull targets 1v1 behind trees or walls:</strong> Fighting inside a crowd triggers third-party aggro from Venom Spitters and stray walkers. Bait one Fatty or Bruiser toward the outer edge before burning <code>R/T/Z/X</code>.</li>
    <li><strong>Click hearts to self-revive (zero pen loss):</strong> Health regenerates automatically after roughly 10 seconds out of combat. If dropped to 0 HP, rapidly click the on-screen hearts to stand up (or have a friend hold <code>E</code>). Even if you give up and wake up at home, every zombie locked in your pen remains untouched.</li>
  </ol>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/boss-red-telegraph.webp", "Forest combat against a giant zombie showing a wide red ground attack telegraph arc", "Step or dash (Q) outside the red ground arc before committing your R/T/Z/X skill rotation.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/signpost-shop-misty.webp", "Winter plaza signpost pointing to SHOP and MY BASE in front of the Misty Forest entrance", "Follow the wooden signpost straight out from SHOP and MY BASE to reach Misty Forest as soon as you win fights reliably.")}
  </div>
</section>

<div id="heartopia_in_content_2" class="dzh-ad-slot"></div>

<section id="mistakes" class="dzh-section">
  <h2>5 Common Beginner Mistakes to Avoid</h2>
  <ul>
    <li><strong>Buying Triple Jump ($15K) before your first weapon:</strong> Movement perks feel fun, but saving to $40,000 for Dagger speeds up Fatty and Bruiser kills far more than an extra jump.</li>
    <li><strong>Hauling heavy zombies on your first 5 minutes:</strong> Heavy zombies slow your walk speed dramatically. Fill slots 1-6 with quick, light zombies first, then upgrade one slot at a time.</li>
    <li><strong>Buying the $4,000,000 pen slot before Rebirth 1:</strong> Cash pen slots wipe or delay your $1.2M Rebirth 1 spike. Always Rebirth first for permanent 2x cash, 2x XP, and +1 permanent pen slot.</li>
    <li><strong>Forgetting that switching weapons changes skills:</strong> Unlocking all four Knuckles skills does not transfer to Dagger or Katana. Stop upgrading starter skills once you can afford your next weapon tier.</li>
    <li><strong>Ignoring daily Lost Presents quests:</strong> Breaking 35 ice blocks on the forest walls as you walk past pays 270 presents toward free cosmetics and the Santa Hat (15 presents). See the <a href="/drag-a-zombie-home/codes-and-lost-presents/">Codes &amp; Lost Presents guide</a>.</li>
  </ul>
</section>

<div id="heartopia_in_content_3" class="dzh-ad-slot"></div>

{faq_html}
{render_related(["weapons-and-perks", "zombies-and-zones", "rebirth-calculator"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_weapons(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    items = PAGES_DATA["weapons_and_perks"]

    rows_html = []
    for idx, it in enumerate(items):
        tier_cls = f'dzh-badge dzh-badge-{it["tier"].lower()}'
        row_icon = (
            "/assets/drag-a-zombie-home/icons/heavy-blade.webp"
            if it["category"] == "weapon"
            else "/assets/drag-a-zombie-home/icons/shop-booth.webp"
        )
        rows_html.append(
            f'<tr data-row="1" data-idx="{idx}" data-cat="{esc(it["category"])}" data-num="{it["cost_num"]}">'
            f'<td><span class="dzh-cell-entity">{img_tag(row_icon, "", cls="dzh-row-icon")}<strong>{esc(it["name"])}</strong></span></td>'
            f'<td class="col-nowrap">{esc(it["cat_label"])}</td>'
            f'<td class="col-nowrap">{esc(it["cost_text"])}</td>'
            f'<td class="col-nowrap"><span class="{tier_cls}">Tier {esc(it["tier"])}</span></td>'
            f'<td>{esc(it["skills_or_effect"])}</td>'
            f'<td>{esc(it["notes"])}</td>'
            "</tr>"
        )

    faqs = [
        {
            "q": "What is the best weapon to buy first in Drag a Zombie Home?",
            "a": "Buy Dagger ($40,000) as your first cash weapon. It outpaces Knuckles quickly enough to solo Misty Forest Fatty ($68+/s) and Bruiser ($87+/s) zombies without waiting hours AFK."
        },
        {
            "q": "Do weapon skills transfer when you buy a new weapon?",
            "a": "No. Each weapon has its own separate R, T, Z, and X skill tree purchased in the shop. Switching from Knuckles to Dagger or Katana requires unlocking the new weapon's skills."
        },
        {
            "q": "Which perks should you buy first?",
            "a": "Prioritize Long Dash ($200,000) for dodging red AoE cones and cutting drag times, then Second Wind for safe deep-zone fights, and Drag 2 Zombies ($5,000,000) after Rebirth 1."
        },
        {
            "q": "Do you keep weapons after a Rebirth?",
            "a": "Cash-bought weapons reset when you Rebirth, so do not buy a $7,000,000 Greatsword right before hitting Rebirth 1. Optional Robux passes such as 2ND WEAPON SLOT (149 R$), x2 Money (199 R$), +2 Pen Slots (49 R$), and FAST TELEPORT (149 R$) persist permanently—while EARLY ACCESS (199 R$) rotates to whichever new weapon is unreleased."
        }
    ]
    faq_html, faq_ld = render_faq(faqs)

    gp_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>{esc(gp["name"])}</strong></td>'
        f'<td class="col-nowrap"><strong>{gp["price_robux"]} R$</strong></td>'
        f'<td class="col-nowrap">{esc(gp["updated"])}</td>'
        f'<td>{esc(gp["effect"])}</td>'
        f'<td>{esc(gp["priority"])}</td></tr>'
        for gp in PAGES_DATA["official_gamepasses"]
    )
    gp_total = sum(gp["price_robux"] for gp in PAGES_DATA["official_gamepasses"])

    action_strip = render_action_strip([
        ("/drag-a-zombie-home/rebirth-calculator/?preset=misty-grind", "Calc Time to $40K / $7M", "Estimate weapon farm ETA"),
        ("/drag-a-zombie-home/zombies-and-zones/", "Match Weapons to Zones", "See Lv. 13 & Lv. 33 targets"),
        ("/drag-a-zombie-home/beginner-guide/#controls", "R/T/Z/X Skill Controls", "Combo & parry timing"),
        ("/drag-a-zombie-home/codes-and-lost-presents/", "Codes & Free Event Gear", "Check 0-code status & gifts"),
    ])

    main_html = f"""<main id="main-content" class="dzh-main">
{bc_html}
<div class="dzh-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="dzh-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Community-Reported Rankings &amp; Live Shop Costs</p>
</div>

<div class="dzh-answer-box">
  <span class="dzh-answer-kicker">Recommended Weapon &amp; Perk Progression</span>
  <p>Recommended upgrade path based on live shop prices observed on January 1, 2027: <strong>Knuckles + Leaping Kick ($900)</strong> &rarr; <strong>Dagger ($40,000)</strong> &rarr; <strong>Rebirth 1 ($1.2M)</strong> &rarr; <strong>Katana (skills $100K-$400K) + Long Dash ($200K)</strong> &rarr; <strong>Greatsword ($7,000,000) + Drag 2 Zombies ($5,000,000)</strong>. Search or filter all {len(items)} verified weapons and perks below.</p>
</div>

{action_strip}

<section id="gear-database" class="dzh-section">
  <h2>Filterable Weapons &amp; Perks Database ({len(items)} Entries)</h2>
  <p>Community-reported rankings reflect farming speed across Misty Forest, Level 13 Gate, and Level 33 Sky Islands. Use the filter controls below or share a filtered view via URL.</p>
  <div class="dzh-controls">
    <div class="dzh-field">
      <label for="gear-search">Search weapon, skill, or perk</label>
      <input id="gear-search" type="search" placeholder="e.g. Katana, Long Dash, $40,000, Counter">
    </div>
    <div class="dzh-field">
      <label for="gear-cat">Category</label>
      <select id="gear-cat">
        <option value="all">All Weapons &amp; Perks ({len(items)})</option>
        <option value="weapon">Weapons Only (5)</option>
        <option value="perk">Shop Perks Only (7)</option>
      </select>
    </div>
    <div class="dzh-field">
      <label for="gear-sort">Sort order</label>
      <select id="gear-sort">
        <option value="default">Progression order</option>
        <option value="num-asc">Cost: Lowest first</option>
        <option value="num-desc">Cost: Highest first</option>
      </select>
    </div>
  </div>
  <div class="dzh-status-bar">
    <span id="gear-count" aria-live="polite">Showing {len(items)} of {len(items)} entries</span>
    <div class="dzh-btn-row" style="margin:0;">
      <button type="button" id="gear-reset" class="dzh-btn dzh-btn-ghost">Reset Filters</button>
      <button type="button" id="gear-share" class="dzh-btn dzh-btn-primary">Copy Share Link</button>
    </div>
  </div>
  <div class="dzh-table-wrap">
    <table id="gear-table" class="dzh-table">
      <thead>
        <tr>
          <th>Name</th>
          <th class="col-nowrap">Type</th>
          <th class="col-nowrap">Cost</th>
          <th class="col-nowrap">Tier</th>
          <th>Skills / Effect</th>
          <th>When to Buy</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
  </div>
  <p id="gear-empty" hidden>No weapons or perks match your current search. Clear the filter or click Reset Filters to view all {len(items)} entries.</p>
</section>

<div id="heartopia_in_content" class="dzh-ad-slot"></div>

<section id="weapon-breakdown" class="dzh-section">
  <h2>Weapon Skill Trees &amp; Upgrade Path</h2>
  <h3>1. Knuckles (Starter) &rarr; Dagger ($40,000)</h3>
  <p>Knuckles gives you <code>R</code> Spinning Kick out of the box, <code>T</code> Leaping Kick at $900, <code>Z</code> Suplex stun, and a $12,000 <code>X</code> finisher on an 8-second cooldown. Buy Leaping Kick ($900) immediately, then save straight for <strong>Dagger ($40,000)</strong> instead of sinking $12,000 into the final Knuckles slot. Dagger's fast swings and Viper's Trick ($100K) / Barrage skills give you the burst needed to isolate Misty Forest Fatties and Bruisers.</p>

  <h3>2. Katana vs. Greatsword ($7,000,000)</h3>
  <p>Katana shines in mid-to-late 1v1 duels behind the Level 13 Gate thanks to its three-tier skill ladder: <code>Z</code> Dash Slash ($100,000), <code>T</code> <strong>Swift Assault</strong> ($175,000), and <code>X</code> <strong>Blade Counter</strong> ($400,000). Once your post-Rebirth pen clears $1,000+/s, save $7,000,000 for <strong>Greatsword</strong> (featuring heavy cleaves like <strong>Landsplitter</strong>) to melt 2,000+ HP Level 13 and Level 33 elites. Because weekly Press Cult balance updates occasionally shift mid-tier shop pricing, always confirm the live shop tag before resetting cash.</p>

  <h3>3. Early Access Pass (199 R$) &amp; 2nd Weapon Slot (149 R$)</h3>
  <p>The optional <strong>EARLY ACCESS</strong> pass (199 Robux) lets you test every upcoming weapon and its finished skills before public release (such as the Heavy Axe with ranged throws and 35 light / 111 crit hits). Per the official Roblox store description, once a weapon releases publicly you buy and upgrade it like everyone else while your pass moves on to the next unreleased weapon. Pairing it with <strong>2ND WEAPON SLOT</strong> (149 Robux) lets you carry two weapons simultaneously and swap with keys <code>1</code> and <code>2</code> to chain skills across both trees.</p>

  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/shop-plaza-winter.webp", "Central winter plaza SHOP wooden booth beside the decorated tree in Drag a Zombie Home", "Press E at the wooden SHOP booth in the central plaza to purchase weapons, individual R/T/Z/X skills, and Perks.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/katana-ice-crystal.webp", "Player wielding Katana with full Q F R Z T X ability bar next to a winter ice block", "Fully unlocked Katana fills all four weapon skill slots (R, Z, T, X) alongside Q Dash and F Parry.")}
  </div>
</section>

<div id="heartopia_in_content_2" class="dzh-ad-slot"></div>

<section id="perks-priority" class="dzh-section">
  <h2>Perks Priority &amp; Important Limitations</h2>
  <ol>
    <li><strong>Long Dash ($200,000) — Buy First in Mid-Game:</strong> Extends your <code>Q</code> dash distance, doubling as both an escape tool against Venom Spitters and a faster haul-home dash-hop.</li>
    <li><strong>Second Wind — Safety Net for Solo Farming:</strong> Grants an extra recovery every 3 minutes when knocked down, preventing a stray hit from resetting a high-HP elite fight.</li>
    <li><strong>Drag 2 Zombies ($5,000,000) — Endgame Multiplier:</strong> Halves round-trip walking time from Level 13 Gate and Level 33 Sky Islands once your income scales after Rebirth 1.</li>
    <li><strong>Triple Jump ($15K) &amp; Zombie Throw ($75K) — Mobility Convenience:</strong> Helpful for hopping logs, clearing cliffs, and throwing stunned zombies past aggressive packs, but never delay your $40K Dagger for them.</li>
    <li><strong>Teleport Home (Return Home) &amp; FAST TELEPORT (149 R$) — Know the Limit:</strong> The base <code>TELEPORT HOME</code> perk sold in the in-game shop teleports you back to base on a <strong>5-minute cooldown</strong> when empty-handed, and <strong>does not work while dragging a zombie</strong>. Press Cult's January 1, 2027 update refreshed the optional <strong>FAST TELEPORT</strong> pass (149 Robux), which permanently cuts that recharge in half to <strong>2.5 minutes</strong>—you still must buy <code>TELEPORT HOME</code> in the shop first and still must walk or dash-hop captured zombies home.</li>
  </ol>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/boss-red-telegraph.webp", "Heavy zombie ground attack telegraph cone during forest melee combat", "Long Dash ($200,000) clears wide red attack cones in a single Q press.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/snowy-zone-drag.webp", "Player carrying a large red brute zombie across the upper snowy zone bridge with expanded skill HUD", "Once you unlock Drag 2 Zombies ($5M) and expanded slots, high-zone hauls scale your cash per hour dramatically.")}
  </div>
</section>

<section id="game-passes" class="dzh-section">
  <h2>Official Roblox Game Passes ({len(PAGES_DATA["official_gamepasses"])} Passes · {gp_total} R$ Total)</h2>
  <p>Verified directly from the official Roblox Game Passes API on January 1, 2027 (following the 00:56 UTC <strong>FAST TELEPORT</strong> refresh and 01:05 UTC experience update). None of these passes are required to reach Rebirth 1 or Level 33 Sky Islands.</p>
  <div class="dzh-table-wrap">
    <table class="dzh-table">
      <thead>
        <tr>
          <th class="col-nowrap">Game Pass</th>
          <th class="col-nowrap">Price</th>
          <th class="col-nowrap">Last Updated</th>
          <th>Official Effect</th>
          <th>Value Take</th>
        </tr>
      </thead>
      <tbody>
        {gp_rows}
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content_3" class="dzh-ad-slot"></div>

{faq_html}
{render_related(["rebirth-calculator", "zombies-and-zones", "beginner-guide"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_zones(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    zombies = PAGES_DATA["zones_and_zombies"]

    z_rows = []
    zone_icons = {
        "first-forest": "/assets/drag-a-zombie-home/icons/home-sign.webp",
        "misty-forest": "/assets/drag-a-zombie-home/icons/zone-signpost.webp",
        "level-13-gate": "/assets/drag-a-zombie-home/icons/pen-cash.webp",
        "level-33-sky": "/assets/drag-a-zombie-home/icons/heavy-blade.webp",
    }
    for idx, z in enumerate(zombies):
        z_ic = zone_icons.get(z["zone"], "/assets/drag-a-zombie-home/icons/zone-signpost.webp")
        z_rows.append(
            f'<tr data-row="1" data-idx="{idx}" data-cat="{esc(z["zone"])}" data-num="{z["income_min"]}">'
            f'<td class="col-nowrap"><span class="dzh-cell-entity">{img_tag(z_ic, "", cls="dzh-row-icon")}<strong>{esc(z["zone_label"])}</strong></span></td>'
            f'<td class="col-nowrap">{esc(z["req_level"])}</td>'
            f'<td><strong>{esc(z["zombie_name"])}</strong></td>'
            f'<td class="col-nowrap"><strong>{esc(z["income_text"])}</strong></td>'
            f'<td>{esc(z["role"])}</td>'
            f'<td>{esc(z["combat_note"])}</td>'
            "</tr>"
        )

    pen_rows = "".join(
        f'<tr><td><strong>{esc(p["tier"])}</strong></td>'
        f'<td class="col-nowrap">{esc(p["slots"])}</td>'
        f'<td class="col-nowrap">{esc(p["cost"])}</td>'
        f'<td>{esc(p["how"])}</td></tr>'
        for p in PAGES_DATA["pen_upgrades"]
    )

    faqs = [
        {
            "q": "How do you unlock the gate after Misty Forest?",
            "a": "Reach player Level 13 to pass through the Level 13 Gate into the upper snowy zone where zombies jump from $150/s to over $3,100/s."
        },
        {
            "q": "What level do you need for Sky Islands?",
            "a": "You must reach Level 33 to pass through the Level 33 Gate leading toward Sky Islands and endgame $10,000-$30,000+/s targets."
        },
        {
            "q": "Where do Fatty and Bruiser spawn for Rebirth 1?",
            "a": "Both Fatty ($68+/s) and Bruiser ($87-$110/s) spawn in Misty Forest, the second zone directly beyond the central shop signpost."
        },
        {
            "q": "How do you level up faster to reach Level 13?",
            "a": "Knock out Misty Forest zombies and haul fresh higher-paying captures into your pen. Both defeating enemies and banking stronger captures grant XP—and after Rebirth 1, 5x XP Rush carries you to Level 22 in minutes."
        }
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/drag-a-zombie-home/rebirth-calculator/?preset=lv13-push", "Calc Lv.13 Gate Income", "Simulate $1,450/s -> $7M"),
        ("/drag-a-zombie-home/weapons-and-perks/?cat=weapon#gear-database", "Gear for Lv.13 & Lv.33", "Compare Katana vs Greatsword"),
        ("/drag-a-zombie-home/beginner-guide/#combat-parry", "Avoid Venom Spitters", "1v1 pull & parry tactics"),
        ("/drag-a-zombie-home/codes-and-lost-presents/", "Wall Ice Blocks Route", "Farm 270 presents while hunting"),
    ])

    main_html = f"""<main id="main-content" class="dzh-main">
{bc_html}
<div class="dzh-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="dzh-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Community-Reported Zone &amp; Income Tiers</p>
</div>

<div class="dzh-answer-box">
  <span class="dzh-answer-kicker">Zone Progression Summary</span>
  <p>Move through four major income tiers as fast as your weapon allows: <strong>First Forest ($2-$3.20/s)</strong> &rarr; <strong>Misty Forest ($13-$110/s, Fatty &amp; Bruiser)</strong> &rarr; <strong>Level 13 Gate ($150-$3,100/s, Watcher &amp; Brawler)</strong> &rarr; <strong>Level 33 Gate &amp; Sky Islands ($10,000-$30,000+/s)</strong>. One Misty Bruiser out-earns 25+ starter zombies.</p>
</div>

{action_strip}

<section id="zone-database" class="dzh-section">
  <h2>Searchable Zones &amp; Zombie Income Table ({len(zombies)} Tiers)</h2>
  <p>Filter by zone or sort by minimum $/s income to pinpoint your next upgrade target and Rebirth requirement.</p>
  <div class="dzh-controls">
    <div class="dzh-field">
      <label for="zone-search">Search zombie, zone, or $/s</label>
      <input id="zone-search" type="search" placeholder="e.g. Bruiser, Fatty, Brawler, Level 13">
    </div>
    <div class="dzh-field">
      <label for="zone-filter">Zone filter</label>
      <select id="zone-filter">
        <option value="all">All 4 Zones ({len(zombies)})</option>
        <option value="first-forest">Zone 1: First Forest</option>
        <option value="misty-forest">Zone 2: Misty Forest</option>
        <option value="level-13-gate">Zone 3: Level 13 Gate</option>
        <option value="level-33-sky">Zone 4: Level 33 &amp; Sky Islands</option>
      </select>
    </div>
    <div class="dzh-field">
      <label for="zone-sort">Sort order</label>
      <select id="zone-sort">
        <option value="default">Zone progression order</option>
        <option value="num-asc">Income: Lowest $/s first</option>
        <option value="num-desc">Income: Highest $/s first</option>
      </select>
    </div>
  </div>
  <div class="dzh-status-bar">
    <span id="zone-count" aria-live="polite">Showing {len(zombies)} of {len(zombies)} entries</span>
    <div class="dzh-btn-row" style="margin:0;">
      <button type="button" id="zone-reset" class="dzh-btn dzh-btn-ghost">Reset Filters</button>
      <button type="button" id="zone-share" class="dzh-btn dzh-btn-primary">Copy Share Link</button>
    </div>
  </div>
  <div class="dzh-table-wrap">
    <table id="zone-table" class="dzh-table">
      <thead>
        <tr>
          <th class="col-nowrap">Zone</th>
          <th class="col-nowrap">Unlock</th>
          <th>Zombie Type</th>
          <th class="col-nowrap">Income ($/s)</th>
          <th>Role</th>
          <th>Capture &amp; Combat Notes</th>
        </tr>
      </thead>
      <tbody>
        {"".join(z_rows)}
      </tbody>
    </table>
  </div>
  <p id="zone-empty" hidden>No zones or zombies match that filter. Click Reset Filters to display all {len(zombies)} tiers.</p>
</section>

<div id="heartopia_in_content" class="dzh-ad-slot"></div>

<section id="zone-routes" class="dzh-section">
  <h2>How Each Zone Gate Changes Your Farm</h2>
  <ul>
    <li><strong>Zone 1 &rarr; Zone 2 (Misty Forest):</strong> Walk past the SHOP signpost straight into Misty Forest once you have Leaping Kick ($900) or Dagger ($40K). Prioritize replacing every sub-$10/s zombie first, then keep one <strong>Fatty ($68+/s)</strong> and one <strong>Bruiser ($87+/s)</strong> locked inside your pen for Rebirth 1.</li>
    <li><strong>Zone 3 (Level 13 Gate):</strong> Unlocks automatically once your character hits Level 13. Standard captures jump immediately to $150-$330/s, pushing an 8-9 slot pen past $1,000/s. Watch for the <strong>Watcher</strong> and <strong>Brawler ($690+/s)</strong> targets required for Rebirth 2, and treat red-skull elites ($1,600-$3,100/s) as late-tier duels.</li>
    <li><strong>Zone 4 (Level 33 Gate &amp; Sky Islands):</strong> Requires Level 33. Zombies here scale from $10,000/s up to $30,000+/s (with rare pristine endgame targets worth six figures). Because landing a single capture grants massive XP, teaming up with a high-level server friend to knock one down can jump you dozens of levels in one trip.</li>
  </ul>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/signpost-shop-misty.webp", "Wooden signpost directing players from MY BASE and SHOP straight into Misty Forest", "Use the SHOP and MY BASE signpost to orient straight toward the Misty Forest entrance.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/snowy-zone-drag.webp", "Dragging a heavy red brute across the snowy bridge in an unlocked high-level zone", "High-zone brutes weigh more and hit harder—dash-hop with Long Dash ($200K) on the long haul home.")}
  </div>
</section>

<div id="heartopia_in_content_2" class="dzh-ad-slot"></div>

<section id="pen-slots" class="dzh-section">
  <h2>Pen Capacity Upgrade Costs &amp; Best Timing</h2>
  <p>Expanding your pen only pays off when every existing slot already holds a strong earner. If your weakest zombie still makes $5/s, selling and replacing it with a $90/s Bruiser adds +$85/s for free—far better than paying $120,000 for slot 9 early.</p>
  <div class="dzh-table-wrap">
    <table class="dzh-table">
      <thead>
        <tr>
          <th>Upgrade Tier</th>
          <th class="col-nowrap">Capacity</th>
          <th class="col-nowrap">Cost</th>
          <th>Recommendation</th>
        </tr>
      </thead>
      <tbody>
        {pen_rows}
      </tbody>
    </table>
  </div>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/pen-starter-empty.webp", "Starter PEN 0/6 wooden enclosure sign", "Default pens start at 6 slots; hold E next to weak zombies to clear room.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/santa-sleigh-drag.webp", "Dragging a stunned Fatty zombie past Santa sleigh toward the home pen", "Verify stars above a downed Fatty before grabbing with G and hauling back to your fence.")}
  </div>
</section>

<div id="heartopia_in_content_3" class="dzh-ad-slot"></div>

{faq_html}
{render_related(["rebirth-calculator", "weapons-and-perks", "beginner-guide"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_rebirth(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    faqs = [
        {
            "q": "Should you Rebirth immediately at $1.2M or save for a $4M pen slot first?",
            "a": "Rebirth immediately once you hold $1.2M, a Fatty ($68+/s), and a Bruiser ($87+/s). Rebirth 1 permanently doubles all cash and XP, adds +1 pen slot, and grants 5x XP Rush until Level 22, letting you rebuild past Level 13 in minutes."
        },
        {
            "q": "What do you lose when you Rebirth in Drag a Zombie Home?",
            "a": "You reset your character level, current cash, cash-bought weapons, and zombies currently inside your pen. You keep your permanent Rebirth multipliers, +1 permanent pen slot per Rebirth, event cosmetics, and optional Robux passes."
        },
        {
            "q": "Why did my Bruiser or Brawler not count for Rebirth?",
            "a": "Check the exact $/s threshold floating over the zombie before dragging it home. Rebirth 1 requires a Fatty paying at least $68/s and a Bruiser paying at least $87/s; Rebirth 2 requires a Watcher plus a Brawler paying $690+/s."
        },
        {
            "q": "Does the Rebirth calculator save my data or use cookies?",
            "a": "No. The calculator runs 100% locally in your browser with zero local storage and zero cookies. Clicking Copy Share Link encodes only your calculator numbers into the URL query string."
        }
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/drag-a-zombie-home/zombies-and-zones/?zone=misty-forest#zone-database", "Find Fatty & Bruiser", "Zone 2 Rebirth 1 spawns"),
        ("/drag-a-zombie-home/zombies-and-zones/?zone=level-13-gate#zone-database", "Find Watcher & Brawler", "Zone 3 Rebirth 2 targets"),
        ("/drag-a-zombie-home/weapons-and-perks/", "Post-Rebirth Weapons", "When to buy $7M Greatsword"),
        ("/drag-a-zombie-home/codes-and-lost-presents/", "Codes & Free Event", "Keep event cosmetics on Rebirth"),
    ])

    main_html = f"""<main id="main-content" class="dzh-main">
{bc_html}
<div class="dzh-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="dzh-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · Zero-Storage Shareable Tool</p>
</div>

<div class="dzh-answer-box">
  <span class="dzh-answer-kicker">Rebirth 1 Verified Requirements</span>
  <p>To trigger <strong>Rebirth 1</strong>, you need <strong>$1,200,000 cash</strong> plus one <strong>Fatty ($68+/s)</strong> and one <strong>Bruiser ($87+/s)</strong> from Misty Forest. Rebirthing grants permanent <strong>2x Money</strong>, <strong>2x XP</strong>, <strong>+1 Pen Slot</strong>, and a <strong>5x XP Rush until Level 22</strong> while resetting your level, cash, cash-bought weapons, and penned zombies.</p>
</div>

{action_strip}

<section id="dzh-rebirth-calc" class="dzh-section">
  <h2>Interactive Rebirth &amp; Milestone Income Calculator</h2>
  <p>Pick a preset matching your stage or type your current pen $/s and cash. Enter your <strong>unboosted base $/s</strong> to model Rebirth and 2x Cash Gamepass multipliers—or if your overhead pen sign already displays boosted earnings, leave both multiplier dropdowns at <strong>1x</strong> so you do not double-count. Click <strong>Copy Share Link</strong> to bookmark or share your setup with zero cookies or local storage.</p>

  <div class="dzh-btn-row" aria-label="Calculator presets">
    <button type="button" class="dzh-btn dzh-btn-ghost" data-preset="starter-pen">Starter Pen ($18/s)</button>
    <button type="button" class="dzh-btn dzh-btn-ghost" data-preset="misty-grind">Misty Forest ($220/s)</button>
    <button type="button" class="dzh-btn dzh-btn-ghost" data-preset="rebirth-1-ready">Rebirth 1 Push ($620/s)</button>
    <button type="button" class="dzh-btn dzh-btn-ghost" data-preset="lv13-push">Post-R1 Lv.13 ($1,450/s)</button>
  </div>

  <div class="dzh-controls">
    <div class="dzh-field">
      <label for="calc-income">Pen Income ($/s — base, or use 1x if boosted)</label>
      <input id="calc-income" type="number" min="0" step="1" value="620">
    </div>
    <div class="dzh-field">
      <label for="calc-cash">Current Banked Cash ($)</label>
      <input id="calc-cash" type="number" min="0" step="1000" value="350000">
    </div>
    <div class="dzh-field">
      <label for="calc-target">Primary Milestone Target</label>
      <select id="calc-target">
        <option value="40000">Dagger Weapon ($40,000)</option>
        <option value="120000">Pen Slot 8-&gt;9 ($120,000)</option>
        <option value="200000">Long Dash Perk ($200,000)</option>
        <option value="1200000" selected>Rebirth 1 ($1,200,000)</option>
        <option value="4000000">Pen Slot 9-&gt;10 ($4,000,000)</option>
        <option value="5000000">Drag 2 Zombies ($5,000,000)</option>
        <option value="7000000">Greatsword ($7,000,000)</option>
        <option value="15000000">Rebirth 2 Est. ($15,000,000)</option>
      </select>
    </div>
    <div class="dzh-field">
      <label for="calc-mult">Rebirth Cash Multiplier</label>
      <select id="calc-mult">
        <option value="1" selected>Rebirth 0 (1x Cash)</option>
        <option value="2">Rebirth 1 (2x Cash)</option>
        <option value="3">Rebirth 2 (3x Cash)</option>
      </select>
    </div>
    <div class="dzh-field">
      <label for="calc-pass">Optional x2 Money Pass (199 R$)</label>
      <select id="calc-pass">
        <option value="1" selected>No Pass (1x)</option>
        <option value="2">x2 Money Pass Owned (2x, stacks)</option>
      </select>
    </div>
    <div class="dzh-field" style="justify-content:flex-end;">
      <button type="button" id="calc-share" class="dzh-btn dzh-btn-primary">Copy Share Link</button>
    </div>
  </div>

  <div class="dzh-calc-grid">
    <div class="dzh-stat-card">
      <div class="dzh-stat-label">Effective Rate</div>
      <div id="out-effective-rate" class="dzh-stat-val">$620.0/s</div>
      <div class="dzh-stat-sub">Base $/s &times; Rebirth &times; Pass</div>
    </div>
    <div class="dzh-stat-card">
      <div class="dzh-stat-label">Cash Per Hour</div>
      <div id="out-hourly-cash" class="dzh-stat-val">$2.23M/hr</div>
      <div class="dzh-stat-sub">Active or AFK pen generation</div>
    </div>
    <div class="dzh-stat-card">
      <div class="dzh-stat-label">Time to Selected Target</div>
      <div id="out-target-eta" class="dzh-stat-val">23 min</div>
      <div class="dzh-stat-sub">Updates live as you edit inputs</div>
    </div>
  </div>

  <div class="dzh-callout">
    <strong>Recommendation:</strong> <span id="out-rebirth-verdict">At $620.0/s, $1.2M Rebirth 1 takes 23 min. Rebirthing immediately doubles future base earnings to $1,240/s (plus +1 pen slot and 5x XP Rush to Lv. 22), beating a $4M pen slot purchase.</span>
  </div>

  <h3>All Milestone Wait Times (Auto-Calculated)</h3>
  <div class="dzh-table-wrap">
    <table class="dzh-table">
      <thead>
        <tr>
          <th>Milestone</th>
          <th class="col-nowrap">Total Cost</th>
          <th class="col-nowrap">Cash Needed</th>
          <th class="col-nowrap">Estimated Time</th>
        </tr>
      </thead>
      <tbody id="calc-milestone-body">
        <tr><td>Rebirth 1 Cash Target</td><td class="col-nowrap">$1.20M</td><td class="col-nowrap">$850,000</td><td class="col-nowrap">23 min</td></tr>
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content" class="dzh-ad-slot"></div>

<section id="rebirth-tiers" class="dzh-section">
  <h2>Rebirth 1 vs. Rebirth 2 Requirements &amp; Reset Rules</h2>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/rebirth-req-hud.webp", "In-game HUD banner displaying REBIRTH $1.2M, FATTY, and BRUISER requirements above captured pen zombies", "Live in-game Rebirth 1 tracker confirming the $1.2M cash target alongside Fatty and Bruiser captures.", loading="eager")}
    {figure_frame("/assets/drag-a-zombie-home/frames/pen-full-income.webp", "Full 6/6 zombie pen generating $178/s with $18.6K ready on the golden pad", "Plug your pen $/s into the calculator above (keep multipliers at 1x if your pen sign already includes active boosts).")}
  </div>
  <div class="dzh-table-wrap">
    <table class="dzh-table">
      <thead>
        <tr>
          <th class="col-nowrap">Rebirth</th>
          <th>Cash &amp; Zombie Requirements</th>
          <th>Permanent Rewards Kept</th>
          <th>What Resets</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td class="col-nowrap"><strong>Rebirth 1</strong></td>
          <td>$1,200,000 + Fatty ($68+/s) + Bruiser ($87+/s)</td>
          <td>2x Money forever, 2x XP forever, +1 Pen Slot, 5x XP Rush until Level 22</td>
          <td>Level, current cash, cash-bought weapons, penned zombies</td>
        </tr>
        <tr>
          <td class="col-nowrap"><strong>Rebirth 2</strong></td>
          <td>~$15,000,000 (community-reported) + Watcher + Brawler ($690+/s)</td>
          <td>Higher permanent cash/XP tier (3x), +1 Pen Slot, 5x XP Rush until Level 46</td>
          <td>Level, current cash, cash-bought weapons, penned zombies</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content_2" class="dzh-ad-slot"></div>

<section id="rebirth-recovery" class="dzh-section">
  <h2>Fastest 10-Minute Recovery After Rebirth 1</h2>
  <ol>
    <li><strong>Abuse 5x XP Rush immediately:</strong> Right after resetting to Level 1, defeat 2-3 quick forest zombies to hit Level 5+ speed, then knock down a Fatty or Bruiser to leap straight toward Level 11-13.</li>
    <li><strong>Buy Dagger ($40K) before spending on perks:</strong> With 2x Money active, filling 7 pen slots with Misty zombies funds Dagger in minutes.</li>
    <li><strong>Push through the Level 13 Gate:</strong> Once Level 13 unlocks, grab $150-$330/s zombies to fund Katana skills, Long Dash ($200K), and save toward Greatsword ($7M) or Rebirth 2.</li>
  </ol>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/cash-pad-collect.webp", "Collecting banked cash on the base golden pad before purchasing Rebirth", "Always step on your golden cash pad to bank uncollected earnings before checking the Rebirth 1 $1.2M meter.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/snowy-zone-drag.webp", "Hauling an upper-zone brute back to base after unlocking Level 13", "Post-Rebirth 5x XP Rush gets you back across the Level 13 barrier dramatically faster than your first run.")}
  </div>
</section>

<div id="heartopia_in_content_3" class="dzh-ad-slot"></div>

{faq_html}
{render_related(["zombies-and-zones", "weapons-and-perks", "beginner-guide"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_codes(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)

    reward_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>Step {esc(r["step"])}</strong></td>'
        f'<td><strong>{esc(r["reward"])}</strong></td>'
        f'<td class="col-nowrap">{esc(r["req"])}</td>'
        f'<td>{esc(r["notes"])}</td></tr>'
        for r in PAGES_DATA["event_rewards"]
    )

    quest_rows = "".join(
        f'<tr><td><strong>{esc(q["quest"])}</strong></td>'
        f'<td class="col-nowrap"><strong>{q["presents"]} Presents</strong></td>'
        f'<td>{esc(q["tip"])}</td></tr>'
        for q in PAGES_DATA["daily_quests"]
    )

    faqs = [
        {
            "q": "Where is the code redemption button in Drag a Zombie Home?",
            "a": "There is no code redemption button in the game right now. Checking the K menu, the SHOP booth, and Settings confirms that Press Cult has not enabled a promo code box as of January 1, 2027."
        },
        {
            "q": "How do you get the free Santa Hat without codes?",
            "a": "Follow the orange arrows from your base into the forest, find a red sack beside a Christmas tree, walk over the presents until you collect 15, then open Lost Presents on your screen to claim Step 1."
        },
        {
            "q": "Are Drag a Zombie Home scripts safe to use for auto farming?",
            "a": "No. The official Press Cult Roblox game page explicitly states 'Cheats and scripts = ban'. Avoid keyless script links or exploit hubs to avoid an account ban."
        },
        {
            "q": "How many presents can you earn per day in the Lost Presents Event?",
            "a": "Finishing all three daily quests gives 450 presents every day: 270 for breaking 35 forest wall ice blocks, 130 for dragging 8 zombies home, and 50 for finding 10 presents—plus bonus drops from red sacks and Santa's sleigh."
        }
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/drag-a-zombie-home/beginner-guide/", "Beginner 30-Min Loop", "Fastest 8-zombie daily clear"),
        ("/drag-a-zombie-home/rebirth-calculator/", "Rebirth Calculator", "Plan $1.2M while farming"),
        ("/drag-a-zombie-home/weapons-and-perks/", "Weapons & Perks DB", "Break ice faster with combos"),
        ("/drag-a-zombie-home/zombies-and-zones/", "Zone & Income Table", "Find Misty & Lv. 13 spawns"),
    ])

    main_html = f"""<main id="main-content" class="dzh-main">
{bc_html}
<div class="dzh-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="dzh-meta-line">Heartopia.Life · Updated {esc(PAGES_DATA["updated_long"])} · 0 Active Codes · 15 Free Winter Event Steps</p>
</div>

<div class="dzh-answer-box">
  <span class="dzh-answer-kicker">Verified Codes Status (Jan 1, 2027)</span>
  <p><strong>0 active codes</strong> — Drag a Zombie Home currently has <strong>no code redemption box</strong> in the K menu, Settings, or SHOP booth. Instead of waiting for codes, claim <strong>15 free rewards</strong> in the live <strong>Lost Presents Event</strong> (starting with the free Santa Hat at 15 presents, plus 450 presents per day from three daily quests).</p>
</div>

<div class="dzh-table-wrap">
  <table class="dzh-table">
    <thead>
      <tr>
        <th class="col-nowrap">Code / Channel</th>
        <th class="col-nowrap">Status</th>
        <th>Reward / Details</th>
        <th class="col-nowrap">Checked</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td class="col-nowrap"><strong>In-Game Code Box</strong></td>
        <td class="col-nowrap"><span class="dzh-badge dzh-badge-warn">Not Added (0 Active)</span></td>
        <td>No redemption field exists in Settings, Shop, or Menu yet. Weekly updates drop via Press Cult.</td>
        <td class="col-nowrap">Jan 1, 2027</td>
      </tr>
      <tr>
        <td class="col-nowrap"><strong>Lost Presents Step 1</strong></td>
        <td class="col-nowrap"><span class="dzh-badge dzh-badge-s">Active Free Reward</span></td>
        <td>Free <strong>Santa Hat</strong> unlocked after picking up 15 presents from forest red sacks or ice blocks.</td>
        <td class="col-nowrap">Jan 1, 2027</td>
      </tr>
      <tr>
        <td class="col-nowrap"><strong>Daily Event Quests (x3)</strong></td>
        <td class="col-nowrap"><span class="dzh-badge dzh-badge-s">Active (450/day)</span></td>
        <td>35 Ice Blocks (270) + 8 Zombies Dragged (130) + 10 Presents Found (50).</td>
        <td class="col-nowrap">Jan 1, 2027</td>
      </tr>
    </tbody>
  </table>
</div>

{action_strip}

<nav class="dzh-toc" aria-label="On this page">
  <a href="#free-santa-hat">Free Santa Hat (2-Min Route)</a>
  <a href="#daily-presents">450 Presents/Day Quests</a>
  <a href="#event-ladder">All 15 Lost Presents Rewards</a>
  <a href="#script-warning">Official Anti-Script Policy</a>
  <a href="#faq">FAQ</a>
</nav>

<section id="free-santa-hat" class="dzh-section">
  <h2>How to Claim the Free Santa Hat (15 Presents)</h2>
  <ol>
    <li><strong>Follow the orange arrows</strong> from your home pen into the snow-covered forest plaza.</li>
    <li><strong>Spot a red sack or blue ice block</strong> sitting beside a Christmas tree or along the forest rock walls.</li>
    <li><strong>Smash ice blocks or walk over presents</strong> so your left-side present counter climbs to at least <strong>15</strong>.</li>
    <li><strong>Open Lost Presents on your HUD</strong> (or interact with Santa beside his red sleigh) and click Claim on Step 1 to equip the Santa Hat.</li>
  </ol>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/ice-block-presents.webp", "Shattered blue ice block spilling wrapped presents beside a red sack in the winter plaza", "Shatter blue ice blocks along the plaza and forest perimeter walls—they drop presents immediately and advance your 35-block daily quest.", loading="eager")}
    {figure_frame("/assets/drag-a-zombie-home/frames/gift-box-prompt.webp", "Large wrapped green winter gift box with E interaction prompt near Santa sleigh", "Watch for glowing gift boxes and sleigh drops around the central winter plaza.")}
  </div>
</section>

<div id="heartopia_in_content" class="dzh-ad-slot"></div>

<section id="daily-presents" class="dzh-section">
  <h2>Daily Present Quest Route (450 Presents / Day)</h2>
  <p>Do all three daily quests before settling into an AFK cash grind. Together they guarantee <strong>450 presents per day</strong>—enough to clear multiple event tiers cleanly before the winter event closes around January 19, 2027.</p>
  <div class="dzh-table-wrap">
    <table class="dzh-table">
      <thead>
        <tr>
          <th>Daily Quest</th>
          <th class="col-nowrap">Payout</th>
          <th>Practical Tip</th>
        </tr>
      </thead>
      <tbody>
        {quest_rows}
      </tbody>
    </table>
  </div>
  <div class="dzh-media-grid">
    {figure_frame("/assets/drag-a-zombie-home/frames/santa-npc-shop.webp", "Santa NPC Open prompt beside the red-and-gold sleigh and central SHOP booth", "Check Santa beside the sleigh and the Lost Presents HUD tracker to claim unlocked milestones.")}
    {figure_frame("/assets/drag-a-zombie-home/frames/katana-ice-crystal.webp", "Intact tall ice block containing multiple wrapped winter presents in the forest", "Multi-hit weapon skills like Katana Z/T break tall ice blocks in one swipe while you patrol for zombies.")}
  </div>
</section>

<section id="event-ladder" class="dzh-section">
  <h2>Lost Presents Event: Full 15-Step Free Reward Ladder</h2>
  <p>The official <strong>LOST PRESENTS</strong> Roblox virtual event runs through <strong>January 19, 2027 (22:00 UTC)</strong>. Every cosmetic unlocked in the free track (hats, emotes, zombie lights, Festive Rope, Candy Cane Gate, and titles) stays on your account even when you perform a <a href="/drag-a-zombie-home/rebirth-calculator/">Rebirth</a>. Players who want the bonus row can optionally buy <strong>LOST PRESENTS PREMIUM</strong> (149 Robux) for ice-block zombie dragging, Ice Fence &amp; Ice Sign pen skins, and the <code>SPARK SHUFFLE</code> dance—everything unlocked before the event ends remains yours permanently.</p>
  <div class="dzh-table-wrap">
    <table class="dzh-table">
      <thead>
        <tr>
          <th class="col-nowrap">Step</th>
          <th>Free Reward</th>
          <th class="col-nowrap">Unlock</th>
          <th>Details</th>
        </tr>
      </thead>
      <tbody>
        {reward_rows}
      </tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content_2" class="dzh-ad-slot"></div>

<section id="script-warning" class="dzh-section">
  <h2>Where Future Codes Will Drop &amp; Official Anti-Script Warning</h2>
  <div class="dzh-callout dzh-callout-warn">
    <strong>Official Ban Warning:</strong> The Press Cult Roblox game page states verbatim: <strong>&ldquo;Cheats and scripts = ban.&rdquo;</strong> Avoid third-party auto-farm or kill-aura scripts and exploit hubs to keep your Roblox account in good standing.
  </div>
  <p>Press Cult ships weekly updates (most recently updated January 1, 2027 at 01:05 UTC). Whenever a promo code box is added, new codes will appear on the <a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">official Drag a Zombie Home Roblox page</a> and the <a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Press Cult Roblox Group</a>. This page checks those official sources and will publish verified active codes immediately when released.</p>
</section>

<div id="heartopia_in_content_3" class="dzh-ad-slot"></div>

{faq_html}
{render_related(["beginner-guide", "rebirth-calculator", "weapons-and-perks"])}
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_about(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    main_html = f"""<main id="main-content" class="dzh-main">
{bc_html}
<div class="dzh-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="dzh-meta-line">Heartopia.Life · Independent Fan Hub · Updated {esc(PAGES_DATA["updated_long"])}</p>
</div>

<section class="dzh-section">
  <h2>Scope &amp; Independence</h2>
  <p>This Drag a Zombie Home guide hub is an independent, unofficial player resource hosted on Heartopia.Life. We are not affiliated with, endorsed by, or sponsored by <strong>{esc(PAGES_DATA["developer"])}</strong> or Roblox Corporation. All game titles, characters, and in-game visuals belong to their respective owners.</p>
</section>

<section class="dzh-section">
  <h2>How Guides &amp; Numbers Are Verified</h2>
  <ul>
    <li><strong>Official Roblox metadata:</strong> Experience IDs (Place <code>{esc(PAGES_DATA["place_id"])}</code>, Universe <code>{esc(PAGES_DATA["universe_id"])}</code>), official PC controls, server limits, weekly update timestamps, and anti-cheat rules are read directly from the official Roblox API and experience listing.</li>
    <li><strong>Gameplay footage &amp; community-reported data:</strong> Live HUD captures confirm core UI elements such as the Rebirth 1 banner (<code>$1.2M</code>, Fatty, and Bruiser) and pen slot counters, while weapon skill trees, perk prices, zone unlock levels (Level 13 and Level 33 gates), zombie <code>$/s</code> income ranges, pen expansion costs, Rebirth 2 targets (<code>~$15M</code>, Watcher, and <code>$690+/s</code> Brawler), and Lost Presents rewards are compiled from community-reported gameplay runs and labeled accordingly.</li>
    <li><strong>Weekly update coverage:</strong> Because Drag a Zombie Home receives weekly updates, pages list their latest verification date at the top and separate official facts from community-reported balance tiers.</li>
  </ul>
</section>

<section class="dzh-section">
  <h2>What This Hub Covers</h2>
  <ul>
    <li><a href="/drag-a-zombie-home/beginner-guide/">Beginner Guide &amp; Controls</a> — first 30-minute loop, parry timing, grab protection, and self-revive.</li>
    <li><a href="/drag-a-zombie-home/weapons-and-perks/">Weapons, Skills &amp; Perks Database</a> — searchable table of all 5 weapon lines and 7 shop perks.</li>
    <li><a href="/drag-a-zombie-home/zombies-and-zones/">Zones, Zombies &amp; Pen Upgrades</a> — First Forest through Level 33 Sky Islands income tiers.</li>
    <li><a href="/drag-a-zombie-home/rebirth-calculator/">Rebirth Income Calculator</a> — zero-storage, URL-shareable countdown tool and Rebirth 1/2 guide.</li>
    <li><a href="/drag-a-zombie-home/codes-and-lost-presents/">Codes Status &amp; Lost Presents Event</a> — verified 0-code status and 15-step winter event ladder.</li>
  </ul>
  <p>Spotted a price tweak or a newly launched code box after a weekly patch? Reach our editors via the <a href="/drag-a-zombie-home/contact/">Contact page</a>.</p>
</section>
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld])


def build_contact(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    email = PAGES_DATA["contact_email"]
    main_html = f"""<main id="main-content" class="dzh-main">
{bc_html}
<div class="dzh-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="dzh-meta-line">Heartopia.Life · Corrections &amp; Patch Tips · Updated {esc(PAGES_DATA["updated_long"])}</p>
</div>

<section class="dzh-section">
  <h2>Direct Editorial Email</h2>
  <p>Send corrections, weekly patch changes, or newly added Drag a Zombie Home promo codes directly to:</p>
  <p><strong>Email:</strong> <a href="mailto:{esc(email)}">{esc(email)}</a></p>
  <p>Please note that this inbox reaches the unofficial Heartopia.Life guide editors—we cannot recover Roblox accounts, appeal Press Cult bans, or process Robux refunds.</p>
</section>

<section class="dzh-section">
  <h2>Helpful Details to Include</h2>
  <ul>
    <li><strong>New codes or code box launch:</strong> Exact code spelling, reward granted, and where the button appears in the menu.</li>
    <li><strong>Weapon or perk price changes:</strong> Weapon/perk name, old price vs. new shop price, and date spotted.</li>
    <li><strong>New zones, bosses, or Rebirth tiers:</strong> Required level gate, zombie $/s range, or Rebirth cash and capture requirements.</li>
    <li><strong>Calculator or filter bug reports:</strong> Your device width, browser, and the URL generated by Copy Share Link.</li>
  </ul>
  <p>For privacy inquiries, see the <a href="/privacy/#drag-a-zombie-home">Drag a Zombie Home section of our Privacy Policy</a>.</p>
</section>
</main>"""

    return wrap_page(page, main_html, json_lds=[bc_ld])


BUILDERS = {
    "": build_hub,
    "beginner-guide": build_beginner,
    "weapons-and-perks": build_weapons,
    "zombies-and-zones": build_zones,
    "rebirth-calculator": build_rebirth,
    "codes-and-lost-presents": build_codes,
    "about": build_about,
    "contact": build_contact,
}


def run_self_test() -> None:
    pages = PAGES_DATA["pages"]
    assert len(pages) == 8, f"Expected 8 pages, got {len(pages)}"
    assert len(PAGES_DATA["hub_cards"]) == 6, "Expected 6 hub cards"
    assert len(PAGES_DATA["weapons_and_perks"]) == 12, "Expected 12 weapons & perks entries"
    assert len(PAGES_DATA["official_gamepasses"]) == 7, "Expected 7 official gamepasses"
    assert len(PAGES_DATA["zones_and_zombies"]) == 9, "Expected 9 zone zombie tiers"
    assert len(PAGES_DATA["event_rewards"]) == 12, "Expected 12 grouped event ladder rows (Steps 1-15)"
    assert sum(q["presents"] for q in PAGES_DATA["daily_quests"]) == 450, "Daily quests must sum to 450 presents"
    for p in pages:
        assert p["slug"] in BUILDERS, f"Missing builder for {p['slug']}"
        out = BUILDERS[p["slug"]](p)
        assert "\r\n" not in out, f"CRLF in generated {p['slug']}"
        assert len(out) > 2000, f"Unexpectedly short HTML for {p['slug']}"
    print("build_drag_a_zombie_home.py --self-test PASS (8 pages, 450/day math, LF verified)")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return

    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        out_path = ROOT / (f"drag-a-zombie-home/{slug}/index.html" if slug else "drag-a-zombie-home/index.html")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        html = BUILDERS[slug](page)
        out_path.write_bytes(html.encode("utf-8"))
        print(f"BUILT {out_path.relative_to(ROOT).as_posix()} ({len(html)} bytes)")


if __name__ == "__main__":
    main()
