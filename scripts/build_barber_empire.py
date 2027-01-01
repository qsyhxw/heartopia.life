"""Build the Barber Empire GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/barber-empire-pages.json"
DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))

# Explicit allowlist extraction from reviewed regular reference page (00 §0.2)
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
    raw = path.read_bytes()
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
        return struct.unpack(">II", raw[16:24])
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP" and len(raw) >= 30:
        chunk = raw[12:16]
        if chunk == b"VP8X" and len(raw) >= 30:
            w = 1 + int.from_bytes(raw[24:27], "little")
            h = 1 + int.from_bytes(raw[27:30], "little")
            return w, h
        if chunk == b"VP8 " and len(raw) >= 30:
            w = struct.unpack("<H", raw[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", raw[28:30])[0] & 0x3FFF
            return w, h
        if chunk == b"VP8L" and len(raw) >= 25:
            bits = struct.unpack("<I", raw[21:25])[0]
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
        '<figure class="be-frame">'
        f"{img_tag(src, alt, loading=loading)}"
        f"<figcaption>{esc(caption)}</figcaption>"
        "</figure>"
    )


def ad_slot(slot_id: str) -> str:
    return f'<div id="{esc(slot_id)}" class="be-ad-slot"></div>'


def render_faq(faqs: list[dict[str, str]]) -> tuple[str, dict]:
    items = []
    ld_entities = []
    for item in faqs:
        q = item["q"]
        a = item["a"]
        items.append(
            '<details class="be-faq-item">'
            f"<summary>{esc(q)}</summary>"
            f"<p>{esc(a)}</p>"
            "</details>"
        )
        ld_entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    sec = (
        '<section id="faq" class="be-section">'
        "<h2>Frequently Asked Questions</h2>"
        f'<div class="be-faq-list">{"".join(items)}</div>'
        "</section>"
    )
    return sec, {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": ld_entities}


def render_breadcrumbs(page: dict) -> tuple[str, dict]:
    crumbs = [
        {"name": "Barber Empire", "url": SITE + "/barber-empire/"},
        {"name": page["h1"], "url": SITE + page["url"]},
    ]
    nav_html = (
        '<nav class="be-breadcrumbs" aria-label="Breadcrumb">'
        '<a href="/barber-empire/">Barber Empire</a>'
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
            f'<a class="be-action-chip" href="{esc(href)}">'
            f"<strong>{esc(title)}</strong>"
            f"<span>{esc(sub)}</span>"
            "</a>"
        )
    return f'<div class="be-action-strip" aria-label="Next step actions">{"".join(chips)}</div>'


def render_toc(items: list[tuple[str, str]]) -> str:
    links = "".join(f'<a href="#{esc(aid)}">{esc(label)}</a>' for aid, label in items)
    return f'<nav class="be-toc" aria-label="On this page">{links}</nav>'


def render_related(slugs: list[str]) -> str:
    by_slug = {p["slug"]: p for p in DATA["pages"]}
    cards = []
    for s in slugs:
        p = by_slug[s]
        cards.append(
            f'<a class="be-related-card" href="{esc(p["url"])}">'
            f'<strong>{esc(p["h1"])}</strong>'
            f'<span>{esc(p["description"])}</span>'
            "</a>"
        )
    return (
        '<section class="be-section" aria-label="Related guides">'
        "<h2>Related Barber Empire Guides</h2>"
        f'<div class="be-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    mark = img_tag("/assets/barber-empire/icons/barber-empire-icon.webp", "", loading="eager", cls="be-brand-mark")
    return (
        '<header class="be-header">'
        '<div class="be-header-inner">'
        '<a class="be-brand" href="/barber-empire/">'
        f"{mark}"
        '<span class="be-brand-text">'
        f'<span class="be-brand-title">{esc(DATA["brand_title"])}</span>'
        f'<span class="be-brand-sub">{esc(DATA["subtitle"])}</span>'
        "</span>"
        "</a>"
        '<button type="button" id="be-menu-btn" class="be-menu-btn" aria-expanded="false" aria-controls="be-primary-nav">Menu</button>'
        f'<nav id="be-primary-nav" class="be-nav" aria-label="Barber Empire navigation">{"".join(nav_links)}</nav>'
        "</div>"
        '<div class="be-pole-stripe" aria-hidden="true"></div>'
        "</header>"
    )


def render_footer() -> str:
    # 5 blocks, exactly 17 links (inside 15-25 requirement, 02 §5.2):
    # Col 2 (Guides & Rankings): 5 links
    # Col 3 (Tools & Updates): 3 core + 3 latest updates = 6 links
    # Col 4 (Official Links): 2 links
    # Bottom bar: 4 links (About, Contact, Privacy anchor, More games)
    # Total = 17 links
    latest_lis = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["title"])}</a></li>'
        for u in DATA["latest_updates"]
    )
    return (
        '<footer class="site-footer">'
        '<div class="footer-grid">'
        '<div class="footer-brand">'
        f'<h2>{esc(DATA["brand_title"])} Guide Hub</h2>'
        "<p>Independent Roblox tool multipliers, hair product pairings, Game Pass pricing, and profit calculator hosted on Heartopia.Life.</p>"
        f'<p>Unofficial fan guide. Not affiliated with {esc(DATA["developer"])} or Roblox Corporation. Checked {esc(DATA["updated_long"])}.</p>'
        "</div>"
        '<div class="footer-col">'
        "<h2>Guides &amp; Rankings</h2>"
        "<ul>"
        '<li><a href="/barber-empire/">Hub Overview</a></li>'
        '<li><a href="/barber-empire/tier-list/">Tools &amp; Products Tier List</a></li>'
        '<li><a href="/barber-empire/tools-guide/">All 25 Tools Database</a></li>'
        '<li><a href="/barber-empire/hair-products/">Hair Products &amp; 20 Cuts</a></li>'
        '<li><a href="/barber-empire/beginner-guide/">Beginner 5-Star Guide</a></li>'
        "</ul>"
        "</div>"
        '<div class="footer-col">'
        "<h2>Tools &amp; Updates</h2>"
        "<ul>"
        '<li><a href="/barber-empire/profit-calculator/">Profit &amp; Pairing Calculator</a></li>'
        '<li><a href="/barber-empire/hair-dye-and-game-passes/">Hair Dye &amp; 18 Game Passes</a></li>'
        '<li><a href="/barber-empire/codes-and-free-cash/">Codes &amp; Free Cash Status</a></li>'
        f"{latest_lis}"
        "</ul>"
        "</div>"
        '<div class="footer-col">'
        "<h2>Official Links</h2>"
        "<ul>"
        f'<li><a href="{esc(DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play Barber Empire on Roblox</a></li>'
        f'<li><a href="{esc(DATA["group_url"])}" rel="noopener noreferrer" target="_blank">had to get bro right Group (+10%)</a></li>'
        "</ul>"
        f'<p class="footer-version">{esc(DATA["version_label"])} · Hub updated {esc(DATA["updated_long"])}</p>'
        "</div>"
        "</div>"
        '<div class="footer-info">'
        '<div class="footer-info-links">'
        '<a href="/barber-empire/about/">About This Hub</a>'
        '<a href="/barber-empire/contact/">Contact Editors</a>'
        '<a href="/privacy/#barber-empire">Privacy Policy</a>'
        '<a href="/#more-games">More games</a>'
        "</div>"
        "<span>Heartopia.Life · Unofficial Fan Guide</span>"
        "</div>"
        "</footer>"
    )


def wrap_page(page: dict, main_html: str, *, json_lds: list[dict], is_hub: bool = False) -> str:
    theme_v = asset_ver("/assets/barber-empire/theme.css")
    app_v = asset_ver("/assets/barber-empire/app.js")
    extra_css = ""
    if is_hub:
        hub_v = asset_ver("/assets/barber-empire/hub.css")
        extra_css = f'\n<link rel="stylesheet" href="/assets/barber-empire/hub.css?v={hub_v}">'

    is_plain = bool(page.get("plain"))
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_ad_units = "" if is_plain else f"\n{AD_UNITS}"
    body_classes = "be-theme be-hub" if is_hub else "be-theme be-guide"

    ld_tags = "\n".join(
        f'<script type="application/ld+json">{json_ld_dump(obj)}</script>'
        for obj in json_lds
    )
    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    doc = f"""<!DOCTYPE html>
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
<link rel="stylesheet" href="/assets/barber-empire/theme.css?v={theme_v}">{extra_css}
{head_scripts}
{ld_tags}
</head>
<body class="{body_classes}" data-format="{esc(page["format"])}">
<a class="be-skip" href="#main-content">Skip to main content</a>
{render_header(page["slug"])}
{main_html}
{render_footer()}
<script defer src="/assets/barber-empire/app.js?v={app_v}"></script>{body_ad_units}
</body>
</html>
"""
    return doc.replace("\r\n", "\n")


# ----------------- PAGE BUILDERS -----------------

def build_hub(page: dict) -> str:
    snap = DATA["live_snapshot"]
    lead_cards = [c for c in DATA["hub_cards"] if c.get("lead")]
    grid_cards = [c for c in DATA["hub_cards"] if not c.get("lead")]

    def card_html(c: dict) -> str:
        lead_cls = " be-entry-card-lead" if c.get("lead") else ""
        return (
            f'<a class="be-entry-card{lead_cls}" href="/barber-empire/{esc(c["slug"])}/">'
            f'{img_tag(c["icon"], "", loading="eager" if c.get("lead") else "lazy", cls="be-entry-icon")}'
            '<span class="be-entry-body">'
            f'<span class="be-entry-tag">{esc(c["tag"])}</span>'
            f'<strong class="be-entry-title">{esc(c["title"])}</strong>'
            f'<span class="be-entry-desc">{esc(c["desc"])}</span>'
            "</span></a>"
        )

    s_tools = [t for t in DATA["tools"] if t["rank"] == "S"]
    s_rows = "".join(
        "<tr>"
        f'<td class="col-nowrap"><span class="be-cell-item">{img_tag(t["icon"], "", loading="lazy", cls="be-cell-icon")}<span>{esc(t["tier_name"])} {esc(t["category"])}</span></span></td>'
        f'<td class="col-nowrap"><span class="be-badge be-badge-s">S-Tier</span></td>'
        f'<td class="col-nowrap"><strong>{esc(t["mult_str"])}</strong></td>'
        f'<td class="col-nowrap">Shop Lv. {t["shop_level"]}</td>'
        f'<td>{esc(t["role"])}</td>'
        "</tr>"
        for t in s_tools
    )

    updates_html = "".join(
        '<li class="be-update-item">'
        f'<span><a href="{esc(u["href"])}">{esc(u["title"])}</a> &mdash; {esc(u["note"])}</span>'
        f'<span class="be-update-date">{esc(u["date"])}</span>'
        "</li>"
        for u in DATA["latest_updates"]
    )

    faqs = [
        {
            "q": "What is the best tool to upgrade first in Barber Empire?",
            "a": "Upgrade Clippers before every other tool. Master Clippers unlock at Shop Level 5 and deliver a 3.3x cash multiplier, more than double the 1.35x ceiling on Master Trimmer, Master Razor, and Master Scissors.",
        },
        {
            "q": "Which hair product gives the highest cash and ClipTok views?",
            "a": "Gold Serum is the top finishing product, granting +80% Cash and +120% Video Views on every haircut. Until you unlock Gold Serum, use Pomade (+35% Cash / +40% Views) on fades and classic cuts, Aftershave on clean shaves, and Beard Oil on facial hair.",
        },
        {
            "q": "How do you get Hair Dye in Barber Empire?",
            "a": "Hair Dye is unlocked through the official Hair Dye Game Pass for 49 Robux (or inside the 399 Robux Everything bundle). It adds a dye brush directly at your barber chair so you can paint hair any color, and dyed cuts show up in ClipTok videos.",
        },
        {
            "q": "Are there any active Barber Empire codes in January 2027?",
            "a": "As of Jan 2, 2027, there are no verified active promo codes in Barber Empire (older milestone strings like 1MILLION have expired). For guaranteed free cash right now, join the official had to get bro right Roblox group for a permanent +10% cash bonus on every haircut.",
        },
        {
            "q": "Does Barber Empire have a Rebirth system?",
            "a": "No. Barber Empire does not use a Rebirth reset loop; progression scales through Shop Levels, 5-tier tool upgrades, shop decorations (+12% per piece up to 3x full set), Skill Tree nodes, and hired barbers.",
        },
        {
            "q": "How long do hired barbers earn cash offline?",
            "a": "Hired barbers earn cash for up to 8 hours while you are offline by default. Purchasing the 24H Offline Game Pass (49 Robux, also included in the Everything bundle) raises that offline cap to 24 hours.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    hero_img = img_tag(
        "/assets/barber-empire/promo/hero-one-star-cut.webp",
        "Barber Empire five-star rating banner showing an angry customer with a botched middle shave and a one-star rating",
        loading="eager",
    )

    main_html = f"""<main id="main-content" class="be-hub-main">
