"""Build the Run Man: Wash the Dish GAME_HUB section on Heartopia.Life (stdlib-only)."""
from __future__ import annotations

import copy
import hashlib
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
DATA_PATH = ROOT / "data/run-man-wash-the-dish-pages.json"
DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))

# Explicit allowlist extraction from reviewed regular reference page (00 §0.2 #7).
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
    """Read real pixel dimensions for WebP/PNG using stdlib only."""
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


def compute_stats(data: dict) -> dict:
    achs = data["achievements"]
    hidden = [a for a in achs if a["hidden"]]
    rare = [a for a in achs if a["steam_pct"] < 10.0]
    full_only = [a for a in achs if a.get("full_only")]
    early_demo = [a for a in achs if a.get("early_demo_note")]
    rarest = min(achs, key=lambda a: a["steam_pct"])
    ending_min = min(hidden, key=lambda a: a["steam_pct"])["steam_pct"] if hidden else 0.0
    ending_max = max(hidden, key=lambda a: a["steam_pct"])["steam_pct"] if hidden else 0.0

    st: dict = {
        "ach_total": len(achs),
        "regular_ach_total": len(achs) - len(hidden),
        "hidden_total": len(hidden),
        "rare_total": len(rare),
        "full_only_total": len(full_only),
        "early_demo_note_total": len(early_demo),
        "rarest_name": rarest["name"],
        "rarest_pct": f"{rarest['steam_pct']:.1f}",
        "ending_pct_min": f"{ending_min:.1f}",
        "ending_pct_max": f"{ending_max:.1f}",
        "tool_total": len(data["cleaning_tools"]),
        "skill_total": len(data["active_skills"]),
        "showcase_dish_total": len(data["showcase_dishes"]),
        "housing_total": len(data["housing_stages"]),
        "region_total": len(data["regional_prices"]),
        "lang_total": len(data["supported_languages"]),
        "full_cabinet_total": data["full_cabinet_total"],
        "demo_dishes_cap": data["demo_dishes_cap"],
        "demo_bills_cap": data["demo_bills_cap"],
        "talent_nodes_shown": data["talent_nodes_shown"],
        "steam_price_us_base": data["steam_price_us_base"],
        "steam_price_us_sale": data["steam_price_us_sale"],
        "intro_discount_pct": data["intro_discount_pct"],
        "intro_discount_ends": data["intro_discount_ends"],
        "price_faq_answer": (
            f"The base price is {data['steam_price_us_base']} USD (£2.39 / 2,89€ / ¥420 / ¥13.00), "
            f"discounted {data['intro_discount_pct']}% to {data['steam_price_us_sale']} USD during the launch sale ending {data['intro_discount_ends']}."
            if data["intro_discount_pct"] > 0
            else f"Run Man: Wash the Dish costs {data['steam_price_us_base']} USD (£2.39 / 2,89€ / ¥420 / ¥13.00) on Steam at standard full price. Its -25% launch sale ($2.24 USD) ended on {data['intro_discount_ends']}."
        ),
        "reviews_total": data["steam_reviews_total"],
        "reviews_pct": data["steam_reviews_positive_pct"],
        "guide_count": sum(1 for p in data["pages"] if p["slug"] and not p.get("plain")),
    }
    for a in achs:
        st[f"pct_{a['api_name']}"] = f"{a['steam_pct']:.1f}"
    return st


def fmt(text: str, st: dict) -> str:
    return str(text).format(**st)


def resolve_page(page: dict, st: dict) -> dict:
    out = dict(page)
    out["title"] = fmt(page["title"], st)
    out["h1"] = fmt(page["h1"], st)
    out["description"] = fmt(page["description"], st)
    return out


def route_for(slug: str) -> str:
    return f"/run-man-wash-the-dish/{slug}/" if slug else "/run-man-wash-the-dish/"


