"""Build the Cozy Repair GAME_HUB section (16 pages) on Heartopia.Life (stdlib-only)."""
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
PAGES_PATH = ROOT / "data/cozy-repair-pages.json"
DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))

# Inherit reviewed NitroPay / GA4 / Umami integration blocks from Loftia reference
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


def figure_block(src: str, alt: str, caption: str, *, loading: str = "lazy") -> str:
    return (
        f'<figure class="crp-figure">'
        f'{img_tag(src, alt, loading=loading)}'
        f'<figcaption>{esc(caption)}</figcaption>'
        f'</figure>'
    )


def action_strip(items: list[tuple[str, str]]) -> str:
    links = "".join(
        f'<a href="{esc(href)}"><span>{esc(label)}</span><span aria-hidden="true">&rarr;</span></a>'
        for label, href in items
    )
    cols_cls = " cols-3" if len(items) == 6 else (" cols-4" if len(items) == 4 else "")
    return f'<div class="crp-action-strip{cols_cls}" aria-label="Next repair steps">{links}</div>'


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    nav_html = "".join(nav_links)
    svg_mark = (
        '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none">'
        '<rect x="3" y="4" width="18" height="16" rx="2.5" stroke="#f0b429" stroke-width="2"/>'
        '<path d="M7 9h10M7 13h6M15.5 13.5l2.5 2.5" stroke="#f7fbfb" stroke-width="2" stroke-linecap="round"/>'
        '<circle cx="15" cy="13" r="1.4" fill="#f0b429"/>'
        "</svg>"
    )
    return (
        '<header class="crp-header"><div class="crp-header-inner">'
        '<a class="crp-brand" href="/cozy-repair/">'
        f'<span class="crp-brand-mark">{svg_mark}</span>'
        '<span class="crp-brand-text">'
        '<span class="crp-brand-title">Cozy Repair</span>'
        '<span class="crp-brand-sub">Workbench &amp; Device Guides</span>'
        "</span></a>"
        f'<nav class="crp-nav" aria-label="Cozy Repair navigation">{nav_html}</nav>'
        '<details class="crp-mobile-nav"><summary>Menu</summary>'
        f'<nav aria-label="Cozy Repair mobile navigation">{nav_html}</nav>'
        "</details></div></header>"
    )


def render_footer() -> str:
    ft = DATA["footer"]
    cols = []
    cols.append(
        '<div class="footer-col">'
        "<h2>Cozy Repair Guide</h2>"
        f'<p>{esc(ft["brand_blurb"])}</p>'
        "</div>"
    )
    for col in ft["columns"]:
        lis = "".join(f'<li><a href="{esc(l["href"])}">{esc(l["label"])}</a></li>' for l in col["links"])
        cols.append(f'<div class="footer-col"><h2>{esc(col["title"])}</h2><ul>{lis}</ul></div>')
    rec_lis = "".join(
        f'<li><a href="{esc(u["href"])}">{esc(u["label"])}</a>'
        f'<span class="footer-meta-date">Updated {esc(u["date"])} · v{esc(DATA["version"])}</span></li>'
        for u in ft["recent_updates"]
    )
    cols.append(f'<div class="footer-col"><h2>Recent Updates</h2><ul>{rec_lis}</ul></div>')
    off_lis = "".join(
        f'<li><a href="{esc(o["href"])}" target="_blank" rel="noopener noreferrer">{esc(o["label"])}</a></li>'
        for o in ft["official_links"]
    )
    cols.append(f'<div class="footer-col"><h2>Official Stores</h2><ul>{off_lis}</ul></div>')

    return (
        '<footer class="site-footer"><div class="site-footer-inner">'
        f'<div class="footer-grid">{"".join(cols)}</div>'
        '<div class="footer-bottom">'
        f'<span>&copy; 2026 Heartopia.Life &middot; Unofficial Cozy Repair™ fan guide (v{esc(DATA["version"])})</span>'
        '<div class="footer-bottom-links">'
        '<a href="/cozy-repair/about/">About</a>'
        '<a href="/cozy-repair/contact/">Contact</a>'
        '<a href="/privacy/#cozy-repair">Privacy</a>'
        '<a href="/#more-games">More games</a>'
        "</div></div></div></footer>"
    )


def render_related(slugs: list[str]) -> str:
    cards = []
    for s in slugs:
        p = PAGES_BY_SLUG[s]
        cards.append(
            f'<a class="crp-related-card" href="{esc(p["url"])}">'
            f'<strong>{esc(p["h1"])}</strong>'
            f'<span>{esc(p["description"])}</span>'
            "</a>"
        )
    return (
        '<section class="crp-section" id="related" aria-labelledby="related-heading">'
        '<h2 id="related-heading">Related Cozy Repair Guides</h2>'
        f'<div class="crp-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_faq_section(faqs: list[dict]) -> str:
    items = "".join(
        f'<details class="crp-faq-item"><summary>{esc(item["q"])}</summary><p>{esc(item["a"])}</p></details>'
        for item in faqs
    )
    return (
        '<section class="crp-section" id="faq" aria-labelledby="faq-heading">'
        '<h2 id="faq-heading">Frequently Asked Questions</h2>'
        f'<div class="crp-faq-list">{items}</div>'
        "</section>"
    )


def breadcrumb_html_and_ld(page: dict) -> tuple[str, dict]:
    items = [{"@type": "ListItem", "position": 1, "name": "Cozy Repair", "item": SITE + "/cozy-repair/"}]
    if page["slug"]:
        items.append({"@type": "ListItem", "position": 2, "name": page["h1"], "item": SITE + page["url"]})
        nav = (
            '<nav class="crp-breadcrumb" aria-label="Breadcrumb">'
            '<a href="/cozy-repair/">Cozy Repair</a>'
            '<span aria-hidden="true">/</span>'
            f'<span aria-current="page">{esc(page["section"])}</span>'
            "</nav>"
        )
    else:
        nav = ""
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}
    return nav, ld


def wrap_doc(page: dict, main_html: str, *, body_cls_extra: str = "", faqs: list[dict] | None = None) -> str:
    is_plain = bool(page.get("plain"))
    is_hub = page["slug"] == ""
    theme_v = asset_ver("/assets/cozy-repair/theme.css")
    app_v = asset_ver("/assets/cozy-repair/app.js")
    css_links = [f'<link rel="stylesheet" href="/assets/cozy-repair/theme.css?v={theme_v}">']
    if is_hub:
        hub_v = asset_ver("/assets/cozy-repair/hub.css")
        css_links.append(f'<link rel="stylesheet" href="/assets/cozy-repair/hub.css?v={hub_v}">')

    _, bc_ld = breadcrumb_html_and_ld(page)
    ld_scripts = []
    if page["slug"]:
        ld_scripts.append(f'<script type="application/ld+json">{json_ld_dump(bc_ld)}</script>')
    if faqs:
        faq_ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "@id": SITE + page["url"] + "#faq",
            "url": SITE + page["url"],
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
        ld_scripts.append(f'<script type="application/ld+json">{json_ld_dump(faq_ld)}</script>')

    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    body_ad_units = "" if is_plain else f"\n{AD_UNITS}"
    body_cls = f"crp-theme {body_cls_extra}".strip()

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f'<title>{esc(page["title"])}</title>\n'
        f'<meta name="description" content="{esc(page["description"])}">\n'
        f'<link rel="canonical" href="{esc(SITE + page["url"])}">\n'
        f'<meta property="og:title" content="{esc(page["title"])}">\n'
        f'<meta property="og:description" content="{esc(page["description"])}">\n'
        '<meta property="og:type" content="website">\n'
        f'<meta property="og:url" content="{esc(SITE + page["url"])}">\n'
        f'<meta property="og:image" content="{esc(SITE + page["og_image"])}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '<link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">\n'
        '<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">\n'
        + "\n".join(css_links)
        + "\n"
        + head_scripts
        + "\n"
        + ("\n".join(ld_scripts) + "\n" if ld_scripts else "")
        + "</head>\n"
        f'<body class="{esc(body_cls)}" data-format="{esc(page["format"])}">\n'
        '<a class="crp-skip" href="#main">Skip to content</a>\n'
        + render_header(page["slug"])
        + "\n"
        + f'<main id="main">{main_html}</main>\n'
        + render_footer()
        + f'\n<script defer src="/assets/cozy-repair/app.js?v={app_v}"></script>'
        + body_ad_units
        + "\n</body>\n</html>\n"
    )