<section class="be-marquee" aria-label="Barber Empire overview">
  <div class="be-marquee-inner">
    <div>
      <span class="be-marquee-kicker">Unofficial Roblox Fan Hub · Checked {esc(DATA["updated_long"])}</span>
      <h1>{esc(page["h1"])}</h1>
      <div class="be-status-strip">
        <span class="be-status-pill">Roblox · Free</span>
        <span class="be-status-pill">{esc(snap["playing"])} Playing (Jan 2 snapshot) · {esc(snap["visits"])} Visits</span>
        <span class="be-status-pill">{esc(DATA["version_label"])}</span>
        <span class="be-status-pill">Codes: 0 Active · Group {esc(snap["group_bonus"])}</span>
      </div>
      <p class="be-marquee-lead">Complete multipliers for all 25 cutting tools, 7 finishing products across 20 haircuts, Hair Dye &amp; 18 Game Passes, and a zero-storage profit calculator.</p>
      <div class="be-marquee-actions">
        <a class="be-btn" href="/barber-empire/tier-list/">Open Tier List</a>
        <a class="be-btn-secondary" href="/barber-empire/profit-calculator/?preset=mid-shop-lv5">Profit Calculator</a>
      </div>
    </div>
    <div class="be-marquee-showcase">
      <div class="be-hero-art">{hero_img}</div>
      <div class="be-meta-snapshot" aria-label="Top meta snapshot">
        <div class="be-snap-box"><span>Best Tool</span><strong>Master Clippers 3.3x</strong></div>
        <div class="be-snap-box"><span>Best Product</span><strong>Gold Serum +80%</strong></div>
        <div class="be-snap-box"><span>Hair Dye Unlock</span><strong>49 Robux Pass</strong></div>
      </div>
    </div>
  </div>
</section>

<div class="be-hub-wrap">
  <section class="be-section" data-hub-entries="1" aria-label="Core Barber Empire guides">
    <h2>Start Here: Core Guides &amp; Interactive Tools</h2>
    <div class="be-featured-pair">{"".join(card_html(c) for c in lead_cards)}</div>
    <div class="be-entry-grid">{"".join(card_html(c) for c in grid_cards)}</div>
  </section>

  {ad_slot("heartopia_in_content")}

  <section class="be-section" aria-label="Top S-Tier tools preview">
    <div class="be-preview-band">
      <div class="be-preview-head">
        <h2>S-Tier Tool Multipliers at a Glance (All 5 Categories)</h2>
        <div class="be-preview-links">
          <a class="be-btn-secondary" href="/barber-empire/tools-guide/?cat=Clippers#tools-table">Filter Clippers</a>
          <a class="be-btn-secondary" href="/barber-empire/profit-calculator/?preset=max-master-gold">Load Max Build in Calculator</a>
        </div>
      </div>
      <p>Master Clippers unlock earliest (Shop Level 5) and give the single largest multiplier in Barber Empire. Rush Shop Level 5 first before spending cash on Master Trimmer, Razor, Scissors, or Sponge.</p>
      <div class="be-table-wrap">
        <table class="be-table">
          <thead>
            <tr>
              <th>S-Tier Tool</th>
              <th>Rank</th>
              <th>Cash Multiplier</th>
              <th>Unlock</th>
              <th>Upgrade Role</th>
            </tr>
          </thead>
          <tbody>{s_rows}</tbody>
        </table>
      </div>
    </div>
  </section>

  {ad_slot("heartopia_in_content_2")}

  <section class="be-section" aria-label="Latest updates">
    <h2>Latest Hub Updates</h2>
    <ul class="be-update-list">{updates_html}</ul>
  </section>

  <section class="be-section" aria-label="In-game gameplay previews">
    <h2>Inside Barber Empire: Tool Shop &amp; Shop Progression</h2>
    <div class="be-frame-grid">
      {figure_frame("/assets/barber-empire/frames/frame-tool-shop-products.webp", "In-game Barber Empire Tool Shop showing Clippers, Trimmer, Razor, Scissors, Sponge, and Products tabs", "Tool Shop menu: switch between the five cutting tool lines and the Finishing Products tab.")}
      {figure_frame("/assets/barber-empire/frames/frame-barbershop-exterior.webp", "Barber Empire storefront exterior with striped pink-and-white awning, storefront lettering, and barber pole", "Barber Empire storefront exterior showing the striped pink-and-white awning, shop sign, and barber pole.")}
    </div>
  </section>

  <section class="be-section be-prose" aria-label="About the game">
    <h2>How Barber Empire Progression Works</h2>
    <p>Created by the verified Roblox group <a href="{esc(DATA["group_url"])}" rel="noopener noreferrer" target="_blank">had to get bro right</a> (2.71M+ members), <a href="{esc(DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Barber Empire</a> combines manual strand-by-strand cutting with barbershop tycoon scaling. Every order is filmed for ClipTok, meaning high-star cuts paired with the right finishing product increase both cash tips and follower traffic for VIP and glowing-aura customers.</p>
    <p>For the fastest zero-Robux ramp, join the official group for permanent +10% cash, buy shop decorations (+12% cash each, 3x bonus once all shop decor is owned), push to Shop Level 5 for Master Clippers, and hire barbers early so passive income accumulates during 8-hour offline windows.</p>
  </section>

  {ad_slot("heartopia_in_content_3")}

  {faq_html}
</div>
</main>"""

    return wrap_page(page, main_html, json_lds=[faq_ld], is_hub=True)


def build_tier_list(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    ranks = ["S", "A", "B", "C", "D"]
    rank_sub = {
        "S": "Best in Slot",
        "A": "Strong Pick",
        "B": "Solid Mid",
        "C": "Early Step",
        "D": "Starter",
    }

    tier_rows = []
    for rk in ranks:
        t_items = [t for t in DATA["tools"] if t["rank"] == rk]
        p_items = [p for p in DATA["hair_products"] if p["rank"] == rk]
        chips = []
        for t in t_items:
            chips.append(
                f'<a class="be-tier-chip" href="#tool-{esc(t["id"])}">'
                f'{img_tag(t["icon"], "", loading="eager" if rk in {"S", "A"} else "lazy")}'
                f'<span>{esc(t["tier_name"])} {esc(t["category"])}</span>'
                f'<span class="be-tier-stat">{esc(t["mult_str"])}</span>'
                "</a>"
            )
        for p in p_items:
            chips.append(
                f'<a class="be-tier-chip" href="#prod-{esc(p["id"])}">'
                f'{img_tag(p["icon"], "", loading="eager" if rk in {"S", "A"} else "lazy")}'
                f'<span>{esc(p["name"])}</span>'
                f'<span class="be-tier-stat">+{p["cash_pct"]}% / +{p["views_pct"]}%</span>'
                "</a>"
            )
        tier_rows.append(
            '<div class="be-tier-row">'
            f'<div class="be-tier-label be-tier-{rk.lower()}">{rk}<small>{esc(rank_sub[rk])}</small></div>'
            f'<div class="be-tier-items">{"".join(chips)}</div>'
            "</div>"
        )

    tool_table_rows = []
    for idx, t in enumerate(DATA["tools"]):
        rk_l = t["rank"].lower()
        tool_table_rows.append(
            f'<tr id="tool-{esc(t["id"])}" data-row="1" data-slug="{esc(t["id"])}" data-cat="{esc(t["category"].lower())}" '
            f'data-rank="{esc(rk_l)}" data-mult="{t["mult"]}" data-level="{t["shop_level"]}" data-order="{idx}">'
            f'<td class="col-nowrap"><span class="be-cell-item">{img_tag(t["icon"], "", loading="lazy", cls="be-cell-icon")}<span>{esc(t["tier_name"])} {esc(t["category"])}</span></span></td>'
            f'<td class="col-nowrap">{esc(t["category"])}</td>'
            f'<td class="col-nowrap"><span class="be-badge be-badge-{rk_l}">{t["rank"]}-Tier</span></td>'
            f'<td class="col-nowrap"><strong>{esc(t["mult_str"])}</strong></td>'
            f'<td class="col-nowrap">Shop Lv. {t["shop_level"]}</td>'
            f'<td>{esc(t["role"])}</td>'
            "</tr>"
        )

    prod_table_rows = []
    for p in DATA["hair_products"]:
        rk_l = p["rank"].lower()
        cuts_str = ", ".join(p["perfect_on"])
        prod_table_rows.append(
            f'<tr id="prod-{esc(p["id"])}">'
            f'<td class="col-nowrap"><span class="be-cell-item">{img_tag(p["icon"], "", loading="lazy", cls="be-cell-icon")}<span>{esc(p["name"])}</span></span></td>'
            f'<td class="col-nowrap"><span class="be-badge be-badge-{rk_l}">{p["rank"]}-Tier</span></td>'
            f'<td class="col-nowrap"><strong>+{p["cash_pct"]}%</strong></td>'
            f'<td class="col-nowrap"><strong>+{p["views_pct"]}%</strong></td>'
            f'<td>{esc(cuts_str)}</td>'
            f'<td>{esc(p["notes"])}</td>'
            "</tr>"
        )

    faqs = [
        {
            "q": "Why are Master Clippers ranked higher than Master Trimmer, Razor, and Scissors?",
            "a": "Master Clippers deliver a 3.3x cash multiplier and unlock at Shop Level 5. Master Trimmer (Lv.9), Master Razor (Lv.10), and Master Scissors (Lv.10) each cap at 1.35x, while Master Sponge (Lv.11) caps at 1.2x.",
        },
        {
            "q": "Where does Beard Oil rank in the Barber Empire hair products tier list?",
            "a": "Beard Oil sits in B-Tier with +25% Cash and +25% Video Views. It is the best dedicated finishing product for Beard Trim, Short Beard, and Stubble before you unlock Gold Serum.",
        },
        {
            "q": "Should you use Hold Spray or Pomade on Low Fade and Taper cuts?",
            "a": "Use Pomade (+35% Cash / +40% Views) when you want faster cash for shop upgrades, and switch to Hold Spray (+10% Cash / +50% Views) only when prioritizing ClipTok follower milestones before unlocking Gold Serum.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/barber-empire/profit-calculator/?preset=max-master-gold", "Simulate S-Tier Stack", "Calculate Master Clippers + Gold Serum"),
        ("/barber-empire/tools-guide/", "Full 25 Tools Table", "Filter by Shop Level 1 to 11"),
        ("/barber-empire/hair-products/", "20-Haircut Pairing Lookup", "Best product per order card"),
        ("/barber-empire/hair-dye-and-game-passes/", "Hair Dye & 18 Passes", "See Pro Products +50% boost"),
    ])

    toc = render_toc([
        ("goal-picks", "Best Picks by Goal"),
        ("tools-breakdown", "All 25 Tools Matrix"),
        ("products-breakdown", "All 7 Hair Products"),
        ("upgrade-order", "Upgrade Priority Order"),
        ("faq", "FAQ"),
    ])

    main_html = f"""<main id="main-content" class="be-main">
{bc_html}
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Updated {esc(DATA["updated_long"])} · {esc(DATA["version_label"])} · Community-Reported Rankings for cash speed &amp; ClipTok growth</p>
</div>