def clean_trailing_ws(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").splitlines()) + "\n"


def json_ld_tag(obj: dict) -> str:
    raw = json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{raw}</script>'


def render_nav(data: dict, st: dict, current_slug: str) -> str:
    links = []
    for item in data["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(fmt(item["label"], st))}</a>')
    return "".join(links)


def render_footer(data: dict, st: dict) -> str:
    updated = data["updated"]
    guide_links = "".join(
        f'<li><a href="{route_for(p["slug"])}">{esc(fmt(p["h1"], st))}</a></li>'
        for p in data["pages"]
        if p.get("footer")
    )
    pm = {p["slug"]: resolve_page(p, st) for p in data["pages"]}
    recent_links = "".join(
        f'<li><a href="{route_for(u["slug"])}">{esc(pm[u["slug"]]["h1"])}</a> <small>({esc(u["date"])})</small></li>'
        for u in data["latest_updates"][:3]
    )
    official_links = "".join(
        f'<li><a href="{esc(o["url"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in data["official_links"]
    )
    return (
        '<footer class="site-footer" data-reg="run-man-wash-the-dish">'
        '<div class="footer-inner">'
        '<div class="footer-grid">'
        '<div class="footer-brand">'
        "<strong>Run Man: Wash the Dish Guides</strong>"
        f"<p>Search all {st['ach_total']} Steam achievements and {st['hidden_total']} hidden endings, check all {st['tool_total']} tools and {st['skill_total']} skill slots from the Dec 22 update, and compare Demo vs Full on Windows and Linux.</p>"
        f"<p>Unofficial fan section published by Heartopia.Life. Not affiliated with {esc(data['developer'])} or Valve.</p>"
        "</div>"
        f'<div class="footer-col"><h2>Core Guides</h2><ul>{guide_links}</ul></div>'
        f'<div class="footer-col"><h2>Recently Updated</h2><ul>{recent_links}</ul></div>'
        f'<div class="footer-col"><h2>Official Links</h2><ul>{official_links}</ul></div>'
        "</div>"
        '<div class="footer-bottom">'
        f'<span class="footer-version">Updated {esc(updated)} · Released {esc(data["release_date"])} · Latest Patch {esc(data["latest_patch_date"])}</span>'
        '<nav class="footer-info" aria-label="Run Man: Wash the Dish section links">'
        '<a href="/run-man-wash-the-dish/about/">About</a>'
        '<a href="/run-man-wash-the-dish/contact/">Contact</a>'
        '<a href="/privacy/#run-man-wash-the-dish">Privacy</a>'
        '<a href="/#more-games">More games</a>'
        "</nav>"
        "</div>"
        "</div>"
        "</footer>"
    )


def render_related(data: dict, st: dict, slugs: list[str]) -> str:
    pm = {p["slug"]: resolve_page(p, st) for p in data["pages"]}
    cards = []
    for s in slugs:
        p = pm[s]
        cards.append(
            f'<a class="rm-related-card" href="{route_for(s)}">'
            f"<strong>{esc(p['h1'])}</strong>"
            f"<span>{esc(p['description'])}</span>"
            "</a>"
        )
    return (
        '<section class="rm-related" aria-labelledby="related-heading">'
        '<h2 id="related-heading">Related Run Man: Wash the Dish Guides</h2>'
        f'<div class="rm-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_faq_block(faqs: list[dict], st: dict, heading: str = "Frequently Asked Questions") -> str:
    blocks = []
    for item in faqs:
        q = fmt(item["q"], st)
        a = fmt(item["a"], st)
        link_html = ""
        if item.get("link_href") and item.get("link_label"):
            link_html = f'<div class="rm-faq-link"><a href="{esc(item["link_href"])}">{esc(fmt(item["link_label"], st))}</a></div>'
        blocks.append(
            f"<details><summary>{esc(q)}</summary>"
            f"<p>{esc(a)}</p>{link_html}</details>"
        )
    return f'<section id="faq" class="rm-faq"><h2>{esc(heading)}</h2>{"".join(blocks)}</section>'


def faq_schema(url: str, faqs: list[dict], st: dict) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "@id": f"{url}#faq",
        "url": url,
        "inLanguage": "en",
        "mainEntity": [
            {
                "@type": "Question",
                "name": fmt(item["q"], st),
                "acceptedAnswer": {"@type": "Answer", "text": fmt(item["a"], st)},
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
                "name": "Run Man: Wash the Dish",
                "item": f"{SITE}/run-man-wash-the-dish/",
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
    data: dict,
    st: dict,
    page: dict,
    main_html: str,
    *,
    schemas: list[dict],
    include_ads: bool,
    extra_css: list[str] | None = None,
    extra_js: list[str] | None = None,
) -> str:
    url = SITE + route_for(page["slug"])
    og_img = SITE + page["og_image"]
    theme_v = asset_ver("assets/run-man-wash-the-dish/theme.css")
    nav_js_v = asset_ver("assets/run-man-wash-the-dish/nav-toggle.js")

    css_links = [
        f'<link rel="stylesheet" href="/assets/run-man-wash-the-dish/theme.css?v={theme_v}">'
    ]
    for rel in extra_css or []:
        css_links.append(f'<link rel="stylesheet" href="/{rel}?v={asset_ver(rel)}">')

    js_tags = [
        f'<script defer src="/assets/run-man-wash-the-dish/nav-toggle.js?v={nav_js_v}"></script>'
    ]
    for rel in extra_js or []:
        js_tags.append(f'<script defer src="/{rel}?v={asset_ver(rel)}"></script>')

    head_scripts = REGULAR_HEAD_SCRIPTS if include_ads else UMAMI_GA_SCRIPTS
    body_ads = AD_UNITS if include_ads else ""
    body_cls = "rmwtd-theme rmwtd-hub" if page["slug"] == "" else "rmwtd-theme rmwtd-guide"
    schema_html = "\n".join(json_ld_tag(s) for s in schemas)

    badge_img = img_tag(
        "/assets/run-man-wash-the-dish/icons/first-dish.webp",
        "",
        loading="eager",
        cls="rm-brand-badge",
    )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(page['title'])}</title>
<meta name="description" content="{esc(page['description'])}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(page['title'])}">
<meta property="og:description" content="{esc(page['description'])}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(og_img)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
{chr(10).join(css_links)}
{head_scripts}
{schema_html}
</head>
<body class="{body_cls}" data-format="{esc(page['format'])}">
<a class="rm-skip-link" href="#main-content">Skip to main content</a>
<header class="rm-header">
  <div class="rm-header-inner">
    <a class="rm-brand" href="/run-man-wash-the-dish/">
      {badge_img}
      <span class="rm-brand-text">
        <span class="rm-brand-title">Run Man: Wash the Dish</span>
        <span class="rm-brand-sub">Dishwashing &amp; Endings Guide</span>
      </span>
    </a>
    <button id="rm-nav-toggle" class="rm-nav-toggle" type="button" aria-expanded="false" aria-controls="rm-primary-nav">Menu</button>
    <nav id="rm-primary-nav" class="rm-nav" aria-label="Run Man: Wash the Dish guides">
      {render_nav(data, st, page['slug'])}
    </nav>
  </div>
</header>
{main_html}
{render_footer(data, st)}
{chr(10).join(js_tags)}
{body_ads}
</body>
</html>"""
    return clean_trailing_ws(doc)


def build_hub(data: dict, st: dict, page: dict) -> str:
    url = SITE + route_for("")
    hero_img = img_tag(
        "/assets/run-man-wash-the-dish/frames/sink-rush-hud.webp",
        "Run Man: Wash the Dish dinner rush sink showing 1-4 cleaning tools, Q-R active skills, soaking basin, and patterned plates",
        loading="eager",
    )

    cards_html = []
    for c in data["hub_cards"]:
        cls = "rm-entry-card is-featured" if c.get("featured") else "rm-entry-card"
        ic = img_tag(c["icon"], "", loading="eager", cls="rm-entry-icon")
        cards_html.append(
            f'<a class="{cls}" href="{esc(c["href"])}">'
            f"{ic}"
            '<div class="rm-entry-body">'
            f'<span class="rm-entry-badge">{esc(c["badge"])}</span>'
            f'<strong>{esc(fmt(c["title"], st))}</strong>'
            f'<span>{esc(fmt(c["summary"], st))}</span>'
            "</div></a>"
        )

    hidden_rows = []
    for a in [x for x in data["achievements"] if x["hidden"]]:
        ic = img_tag(a["icon"], "", loading="lazy")
        hidden_rows.append(
            '<li class="rm-ending-row">'
            f"{ic}"
            '<div class="rm-ending-info">'
            f'<strong><a href="/run-man-wash-the-dish/achievements/#ach-{esc(a["slug"])}">{esc(a["name"])}</a></strong>'
            f'<span>{esc(a["desc"])}</span>'
            "</div>"
            f'<span class="rm-ending-pct">{a["steam_pct"]:.1f}%</span>'
            "</li>"
        )

    pm = {p["slug"]: resolve_page(p, st) for p in data["pages"]}
    updates_html = []
    for u in data["latest_updates"]:
        target = pm[u["slug"]]
        updates_html.append(
            '<article class="rm-update-card">'
            f'<span class="rm-update-date">{esc(u["date"])}</span>'
            f'<h3><a href="{route_for(u["slug"])}">{esc(target["h1"])}</a></h3>'
            f'<p>{esc(fmt(u["note"], st))}</p>'
            "</article>"
        )

    faq_html = render_faq_block(data["hub_faqs"], st)
    schemas = [
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": page["title"],
            "description": page["description"],
            "url": url,
            "inLanguage": "en",
        },
        faq_schema(url, data["hub_faqs"], st),
    ]

    on_sale = st["intro_discount_pct"] > 0
    hero_price_status = (
        f"<strong>{esc(data['steam_price_us_sale'])}</strong> (-{st['intro_discount_pct']}% until {esc(data['intro_discount_ends'])})"
        if on_sale
        else f"<strong>{esc(data['steam_price_us_base'])}</strong> (Standard Price)"
    )
    ach_updated = pm["achievements"]["updated"]

    main_html = f"""<main id="main-content" class="rm-hub-main">
  <section class="rm-hero">
    <div class="rm-hero-inner">
      <div>
        <div class="rm-hero-kicker">
          <span class="rm-hero-pill">Unofficial Fan Wiki</span>
          <span class="rm-hero-status">Steam PC &amp; Linux · {hero_price_status} · Patch {esc(data['latest_patch_date'])} · Updated {esc(page['updated'])}</span>
        </div>
        <h1>{esc(page['h1'])}</h1>
        <p class="rm-hero-lead">Track all {st['ach_total']} Steam achievements and {st['hidden_total']} hidden endings, master the {st['tool_total']} tools and {st['skill_total']} active skill slots refreshed in the Dec 22 patch, and compare the free demo against the {st['full_cabinet_total']}-plate full game.</p>
        <div class="rm-hero-cta">
          <a class="rm-btn-primary" href="/run-man-wash-the-dish/achievements/">All {st['ach_total']} Achievements</a>
          <a class="rm-btn-secondary" href="/run-man-wash-the-dish/tools-skills-guide/">Tools, Skills &amp; Tips</a>
        </div>
        <div class="rm-hero-facts">
          <div class="rm-fact-chip"><strong>{st['ach_total']}</strong><span>Steam achievements ({st['hidden_total']} endings)</span></div>
          <div class="rm-fact-chip"><strong>{st['full_cabinet_total']}</strong><span>Full-game plate types</span></div>
          <div class="rm-fact-chip"><strong>{st['tool_total']} / {st['skill_total']}</strong><span>Tools (1–4) &amp; Q–T skills</span></div>
          <div class="rm-fact-chip"><strong>{st['reviews_pct']}%</strong><span>Positive ({st['reviews_total']} Steam reviews)</span></div>
        </div>
      </div>
      <div class="rm-hero-media">
        {hero_img}
        <div class="rm-hero-media-bar">
          <span>Full Game AppID {data['steam_appid']} · Demo {data['demo_appid']}</span>
          <span>Released {esc(data['release_date'])} by {esc(data['developer'])}</span>
        </div>
      </div>
    </div>
  </section>

  <div class="rm-hub-wrap">
    <div class="rm-hub-section-head">
      <h2>Diner Order Board: Core Guides</h2>
      <p>{st['guide_count']} dedicated guides plus direct filters for hidden endings and Dec 22 patch combos.</p>
    </div>
    <section class="rm-order-board" data-hub-entries="run-man-wash-the-dish" aria-label="Core Run Man: Wash the Dish guides">
      {"".join(cards_html)}
    </section>

    <div class="rm-ad-slot"><div id="heartopia_in_content"></div></div>

    <div class="rm-split-board">
      <section class="rm-panel">
        <h2>{st['hidden_total']} Hidden Endings &amp; Global Steam Rates</h2>
        <p style="margin:0 0 12px;font-size:0.92rem;color:#3f5c64;">Every hidden achievement in Run Man: Wash the Dish corresponds to a story ending. Rates below reflect Steam global stats as of {esc(ach_updated)}.</p>
        <ul class="rm-ending-list">
          {"".join(hidden_rows)}
        </ul>
        <a class="rm-panel-link" href="/run-man-wash-the-dish/achievements/?type=hidden#achievements-table">Filter all {st['hidden_total']} hidden endings in the tracker &rarr;</a>
      </section>

      <section class="rm-panel">
        <h2>Dec 22 Patch Highlights</h2>
        <p style="margin:0 0 10px;font-size:0.92rem;color:#3f5c64;">Update <em>"{esc(data['latest_patch_title'])}"</em> overhauled sink automation and plate synergies:</p>
        <ul class="rm-patch-list">
          <li><strong>Left-hand auto-skills:</strong> While you scrub, your left hand automatically triggers skills and helps wash several plates at once.</li>
          <li><strong>Right-click plate spinning:</strong> Once spinning is unlocked, hold Right Mouse Button to spin plates under your scrubber.</li>
          <li><strong>Skill evolutions:</strong> Choose how skills branch — for example, <strong>Bubble Burst (Q)</strong> can clear the whole sink or fire three smaller extra blasts.</li>
          <li><strong>Plate pattern effects:</strong> Wipe both water drops to send a ripple across nearby stains; wash a <strong>Gold plate</strong> (2x regular plate pay for 5 seconds) before a <strong>Bomb plate</strong> to clear surrounding plates under double pay.</li>
        </ul>
        <a class="rm-panel-link" href="/run-man-wash-the-dish/tools-skills-guide/#dec22-patch-combos">Full tool, skill &amp; combo guide &rarr;</a>
      </section>
    </div>

    <div class="rm-ad-slot"><div id="heartopia_in_content_2"></div></div>

    <div class="rm-hub-section-head">
      <h2>Latest Guide Updates</h2>
      <p>Verified against Steam AppID {data['steam_appid']} and the {esc(data['latest_patch_date'])} patch.</p>
    </div>
    <div class="rm-updates-grid">
      {"".join(updates_html)}
    </div>

    <section class="rm-section">
      <h2>About Run Man: Wash the Dish</h2>
      <div class="rm-prose-col">
        <p><strong>Run Man: Wash the Dish</strong> (known in Chinese as <em>{esc(data['zh_name'])}</em>) is a hand-drawn first-person dishwashing incremental and life-simulation game created by solo developer <strong>{esc(data['developer'])}</strong>. Starting in a tent with a sponge, a 90-cent debt slip, and a relentless restaurant dinner rush, you scrub grease off patterned plates to earn cents (¢), invest in {st['tool_total']} cleaning tools, {st['skill_total']} active skill slots, and a radial Talents tree, post daily drafts on the in-game social feed <strong>Y</strong> for run buffs, and save toward a used car, a private apartment, or a ticket home.</p>
        <p>You can try the first {st['demo_dishes_cap']} dish types and {st['demo_bills_cap']} bills on the <a href="{esc(data['demo_url'])}" rel="noopener noreferrer" target="_blank">official Steam Demo page</a> or purchase the full {st['full_cabinet_total']}-plate release on the <a href="{esc(data['steam_url'])}" rel="noopener noreferrer" target="_blank">official Steam Store page</a>.</p>
      </div>
    </section>

    <div class="rm-ad-slot"><div id="heartopia_in_content_3"></div></div>

    {faq_html}
  </div>
</main>"""
    return render_shell(
        data,
        st,
        page,
        main_html,
        schemas=schemas,
        include_ads=True,
        extra_css=["assets/run-man-wash-the-dish/hub.css"],
    )


def build_achievements(data: dict, st: dict, page: dict) -> str:
    url = SITE + route_for("achievements")
    cat_labels = {
        "dishwashing": "Dishwashing",
        "progression": "Progression",
        "collection": "Collection",
        "ending": "Hidden Ending",
    }
    rows_html = []
    for a in data["achievements"]:
        ic = img_tag(a["icon"], "", loading="lazy", cls="rm-ach-icon")
        cat_cls = f"rm-tag rm-tag-{a['category']}"
        pct_cls = "rm-pct rm-pct-rare" if a["steam_pct"] < 10.0 else "rm-pct"
        extra_badge = ""
        if a.get("early_demo_note"):
            extra_badge = '<br><span class="rm-tag rm-tag-demo-lock">Full game · Oct 4 demo note</span>'
        elif a.get("full_only"):
            extra_badge = '<br><span class="rm-tag rm-tag-demo-lock">Full game only</span>'
        hidden_note = " · Hidden" if a["hidden"] else ""
        rows_html.append(
            f'<tr id="ach-{esc(a["slug"])}" data-slug="{esc(a["slug"])}" data-api="{esc(a["api_name"])}" '
            f'data-name="{esc(a["name"])}" data-category="{esc(a["category"])}" '
            f'data-hidden="{"true" if a["hidden"] else "false"}" '
            f'data-full-only="{"true" if a.get("full_only") else "false"}" '
            f'data-early-demo-note="{"true" if a.get("early_demo_note") else "false"}" '
            f'data-pct="{a["steam_pct"]:.1f}">'
            f'<td><div class="rm-ach-cell">{ic}<div>'
            f'<span class="rm-ach-name">{esc(a["name"])}</span>'
            f'<span class="rm-ach-desc">{esc(a["desc"])}{hidden_note}</span>'
            f"</div></div></td>"
            f'<td><span class="{cat_cls}">{esc(cat_labels[a["category"]])}</span>{extra_badge}</td>'
            f'<td class="{pct_cls}">{a["steam_pct"]:.1f}%</td>'
            f'<td>{a["max_progress"]}</td>'
            f'<td>{esc(fmt(a["how_to"], st))}</td>'
            "</tr>"
        )

    ach_faqs = [
        {
            "q": "How many achievements are in Run Man: Wash the Dish?",
            "a": "There are {ach_total} Steam achievements in total: {regular_ach_total} visible progression, dishwashing, and collection milestones plus {hidden_total} hidden ending achievements.",
        },
        {
            "q": "Which achievements require the full game instead of the free demo?",
            "a": "{full_only_total} milestones belong to the full game only, including 20-plate and {full_cabinet_total}-plate collections, Move into a private apartment, and all {hidden_total} hidden endings. Within those {full_only_total} full-game exclusives, {early_demo_note_total} achievements — Own 4 types of cleaning tools ({pct_ALL_TOOL_TYPES}%) and Reach chapter two ({pct_SECOND_RUN}%) — were mistakenly left visible in early demo builds before SunDay confirmed on Oct 4, 2026 that both belong to the full release and removed them from the demo.",
        },
        {
            "q": "What are the rarest achievements in Run Man: Wash the Dish?",
            "a": "As of 2026-12-24, two hidden endings tie as the rarest achievements at {rarest_pct}% global completion: One Stop From Home ({pct_NIGHT_PLATFORM}%) and What I Didn't Send ({pct_STARVED}%), followed by Tomorrow on credit at {pct_CLEAR_STAY}%.",
        },
        {
            "q": "How many plates do I need for the collection achievements?",
            "a": "There are three cabinet tiers: Unlock 10 dish types ({pct_DISH_TYPES_10}%), Unlock 20 dish types ({pct_ALL_DISHES}%), and Unlock all {full_cabinet_total} plate types ({pct_FULL_CABINET}%), plus Reach mastery level 3 with any dish type ({pct_MASTERY_3}%).",
        },
    ]

    sink_img = img_tag(
        "/assets/run-man-wash-the-dish/frames/sink-rush-hud.webp",
        "Run Man: Wash the Dish dinner rush sink with all 4 tools on slots 1-4 and active skills on Q-R",
        loading="lazy",
    )

    schemas = [
        breadcrumb_schema(page),
        faq_schema(url, ach_faqs, st),
    ]

    main_html = f"""<main id="main-content" class="rm-main">
  <nav class="rm-breadcrumb" aria-label="Breadcrumb">
    <a href="/run-man-wash-the-dish/">Run Man: Wash the Dish</a>
    <span aria-hidden="true">/</span>
    <span aria-current="page">Achievements ({st['ach_total']})</span>
  </nav>

  <div class="rm-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="rm-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="rm-meta-date">Updated {esc(page['updated'])}</span>
      <span>·</span>
      <span>Patch {esc(data['latest_patch_date'])}</span>
      <span class="rm-badge-unofficial">Unofficial Guide</span>
    </p>
  </div>

  <div class="rm-answer">
    <p class="rm-answer-kicker">Quick Answer</p>
    <p><strong>Run Man: Wash the Dish</strong> includes <strong>{st['ach_total']} Steam achievements</strong> ({st['regular_ach_total']} standard milestones + <strong>{st['hidden_total']} hidden endings</strong>; {st['rare_total']} achievements sit below 10% global unlock). <strong>{st['full_only_total']} milestones</strong> require the full release — including {st['early_demo_note_total']} early-demo achievements (<strong>Own 4 types of cleaning tools</strong> and <strong>Reach chapter two</strong>) that SunDay confirmed on Oct 4, 2026 as full-game exclusives.</p>
  </div>

  <nav class="rm-toc" aria-label="On this page">
    <span class="rm-toc-label">Jump to:</span>
    <a href="#achievements-table">All {st['ach_total']} Achievements</a>
    <a href="#demo-exclusive-scope">Full-Game Scope ({st['full_only_total']})</a>
    <a href="#rare-milestones">Rare &amp; Ending Breakdown</a>
    <a href="#faq">FAQ</a>
  </nav>

  <section id="achievements-table" class="rm-section">
    <h2>Searchable {st['ach_total']}-Achievement Database</h2>
    <div class="rm-filter-bar" role="region" aria-label="Filter achievements">
      <div class="rm-filter-field">
        <label for="rm-ach-search">Search name, description, or tip</label>
        <input id="rm-ach-search" type="search" placeholder="e.g. Back Home, 42, overtime, helper">
      </div>
      <div class="rm-filter-field">
        <label for="rm-ach-category">Category</label>
        <select id="rm-ach-category">
          <option value="all">All categories</option>
          <option value="dishwashing">Dishwashing</option>
          <option value="progression">Progression</option>
          <option value="collection">Collection</option>
          <option value="ending">Hidden Endings ({st['hidden_total']})</option>
        </select>
      </div>
      <div class="rm-filter-field">
        <label for="rm-ach-type">Highlight Filter</label>
        <select id="rm-ach-type">
          <option value="all">All achievements</option>
          <option value="hidden">Hidden endings only ({st['hidden_total']})</option>
          <option value="rare">Rare under 10% ({st['rare_total']})</option>
          <option value="full-only">Full-game exclusive ({st['full_only_total']})</option>
          <option value="early-demo-note">Early demo mismatch note ({st['early_demo_note_total']})</option>
        </select>
      </div>
      <div class="rm-filter-field">
        <label for="rm-ach-sort">Sort by</label>
        <select id="rm-ach-sort">
          <option value="pct-desc">Most common first</option>
          <option value="pct-asc">Rarest first</option>
          <option value="name">Name (A–Z)</option>
        </select>
      </div>
      <button id="rm-ach-reset" class="rm-filter-reset" type="button">Reset</button>
    </div>

    <p id="rm-ach-count" class="rm-filter-status" aria-live="polite">Showing {st['ach_total']} of {st['ach_total']} Steam achievements ({st['hidden_total']} hidden endings)</p>

    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Achievement &amp; Official Description</th>
            <th>Category</th>
            <th>Global %</th>
            <th>Goal</th>
            <th>How to Unlock &amp; Notes</th>
          </tr>
        </thead>
        <tbody id="rm-ach-tbody">
          {"".join(rows_html)}
        </tbody>
      </table>
    </div>
    <p style="font-size:0.86rem;color:#3f5c64;margin:8px 0 0;">Data: Steam Community global achievement schema for AppID {data['steam_appid']} (checked {esc(page['updated'])}). Binary milestones without a numeric Steam progress bar display Goal 1.</p>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content"></div></div>

  <section id="demo-exclusive-scope" class="rm-section">
    <h2>Full-Game Exclusive Achievements ({st['full_only_total']}) &amp; Early Demo Clarification</h2>
    <div class="rm-prose-col">
      <div class="rm-callout">
        <strong>Two distinct boundaries to know before grinding the demo:</strong> First, <strong>{st['full_only_total']} milestones</strong> belong strictly to the full game because the free demo caps collection at {st['demo_dishes_cap']} dish types and {st['demo_bills_cap']} bills (excluding the 20-dish and {st['full_cabinet_total']}-dish cabinets, Private Apartment, Chapter Two, and all {st['hidden_total']} hidden endings). Second, in the Oct 4, 2026 demo launch build, <strong><a href="#ach-all-tool-types">Own 4 types of cleaning tools</a></strong> ({st['pct_ALL_TOOL_TYPES']}%) and <strong><a href="#ach-second-run">Reach chapter two</a></strong> ({st['pct_SECOND_RUN']}%, previously shown as <em>"Reach the second story run"</em>) appeared in the demo achievement list by mistake; developer {esc(data['developer'])} confirmed in Steam Discussions that both require the full game and announced removing them from the demo.
      </div>
      <ul>
        <li><strong>Own 4 types of cleaning tools ({st['pct_ALL_TOOL_TYPES']}%):</strong> Although the Steam demo store copy mentions buying "four additional tools," {esc(data['developer'])} confirmed on Oct 4, 2026 that the 4-tool achievement only unlocks in the full release (Sponge, Cloth, Brush, and Scrubbing Ball).</li>
        <li><strong>Reach chapter two ({st['pct_SECOND_RUN']}%):</strong> The demo transitions into endless mode after {st['demo_bills_cap']} bills instead of starting Chapter Two.</li>
        <li><strong>Full-game collection &amp; story milestones:</strong> <a href="#ach-all-dishes">Unlock 20 dish types</a> ({st['pct_ALL_DISHES']}%), <a href="#ach-full-cabinet">Unlock all {st['full_cabinet_total']} plate types</a> ({st['pct_FULL_CABINET']}%), <a href="#ach-private-room">Move into a private apartment</a> ({st['pct_PRIVATE_ROOM']}%), and all {st['hidden_total']} hidden endings require the full release.</li>
      </ul>
    </div>
    <figure class="rm-figure">
      {sink_img}
      <figcaption>Full-game HUD showing all four cleaning tools unlocked on hotkeys 1–4 alongside active skills Q–R.</figcaption>
    </figure>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_2"></div></div>

  <section id="rare-milestones" class="rm-section">
    <h2>Rare Achievements &amp; {st['hidden_total']} Hidden Endings Breakdown</h2>
    <div class="rm-prose-col">
      <p>Every achievement below 10% completion falls into two buckets: late-run stamina/collection milestones (<strong>Work overtime for the first time</strong> at {st['pct_FIRST_OVERTIME']}% and <strong>Unlock all {st['full_cabinet_total']} plate types</strong> at {st['pct_FULL_CABINET']}%) and the <strong>{st['hidden_total']} hidden story endings</strong> ({st['ending_pct_min']}%–{st['ending_pct_max']}%).</p>
      <p>For the fastest route through cumulative and single-shift milestones (<strong>Wash 50 plates in one shift</strong> and <strong>Wash 1000 plates in total</strong>), combine both Helpers with the Dec 22 left-hand auto-skill update covered in our <a href="/run-man-wash-the-dish/tools-skills-guide/">Tools, Skills &amp; Survival Guide</a>. For housing milestones like <strong>Move into a private apartment</strong> ({st['pct_PRIVATE_ROOM']}%) and the {st['full_cabinet_total']}-dish cabinet, read the <a href="/run-man-wash-the-dish/dishes-endings-guide/">Dishes, Housing &amp; Endings Guide</a>.</p>
      <p>Track official patch notes on the <a href="{esc(data['patch_news_url'])}" rel="noopener noreferrer" target="_blank">Steam News feed</a> whenever SunDay adjusts ending balance or achievement triggers.</p>
    </div>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_3"></div></div>

  {render_faq_block(ach_faqs, st)}
  {render_related(data, st, page['related'])}
</main>"""

    return render_shell(
        data,
        st,
        page,
        main_html,
        schemas=schemas,
        include_ads=True,
        extra_js=["assets/run-man-wash-the-dish/achievements-filter.js"],
    )


def build_tools_skills(data: dict, st: dict, page: dict) -> str:
    url = SITE + route_for("tools-skills-guide")
    tools_rows = "".join(
        f"<tr><td><strong>Key {esc(t['key'])}</strong></td><td><strong>{esc(t['name'])}</strong></td>"
        f"<td>{esc(t['availability'])}</td><td>{esc(t['best_for'])}</td><td>{esc(fmt(t['notes'], st))}</td></tr>"
        for t in data["cleaning_tools"]
    )
    skills_rows = "".join(
        f"<tr><td><strong>Key {esc(s['key'])}</strong></td><td><strong>{esc(s['name'])}</strong></td>"
        f"<td>{esc(s['verified_detail'])}</td><td>{esc(s['use_case'])}</td></tr>"
        for s in data["active_skills"]
    )

    img_shop = img_tag(
        "/assets/run-man-wash-the-dish/frames/shop-skills-tools.webp",
        "Shop menu displaying 4 Cleaning tools, 3 Sink facilities, 5 Active skills (Q-T) with Sponge Slingshot Rank 3/3 details, 2 Helpers, and 3 Home upgrades",
        loading="eager",
    )
    img_talents = img_tag(
        "/assets/run-man-wash-the-dish/frames/talents-tree.webp",
        "27-node radial Talents tree with Sponge stats panel showing Cleaning reach, Cleaning power, and Shift duration",
        loading="lazy",
    )
    img_y_buff = img_tag(
        "/assets/run-man-wash-the-dish/frames/demo-social-buffs.webp",
        "Y social post draft selector showing run buffs: Critical hit chance +3%, Countdown speed -2.5%, and Shift length +10%",
        loading="lazy",
    )
    img_water_link = img_tag(
        "/assets/run-man-wash-the-dish/frames/demo-water-link.webp",
        "Upgrades tree tooltip for Water Link (650c) and Rotary cleaning brush Solids and Liquids power readout",
        loading="lazy",
    )

    faqs = [
        {
            "q": "How do you trigger chain reactions in Run Man: Wash the Dish?",
            "a": "Combine passive chain talents such as Water Link (scrub two dishes within 260 distance inside 1 second to transfer 20% cleaning across a 3-second link) with the Dec 22 plate pattern mechanics: wipe both water drops for a stain-clearing ripple, and wash a Gold plate before a Bomb plate to trigger multi-plate blasts during 5 seconds of doubled pay.",
        },
        {
            "q": "Should I post on Y every day even when no story cutscene forces it?",
            "a": "Yes. Checking the Y social feed every day and picking a draft whenever the Post button is available grants stackable run modifiers such as +3% critical hit chance, -2.5% countdown speed, or +10% shift length.",
        },
        {
            "q": "Why are Days 1 to 5 so tight on cash, and can I lower the difficulty?",
            "a": "The opening five days intentionally squeeze bill deadlines against early upgrades, so prioritize affordable Sponge reach/power upgrades while keeping enough cents for the 90¢ due-day slip. Steam also lists Adjustable Difficulty after SunDay added a reduced-difficulty option for players stuck in the first five days.",
        },
        {
            "q": "How does Sponge Slingshot (E) work at max rank?",
            "a": "Hold Right Mouse Button, pull back away from the target plate, and release to launch the sponge across the sink. At Rank 3 / 3 (maxed), Sponge Slingshot bounces across up to 5 different dishes on a 0.8-second cooldown.",
        },
    ]

    schemas = [
        breadcrumb_schema(page),
        faq_schema(url, faqs, st),
    ]

    main_html = f"""<main id="main-content" class="rm-main">
  <nav class="rm-breadcrumb" aria-label="Breadcrumb">
    <a href="/run-man-wash-the-dish/">Run Man: Wash the Dish</a>
    <span aria-hidden="true">/</span>
    <span aria-current="page">Tools, Skills &amp; Survival</span>
  </nav>

  <div class="rm-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="rm-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="rm-meta-date">Updated {esc(page['updated'])}</span>
      <span>·</span>
      <span>Patch {esc(data['latest_patch_date'])}</span>
      <span class="rm-badge-unofficial">Unofficial Guide</span>
    </p>
  </div>

  <div class="rm-answer">
    <p class="rm-answer-kicker">First 30 Minutes: 5-Step Survival Order</p>
    <ol>
      <li><strong>Hold 90¢ bill cash</strong> before spending on early upgrades.</li>
      <li><strong>Post on Y daily</strong> for free shift-length, timer, and crit buffs.</li>
      <li><strong>Buy 30¢–180¢ Talents</strong> for Sponge reach and power first.</li>
      <li><strong>Match tools:</strong> Cloth (2) for rice, Brush (3)/Scrubbing Ball (4) for heavy spots.</li>
      <li><strong>Chain skills &amp; hire <a href="/run-man-wash-the-dish/achievements/#ach-both-helpers">Helpers</a></strong> with Water Link, Bubble Burst (Q), and Slingshot (E).</li>
    </ol>
  </div>

  <nav class="rm-toc" aria-label="On this page">
    <span class="rm-toc-label">Jump to:</span>
    <a href="#cleaning-tools">All {st['tool_total']} Cleaning Tools</a>
    <a href="#active-skills">All {st['skill_total']} Active Skill Slots</a>
    <a href="#dec22-patch-combos">Dec 22 Patch Combos</a>
    <a href="#talents-and-y">Talents Tree &amp; Daily Y Buffs</a>
    <a href="#faq">FAQ</a>
  </nav>

  <section id="cleaning-tools" class="rm-section">
    <h2>All {st['tool_total']} Cleaning Tools (Hotkeys 1–4)</h2>
    <div class="rm-prose-col">
      <p>Tools sit in the top-left panel of the Shop and map directly to number keys <strong>1–4</strong> during shifts. Note that cleaning power splits between <strong>Solids</strong> (stuck-on food and rice grains) and <strong>Liquids</strong> (grease and sauces) on your stats sidebar, and the top-right <strong>? Stain guide</strong> button lets you inspect stain matchups mid-shift.</p>
    </div>
    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Hotkey</th>
            <th>Tool</th>
            <th>Availability</th>
            <th>Best For</th>
            <th>Upgrade &amp; Achievement Notes</th>
          </tr>
        </thead>
        <tbody>
          {tools_rows}
        </tbody>
      </table>
    </div>
    <figure class="rm-figure">
      {img_shop}
      <figcaption>Full Shop layout: 4 Cleaning tools, 3 Sink facilities, 5 Active skill slots (Q–T) showing maxed Sponge Slingshot, 2 Helpers, and 3 Home upgrades.</figcaption>
    </figure>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content"></div></div>

  <section id="active-skills" class="rm-section">
    <h2>All {st['skill_total']} Active Skill Slots (Hotkeys Q–T) &amp; Helpers</h2>
    <div class="rm-prose-col">
      <p>Active skills unlock through the radial Talents tree (nodes marked <strong>Shop</strong>) and upgrade inside the middle Shop row. Published patch notes and tooltips explicitly name <strong>Bubble Burst (Q)</strong>, <strong>Sponge Slingshot (E)</strong>, and <strong>Plate Spinning (R)</strong>; slots <strong>W</strong> and <strong>T</strong> are documented below by their verified Shop icons and slots until official English tooltips are published.</p>
    </div>
    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Hotkey</th>
            <th>Skill / Slot</th>
            <th>Verified Mechanics &amp; Stats</th>
            <th>When to Use</th>
          </tr>
        </thead>
        <tbody>
          {skills_rows}
        </tbody>
      </table>
    </div>
    <div class="rm-card-grid">
      <div class="rm-mini-card">
        <h3>Sink Facilities (3 Slots)</h3>
        <p>The Shop top-right block upgrades your faucet, soaking basin (left side of the sink), and dish rack capacity. Expanding sink capacity lets more plates stack at once for multi-hit skills, though very large sinks require wider mouse sweeps — lean on Sponge Slingshot and Bubble Burst once expanded.</p>
      </div>
      <div class="rm-mini-card">
        <h3>Delivery &amp; Pickup Helpers (2 Slots)</h3>
        <p>Located bottom-left in the Shop. Hiring both speeds plate turnover so your sink never sits empty during rush streaks and unlocks <a href="/run-man-wash-the-dish/achievements/#ach-both-helpers">Hire both the delivery and pickup helpers</a> ({st['pct_BOTH_HELPERS']}% global rate).</p>
      </div>
    </div>
  </section>

  <section id="dec22-patch-combos" class="rm-section">
    <h2>Dec 22 Patch: Left-Hand Auto-Skills &amp; Plate Pattern Combos</h2>
    <div class="rm-prose-col">
      <p>The December 22, 2026 patch (<em>"{esc(data['latest_patch_title'])}"</em>) changed late-shift pacing significantly. Prioritize these four verified interactions from the official <a href="{esc(data['patch_news_url'])}" rel="noopener noreferrer" target="_blank">Steam patch notes</a>:</p>
      <ul>
        <li><strong>Left-hand auto-trigger:</strong> Keep scrubbing continuously with your primary tool; your left hand now fires unlocked skills automatically and helps wash several plates simultaneously when the sink fills up.</li>
        <li><strong>Gold plate &rarr; Bomb plate order:</strong> Always scrub a <strong>Gold plate first</strong> (doubles pay for regular plates for <strong>5 seconds</strong>), then immediately trigger a <strong>Bomb plate</strong> so its blast finishes surrounding regular plates inside the 2x payout window.</li>
        <li><strong>Double water-drop ripple:</strong> When a plate displays two water drops, wipe across <em>both</em> drops to send a ripple that strips nearby stains.</li>
        <li><strong>Bubble Burst evolution &amp; right-click spinning:</strong> Pick the <strong>whole-sink Bubble Burst</strong> branch if you expand sink capacity aggressively, or the <strong>three extra smaller blasts</strong> branch for concentrated high-durability clusters. Once spinning is unlocked, hold Right Mouse Button to spin plates fast.</li>
      </ul>
    </div>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_2"></div></div>

  <section id="talents-and-y" class="rm-section">
    <h2>Radial Talents Tree &amp; Daily "Y" Social Buffs</h2>
    <div class="rm-prose-col">
      <p>Between shifts, progression runs on two parallel tracks: the <strong>{st['talent_nodes_shown']}-node radial Talents board</strong> (passive stats plus Shop unlocks) and your daily <strong>Y</strong> social feed posts.</p>
      <ul>
        <li><strong>Core Talent stats:</strong> Track <strong>Cleaning reach</strong>, <strong>Cleaning power</strong> (Solids vs Liquids), and <strong>Shift duration</strong> on the right sidebar. Early nodes start at 30¢–180¢ and scale up to 90K¢–180K¢ late-game branches.</li>
        <li><strong>Water Link synergy (650¢):</strong> Scrubbing two dishes within <strong>260 distance</strong> inside <strong>1 second</strong> links them for <strong>3 seconds</strong>, transferring <strong>20%</strong> of cleaning and removing up to <strong>10%</strong> of each dish's initial total dirt durability.</li>
        <li><strong>Never skip optional Y posts:</strong> The game forces a post on story beats, but checking the home screen/tablet every day lets you draft extra posts that grant direct run bonuses such as <strong>Shift length +10%</strong>, <strong>Countdown speed -2.5%</strong>, or <strong>Critical hit chance +3%</strong>.</li>
      </ul>
    </div>
    <figure class="rm-figure">
      {img_talents}
      <figcaption>Radial Talents board with Shop-unlocking nodes and the right-side Sponge stats summary.</figcaption>
    </figure>
    <figure class="rm-figure">
      {img_y_buff}
      <figcaption>Y social draft screen displaying direct run modifiers attached to each post choice.</figcaption>
    </figure>
    <figure class="rm-figure">
      {img_water_link}
      <figcaption>Water Link passive tooltip (650¢) and Rotary cleaning brush Solids/Liquids readout.</figcaption>
    </figure>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_3"></div></div>

  {render_faq_block(faqs, st)}
  {render_related(data, st, page['related'])}
</main>"""

    return render_shell(data, st, page, main_html, schemas=schemas, include_ads=True)


def build_dishes_endings(data: dict, st: dict, page: dict) -> str:
    url = SITE + route_for("dishes-endings-guide")

    dish_chips = "".join(
        f'<div class="rm-dish-chip"><strong>{d["id"]}. {esc(d["name"])}</strong><span>{esc(d["style"])}</span></div>'
        for d in data["showcase_dishes"]
    )

    housing_rows = "".join(
        f"<tr><td><strong>{esc(h['stage'])}</strong></td><td>{esc(h['unlock'])}</td><td>{esc(fmt(h['details'], st))}</td></tr>"
        for h in data["housing_stages"]
    )

    ending_rows = []
    for a in [x for x in data["achievements"] if x["hidden"]]:
        ic = img_tag(a["icon"], "", loading="lazy", cls="rm-ach-icon")
        ending_rows.append(
            f'<tr><td><div class="rm-ach-cell">{ic}<div>'
            f'<span class="rm-ach-name"><a href="/run-man-wash-the-dish/achievements/#ach-{esc(a["slug"])}">{esc(a["name"])}</a></span>'
            f'<span class="rm-ach-desc">{esc(a["desc"])}</span>'
            f"</div></div></td>"
            f'<td><code>{esc(a["api_name"])}</code></td>'
            f'<td class="rm-pct rm-pct-rare">{a["steam_pct"]:.1f}%</td>'
            f'<td>{esc(fmt(a["how_to"], st))}</td></tr>'
        )

    img_cabinet = img_tag(
        "/assets/run-man-wash-the-dish/frames/demo-dishes-cabinet.webp",
        "Official 20-dish showcase cabinet featuring White Porcelain Plate, Plain Celadon, Twin Dragons and Pearl, and Moon Rabbit Teacup",
        loading="eager",
    )
    img_tent = img_tag(
        "/assets/run-man-wash-the-dish/frames/tent-social-y.webp",
        "Starting tent shelter with cracked phone, 90c bill slip, dish bag, and three Y social draft choices",
        loading="lazy",
    )
    img_apt = img_tag(
        "/assets/run-man-wash-the-dish/frames/private-apartment-day38.webp",
        "Private apartment interior on Day 38 with turquoise kitchen cabinets, desk ledger, bed, and doorway to work",
        loading="lazy",
    )

    faqs = [
        {
            "q": "How many total dish types can you collect in Run Man: Wash the Dish?",
            "a": "The full game contains {full_cabinet_total} unlockable plate types tracked by the Unlock all {full_cabinet_total} plate types (FULL_CABINET) achievement ({pct_FULL_CABINET}%). The free demo caps collection at {demo_dishes_cap} dish types.",
        },
        {
            "q": "What are all {hidden_total} endings in Run Man: Wash the Dish?",
            "a": "Steam's official achievement schema confirms {hidden_total} hidden endings: Back Home ({pct_HOME}%), Behind Bars ({pct_PRISON}%), Street Lecturer ({pct_CLEAR_STAY}%), One Stop From Home ({pct_NIGHT_PLATFORM}%), and What I Didn't Send ({pct_STARVED}%).",
        },
        {
            "q": "How do you move out of the tent into a private apartment?",
            "a": "Open the Shop's bottom-right Home & journey section to buy housing tiers in sequence — moving from the starting tent to a used car, then to the Private Apartment (which unlocks Move into a private apartment at {pct_PRIVATE_ROOM}%), and finally an own house tier.",
        },
        {
            "q": "Does the full game include Endless Mode like the demo?",
            "a": "Yes. Clearing the bill progression unlocks ongoing dishwashing and cabinet completion so you can reach 1,000 total plates, Mastery Level 3, and all {full_cabinet_total} plate designs.",
        },
    ]

    schemas = [
        breadcrumb_schema(page),
        faq_schema(url, faqs, st),
    ]

    main_html = f"""<main id="main-content" class="rm-main">
  <nav class="rm-breadcrumb" aria-label="Breadcrumb">
    <a href="/run-man-wash-the-dish/">Run Man: Wash the Dish</a>
    <span aria-hidden="true">/</span>
    <span aria-current="page">Dishes, Housing &amp; Endings</span>
  </nav>

  <div class="rm-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="rm-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="rm-meta-date">Updated {esc(page['updated'])}</span>
      <span>·</span>
      <span>Patch {esc(data['latest_patch_date'])}</span>
      <span class="rm-badge-unofficial">Unofficial Guide</span>
    </p>
  </div>

  <div class="rm-answer">
    <p class="rm-answer-kicker">Collection &amp; Story Overview</p>
    <p>The full version of <strong>Run Man: Wash the Dish</strong> tracks <strong>{st['full_cabinet_total']} unlockable plate types</strong> (three cabinet achievements at 10, 20, and {st['full_cabinet_total']} plates), <strong>{st['housing_total']} living tiers</strong> from tent to private apartment and house, and <strong>{st['hidden_total']} Steam-confirmed hidden endings</strong> shaped by your debt payments, survival, and narrative/Y-draft choices.</p>
  </div>

  <div class="rm-table-wrap">
    <table class="rm-table">
      <thead>
        <tr>
          <th>Progression System</th>
          <th>Full Game Scope</th>
          <th>Free Demo Scope</th>
          <th>Key Achievement</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Dish Cabinet</strong></td>
          <td><strong>{st['full_cabinet_total']} plate types</strong> ({st['showcase_dish_total']} showcase names below)</td>
          <td>{st['demo_dishes_cap']} dish types</td>
          <td><a href="/run-man-wash-the-dish/achievements/#ach-full-cabinet">Unlock all {st['full_cabinet_total']} plate types</a> ({st['pct_FULL_CABINET']}%)</td>
        </tr>
        <tr>
          <td><strong>Housing &amp; Journey</strong></td>
          <td>{st['housing_total']} tiers: Tent &rarr; Car &rarr; Private Apartment &rarr; Own House</td>
          <td>Tent / menu progression</td>
          <td><a href="/run-man-wash-the-dish/achievements/#ach-private-room">Move into a private apartment</a> ({st['pct_PRIVATE_ROOM']}%)</td>
        </tr>
        <tr>
          <td><strong>Story Endings</strong></td>
          <td><strong>{st['hidden_total']} hidden endings</strong> ({st['ending_pct_min']}%–{st['ending_pct_max']}% global rates)</td>
          <td>{st['demo_bills_cap']} bills &rarr; Endless Mode</td>
          <td><a href="/run-man-wash-the-dish/achievements/?type=hidden#achievements-table">All {st['hidden_total']} hidden ending achievements</a></td>
        </tr>
      </tbody>
    </table>
  </div>

  <nav class="rm-toc" aria-label="On this page">
    <span class="rm-toc-label">Jump to:</span>
    <a href="#dish-cabinet">{st['showcase_dish_total']} Named Showcase Dishes</a>
    <a href="#housing-path">Housing Upgrade Path</a>
    <a href="#five-endings">All {st['hidden_total']} Hidden Endings</a>
    <a href="#faq">FAQ</a>
  </nav>

  <section id="dish-cabinet" class="rm-section">
    <h2>Dish Collection Milestones &amp; {st['showcase_dish_total']} Named Showcase Designs</h2>
    <div class="rm-prose-col">
      <p>Scrubbing grease off a new plate reveals its hand-drawn pattern underneath and adds it to your between-shift cabinet. Progress hits four achievement checkpoints: <a href="/run-man-wash-the-dish/achievements/#ach-dish-types-10">Unlock 10 dish types</a> ({st['pct_DISH_TYPES_10']}%), <a href="/run-man-wash-the-dish/achievements/#ach-all-dishes">Unlock 20 dish types</a> ({st['pct_ALL_DISHES']}%), <a href="/run-man-wash-the-dish/achievements/#ach-mastery-3">Reach mastery level 3 with any dish type</a> ({st['pct_MASTERY_3']}%), and <a href="/run-man-wash-the-dish/achievements/#ach-full-cabinet">Unlock all {st['full_cabinet_total']} plate types</a> ({st['pct_FULL_CABINET']}%).</p>
      <p>The official showcase cabinet below displays <strong>{st['showcase_dish_total']} named dishware designs</strong> from the earlier showcase build; the full release expands the shelf lineup to {st['full_cabinet_total']} total patterns, including special-effect Gold, Bomb, and Double Water-Drop patterns added in the Dec 22 patch.</p>
    </div>
    <figure class="rm-figure">
      {img_cabinet}
      <figcaption>Official 20-slot showcase cabinet displaying named dishware designs (full release expands the cabinet to 42 total plate types).</figcaption>
    </figure>
    <div class="rm-dish-grid">
      {dish_chips}
    </div>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content"></div></div>

  <section id="housing-path" class="rm-section">
    <h2>Housing Upgrade Path: Tent to Private Apartment &amp; House</h2>
    <div class="rm-prose-col">
      <p>Between shifts you return to your living space to check bills, open the Shop booklet, and post drafts on <strong>Y</strong>. Upgrading your shelter under <strong>Shop &rarr; Home &amp; journey</strong> changes your physical room and unlocks the <a href="/run-man-wash-the-dish/achievements/#ach-private-room">Move into a private apartment</a> achievement ({st['pct_PRIVATE_ROOM']}% global completion).</p>
    </div>
    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Living Tier</th>
            <th>How to Unlock</th>
            <th>Verified Details</th>
          </tr>
        </thead>
        <tbody>
          {housing_rows}
        </tbody>
      </table>
    </div>
    <div class="rm-card-grid">
      <figure class="rm-figure" style="margin:0;">
        {img_tent}
        <figcaption>Starting Tent shelter: 90¢ debt note, cleaning bag, and Y draft tablet with three diverging story posts.</figcaption>
      </figure>
      <figure class="rm-figure" style="margin:0;">
        {img_apt}
        <figcaption>Private Apartment (Day 38): unlocked via Shop &rarr; Home &amp; journey after moving out of the tent.</figcaption>
      </figure>
    </div>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_2"></div></div>

  <section id="five-endings" class="rm-section">
    <h2>All {st['hidden_total']} Confirmed Hidden Endings</h2>
    <div class="rm-prose-col">
      <p>The Steam achievement schema confirms exactly <strong>{st['hidden_total']} hidden endings</strong> in Run Man: Wash the Dish, driven by how you balance debt payments, living costs, and story choices (including the key post-debt choice between staying abroad or buying a ticket home). Because exact trigger formulas for the rarest routes are not yet published by the developer, the table below lists only confirmed Steam ending titles, API keys, and global rates.</p>
    </div>
    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Achievement &amp; Ending Name</th>
            <th>Steam API Key</th>
            <th>Global %</th>
            <th>Confirmed Official Scope &amp; Boundary</th>
          </tr>
        </thead>
        <tbody>
          {"".join(ending_rows)}
        </tbody>
      </table>
    </div>
    <div class="rm-callout">
      <strong>Tip while hunting endings:</strong> Use the game's <strong>Save Anytime</strong> support and check your daily <strong>Y</strong> draft choices carefully — each draft reflects a distinct attitude (paying debt steadily for a flight home, chasing overseas prestige, or taking risky financial bets).
    </div>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_3"></div></div>

  {render_faq_block(faqs, st)}
  {render_related(data, st, page['related'])}
</main>"""

    return render_shell(data, st, page, main_html, schemas=schemas, include_ads=True)


def build_platforms_demo(data: dict, st: dict, page: dict) -> str:
    url = SITE + route_for("platforms-demo-faq")
    on_sale = st["intro_discount_pct"] > 0
    sale_end = esc(data["intro_discount_ends"])

    price_rows = "".join(
        f"<tr><td><strong>{esc(r['region'])}</strong></td><td>{esc(r['base'])}</td>"
        f"<td><strong>{esc(r['sale'] if on_sale else r['base'])}</strong></td>"
        f"<td>{esc(r['discount']) + f' (ends {sale_end})' if on_sale else f'0% (launch sale ended {sale_end})'}</td></tr>"
        for r in data["regional_prices"]
    )
    platform_price_cell = (
        f"Steam · {esc(data['steam_price_us_base'])} ({esc(data['steam_price_us_sale'])} sale)"
        if on_sale
        else f"Steam · {esc(data['steam_price_us_base'])} (standard)"
    )
    answer_price_clause = (
        f"at <strong>{esc(data['steam_price_us_base'])} USD</strong> (<strong>{esc(data['steam_price_us_sale'])}</strong> during the -{st['intro_discount_pct']}% launch sale ending {esc(data['intro_discount_ends'])})"
        if on_sale
        else f"at <strong>{esc(data['steam_price_us_base'])} USD</strong> (standard full price; the -25% launch sale ended {esc(data['intro_discount_ends'])})"
    )
    pricing_intro = (
        f"Verified directly from Steam Store regional APIs on {esc(page['updated'])}. The introductory -{st['intro_discount_pct']}% launch discount runs through <strong>{esc(data['intro_discount_ends'])}</strong>."
        if on_sale
        else f"Verified directly from Steam Store regional APIs on {esc(page['updated'])}. The introductory -25% launch discount ended on <strong>{esc(data['intro_discount_ends'])}</strong>; all {st['region_total']} storefronts are back at standard full price (0% discount)."
    )
    price_col_head = "Launch Sale Price" if on_sale else "Current Price"
    discount_col_head = "Discount Window" if on_sale else "Discount Status"
    langs_html = "".join(f"<li>{esc(lang)}</li>" for lang in data["supported_languages"])

    img_first = img_tag(
        "/assets/run-man-wash-the-dish/frames/sink-first-plate.webp",
        "Run Man: Wash the Dish opening shift view showing mouse-only scrubbing, 90c debt slip, and Stain guide button",
        loading="eager",
    )

    faqs = [
        {
            "q": "Is Run Man: Wash the Dish available on Mac (macOS)?",
            "a": "No native macOS build is available. Steam Store metadata explicitly lists platforms.windows = true, platforms.linux = true, and platforms.mac = false (ignore the legacy RAM/storage snippet in raw API metadata).",
        },
        {
            "q": "Does Run Man: Wash the Dish work on Steam Deck?",
            "a": "Both the full game and free demo ship native Linux builds on Steam alongside Mouse Only Option, Touch Only Option, Playable without Timed Input, and Save Anytime. Steam does not display an official Steam Deck Verified badge yet.",
        },
        {
            "q": "What is the difference between the Free Demo and the Full Game?",
            "a": "The free demo (AppID 5262830) covers {demo_dishes_cap} dish types, {demo_bills_cap} bills, and endless mode, while the full game (AppID 5215890) expands to {full_cabinet_total} plate types, interactive shelter rooms, Chapter Two, all {hidden_total} hidden endings, and all {ach_total} Steam achievements ({full_only_total} full-game exclusives).",
        },
        {
            "q": "How do I fix Run Man: Wash the Dish failing to launch on Windows?",
            "a": "If nothing happens when clicking Play on Steam, check whether 360 Security / antivirus software is blocking the executable (flagged directly by developer SunDay on the Steam forum), whitelist the game folder, and verify game files in Steam.",
        },
    ]

    schemas = [
        breadcrumb_schema(page),
        faq_schema(url, faqs, st),
    ]

    main_html = f"""<main id="main-content" class="rm-main">
  <nav class="rm-breadcrumb" aria-label="Breadcrumb">
    <a href="/run-man-wash-the-dish/">Run Man: Wash the Dish</a>
    <span aria-hidden="true">/</span>
    <span aria-current="page">Platforms, Demo &amp; Fixes</span>
  </nav>

  <div class="rm-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="rm-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="rm-meta-date">Updated {esc(page['updated'])}</span>
      <span>·</span>
      <span>Steam AppID {data['steam_appid']}</span>
      <span class="rm-badge-unofficial">Unofficial Guide</span>
    </p>
  </div>

  <div class="rm-answer">
    <p class="rm-answer-kicker">Platform &amp; Buying Summary</p>
    <p><strong>Run Man: Wash the Dish</strong> is available exclusively on <strong>Steam</strong> for <strong>Windows (64-bit)</strong> and <strong>native Linux / SteamOS</strong> {answer_price_clause}. There is <strong>no native macOS version</strong> and no announced console or mobile release.</p>
  </div>

  <div class="rm-table-wrap">
    <table class="rm-table">
      <thead>
        <tr>
          <th>Platform</th>
          <th>Status</th>
          <th>Store &amp; Price (US)</th>
          <th>Key Features &amp; Input</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Windows PC (64-bit)</strong></td>
          <td>Available ({esc(data['release_date'])})</td>
          <td>{platform_price_cell}</td>
          <td>Win 10/11 64-bit, 4 GB RAM, 2 GB storage, Mouse Only, Steam Cloud, Family Sharing</td>
        </tr>
        <tr>
          <td><strong>Linux / Steam Deck (SteamOS)</strong></td>
          <td>Native Linux build (Deck badge unlisted)</td>
          <td>{platform_price_cell}</td>
          <td>Native Linux support; Touch Only Option &amp; Adjustable Difficulty suit handheld controls</td>
        </tr>
        <tr>
          <td><strong>macOS (Mac)</strong></td>
          <td>Not supported</td>
          <td>No native Mac build</td>
          <td>Steam API <code>platforms.mac</code> is <code>false</code> (no Mac install button on Steam)</td>
        </tr>
        <tr>
          <td><strong>Consoles &amp; Mobile</strong></td>
          <td>Not announced</td>
          <td>N/A</td>
          <td>No Switch, PlayStation, Xbox, iOS, or Android version announced as of {esc(page['updated'])}</td>
        </tr>
      </tbody>
    </table>
  </div>

  <nav class="rm-toc" aria-label="On this page">
    <span class="rm-toc-label">Jump to:</span>
    <a href="#demo-vs-full">Demo vs Full Game</a>
    <a href="#regional-pricing">{st['region_total']}-Region Steam Prices</a>
    <a href="#specs-languages">Specs, {st['lang_total']} Languages &amp; AI Disclosure</a>
    <a href="#troubleshooting">Launch &amp; Lag Fixes</a>
    <a href="#faq">FAQ</a>
  </nav>

  <section id="demo-vs-full" class="rm-section">
    <h2>Free Demo (AppID {data['demo_appid']}) vs Full Game (AppID {data['steam_appid']})</h2>
    <div class="rm-prose-col">
      <p>You can test the scrubbing loop on the <a href="{esc(data['demo_url'])}" rel="noopener noreferrer" target="_blank">Run Man: Wash The Dish Demo</a> before purchasing the <a href="{esc(data['steam_url'])}" rel="noopener noreferrer" target="_blank">full Steam release</a>. Beyond content volume, the full game also upgrades the visual presentation from early pixel-art menus into hand-drawn cartoon rooms and interactive shelters.</p>
    </div>
    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Feature</th>
            <th>Free Demo (AppID {data['demo_appid']})</th>
            <th>Full Game (AppID {data['steam_appid']})</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>Dish Collection Cap</strong></td>
            <td>{st['demo_dishes_cap']} dish types</td>
            <td><strong>{st['full_cabinet_total']} plate types</strong> (3 cabinet achievements)</td>
          </tr>
          <tr>
            <td><strong>Cleaning Tools</strong></td>
            <td>Demo copy mentions "four additional tools," but SunDay confirmed on Oct 4, 2026 that the 4-tool achievement is full-game only</td>
            <td>All {st['tool_total']} tools: Sponge, Cloth, Brush, Scrubbing Ball ({st['pct_ALL_TOOL_TYPES']}% achievement)</td>
          </tr>
          <tr>
            <td><strong>Story &amp; Endings</strong></td>
            <td>{st['demo_bills_cap']} bills &rarr; Endless Mode (no Chapter Two)</td>
            <td>Full story chapters + <strong>{st['hidden_total']} hidden endings</strong> + Endless play</td>
          </tr>
          <tr>
            <td><strong>Achievements</strong></td>
            <td>Excludes {st['full_only_total']} full-game-only milestones (2 early-demo bugs removed after Oct 4)</td>
            <td>All <strong>{st['ach_total']} Steam achievements</strong> unlockable</td>
          </tr>
          <tr>
            <td><strong>Latest Mechanics</strong></td>
            <td>Early demo showcase loop</td>
            <td>Dec 22 update (left-hand auto-skills, spinning, Gold/Bomb/Water-Drop plates)</td>
          </tr>
        </tbody>
      </table>
    </div>
    <figure class="rm-figure">
      {img_first}
      <figcaption>Full-game first-person sink view with hand-drawn art, mouse-only scrubbing, and the 90¢ debt slip.</figcaption>
    </figure>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content"></div></div>

  <section id="regional-pricing" class="rm-section">
    <h2>Steam Regional Pricing ({st['region_total']} Checked Storefronts)</h2>
    <div class="rm-prose-col">
      <p>{pricing_intro}</p>
    </div>
    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Storefront Region</th>
            <th>Base Price</th>
            <th>{price_col_head}</th>
            <th>{discount_col_head}</th>
          </tr>
        </thead>
        <tbody>
          {price_rows}
        </tbody>
      </table>
    </div>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_2"></div></div>

  <section id="specs-languages" class="rm-section">
    <h2>PC System Requirements, {st['lang_total']} Languages &amp; AI Disclosure</h2>
    <div class="rm-card-grid">
      <div class="rm-mini-card">
        <h3>Official Minimum Windows Specs</h3>
        <p><strong>OS:</strong> Windows 10 / 11 (64-bit)<br>
        <strong>CPU:</strong> 2 Core 2.0 GHz<br>
        <strong>RAM:</strong> 4 GB RAM<br>
        <strong>GPU:</strong> Intel UHD Graphics 620<br>
        <strong>Storage:</strong> 2 GB available space</p>
      </div>
      <div class="rm-mini-card">
        <h3>Accessibility &amp; Steam Features</h3>
        <p>Single-player, Steam Cloud, Family Sharing, Steam Stats, Adjustable Difficulty, Mouse Only Option, Touch Only Option, Playable without Timed Input, Save Anytime, Camera Comfort, and Custom Volume Controls.</p>
      </div>
    </div>
    <h3>Official Steam AI Generated Content Disclosure (Verbatim)</h3>
    <div class="rm-prose-col">
      <blockquote class="rm-callout" style="margin:10px 0;">"{esc(data['ai_disclosure_verbatim'])}"</blockquote>
    </div>
    <h3>All {st['lang_total']} Supported Languages</h3>
    <ul class="rm-lang-list">
      {langs_html}
    </ul>
  </section>

  <section id="troubleshooting" class="rm-section">
    <h2>Known Launch &amp; Performance Troubleshooting</h2>
    <div class="rm-table-wrap">
      <table class="rm-table">
        <thead>
          <tr>
            <th>Symptom</th>
            <th>Likely Cause</th>
            <th>Practical Fix</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>Game does not open at all after clicking Play</strong></td>
            <td>Over-aggressive antivirus quarantine (360 Security specifically flagged by developer SunDay on Steam Discussions)</td>
            <td>Add the Steam install folder to your antivirus allowlist, restore any quarantined binary, and run Steam's <em>Verify integrity of game files</em>.</td>
          </tr>
          <tr>
            <td><strong>Frame spikes or stutter in late-game shifts</strong></td>
            <td>Heavy simultaneous particle/chain triggers after expanding sink capacity (community-reported even below 50% CPU/GPU load)</td>
            <td>Close background overlays, avoid over-stacking plates before clearing waves, and update to the Dec 22 build where multi-effect scrubbing was smoothed.</td>
          </tr>
          <tr>
            <td><strong>Early Days 1–5 feel too punishing</strong></td>
            <td>Intentional early debt pressure before upgrades snowball</td>
            <td>Enable the lower difficulty option via <strong>Adjustable Difficulty</strong> and post daily on Y for free shift-length buffs (see our <a href="/run-man-wash-the-dish/tools-skills-guide/">Day 1–5 Survival Guide</a>).</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <div class="rm-ad-slot"><div id="heartopia_in_content_3"></div></div>

  {render_faq_block(faqs, st)}
  {render_related(data, st, page['related'])}
</main>"""

    return render_shell(data, st, page, main_html, schemas=schemas, include_ads=True)


def build_about(data: dict, st: dict, page: dict) -> str:
    main_html = f"""<main id="main-content" class="rm-main">
  <div class="rm-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="rm-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="rm-meta-date">Updated {esc(page['updated'])}</span>
      <span>·</span>
      <span>Editorial Scope</span>
    </p>
  </div>
  <section class="rm-section">
    <h2>Who Runs This Section</h2>
    <div class="rm-prose-col">
      <p>This <strong>Run Man: Wash the Dish</strong> guide hub is an independent, unofficial fan section published on Heartopia.Life. It is not affiliated with, endorsed by, or sponsored by developer <strong>{esc(data['developer'])}</strong> or Valve.</p>
      <p>Every guide in this section covers Steam AppID <strong>{data['steam_appid']}</strong> (released {esc(data['release_date'])}) and its free Demo AppID <strong>{data['demo_appid']}</strong>, verified through the Dec 22, 2026 patch (<em>"{esc(data['latest_patch_title'])}"</em>).</p>
    </div>
    <h2>How Facts and Numbers Are Verified</h2>
    <div class="rm-prose-col">
      <ul>
        <li><strong>Official Steam metadata &amp; schemas:</strong> All {st['ach_total']} achievements, {st['hidden_total']} hidden ending titles, global unlock rates, {st['region_total']}-region prices, {st['lang_total']} languages, system specs, and verbatim AI disclosures come directly from Steam Store APIs, Steam News patch notes, and Steam Community achievement schemas.</li>
        <li><strong>In-game UI inspection:</strong> Tool hotkeys (1–4), active skill slots (Q–T, including Sponge Slingshot Rank 3/3), Water Link stats, Y social run buffs, and the {st['showcase_dish_total']}-dish showcase names are transcribed directly from official gameplay screenshots.</li>
        <li><strong>Clear evidence boundaries:</strong> Where late-game hidden ending triggers or unnamed skill slots are not yet published in official notes, we label that boundary plainly rather than guessing unverified names or formulas.</li>
      </ul>
      <p>Need to report a patch change or new ending trigger? Visit the <a href="/run-man-wash-the-dish/contact/">Contact page</a> or review our <a href="/privacy/#run-man-wash-the-dish">section Privacy Notice</a>.</p>
    </div>
  </section>
</main>"""
    return render_shell(data, st, page, main_html, schemas=[], include_ads=False)


def build_contact(data: dict, st: dict, page: dict) -> str:
    email = data["contact_email"]
    main_html = f"""<main id="main-content" class="rm-main">
  <div class="rm-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="rm-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="rm-meta-date">Updated {esc(page['updated'])}</span>
      <span>·</span>
      <span>Corrections &amp; Updates</span>
    </p>
  </div>
  <section class="rm-section">
    <h2>How to Reach the Editorial Team</h2>
    <div class="rm-prose-col">
      <p>Found a verified trigger sequence for one of the {st['hidden_total']} hidden endings, a new Steam patch balance change, an updated regional Steam price, or a broken link in our Run Man: Wash the Dish section? Email us at <a href="mailto:{esc(email)}">{esc(email)}</a>.</p>
      <p>To help us verify updates quickly, include the guide URL, your platform (Windows or Linux / SteamOS), whether you are playing the full release or the free demo, and a short note describing what changed.</p>
      <p>For site-wide analytics and hosting disclosures covering this section, read our <a href="/privacy/#run-man-wash-the-dish">Privacy Policy notice</a>.</p>
    </div>
  </section>
</main>"""
    return render_shell(data, st, page, main_html, schemas=[], include_ads=False)


def update_root_more_games(data: dict, st: dict) -> None:
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "scripts/build_more_games.py")], check=True)


def update_privacy_notice(data: dict) -> None:
    priv_path = ROOT / "privacy/index.html"
    raw_bytes = priv_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")

    section = (
        '            <section id="run-man-wash-the-dish" class="mt-8">\n'
        '                <h2 class="font-display text-xl font-bold mb-3">17. Run Man: Wash the Dish Section Privacy Notice</h2>\n'
        '                <p class="text-cozy-wood leading-relaxed">\n'
        '                    Pages under <code>/run-man-wash-the-dish/</code> operate under this same Heartopia.Life Privacy Policy, including Cloudflare hosting/performance telemetry, Google Analytics (GA4), self-hosted Umami analytics, and NitroPay advertising on regular guide pages. The Run Man: Wash the Dish About and Contact pages (<code>/run-man-wash-the-dish/about/</code> and <code>/run-man-wash-the-dish/contact/</code>) do not load advertising scripts, and the achievement search and filter controls run locally in your browser without transmitting personal data.\n'
        "                </p>\n"
        "            </section>"
    )

    pat = re.compile(r'            <section id="run-man-wash-the-dish"[\s\S]*?</section>')
    if pat.search(text):
        new_text, count = pat.subn(section, text, count=1)
        if count != 1:
            raise RuntimeError("Failed to update run-man-wash-the-dish privacy section")
    else:
        anchor_re = re.compile(r'(<section id="cozy-farm-life-simulator"[\s\S]*?</section>)')
        m = anchor_re.search(text)
        if not m:
            raise RuntimeError("Missing cozy-farm-life-simulator anchor in privacy/index.html")
        new_text = text[: m.end()] + "\n\n" + section + text[m.end() :]

    if new_text != text:
        priv_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def update_sitemap(data: dict) -> None:
    sm_path = ROOT / "sitemap.xml"
    raw_bytes = sm_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")

    url_pat = re.compile(r"\s*<url>\s*<loc>https://heartopia\.life/run-man-wash-the-dish/[^<]*</loc>[\s\S]*?</url>")
    first_match = url_pat.search(text)

    entries = []
    for p in data["pages"]:
        loc = SITE + route_for(p["slug"])
        prio = "0.8" if p["slug"] == "" else ("0.5" if p.get("plain") else "0.7")
        freq = "weekly" if not p.get("plain") else "monthly"
        entries.append(
            f"  <url>\n"
            f"    <loc>{loc}</loc>\n"
            f"    <lastmod>{p['updated']}</lastmod>\n"
            f"    <changefreq>{freq}</changefreq>\n"
            f"    <priority>{prio}</priority>\n"
            f"  </url>"
        )
    block = "\n" + "\n".join(entries)

    if first_match:
        insert_pos = first_match.start()
        prefix = text[:insert_pos]
        suffix = url_pat.sub("", text[insert_pos:])
        new_text = prefix + block + suffix
    else:
        if "</urlset>" not in text:
            raise RuntimeError("Missing </urlset> in sitemap.xml")
        new_text = text.replace("</urlset>", block + "\n</urlset>", 1)

    new_text = re.sub(r"\n{3,}", "\n", new_text)
    if new_text != text:
        sm_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def build_all(data: dict) -> dict[str, str]:
    st = compute_stats(data)
    builders = {
        "": build_hub,
        "achievements": build_achievements,
        "tools-skills-guide": build_tools_skills,
        "dishes-endings-guide": build_dishes_endings,
        "platforms-demo-faq": build_platforms_demo,
        "about": build_about,
        "contact": build_contact,
    }
    outputs: dict[str, str] = {}
    for raw_page in data["pages"]:
        page = resolve_page(raw_page, st)
        slug = page["slug"]
        outputs[slug] = builders[slug](data, st, page)
    return outputs


def run_self_test() -> None:
    """In-memory mutation tests proving counts AND achievement percentages propagate from a single source of truth."""
    base_pages = build_all(DATA)

    # Mutation 1: Remove 1 achievement (28 -> 27)
    mut_count = copy.deepcopy(DATA)
    mut_count["achievements"] = [a for a in mut_count["achievements"] if a["slug"] != "first-dish"]
    mc_pages = build_all(mut_count)

    checks = [
        ("achievements", "Showing 28 of 28 Steam achievements (5 hidden endings)", "Showing 27 of 27 Steam achievements (5 hidden endings)"),
        ("achievements", "Achievements &amp; Hidden Endings (28)", "Achievements &amp; Hidden Endings (27)"),
        ("achievements", "Filter all 28 Steam achievements in Run Man: Wash the Dish", "Filter all 27 Steam achievements in Run Man: Wash the Dish"),
        ("achievements", "There are 28 Steam achievements in total: 23 visible", "There are 27 Steam achievements in total: 22 visible"),
        ("", "All 28 Achievements &amp; 5 Hidden Endings", "All 27 Achievements &amp; 5 Hidden Endings"),
        ("", "Search all 28 Steam achievements and 5 hidden endings", "Search all 27 Steam achievements and 5 hidden endings"),
        ("", "Track all 28 Steam achievements and 5 hidden endings", "Track all 27 Steam achievements and 5 hidden endings"),
        ("platforms-demo-faq", "All <strong>28 Steam achievements</strong> unlockable", "All <strong>27 Steam achievements</strong> unlockable"),
        ("about", "All 28 achievements, 5 hidden ending titles", "All 27 achievements, 5 hidden ending titles"),
    ]
    for slug, base_tok, mut_tok in checks:
        if base_tok not in base_pages[slug]:
            raise RuntimeError(f"Self-test failed: base token missing on '{slug}': {base_tok}")
        if mut_tok not in mc_pages[slug]:
            raise RuntimeError(f"Self-test failed: mutated token missing on '{slug}': {mut_tok}")
    if "28 Steam achievements" in mc_pages["achievements"]:
        raise RuntimeError("Self-test failed: stale 28 count leaked into mutated achievements page")

    # Mutation 2: Mutate ALL_TOOL_TYPES.steam_pct (64.0 -> 62.0) — zero stale 64.0% anywhere
    mut_tools = copy.deepcopy(DATA)
    for a in mut_tools["achievements"]:
        if a["api_name"] == "ALL_TOOL_TYPES":
            a["steam_pct"] = 62.0
    mt_pages = build_all(mut_tools)
    for slug in ["achievements", "tools-skills-guide", "platforms-demo-faq"]:
        if not re.search(r"(?<![0-9.])62\.0%", mt_pages[slug]):
            raise RuntimeError(f"Self-test failed: 62.0% missing on '{slug}' after ALL_TOOL_TYPES mutation")
        if re.search(r"(?<![0-9.])64\.0%", mt_pages[slug]):
            raise RuntimeError(f"Self-test failed: stale 64.0% leaked on '{slug}' after ALL_TOOL_TYPES mutation")

    # Mutation 3: Mutate HOME.steam_pct (5.4 -> 4.8) — zero stale standalone 5.4% anywhere
    mut_home = copy.deepcopy(DATA)
    for a in mut_home["achievements"]:
        if a["api_name"] == "HOME":
            a["steam_pct"] = 4.8
    mh_pages = build_all(mut_home)
    for slug in ["", "achievements", "dishes-endings-guide"]:
        if not re.search(r"(?<![0-9.])4\.8%", mh_pages[slug]):
            raise RuntimeError(f"Self-test failed: 4.8% missing on '{slug}' after HOME mutation")
        if re.search(r"(?<![0-9.])5\.4%", mh_pages[slug]):
            raise RuntimeError(f"Self-test failed: stale 5.4% leaked on '{slug}' after HOME mutation")

    # Mutation 4: Discount state toggle (0% standard vs 25% active sale)
    if DATA["intro_discount_pct"] == 0:
        for stale in ["(-25% until", "($2.24 sale)", "runs through <strong>Jan 1, 2027</strong>"]:
            if stale in base_pages[""] or stale in base_pages["platforms-demo-faq"]:
                raise RuntimeError(f"Self-test failed: stale launch-sale text leaked at 0% discount: {stale}")
        if "<strong>$2.99</strong> (Standard Price)" not in base_pages[""]:
            raise RuntimeError("Self-test failed: hub missing standard price status at 0% discount")
        if "0% (launch sale ended Jan 1, 2027)" not in base_pages["platforms-demo-faq"]:
            raise RuntimeError("Self-test failed: platforms-demo-faq missing ended launch-sale status")
        mut_sale = copy.deepcopy(DATA)
        mut_sale["intro_discount_pct"] = 25
        mut_sale["steam_price_us_sale"] = "$2.24"
        for rp in mut_sale["regional_prices"]:
            rp["discount"] = "-25%"
        ms_pages = build_all(mut_sale)
        if "<strong>$2.24</strong> (-25% until Jan 1, 2027)" not in ms_pages[""]:
            raise RuntimeError("Self-test failed: hub did not switch to sale state when intro_discount_pct=25")
        if "Steam · $2.99 ($2.24 sale)" not in ms_pages["platforms-demo-faq"]:
            raise RuntimeError("Self-test failed: platforms-demo-faq did not switch to sale state when intro_discount_pct=25")

    filter_src = (ROOT / "assets/run-man-wash-the-dish/achievements-filter.js").read_text(encoding="utf-8")
    if "(5 hidden endings)" in filter_src or "hiddenTotal" not in filter_src or "hasOptionValue" not in filter_src:
        raise RuntimeError("Self-test failed: achievements-filter.js missing dynamic hiddenTotal or safe hasOptionValue check")
    print("PASS build_run_man_wash_the_dish --self-test (count + ALL_TOOL_TYPES pct + HOME pct + discount state mutations + JS verified)")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return

    st = compute_stats(DATA)
    outputs = build_all(DATA)
    for slug, out_html in outputs.items():
        target = ROOT / "run-man-wash-the-dish" / (f"{slug}/index.html" if slug else "index.html")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(out_html.encode("utf-8"))

    update_root_more_games(DATA, st)
    update_privacy_notice(DATA)
    update_sitemap(DATA)
    print(
        f"Built {len(outputs)} Run Man: Wash the Dish pages "
        f"({st['ach_total']} achievements / {st['hidden_total']} hidden endings / {st['rare_total']} rare / "
        f"{st['full_only_total']} full-only / {st['early_demo_note_total']} early-demo notes, "
        f"{st['tool_total']} tools, {st['skill_total']} skills, {st['showcase_dish_total']}/{st['full_cabinet_total']} dishes, "
        f"{st['region_total']} regions, {st['lang_total']} languages) "
        "and synced More games + Privacy + sitemap."
    )


if __name__ == "__main__":
    main()