def build_hub(page: dict) -> str:
    devs = DATA["devices"]
    all_devs = DATA["devices"] + DATA["extended_devices"]
    lead_and_other_cards = []
    for c in DATA["hub_cards"]:
        target = PAGES_BY_SLUG[c["slug"]]
        tier_cls = f'crp-entry-{c["tier"]}'
        loading = "eager" if c["tier"] == "lead" else "lazy"
        lead_and_other_cards.append(
            f'<a class="crp-entry-card {tier_cls}" href="{esc(target["url"])}">'
            f'{img_tag(c["thumb"], c["title"] + " preview in Cozy Repair", loading=loading, cls="crp-entry-thumb")}'
            '<div class="crp-entry-body">'
            '<div class="crp-entry-head">'
            f'{img_tag(c["icon"], "", loading=loading, cls="crp-entry-icon")}'
            f'<div><div class="crp-entry-kicker">{esc(c["kicker"])}</div>'
            f'<div class="crp-entry-title">{esc(c["title"])}</div></div></div>'
            f'<p class="crp-entry-desc">{esc(c["desc"])}</p>'
            '<div class="crp-entry-cta">Open guide &rarr;</div>'
            "</div></a>"
        )

    extra_tiles = []
    for tile in DATA["hub_extra_tiles"]:
        target = PAGES_BY_SLUG[tile["slug"]]
        extra_tiles.append(
            f'<a class="crp-extra-tile" href="{esc(target["url"])}">'
            f'{img_tag(tile["icon"], "", cls="")}'
            '<span class="crp-extra-meta">'
            f'<span class="crp-extra-kicker">{esc(tile["kicker"])}</span>'
            f'<span class="crp-extra-title">{esc(tile["title"])} &rarr;</span>'
            "</span></a>"
        )

    preview_rows = []
    for slug in ("bubble-machine", "vintage-toaster", "gaming-pc", "robot-cat", "water-purifier", "santa-mailbox"):
        d = next(x for x in devs if x["slug"] == slug)
        preview_rows.append(
            "<tr>"
            f'<td><div class="crp-item-cell">{img_tag(d["icon"], "", cls="crp-item-icon")}'
            f'<div><a class="crp-item-name" href="{esc(d["guide_url"])}">{esc(d["name"])}</a>'
            f'<span class="crp-item-sub">{esc(d["customer"])}</span></div></div></td>'
            f'<td>{esc(d["day_label"])}</td>'
            f'<td><span class="crp-badge">{esc(d["fix_label"])}</span></td>'
            f'<td>{esc(d["payout"])}</td>'
            "</tr>"
        )

    c_early = sum(1 for x in devs if x["stage"] == "early")
    c_mid = sum(1 for x in devs if x["stage"] == "mid")
    c_late = sum(1 for x in devs if x["stage"] == "late")
    c_fan = sum(1 for x in devs if x["fix_type"] == "fan")
    c_circuit = sum(1 for x in devs if x["fix_type"] == "circuit")
    c_hol = sum(1 for x in devs if x["stage"] == "holiday")

    main_html = f"""
<section class="crp-hero-band">
  <div class="crp-hero-inner">
    <div class="crp-hero-copy">
      <p class="crp-hero-kicker">
        <span class="crp-hero-tag">Unofficial Fan Wiki</span>
        <span class="crp-hero-status">Android &amp; iOS Free (v{esc(DATA["version"])}) &middot; Separate Y8 Web ({esc(DATA["y8_date"])}) &middot; <span class="crp-nowrap">Updated {esc(DATA["updated"])}</span></span>
      </p>
      <h1>{esc(page["h1"])}</h1>
      <p class="crp-hero-lead">Hands-on workbench guides for <strong>Cozy Repair&trade;</strong> (Android &amp; iOS): searchable 24-order Day 1&ndash;13 &amp; Christmas database, Fan Motor &amp; LED Light Board fixes, Kiki&rsquo;s Bubble Machine, Amora&rsquo;s Robot Cat, Water Purifier, Christmas Santa Mailbox, and old Bram&rsquo;s lore clues.</p>
      <div class="crp-hero-actions">
        <a class="crp-btn-amber" href="/cozy-repair/walkthrough/">All 24 Orders &amp; Days</a>
        <a class="crp-btn-outline" href="/cozy-repair/mini-games-fan-led-fix/">Fan Motor &amp; LED Fix</a>
      </div>
      <div class="crp-stat-strip" aria-label="Verified Cozy Repair snapshot">
        <div class="crp-stat-box"><strong>{len(all_devs)} Orders</strong><span>Days 1&ndash;15 + 3 Xmas</span></div>
        <div class="crp-stat-box"><strong>v{esc(DATA["version"])}</strong><span>20 new Easy boards</span></div>
        <div class="crp-stat-box"><strong>4.77 / 4.88</strong><span>Android &amp; iOS ratings</span></div>
        <div class="crp-stat-box"><strong>0 Codes</strong><span>No code box listed</span></div>
      </div>
    </div>
    <div class="crp-hero-visual">
      {img_tag("/assets/cozy-repair/promo/hero-workbench.webp", "Restoring a red rotary telephone with a scraper and brushes on the Cozy Repair teal cutting mat", loading="eager")}
      <div class="crp-hero-plate">
        <div><b>Google Play</b><span>1M+ tier (4.6M raw)</span></div>
        <div><b>App Store</b><span>iOS 15+ &middot; 437 MB</span></div>
        <div><b>Y8 (Anyigame)</b><span>HTML5 &middot; 449 orders</span></div>
      </div>
    </div>
  </div>
</section>

<div class="crp-hub-shell">
  <section id="guides" data-hub-entries="true" aria-labelledby="guides-heading">
    <div class="crp-hub-heading">
      <h2 id="guides-heading">Workbench Ticket Board</h2>
      <p>Pick a device walkthrough, mini-game fix, seasonal event, or platform check.</p>
    </div>
    <div class="crp-workbench-grid">{"".join(lead_and_other_cards)}</div>
  </section>

  <section class="crp-extra-band" aria-labelledby="extra-guides-heading">
    <div class="crp-hub-heading">
      <h2 id="extra-guides-heading">Levels Expansion &amp; Newly Added Device Files</h2>
      <p>Expanded Day 1&ndash;15 level list plus Hector&rsquo;s Radio, Day 7 Teal TV, and Lyra&rsquo;s Mini Arcade.</p>
    </div>
    <div class="crp-extra-grid">{"".join(extra_tiles)}</div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <div class="crp-preview-split">
    <div class="crp-panel">
      <h2>Most-Searched Repair Orders (Quick Preview)</h2>
      <div class="crp-table-wrap">
        <table class="crp-table">
          <thead><tr><th>Device &amp; Customer</th><th>Schedule</th><th>Key Repair Step</th><th>Payout</th></tr></thead>
          <tbody>{"".join(preview_rows)}</tbody>
        </table>
      </div>
      <div class="crp-quick-filter-row" aria-label="Quick database presets">
        <a href="/cozy-repair/levels/#device-database">All Levels 1&ndash;15 ({len(all_devs)})</a>
        <a href="/cozy-repair/walkthrough/?stage=early#device-database">Days 1&ndash;4 ({c_early})</a>
        <a href="/cozy-repair/walkthrough/?stage=mid#device-database">Days 5&ndash;8 ({c_mid})</a>
        <a href="/cozy-repair/walkthrough/?fix=fan#device-database">Fan Motors ({c_fan})</a>
        <a href="/cozy-repair/walkthrough/?fix=circuit#device-database">LED / Circuits ({c_circuit})</a>
        <a href="/cozy-repair/walkthrough/?stage=holiday#device-database">Christmas ({c_hol})</a>
      </div>
    </div>

    <div class="crp-panel">
      <h2>Latest Updates &amp; Release Status</h2>
      <ul class="crp-patch-list">
        <li><span class="crp-patch-date">Dec 31, 2026</span><strong>Guide Expansion (31 Orders):</strong> Added <a href="/cozy-repair/levels/">All Levels &amp; Days 1&ndash;15</a> (with Wireless Earbuds &amp; Cassette Robot), <a href="/cozy-repair/radio/">Day 4 Hector&rsquo;s Cassette Radio</a>, <a href="/cozy-repair/teal-tv/">Day 7 Teal TV</a>, and <a href="/cozy-repair/mini-arcade/">Day 10 Lyra&rsquo;s Mini Arcade</a>.</li>
        <li><span class="crp-patch-date">Dec 29, 2026</span><strong>Separate Y8 Browser Listing (Anyigame):</strong> <em>Cozy Repair!</em> appeared on Y8.com as an HTML5 web title credited to Anyigame, describing Zoe&rsquo;s opening alarm clock and 449 repair orders.</li>
        <li><span class="crp-patch-date">Dec 22, 2026</span><strong>Mobile Patch v1.0.196 (Android &amp; iOS):</strong> Added Christmas shop decor, a quick mini-game lesson, 20 new Easy boards, and smoothness/bug fixes.</li>
        <li><span class="crp-patch-date">Dec 14, 2026</span><strong>iOS v1.0.153 Christmas Tree Event:</strong> Introduced the 7-item holiday event (unlockable from Level 5), including Amara&rsquo;s Nutcracker, Santa Mailbox, and Santa Train.</li>
      </ul>
      <p style="margin:12px 0 0;font-size:0.9rem;">Mobile store listings: <a href="{esc(DATA["store_links"]["google_play"])}" target="_blank" rel="noopener noreferrer">Google Play</a> and <a href="{esc(DATA["store_links"]["app_store"])}" target="_blank" rel="noopener noreferrer">Apple App Store</a>. Separate HTML5 web listing: <a href="{esc(DATA["store_links"]["y8"])}" target="_blank" rel="noopener noreferrer">Y8.com (Anyigame)</a>.</p>
    </div>
  </div>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section class="crp-section" aria-labelledby="about-game-heading">
    <h2 id="about-game-heading">How Cozy Repair Plays (Core Loop &amp; No-Timer Design)</h2>
    <p>In <strong>Cozy Repair&trade;</strong>, you play as Ellie inheriting old Bram&rsquo;s neighborhood electronics shop. Every customer drops off a broken everyday item with zero countdown timers: unscrew the shell, scrub away dust or sticky grime until the progress bar fills, solve the internal repair step (circuit trace, fan clean, number grid, or part swap), reassemble in reverse order, and finish with paint or stickers when requested.</p>
    <p>Looking for Steam&rsquo;s retro cartridge cleaner instead? That is a separate PC/Mac game covered in our <a href="/cozy-game-restoration/">Cozy Game Restoration guide hub</a>. If you want to know how Cozy Repair compares with <em>ReStory</em>, whether Remove Ads is worth buying, or why offline mode hides Christmas events, jump to our <a href="/cozy-repair/platforms-no-ads-ai/">Platforms, No Ads &amp; AI breakdown</a>.</p>
  </section>

  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(DATA["hub_faq"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-hub", faqs=DATA["hub_faq"])


def build_walkthrough(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    rows_html = []
    for idx, d in enumerate(DATA["devices"], 1):
        rows_html.append(
            f'<tr id="dev-{esc(d["slug"])}" data-slug="{esc(d["slug"])}" '
            f'data-stage="{esc(d["stage"])}" data-cat="{esc(d["category"])}" '
            f'data-fix="{esc(d["fix_type"])}" data-day="{int(d["day"])}" data-order="{idx}" data-name="{esc(d["name"])}">'
            f'<td><div class="crp-item-cell">{img_tag(d["icon"], "", cls="crp-item-icon")}'
            f'<div><a class="crp-item-name" href="{esc(d["guide_url"])}">{esc(d["name"])}</a>'
            f'<span class="crp-item-sub">{esc(d["category_label"])}</span></div></div></td>'
            f'<td><strong>{esc(d["day_label"])}</strong></td>'
            f'<td>{esc(d["customer"])}</td>'
            f'<td><span class="crp-badge">{esc(d["fix_label"])}</span></td>'
            f'<td>{esc(d["payout"])}</td>'
            f'<td>{esc(d["notes"])}</td>'
            "</tr>"
        )
    rows_html.append('<tr class="crp-empty-row" hidden><td colspan="6">No devices match your current filter. Click Reset Filters to view all 24 verified orders.</td></tr>')

    faqs = [
        {
            "q": "How many days and levels are in Cozy Repair?",
            "a": "This database tracks 21 verified mobile daily orders across Days 1 through 13 (two orders per day on Days 1 to 8 plus five verified orders across Days 9 to 13) alongside 3 Christmas Tree event orders, while Days 14 and 15 continue the campaign rotation. Separately, the December 29, 2026 Y8 browser listing by Anyigame describes up to 449 total repair orders."
        },
        {
            "q": "Why does Cozy Repair sometimes show different device order after Day 8?",
            "a": "Early story days (Days 1 to 8) follow a consistent character sequence starting with Zoe's Alarm Clock and Toby's Brick Game, while late-game rotations and seasonal events such as the Christmas Tree challenge (Level 5+ from iOS v1.0.153) can surface in slightly different order depending on event timing."
        },
        {
            "q": "Can I replay a finished device if I missed a sticker or color?",
            "a": "Daily jobs lock in once handed back to the customer, and finished repairs are saved as photos in your album. Paint and sticker steps only gate completion when the customer explicitly requests a color such as Toby's Grape Purple shell."
        }
    ]

    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Mobile Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Answer:</strong> Our verified mobile database covers <strong>24 confirmed orders</strong>: all 16 two-per-day story orders across <strong>Days 1&ndash;8</strong>, five verified <strong>Days 9&ndash;13</strong> orders, and three <strong>Christmas Tree</strong> event orders (with Days 14&ndash;15 continuing the rotation). Separately, Anyigame&rsquo;s Y8.com browser listing describes 449 orders total. Filter every entry below and copy a shareable preset link.</p>
    </div>
    {action_strip([
        ("All 31 Levels (Days 1-15)", "/cozy-repair/levels/"),
        ("Cassette Radio (Day 4)", "/cozy-repair/radio/"),
        ("Bubble Machine (Day 4)", "/cozy-repair/bubble-machine/"),
        ("Retro Teal TV (Day 7)", "/cozy-repair/teal-tv/"),
        ("Robot Cat (Day 8)", "/cozy-repair/robot-cat/"),
        ("Mini Arcade (Day 10)", "/cozy-repair/mini-arcade/"),
    ])}
  </div>

  <section class="crp-section" id="device-database" aria-labelledby="db-heading">
    <h2 id="db-heading">Searchable Cozy Repair Device &amp; Day Database (v{esc(DATA["version"])})</h2>
    <nav class="crp-toc" aria-label="On this page" style="margin:0 0 12px;">
      <a href="#device-database">24-Device Filterable Database</a>
      <a href="#early-days">Days 1&ndash;4 Breakdown</a>
      <a href="#mid-days">Days 5&ndash;8 Breakdown</a>
      <a href="#late-days">Days 9&ndash;13 &amp; Rotation Notes</a>
      <a href="#faq">FAQ</a>
    </nav>
    <p>Filter by progression stage, device category, or repair mechanic. Selecting any filter updates the count immediately, and <strong>Copy Share Link</strong> generates a clean URL with your active preset (no browser storage used).</p>
    <div class="crp-filter-bar" role="region" aria-label="Device database filters">
      <div class="crp-filter-field">
        <label for="crp-filter-search">Search device, customer, or note</label>
        <input id="crp-filter-search" type="search" placeholder="e.g. Bubble, Amora, Fan, $24">
      </div>
      <div class="crp-filter-field">
        <label for="crp-filter-stage">Day / Stage</label>
        <select id="crp-filter-stage">
          <option value="all">All Stages (24)</option>
          <option value="early">Early: Days 1&ndash;4 (8)</option>
          <option value="mid">Mid: Days 5&ndash;8 (8)</option>
          <option value="late">Late: Days 9&ndash;13 (5)</option>
          <option value="holiday">Christmas Event (3)</option>
        </select>
      </div>
      <div class="crp-filter-field">
        <label for="crp-filter-cat">Device Category</label>
        <select id="crp-filter-cat">
          <option value="all">All Categories</option>
          <option value="gadgets">Gadgets &amp; Toys</option>
          <option value="audio">Audio &amp; Cameras</option>
          <option value="appliances">Home Appliances</option>
          <option value="computing">Computing &amp; Phones</option>
          <option value="holiday">Christmas Event</option>
        </select>
      </div>
      <div class="crp-filter-field">
        <label for="crp-filter-fix">Repair Mechanic</label>
        <select id="crp-filter-fix">
          <option value="all">All Mechanics</option>
          <option value="fan">Fan Motor &amp; Moving Parts</option>
          <option value="circuit">Circuit &amp; LED Board</option>
          <option value="clean">Deep Clean &amp; Rebuild</option>
          <option value="grid">Number Grid Puzzle</option>
          <option value="screws">Multi-Layer Screws</option>
        </select>
      </div>
    </div>
    <div class="crp-filter-actions">
      <span id="crp-filter-count" class="crp-count-status" aria-live="polite">Showing 24 of 24 verified orders</span>
      <div class="crp-btn-row">
        <label for="crp-filter-sort" class="crp-skip">Sort order</label>
        <select id="crp-filter-sort" aria-label="Sort order" style="min-height:44px;padding:6px 10px;border:1.5px solid var(--crp-control-border);border-radius:6px;background:#fff;color:var(--crp-ink);">
          <option value="day-asc">Sort: Day 1 to Event</option>
          <option value="day-desc">Sort: Event to Day 1</option>
          <option value="name-asc">Sort: Device A&ndash;Z</option>
        </select>
        <button type="button" id="crp-filter-share" class="crp-btn">Copy Share Link</button>
        <button type="button" id="crp-filter-reset" class="crp-btn crp-btn-ghost">Reset Filters</button>
      </div>
    </div>
    <div class="crp-table-wrap">
      <table class="crp-table" id="crp-device-table">
        <thead>
          <tr><th>Device</th><th>Day</th><th>Customer</th><th>Core Fix</th><th>Payout</th><th>Key Workbench Step</th></tr>
        </thead>
        <tbody>{"".join(rows_html)}</tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="early-days" aria-labelledby="early-heading">
    <h2 id="early-heading">Days 1&ndash;4 Walkthrough Summary (Tutorial, Bram Clues &amp; Bubble Machine)</h2>
    <p>The first four workdays teach every core workbench tool while quietly introducing the mystery of old Bram&rsquo;s workshop:</p>
    <ol>
      <li><strong>Day 1 &mdash; Zoe&rsquo;s Alarm Clock ($12) &amp; Toby&rsquo;s Brick Game:</strong> Practice unscrewing outer shells, removing old batteries (you reuse the original cells during reassembly), wiping glass faces, solving your first pipe-style wire board, and spraying Toby&rsquo;s front shell <strong>Grape Purple</strong>.</li>
      <li><strong>Day 2 &mdash; Claire&rsquo;s Spotlight ($12) &amp; Lyra&rsquo;s Retro Camera:</strong> Unlocks spray-bottle cleaning and decorative stickers. Finishing Lyra&rsquo;s camera triggers the first story hint that the workshop used to belong to old Bram.</li>
      <li><strong>Day 3 &mdash; Nora&rsquo;s Red Rotary Phone &amp; Oscar&rsquo;s Gramophone:</strong> Reconnect Nora&rsquo;s loose phone wire and clear the smallest-to-largest number tapping grid. Returning Oscar&rsquo;s Gramophone reveals he heard shouting the night Bram died.</li>
      <li><strong>Day 4 &mdash; Hector&rsquo;s Cassette Radio (+$12) &amp; Kiki&rsquo;s Bubble Machine (+$11):</strong> Open Hector&rsquo;s 25-part tape deck and burned green PCB in our <a href="/cozy-repair/radio/">Day 4 Cassette Radio guide</a>, then run Kiki&rsquo;s sticky green frog toy through a foamy bath on the <a href="/cozy-repair/bubble-machine/">Bubble Machine walkthrough</a>.</li>
    </ol>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="mid-days" aria-labelledby="mid-heading">
    <h2 id="mid-heading">Days 5&ndash;8 Walkthrough Summary (Gaming PC Fans, Hair Dryer &amp; Robot Cat)</h2>
    <p>Mid-game orders ramp up component count (up to 16 cleaning targets on the Gaming PC) and boost payouts up to $24:</p>
    <ul>
      <li><strong>Day 5 &mdash; Kiki&rsquo;s Vintage Toaster &amp; Gaming PC:</strong> Start with Kiki&rsquo;s cream three-button toaster (full steps on our <a href="/cozy-repair/toaster/">Toaster guide</a>), then tackle the Gaming PC&rsquo;s triple pink RGB cooling fans and circuit board.</li>
      <li><strong>Day 6 &mdash; Theo&rsquo;s Red Hair Dryer ($15) &amp; Virtual Pet:</strong> Detach the red nozzle cone to clear hidden mold around the blower fan, then unscrew the green oval keychain pet to fix its internal circuit board.</li>
      <li><strong>Day 7 &mdash; Leaf Blower &amp; Retro Teal TV:</strong> Clear mud from the leaf blower impeller housing before pulling the green CRT bezel off the screen in our <a href="/cozy-repair/teal-tv/">Day 7 Retro Teal TV walkthrough</a>.</li>
      <li><strong>Day 8 &mdash; Amora&rsquo;s Robot Cat ($24) &amp; Zoe&rsquo;s Induction Stove (+$19):</strong> Morning brings the highest-paying early/mid order, followed by Zoe&rsquo;s burned cooktop in the afternoon. Jump to our <a href="/cozy-repair/robot-cat/">Day 8 Robot Cat &amp; Stove guide</a>.</li>
    </ul>
    {figure_block("/assets/cozy-repair/frames/frame-day8-stove.webp", "Cozy Repair Day 8 afternoon gameplay showing the snow-covered shop street, Zoe's disassembled black induction stove cooktop, and Zoe waiting at the counter", "Day 8 Afternoon gameplay: Christmas winter storefront, Zoe's induction stove disassembly, and counter hand-in.")}
  </section>

  <section class="crp-section" id="late-days" aria-labelledby="late-heading">
    <h2 id="late-heading">Days 9&ndash;13 Verified Orders &amp; Days 14&ndash;15 Expansion</h2>
    <p>From Day 9 onward, devices pack tighter seams and multi-piece sub-assemblies, making it much easier to stall at 96%&ndash;99% clean if you miss a rim or underside. This core table tracks the 24 primary launch orders, while our expanded <a href="/cozy-repair/levels/">All 31 Cozy Repair Levels &amp; Days 1&ndash;15 database</a> adds every verified afternoon companion order through Day 15:</p>
    <ul>
      <li><strong>Day 9 &mdash; Evelyn&rsquo;s Cream Typewriter &amp; Toby&rsquo;s Toy Blaster:</strong> Scrub ink buildup around Evelyn&rsquo;s book-club typewriter keys, then tackle Toby&rsquo;s afternoon Toy Blaster (listed on the <a href="/cozy-repair/levels/#dev-toy-blaster">Levels database</a>).</li>
      <li><strong>Day 10 &mdash; Kiki&rsquo;s Red Espresso Maker &amp; Lyra&rsquo;s Mini Arcade:</strong> Remove the front portafilter and boiler panels on Kiki&rsquo;s red coffee machine, then restore Lyra&rsquo;s purple cabinet in our <a href="/cozy-repair/mini-arcade/">Day 10 Mini Arcade guide</a>.</li>
      <li><strong>Day 11 &mdash; Water Purifier &amp; Electric Toothbrush:</strong> Follow our <a href="/cozy-repair/water-purifier/">Day 11 Water Purifier walkthrough</a>, followed by the Day 11 Electric Toothbrush.</li>
      <li><strong>Day 12 &mdash; Toy UFO &amp; Mini Projector:</strong> Unscrew the red saucer dome around the green alien pilot, then repair the cream Mini Projector lens and PCB.</li>
      <li><strong>Day 13&ndash;15 &mdash; Toy Race Car, Hair Crimper, Wireless Earbuds &amp; Cassette Robot:</strong> Strip all four wheels on the Toy Race Car before moving into Hair Crimper (Day 13), Wireless Earbuds (Day 14), and Cassette Robot (Day 15)—filter all 31 orders on <a href="/cozy-repair/levels/">Cozy Repair Levels</a>.</li>
    </ul>
    {figure_block("/assets/cozy-repair/frames/frame-days-9-to-13.webp", "Four-panel Cozy Repair late-game gameplay strip showing Day 9 Cream Typewriter, Day 10 Red Espresso Maker, Day 12 Red Toy UFO, and Day 13 Toy Race Car on the blue cutting mat", "Verified Days 9 to 13 workbench sequence: Cream Typewriter, Red Espresso Maker, Toy UFO, and Toy Race Car.")}
  </section>

  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_fan_led_fix(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Why will the Fan Motor or Gaming PC not hit 100% clean?",
            "a": "Fan housings count each individual fan bay and intake grill separately (the Gaming PC tracks 16 total cleaning zones). Rotate the unit and spray directly inside all three RGB fan rings and behind removable nozzles like Theo's Red Hair Dryer cone."
        },
        {
            "q": "How do you solve the LED Light Board and circuit wire mini-game?",
            "a": "Connect matching colored terminals in unbroken paths without crossing lines, starting with the outermost edge nodes first so center pins stay open. Updating to v1.0.196 adds a quick tutorial prompt and 20 new Easy boards."
        },
        {
            "q": "Why will a casing not lift off even after removing all visible screws?",
            "a": "Several multi-part orders such as Amara's Christmas Nutcracker hide a second layer of recessed screws directly beneath the first plate. Rotate the object slightly and check for wiggling parts that highlight remaining fasteners."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Quick Fix:</strong> Follow these three immediate checks whenever a fan, LED circuit, or shell refuses to advance:</p>
      <ol style="margin:8px 0 0;padding-left:20px;">
        <li><strong>Fan Motors:</strong> Pull off removable nozzles (Hair Dryer cone) and spray inside every RGB fan ring (16 clean spots on Gaming PC) until 100%.</li>
        <li><strong>LED Light Boards:</strong> Connect outer-border terminal pairs first so center paths never cross, and update to <strong>v1.0.196</strong> for the built-in lesson + 20 Easy boards.</li>
        <li><strong>Locked Shells:</strong> Tap any wiggling panel to expose hidden second-layer internal screws before lifting the casing.</li>
      </ol>
    </div>
    {action_strip([
        ("Filter Fan Motor Orders", "/cozy-repair/walkthrough/?fix=fan#device-database"),
        ("Filter Circuit/LED Orders", "/cozy-repair/walkthrough/?fix=circuit#device-database"),
        ("Robot Cat LED Helmet", "/cozy-repair/robot-cat/"),
        ("Christmas Hidden Screws", "/cozy-repair/christmas-event/"),
    ])}
  </div>

  <nav class="crp-toc" aria-label="On this page">
    <a href="#symptom-table">Stuck Step Fix Table</a>
    <a href="#fan-motor">Fix Fan Motor Steps</a>
    <a href="#led-board">Fix LED Light Board</a>
    <a href="#number-grid">Number Grid &amp; Paint</a>
    <a href="#hidden-screws">Hidden Screws &amp; 99% Clean</a>
    <a href="#faq">FAQ</a>
  </nav>

  <section class="crp-section" id="symptom-table" aria-labelledby="sym-heading">
    <h2 id="sym-heading">Quick Symptom-to-Fix Reference</h2>
    <div class="crp-table-wrap">
      <table class="crp-table">
        <thead><tr><th>Where You Are Stuck</th><th>Root Cause</th><th>Verified Fix</th></tr></thead>
        <tbody>
          <tr><td><strong>Fan Motor won&rsquo;t advance</strong> (Gaming PC, Hair Dryer, Leaf Blower)</td><td>Residual dust trapped behind fan blades or detachable nozzle</td><td>Pull off the front nozzle cone first, then spray every fan ring individually (16 total clean spots on Gaming PC)</td></tr>
          <tr><td><strong>LED Light Board / Circuit blocked</strong> (Brick Game, Camera, Robot Cat, Stove)</td><td>Center wire path cuts off outer terminal pins</td><td>Route the longest outer-border pair first, then fill inner pairs; update to v1.0.196 for 20 Easy boards</td></tr>
          <tr><td><strong>Rotary Phone grid stalls</strong> (Day 3 Nora)</td><td>Tapping numbers out of ascending sequence</td><td>Tap strictly from smallest to largest (watch the quick on-screen highlight if you pause)</td></tr>
          <tr><td><strong>Shell refuses to detach</strong> (Nutcracker, Spotlight, Toy Race Car)</td><td>Second-layer internal screws or unclipped back cover</td><td>Tap the wiggling panel to reveal hidden inner screws before pulling the body apart</td></tr>
          <tr><td><strong>Cleaning bar stuck at 95%&ndash;99%</strong></td><td>Thin grime line inside a seam, dial rim, or underside</td><td>Drag the sponge or spray slowly along outer edges and button recesses rather than scrubbing the center</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="fan-motor" aria-labelledby="fan-heading">
    <h2 id="fan-heading">How to Fix Fan Motor Orders (Gaming PC, Hair Dryer &amp; Leaf Blower)</h2>
    <p>Motorized airflow gadgets are the most common place players get stuck because grime hides inside recessed fan shrouds:</p>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Strip Outer Nozzles &amp; Side Panels</h3>
        <p>On Theo&rsquo;s Day 6 Red Hair Dryer ($15), slide the front concentrator cone off completely before cleaning. On the Day 5 Gaming PC, clear all side-panel screws so the full triple-fan bank is exposed.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Spray Every Fan Bay Separately</h3>
        <p>Watch the top-right counter (for example, <code>Clean (11/16)</code> on the Gaming PC). Move the cleaner spray across all three pink RGB fan blades and the back motor vent until each fan sparkles.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Clear Motor Shaft &amp; Wiring</h3>
        <p>Once exterior mold and dust hit 100%, check the exposed motor cavity for loose connectors or a circuit mini-game before placing the housing lid back on.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Match Customer Paint Requests</h3>
        <p>When a finish color pops up at the bottom (such as Sunny Yellow or Toby&rsquo;s Grape Purple), pick the exact swatch requested by the customer before tapping Done.</p>
      </div>
    </div>
    {figure_block("/assets/cozy-repair/frames/frame-fan-motor-fix.webp", "Three-panel Cozy Repair gameplay showing Gaming PC triple RGB fan spraying at Clean 11/16, sunny yellow paint swatch selection, and Day 6 Red Hair Dryer nozzle teardown", "Left: Gaming PC triple-fan cleaning (11/16 meter). Center: Customer color swatch bar. Right: Theo's Red Hair Dryer nozzle detached.")}
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="led-board" aria-labelledby="led-heading">
    <h2 id="led-heading">How to Fix LED Light Boards &amp; Circuit Puzzles</h2>
    <p>Devices with glowing visors, screens, or indicator strips—including the Brick Game, Retro Camera, <a href="/cozy-repair/radio/">Cassette Radio (Day 4)</a>, Virtual Pet, <a href="/cozy-repair/teal-tv/">Teal TV (Day 7)</a>, <a href="/cozy-repair/robot-cat/">Robot Cat Helmet (Day 8)</a>, Induction Stove, and <a href="/cozy-repair/mini-arcade/">Mini Arcade (Day 10)</a>—use a pipe-style circuit trace mini-game on a green PCB:</p>
    <ol>
      <li><strong>Lock in edge pairs first:</strong> Connect any matching terminals sitting along the border of the board so their traces hug the outer edge and leave the middle grid open.</li>
      <li><strong>Keep paths non-overlapping:</strong> Crossing a previously drawn trace breaks the earlier link. If two inner colors trap each other, pull the outer trace one tile closer to the PCB border.</li>
      <li><strong>Use the v1.0.196 update advantage:</strong> Version 1.0.196 (Dec 22, 2026) introduced a built-in quick mini-game lesson and 20 new Easy boards. If you installed earlier in November, update through Google Play or the App Store so older frustrating boards rotate into the easier pool.</li>
      <li><strong>Inspect broken components after tracing:</strong> On multi-stage devices like the Teal TV or Robot Cat, complete the screen/bezel wipe after finishing the green PCB so the power test triggers automatically.</li>
    </ol>
    {figure_block("/assets/cozy-repair/frames/frame-led-circuit-fix.webp", "Three-panel Cozy Repair PCB gameplay showing Toby's Brick Game motherboard, Day 6 Virtual Pet green oval circuit board, and Day 7 Teal TV detached bezel and screen module", "Circuit board layouts across Toby's Brick Game (Day 1), Virtual Pet (Day 6), and Retro Teal TV (Day 7).")}
  </section>

  <section class="crp-section" id="number-grid" aria-labelledby="grid-heading">
    <h2 id="grid-heading">Number-Order Grid, Painting &amp; Sticker Tips</h2>
    <ul>
      <li><strong>Number-Order Mini-Game (Day 3 Rotary Phone &amp; later):</strong> The prompt reads <em>Tap smallest to largest</em>. Scan for the lowest remaining integer and tap sequentially; if you pause for a few seconds, the game briefly highlights the next valid tile.</li>
      <li><strong>Spray Painting:</strong> You do not need pixel-perfect precision around screens—the game masks off glass displays automatically and completes the paint step once coverage reaches the threshold.</li>
      <li><strong>Stickers Are Permanent Per Order:</strong> Once you confirm a sticker (heart, star, flower, robot) on a finished shell, you cannot peel it back off during that same job. Resize before confirming.</li>
    </ul>
  </section>

  <section class="crp-section" id="hidden-screws" aria-labelledby="screw-heading">
    <h2 id="screw-heading">Fixing Hidden Second-Layer Screws &amp; 99% Clean Locks</h2>
    <p>Two recurring blockers catch players off guard during longer repairs:</p>
    <ul>
      <li><strong>Wiggling Parts = Hidden Screws:</strong> If a cover shakes when you try to lift it (most famously on Amara&rsquo;s Christmas Nutcracker), an inner second layer of screws is still holding the shell together. Clear every screw on the inner plate before pulling the housing apart.</li>
      <li><strong>Reassembly Reverse Rule:</strong> Every order reassembles in exact reverse order—internal chassis and battery/circuit first, outer back shell next, and final exterior screws last. If a piece snaps back to the tray, place the larger base frame underneath it first.</li>
    </ul>
  </section>

  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_bubble_machine(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Which day is the Bubble Machine in Cozy Repair?",
            "a": "Kiki brings her broken green frog Bubble Machine on Day 4 as the 8th overall workshop project, paying +$11 and giving your shop a shoutout on her channel."
        },
        {
            "q": "Why is the Bubble Machine stuck during cleaning?",
            "a": "Dried soap film clings around the frog's two eye ridges and mouthpiece. Wash the shell fully inside the foamy water tub until the bottom progress meter fills to 100% before moving to internal assembly."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Walkthrough (Day 4 &middot; Kiki &middot; +$11):</strong> Unscrew the green frog shell, detach the white internal air tube and green PCB onto the cutting mat, run the sticky casing through the foamy soap bath until the wash bar hits 100%, repair the internal circuit, rebuild the frog body, and apply a custom sticker finish to earn Kiki&rsquo;s channel shoutout.</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Schedule: Day 4 (8th Order)</span>
        <span class="crp-chip">Customer: Kiki</span>
        <span class="crp-chip">Reward: +$11 + Channel Feature</span>
        <span class="crp-chip">Core Steps: Soap Bath + PCB + Stickers</span>
      </div>
    </div>
    {action_strip([
        ("Earlier on Day 4: Cassette Radio", "/cozy-repair/radio/"),
        ("Next: Vintage Toaster (Day 5)", "/cozy-repair/toaster/"),
        ("All 31 Levels Database", "/cozy-repair/levels/?item=bubble-machine#device-database"),
        ("Circuit & Clean Fixes", "/cozy-repair/mini-games-fan-led-fix/"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-bubble-teardown.webp", "Three-panel Cozy Repair Day 4 Bubble Machine gameplay showing the green frog shell unscrewed, internal tank and green PCB laid on the blue cutting mat, and foamy soap wash", "Steps 1 to 2: Opening the green frog shell, laying out the white tank and PCB, and scrubbing sticky soap residue.", loading="eager")}
  </div>

  <section class="crp-section" id="teardown" aria-labelledby="bm-step-heading">
    <h2 id="bm-step-heading">Step-by-Step Bubble Machine Teardown &amp; Repair</h2>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Open the Frog Shell &amp; Tray Parts</h3>
        <p>Use the screwdriver to remove all exterior screws along the green frog casing. Pull off the outer shell pieces and lay the cream tank bar, motor fan assembly, and green PCB cleanly onto the blue mat.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Scrub Sticky Soap Residue in the Bath</h3>
        <p>Because bubble solution leaks into every seam, switch to the brush and soapy foam wash. Scrub around both frog eyes, the center bubble nozzle, and side seams until the bottom clean bar reaches 100%.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Fix the Green Circuit Board &amp; Internals</h3>
        <p>Clear corrosion around the battery/motor contacts and finish the green PCB repair step before snapping the white air conduit back inside the lower shell.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Reassemble &amp; Add Kiki&rsquo;s Stickers</h3>
        <p>Close the front frog faceplate, tighten every screw, test the bubble output, and place cute stickers (such as the heart badge from the bottom tray) before handing it back to Kiki for <strong>+$11</strong>.</p>
      </div>
    </div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="stickers" aria-labelledby="bm-finish-heading">
    <h2 id="bm-finish-heading">Foamy Wash, Sticker Customization &amp; Story Reward</h2>
    <p>Once the internal motor and PCB are seated inside the clean frog body, the sticker tray opens at the bottom of the screen. Pick your sticker design and position it clearly on the front shell—remember that stickers lock permanently once confirmed.</p>
    <p>Handing back the restored Bubble Machine earns <strong>+$11</strong> and unlocks Kiki as a returning neighborhood regular: she features your workshop on her channel and comes right back on <a href="/cozy-repair/toaster/">Day 5 with her Vintage Toaster</a> and Gaming PC.</p>
    {figure_block("/assets/cozy-repair/frames/frame-bubble-wash-stickers.webp", "Three-panel Cozy Repair Day 4 gameplay showing Bubble Machine circuit layout, foamy tub cleaning, and placing a red heart sticker on the restored green frog toy", "Steps 3 to 4: Internal PCB assembly, full soap-tub scrub, and finishing Kiki's frog Bubble Machine with a heart sticker.")}
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_robot_cat(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "What day do you fix the Robot Cat in Cozy Repair?",
            "a": "Amora brings her broken Cat Astronaut Helmet (commonly searched as the Robot Cat) on Day 8 Morning, paying a $24 reward—double the $12 early-game orders."
        },
        {
            "q": "What is the second order on Day 8 after Robot Cat?",
            "a": "Day 8 Afternoon features Zoe returning with her burned Electric Induction Stove (+$19) so she can cook a warm bowl of sour noodles."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Walkthrough (Day 8 Morning &middot; Amora &middot; $24):</strong> Strip heavy mud and grime from Amora&rsquo;s white Cat Astronaut Helmet shell, detach the visor and ear housings, repair the burned-out internal LED circuit so the face display and ears light up purple-pink, reassemble in reverse order, and collect <strong>$24</strong> before tackling Zoe&rsquo;s afternoon induction stove (<strong>+$19</strong>).</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Schedule: Day 8 Morning</span>
        <span class="crp-chip">Customer: Amora</span>
        <span class="crp-chip">Reward: $24</span>
        <span class="crp-chip">Afternoon Follow-up: Zoe&rsquo;s Stove (+$19)</span>
      </div>
    </div>
    {action_strip([
        ("Day 8 Afternoon Stove", "#day8-stove"),
        ("LED Circuit Fix Tips", "/cozy-repair/mini-games-fan-led-fix/#led-board"),
        ("All 24 Devices Database", "/cozy-repair/walkthrough/?item=robot-cat#device-database"),
        ("Day 11 Water Purifier", "/cozy-repair/water-purifier/"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-robotcat-steps.webp", "Three-panel Cozy Repair Day 8 gameplay showing Amora at the counter, dirty cat astronaut helmet cleaning, and restored white glowing robot cat shell on the blue mat", "Day 8 Morning: Amora's drop-off, grime removal on the curved helmet, and the restored glowing Robot Cat.", loading="eager")}
  </div>

  <section class="crp-section" id="robotcat-steps" aria-labelledby="rc-steps-heading">
    <h2 id="rc-steps-heading">Step-by-Step Robot Cat Helmet Restoration</h2>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Clear Heavy Mud from the Outer Dome</h3>
        <p>Amora&rsquo;s helmet arrives caked in thick brown grime across the ears and side vents. Scrub the rounded shell systematically from top ears down to the neck collar so hidden seams clear cleanly.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Disassemble Visor &amp; Side Connectors</h3>
        <p>Remove the helmet fasteners and separate the dark visor module from the white outer frame onto the blue cutting mat to expose the burned electronics underneath.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Repair the Burned LED Face &amp; Ear Circuit</h3>
        <p>Complete the internal circuit trace puzzle (connect outer border pins first so inner paths stay free). Restoring power lights up the purple-pink glowing ear accents and happy visor eyes.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Polish the Visor &amp; Reassemble</h3>
        <p>Wipe any leftover haze off the clear front visor, snap the shell back around the core, tighten all screws, and hand the glowing Robot Cat back to Amora for <strong>$24</strong>.</p>
      </div>
    </div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="day8-stove" aria-labelledby="stove-heading">
    <h2 id="stove-heading">Day 8 Afternoon Follow-Up: Zoe&rsquo;s Induction Stove (+$19)</h2>
    <p>Right after Amora leaves, Day 1 customer <strong>Zoe</strong> returns during the afternoon shift with a broken <strong>Electric Induction Stove</strong> because she needs to cook a warm bowl of sour noodles:</p>
    <ol>
      <li><strong>Lift the black glass cooktop:</strong> Unscrew the outer stove chassis and set the dark rectangular heating surface aside on the mat.</li>
      <li><strong>Clean grease and burned soot:</strong> Spray and wipe both the cooktop plate and interior rim before touching the internal electronics.</li>
      <li><strong>Restore the burned circuit:</strong> Finish the internal circuit board repair, re-seat the glass plate, tighten all screws, and return the stove to Zoe for <strong>+$19</strong> (making Day 8 worth <strong>$43</strong> combined).</li>
    </ol>
    {figure_block("/assets/cozy-repair/frames/frame-day8-stove.webp", "Three-panel Cozy Repair Day 8 Afternoon gameplay showing the winter storefront, black induction stove disassembled parts on the mat, and Zoe picking up her stove", "Day 8 Afternoon: Snow-dusted Cozy Repair street, Zoe's induction stove teardown, and counter hand-in (+$19).")}
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_toaster(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Which day is the Vintage Toaster in Cozy Repair?",
            "a": "Kiki brings the cream Vintage Toaster on Day 5 as the 9th overall project, immediately before the 10th project (Gaming PC)."
        },
        {
            "q": "What usually holds back 100% completion on the Toaster?",
            "a": "Burnt crumb dust collects along the bottom tray seam and right around the three circular front control buttons and rotary dial. Wipe closely around all three buttons before closing the shell."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Walkthrough (Day 5 &middot; Kiki &middot; 9th Project):</strong> Unscrew the cream rounded body on Kiki&rsquo;s Vintage Toaster, clear burnt crumb buildup around the rotary dial and three black lower buttons, fix the internal heating circuit, and rebuild the outer shell so the toast-pop test completes cleanly.</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Schedule: Day 5 (9th Project)</span>
        <span class="crp-chip">Customer: Kiki</span>
        <span class="crp-chip">Next Order: Gaming PC (10th)</span>
      </div>
    </div>
    {action_strip([
        ("Previous: Bubble Machine (Day 4)", "/cozy-repair/bubble-machine/"),
        ("Next: Gaming PC Fan Fix", "/cozy-repair/mini-games-fan-led-fix/#fan-motor"),
        ("All 24 Devices Database", "/cozy-repair/walkthrough/?item=vintage-toaster#device-database"),
        ("Day 11 Water Purifier", "/cozy-repair/water-purifier/"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-toaster-steps.webp", "Three-panel Cozy Repair Day 5 gameplay showing Kiki dropping off her order, scrubbing the cream three-button Vintage Toaster front panel, and Kiki picking up the restored toaster", "Day 5 (9th Project): Kiki's drop-off, cleaning the cream dial and three-button toaster face, and completion.", loading="eager")}
  </div>

  <section class="crp-section" id="toaster-steps" aria-labelledby="t-steps-heading">
    <h2 id="t-steps-heading">Step-by-Step Vintage Toaster Restoration</h2>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Open the Cream Shell &amp; Crumb Tray</h3>
        <p>Start by loosening every perimeter screw holding the rounded cream housing. Lift the outer panels away so the interior crumb tray and lever tracks are completely exposed.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Detail-Clean the Dial &amp; 3 Front Buttons</h3>
        <p>Scrub dark scorch marks and oil haze off the front faceplate—especially around the large center dial and the three dark circular buttons along the bottom edge—until the clean meter hits 100%.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Restore Internal Heating Contacts</h3>
        <p>Complete the internal electrical fix on the heating assembly and re-seat the crumb plate and lever linkage inside the chassis.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Reassemble &amp; Test Toast Pop</h3>
        <p>Reattach the clean cream body, tighten every outer screw, run the quick toast test, and hand the toaster back to Kiki before moving on to the Day 5 Gaming PC.</p>
      </div>
    </div>
  </section>

  <section class="crp-section" id="day5-next" aria-labelledby="t-next-heading">
    <h2 id="t-next-heading">Day 5 Second Order: Moving Straight Into the Gaming PC</h2>
    <p>Right after Kiki takes her restored Vintage Toaster home, the 10th workshop order arrives: the <strong>Gaming PC</strong> with 16 separate clean points and triple RGB case fans. Spray inside each fan bay individually, or check our full <a href="/cozy-repair/mini-games-fan-led-fix/#fan-motor">Fan Motor &amp; Gaming PC guide</a> if the clean bar stalls near 11/16.</p>
    {figure_block("/assets/cozy-repair/frames/frame-fan-motor-fix.webp", "Day 5 follow-up Cozy Repair gameplay showing Gaming PC triple RGB fan spraying at Clean 11/16 alongside custom color swatches and Hair Dryer nozzle teardown", "Up next on Day 5 (10th Project): Gaming PC triple-fan cleaning and custom paint swatch controls.")}
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_water_purifier(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Which day is the Water Purifier in Cozy Repair?",
            "a": "The Water Purifier appears on Day 11 in the late-game appliance sequence, right between Day 10's Red Espresso Maker and Day 12's Toy UFO."
        },
        {
            "q": "Why won't the Water Purifier cylinder open right away?",
            "a": "Spray and sponge the exterior blue sleeve and top collar first, then detach the black top valve head before lifting out the internal white filter cartridge and water line pieces."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Walkthrough (Day 11 &middot; Late-Game Appliance):</strong> Spray cleaner along the blue-white cylinder shell, scrub off mineral grime around the black top valve collar with the sponge, disassemble the filter cylinder onto the workbench mat, clean the inner cartridge and tubing fittings, and rebuild in reverse order so the seal closes cleanly.</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Schedule: Day 11</span>
        <span class="crp-chip">Category: Home Appliance</span>
        <span class="crp-chip">Core Steps: Spray Scrub + Cartridge Teardown</span>
      </div>
    </div>
    {action_strip([
        ("All 24 Devices Database", "/cozy-repair/walkthrough/?item=water-purifier#device-database"),
        ("Late Days 9-13 Overview", "/cozy-repair/walkthrough/#late-days"),
        ("Robot Cat (Day 8)", "/cozy-repair/robot-cat/"),
        ("99% Clean Stuck Fixes", "/cozy-repair/mini-games-fan-led-fix/#hidden-screws"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-purifier-steps.webp", "Three-panel Cozy Repair Day 11 Water Purifier gameplay showing spray bottle application on the blue-wrapped cylinder, sponge scrubbing around the black top cap, and all internal cartridge parts laid out on the mat", "Day 11 Water Purifier: Exterior spray, black cap sponge scrub, and full internal cartridge layout on the cutting mat.", loading="eager")}
  </div>

  <section class="crp-section" id="purifier-steps" aria-labelledby="wp-steps-heading">
    <h2 id="wp-steps-heading">Step-by-Step Water Purifier Restoration</h2>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Spray &amp; Sponge the Outer Cylinder</h3>
        <p>Apply the spray bottle down the full vertical length of the cylinder, then drag the sponge smoothly from the black top fitting down the white body to clear mineral deposits and dark smudges.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Detach the Black Top Valve Head</h3>
        <p>Once the exterior clean bar completes, unscrew and lift the black top connector assembly off the cylinder mouth so you can pull out the internal filter column.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Lay Out &amp; Clean Internal Filter Parts</h3>
        <p>Place the cylindrical cartridge, yellow locking collar, and white side pipe fittings onto the cutting mat. Scrub every internal connector ring before re-seating the filter.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Rebuild Cylinder &amp; Cap in Reverse</h3>
        <p>Seat the inner filter cartridge first, re-attach the side fittings and locking ring, press the black valve head back onto the top rim, and tighten the final fasteners.</p>
      </div>
    </div>
  </section>

  <section class="crp-section" id="after-day11" aria-labelledby="wp-next-heading">
    <h2 id="wp-next-heading">What Comes Right Before &amp; After Day 11</h2>
    <p>Day 11 sits right in the middle of the late-game appliance and toy run: Day 9 brings the Cream Typewriter, Day 10 brings Kiki&rsquo;s Red Espresso Maker, Day 12 introduces the red Toy UFO, and Day 13 moves to the full-chassis Toy Race Car. Compare every order in our <a href="/cozy-repair/walkthrough/?stage=late#device-database">Late-Game Days 9&ndash;13 filter</a>.</p>
    {figure_block("/assets/cozy-repair/frames/frame-days-9-to-13.webp", "Four-panel Cozy Repair late-game sequence showing Day 9 Cream Typewriter, Day 10 Red Espresso Maker, Day 12 Toy UFO, and Day 13 Toy Race Car on the cutting mat", "Surrounding late-game orders on Days 9, 10, 12, and 13 alongside Day 11's Water Purifier.")}
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_christmas_event(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Why does Cozy Repair say 'The item is still on its way' in the Christmas event?",
            "a": "The Christmas Tree event fetches seasonal order assets online. In recorded gameplay, playing offline triggered that message, and reconnecting Wi-Fi allowed the holiday order to load."
        },
        {
            "q": "How many items do you need to fix to win the Christmas Tree event?",
            "a": "The in-game Christmas Tree event prompt requires fixing 7 holiday items—including Amara's Nutcracker, Santa Mailbox (10/10 reassembly parts), and the Santa Train."
        },
        {
            "q": "Why won't Amara's Nutcracker come apart after removing the first screws?",
            "a": "The Nutcracker has a hidden second layer of inner screws underneath the initial fasteners. Remove the second screw set before separating the head, torso, and legs, and reassemble legs first, then head, back piece, and hat."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Answer (Level 5+ &middot; 7 Items):</strong> Introduced Dec 14 in <strong>iOS v1.0.153</strong> (plus Dec 22 <strong>v1.0.196</strong> holiday shop decor), the Christmas Tree event tracks <strong>7 seasonal items</strong>—Amara&rsquo;s <strong>Nutcracker</strong>, <strong>Santa Mailbox</strong> (10/10), and <strong>Santa Train</strong>. Keep <strong>internet ON</strong> (Wi-Fi or mobile data) so orders load.</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Debut: Dec 14 (iOS v1.0.153)</span>
        <span class="crp-chip">Lv 5 &middot; 7 Items</span>
        <span class="crp-chip crp-chip-alert">Internet ON</span>
      </div>
    </div>
    {action_strip([
        ("Santa Mailbox (10/10)", "#santa-mailbox"),
        ("Nutcracker Hidden Screws", "#nutcracker"),
        ("Santa Train Tips", "#santa-train"),
        ("Offline vs Online Ads", "/cozy-repair/platforms-no-ads-ai/#no-ads"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-christmas-santa-mailbox.webp", "Three-panel Cozy Repair Christmas Special gameplay showing Santa Claus at the holiday counter, Santa Mailbox Reassemble 10/10 workbench mat, and festive counter hand-in", "v1.0.196 Christmas Special: Santa Claus visiting the shop and the Santa Mailbox Reassemble (10/10) workbench.", loading="eager")}
  </div>

  <section class="crp-section" id="santa-mailbox" aria-labelledby="sm-heading">
    <h2 id="sm-heading">Santa Mailbox Walkthrough (10/10 Reassembly Parts)</h2>
    <p>Santa Claus visits the decorated workshop himself during the Christmas Special, dropping off a festive red-and-white <strong>Santa Mailbox</strong> on a holiday workbench mat:</p>
    <ol>
      <li><strong>Clear snow &amp; winter grime first:</strong> Scrub the curved red mailbox lid, flag lever, and decorative trim pieces before opening the body.</li>
      <li><strong>Track all 10 assembly pieces:</strong> Watch the top-right counter (<code>Santa Mailbox &middot; Reassemble (10/10)</code>). Seat the red inner box frame before attaching the front flap, side flag, decorative trim, and exterior screws.</li>
      <li><strong>Check your connection if the order locks:</strong> If tapping the Christmas Tree banner shows &ldquo;The item is still on its way,&rdquo; reconnect Wi-Fi or mobile data and reopen the event tab.</li>
    </ol>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="nutcracker" aria-labelledby="nc-heading">
    <h2 id="nc-heading">Amara&rsquo;s Nutcracker: Hidden Second-Layer Screws &amp; Rebuild Order</h2>
    <p>Amara brings in her mother&rsquo;s heirloom <strong>Nutcracker</strong> (noting it is her first Christmas away from home and Oscar is hosting a Christmas Eve cafe party at 7). This is the easiest holiday order to get stuck on:</p>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Trap</span>
        <h3>Find the Second Screw Layer</h3>
        <p>After removing the first visible screws, the torso still wiggles and will not separate. Look closely for the second set of recessed fasteners exposed underneath and remove every one before pulling the figure apart.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Rebuild</span>
        <h3>Exact Reassembly Order</h3>
        <p>After scraping grime off the inner jaw and music mechanism, rebuild from bottom up: <strong>Legs first &rarr; Head next &rarr; Back piece &rarr; Outer trim &amp; Hat &rarr; Final screws &rarr; Sticker</strong>.</p>
      </div>
    </div>
    {figure_block("/assets/cozy-repair/frames/frame-day8-stove.webp", "Snow-dusted Cozy Repair v1.0.196 winter storefront outside the workshop alongside indoor winter order gameplay", "v1.0.196 winter street decor outside Ellie's shop during the December Christmas event.")}
  </section>

  <section class="crp-section" id="santa-train" aria-labelledby="st-heading">
    <h2 id="st-heading">Santa Train &amp; Finishing All 7 Christmas Tree Items</h2>
    <p>The <strong>Santa Train</strong> follows the same motorized toy pattern as Day 13&rsquo;s Toy Race Car: detach the outer locomotive panels, scrub soot and grime off the wheels and smokestack, complete the internal motor/drive check, and reassemble in reverse order. Completing 7 total holiday orders finishes the Christmas Tree progress bar and unlocks the event reward.</p>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_platforms_ads_ai(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Is Cozy Repair on Steam, PC, or Nintendo Switch?",
            "a": "No official Steam or Nintendo Switch listing for Cozy Repair™ was found as of December 30, 2026. Apple Silicon Mac owners (M1+) can check App Store iOS compatibility, and PC/Mac browser players can try the separate HTML5 listing Cozy Repair! credited to Anyigame on Y8.com (posted December 29, 2026)."
        },
        {
            "q": "Does Cozy Repair have redeem codes or gift codes?",
            "a": "As of December 30, 2026 (mobile v1.0.196), no official promo or gift code entry screen appears in store listings, patch notes, or reviewed gameplay menus. Earn cash directly through customer orders ($11 to $24+ in verified early and mid-game jobs) instead of unofficial code generators."
        },
        {
            "q": "Does Cozy Repair use AI art?",
            "a": "Neither Google Play nor the Apple App Store displays an official AI-content disclosure as of December 30, 2026, so the studio's exact art pipeline remains undisclosed. One recorded video review highlights a backward OPEN sign and shifting townsperson portrait styles."
        },
        {
            "q": "Is Cozy Repair mod APK no ads safe to download?",
            "a": "No. Third-party modded APKs carry malware and account-theft risks. Use the official Remove Ads in-app purchase ($2.99 on the US App Store, shown at £2.69 in UK gameplay), or note that turning off Wi-Fi/mobile data let standard daily repairs run without interstitials in recorded play."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Mobile Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Answer:</strong> <strong>Cozy Repair&trade;</strong> is free on <strong>Android</strong> (FALCON GAMES, Android 8.0+) and <strong>iOS / iPadOS / Apple Silicon Mac</strong> (CONE LIMITED, iOS 15.0+, 436.7 MB). A separate HTML5 browser listing titled <em>Cozy Repair!</em> by <strong>Anyigame</strong> went live on <strong>Y8.com</strong> on Dec 29, 2026. No official Steam or Switch release and no official promo code system were found as of December 30, 2026.</p>
    </div>
    <div class="crp-table-wrap" style="margin-top:14px;">
      <table class="crp-table">
        <thead><tr><th>Platform</th><th>Status (Dec 30, 2026)</th><th>Price / Size</th><th>Publisher &amp; Store Notes</th></tr></thead>
        <tbody>
          <tr><td><strong>Android (Google Play)</strong></td><td><span class="crp-badge">Live</span></td><td>Free (IAP $0.99&ndash;$99.99)</td><td>FALCON GAMES &middot; v1.0.196 (Dec 22) &middot; Android 8.0+ &middot; 1M+ tier (4,649,932 raw) &middot; 4.77&#9733; (51,066 ratings)</td></tr>
          <tr><td><strong>iOS / iPadOS / Apple Silicon Mac</strong></td><td><span class="crp-badge">Live</span></td><td>Free &middot; 436.7 MB</td><td>CONE LIMITED &middot; v1.0.196 (Dec 22) &middot; iOS 15.0+ / M1+ Mac &middot; $2.99 US Remove Ads &middot; 4.88&#9733; (3,075 ratings)</td></tr>
          <tr><td><strong>Browser HTML5 (Y8.com)</strong></td><td><span class="crp-badge">Separate Listing</span></td><td>Free in browser</td><td>Credited to <strong>Anyigame</strong> (not FALCON GAMES) &middot; posted Dec 29, 2026 &middot; describes 449 orders</td></tr>
          <tr><td><strong>Steam (Windows / Mac)</strong></td><td><span class="crp-badge crp-badge-red">Not Found</span></td><td>N/A</td><td>No official Steam store page found on Dec 30, 2026; compare ReStory &amp; Cozy Game Restoration below</td></tr>
          <tr><td><strong>Nintendo Switch / Consoles</strong></td><td><span class="crp-badge crp-badge-red">Not Found</span></td><td>N/A</td><td>No Switch, PlayStation, or Xbox listing found on Dec 30, 2026</td></tr>
        </tbody>
      </table>
    </div>
    {action_strip([
        ("Download & Y8 Links", "#platforms"),
        ("Safe No-Ads Options", "#no-ads"),
        ("Codes Status (v1.0.196)", "#codes-status"),
        ("AI Art & vs ReStory", "#ai-restory"),
    ])}
  </div>

  <section class="crp-section" id="platforms" aria-labelledby="plat-heading">
    <h2 id="plat-heading">Mobile Store Links &amp; Separate Y8 Browser Listing</h2>
    <p>Download the mobile app from <a href="{esc(DATA["store_links"]["google_play"])}" target="_blank" rel="noopener noreferrer">Google Play (Android, FALCON GAMES)</a> or <a href="{esc(DATA["store_links"]["app_store"])}" target="_blank" rel="noopener noreferrer">Apple App Store (iOS, CONE LIMITED)</a>. For browser play without an app store, Y8 hosts a separate HTML5 listing credited to Anyigame: <a href="{esc(DATA["store_links"]["y8"])}" target="_blank" rel="noopener noreferrer">Cozy Repair! on Y8.com</a>.</p>
    {figure_block("/assets/cozy-repair/frames/frame-platforms-mobile-web.webp", "Three-panel official Cozy Repair mobile gameplay views showing laptop cleaning split-screen, cassette radio teardown, and retro camcorder polishing", "Official mobile workbench views across laptop, cassette radio, and retro camcorder repairs.", loading="eager")}
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="no-ads" aria-labelledby="noads-heading">
    <h2 id="noads-heading">No Ads Options: Official Remove Ads vs Offline Mode (Skip Mod APKs)</h2>
    <p>Interstitial ads play between customer orders (your pet shop cat pops up briefly to warn you right before an ad plays). Skip risky third-party &ldquo;mod APK no ads&rdquo; downloads and weigh these two documented mobile options:</p>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Option 1</span>
        <h3>Official Remove Ads Purchase ($2.99 US)</h3>
        <p>The US Apple App Store lists a <strong>$2.99 Remove Ads</strong> in-app purchase (UK gameplay shows &pound;2.69). App Store version history also notes past fixes for cases where ads persisted after buying Remove Ads, so update to v1.0.196+ and contact store billing support if an entitlement issue occurs.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Option 2</span>
        <h3>Offline Reload Trade-Off (Observed Behavior)</h3>
        <p>In recorded mobile gameplay, reloading with Wi-Fi and mobile data turned off allowed standard daily repairs to continue without interstitial ads, though behavior can vary across updates and devices. Seasonal events (Christmas Tree) stall on &ldquo;item is still on its way&rdquo; and ad-gated shop skins (such as Blue Glitter) stay locked until you reconnect.</p>
      </div>
    </div>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="codes-status" aria-labelledby="codes-heading">
    <h2 id="codes-heading">Cozy Repair Codes Status (Mobile v{esc(DATA["version"])})</h2>
    <p><strong>Current Status: No Official Redeem Codes Found.</strong> As of December 30, 2026, official Google Play and App Store descriptions, release notes, and reviewed gameplay menus show no Promo Code, Gift Code, or Redeem box. Because cash comes steadily from customer payouts ($11&ndash;$24 in verified early/mid jobs), avoid third-party &ldquo;unlimited money&rdquo; code generators or modded APKs.</p>
  </section>

  <section class="crp-section" id="ai-restory" aria-labelledby="ai-heading">
    <h2 id="ai-heading">Does Cozy Repair Use AI Art? &amp; How It Compares to ReStory</h2>
    <p><strong>AI Art Disclosure Status:</strong> Neither Google Play nor the Apple App Store displays a formal AI disclosure badge for <em>Cozy Repair&trade;</em> as of December 30, 2026, so the developer&rsquo;s exact art pipeline is not officially disclosed. One widely watched gameplay review notes a backward <code>OPEN</code> door sign on Day 1 and noticeable style shifts across townsperson portraits alongside smooth 3D device repair stages.</p>
    <div class="crp-table-wrap">
      <table class="crp-table">
        <thead><tr><th>Game</th><th>Platform</th><th>Price</th><th>Main Focus</th></tr></thead>
        <tbody>
          <tr><td><strong>Cozy Repair&trade;</strong> (FALCON GAMES / CONE LIMITED)</td><td>Android, iOS, Apple Silicon Mac</td><td>Free (Ads / IAP)</td><td>Timer-free touch ASMR cleaning, quick mini-games, stickers, Bram shop lore</td></tr>
          <tr><td><strong>Cozy Repair!</strong> (Anyigame on Y8)</td><td>Browser HTML5 (Y8.com)</td><td>Free in browser</td><td>Separate Y8 browser listing posted Dec 29, 2026 describing 449 orders</td></tr>
          <tr><td><strong>Cozy Game Restoration</strong> (Parasol Corp)</td><td>Steam (PC / Mac)</td><td>Paid ($14.99)</td><td>Retro game cartridges &amp; consoles, 9 tools, shelf rarity &amp; 20 Steam achievements (<a href="/cozy-game-restoration/">our hub</a>)</td></tr>
          <tr><td><strong>ReStory: Chill Electronics Repairs</strong></td><td>Steam (PC)</td><td>Paid PC sim</td><td>2000s Tokyo narrative electronics workshop with deeper manual soldering and branching story</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_story_characters(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    chars = DATA["characters"]
    c_total = len(chars)
    c_mys = sum(1 for x in chars if x["group"] == "mystery")
    c_reg = sum(1 for x in chars if x["group"] == "regular")
    c_own = sum(1 for x in chars if x["group"] == "owner")
    c_hol = sum(1 for x in chars if x["group"] == "holiday")
    char_rows = []
    for idx, ch in enumerate(chars, 1):
        char_rows.append(
            f'<tr id="char-{esc(ch["id"])}" data-group="{esc(ch["group"])}" data-order="{idx}" data-name="{esc(ch["name"])}">'
            f'<td><div class="crp-item-cell">{img_tag(ch["icon"], "", cls="crp-item-icon")}<div><strong class="crp-item-name">{esc(ch["name"])}</strong></div></div></td>'
            f'<td><span class="crp-badge">{esc(ch["group_label"])}</span></td>'
            f'<td>{esc(ch["first_day"])}</td>'
            f'<td>{esc(ch["items"])}</td>'
            f'<td>{esc(ch["story_role"])}</td>'
            "</tr>"
        )
    char_rows.append(f'<tr class="crp-empty-row" hidden><td colspan="5">No characters match this filter. Click Reset to show all {c_total} entries.</td></tr>')

    faqs = [
        {
            "q": "Who is Bram in Cozy Repair?",
            "a": "Old Bram was the previous owner of the neighborhood electronics repair shop that Ellie takes over on Day 1. In recorded gameplay dialogue, Lyra mentions the shop used to belong to Bram on Day 2, and Oscar mentions hearing shouting the night Bram died after Day 3's Gramophone repair."
        },
        {
            "q": "Who is the main character you play as in Cozy Repair?",
            "a": "You play as Ellie, a newly arrived repair technician running the small street-corner workshop alongside her orange pet cat."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Mobile Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Story Summary:</strong> Beneath its relaxing ASMR repairs, Cozy Repair follows <strong>Ellie</strong> and her pet cat taking over <strong>old Bram&rsquo;s</strong> corner electronics shop. Across Days 1&ndash;3, returning neighbors drop quiet mystery breadcrumbs—Lyra remarks that the shop used to belong to Bram, and cafe owner Oscar recalls hearing shouting the night Bram died.</p>
    </div>
    {action_strip([
        ("Bram Mystery Timeline", "#bram-timeline"),
        (f"All {c_total} Character Entries", "#characters-table"),
        ("Day 4 Kiki Bubble Machine", "/cozy-repair/bubble-machine/"),
        ("Day 8 Amora Robot Cat", "/cozy-repair/robot-cat/"),
    ])}
  </div>

  <section class="crp-section" id="bram-timeline" aria-labelledby="bram-heading">
    <h2 id="bram-heading">The Old Bram Lore Timeline (From Recorded Gameplay)</h2>
    <p>Players searching for <strong>&ldquo;Cozy Repair Bram&rdquo;</strong> or <strong>&ldquo;Cozy Repair lore&rdquo;</strong> are usually reacting to the unexpected mystery tone introduced across Day 2 and Day 3 (often read by players as a cozy shop mystery thread):</p>
    <ol>
      <li><strong>Day 1 Opening &mdash; Ellie Takes Over:</strong> Ellie opens the shop with her orange cat. Courier <strong>Zoe</strong> introduces the street (cafe up the lane, grocery, weekend flea market) while bringing in her dusty Alarm Clock.</li>
      <li><strong>Day 2 Clue &mdash; Lyra&rsquo;s Camera:</strong> <strong>Lyra</strong> (who runs a sound restoration workshop down the street) picks up her repaired camera and remarks that the shop used to be old Bram&rsquo;s.</li>
      <li><strong>Day 3 Hook &mdash; Oscar&rsquo;s Gramophone:</strong> After you restore cafe owner <strong>Oscar&rsquo;s</strong> vintage gramophone, his closing remarks mention hearing shouting on the night Bram died, kicking off the shop&rsquo;s background mystery.</li>
      <li><strong>Days 4&ndash;15 &amp; Holiday Side Stories:</strong> Between lore hints, regulars return with ongoing neighborhood arcs—Kiki promotes your shop on her channel (Day 4&ndash;5), Zoe hurries back on Day 8 to cook sour noodles, and Amara mentions Oscar&rsquo;s Christmas Eve cafe party at 7 during the holiday event.</li>
    </ol>
    {figure_block("/assets/cozy-repair/frames/frame-story-customers.webp", "Four-panel Cozy Repair character strip showing Zoe on Day 1, Lyra on Day 2, Nora on Day 3, and Theo on Day 6 standing at the wooden shop counter", "Verified neighborhood regulars at Ellie's counter: Zoe (Day 1), Lyra (Day 2), Nora (Day 3), and Theo (Day 6).", loading="eager")}
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="characters-table" aria-labelledby="ch-heading">
    <h2 id="ch-heading">Filterable Cozy Repair Characters Directory ({c_total} Entries)</h2>
    <div class="crp-filter-bar" role="region" aria-label="Character directory filters">
      <div class="crp-filter-field">
        <label for="crp-char-search">Search name or item</label>
        <input id="crp-char-search" type="search" placeholder="e.g. Bram, Kiki, Toaster, Amora">
      </div>
      <div class="crp-filter-field">
        <label for="crp-char-group">Story Group</label>
        <select id="crp-char-group">
          <option value="all">All Entries ({c_total})</option>
          <option value="mystery">Bram Mystery Key Figures ({c_mys})</option>
          <option value="regular">Regular Customers ({c_reg})</option>
          <option value="owner">Shop Team ({c_own})</option>
          <option value="holiday">Holiday Event ({c_hol})</option>
        </select>
      </div>
      <div class="crp-filter-field">
        <label for="crp-char-sort">Sort Characters</label>
        <select id="crp-char-sort">
          <option value="story-asc">Sort: Story Order</option>
          <option value="name-asc">Sort: Name A&ndash;Z</option>
          <option value="name-desc">Sort: Name Z&ndash;A</option>
        </select>
      </div>
      <div class="crp-filter-field" style="justify-content:flex-end;">
        <button type="button" id="crp-char-reset" class="crp-btn crp-btn-ghost">Reset Filter</button>
      </div>
    </div>
    <p id="crp-char-count" class="crp-count-status" aria-live="polite">Showing {c_total} of {c_total} verified characters</p>
    <div class="crp-table-wrap">
      <table class="crp-table" id="crp-char-table">
        <thead><tr><th>Character</th><th>Role</th><th>First Seen</th><th>Devices Brought</th><th>Story Details</th></tr></thead>
        <tbody>{"".join(char_rows)}</tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_levels(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    all_devs = sorted(
        DATA["devices"] + DATA["extended_devices"],
        key=lambda d: (int(d["day"]), 0 if d["slug"] in {x["slug"] for x in DATA["devices"]} else 1, d["name"]),
    )
    c_total = len(all_devs)
    c_early = sum(1 for x in all_devs if x["stage"] == "early")
    c_mid = sum(1 for x in all_devs if x["stage"] == "mid")
    c_late = sum(1 for x in all_devs if x["stage"] == "late")
    c_hol = sum(1 for x in all_devs if x["stage"] == "holiday")

    rows_html = []
    for idx, d in enumerate(all_devs, 1):
        if d.get("icon"):
            icon_html = img_tag(d["icon"], "", cls="crp-item-icon")
        else:
            icon_html = f'<span class="crp-item-badge" aria-hidden="true">{esc(d.get("badge", "CR"))}</span>'
        rows_html.append(
            f'<tr id="dev-{esc(d["slug"])}" data-slug="{esc(d["slug"])}" '
            f'data-stage="{esc(d["stage"])}" data-cat="{esc(d["category"])}" '
            f'data-fix="{esc(d["fix_type"])}" data-day="{int(d["day"])}" data-order="{idx}" data-name="{esc(d["name"])}">'
            f'<td><strong>#{idx}</strong> &middot; {esc(d["day_label"])}</td>'
            f'<td><div class="crp-item-cell">{icon_html}'
            f'<div><a class="crp-item-name" href="{esc(d["guide_url"])}">{esc(d["name"])}</a>'
            f'<span class="crp-item-sub">{esc(d["category_label"])}</span></div></div></td>'
            f'<td>{esc(d["customer"])}</td>'
            f'<td><span class="crp-badge">{esc(d["fix_label"])}</span></td>'
            f'<td>{esc(d["payout"])}</td>'
            f'<td>{esc(d["notes"])}</td>'
            "</tr>"
        )
    rows_html.append(
        f'<tr class="crp-empty-row" hidden><td colspan="6">No levels match your filter. Click Reset Filters to view all {c_total} verified orders.</td></tr>'
    )

    faqs = [
        {
            "q": "How many levels are in Cozy Repair on mobile vs Y8 browser?",
            "a": "On mobile (Android and iOS v1.0.196), our verified tracker covers 28 daily orders across Days 1 through 15 plus 3 Christmas Tree event orders (31 total), with recorded no-commentary runs continuing through Days 16 to 20 and no confirmed final ending. Separately, the December 29, 2026 Y8.com HTML5 browser listing credited to Anyigame describes 449 total repair orders."
        },
        {
            "q": "What is the difference between Days, Levels, and Orders in Cozy Repair?",
            "a": "Each in-game Day typically contains two customer orders (for example, Day 4 has Hector's Cassette Radio and Kiki's Bubble Machine; Day 10 has Kiki's Espresso Maker and Lyra's Mini Arcade). Shop Level milestones gate seasonal content—such as unlocking the 7-item Christmas Tree event at Level 5."
        },
        {
            "q": "What devices appear on Day 14 and Day 15 in Cozy Repair?",
            "a": "Recorded gameplay confirms Wireless Earbuds (Clean 5-part meter) on Day 14 and the Cassette Robot (Clean 12-part meter) on Day 15, right after Day 13's Toy Race Car and Hair Crimper."
        }
    ]

    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Mobile Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Answer:</strong> In mobile <strong>Cozy Repair&trade;</strong> (v{esc(DATA["version"])}), progression runs by <strong>Days</strong> (2 customer orders per day across Days 1&ndash;13) and <strong>Shop Levels</strong> (Level 5 unlocks the Christmas Tree event). This tracker verifies <strong>{c_total} orders</strong> through Day 15 (28 daily + 3 holiday), with recorded runs continuing into Days 16&ndash;20 and no confirmed hard ending. Separately, Anyigame&rsquo;s Y8.com HTML5 listing describes <strong>449 orders</strong>.</p>
    </div>
    {action_strip([
        ("Filter Days 9-15 Late Levels", "/cozy-repair/levels/?stage=late#device-database"),
        ("Day 4 Cassette Radio", "/cozy-repair/radio/"),
        ("Day 7 Retro Teal TV", "/cozy-repair/teal-tv/"),
        ("Day 10 Mini Arcade", "/cozy-repair/mini-arcade/"),
        ("Fan Motor & LED Fixes", "/cozy-repair/mini-games-fan-led-fix/"),
        ("Christmas Event (Lv 5)", "/cozy-repair/christmas-event/"),
    ])}
  </div>

  <section class="crp-section" id="device-database" aria-labelledby="lvl-db-heading">
    <h2 id="lvl-db-heading">Complete Cozy Repair Levels &amp; Orders Tracker ({c_total} Verified Entries)</h2>
    <nav class="crp-toc" aria-label="On this page" style="margin:0 0 12px;">
      <a href="#device-database">{c_total}-Order Filterable List</a>
      <a href="#progression-milestones">Days vs Levels vs Y8 449</a>
      <a href="#day14-beyond">Day 14&ndash;15 &amp; Day 16&ndash;20 Notes</a>
      <a href="#faq">FAQ</a>
    </nav>
    <p>Filter every verified order from Day 1 through Day 15 plus the 3 Christmas Tree items. Use <strong>Copy Share Link</strong> to share a filtered view with zero browser storage.</p>
    <div class="crp-filter-bar" role="region" aria-label="Levels database filters">
      <div class="crp-filter-field">
        <label for="crp-filter-search">Search level, device, or customer</label>
        <input id="crp-filter-search" type="search" placeholder="e.g. Radio, Day 14, Lyra, Earbuds">
      </div>
      <div class="crp-filter-field">
        <label for="crp-filter-stage">Day / Stage</label>
        <select id="crp-filter-stage">
          <option value="all">All Stages ({c_total})</option>
          <option value="early">Early: Days 1&ndash;4 ({c_early})</option>
          <option value="mid">Mid: Days 5&ndash;8 ({c_mid})</option>
          <option value="late">Late: Days 9&ndash;15 ({c_late})</option>
          <option value="holiday">Christmas Event ({c_hol})</option>
        </select>
      </div>
      <div class="crp-filter-field">
        <label for="crp-filter-cat">Device Category</label>
        <select id="crp-filter-cat">
          <option value="all">All Categories</option>
          <option value="gadgets">Gadgets &amp; Toys</option>
          <option value="audio">Audio &amp; Cameras</option>
          <option value="appliances">Home Appliances</option>
          <option value="computing">Computing &amp; Phones</option>
          <option value="holiday">Christmas Event</option>
        </select>
      </div>
      <div class="crp-filter-field">
        <label for="crp-filter-fix">Repair Mechanic</label>
        <select id="crp-filter-fix">
          <option value="all">All Mechanics</option>
          <option value="fan">Fan Motor &amp; Moving Parts</option>
          <option value="circuit">Circuit &amp; LED Board</option>
          <option value="clean">Deep Clean &amp; Rebuild</option>
          <option value="grid">Number Grid Puzzle</option>
          <option value="screws">Multi-Layer Screws</option>
        </select>
      </div>
    </div>
    <div class="crp-filter-actions">
      <span id="crp-filter-count" class="crp-count-status" aria-live="polite">Showing {c_total} of {c_total} verified orders</span>
      <div class="crp-btn-row">
        <label for="crp-filter-sort" class="crp-skip">Sort order</label>
        <select id="crp-filter-sort" aria-label="Sort order" style="min-height:44px;padding:6px 10px;border:1.5px solid var(--crp-control-border);border-radius:6px;background:#fff;color:var(--crp-ink);">
          <option value="day-asc">Sort: Day 1 to Event</option>
          <option value="day-desc">Sort: Event to Day 1</option>
          <option value="name-asc">Sort: Device A&ndash;Z</option>
        </select>
        <button type="button" id="crp-filter-share" class="crp-btn">Copy Share Link</button>
        <button type="button" id="crp-filter-reset" class="crp-btn crp-btn-ghost">Reset Filters</button>
      </div>
    </div>
    <div class="crp-table-wrap">
      <table class="crp-table" id="crp-device-table">
        <thead>
          <tr><th>Order &amp; Day</th><th>Device</th><th>Customer</th><th>Core Fix</th><th>Payout</th><th>Key Workbench Step</th></tr>
        </thead>
        <tbody>{"".join(rows_html)}</tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="progression-milestones" aria-labelledby="prog-heading">
    <h2 id="prog-heading">Days vs Shop Levels vs Y8 Browser 449 Orders</h2>
    <p>Players often see conflicting totals online because mobile progression tracks Days, individual Orders, and Shop Levels separately—while Y8 hosts an independent browser listing:</p>
    <div class="crp-table-wrap">
      <table class="crp-table">
        <thead><tr><th>Progression Unit</th><th>Verified Count / Threshold</th><th>What Unlocks or Changes</th></tr></thead>
        <tbody>
          <tr><td><strong>Days 1&ndash;8 (Core Story)</strong></td><td>16 orders (2 per day)</td><td>Teaches unscrewing, soap bath, PCB tracing, number grid, custom paint, stickers, and introduces old Bram&rsquo;s lore (<a href="/cozy-repair/story-characters-bram/">15 characters</a>)</td></tr>
          <tr><td><strong>Shop Level 5 Milestone</strong></td><td>Unlocks Christmas Tree Event</td><td>Opens the 7-item holiday banner (introduced Dec 14 in iOS v1.0.153; requires Wi-Fi/mobile data)</td></tr>
          <tr><td><strong>Days 9&ndash;13 (Full Pairs)</strong></td><td>10 orders (2 per day)</td><td>Returning regulars (Evelyn, Toby, Kiki, Lyra) plus multi-part items like Mini Arcade, Mini Projector, and Hair Crimper</td></tr>
          <tr><td><strong>Days 14&ndash;20+ (Ongoing)</strong></td><td>Day 14 Earbuds, Day 15 Cassette Robot &amp; Day 16&ndash;20 runs</td><td>Rotation continues past Day 15 with tighter cleaning counts (Clean 5/5 to Clean 12/12) and no confirmed final story ending</td></tr>
          <tr><td><strong>v1.0.196 Mini-Game Pool</strong></td><td>+20 Easy boards (Dec 22, 2026)</td><td>Added a quick mini-game tutorial and 20 easier circuit/puzzle boards across Android &amp; iOS</td></tr>
          <tr><td><strong>Y8.com HTML5 Listing</strong></td><td>449 orders described</td><td>Separate browser entry titled <em>Cozy Repair!</em> by Anyigame (Dec 29, 2026); see <a href="/cozy-repair/platforms-no-ads-ai/">Platforms &amp; Y8 status</a></td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="day14-beyond" aria-labelledby="d14-heading">
    <h2 id="d14-heading">Late-Game Levels Breakdown: Days 9&ndash;15 &amp; Beyond</h2>
    <p>Once you clear Amora&rsquo;s Day 8 Robot Cat ($24) and Zoe&rsquo;s Induction Stove (+$19), the workbench shifts into dense late-game pairings:</p>
    <ul>
      <li><strong>Day 9 (Evelyn &amp; Toby):</strong> Clean Evelyn&rsquo;s book-club Cream Typewriter in the morning, then restore Toby&rsquo;s blocky cream-and-pink Toy Blaster in the afternoon.</li>
      <li><strong>Day 10 (Kiki &amp; Lyra):</strong> Descales Kiki&rsquo;s Red Espresso Maker first, then follow our <a href="/cozy-repair/mini-arcade/">Day 10 Mini Arcade walkthrough</a> for Lyra&rsquo;s burned-out tabletop cabinet.</li>
      <li><strong>Day 11 (Purifier &amp; Toothbrush):</strong> Finish the <a href="/cozy-repair/water-purifier/">Water Purifier</a> cartridge teardown, followed by the vertical Electric Toothbrush motor collar clean.</li>
      <li><strong>Day 12 (UFO &amp; Mini Projector):</strong> Clear the red Toy UFO saucer and green alien dome, then unscrew the Mini Projector base to fix its lamp PCB and add body stickers.</li>
      <li><strong>Day 13 (Race Car &amp; Hair Crimper):</strong> Strip all four wheels on the Toy Race Car, then scrub scorched styling plates on the hinged Hair Crimper.</li>
      <li><strong>Day 14 &amp; Day 15 (Wireless Earbuds &amp; Cassette Robot):</strong> Day 14 narrows down to precision spraying on Wireless Earbuds (<code>Clean 4/5</code> &rarr; <code>5/5</code>), while Day 15 brings a 12-spot Cassette Robot cleaning job (<code>Clean 0/12</code>). Recorded playthroughs confirm additional orders running from Day 16 through Day 20.</li>
    </ul>
    {figure_block("/assets/cozy-repair/frames/frame-levels-late-orders.webp", "Four-panel Cozy Repair late-game levels strip showing Day 9 Toy Blaster, Day 11 Electric Toothbrush, Day 12 Mini Projector sticker finish, and Day 16-20 pink gadget restoration", "Verified late-game Cozy Repair levels: Day 9 Toy Blaster, Day 11 Electric Toothbrush, Day 12 Mini Projector, and Day 16-20 continuation.")}
    {figure_block("/assets/cozy-repair/frames/frame-days-9-to-13.webp", "Four-panel Cozy Repair Days 9 to 13 sequence featuring Cream Typewriter, Red Espresso Maker, Red Toy UFO, and Toy Race Car on the blue cutting mat", "Companion Days 9 to 13 orders: Evelyn's Typewriter, Kiki's Espresso Maker, Toy UFO, and Toy Race Car.")}
  </section>

  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_radio(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Which day is the Cassette Radio in Cozy Repair?",
            "a": "Hector brings his broken Retro Cassette Radio on Day 4 as the 7th overall workshop project (immediately before Kiki's Bubble Machine), paying a +$12 tip upon completion."
        },
        {
            "q": "How many teardown and clean steps are in the Cassette Radio level?",
            "a": "Recorded gameplay displays a 25-step teardown meter (Take apart 25/25), an 8-spot cleaning phase (Clean 8/8), an internal green PCB circuit fix, and a 25-step reassembly meter plus custom paint and music-note stickers."
        },
        {
            "q": "Why do some Radio guides mention Lúcia's Vintage Radio on Level 5?",
            "a": "That is a separate five-item browser game hosted on cozy-repair.com featuring Lúcia's wooden walnut Vintage Radio. In FALCON GAMES' mobile Cozy Repair™, the Day 4 order is Hector's portable Cassette Radio boombox."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Walkthrough (Day 4 &middot; Hector &middot; +$12 Tip):</strong> Unscrew all <strong>25 teardown parts</strong> on Hector&rsquo;s retro Cassette Radio (front deck frame, tape door, speaker covers, and rear battery shell), clear all <strong>8 clean targets</strong> around the deck and vents, repair the burned <strong>green internal PCB</strong>, reassemble in reverse order (<code>25/25</code>), and finish with fresh paint and music-note stickers.</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Schedule: Day 4 (7th Order)</span>
        <span class="crp-chip">Customer: Hector</span>
        <span class="crp-chip">Reward: +$12 Tip</span>
        <span class="crp-chip">Counters: 25 Parts &middot; 8 Clean Spots</span>
      </div>
    </div>
    {action_strip([
        ("Next on Day 4: Bubble Machine", "/cozy-repair/bubble-machine/"),
        ("LED & PCB Circuit Fix", "/cozy-repair/mini-games-fan-led-fix/#led-board"),
        ("All 31 Levels & Days", "/cozy-repair/levels/?item=cassette-radio#device-database"),
        ("Mobile vs Vintage Radio", "#radio-disambiguation"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-radio-teardown.webp", "Three-panel Cozy Repair Day 4 Cassette Radio gameplay showing Take apart 24/25 on the dirty beige boombox, Clean 0/8 with tape deck parts laid on the mat, and Reassemble 23/25 tightening teal shell screws", "Day 4 Cassette Radio counters: Take apart (24/25), Clean (0/8) internal deck layout, and Reassemble (23/25).", loading="eager")}
  </div>

  <section class="crp-section" id="radio-steps" aria-labelledby="rad-steps-heading">
    <h2 id="rad-steps-heading">Step-by-Step Cassette Radio Restoration (25 Parts)</h2>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Complete the 25-Part Teardown</h3>
        <p>Start with the outer shell screws, lift off the twin speaker grilles and front cassette deck frame, pop open the tape door, and set the control buttons and rear casing cleanly onto the blue mat until <code>Take apart (25/25)</code> clears.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Hit All 8 Cleaning Zones</h3>
        <p>Switch to spray and sponge to clear sticky dust across the front speaker rims, recessed tape well, carry handle, and rear battery compartment (watch the top-right <code>Clean (0/8)</code> counter so no small bezel stays dirty).</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Fix the Burned Green PCB Board</h3>
        <p>With the interior exposed, trace the damaged paths on the green circuit board—connect outer edge pins first so inner wires never cross. If you hit a tough board, check our <a href="/cozy-repair/mini-games-fan-led-fix/#led-board">LED &amp; PCB guide</a>.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Reassemble (25/25), Paint &amp; Add Stickers</h3>
        <p>Snap the internal chassis and speaker grilles back in reverse order, drive every casing screw home, pick your finish color (such as bright retro orange-black), and place music-note stickers on the front housing to collect Hector&rsquo;s <strong>+$12 tip</strong>.</p>
      </div>
    </div>
    {figure_block("/assets/cozy-repair/frames/frame-radio-pcb-stickers.webp", "Three-panel Cozy Repair Day 4 Cassette Radio gameplay showing the exposed green circuit board repair, disassembled rear boombox shell, and finished orange-black radio with purple music-note stickers", "Steps 3 to 4: Green PCB circuit repair, rear shell alignment, and placing music-note stickers on Hector's restored radio.")}
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="radio-disambiguation" aria-labelledby="rad-dis-heading">
    <h2 id="rad-dis-heading">Cassette Radio (Mobile) vs Vintage Radio (Web Clone)</h2>
    <p>Two different repair games show up when players search for <strong>&ldquo;Cozy Repair radio&rdquo;</strong>. Confirm which version you are playing before following steps:</p>
    <div class="crp-table-wrap">
      <table class="crp-table">
        <thead><tr><th>Feature</th><th>Cozy Repair&trade; Mobile (FALCON GAMES)</th><th>cozy-repair.com Browser Game</th></tr></thead>
        <tbody>
          <tr><td><strong>Device &amp; Schedule</strong></td><td><strong>Cassette Radio</strong> (Day 4, 7th order)</td><td>L&uacute;cia&rsquo;s <strong>Vintage Radio</strong> (Level 5)</td></tr>
          <tr><td><strong>Customer</strong></td><td>Hector (+$12 tip)</td><td>L&uacute;cia</td></tr>
          <tr><td><strong>Visual Design</strong></td><td>Portable boombox with twin speakers, cassette door, and carry handle</td><td>Walnut wood tabletop tube radio with glass frequency dial</td></tr>
          <tr><td><strong>Core Mechanics</strong></td><td>25-part screw teardown, 8-spot clean, green PCB trace, paint &amp; stickers</td><td>Dial glass removal, 14 workpieces, walnut waxing, frequency tuning</td></tr>
        </tbody>
      </table>
    </div>
    <p style="margin-top:12px;">Right after Hector picks up his restored radio, Kiki walks in for the second Day 4 job: continue directly to our <a href="/cozy-repair/bubble-machine/">Day 4 Bubble Machine walkthrough</a>.</p>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_teal_tv(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Which day do you repair the Teal TV in Cozy Repair?",
            "a": "The Retro Teal TV appears on Day 7 as the 14th overall workshop project, immediately after the Day 7 Leaf Blower and right before Day 8's Amora Robot Cat."
        },
        {
            "q": "Why is the Teal TV stuck near 95% to 99% clean?",
            "a": "Grime lingers along the narrow slots of the front speaker grille, around the two side tuner dials, and along the inside lip of the detached green bezel frame. Wipe those edges after removing the outer frame."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Walkthrough (Day 7 &middot; 14th Order):</strong> Unscrew the retro green casing on the customer&rsquo;s <strong>Teal TV</strong>, lift the rectangular front bezel cleanly away from the glass CRT tube, scrub dust out of the speaker slats and rotary channel knobs, solve the internal display PCB fix, and reassemble in reverse order until the cozy cat broadcast lights up cleanly.</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Schedule: Day 7 (14th Order)</span>
        <span class="crp-chip">Category: Computing &amp; Screens</span>
        <span class="crp-chip">Core Steps: Bezel Teardown + CRT + Display PCB</span>
      </div>
    </div>
    {action_strip([
        ("Next Day: Robot Cat ($24)", "/cozy-repair/robot-cat/"),
        ("LED & PCB Circuit Fix", "/cozy-repair/mini-games-fan-led-fix/#led-board"),
        ("All 31 Levels & Days", "/cozy-repair/levels/?item=teal-tv#device-database"),
        ("Day 7 Leaf Blower Tips", "#day7-shift"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-tealtv-steps.webp", "Three-panel Cozy Repair Day 7 Teal TV gameplay showing the sunglasses customer dropping off the box, detached green CRT bezel and screen parts on the cutting mat, and final counter pickup", "Day 7 Teal TV: Customer drop-off, green front bezel and CRT tube teardown on the cutting mat, and pickup.", loading="eager")}
  </div>

  <section class="crp-section" id="tealtv-steps" aria-labelledby="tv-steps-heading">
    <h2 id="tv-steps-heading">Step-by-Step Retro Teal TV Restoration</h2>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Detach the Green Front Bezel &amp; Back Shell</h3>
        <p>Remove every perimeter screw on the teal housing, then lift the rounded green front bezel frame straight off so the heavy glass CRT block and side dial panel lie exposed on the cutting mat.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Wipe the CRT Glass, Knobs &amp; Speaker Grille</h3>
        <p>Use smooth horizontal strokes across the curved glass tube, then brush carefully inside the narrow horizontal speaker vents and around both rotary tuning dials so no leftover smudge blocks 100% clean.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Repair the Internal Display Board</h3>
        <p>Complete the internal circuit trace puzzle behind the CRT module (lock in outer border terminals first). Refer to our <a href="/cozy-repair/mini-games-fan-led-fix/#led-board">Circuit &amp; LED Board guide</a> if a wire path overlaps.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Reassemble &amp; Verify Screen Broadcast</h3>
        <p>Seat the internal screen chassis first, press the clean green bezel over the tube, reattach the aerial antenna and outer screws, and confirm the bright orange cat broadcast appears before handing the TV back.</p>
      </div>
    </div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="day7-shift" aria-labelledby="tv-shift-heading">
    <h2 id="tv-shift-heading">Full Day 7 Shift: Leaf Blower &rarr; Teal TV &rarr; Day 8 Robot Cat</h2>
    <p>Day 7 pairs an outdoor fan job with a classic screen repair: clear mud and motor dust from the <strong>Leaf Blower</strong> impeller first (covered in our <a href="/cozy-repair/mini-games-fan-led-fix/#fan-motor">Fan Motor fix guide</a>), then restore the <strong>Retro Teal TV</strong>. Finishing Day 7 unlocks the highest-paying mid-game shift on <a href="/cozy-repair/robot-cat/">Day 8: Amora&rsquo;s Robot Cat ($24) and Zoe&rsquo;s Induction Stove (+$19)</a>.</p>
    {figure_block("/assets/cozy-repair/frames/frame-tealtv-day7-shift.webp", "Three-panel Cozy Repair Day 7 gameplay showing the purple-jacket sunglasses customer, the restored green Teal TV displaying a bright orange cat screen, and Day 7's Leaf Blower repair", "Day 7 shift overview: Sunglasses regular, restored Teal TV with glowing cat broadcast, and companion Leaf Blower.")}
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_mini_arcade(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    faqs = [
        {
            "q": "Which day and customer bring the Mini Arcade in Cozy Repair?",
            "a": "Lyra returns on Day 10 Afternoon with her burned-out purple Mini Arcade cabinet, immediately after Kiki's Day 10 Morning Red Espresso Maker."
        },
        {
            "q": "How do you avoid missing parts when rebuilding the Mini Arcade?",
            "a": "Lay both purple side panels, the control deck (joystick and colored buttons), and the screen bezel flat on the cutting mat, then reassemble from the inner motherboard outward so side walls lock flush."
        }
    ]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Cozy Repair Guide &middot; Updated {esc(DATA["updated"])} &middot; Patch v{esc(DATA["version"])}</p>
    <div class="crp-answer-box">
      <p><strong>Direct Walkthrough (Day 10 Afternoon &middot; Lyra):</strong> Unscrew the purple outer side walls of <strong>Lyra&rsquo;s Mini Arcade Cabinet</strong>, lift out the control deck, rainbow side trim, and marquee glass onto the cutting mat, scrub soot and sticky grime off the joystick and buttons, repair the burned internal circuit board, and rebuild the cabinet so the neon display lights up.</p>
      <div class="crp-kicker-row">
        <span class="crp-chip">Schedule: Day 10 Afternoon</span>
        <span class="crp-chip">Customer: Lyra (Return)</span>
        <span class="crp-chip">Morning Pair: Kiki&rsquo;s Espresso Maker</span>
        <span class="crp-chip">Core Steps: Full Cabinet Strip + Burned PCB</span>
      </div>
    </div>
    {action_strip([
        ("All 31 Levels (Days 1-15)", "/cozy-repair/levels/?item=mini-arcade#device-database"),
        ("Lyra & Bram Story Lore", "/cozy-repair/story-characters-bram/#char-lyra"),
        ("LED & PCB Circuit Fix", "/cozy-repair/mini-games-fan-led-fix/#led-board"),
        ("Next Day: Water Purifier", "/cozy-repair/water-purifier/"),
    ])}
    {figure_block("/assets/cozy-repair/frames/frame-mini-arcade-steps.webp", "Three-panel Cozy Repair Day 10 Mini Arcade gameplay showing sponge scrubbing on the purple side cabinet, layered side panel removal, and the restored rainbow-trimmed tabletop arcade glowing", "Day 10 Afternoon Mini Arcade: Scrubbing the purple side shell, stripping cabinet panels, and the restored glowing cabinet.", loading="eager")}
  </div>

  <section class="crp-section" id="arcade-steps" aria-labelledby="ma-steps-heading">
    <h2 id="ma-steps-heading">Step-by-Step Mini Arcade Cabinet Restoration</h2>
    <div class="crp-step-grid">
      <div class="crp-step-card">
        <span class="crp-step-num">Step 1</span>
        <h3>Scrub &amp; Strip the Purple Side Panels</h3>
        <p>Clear surface dust across the tall purple cabinet walls first, then remove every perimeter screw so the left and right side boards, back cover, and top marquee separate cleanly onto the workbench.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 2</span>
        <h3>Detail-Clean the Joystick, Buttons &amp; Screen</h3>
        <p>Wipe tightly around the joystick collar, recessed arcade action buttons, and glass display bevel—small dirt specks tucked under the rainbow decal edge are the most common reason the clean bar stalls at 97%&ndash;99%.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 3</span>
        <h3>Restore the Burned-Out Internal PCB</h3>
        <p>Complete the internal wire/circuit board trace inside the cabinet core (connect perimeter terminal pairs first so middle tracks never trap each other). Update to mobile v{esc(DATA["version"])} if you want the newer Easy board pool.</p>
      </div>
      <div class="crp-step-card">
        <span class="crp-step-num">Step 4</span>
        <h3>Rebuild Cabinet &amp; Test Neon Marquee</h3>
        <p>Seat the repaired PCB and screen block inside the base frame first, lock the control deck and purple side walls in reverse order, tighten all outer screws, and confirm the bright rainbow lights power on for Lyra.</p>
      </div>
    </div>
  </section>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section class="crp-section" id="day10-lyra" aria-labelledby="ma-lyra-heading">
    <h2 id="ma-lyra-heading">Day 10 Full Shift &amp; Lyra&rsquo;s Return</h2>
    <p>Day 10 opens with returning creator <strong>Kiki</strong> dropping off her bright <strong>Red Espresso Maker</strong> in the morning, followed in the afternoon by <strong>Lyra</strong>—the sound-restoration neighbor from Day 2 who dropped the first clue about <a href="/cozy-repair/story-characters-bram/#bram-timeline">old Bram&rsquo;s workshop</a>. After completing Lyra&rsquo;s Mini Arcade, Day 11 moves directly into the <a href="/cozy-repair/water-purifier/">Water Purifier</a> and Electric Toothbrush.</p>
    {figure_block("/assets/cozy-repair/frames/frame-mini-arcade-lyra.webp", "Three-panel Cozy Repair Day 10 gameplay showing Kiki at the counter for the morning Espresso Maker, all purple Mini Arcade parts disassembled on the mat, and Lyra picking up her afternoon Mini Arcade", "Day 10 full shift: Kiki's morning drop-off (left), Mini Arcade full cabinet teardown (center), and Lyra's afternoon counter hand-in (right).")}
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>

  {render_faq_section(faqs)}
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide", faqs=faqs)


def build_about(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Heartopia.Life Editorial Team &middot; Updated {esc(DATA["updated"])}</p>
    <div class="crp-answer-box">
      <p>This Cozy Repair section on Heartopia.Life is an unofficial player reference for <strong>Cozy Repair&trade;</strong> (Android by FALCON GAMES, iOS by CONE LIMITED), alongside separate status notes on the Y8.com HTML5 listing credited to Anyigame. We are not affiliated with or endorsed by FALCON GAMES, CONE LIMITED, Anyigame, or Y8 Games.</p>
    </div>
  </div>
  <section class="crp-section">
    <h2>How We Verify Device Walkthroughs &amp; Store Facts</h2>
    <p>Every store metric, release date, file size, and patch note (including v1.0.196 on December 22, 2026) is checked directly against official Google Play, Apple App Store, and Y8 listings. Device steps, payouts, customer names, and old Bram&rsquo;s story dialogue are cross-checked against recorded in-game footage rather than recycled summaries.</p>
    <p>Notice a newer patch version, updated order payout, or missing late-game device? Reach out via our <a href="/cozy-repair/contact/">Cozy Repair Contact page</a>.</p>
  </section>
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide")


def build_contact(page: dict) -> str:
    bc_html, _ = breadcrumb_html_and_ld(page)
    email = DATA["contact_email"]
    main_html = f"""