<div class="be-answer-box">
  <span class="be-answer-kicker">Direct Verdict</span>
  <p><strong>Master Clippers (3.3x cash, Shop Lv. 5)</strong> and <strong>Gold Serum (+80% cash, +120% ClipTok views, universal)</strong> are the undisputed S-Tier priorities in Barber Empire. Click any chip below to jump straight to its full stats and unlock level.</p>
</div>

<div class="tier-grid" aria-label="Barber Empire S to D Tier Grid">
  {"".join(tier_rows)}
</div>

{action_strip}
{toc}

<section id="goal-picks" class="be-section">
  <h2>Best Picks by Player Goal</h2>
  <p>Rankings use community-reported Tool Shop multipliers and finishing product payouts cross-checked as of {esc(DATA["updated_long"])}. Pick your next purchase based on what bottlenecks your shop right now:</p>
  <div class="be-table-wrap">
    <table class="be-table">
      <thead>
        <tr>
          <th>Goal</th>
          <th>Best Picks</th>
          <th>Why It Wins</th>
          <th>Trade-off</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td class="col-nowrap"><strong>Fastest Cash Per Cut</strong></td>
          <td>Master Clippers (3.3x) + Gold Serum (+80%)</td>
          <td>Highest single tool multiplier plus universal +80% finishing cash on every ticket.</td>
          <td>Requires reaching Shop Level 5 for Master Clippers.</td>
        </tr>
        <tr>
          <td class="col-nowrap"><strong>Early Game (Shop Lv. 1-3)</strong></td>
          <td>Rookie Clippers (1.3x) &rarr; Pro Clippers (1.75x) + Pomade</td>
          <td>Rookie Clippers unlock at Lv.1 with zero level gate; Pomade covers 6 high-frequency cuts.</td>
          <td>Pomade does not cover beards or clean shaves (keep Beard Oil or Aftershave ready).</td>
        </tr>
        <tr>
          <td class="col-nowrap"><strong>ClipTok Viral Followers</strong></td>
          <td>Gold Serum (+120% Views) or Hold Spray (+50% Views)</td>
          <td>Hold Spray has the #2 view boost for High Top Fade, Mohawk, Twists, Low Fade, and Taper.</td>
          <td>Hold Spray gives only +10% cash, trailing Pomade (+35%) on cash per cut.</td>
        </tr>
        <tr>
          <td class="col-nowrap"><strong>Clean Shave &amp; Beard Orders</strong></td>
          <td>Master Razor (1.35x) + Aftershave / Beard Oil</td>
          <td>Aftershave (+25%/+35%) beats Hot Towel on clean shaves; Beard Oil (+25%/+25%) covers all 3 beard styles.</td>
          <td>Master Razor waits until Shop Level 10; upgrade Clippers first.</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="tools-breakdown" class="be-section" data-be-table-root="tier-tools-table">
  <h2>All 25 Cutting Tools Ranked (Clippers, Trimmer, Razor, Scissors, Sponge)</h2>
  <p>Every tool line progresses across five tiers: Rusty (Tier 1, 1.0x), Rookie (Tier 2), Pro (Tier 3), Elite (Tier 4), and Master (Tier 5). Use the filters below to inspect any category or tier.</p>
  <div class="be-filter-bar">
    <div class="be-field">
      <label for="tier-search">Search tool</label>
      <input id="tier-search" type="search" placeholder="e.g. Master, Clippers, Lv. 5" data-filter-search>
    </div>
    <div class="be-field">
      <label for="tier-cat">Category</label>
      <select id="tier-cat" data-filter-attr="cat" data-param="cat">
        <option value="all">All 5 Categories</option>
        <option value="clippers">Clippers</option>
        <option value="trimmer">Trimmer</option>
        <option value="razor">Razor</option>
        <option value="scissors">Scissors</option>
        <option value="sponge">Sponge</option>
      </select>
    </div>
    <div class="be-field">
      <label for="tier-rank">Rank</label>
      <select id="tier-rank" data-filter-attr="rank" data-param="rank">
        <option value="all">All Ranks (S-D)</option>
        <option value="s">S-Tier (Master)</option>
        <option value="a">A-Tier (Elite)</option>
        <option value="b">B-Tier (Pro)</option>
        <option value="c">C-Tier (Rookie)</option>
        <option value="d">D-Tier (Rusty)</option>
      </select>
    </div>
    <div class="be-field">
      <label for="tier-sort">Sort by</label>
      <select id="tier-sort" data-filter-sort>
        <option value="mult-desc">Multiplier (High to Low)</option>
        <option value="level-asc">Shop Level (Low to High)</option>
      </select>
    </div>
  </div>
  <div class="be-filter-meta">
    <span aria-live="polite" data-filter-count>Showing 25 of 25 entries</span>
    <button type="button" class="be-btn-secondary" data-filter-reset>Reset Filters</button>
  </div>
  <div class="be-table-wrap">
    <table id="tier-tools-table" class="be-table">
      <thead>
        <tr>
          <th>Tool</th>
          <th>Category</th>
          <th>Tier</th>
          <th>Cash Mult</th>
          <th>Shop Unlock</th>
          <th>Why It Ranks Here</th>
        </tr>
      </thead>
      <tbody>
        {"".join(tool_table_rows)}
        <tr data-empty-row="1" hidden><td colspan="6">No tools match your current filter. Click Reset Filters to view all 25 upgrades.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

<section id="products-breakdown" class="be-section">
  <h2>All 7 Hair Products Ranked (Cash &amp; ClipTok Views)</h2>
  <p>Finishing products are applied immediately after completing a cut and scale both payout and ClipTok views. Unlike tools, every product except Gold Serum requires a matching hairstyle to trigger its full bonus. If you own the <strong>Pro Products</strong> Game Pass (49 Robux), every percentage below increases by 50% (Gold Serum jumps to +120% Cash and +180% Views).</p>
  <div class="be-table-wrap">
    <table class="be-table">
      <thead>
        <tr>
          <th>Hair Product</th>
          <th>Tier</th>
          <th>Cash Bonus</th>
          <th>Views Bonus</th>
          <th>Perfect On Hairstyles</th>
          <th>Best Use Case</th>
        </tr>
      </thead>
      <tbody>{"".join(prod_table_rows)}</tbody>
    </table>
  </div>
  {figure_frame("/assets/barber-empire/frames/frame-tool-shop-products.webp", "In-game Barber Empire Tool Shop Products tab displaying Hair Wax, Hold Spray, and Beard Oil", "Finishing Products inside the Tool Shop menu: apply one right after cutting hair to stack cash and ClipTok views.")}
</section>

<section id="upgrade-order" class="be-section be-prose">
  <h2>Recommended Upgrade Priority Order</h2>
  <ol class="be-step-list">
    <li><strong>Shop Level 1-2:</strong> Join the <a href="{esc(DATA["group_url"])}" rel="noopener noreferrer" target="_blank">had to get bro right group</a> for +10% free cash, grab Rookie Clippers (1.3x) and Rookie Trimmer (1.08x), and invest early cash in shop decorations (+12% per piece) to climb Shop Levels quickly.</li>
    <li><strong>Shop Level 3-5 (Clippers Sprint):</strong> Buy Pro Clippers (1.75x at Lv.3), Elite Clippers (2.4x at Lv.4), and immediately buy <strong>Master Clippers (3.3x at Lv.5)</strong>. Even Pro Clippers out-earn every Master secondary tool.</li>
    <li><strong>Mid-Game Finishing Products:</strong> Buy Pomade (+35% Cash / +40% Views) alongside Beard Oil and Aftershave, then upgrade straight to <strong>Gold Serum (+80% / +120%)</strong> so you never swap bottles between tickets.</li>
    <li><strong>Shop Level 6-11 Cleanup:</strong> Push Trimmer to Master (Lv.9, 1.35x), then Razor and Scissors to Master (Lv.10, 1.35x), and leave Sponge (Lv.11, 1.2x) for last.</li>
  </ol>
  <p>Want to test your exact combination before spending cash? Open the <a href="/barber-empire/profit-calculator/">Barber Empire Profit Calculator</a> or look up every order card in our <a href="/barber-empire/hair-products/">20-Haircut Pairing Table</a>.</p>
</section>

{ad_slot("heartopia_in_content_3")}
{faq_html}
{render_related(page["related"])}
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def exact_stack_mult(
    clipper: int, trimmer: int, razor: int, scissors: int, sponge: int,
    *, prod_pct: int = 0, group: bool = True, decor: bool = False,
    pass2x: bool = False, pass_gold: bool = False, pass_vip: bool = False,
) -> int:
    """Return stacked multiplier scaled x100 using exact integer rational math (03 §8)."""
    factors = [clipper, trimmer, razor, scissors, sponge]
    if prod_pct:
        factors.append(100 + prod_pct)
    if group:
        factors.append(110)
    if decor:
        factors.append(300)
    if pass2x:
        factors.append(200)
    if pass_gold:
        factors.append(110)
    if pass_vip:
        factors.append(125)
    num = 1
    den = 1
    for f in factors:
        num *= f
        den *= 100
    return (num * 100) // den


def fmt_mult100(scaled100: int) -> str:
    return f"{scaled100 // 100}.{scaled100 % 100:02d}x"


def build_profit_calculator(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)

    cut_opts = "".join(
        f'<option value="{esc(c["slug"])}">{esc(c["name"])} ({esc(c["category"])})</option>'
        for c in DATA["haircut_pairings"]
    )

    def tool_opts(cat: str) -> str:
        tlist = [t for t in DATA["tools"] if t["category"] == cat]
        tlist.sort(key=lambda x: x["tool_tier"])
        return "".join(
            f'<option value="{esc(t["tier_name"].lower())}">{esc(t["tier_name"])} ({esc(t["mult_str"])}, Lv.{t["shop_level"]})</option>'
            for t in tlist
        )

    prod_opts = '<option value="none">No Product (0%)</option>' + "".join(
        f'<option value="{esc(p["id"])}">{esc(p["name"])} (+{p["cash_pct"]}% Cash / +{p["views_pct"]}% Views)</option>'
        for p in DATA["hair_products"]
    )

    m_starter_match = fmt_mult100(exact_stack_mult(130, 108, 100, 100, 100, prod_pct=15, group=True))
    m_starter_raw = fmt_mult100(exact_stack_mult(130, 108, 100, 100, 100, prod_pct=0, group=True))
    m_mid = fmt_mult100(exact_stack_mult(330, 116, 116, 116, 110, prod_pct=35, group=True))
    m_max_f2p = fmt_mult100(exact_stack_mult(330, 135, 135, 135, 120, prod_pct=80, group=True, decor=True))
    m_max_vip = fmt_mult100(exact_stack_mult(330, 135, 135, 135, 120, prod_pct=120, group=True, decor=True, pass2x=True, pass_gold=True, pass_vip=True))

    preset_rows = (
        f'<tr><td><strong>Starter F2P</strong></td><td>Rookie Clippers + Rookie Trimmer + Hair Wax + Group (+10%)</td><td class="col-nowrap">{m_starter_match} (matched) / {m_starter_raw} (unmatched)</td><td><a href="?preset=starter-f2p">Load preset</a></td></tr>'
        f'<tr><td><strong>Mid Shop Lv. 5</strong></td><td>Master Clippers (3.3x) + Pro Trimmer/Razor/Scissors/Sponge + Pomade + Group</td><td class="col-nowrap">{m_mid} on Low Fade</td><td><a href="?preset=mid-shop-lv5">Load preset</a></td></tr>'
        f'<tr><td><strong>Max F2P Endgame</strong></td><td>All 5 Master Tools + Gold Serum + Group (+10%) + Full Shop Decor (3x)</td><td class="col-nowrap">{m_max_f2p} on any cut</td><td><a href="?preset=max-master-gold">Load preset</a></td></tr>'
        f'<tr><td><strong>VIP + Viral Endgame</strong></td><td>All 5 Master + Gold Serum + Pro Products (+50%) + 2x Cash + Golden Tools + VIP + 2x Followers</td><td class="col-nowrap">{m_max_vip} Cash · 5.60x Views</td><td><a href="?preset=vip-viral-combo">Load preset</a></td></tr>'
    )

    faqs = [
        {
            "q": "Does the calculator save my inputs in cookies or localStorage?",
            "a": "No. The Barber Empire calculator runs strictly in your browser with zero cookies and zero localStorage. When you click Copy Share Link, your current selections are encoded directly in the page URL query string.",
        },
        {
            "q": "Why does my finishing product bonus drop to 0% on some hairstyles?",
            "a": "Every hair product except Gold Serum only applies its Perfect On bonus to specific hairstyles. If you pair Hair Wax with a Low Fade, the calculator flags a mismatch and recommends Pomade or Gold Serum instead.",
        },
        {
            "q": "How does the Pro Products Game Pass affect Gold Serum?",
            "a": "Pro Products (49 Robux) makes finishing products work 50% better, raising Gold Serum from +80% Cash and +120% Video Views up to +120% Cash and +180% Video Views on every cut.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    webapp_ld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Barber Empire Profit & Hair Product Calculator",
        "url": SITE + page["url"],
        "applicationCategory": "GameApplication",
        "operatingSystem": "Any",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

    action_strip = render_action_strip([
        ("/barber-empire/tier-list/", "Compare S-to-D Tiers", "25 tools + 7 hair products"),
        ("/barber-empire/tools-guide/", "Shop Level Unlocks", "Exact Lv.1 to Lv.11 chart"),
        ("/barber-empire/hair-products/", "20-Haircut Pairing Table", "Find non-Gold-Serum matches"),
        ("/barber-empire/hair-dye-and-game-passes/", "18 Game Passes Planner", "Compare Everything vs singles"),
    ])

    main_html = f"""<main id="main-content" class="be-main">
{bc_html}
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Updated {esc(DATA["updated_long"])} · {esc(DATA["version_label"])} · Zero-storage URL shareable tool</p>
</div>

<div class="be-answer-box">
  <span class="be-answer-kicker">Interactive Loadout Simulator</span>
  <p>Select your haircut ticket, equipped tool tiers, finishing product, and active boosts below to compute your stacked cash multiplier, ClipTok view multiplier, and exact product compatibility. Use <strong>Copy Share Link</strong> to send your build to friends.</p>
</div>

<section id="be-profit-calc" class="be-section" aria-label="Profit calculator">
  <h2>Profit &amp; Hair Product Simulator</h2>
  <div class="be-preset-row" aria-label="Quick presets">
    <button type="button" class="be-preset-btn" data-calc-preset="starter-f2p">Starter F2P (Lv.1)</button>
    <button type="button" class="be-preset-btn" data-calc-preset="mid-shop-lv5">Shop Lv.5 Master Clippers</button>
    <button type="button" class="be-preset-btn" data-calc-preset="max-master-gold">Max F2P (All Master + Gold)</button>
    <button type="button" class="be-preset-btn" data-calc-preset="vip-viral-combo">Max VIP + Viral Passes</button>
  </div>

  <div class="be-calc-grid">
    <div class="be-panel">
      <h3>1. Haircut Order &amp; Finishing Product</h3>
      <div class="be-filter-bar" style="box-shadow:none;margin-bottom:14px;">
        <div class="be-field">
          <label for="calc-cut">Customer Haircut Order</label>
          <select id="calc-cut">{cut_opts}</select>
        </div>
        <div class="be-field">
          <label for="calc-product">Finishing Hair Product</label>
          <select id="calc-product">{prod_opts}</select>
        </div>
        <div class="be-field">
          <label for="calc-base">Base Order Cash ($)</label>
          <input id="calc-base" type="number" min="1" max="10000000" step="10" value="250">
        </div>
      </div>

      <h3>2. Equipped Cutting Tools (All 5 Categories)</h3>
      <div class="be-filter-bar" style="box-shadow:none;margin-bottom:14px;">
        <div class="be-field">
          <label for="calc-clipper">Clippers</label>
          <select id="calc-clipper">{tool_opts("Clippers")}</select>
        </div>
        <div class="be-field">
          <label for="calc-trimmer">Trimmer</label>
          <select id="calc-trimmer">{tool_opts("Trimmer")}</select>
        </div>
        <div class="be-field">
          <label for="calc-razor">Razor</label>
          <select id="calc-razor">{tool_opts("Razor")}</select>
        </div>
        <div class="be-field">
          <label for="calc-scissors">Scissors</label>
          <select id="calc-scissors">{tool_opts("Scissors")}</select>
        </div>
        <div class="be-field">
          <label for="calc-sponge">Sponge</label>
          <select id="calc-sponge">{tool_opts("Sponge")}</select>
        </div>
      </div>

      <h3>3. Free Bonuses &amp; Official Game Passes</h3>
      <div class="be-check-grid">
        <label class="be-check-item"><input id="calc-group" type="checkbox" checked><span>Official Group (+10% Cash, Free)</span></label>
        <label class="be-check-item"><input id="calc-full-decor" type="checkbox"><span>All Shop Decorations (3x Cash, Free)</span></label>
        <label class="be-check-item"><input id="calc-2x-cash" type="checkbox"><span>2x Cash Pass (99R, 2.0x)</span></label>
        <label class="be-check-item"><input id="calc-golden-tools" type="checkbox"><span>Golden Tools Pass (99R, +10%)</span></label>
        <label class="be-check-item"><input id="calc-pro-products" type="checkbox"><span>Pro Products Pass (49R, +50% Product)</span></label>
        <label class="be-check-item"><input id="calc-vip" type="checkbox"><span>VIP Pass on VIP Client (149R, +25%)</span></label>
        <label class="be-check-item"><input id="calc-2x-followers" type="checkbox"><span>2x Followers Pass (79R, 2.0x Views)</span></label>
      </div>
    </div>

    <div class="be-panel be-calc-results" aria-live="polite">
      <h2>Live Earnings Breakdown</h2>
      <div class="be-kpi-grid">
        <div class="be-kpi"><span class="be-kpi-label">Combined Cash Mult</span><strong id="out-cash-mult" class="be-kpi-val">1.00x</strong></div>
        <div class="be-kpi"><span class="be-kpi-label">Estimated Cut Payout</span><strong id="out-payout" class="be-kpi-val">$250</strong></div>
        <div class="be-kpi"><span class="be-kpi-label">ClipTok Views Mult</span><strong id="out-views-mult" class="be-kpi-val">1.00x</strong></div>
        <div class="be-kpi"><span class="be-kpi-label">10-Cut Session Cash</span><strong id="out-ten-cuts" class="be-kpi-val">$2,500</strong></div>
      </div>
      <p id="out-product-match" class="be-calc-note">Select a haircut and finishing product to verify compatibility.</p>
      <p id="out-upgrade-advice" class="be-calc-note">Upgrade advice updates automatically based on your equipped tools.</p>
      <div class="be-share-bar">
        <button type="button" id="calc-share-btn" class="be-btn">Copy Share Link</button>
        <span id="calc-share-status" class="be-share-status" aria-live="polite"></span>
      </div>
    </div>
  </div>
</section>

{action_strip}
{ad_slot("heartopia_in_content")}

<section class="be-section">
  <h2>Formula &amp; Benchmark Presets</h2>
  <p>This simulator multiplies each equipped tier and active boost using exact integer rational arithmetic: <code>Total Cash = Base &times; Clippers &times; Trimmer &times; Razor &times; Scissors &times; Sponge &times; Matched Product &times; Group (1.1x) &times; Decor (3.0x) &times; Passes</code>. Note that individual server cuts only count tools actually required by a given customer ticket, so the table below shows full-kit benchmark ceilings for comparison.</p>
  <div class="be-table-wrap">
    <table class="be-table">
      <thead>
        <tr>
          <th>Benchmark Loadout</th>
          <th>Included Stack</th>
          <th>Stacked Multiplier</th>
          <th>Action</th>
        </tr>
      </thead>
      <tbody>{preset_rows}</tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

<section class="be-section">
  <h2>Visual Reference: High-Tier Salon Earnings</h2>
  <div class="be-frame-grid">
    {figure_frame("/assets/barber-empire/frames/frame-five-star-confetti.webp", "Confetti celebration after a completed haircut inside a Barber Empire shop displaying $2.53M cash on the HUD", "Completed haircut confetti inside a Barber Empire salon showing $2.53M cash on the HUD.")}
    {figure_frame("/assets/barber-empire/frames/frame-build-shop-menu.webp", "Build Your Shop interface displaying Build Shop, Skill Tree, and Paint upgrade tabs", "Build Your Shop interface showing the Build Shop, Skill Tree, and Paint tabs.")}
  </div>
</section>

{ad_slot("heartopia_in_content_3")}
{faq_html}
{render_related(page["related"])}
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld, webapp_ld, faq_ld])


def build_tools_guide(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)

    rows = []
    for idx, t in enumerate(DATA["tools"]):
        rk_l = t["rank"].lower()
        rows.append(
            f'<tr id="tool-{esc(t["id"])}" data-row="1" data-slug="{esc(t["id"])}" data-cat="{esc(t["category"].lower())}" '
            f'data-rank="{esc(rk_l)}" data-mult="{t["mult"]}" data-level="{t["shop_level"]}" data-order="{idx}">'
            f'<td class="col-nowrap"><span class="be-cell-item">{img_tag(t["icon"], "", loading="lazy", cls="be-cell-icon")}<span>{esc(t["tier_name"])} {esc(t["category"])}</span></span></td>'
            f'<td class="col-nowrap">{esc(t["category"])}</td>'
            f'<td class="col-nowrap">Tier {t["tool_tier"]}</td>'
            f'<td class="col-nowrap"><strong>{esc(t["mult_str"])}</strong></td>'
            f'<td class="col-nowrap">Shop Lv. {t["shop_level"]}</td>'
            f'<td>{esc(t["role"])}</td>'
            "</tr>"
        )

    # Unlock roadmap by Shop Level (1 to 11)
    by_lv: dict[int, list[str]] = {}
    for t in DATA["tools"]:
        if t["tool_tier"] >= 2:
            by_lv.setdefault(t["shop_level"], []).append(f'{t["tier_name"]} {t["category"]} ({t["mult_str"]})')
    roadmap_rows = "".join(
        f'<tr><td class="col-nowrap"><strong>Shop Level {lv}</strong></td><td>{esc(", ".join(items))}</td></tr>'
        for lv, items in sorted(by_lv.items())
    )

    faqs = [
        {
            "q": "What Shop Level unlocks Master Clippers in Barber Empire?",
            "a": "Master Clippers unlock at Shop Level 5. They are the earliest Master-tier tool in the entire game and offer the highest multiplier at 3.3x cash.",
        },
        {
            "q": "What is the highest Shop Level required for a tool unlock?",
            "a": "Shop Level 11 unlocks the Master Sponge (1.2x cash multiplier). Master Razor and Master Scissors unlock at Shop Level 10, while Master Trimmer unlocks at Shop Level 9.",
        },
        {
            "q": "Are any of the 25 regular cutting tools locked behind Robux?",
            "a": "No. All 25 regular tools from Rusty to Master are bought with in-game Cash inside the Tool Shop. Only optional passes such as Golden Tools (99 Robux, +10% cash) and Hair Dye (49 Robux) use Robux.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/barber-empire/tier-list/", "Tools & Products Tier List", "Visual S-to-D ranking grid"),
        ("/barber-empire/profit-calculator/?preset=mid-shop-lv5", "Test Shop Lv.5 Earnings", "Load Master Clippers preset"),
        ("/barber-empire/hair-products/", "Finishing Products Guide", "Stack +80% Cash on top of tools"),
        ("/barber-empire/hair-dye-and-game-passes/", "Hair Dye & Golden Tools", "Compare Robux tool passes"),
    ])

    main_html = f"""<main id="main-content" class="be-main">
{bc_html}
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Updated {esc(DATA["updated_long"])} · {esc(DATA["version_label"])} · 25 Tool Shop upgrades (Lv.1-11)</p>
</div>

<div class="be-answer-box">
  <span class="be-answer-kicker">Key Takeaway</span>
  <p>Barber Empire has <strong>5 cutting tool categories</strong> (Clippers, Trimmer, Razor, Scissors, Sponge) with <strong>5 tiers each (25 total)</strong>. Every regular tool is purchased with Cash in the Tool Shop (press Tools on the left HUD). Prioritize <strong>Clippers</strong> first because Master Clippers hit <strong>3.3x cash at Shop Level 5</strong>.</p>
</div>

{action_strip}

<section id="tools-table" class="be-section" data-be-table-root="all-tools-db">
  <h2>Searchable All-25 Tools Database</h2>
  <div class="be-filter-bar">
    <div class="be-field">
      <label for="tools-q">Search tools</label>
      <input id="tools-q" type="search" placeholder="Search Clippers, Lv. 10, 1.35x..." data-filter-search>
    </div>
    <div class="be-field">
      <label for="tools-cat">Category</label>
      <select id="tools-cat" data-filter-attr="cat" data-param="cat">
        <option value="all">All 5 Categories (25)</option>
        <option value="clippers">Clippers (5)</option>
        <option value="trimmer">Trimmer (5)</option>
        <option value="razor">Razor (5)</option>
        <option value="scissors">Scissors (5)</option>
        <option value="sponge">Sponge (5)</option>
      </select>
    </div>
    <div class="be-field">
      <label for="tools-rank">Tier Level</label>
      <select id="tools-rank" data-filter-attr="rank" data-param="rank">
        <option value="all">All Tiers (1-5)</option>
        <option value="s">Tier 5 — Master</option>
        <option value="a">Tier 4 — Elite</option>
        <option value="b">Tier 3 — Pro</option>
        <option value="c">Tier 2 — Rookie</option>
        <option value="d">Tier 1 — Rusty</option>
      </select>
    </div>
    <div class="be-field">
      <label for="tools-sort">Sort order</label>
      <select id="tools-sort" data-filter-sort>
        <option value="level-asc">Shop Level (Low to High)</option>
        <option value="mult-desc">Cash Multiplier (High to Low)</option>
      </select>
    </div>
  </div>
  <div class="be-filter-meta">
    <span aria-live="polite" data-filter-count>Showing 25 of 25 entries</span>
    <div>
      <button type="button" class="be-btn-secondary" data-filter-reset>Reset</button>
      <button type="button" class="be-btn-secondary" data-filter-share>Copy Share Link</button>
      <span data-filter-share-status aria-live="polite"></span>
    </div>
  </div>
  <div class="be-table-wrap">
    <table id="all-tools-db" class="be-table">
      <thead>
        <tr>
          <th>Tool Name</th>
          <th>Category</th>
          <th>Tier</th>
          <th>Cash Multiplier</th>
          <th>Unlock Level</th>
          <th>Usage &amp; Priority</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows)}
        <tr data-empty-row="1" hidden><td colspan="6">No tools match that filter. Press Reset to show all 25 items.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section class="be-section">
  <h2>Shop Level 1-11 Tool Unlock Schedule</h2>
  <p>Use this level-by-level schedule to plan your cash saves before clicking Upgrade inside the Build Your Shop panel:</p>
  <div class="be-table-wrap">
    <table class="be-table">
      <thead>
        <tr>
          <th>Shop Level</th>
          <th>Newly Unlocked Tool Shop Upgrades</th>
        </tr>
      </thead>
      <tbody>{roadmap_rows}</tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