<div class="crp-shell">
  {bc_html}
  <div class="crp-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="crp-byline">Heartopia.Life Editorial Team &middot; Updated {esc(DATA["updated"])}</p>
    <div class="crp-answer-box">
      <p>Send Cozy Repair patch updates, late-game order corrections, new seasonal event items, or broken link reports to <a href="mailto:{esc(email)}">{esc(email)}</a>.</p>
    </div>
  </div>
  <section class="crp-section">
    <h2>What Helps Us Update Faster</h2>
    <ul>
      <li><strong>Platform &amp; Patch Number:</strong> Note whether you are playing on Android, iOS (e.g., v{esc(DATA["version"])}), or the Y8.com browser version.</li>
      <li><strong>Day &amp; Device Name:</strong> Include the customer name, day number, and specific step where the order changed.</li>
      <li><strong>No Account or Support Requests:</strong> We are an unofficial fan guide and cannot refund in-app purchases or recover mobile save data; use Google Play or Apple Support for billing issues.</li>
    </ul>
  </section>
  {render_related(page["related"])}
</div>
"""
    return wrap_doc(page, main_html, body_cls_extra="crp-guide")


BUILDERS = {
    "": build_hub,
    "walkthrough": build_walkthrough,
    "levels": build_levels,
    "mini-games-fan-led-fix": build_fan_led_fix,
    "radio": build_radio,
    "bubble-machine": build_bubble_machine,
    "toaster": build_toaster,
    "teal-tv": build_teal_tv,
    "robot-cat": build_robot_cat,
    "mini-arcade": build_mini_arcade,
    "water-purifier": build_water_purifier,
    "christmas-event": build_christmas_event,
    "platforms-no-ads-ai": build_platforms_ads_ai,
    "story-characters-bram": build_story_characters,
    "about": build_about,
    "contact": build_contact,
}


def build_all(write_files: bool = True) -> dict[str, str]:
    outputs: dict[str, str] = {}
    for page in DATA["pages"]:
        slug = page["slug"]
        builder = BUILDERS.get(slug)
        if builder is None:
            raise ValueError(f"Unknown Cozy Repair slug: {slug}")
        html = builder(page).replace("\r\n", "\n")
        rel = f"cozy-repair/{slug}/index.html" if slug else "cozy-repair/index.html"
        outputs[rel] = html
        if write_files:
            dst = ROOT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(html.encode("utf-8"))
    return outputs


def run_self_test() -> None:
    assert len(DATA["pages"]) == 16, f"Expected 16 pages, got {len(DATA['pages'])}"
    assert len(DATA["devices"]) == 24, f"Expected 24 base devices, got {len(DATA['devices'])}"
    assert len(DATA["extended_devices"]) == 7, f"Expected 7 extended devices, got {len(DATA['extended_devices'])}"
    all_devs = DATA["devices"] + DATA["extended_devices"]
    slugs = [d["slug"] for d in all_devs]
    assert len(slugs) == len(set(slugs)), "Duplicate device slug"
    assert sum(1 for d in DATA["devices"] if d["stage"] == "early") == 8
    assert sum(1 for d in DATA["devices"] if d["stage"] == "mid") == 8
    assert sum(1 for d in DATA["devices"] if d["stage"] == "late") == 5
    assert sum(1 for d in DATA["devices"] if d["stage"] == "holiday") == 3
    assert len(DATA["characters"]) == 15
    assert len(DATA["hub_cards"]) == 9
    assert len(DATA["hub_extra_tiles"]) == 4
    outs = build_all(write_files=False)
    assert len(outs) == 16
    assert "No code box listed" in outs["cozy-repair/index.html"]
    assert "Copy Share Link" in outs["cozy-repair/walkthrough/index.html"]
    assert "Copy Share Link" in outs["cozy-repair/levels/index.html"]
    assert "Hector" in outs["cozy-repair/radio/index.html"]
    assert "CRT" in outs["cozy-repair/teal-tv/index.html"]
    assert "Mini Arcade" in outs["cozy-repair/mini-arcade/index.html"]
    assert "s.nitropay.com/ads-2368.js" not in outs["cozy-repair/about/index.html"]
    assert "s.nitropay.com/ads-2368.js" not in outs["cozy-repair/contact/index.html"]
    print("build_cozy_repair.py --self-test PASS")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return
    outputs = build_all(write_files=True)
    print(f"Built {len(outputs)} Cozy Repair pages.")


if __name__ == "__main__":
    main()