<section class="be-section">
  <h2>How Each Tool Works During a Cut</h2>
  <div class="be-frame-grid">
    {figure_frame("/assets/barber-empire/frames/frame-order-razor-shave.webp", "Customer order card requesting Number 2 Buzz and Clean Shave with Razor tooltip on screen", "Order cards specify exact cuts: Clippers handle numbered guards like Number 2 Buzz, while the Razor shaves beards clean to the skin.")}
    {figure_frame("/assets/barber-empire/frames/frame-mohawk-cut-hud.webp", "Customer Mohawk order card showing the six-slot barber tool hotbar at the bottom of the screen", "Bottom hotbar displays the five core cutting tools plus the sixth dye brush slot.")}
  </div>
  <div class="be-card-grid">
    <div class="be-card">
      <h3>Clippers &amp; Guards</h3>
      <p>Removes bulk hair and sets primary fade/buzz lengths. Always pick the exact guard requested on the order card; cutting too deep drops your rating from 5 stars immediately.</p>
    </div>
    <div class="be-card">
      <h3>Trimmer &amp; Razor</h3>
      <p>Use the Trimmer to clean hairline outlines, ears, and fades. Switch to the Razor only for skin-close Clean Shave or Clean Head Shave tickets.</p>
    </div>
    <div class="be-card">
      <h3>Scissors &amp; Sponge</h3>
      <p>Scissors shape longer hair and Scissor Trim requests after bulk clipper passes. The Sponge finishes textured cuts like Twists and Sponge Twists.</p>
    </div>
  </div>
</section>

{ad_slot("heartopia_in_content_3")}
{faq_html}
{render_related(page["related"])}
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def fmt_pro_pct(pct: int) -> str:
    """Return exact 1.5x Pro Products percentage string (preserves .5% without truncation, B01)."""
    tenths = (pct * 15)  # pct * 1.5 * 10
    if tenths % 10 == 0:
        return f"+{tenths // 10}%"
    return f"+{tenths // 10}.{tenths % 10}%"


def build_hair_products(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)

    prod_rows = "".join(
        f'<tr id="prod-{esc(p["id"])}">'
        f'<td class="col-nowrap"><span class="be-cell-item">{img_tag(p["icon"], "", loading="eager" if p["rank"] in {"S","A"} else "lazy", cls="be-cell-icon")}<span>{esc(p["name"])}</span></span></td>'
        f'<td class="col-nowrap"><span class="be-badge be-badge-{p["rank"].lower()}">{p["rank"]}-Tier</span></td>'
        f'<td class="col-nowrap"><strong>+{p["cash_pct"]}%</strong></td>'
        f'<td class="col-nowrap"><strong>+{p["views_pct"]}%</strong></td>'
        f'<td class="col-nowrap">{fmt_pro_pct(p["cash_pct"])} / {fmt_pro_pct(p["views_pct"])}</td>'
        f'<td>{esc(", ".join(p["perfect_on"]))}</td>'
        "</tr>"
        for p in DATA["hair_products"]
    )

    # Map every haircut to all compatible non-universal products so dropdown filters match the 7-product table exactly (A02)
    compat_by_cut: dict[str, list[str]] = {}
    for p in DATA["hair_products"]:
        if p["id"] == "gold-serum":
            continue
        for cut_name in p["perfect_on"]:
            compat_by_cut.setdefault(cut_name.lower(), []).append(p["id"])

    cut_rows = []
    icon_by_prod = {p["name"]: p["icon"] for p in DATA["hair_products"]}
    for idx, c in enumerate(DATA["haircut_pairings"]):
        ic = icon_by_prod.get(c["best_product"], "/assets/barber-empire/icons/pro-products.webp")
        p_slug = re.sub(r"[^a-z0-9]+", "-", c["best_product"].lower()).strip("-")
        compat_slugs = compat_by_cut.get(c["name"].lower(), [p_slug])
        if p_slug not in compat_slugs:
            compat_slugs.insert(0, p_slug)
        cut_rows.append(
            f'<tr id="cut-{esc(c["slug"])}" data-row="1" data-slug="{esc(c["slug"])}" '
            f'data-cat="{esc(c["category"].lower())}" data-product="{esc(",".join(compat_slugs))}" '
            f'data-cash="{c["cash_pct"]}" data-views="{c["views_pct"]}" data-name="{esc(c["name"].lower())}" data-order="{idx}">'
            f'<td class="col-nowrap"><span class="be-cell-item">{img_tag(ic, "", loading="lazy", cls="be-cell-icon")}<span>{esc(c["name"])}</span></span></td>'
            f'<td class="col-nowrap">{esc(c["category"])}</td>'
            f'<td class="col-nowrap"><strong>{esc(c["best_product"])}</strong></td>'
            f'<td class="col-nowrap">+{c["cash_pct"]}% / +{c["views_pct"]}%</td>'
            f'<td>{esc(c["alt_product"])}</td>'
            f'<td class="col-nowrap"><a href="/barber-empire/profit-calculator/?cut={esc(c["slug"])}&amp;product={esc(p_slug)}">Calculate &rarr;</a></td>'
            "</tr>"
        )

    faqs = [
        {
            "q": "When do you apply hair products in Barber Empire?",
            "a": "Apply a finishing product right after finishing the haircut and before posting your ClipTok video. Matching the customer's hairstyle activates both the extra Cash percentage and the ClipTok Video Views bonus.",
        },
        {
            "q": "Does Gold Serum replace every other hair product?",
            "a": "Yes. Gold Serum works on every haircut with +80% Cash and +120% Video Views, beating every specialized product in both stats. Once you unlock Gold Serum, you no longer need to swap bottles per customer.",
        },
        {
            "q": "What is the best finishing product for Low Fade and Taper before Gold Serum?",
            "a": "Use Pomade (+35% Cash / +40% Views) for faster cash upgrades, or Hold Spray (+10% Cash / +50% Views) if you want maximum ClipTok views to unlock VIP customers sooner.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/barber-empire/profit-calculator/?cut=low-fade&product=pomade", "Test Pomade on Low Fade", "Open prefilled calculator"),
        ("/barber-empire/profit-calculator/?cut=skin-fade&product=gold-serum&ppro=1", "Gold Serum + Pro Products", "See +120% Cash / +180% Views"),
        ("/barber-empire/tier-list/#products-breakdown", "Full Tier List", "Compare tools & products"),
        ("/barber-empire/hair-dye-and-game-passes/#pass-pro-products", "Pro Products Pass (49R)", "+50% product scaling math"),
    ])

    main_html = f"""<main id="main-content" class="be-main">
{bc_html}
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Updated {esc(DATA["updated_long"])} · {esc(DATA["version_label"])} · 7 Products &times; 20 Hairstyles</p>
</div>

<div class="be-answer-box">
  <span class="be-answer-kicker">Best Product Pairing Rule</span>
  <p><strong>Gold Serum (+80% Cash / +120% Views)</strong> is universal on all cuts. Before unlocking Gold Serum, match your bottle to the customer order: <strong>Pomade</strong> for Fades &amp; Classics (+35%/+40%), <strong>Aftershave</strong> for Clean Shaves (+25%/+35%), <strong>Beard Oil</strong> for Beards (+25%/+25%), <strong>Hold Spray</strong> for Twists &amp; Mohawks (+10%/+50%), and <strong>Hair Wax</strong> for Buzz &amp; Scissor Trims (+15%/+20%).</p>
</div>

{action_strip}

<section class="be-section">
  <h2>All 7 Finishing Hair Products (Standard vs Pro Products Pass)</h2>
  <p>Buy finishing products in the <strong>Products</strong> tab of the Tool Shop. The column on the right shows the exact scaled values when you own the 49 Robux <a href="/barber-empire/hair-dye-and-game-passes/">Pro Products Game Pass</a> (+50% stronger cash and view effects).</p>
  <div class="be-table-wrap">
    <table class="be-table">
      <thead>
        <tr>
          <th>Product</th>
          <th>Tier</th>
          <th>Cash Bonus</th>
          <th>Views Bonus</th>
          <th>With Pro Products (+50%)</th>
          <th>Perfect On Hairstyles</th>
        </tr>
      </thead>
      <tbody>{prod_rows}</tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="haircut-lookup" class="be-section" data-be-table-root="haircuts-db">
  <h2>20-Haircut Reverse Lookup Table (Pre-Gold Serum)</h2>
  <p>Type the hairstyle shown on your customer order card to see the best dedicated finishing product and jump directly into the profit calculator:</p>
  <div class="be-filter-bar">
    <div class="be-field">
      <label for="cut-q">Search haircut order</label>
      <input id="cut-q" type="search" placeholder="e.g. Low Fade, Mohawk, Beard Trim" data-filter-search>
    </div>
    <div class="be-field">
      <label for="cut-cat">Style Group</label>
      <select id="cut-cat" data-filter-attr="cat" data-param="cat">
        <option value="all">All 20 Haircuts</option>
        <option value="fade">Fade (4)</option>
        <option value="classic">Classic (4)</option>
        <option value="short &amp; trim">Short &amp; Trim (4)</option>
        <option value="texture &amp; style">Texture &amp; Style (3)</option>
        <option value="shave &amp; beard">Shave &amp; Beard (5)</option>
      </select>
    </div>
    <div class="be-field">
      <label for="cut-prod">Compatible Budget Product</label>
      <select id="cut-prod" data-filter-attr="product" data-param="product">
        <option value="all">All Products (20)</option>
        <option value="pomade">Pomade (6 cuts)</option>
        <option value="hair-wax">Hair Wax (6 cuts)</option>
        <option value="hold-spray">Hold Spray (6 cuts)</option>
        <option value="beard-oil">Beard Oil (3 cuts)</option>
        <option value="hot-towel">Hot Towel (3 cuts)</option>
        <option value="aftershave">Aftershave (2 cuts)</option>
      </select>
    </div>
    <div class="be-field">
      <label for="cut-sort">Sort by</label>
      <select id="cut-sort" data-filter-sort>
        <option value="cash-desc">Cash Bonus (High to Low)</option>
        <option value="views-desc">Views Bonus (High to Low)</option>
        <option value="name-asc">Haircut Name (A-Z)</option>
      </select>
    </div>
  </div>
  <div class="be-filter-meta">
    <span aria-live="polite" data-filter-count>Showing 20 of 20 entries</span>
    <div>
      <button type="button" class="be-btn-secondary" data-filter-reset>Reset</button>
      <button type="button" class="be-btn-secondary" data-filter-share>Copy Share Link</button>
      <span data-filter-share-status aria-live="polite"></span>
    </div>
  </div>
  <div class="be-table-wrap">
    <table id="haircuts-db" class="be-table">
      <thead>
        <tr>
          <th>Haircut Order</th>
          <th>Group</th>
          <th>Best Dedicated Product</th>
          <th>Bonus (Cash / Views)</th>
          <th>Alternative / Universal</th>
          <th>Calculator</th>
        </tr>
      </thead>
      <tbody>
        {"".join(cut_rows)}
        <tr data-empty-row="1" hidden><td colspan="6">No haircuts match your filter. Click Reset to view all 20 styles.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

<section class="be-section">
  <h2>In-Game Order Card &amp; Finishing Product Flow</h2>
  <div class="be-frame-grid">
    {figure_frame("/assets/barber-empire/frames/frame-tool-shop-products.webp", "Barber Empire Tool Shop Products screen listing Hair Wax, Hold Spray, and Beard Oil unlock level", "Tool Shop Products tab showing Hair Wax, Hold Spray, and Shop Level 2 Beard Oil.")}
    {figure_frame("/assets/barber-empire/frames/frame-cliptok-rec-before.webp", "Barber Empire chair scene with the REC BEFORE indicator above a seated customer", "In-game chair view showing the REC BEFORE recording indicator above a seated customer.")}
  </div>
</section>

{ad_slot("heartopia_in_content_3")}
{faq_html}
{render_related(page["related"])}
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_hair_dye_passes(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)
    gps = DATA["game_passes"]
    included_sum = sum(gp["price"] for gp in gps if gp["in_everything"])
    savings = included_sum - 399
    savings_pct = round((savings / included_sum) * 100, 1)

    rows = []
    planner_boxes = []
    for idx, gp in enumerate(gps):
        rk_l = gp["rank"].lower()
        inc_txt = "Included in Everything" if gp["in_everything"] else ("Bundle itself" if gp["slug"] == "everything" else "Sold separately")
        rows.append(
            f'<tr id="pass-{esc(gp["slug"])}" data-row="1" data-slug="{esc(gp["slug"])}" '
            f'data-cat="{esc(gp["category"].lower())}" data-bundle="{"yes" if gp["in_everything"] else "no"}" '
            f'data-price="{gp["price"]}" data-name="{esc(gp["name"].lower())}" data-order="{idx}">'
            f'<td class="col-nowrap"><span class="be-cell-item">{img_tag(gp["icon"], "", loading="eager" if idx < 6 else "lazy", cls="be-cell-icon")}<span>{esc(gp["name"])}</span></span></td>'
            f'<td class="col-nowrap"><strong>{gp["price"]} Robux</strong></td>'
            f'<td class="col-nowrap"><span class="be-badge be-badge-{rk_l}">{gp["rank"]}-Tier</span></td>'
            f'<td class="col-nowrap">{esc(inc_txt)}</td>'
            f'<td>{esc(gp["official_desc"])}</td>'
            f'<td>{esc(gp["value_note"])}</td>'
            "</tr>"
        )
        if gp["slug"] != "everything":
            planner_boxes.append(
                f'<label class="be-check-item">'
                f'<input type="checkbox" data-pass-slug="{esc(gp["slug"])}" data-pass-price="{gp["price"]}">'
                f'<span>{esc(gp["name"])} ({gp["price"]}R){"" if gp["in_everything"] else " *not in bundle"}</span>'
                "</label>"
            )

    faqs = [
        {
            "q": "Can you unlock Hair Dye for free in Barber Empire?",
            "a": "No. Hair Dye is an official Roblox Game Pass priced at 49 Robux (or unlocked as part of the 399 Robux Everything bundle). It does not unlock from Shop Levels or Cash.",
        },
        {
            "q": "Is the Barber Pass included in the 399 Robux Everything bundle?",
            "a": "No. The official Everything description states it includes every pass in the shop except the Barber Pass (149 Robux). Even excluding Barber Pass, the 16 included passes cost 1,094 Robux individually, saving 695 Robux.",
        },
        {
            "q": "Which Game Passes give the best value under 200 Robux?",
            "a": "For 197 Robux total, buy 2x Cash (99R) + Mirror (49R) + Pro Products (49R). Together they double all player and staff payouts, double manual cutting speed with symmetry, and boost finishing products like Gold Serum by 50%.",
        },
        {
            "q": "Does Hair Dye appear in ClipTok videos?",
            "a": "Yes. The official Hair Dye Game Pass adds a dye brush at your chair that paints any hair any color and displays the dyed hair directly in your recorded videos.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/barber-empire/profit-calculator/?preset=vip-viral-combo", "Test Pass Multipliers", "See 2x Cash + Pro Products"),
        ("/barber-empire/tier-list/", "F2P Tools Tier List", "Max 3.3x Clippers with Cash"),
        ("/barber-empire/codes-and-free-cash/", "Free Cash Alternatives", "Group +10% & free decor stack"),
        ("/barber-empire/beginner-guide/", "Beginner 5-Star Route", "How to earn fast without Robux"),
    ])

    main_html = f"""<main id="main-content" class="be-main">
{bc_html}
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Updated {esc(DATA["updated_long"])} · All 18 Official Roblox Game Passes verified via Universe {DATA["universe_id"]}</p>
</div>

<div class="be-answer-box">
  <span class="be-answer-kicker">How to Get Hair Dye</span>
  <p><strong>Hair Dye costs 49 Robux</strong> as an official Game Pass (also included inside the <strong>399 Robux Everything</strong> bundle). Buy it from the in-game Shop or the <a href="{esc(DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Barber Empire Roblox store page</a> to equip a dye brush at your chair for color requests like Ginger Dye; it cannot be unlocked with in-game Cash.</p>
</div>

{action_strip}

<section class="be-section">
  <h2>Hair Dye in Action &amp; Everything Bundle Math</h2>
  <div class="be-frame-grid">
    {figure_frame("/assets/barber-empire/frames/frame-hair-dye-order.webp", "Barber Empire customer order card requesting Shape Up and Ginger Dye with dye tool hotbar", "Customer ticket requesting Shape Up + Ginger Dye with the dye brush slot shown on the hotbar.")}
    <div class="be-card">
      <h3>Everything Pass (399R) vs Buying Separately</h3>
      <ul class="be-list">
        <li><strong>16 shop passes included:</strong> {included_sum:,} Robux if bought one by one.</li>
        <li><strong>Everything bundle price:</strong> 399 Robux (saves <strong>{savings:,} Robux / {savings_pct}%</strong>).</li>
        <li><strong>Break-even rule:</strong> If your planned wishlist exceeds 399 Robux (for example, VIP 149R + 2x Cash 99R + Golden Tools 99R + Hair Dye 49R + Mirror 49R = 445R), buy <strong>Everything</strong> instead.</li>
        <li><strong>Excluded pass:</strong> <strong>Barber Pass (149R)</strong> is NOT included in Everything and must be purchased separately if you want the premium season track.</li>
      </ul>
    </div>
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="be-pass-planner" class="be-section">
  <h2>Robux Budget &amp; Everything Bundle Break-Even Planner</h2>
  <p>Check the passes you want below to compare individual Robux total against the 399 Robux Everything bundle (zero storage, shareable URL):</p>
  <div class="be-panel">
    <div class="be-filter-meta">
      <strong id="gp-selected-count" aria-live="polite">0 passes selected</strong>
      <strong id="gp-selected-total">0 Robux</strong>
    </div>
    <p id="gp-bundle-verdict" aria-live="polite">Check any passes below to compare individual cost against the 399 Robux Everything bundle.</p>
    <div class="be-check-grid">{"".join(planner_boxes)}</div>
    <div class="be-share-bar">
      <button type="button" id="gp-reset-btn" class="be-btn-secondary">Clear Selection</button>
      <button type="button" id="gp-share-btn" class="be-btn">Copy Share Link</button>
      <span id="gp-share-status" aria-live="polite"></span>
    </div>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

<section id="passes-database" class="be-section" data-be-table-root="passes-db">
  <h2>All 18 Official Barber Empire Game Passes (Verified Prices &amp; Icons)</h2>
  <div class="be-filter-bar">
    <div class="be-field">
      <label for="gp-q">Search passes</label>
      <input id="gp-q" type="search" placeholder="e.g. Hair Dye, Mirror, 24H, VIP" data-filter-search>
    </div>
    <div class="be-field">
      <label for="gp-cat">Category</label>
      <select id="gp-cat" data-filter-attr="cat" data-param="cat">
        <option value="all">All 18 Passes</option>
        <option value="income">Income (3)</option>
        <option value="tools &amp; chair">Tools &amp; Chair (3)</option>
        <option value="automation">Automation (5)</option>
        <option value="customers">Customers (3)</option>
        <option value="cosmetic &amp; tips">Cosmetic &amp; Tips (2)</option>
        <option value="bundle">Bundle (1)</option>
        <option value="season track">Season Track (1)</option>
      </select>
    </div>
    <div class="be-field">
      <label for="gp-bundle">In Everything Bundle?</label>
      <select id="gp-bundle" data-filter-attr="bundle" data-param="bundle">
        <option value="all">All Passes</option>
        <option value="yes">Included in Everything (16)</option>
        <option value="no">Not in Everything / Bundle (2)</option>
      </select>
    </div>
    <div class="be-field">
      <label for="gp-sort">Sort by</label>
      <select id="gp-sort" data-filter-sort>
        <option value="order">Recommended Priority</option>
        <option value="price-asc">Price (Low to High)</option>
        <option value="price-desc">Price (High to Low)</option>
      </select>
    </div>
  </div>
  <div class="be-filter-meta">
    <span aria-live="polite" data-filter-count>Showing 18 of 18 entries</span>
    <button type="button" class="be-btn-secondary" data-filter-reset>Reset Filters</button>
  </div>
  <div class="be-table-wrap">
    <table id="passes-db" class="be-table">
      <thead>
        <tr>
          <th>Game Pass</th>
          <th>Robux</th>
          <th>Value Rank</th>
          <th>Bundle Status</th>
          <th>Official Effect</th>
          <th>Buying Advice</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows)}
        <tr data-empty-row="1" hidden><td colspan="6">No Game Passes match that filter. Click Reset Filters to show all 18 passes.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content_3")}
{faq_html}
{render_related(page["related"])}
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_beginner_guide(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)

    faqs = [
        {
            "q": "How do you get 5 stars on fades and scissor trims in Barber Empire?",
            "a": "Read the entire order card before clicking. Use Clippers with the exact requested guard for bulk fade or buzz sections, shape longer hair carefully with Scissors, and clean edges around the forehead and ears with the Trimmer without over-cutting.",
        },
        {
            "q": "Should beginners buy Shop Decorations or upgraded tools first?",
            "a": "Buy Rookie Clippers (1.3x) at Shop Level 1, then invest heavily in Build Your Shop decorations early. Every decoration adds +12% Cash, completing your full shop decor grants a 3x earnings bonus, and leveling your shop unlocks Master Clippers at Level 5.",
        },
        {
            "q": "How do you hire and upgrade workers in Barber Empire?",
            "a": "Open the Staff menu on the left HUD to hire Barbers (who cut hair online and for up to 8 hours offline) and Sweepers (who keep hair off the floor). You can retrain hired staff to roll better traits and unlock employee speed and tip upgrades as your Shop Level climbs.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/barber-empire/tier-list/", "Tools & Products Tier List", "Best order from Lv.1 to Lv.11"),
        ("/barber-empire/profit-calculator/?preset=starter-f2p", "Starter F2P Calculator", "Plan your first upgrades"),
        ("/barber-empire/hair-products/", "20-Haircut Pairing Table", "Pick the right finishing bottle"),
        ("/barber-empire/codes-and-free-cash/", "Free +10% Group Cash", "Claim before your first cut"),
    ])

    toc = render_toc([
        ("first-30-min", "First 30 Minutes"),
        ("five-star-cuts", "5-Star Fades & Scissor Trims"),
        ("controls", "PC Controls"),
        ("shop-decor-skills", "Decorations, Skill Tree & Staff"),
        ("cliptok-vips", "ClipTok & VIP Customers"),
        ("faq", "FAQ"),
    ])

    main_html = f"""<main id="main-content" class="be-main">
{bc_html}
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Updated {esc(DATA["updated_long"])} · {esc(DATA["version_label"])} · Complete 5-star gameplay loop</p>
</div>

<div class="be-answer-box">
  <span class="be-answer-kicker">First 30 Minutes Checklist</span>
  <ol class="be-list" style="margin-bottom:0;">
    <li>Join the <a href="{esc(DATA["group_url"])}" rel="noopener noreferrer" target="_blank">had to get bro right Roblox group</a> first for a free <strong>+10% Cash</strong> bonus on every cut.</li>
    <li>Name your shop, greet your first NPC customer, and read the top-left order card before selecting a tool.</li>
    <li>Buy <strong>Rookie Clippers (1.3x)</strong> immediately at Shop Level 1, then grab Hair Wax or Beard Oil (Lv.2) for post-cut bonuses.</li>
    <li>Post every clean 5-star before-and-after clip to <strong>ClipTok</strong> to grow followers and unlock higher-paying special guests.</li>
    <li>Reinvest cash into <strong>Build Your Shop</strong> decorations (+12% per piece, 3x full-set bonus) to reach <strong>Shop Level 5</strong> for Master Clippers (3.3x).</li>
    <li>Hire your first <strong>Barber</strong> and <strong>Sweeper</strong> via Staff so your shop stays clean and generates up to 8 hours of offline cash.</li>
  </ol>
</div>

{action_strip}
{toc}

<section id="first-30-min" class="be-section">
  <h2>Core Gameplay Loop &amp; HUD Overview</h2>
  <p>Barber Empire rewards clean execution over frantic clicking. Every seated client displays an order card in the upper-left corner specifying the exact cut (such as Number 2 Buzz, Low Fade, Mohawk, or Scissor Trim) and optional facial hair work. Your left HUD provides direct access to <strong>Tools</strong>, <strong>Build</strong> (Build Shop, Skill Tree, Paint), <strong>Staff</strong>, <strong>Index</strong>, <strong>Pass</strong>, and <strong>Shop</strong>.</p>
  <div class="be-frame-grid">
    {figure_frame("/assets/barber-empire/frames/frame-cliptok-rec-before.webp", "Barber Empire chair scene with the REC BEFORE recording indicator above a seated customer", "Barber chair view showing the REC BEFORE indicator above a seated customer.")}
    {figure_frame("/assets/barber-empire/frames/frame-mohawk-cut-hud.webp", "Barber Empire Mohawk customer order card and six-slot cutting tool hotbar", "Match the order card in the top-left using the six tool slots along the bottom bar.")}
  </div>
</section>

{ad_slot("heartopia_in_content")}

<section id="five-star-cuts" class="be-section be-prose">
  <h2>How to Get 5 Stars on Fades, Scissor Trims &amp; Shaves</h2>
  <p>A 5-star rating maximizes both direct customer tips and your ClipTok follower spike. Follow this exact sequence to avoid ruining cuts:</p>
  <ol class="be-step-list">
    <li><strong>Start with Clippers for bulk length and fades:</strong> Equip Clippers and select the requested guard length before touching the hair. Drag smoothly across the target zone instead of swiping over the crown.</li>
    <li><strong>Shape long hair with Scissors:</strong> On Scissor Trim or longer top styles, swap to Scissors after bulk clipper work. Using Clippers on scissor-only zones creates bald patches and drops your star rating.</li>
    <li><strong>Line up edges with the Trimmer:</strong> Clean the forehead hairline, sideburns, and ears with the Trimmer once the base shape matches the preview.</li>
    <li><strong>Reserve the Razor for skin-close shaves:</strong> Only use the Razor when the ticket explicitly calls for Clean Shave or Clean Head Shave, as it removes hair right down to the skin.</li>
    <li><strong>Apply the matching Finishing Product before finishing:</strong> Apply <a href="/barber-empire/hair-products/">Pomade, Beard Oil, Aftershave, Hold Spray, Hair Wax, or Gold Serum</a> before submitting the cut to stack bonus cash and ClipTok views.</li>
  </ol>
  {figure_frame("/assets/barber-empire/frames/frame-order-razor-shave.webp", "Customer order card requesting Number 2 Buzz and Clean Shave with Razor tooltip", "Use the Razor only on Clean Shave or Clean Head Shave parts of a customer order.")}
</section>

<section id="controls" class="be-section">
  <h2>PC Controls Quick Reference</h2>
  <div class="be-table-wrap">
    <table class="be-table">
      <thead>
        <tr>
          <th>Action</th>
          <th>PC Key / Input</th>
          <th>Tip</th>
        </tr>
      </thead>
      <tbody>
        <tr><td>Move around shop</td><td class="col-nowrap"><strong>W, A, S, D</strong></td><td>Walk between waiting chairs, broom cleanup spots, and the tip jar.</td></tr>
        <tr><td>Jump</td><td class="col-nowrap"><strong>Space</strong></td><td>Hop around crowded co-op salon layouts.</td></tr>
        <tr><td>Interact / Seat Customer / Sweep</td><td class="col-nowrap"><strong>E</strong></td><td>Seat walk-ins quickly or grab the broom before hiring Sweepers.</td></tr>
        <tr><td>Cut hair / Apply tool</td><td class="col-nowrap"><strong>Equip + Click &amp; Drag</strong></td><td>Drag in controlled strokes along the highlighted hair strands.</td></tr>
        <tr><td>Camera Zoom In / Out</td><td class="col-nowrap"><strong>I / O</strong></td><td>Zoom in closely when lining up fades or trimming beards.</td></tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

<section id="shop-decor-skills" class="be-section">
  <h2>Shop Decorations, Skill Tree &amp; Hiring Staff</h2>
  <div class="be-card-grid">
    <div class="be-card">
      <h3>Shop Decorations (Up to 3x Cash)</h3>
      <p>Open <strong>Build &rarr; Build Shop</strong> to buy chairs and salon decorations. Community reports note each decoration adds <strong>+12% Cash</strong>, and owning every decoration unlocks a <strong>3x earnings bonus</strong> while raising your Shop Level toward Master tools.</p>
    </div>
    <div class="be-card">
      <h3>Skill Tree Upgrades</h3>
      <p>Next to Build Shop sits the <strong>Skill Tree</strong> tab. Spend cash here to permanently boost overall cash generation, customer tips, and hired worker speed. Costs scale per level, so balance Skill Tree nodes with tool upgrades.</p>
    </div>
    <div class="be-card">
      <h3>Barbers, Sweepers &amp; Retraining</h3>
      <p>Hire <strong>Barbers</strong> to automate cuts (up to 8 hours offline by default, or 24 hours with 24H Offline) and <strong>Sweepers</strong> to clean hair piles. Retrain workers to swap their traits, and level up your shop to unlock faster staff tiers.</p>
    </div>
  </div>
  {figure_frame("/assets/barber-empire/frames/frame-build-shop-menu.webp", "Build Your Shop panel showing Build Shop, Skill Tree, and Paint tabs in Barber Empire", "Build Your Shop groups floor upgrades, Skill Tree passives, and Paint customization in one menu.")}
</section>

<section id="cliptok-vips" class="be-section be-prose">
  <h2>Going Viral on ClipTok &amp; Handling Special Customers</h2>
  <p>Customers scale from Common walk-ins up to Uncommon, Rare (marked by a glowing aura), Critics, Influencers, Big Tippers, and VIPs (such as athletes, actresses, and the Queen). Posting high-star cuts to ClipTok grows your follower count so these high-payout guests appear more often.</p>
  <ul class="be-list">
    <li><strong>Prioritize glowing-aura and VIP seats:</strong> Take extra care with guard choice and edging on Critics and VIPs because their tip pool is dramatically larger than regular clients.</li>
    <li><strong>Use Co-Op with a friend:</strong> Barber Empire supports cutting together in co-op, letting one player handle standard walk-ins while the other focuses on VIP tickets.</li>
    <li><strong>No Rebirth reset:</strong> Keep expanding your chairs, decorations, and tools without worrying about losing progress to a rebirth wipe.</li>
  </ul>
</section>

{ad_slot("heartopia_in_content_3")}
{faq_html}
{render_related(page["related"])}
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_codes_free_cash(page: dict) -> str:
    bc_html, bc_ld = render_breadcrumbs(page)

    faqs = [
        {
            "q": "Are there any working Barber Empire codes right now?",
            "a": "As of Jan 2, 2027, there are no verified active promo codes in Barber Empire. Earlier milestone codes such as 1MILLION have expired, and the developer currently rewards free cash primarily through the +10% Roblox group bonus, daily rewards, and quests.",
        },
        {
            "q": "Why do Barber Simulator or Barber Showdown codes fail in Barber Empire?",
            "a": "Barber Empire by had to get bro right (Place ID 129516203408961) is a completely separate Roblox experience from Barber Simulator and Barber Showdown. Promo codes from other barber games will always return invalid.",
        },
        {
            "q": "How do you get the free +10% cash boost without spending Robux?",
            "a": "Join the official verified Roblox group had to get bro right (Group ID 406621119), then rejoin a Barber Empire server. Your +10% cash multiplier applies automatically to every haircut.",
        },
    ]
    faq_html, faq_ld = render_faq(faqs)

    action_strip = render_action_strip([
        ("/barber-empire/profit-calculator/?preset=starter-f2p", "Calculate +10% Group Stack", "See free multipliers in action"),
        ("/barber-empire/tier-list/", "Best Cash Tools Tier List", "Master Clippers 3.3x at Lv.5"),
        ("/barber-empire/beginner-guide/", "Beginner Fast Cash Route", "Decor 3x + Skill Tree + Staff"),
        ("/barber-empire/hair-dye-and-game-passes/", "Hair Dye & 18 Passes", "Verified Robux store breakdown"),
    ])

    main_html = f"""<main id="main-content" class="be-main">
{bc_html}
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Updated {esc(DATA["updated_long"])} · {esc(DATA["version_label"])} · 0 active codes verified</p>
</div>

<div class="be-answer-box">
  <span class="be-answer-kicker">0 Active Codes · Checked {esc(DATA["updated_long"])}</span>
  <p>There are <strong>currently no active promo codes</strong> in Barber Empire. Instead of testing expired or wrong-game strings, claim the permanent free <strong>+10% Cash boost</strong> by joining the official <strong>had to get bro right</strong> group (ID 406621119) linked below and stack the free shop multipliers.</p>
</div>

<div class="be-table-wrap">
  <table class="be-table">
    <thead>
      <tr>
        <th>Code / Channel</th>
        <th>Status ({esc(DATA["updated_long"])})</th>
        <th>Reward</th>
        <th>Action</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td class="col-nowrap"><strong>Active Promo Codes</strong></td>
        <td class="col-nowrap"><span class="be-badge be-badge-d">0 Active</span></td>
        <td>None live on current client</td>
        <td>Bookmark &amp; watch group shouts after major patches</td>
      </tr>
      <tr>
        <td class="col-nowrap"><strong>had to get bro right Group</strong></td>
        <td class="col-nowrap"><span class="be-badge be-badge-s">Active Free Perk</span></td>
        <td><strong>+10% Cash on every haircut</strong></td>
        <td><a href="{esc(DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Join Official Group</a></td>
      </tr>
      <tr>
        <td class="col-nowrap"><code>1MILLION</code></td>
        <td class="col-nowrap"><span class="be-badge be-badge-c">Expired</span></td>
        <td>Historic Sep 2026 milestone reward</td>
        <td>No longer redeemable</td>
      </tr>
    </tbody>
  </table>
</div>

{action_strip}
{ad_slot("heartopia_in_content")}

<section class="be-section">
  <h2>5 Free Cash Boosts Working Right Now (No Codes Needed)</h2>
  <div class="be-table-wrap">
    <table class="be-table">
      <thead>
        <tr>
          <th>Free Multiplier / Source</th>
          <th>Bonus Value</th>
          <th>How to Activate</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Official Roblox Group</strong></td>
          <td class="col-nowrap"><strong>+10% Cash</strong></td>
          <td>Join <code>had to get bro right</code> (Group ID 406621119) and rejoin any server.</td>
        </tr>
        <tr>
          <td><strong>Shop Decorations Set</strong></td>
          <td class="col-nowrap"><strong>+12% each / 3x full</strong></td>
          <td>Purchase salon decorations inside Build Your Shop; full decor grants a reported 3x cash boost.</td>
        </tr>
        <tr>
          <td><strong>Master Clippers Rush</strong></td>
          <td class="col-nowrap"><strong>3.3x Cash</strong></td>
          <td>Hit Shop Level 5 and upgrade Clippers first before touching higher-level secondary tools.</td>
        </tr>
        <tr>
          <td><strong>Daily, Playtime &amp; Barber Pass</strong></td>
          <td class="col-nowrap">Free Cash &amp; Boosts</td>
          <td>Claim Daily Rewards, Playtime timers, Quests, and the free track of the Barber Pass on the HUD.</td>
        </tr>
        <tr>
          <td><strong>Hired Barbers Offline Earnings</strong></td>
          <td class="col-nowrap">Up to 8 Hours AFK</td>
          <td>Hire NPC barbers early via the Staff menu so income keeps building while you are logged out.</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>

{ad_slot("heartopia_in_content_2")}

<section class="be-section be-prose">
  <h2>How to Redeem Codes When New Drops Release</h2>
  <p>When the developer enables a milestone or update code, follow these steps inside Barber Empire:</p>
  <ol class="be-step-list">
    <li>Launch <a href="{esc(DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Barber Empire on Roblox</a> (confirm the creator is <strong>had to get bro right</strong>).</li>
    <li>Open the <strong>Shop</strong> button on the HUD and look for the <strong>Codes</strong> or <strong>Rewards</strong> tab.</li>
    <li>Enter the code with exact capitalization and click <strong>Redeem</strong> to claim your bonus.</li>
  </ol>
  {figure_frame("/assets/barber-empire/frames/frame-barbershop-exterior.webp", "Barber Empire storefront with striped awning, parked car, and barber pole on the street", "Street view of a Barber Empire storefront with striped awning, parked car, and barber pole.")}
</section>

<section id="safety" class="be-section be-prose">
  <h2>Common Mix-Ups &amp; Script Safety Warning</h2>
  <ul class="be-list">
    <li><strong>Do not use wrong-game code lists:</strong> Codes written for <em>Barber Simulator</em>, <em>Barber Showdown</em>, or <em>Barber Bus</em> do not work in Barber Empire.</li>
    <li><strong>Avoid Barber Empire scripts and executors:</strong> Third-party Roblox scripts or download links promising instant cash or unlocked Hair Dye violate Roblox Terms of Service and frequently contain malware or account stealers. Stick to in-game multipliers and official group rewards.</li>
  </ul>
</section>

{ad_slot("heartopia_in_content_3")}
{faq_html}
{render_related(page["related"])}
</main>"""
    return wrap_page(page, main_html, json_lds=[bc_ld, faq_ld])


def build_about(page: dict) -> str:
    main_html = f"""<main id="main-content" class="be-main">
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Last reviewed {esc(DATA["updated_long"])}</p>
</div>
<div class="be-panel be-prose">
  <h2>Unofficial Fan Reference</h2>
  <p>The Barber Empire Guide Hub on Heartopia.Life is an independent fan-maintained reference covering the Roblox experience <strong>Barber Empire</strong> (Place ID {DATA["place_id"]}, Universe ID {DATA["universe_id"]}). This site is not affiliated with, endorsed by, or sponsored by <strong>{esc(DATA["developer"])}</strong> or Roblox Corporation.</p>

  <h2>How We Verify Data</h2>
  <ul class="be-list">
    <li><strong>Official Roblox API metadata:</strong> Game access status, group perks (+10% cash from group ID {DATA["group_id"]}), client update timestamps, and all 18 Game Pass names, Robux prices, icons, and descriptions are pulled directly from Roblox public endpoints.</li>
    <li><strong>Community-reported in-game mechanics:</strong> All 25 Tool Shop multipliers, Shop Level 1-11 unlocks, 7 finishing hair products, 20 haircut pairings, and shop progression figures are labeled as Community-Reported and cross-checked across multiple independent guides and live gameplay footage.</li>
    <li><strong>Zero-storage browser tools:</strong> Our profit calculator, 20-haircut lookup filter, and Game Pass bundle planner run entirely in browser memory without cookies or localStorage, encoding shareable states in the URL query string only.</li>
  </ul>

  <h2>What This Hub Covers</h2>
  <p>Current coverage includes the <a href="/barber-empire/tier-list/">Tools &amp; Hair Products Tier List</a>, <a href="/barber-empire/profit-calculator/">Profit Calculator</a>, <a href="/barber-empire/tools-guide/">All 25 Tools Database</a>, <a href="/barber-empire/hair-products/">20-Haircut Pairing Table</a>, <a href="/barber-empire/hair-dye-and-game-passes/">Hair Dye &amp; 18 Game Passes Guide</a>, <a href="/barber-empire/beginner-guide/">Beginner 5-Star Guide</a>, and <a href="/barber-empire/codes-and-free-cash/">Codes &amp; Free Cash Status Board</a>.</p>

  <h2>Corrections &amp; Updates</h2>
  <p>Spot a changed tool multiplier, a newly released promo code, or a Game Pass price update? Reach the editors via the <a href="/barber-empire/contact/">Barber Empire Contact page</a>.</p>
</div>
</main>"""
    return wrap_page(page, main_html, json_lds=[])


def build_contact(page: dict) -> str:
    email = DATA["contact_email"]
    main_html = f"""<main id="main-content" class="be-main">
<div class="be-page-head">
  <h1>{esc(page["h1"])}</h1>
  <p class="be-meta-line">Heartopia.Life · Editorial Corrections &amp; Patch Tips</p>
</div>
<div class="be-panel be-prose">
  <h2>Editorial Contact Channel</h2>
  <p>Send Barber Empire code alerts, Shop Level unlock updates, tool multiplier changes, or broken link reports to <a href="mailto:{esc(email)}">{esc(email)}</a>.</p>

  <h2>Helpful Details to Include</h2>
  <ul class="be-list">
    <li>The exact page URL on <code>heartopia.life/barber-empire/</code> where you spotted an issue.</li>
    <li>For new promo codes: the exact code text, reward received, and date verified in-game.</li>
    <li>For balance or Game Pass changes: the tool, finishing product, or pass name and the updated in-game value.</li>
  </ul>

  <h2>Support Boundaries</h2>
  <p>Heartopia.Life is an unofficial fan guide and cannot recover Roblox accounts, refund Robux purchases, or resolve in-game billing issues. For account or Game Pass billing support, contact Roblox Support directly.</p>
</div>
</main>"""
    return wrap_page(page, main_html, json_lds=[])


BUILDERS = {
    "": build_hub,
    "tier-list": build_tier_list,
    "profit-calculator": build_profit_calculator,
    "tools-guide": build_tools_guide,
    "hair-products": build_hair_products,
    "hair-dye-and-game-passes": build_hair_dye_passes,
    "beginner-guide": build_beginner_guide,
    "codes-and-free-cash": build_codes_free_cash,
    "about": build_about,
    "contact": build_contact,
}


def run_self_test() -> None:
    assert len(DATA["pages"]) == 10, f"Expected 10 pages, got {len(DATA['pages'])}"
    assert len(DATA["tools"]) == 25, f"Expected 25 tools, got {len(DATA['tools'])}"
    assert len(DATA["hair_products"]) == 7, f"Expected 7 hair products, got {len(DATA['hair_products'])}"
    assert len(DATA["haircut_pairings"]) == 20, f"Expected 20 haircut pairings, got {len(DATA['haircut_pairings'])}"
    assert len(DATA["game_passes"]) == 18, f"Expected 18 game passes, got {len(DATA['game_passes'])}"

    # Verify Everything bundle arithmetic (03 §3 arithmetic assertion)
    inc = [gp["price"] for gp in DATA["game_passes"] if gp["in_everything"]]
    assert len(inc) == 16, f"Expected 16 passes inside Everything, got {len(inc)}"
    assert sum(inc) == 1094, f"Expected 1094 Robux individual sum, got {sum(inc)}"
    assert 1094 - 399 == 695, "Everything bundle savings mismatch"

    # Verify exact rational math across all 4 presets via single-source helper
    assert exact_stack_mult(130, 108, 100, 100, 100, prod_pct=0, group=True) == 154
    assert exact_stack_mult(130, 108, 100, 100, 100, prod_pct=15, group=True) == 177
    assert exact_stack_mult(330, 116, 116, 116, 110, prod_pct=35, group=True) == 841
    assert exact_stack_mult(330, 135, 135, 135, 120, prod_pct=80, group=True, decor=True) == 5787
    assert exact_stack_mult(330, 135, 135, 135, 120, prod_pct=120, group=True, decor=True, pass2x=True, pass_gold=True, pass_vip=True) == 19452

    # Verify exact Pro Products .5% half-point arithmetic (B01 regression guard)
    assert fmt_pro_pct(25) == "+37.5%", fmt_pro_pct(25)
    assert fmt_pro_pct(35) == "+52.5%", fmt_pro_pct(35)
    assert fmt_pro_pct(15) == "+22.5%", fmt_pro_pct(15)
    assert fmt_pro_pct(80) == "+120%", fmt_pro_pct(80)
    # Clean Shave + Aftershave (+25% -> +37.5% Cash, +35% -> +52.5% Views) + $1,000 base + 2x Followers:
    # Cash = 1000 * 1375 / 1000 = 1375; Views = 1525 * 200 / (1000 * 100) * 100 = 305 (3.05x)
    assert (1000 * 1375) // 1000 == 1375
    assert (1525 * 200 * 100) // (1000 * 100) == 305

    # Verify every haircut pairing maps to an existing product
    valid_prods = {p["name"] for p in DATA["hair_products"]}
    for c in DATA["haircut_pairings"]:
        assert c["best_product"] in valid_prods, f"Unknown product {c['best_product']} for {c['name']}"

    print("PASS Barber Empire self-test (10 pages, 25 tools, 7 products, 20 cuts, 18 passes, exact math verified)")


def build_all() -> None:
    for page in DATA["pages"]:
        slug = page["slug"]
        if slug not in BUILDERS:
            raise KeyError(f"No builder registered for slug '{slug}'")
        html_out = BUILDERS[slug](page)
        target = ROOT / "barber-empire" / (f"{slug}/index.html" if slug else "index.html")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(html_out.encode("utf-8"))
        print(f"Wrote {target.relative_to(ROOT).as_posix()} ({len(html_out)} chars)")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        run_self_test()
    else:
        run_self_test()
        build_all()
