"""Build the Cozy Farm Life Simulator GAME_HUB section on Heartopia.Life (stdlib-only)."""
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
DATA_PATH = ROOT / "data/cozy-farm-life-simulator-pages.json"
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


def ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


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
    trophies = data["trophies"]
    steam_achs = [t for t in trophies if t["steam_pct"] is not None]
    rare = [t for t in steam_achs if t["rare"]]
    rarest = min(steam_achs, key=lambda t: t["steam_pct"])
    return {
        "trophy_total": len(trophies),
        "steam_ach_total": len(steam_achs),
        "rare_count": len(rare),
        "plat_count": sum(1 for t in trophies if t["ps5_grade"] == "platinum"),
        "gold_count": sum(1 for t in trophies if t["ps5_grade"] == "gold"),
        "silver_count": sum(1 for t in trophies if t["ps5_grade"] == "silver"),
        "bronze_count": sum(1 for t in trophies if t["ps5_grade"] == "bronze"),
        "steam_lang_count": len(data["steam_languages"]),
        "ps5_lang_count": len(data["ps5_languages"]),
        "region_count": len(data["regional_steam_prices"]),
        "guide_count": sum(1 for p in data["pages"] if p["slug"] and not p.get("plain")),
        "rarest": rarest,
        "rarest_name": rarest["name"],
        "rarest_desc": rarest["desc"].rstrip("."),
        "rarest_pct": f"{rarest['steam_pct']:.1f}",
    }


def fmt(text: str, st: dict) -> str:
    return str(text).format(**st)


def resolve_page(page: dict, st: dict) -> dict:
    out = dict(page)
    out["title"] = fmt(page["title"], st)
    out["h1"] = fmt(page["h1"], st)
    out["description"] = fmt(page["description"], st)
    return out


def route_for(slug: str) -> str:
    return f"/cozy-farm-life-simulator/{slug}/" if slug else "/cozy-farm-life-simulator/"


def clean_trailing_ws(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").splitlines()) + "\n"


def render_nav(data: dict, current_slug: str) -> str:
    links = []
    for item in data["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    return "".join(links)


def render_footer(data: dict, st: dict) -> str:
    updated = data["updated"]
    guide_links = "".join(
        f'<li><a href="{route_for(p["slug"])}">{esc(p["h1"])}</a></li>'
        for p in data["pages"]
        if p.get("footer")
    )
    recent_pages = [p for p in data["pages"] if p.get("footer") and p["slug"]][:3]
    recent_links = "".join(
        f'<li><a href="{route_for(p["slug"])}">{esc(p["h1"])}</a> <small>({esc(p["updated"])})</small></li>'
        for p in recent_pages
    )
    official_links = "".join(
        f'<li><a href="{esc(o["url"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in data["official_links"]
    )
    return (
        '<footer class="site-footer" data-reg="cozy-farm-life-simulator">'
        '<div class="footer-inner">'
        '<div class="footer-grid">'
        '<div class="footer-brand">'
        "<strong>Cozy Farm Life Simulator Guides</strong>"
        f"<p>Track all {st['trophy_total']} PS5 trophies and {st['steam_ach_total']} Steam achievements, compare Steam ({esc(data['steam_price_us'])}) vs PS5 ({esc(data['ps5_price_us'])}), and plan pets, cows, and weather mutations.</p>"
        f"<p>Unofficial fan section published by Heartopia.Life. Not affiliated with {esc(data['developer'])} or {esc(data['ps5_publisher'])}.</p>"
        "</div>"
        f'<div class="footer-col"><h2>Core Guides</h2><ul>{guide_links}</ul></div>'
        f'<div class="footer-col"><h2>Recently Updated</h2><ul>{recent_links}</ul></div>'
        f'<div class="footer-col"><h2>Official Links</h2><ul>{official_links}</ul></div>'
        "</div>"
        '<div class="footer-bottom">'
        f'<span class="footer-version">Updated {esc(updated)} · PS5 ({esc(data["ps5_release_date"])}) &amp; Steam ({esc(data["steam_release_date"])})</span>'
        '<nav class="footer-info" aria-label="Cozy Farm Life Simulator section links">'
        '<a href="/cozy-farm-life-simulator/about/">About</a>'
        '<a href="/cozy-farm-life-simulator/contact/">Contact</a>'
        '<a href="/privacy/#cozy-farm-life-simulator">Privacy</a>'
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
            f'<a class="cf-related-card" href="{route_for(s)}">'
            f"<strong>{esc(p['h1'])}</strong>"
            f"<span>{esc(p['description'])}</span>"
            "</a>"
        )
    return (
        '<section class="cf-related" aria-labelledby="related-heading">'
        '<h2 id="related-heading">Related Cozy Farm Life Simulator Guides</h2>'
        f'<div class="cf-related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_faq_block(faqs: list[dict], heading: str = "Frequently Asked Questions") -> str:
    blocks = []
    for item in faqs:
        link_html = ""
        if item.get("link_href") and item.get("link_label"):
            link_html = f'<div class="cf-faq-link"><a href="{esc(item["link_href"])}">{esc(item["link_label"])}</a></div>'
        blocks.append(
            f"<details><summary>{esc(item['q'])}</summary>"
            f"<p>{esc(item['a'])}</p>{link_html}</details>"
        )
    return f'<section id="faq" class="cf-faq"><h2>{esc(heading)}</h2>{"".join(blocks)}</section>'


def faq_schema(url: str, faqs: list[dict]) -> dict:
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
                "name": "Cozy Farm Life Simulator",
                "item": f"{SITE}/cozy-farm-life-simulator/",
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
    extra_css: list[str] | None = None,
    extra_scripts: list[str] | None = None,
    include_ads: bool = True,
) -> str:
    theme_css = f"/assets/cozy-farm-life-simulator/theme.css?v={asset_ver('assets/cozy-farm-life-simulator/theme.css')}"
    nav_js = f"/assets/cozy-farm-life-simulator/nav-toggle.js?v={asset_ver('assets/cozy-farm-life-simulator/nav-toggle.js')}"

    slug = page["slug"]
    canonical = SITE + route_for(slug)
    og_image = SITE + page["og_image"]
    og_type = "website" if slug == "" else "article"

    css_links = [f'<link rel="stylesheet" href="{theme_css}">']
    for href in extra_css or []:
        css_links.append(f'<link rel="stylesheet" href="{href}">')

    schema_tags = "".join(
        '<script type="application/ld+json">'
        + json.dumps(s, ensure_ascii=False).replace("<", "\\u003c")
        + "</script>"
        for s in schemas
    )

    body_classes = ["cfls-theme"]
    if slug == "":
        body_classes.append("cfls-hub")
    elif not page.get("plain"):
        body_classes.append("cfls-guide")
    else:
        body_classes.append("cfls-info")

    head_scripts = REGULAR_HEAD_SCRIPTS if include_ads else UMAMI_GA_SCRIPTS
    tail_scripts = [f'<script src="{nav_js}" defer></script>']
    for sc in extra_scripts or []:
        tail_scripts.append(sc)
    if include_ads:
        tail_scripts.append(AD_UNITS)

    brand_icon = img_tag(
        "/assets/cozy-farm-life-simulator/icons/golden-harvest.webp",
        "",
        loading="eager",
        cls="cf-brand-mark",
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(page['title'])}</title>
<meta name="description" content="{esc(page['description'])}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="robots" content="index, follow">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(page['title'])}">
<meta property="og:description" content="{esc(page['description'])}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(page['title'])}">
<meta name="twitter:description" content="{esc(page['description'])}">
<meta name="twitter:image" content="{esc(og_image)}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
{chr(10).join(css_links)}
{head_scripts}
{schema_tags}
</head>
<body class="{' '.join(body_classes)}" data-format="{esc(page['format'])}">
<a class="cf-skip-link" href="#main-content">Skip to main content</a>
<header class="cf-header">
  <div class="cf-header-inner">
    <a class="cf-brand" href="/cozy-farm-life-simulator/">
      {brand_icon}
      <span class="cf-brand-text">
        <span class="cf-brand-title">{esc(data['name'])}</span>
        <span class="cf-brand-sub">{esc(data['subtitle'])}</span>
      </span>
    </a>
    <button type="button" class="cf-menu-toggle" aria-expanded="false" aria-controls="cf-site-nav">Menu</button>
    <nav id="cf-site-nav" class="cf-nav" aria-label="Cozy Farm Life Simulator navigation">
      {render_nav(data, slug)}
    </nav>
  </div>
</header>
{main_html}
{render_footer(data, st)}
{chr(10).join(tail_scripts)}
</body>
</html>
"""
    return clean_trailing_ws(html_doc)


def build_hub(data: dict, st: dict, page: dict) -> str:
    hub_css = f"/assets/cozy-farm-life-simulator/hub.css?v={asset_ver('assets/cozy-farm-life-simulator/hub.css')}"
    by_slug = {t["slug"]: t for t in data["trophies"]}
    pulse_slugs = [
        "milk-business",
        "full-farm",
        "animal-kingdom",
        "pet-caretaker",
        "mutation-collector",
        "golden-harvest",
    ]
    pulse_items = []
    for s in pulse_slugs:
        t = by_slug[s]
        ic = img_tag(f"/assets/cozy-farm-life-simulator/icons/{t['icon']}", "", loading="eager")
        pulse_items.append(
            f'<a class="cf-pulse-item" href="/cozy-farm-life-simulator/trophies-achievements/#ach-{esc(t["slug"])}">'
            f"{ic}"
            f'<span class="cf-pulse-meta"><strong>{esc(t["name"])}</strong><span>{t["steam_pct"]:.1f}% Steam</span></span>'
            "</a>"
        )

    hero_img = img_tag(
        "/assets/cozy-farm-life-simulator/promo/hero-barn.webp",
        "Cozy Farm Life Simulator red barn with two cows in the doorway, sheep, chickens, windmill, and pumpkins",
        loading="eager",
    )
    feat_trophy_img = img_tag(
        "/assets/cozy-farm-life-simulator/frames/mutated-crops-fertilizer.webp",
        "Nighttime field beds showing glowing red mushrooms and frost-mutated blue pumpkins",
        loading="lazy",
        cls="cf-feature-thumb",
    )
    feat_platform_img = img_tag(
        "/assets/cozy-farm-life-simulator/frames/market-entrance.webp",
        "Stone pathway leading to the Market archway and wooden windmill",
        loading="lazy",
        cls="cf-feature-thumb",
    )

    sys_crops_img = img_tag(
        "/assets/cozy-farm-life-simulator/frames/watering-tomatoes.webp",
        "First-person view holding a green watering can beside rows of staked red tomato plants",
    )
    sys_pets_img = img_tag(
        "/assets/cozy-farm-life-simulator/frames/pet-incubators.webp",
        "Two blue heated pet incubators with one glowing egg under the left lamp and a red egg held in hand",
    )
    sys_cows_img = img_tag(
        "/assets/cozy-farm-life-simulator/frames/cow-barn-feeding.webp",
        "Four dairy cows in barn stalls with progress bars and a green hay bale in hand",
    )

    ic_pet = img_tag("/assets/cozy-farm-life-simulator/icons/pet-caretaker.webp", "")
    ic_milk = img_tag("/assets/cozy-farm-life-simulator/icons/milk-business.webp", "")
    ic_crop = img_tag("/assets/cozy-farm-life-simulator/icons/everything-grows.webp", "")
    ic_tool = img_tag("/assets/cozy-farm-life-simulator/icons/global-supplier.webp", "")

    updates = [p for p in data["pages"] if p["slug"] and not p.get("plain")][:3]
    update_items = "".join(
        f'<li><a href="{route_for(u["slug"])}">{esc(u["h1"])}</a>'
        f'<small>{esc(u["updated"])} · {esc(u["section"])}</small></li>'
        for u in updates
    )

    main_html = f"""<main id="main-content" class="cf-hub-main">
  <section class="cf-hero-band">
    <div class="cf-hero-inner">
      <div class="cf-hero-copy">
        <div class="cf-hero-status">
          <span>PS5 &amp; Steam (Win/Linux)</span>
          <span>·</span>
          <span>{esc(data['steam_price_us'])} Steam / {esc(data['ps5_price_us'])} PS5</span>
          <span>·</span>
          <span class="cf-nowrap">Updated {esc(data['updated'])}</span>
          <span>·</span>
          <span>Unofficial</span>
        </div>
        <h1>{esc(page['h1'])}</h1>
        <p class="cf-hero-lead">Practical farming routes for Own It Interactive's relaxed first-person homestead simulator: filter all {st['trophy_total']} PS5 trophies &amp; {st['steam_ach_total']} Steam achievements, compare Steam vs PS5 pricing, and plan pets, cows, and weather mutations.</p>
        <div class="cf-hero-actions">
          <a class="cf-btn-primary" href="/cozy-farm-life-simulator/trophies-achievements/">All {st['trophy_total']} Trophies &amp; Guide</a>
          <a class="cf-btn-secondary" href="/cozy-farm-life-simulator/ps5-steam-platforms/">PS5 vs Steam Specs</a>
        </div>
      </div>
      <div class="cf-hero-visual">
        <div class="cf-hero-frame">{hero_img}</div>
        <div class="cf-hero-mini-row">
          <div class="cf-hero-stat-pill">
            <strong>{st['rare_count']} Rare Achievements (&lt;10%)</strong>
            <span>Rarest: {esc(st['rarest']['name'])} ({st['rarest']['steam_pct']:.1f}%)</span>
          </div>
          <div class="cf-hero-stat-pill">
            <strong>Single-Player Only</strong>
            <span>PS5 {esc(data['ps5_rating'])} ({data['ps5_rating_count']} ratings) · No Co-Op</span>
          </div>
        </div>
      </div>
    </div>
  </section>

  <div class="cf-hub-container">
    <section class="cf-pulse-strip" aria-labelledby="pulse-heading">
      <div class="cf-pulse-head">
        <h2 id="pulse-heading">Steam Achievement Snapshot ({st['steam_ach_total']} Steam / {st['trophy_total']} PS5 · {esc(data['updated_short'])})</h2>
        <a href="/cozy-farm-life-simulator/trophies-achievements/?filter=rare#trophy-table">Filter all {st['rare_count']} rare achievements</a>
      </div>
      <div class="cf-pulse-grid">{"".join(pulse_items)}</div>
    </section>

    <section class="cf-hub-section" data-hub-entries="true" aria-labelledby="guides-heading">
      <h2 id="guides-heading">Core Cozy Farm Life Simulator Guides</h2>
      <div class="cf-featured-pair">
        <a class="cf-feature-card" href="/cozy-farm-life-simulator/trophies-achievements/">
          <div class="cf-feature-body">
            <span class="cf-feature-kicker">Most Searched · {st['trophy_total']} Entries</span>
            <h3>Trophy &amp; Achievement Tracker</h3>
            <p>Searchable table of all {st['trophy_total']} PS5 trophies &amp; {st['steam_ach_total']} Steam achievements with {esc(data['updated_short'])} unlock rates, Pet Caretaker steps, and the Platinum order.</p>
          </div>
          {feat_trophy_img}
        </a>
        <a class="cf-feature-card cf-accent-forest" href="/cozy-farm-life-simulator/ps5-steam-platforms/">
          <div class="cf-feature-body">
            <span class="cf-feature-kicker">Buying Guide · {st['region_count']} Steam Regions</span>
            <h3>PS5 vs Steam Platforms &amp; Price</h3>
            <p>Compare {esc(data['steam_price_us'])} Steam ({esc(data['steam_sale_us'])} launch sale) vs {esc(data['ps5_price_us'])} PS5, Windows &amp; Linux specs, controller support, and no-demo status.</p>
          </div>
          {feat_platform_img}
        </a>
      </div>
      <div class="cf-task-ledger">
        <a class="cf-task-row" href="/cozy-farm-life-simulator/pets-animals-guide/">
          {ic_pet}
          <span class="cf-task-row-text">
            <strong>Pets, Incubators &amp; Livestock Guide</strong>
            <span>Hatching 10 pets, feeding cycles for Pet Caretaker, chicken egg crates, and dairy cow barns.</span>
          </span>
        </a>
        <a class="cf-task-row" href="/cozy-farm-life-simulator/crops-mutations-beginner-guide/">
          {ic_crop}
          <span class="cf-task-row-text">
            <strong>Beginner Loop, Crops &amp; Weather Mutations</strong>
            <span>First-30-minute order, rain/frost/lightning mutations, plot tools, and unlocking all field beds.</span>
          </span>
        </a>
        <a class="cf-task-row" href="/cozy-farm-life-simulator/trophies-achievements/#pet-caretaker">
          {ic_tool}
          <span class="cf-task-row-text">
            <strong>How to Unlock Pet Caretaker (23.9%)</strong>
            <span>Fastest parallel feeding routine to jump from Hungry Friend (1 feed) to 30 feeds cleanly.</span>
          </span>
        </a>
        <a class="cf-task-row" href="/cozy-farm-life-simulator/pets-animals-guide/#milk-business">
          {ic_milk}
          <span class="cf-task-row-text">
            <strong>Milk Business (20,000 ml) &amp; Egg Business Route</strong>
            <span>Start hay-fed cow stalls early so the rarest 2.1% achievement finishes alongside farm expansion.</span>
          </span>
        </a>
      </div>
    </section>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section class="cf-hub-section" aria-labelledby="updates-heading">
      <h2 id="updates-heading">Latest Guide Updates</h2>
      <ul class="cf-updates-list">{update_items}</ul>
    </section>

    <section class="cf-hub-section" aria-labelledby="systems-heading">
      <h2 id="systems-heading">Explore Every Homestead System</h2>
      <div class="cf-system-grid">
        <article class="cf-system-card">
          {sys_crops_img}
          <div class="cf-system-card-body">
            <h3>Crops, Weather &amp; Field Beds</h3>
            <p>Plant by hand, watch rain, frost, and lightning shifts for mutated yields, and expand into every plot without burning early cash.</p>
            <a href="/cozy-farm-life-simulator/crops-mutations-beginner-guide/">Open Beginner &amp; Crops Guide</a>
          </div>
        </article>
        <article class="cf-system-card">
          {sys_pets_img}
          <div class="cf-system-card-body">
            <h3>Pet Eggs, Feeding &amp; Evolution</h3>
            <p>Use heated farm incubators to hatch companion pets, maintain feeding counts toward 30 feeds, and evolve stronger passive farm bonuses.</p>
            <a href="/cozy-farm-life-simulator/pets-animals-guide/#pet-hatching">Open Pet Hatching &amp; Care Guide</a>
          </div>
        </article>
        <article class="cf-system-card">
          {sys_cows_img}
          <div class="cf-system-card-body">
            <h3>Dairy Cows &amp; Egg Coops</h3>
            <p>Keep barn troughs stocked with hay bales and feed the chicken run regularly to sustain egg sales and the 20,000 ml milk milestone.</p>
            <a href="/cozy-farm-life-simulator/pets-animals-guide/#livestock-production">Open Livestock Production Guide</a>
          </div>
        </article>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section class="cf-hub-section" aria-labelledby="about-game-heading">
      <h2 id="about-game-heading">What Is Cozy Farm Life Simulator?</h2>
      <div class="cf-prose-col">
        <p><strong>Cozy Farm Life Simulator</strong> is a low-pressure, first-person farming sandbox developed by {esc(data['developer'])} (published on PS5 by {esc(data['ps5_publisher'])}). It skips stamina depletion, rent deadlines, and combat in favor of steady crop cultivation, dynamic rain/frost/lightning mutations, chicken and cow upkeep, and evolving helper pets across an open-ended day-night cycle.</p>
        <p>You can grab the PC or Linux/SteamOS edition on the <a href="https://store.steampowered.com/app/5070270/Cozy_Farm_Life_Simulator/" rel="noopener noreferrer" target="_blank">official Steam store page</a> or the console edition on the <a href="https://store.playstation.com/en-us/product/EB2797-PPSA39250_00-0545245991654234" rel="noopener noreferrer" target="_blank">PlayStation Store (PS5)</a>.</p>
      </div>
    </section>

    __HUB_FAQS__
    <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
  </div>
</main>"""

    resolved_faqs = [
        {
            **item,
            "q": fmt(item["q"], st),
            "a": fmt(item["a"], st),
            "link_label": fmt(item["link_label"], st) if item.get("link_label") else "",
        }
        for item in data["hub_faqs"]
    ]

    main_html = main_html.replace("__HUB_FAQS__", render_faq_block(resolved_faqs, "Cozy Farm Life Simulator FAQ"))

    schemas = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "Cozy Farm Life Simulator Guides — Heartopia.Life",
            "url": f"{SITE}/cozy-farm-life-simulator/",
            "inLanguage": "en",
        },
        faq_schema(f"{SITE}/cozy-farm-life-simulator/", resolved_faqs),
    ]
    return render_shell(data, st, page, main_html, schemas=schemas, extra_css=[hub_css], include_ads=True)


def build_trophies(data: dict, st: dict, page: dict) -> str:
    filter_js = f"/assets/cozy-farm-life-simulator/trophies-filter.js?v={asset_ver('assets/cozy-farm-life-simulator/trophies-filter.js')}"
    grade_labels = {
        "platinum": ("Platinum", "cf-tag-plat"),
        "gold": ("Gold", "cf-tag-gold"),
        "silver": ("Silver", "cf-tag-silver"),
        "bronze": ("Bronze", "cf-tag-bronze"),
    }
    cat_labels = {
        "farming": "Farming & Crops",
        "pets": "Pets & Livestock",
        "progression": "Progression & Cash",
        "tools": "Tools & Storage",
    }

    rows = []
    for t in data["trophies"]:
        g_text, g_cls = grade_labels[t["ps5_grade"]]
        pct_attr = "-1" if t["steam_pct"] is None else f"{t['steam_pct']:.1f}"
        pct_cell = "PS5 only" if t["steam_pct"] is None else f"{t['steam_pct']:.1f}%"
        if t["rare"]:
            pct_cell += ' <span class="cf-tag cf-tag-rare">Rare</span>'
        ic = img_tag(f"/assets/cozy-farm-life-simulator/icons/{t['icon']}", "", loading="lazy", cls="cf-ach-icon")
        rows.append(
            f'<tr id="ach-{esc(t["slug"])}" data-slug="{esc(t["slug"])}" data-name="{esc(t["name"])}" '
            f'data-category="{esc(t["category"])}" data-grade="{esc(t["ps5_grade"])}" '
            f'data-rare="{"true" if t["rare"] else "false"}" data-steam-pct="{pct_attr}">'
            f'<td><div class="cf-ach-cell">{ic}<strong>{esc(t["name"])}</strong></div></td>'
            f'<td>{esc(t["desc"])}</td>'
            f'<td><span class="cf-tag {g_cls}">{g_text}</span></td>'
            f'<td>{pct_cell}</td>'
            f'<td>{esc(cat_labels[t["category"]])}</td>'
            f'<td>{esc(t["tip"])}</td>'
            "</tr>"
        )

    fig_mut = img_tag(
        "/assets/cozy-farm-life-simulator/frames/mutated-crops-fertilizer.webp",
        "Nighttime planting beds with red mushrooms, blue frost-mutated pumpkins, and fertilizer packet in hand",
    )
    fig_cow = img_tag(
        "/assets/cozy-farm-life-simulator/frames/cow-barn-feeding.webp",
        "Barn stalls holding four dairy cows with overhead production progress bars and a hay bale in hand",
    )

    faqs = [
        {
            "q": "Are there timed deadlines or chapter lockouts for Cozy Farm Life Simulator trophies?",
            "a": f"The official store listings describe an open-ended sandbox with no fixed endpoint, Save Anytime, and Playable without Timed Input. All {st['steam_ach_total']} base requirements are cumulative farming, animal, tool, and expansion milestones rather than timed campaign objectives.",
        },
        {
            "q": f"Why does PS5 have {st['trophy_total']} trophies while Steam has {st['steam_ach_total']} achievements?",
            "a": f"All {st['steam_ach_total']} gameplay milestones match across both platforms. PlayStation 5 adds the {ordinal(st['trophy_total'])} trophy, Farm Master (Platinum), which unlocks once all {st['steam_ach_total']} base trophies are completed.",
        },
        {
            "q": "How do you trigger Pet Caretaker fastest without waiting on one pet?",
            "a": "Hatch several pet eggs early so multiple companion pets roam your farm together. Each individual feeding counts toward the 30-feed total, cutting idle wait time dramatically.",
        },
    ]

    main_html = f"""<main id="main-content" class="cf-main">
  <nav class="cf-breadcrumb" aria-label="Breadcrumb">
    <a href="/cozy-farm-life-simulator/">Cozy Farm Life Simulator</a>
    <span class="cf-bc-sep-home" aria-hidden="true">›</span>
    <span class="cf-bc-current" aria-current="page">Trophies &amp; Achievements</span>
  </nav>
  <div class="cf-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="cf-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="cf-meta-date">Updated {esc(data['updated'])}</span>
      <span>·</span>
      <span>{st['trophy_total']} PS5 Trophies ({st['plat_count']}P / {st['gold_count']}G / {st['silver_count']}S / {st['bronze_count']}B) &amp; {st['steam_ach_total']} Steam Achievements</span>
    </p>
  </div>

  <div class="cf-answer-box">
    <p><strong>Platinum &amp; 100% summary:</strong> Open-ended farming with no fixed endpoint across {st['trophy_total']} PS5 trophies ({st['steam_ach_total']} Steam achievements). Start cows, incubators, and manual watering early so <strong>{esc(st['rarest']['name'])} ({st['rarest']['steam_pct']:.1f}%)</strong> finishes naturally.</p>
  </div>

  <div class="cf-filter-bar filter-bar" role="region" aria-label="Filter trophies and achievements">
    <div class="cf-filter-field">
      <label for="cf-trophy-search">Search name or requirement</label>
      <input id="cf-trophy-search" type="search" placeholder="e.g. Pet Caretaker, milk, 50 mutated...">
    </div>
    <div class="cf-filter-field">
      <label for="cf-trophy-category">Category</label>
      <select id="cf-trophy-category">
        <option value="all">All Categories ({st['trophy_total']})</option>
        <option value="farming">Farming &amp; Crops</option>
        <option value="pets">Pets &amp; Livestock</option>
        <option value="progression">Progression &amp; Cash</option>
        <option value="tools">Tools &amp; Storage</option>
      </select>
    </div>
    <div class="cf-filter-field">
      <label for="cf-trophy-grade">Grade / Rarity</label>
      <select id="cf-trophy-grade">
        <option value="all">All Grades</option>
        <option value="rare">Rare on Steam (&lt;10%, {st['rare_count']})</option>
        <option value="platinum-gold">Platinum &amp; Gold</option>
        <option value="silver">Silver</option>
        <option value="bronze">Bronze</option>
      </select>
    </div>
    <div class="cf-filter-field">
      <label for="cf-trophy-sort">Sort by</label>
      <select id="cf-trophy-sort">
        <option value="steam-desc">Steam Unlock % (High to Low)</option>
        <option value="steam-asc">Steam Unlock % (Rarest First)</option>
        <option value="grade">PS5 Trophy Grade</option>
        <option value="name">Name (A to Z)</option>
      </select>
    </div>
    <button id="cf-trophy-reset" class="cf-reset-btn" type="button">Reset</button>
  </div>

  <div class="cf-quick-chips" aria-label="Jump to bottleneck achievements">
    <a class="cf-chip-link" href="#ach-pet-caretaker">Pet Caretaker (23.9%)</a>
    <a class="cf-chip-link" href="#ach-milk-business">Milk Business (2.1%)</a>
    <a class="cf-chip-link" href="#ach-full-farm">Full Farm (5.0%)</a>
    <a class="cf-chip-link" href="#ach-animal-kingdom">Animal Kingdom (6.3%)</a>
    <a class="cf-chip-link" href="#ach-water-master">Water Master (6.7%)</a>
    <a class="cf-chip-link" href="#ach-tool-master">Tool Master (7.5%)</a>
  </div>

  <div class="cf-filter-meta">
    <span id="cf-trophy-count" aria-live="polite">Showing {st['trophy_total']} of {st['trophy_total']} PS5 trophies ({st['steam_ach_total']} matching Steam achievements)</span>
    <span>Data: Steam AppID {data['steam_appid']} snapshot ({esc(data['updated'])}); requirement wording normalized</span>
  </div>

  <p class="cf-scroll-hint">Swipe horizontally to inspect trophy grades, Steam unlock percentages, and unlock tips.</p>
  <div id="trophy-table" class="cf-table-wrap">
    <table>
      <thead>
        <tr>
          <th>Trophy / Achievement</th>
          <th>Official Requirement</th>
          <th>PS5 Grade</th>
          <th>Steam %</th>
          <th>Category</th>
          <th>Fastest Route Tip</th>
        </tr>
      </thead>
      <tbody id="cf-trophy-tbody">{"".join(rows)}</tbody>
    </table>
  </div>

  <nav class="toc" aria-label="On this page">
    <a href="#pet-caretaker">Pet Caretaker Guide</a>
    <a href="#rare-trophies">7 Rare Achievements</a>
    <a href="#platinum-roadmap">3-Phase Platinum Route</a>
    <a href="#faq">FAQ</a>
  </nav>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section id="pet-caretaker" class="cf-section">
    <h2>How to Unlock the Pet Caretaker Trophy (23.9%)</h2>
    <div class="cf-prose-col">
      <p>Over half of Steam players feed a pet once for <strong>Hungry Friend (50.4%)</strong>, yet completion drops to <strong>23.9%</strong> for <strong>Pet Caretaker (Feed pets 30 times)</strong>. The bottleneck is waiting on a single pet's hunger cycle instead of hatching a small pack early.</p>
    </div>
    <ol class="cf-steps-ol">
      <li><strong>Hatch your first pet immediately</strong> using an incubator station under the heat lamp to clear <em>First Pet</em> (63.0%).</li>
      <li><strong>Keep hatching toward 10 pets</strong> (<em>Animal Kingdom</em>, 6.3%) so several pets roam your homestead simultaneously and drain hunger in parallel.</li>
      <li><strong>Run a feeding loop between every harvest</strong> rather than only feeding when you remember. Every individual feeding action adds +1 to the 30-feed counter and helps pets grow toward evolved forms.</li>
      <li><strong>Pair feeding with livestock checks</strong> so your trips past the incubator shed also refill chicken feed and cow hay bales. See the <a href="/cozy-farm-life-simulator/pets-animals-guide/">Pets, Chickens &amp; Cows Guide</a> for the full parallel barn loop.</li>
    </ol>
  </section>

  <section id="rare-trophies" class="cf-section">
    <h2>The {st['rare_count']} Rarest Achievements Under 10% (And How to Clear Them)</h2>
    <p class="cf-prose-col">Steam global unlock stats from the <a href="https://steamcommunity.com/achievements/5070270" rel="noopener noreferrer" target="_blank">official Steam Global Achievements page</a> ({esc(data['updated_short'])} snapshot) show where players stall on the road to 100%:</p>
    <div class="cf-grid-2">
      <article class="cf-card">
        <div class="cf-card-head">
          {img_tag('/assets/cozy-farm-life-simulator/icons/milk-business.webp', '', cls='cf-icon-badge')}
          <h3>Milk Business — 2.1% (Sell 20,000 ml of milk)</h3>
        </div>
        <p>By far the longest grind on the list. Purchase cows as soon as your barn cash allows, fill every stall trough with hay bales so cow production gauges stay topped off, and sell collected milk every session instead of deferring dairy until the end.</p>
      </article>
      <article class="cf-card">
        <div class="cf-card-head">
          {img_tag('/assets/cozy-farm-life-simulator/icons/full-farm.webp', '', cls='cf-icon-badge')}
          <h3>Full Farm — 5.0% (Unlock all field beds)</h3>
        </div>
        <p>Requires unlocking every land plot and every individual planting bed inside those plots. Focus your mid-game profits on bed unlocks before luxury purchases so your harvest volume snowballs toward <em>Golden Harvest ($5,000)</em> and the last plot tier.</p>
      </article>
      <article class="cf-card">
        <div class="cf-card-head">
          {img_tag('/assets/cozy-farm-life-simulator/icons/animal-kingdom.webp', '', cls='cf-icon-badge')}
          <h3>Animal Kingdom — 6.3% (Hatch 10 pets from eggs)</h3>
        </div>
        <p>Treat incubators like passive timers: the moment one egg hatches, drop the next egg in. Running multiple hatched pets simultaneously solves both <em>Animal Kingdom</em> and <em>Pet Caretaker</em> on the same timeline.</p>
      </article>
      <article class="cf-card">
        <div class="cf-card-head">
          {img_tag('/assets/cozy-farm-life-simulator/icons/water-master.webp', '', cls='cf-icon-badge')}
          <h3>Water Master (6.7%) &amp; Fertilizer Expert (7.1%)</h3>
        </div>
        <p>Players who switch straight to automated plot tools stop incrementing manual tool counters. Keep using the handheld Watering Can until you hit 70 uses and apply 30 fertilizer packets across active beds before fully automating.</p>
      </article>
      <article class="cf-card">
        <div class="cf-card-head">
          {img_tag('/assets/cozy-farm-life-simulator/icons/tool-master.webp', '', cls='cf-icon-badge')}
          <h3>Tool Master — 7.5% (Install 4 different tools on a plot)</h3>
        </div>
        <p>You must mount four <em>different</em> plot-level tools on the same land plot at once (duplicate copies of the same sprinkler do not count). Pair this with <em>Tool Collector</em> (buy 5 different tools, 14.7%).</p>
      </article>
      <article class="cf-card">
        <div class="cf-card-head">
          {img_tag('/assets/cozy-farm-life-simulator/icons/global-supplier.webp', '', cls='cf-icon-badge')}
          <h3>Global Supplier — 9.6% (Complete 5 global storage goals)</h3>
        </div>
        <p>Check active storage requests before selling at the Market. Funneling requested crops into storage simultaneously clears <em>Stored Goods (50)</em>, <em>Fruit Warehouse (200)</em>, and all five global goals.</p>
      </article>
    </div>
    <figure class="cf-figure">
      {fig_cow}
      <figcaption>Keeping multiple barn cow stalls fed with hay bales is the cleanest way to reach 20,000 ml for Milk Business.</figcaption>
    </figure>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section id="platinum-roadmap" class="cf-section">
    <h2>Fastest 3-Phase Platinum &amp; 100% Route</h2>
    <ol class="cf-steps-ol">
      <li><strong>Phase 1 — Early Setup (Levels 1–4):</strong> Clear <em>First Seed</em>, <em>First Harvest</em>, <em>First Sale</em>, <em>Carrot Farmer (10)</em>, <em>New Field</em>, and <em>New Horizon (Level 4)</em>. Keep watering by hand (for <em>Water Master</em>) and let dynamic weather trigger <em>First Mutation</em>.</li>
      <li><strong>Phase 2 — Parallel Livestock, Storage &amp; Trees:</strong> Buy chickens (<em>Egg Business</em>: 50 eggs) and cows (<em>Milk Business</em>: 20,000 ml) early. Plant fruit trees for <em>Tree Farmer (100 harvests)</em>, bank surplus crops for <em>Stored Goods (50)</em> / <em>Fruit Warehouse (200)</em> / <em>Global Supplier (5 goals)</em>, and keep incubators rotating for <em>Pet Caretaker (30 feeds)</em> and <em>Animal Kingdom (10 pets)</em>.</li>
      <li><strong>Phase 3 — Crop Diversity &amp; Full Expansion:</strong> Buy one packet of every unlocked seed to finish <em>Everything Grows (30 different crops)</em> plus specific crop counts (25 potatoes, 25 strawberries, 10 pumpkins, 10 watermelons). Mount 4 distinct plot tools for <em>Tool Master</em>, finish <em>Fertilizer Expert (30)</em> and <em>Mutation Collector (50)</em>, and unlock every remaining planting bed for <em>Full Farm</em> and Platinum <em>Farm Master</em>.</li>
    </ol>
    <figure class="cf-figure">
      {fig_mut}
      <figcaption>Using fertilizer packets and harvesting across frost and storm cycles accelerates Mutation Collector (50 mutated crops).</figcaption>
    </figure>
    <p class="cf-prose-col">Need the full crop, weather, and bed-expansion loop? Jump to our <a href="/cozy-farm-life-simulator/crops-mutations-beginner-guide/">Beginner, Crops &amp; Weather Mutations Guide</a>.</p>
  </section>

  {render_faq_block(faqs, 'Trophy & Achievement FAQ')}
  {render_related(data, st, page['related'])}
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
</main>"""

    return render_shell(
        data,
        st,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        extra_scripts=[f'<script src="{filter_js}" defer></script>'],
        include_ads=True,
    )


def build_platforms(data: dict, st: dict, page: dict) -> str:
    plat_rows = "".join(
        f"<tr><td><strong>{esc(p['platform'])}</strong></td><td>{esc(p['status'])}</td>"
        f"<td>{esc(p['price'])}</td><td>{esc(p['mode'])}</td><td>{esc(fmt(p['extras'], st))}</td></tr>"
        for p in data["platforms"]
    )
    price_rows = "".join(
        f"<tr><td><strong>{esc(r['region'])}</strong></td><td>{esc(r['base'])}</td>"
        f"<td>{esc(r['launch_sale'])}</td><td>{esc(r['notes'])}</td></tr>"
        for r in data["regional_steam_prices"]
    )
    req_rows = "".join(
        f"<tr><td><strong>{esc(r['tier'])}</strong></td><td>{esc(r['os'])}</td><td>{esc(r['cpu'])}</td>"
        f"<td>{esc(r['ram'])}</td><td>{esc(r['gpu'])}</td><td>{esc(r['storage'])}</td></tr>"
        for r in data["system_requirements"]
    )

    steam_ui_img = img_tag(
        "/assets/cozy-farm-life-simulator/store-ui/steam-store-specs.webp",
        "Official English Steam store page showing $5.99 base price, $4.79 20% introductory offer, Windows and SteamOS icons, partial controller support, and Unknown Steam Deck status",
        loading="eager",
    )
    ps5_ui_img = img_tag(
        "/assets/cozy-farm-life-simulator/store-ui/ps5-store-listing.webp",
        "Official US PlayStation Store page showing Cozy Farm Life Simulator for PS5 at $9.99 USD with 3.58 out of 5 from 24 ratings, offline 1-player support, and DualSense vibration",
    )

    faqs = [
        {
            "q": "Is Cozy Farm Life Simulator on Nintendo Switch, Xbox, iOS, or Android?",
            "a": "No. As of December 23, 2026, Own It Interactive has only released Cozy Farm Life Simulator on PlayStation 5 and Steam (Windows and Linux / SteamOS 3.0). Similarly named mobile apps such as Simple Farming: Cozy Farm Life and Cozy Farm Adventure are unrelated titles by other publishers.",
        },
        {
            "q": "Is Cozy Farm Life Simulator Steam Deck Verified?",
            "a": "No official Steam Deck Verified badge is assigned yet; the Steam store page currently displays Steam Deck Compatibility as Unknown. However, the listing includes native Linux / SteamOS 3.0 system requirements and Partial Controller Support for Xbox and PlayStation controllers.",
        },
        {
            "q": "Can you play Cozy Farm Life Simulator in co-op or crossplay between PS5 and Steam?",
            "a": "No. Steam lists single-player only and the US PlayStation Store specifies 1 player with offline play enabled, with no co-op mode, split-screen, or cross-platform save transfer.",
        },
    ]

    main_html = f"""<main id="main-content" class="cf-main">
  <nav class="cf-breadcrumb" aria-label="Breadcrumb">
    <a href="/cozy-farm-life-simulator/">Cozy Farm Life Simulator</a>
    <span class="cf-bc-sep-home" aria-hidden="true">›</span>
    <span class="cf-bc-current" aria-current="page">PS5 vs Steam Platforms &amp; Price</span>
  </nav>
  <div class="cf-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="cf-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="cf-meta-date">Updated {esc(data['updated'])}</span>
      <span>·</span>
      <span>PS5 ({esc(data['ps5_price_us'])}) vs Steam ({esc(data['steam_price_us'])})</span>
    </p>
  </div>

  <div class="cf-answer-box">
    <p><strong>Direct verdict:</strong> Buy on <strong>Steam ({esc(data['steam_price_us'])} USD; {esc(data['steam_sale_us'])} during the 20% launch discount through {esc(data['steam_sale_ends_utc'])})</strong> if you play on Windows or Linux/SteamOS—it costs $4.00 less than the US PS5 listing ({esc(data['ps5_price_us'])}). Choose <strong>PS5</strong> only if you want couch play with DualSense vibration, PS Portal Premium cloud streaming, or the {st['trophy_total']}-trophy Platinum hunt.</p>
  </div>

  <p class="cf-scroll-hint">Swipe horizontally to compare availability, pricing, and platform features.</p>
  <div class="cf-table-wrap">
    <table>
      <thead>
        <tr><th>Platform</th><th>Status &amp; Launch Date</th><th>US Price</th><th>Multiplayer</th><th>Verified Store Features</th></tr>
      </thead>
      <tbody>{plat_rows}</tbody>
    </table>
  </div>

  <nav class="toc" aria-label="On this page">
    <a href="#pricing">PS5 vs Steam Pricing</a>
    <a href="#features">Controller, Languages &amp; Demo</a>
    <a href="#specs">PC &amp; Linux Specs</a>
    <a href="#worth-buying">Review &amp; Worth Buying?</a>
    <a href="#faq">FAQ</a>
  </nav>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section id="pricing" class="cf-section">
    <h2>Steam Regional Prices vs US PS5 Price</h2>
    <p class="cf-prose-col">PlayStation 5 launched first in the US on {esc(data['ps5_release_date'])} at {esc(data['ps5_price_us'])}, while the Steam edition launched on {esc(data['steam_release_date'])} at {esc(data['steam_price_us'])} USD ($4.00 less). Official store pricing verified directly from the <a href="https://store.steampowered.com/app/5070270/Cozy_Farm_Life_Simulator/" rel="noopener noreferrer" target="_blank">Steam store page</a> and <a href="https://store.playstation.com/en-us/product/EB2797-PPSA39250_00-0545245991654234" rel="noopener noreferrer" target="_blank">US PlayStation Store</a>:</p>
    <div class="cf-table-wrap">
      <table>
        <thead>
          <tr><th>Steam Region</th><th>Base Price</th><th>Launch Sale (Ends {esc(data['steam_sale_ends_utc'])})</th><th>Notes</th></tr>
        </thead>
        <tbody>{price_rows}</tbody>
      </table>
    </div>
    <figure class="cf-figure">
      {steam_ui_img}
      <figcaption>English US Steam store listing confirming $5.99 base price ($4.79 introductory offer), Windows/Linux icons, and Unknown Steam Deck status.</figcaption>
    </figure>
  </section>

  <section id="features" class="cf-section">
    <h2>Controller Support, Languages, Demo &amp; Mobile Disambiguation</h2>
    <div class="cf-grid-2">
      <article class="cf-card">
        <h3>Controller &amp; Accessibility Options</h3>
        <p>Steam lists <strong>Partial Controller Support</strong> for both Xbox and PlayStation (DualShock &amp; DualSense) controllers plus Save Anytime, Custom Volume Controls, Camera Comfort, and Playable without Timed Input. PS5 supports DualSense vibration, Remote Play, adjustable stick sensitivity/inversion, and optional vibration/adaptive-trigger toggles.</p>
      </article>
      <article class="cf-card">
        <h3>No Active Official Demo or Mobile App</h3>
        <p>Neither Steam nor PlayStation lists an active free demo as of {esc(data['updated'])}. Beware mobile store look-alikes such as <em>Simple Farming: Cozy Farm Life</em> or <em>Cozy Farm Adventure</em>—none of them are published by {esc(data['developer'])}.</p>
      </article>
    </div>
    <p class="cf-prose-col"><strong>Interface languages ({st['steam_lang_count']} on Steam / {st['ps5_lang_count']} on PS5):</strong> {esc(', '.join(data['steam_languages']))} (PS5 additionally lists Spanish - Mexico separately).</p>
    <figure class="cf-figure">
      {ps5_ui_img}
      <figcaption>US PlayStation Store listing showing the $9.99 PS5 price, 3.58/5 player rating across 24 ratings, offline 1-player mode, and DualSense support.</figcaption>
    </figure>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section id="specs" class="cf-section">
    <h2>Official Windows &amp; Linux / SteamOS System Requirements</h2>
    <p class="cf-prose-col">Official hardware requirements published on Steam AppID {data['steam_appid']} (exact target frame rates are not stated by the developer):</p>
    <div class="cf-table-wrap">
      <table>
        <thead>
          <tr><th>Target</th><th>OS</th><th>Processor</th><th>Memory</th><th>Graphics</th><th>Storage</th></tr>
        </thead>
        <tbody>{req_rows}</tbody>
      </table>
    </div>
  </section>

  <section id="worth-buying" class="cf-section">
    <h2>Player Reception &amp; Is Cozy Farm Life Simulator Worth Buying?</h2>
    <div class="cf-prose-col">
      <p>On PlayStation 5, Cozy Farm Life Simulator holds a <strong>{esc(data['ps5_rating'])}</strong> global store rating across <strong>{data['ps5_rating_count']} ratings</strong> (Steam currently displays 1 user review, too few for an aggregate Steam score). The game is intentionally narrow and slow-paced: it focuses on hand-tended crops, weather mutations, animal upkeep, and incremental land unlocks rather than town romance or story quests.</p>
      <ul class="cf-bullet-list">
        <li><strong>Buy on Steam ({esc(data['steam_price_us'])}) if:</strong> You want an affordable, stress-free first-person farming loop with zero stamina bars, zero debt timers, Steam Cloud saves, and straightforward achievement milestones.</li>
        <li><strong>Buy on PS5 ({esc(data['ps5_price_us'])}) if:</strong> You specifically want a relaxed PS5 Platinum trophy ({st['trophy_total']} trophies, open-ended sandbox) or DualSense couch play—or wait for a PSN sale closer to the Steam base price.</li>
        <li><strong>Skip if:</strong> You want online co-op with friends, deep NPC romance and dialogue, or Nintendo Switch / mobile portability.</li>
      </ul>
      <p>Ready to plan your Platinum or 100% run? Check the <a href="/cozy-farm-life-simulator/trophies-achievements/">{st['trophy_total']} Trophies &amp; {st['steam_ach_total']} Achievements Tracker</a> next.</p>
    </div>
  </section>

  {render_faq_block(faqs, 'PS5 & Steam Platforms FAQ')}
  {render_related(data, st, page['related'])}
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
</main>"""

    return render_shell(
        data,
        st,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        include_ads=True,
    )


def build_pets_animals(data: dict, st: dict, page: dict) -> str:
    by_slug = {t["slug"]: t for t in data["trophies"]}
    fig_inc = img_tag(
        "/assets/cozy-farm-life-simulator/frames/pet-incubators.webp",
        "Two blue heated farm incubators with one glowing egg under the left lamp and a red egg held in hand",
        loading="eager",
    )
    fig_cow = img_tag(
        "/assets/cozy-farm-life-simulator/frames/cow-barn-feeding.webp",
        "Four dairy cows inside barn stalls with overhead percentage bars and a green hay bale in hand",
    )
    fig_chk = img_tag(
        "/assets/cozy-farm-life-simulator/frames/chicken-pen-trough.webp",
        "Fenced outdoor chicken yard with chickens around a dark feeding trough and the red barn behind",
    )
    fig_egg = img_tag(
        "/assets/cozy-farm-life-simulator/frames/fresh-eggs-coop.webp",
        "Chicken coop labeled Fresh EGGS with an open nesting flap and a wooden crate holding yellow eggs",
    )

    faqs = [
        {
            "q": "What do companion pets actually do in Cozy Farm Life Simulator?",
            "a": "Hatched pets provide passive bonuses around the homestead. Feeding them helps them grow, and completing their unique growth requirements unlocks evolved forms with stronger farm bonuses.",
        },
        {
            "q": "Do chicken eggs count toward hatching pets for Animal Kingdom?",
            "a": "No. Chicken eggs collected from the Fresh EGGS coop crate are farm produce sold for cash and Egg Business (50 eggs). Animal Kingdom (10 pets) specifically requires hatching pet eggs in your farm incubators.",
        },
        {
            "q": "Why is Milk Business the rarest achievement in the game?",
            "a": "Milk Business requires selling 20,000 ml of milk and sits at 2.1% global unlock rate on Steam because many players delay buying multiple dairy cows and keeping their barn stalls supplied with hay bales.",
        },
    ]

    main_html = f"""<main id="main-content" class="cf-main">
  <nav class="cf-breadcrumb" aria-label="Breadcrumb">
    <a href="/cozy-farm-life-simulator/">Cozy Farm Life Simulator</a>
    <span class="cf-bc-sep-home" aria-hidden="true">›</span>
    <span class="cf-bc-current" aria-current="page">Pets, Chickens &amp; Cows Guide</span>
  </nav>
  <div class="cf-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="cf-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="cf-meta-date">Updated {esc(data['updated'])}</span>
      <span>·</span>
      <span>Pet Incubators, Evolution, Chickens &amp; Dairy Cows</span>
    </p>
  </div>

  <div class="cf-answer-box">
    <p><strong>Core routine:</strong> Rotate pet eggs through heated incubators and feed active pets for <strong>Pet Caretaker (30 feeds)</strong>, while keeping chicken troughs and cow hay bales filled for <strong>Egg Business (50)</strong> and <strong>Milk Business (20,000 ml)</strong>.</p>
  </div>

  <p class="cf-scroll-hint">Swipe horizontally to compare pets, chickens, cows, and their milestone targets.</p>
  <div class="cf-table-wrap">
    <table>
      <thead>
        <tr><th>System</th><th>Primary Input</th><th>Output / Farm Benefit</th><th>Linked Trophies &amp; Steam Unlock %</th></tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Companion Pets (Incubators)</strong></td>
          <td>Pet eggs + regular feeding</td>
          <td>Passive farm bonuses; grow &amp; evolve into stronger forms</td>
          <td>First Pet ({by_slug['first-pet']['steam_pct']:.1f}%), Hungry Friend ({by_slug['hungry-friend']['steam_pct']:.1f}%), Pet Caretaker ({by_slug['pet-caretaker']['steam_pct']:.1f}%), Animal Kingdom ({by_slug['animal-kingdom']['steam_pct']:.1f}%)</td>
        </tr>
        <tr>
          <td><strong>Chickens (Outdoor Coop)</strong></td>
          <td>Trough feed in fenced pen</td>
          <td>Steady supply of fresh eggs collected in coop crate</td>
          <td>Egg Business — sell 50 chicken eggs ({by_slug['egg-business']['steam_pct']:.1f}%)</td>
        </tr>
        <tr>
          <td><strong>Dairy Cows (Red Barn Stalls)</strong></td>
          <td>Hay bales placed in barn stalls</td>
          <td>Fresh milk yield tracked by overhead stall gauges</td>
          <td>Milk Business — sell 20,000 ml of milk ({by_slug['milk-business']['steam_pct']:.1f}%, rarest)</td>
        </tr>
      </tbody>
    </table>
  </div>

  <ol class="cf-steps-ol">
    <li><strong>Place your first pet egg into an incubator</strong> under the heat lamp to hatch your starter companion (<em>First Pet</em>, {by_slug['first-pet']['steam_pct']:.1f}%).</li>
    <li><strong>Feed active pets between every crop harvest</strong> to knock out <em>Hungry Friend</em> (1 feed) and steadily climb toward <em>Pet Caretaker</em> (30 feeds) while leveling pets toward evolution.</li>
    <li><strong>Stock the outdoor chicken pen trough</strong> and gather eggs from the <em>Fresh EGGS</em> nesting crate whenever you walk back toward the Market.</li>
    <li><strong>Buy multiple dairy cows early</strong> inside the red barn and refill every stall with hay bales so cow production gauges stay active toward 20,000 ml of milk.</li>
  </ol>

  <nav class="toc" aria-label="On this page">
    <a href="#pet-hatching">Pet Hatching &amp; Evolution</a>
    <a href="#livestock-production">Chickens &amp; Egg Coops</a>
    <a href="#milk-business">Cows &amp; 20,000 ml Milk Route</a>
    <a href="#faq">FAQ</a>
  </nav>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section id="pet-hatching" class="cf-section">
    <h2>Pet Incubators, Feeding Cycles &amp; Evolution</h2>
    <div class="cf-prose-col">
      <p>Unlike barn livestock that produce sellable goods, companion pets act as permanent force multipliers around your farm. The official <a href="https://store.steampowered.com/app/5070270/Cozy_Farm_Life_Simulator/" rel="noopener noreferrer" target="_blank">Cozy Farm Life Simulator Steam page</a> confirms a three-stage pet loop: <strong>hatch</strong> pets from eggs, <strong>feed</strong> them to help them grow, and complete their unique requirements to unlock <strong>evolved forms</strong> with stronger abilities.</p>
      <ul class="cf-bullet-list">
        <li><strong>Use both incubator pads continuously:</strong> Your farm incubator station supports side-by-side heated nests. Keep an egg warming whenever an incubator empties until you cross 10 hatched pets for <em>Animal Kingdom</em>.</li>
        <li><strong>Stack hunger timers for Pet Caretaker:</strong> Feeding one pet 30 times is slow. Running 3–5 active pets at once lets you clear multiple feedings every couple of harvest cycles without idling.</li>
        <li><strong>Check growth requirements before retiring a pet:</strong> Keep feeding high-utility pets rather than spreading food thin across fresh hatchlings if you want evolved passive bonuses active while expanding your final field beds.</li>
      </ul>
    </div>
    <figure class="cf-figure">
      {fig_inc}
      <figcaption>Side-by-side heated farm incubators with a glowing egg inside and another red pet egg ready to load.</figcaption>
    </figure>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section id="livestock-production" class="cf-section">
    <h2>Chickens &amp; Egg Business (Sell 50 Eggs)</h2>
    <div class="cf-prose-col">
      <p>Chickens roam the fenced yard directly beside the red barn. Keep the long floor trough stocked so hens stay fed and lay continuously into the <strong>Fresh EGGS</strong> nesting box.</p>
      <ul class="cf-bullet-list">
        <li><strong>Sweep the egg crate on every Market run:</strong> Eggs collect in the wooden crate directly beneath the open coop flap, making it effortless to grab a full batch on your way up the stone path to sell.</li>
        <li><strong>Do not hoard eggs once you unlock storage:</strong> Storage milestones (<em>Stored Goods</em> / <em>Fruit Warehouse</em>) count crops, while <em>Egg Business</em> specifically requires <strong>selling</strong> 50 chicken eggs.</li>
      </ul>
    </div>
    <div class="cf-grid-2">
      <figure class="cf-figure">
        {fig_chk}
        <figcaption>Fenced chicken yard showing the central feed trough directly outside the red barn entrance.</figcaption>
      </figure>
      <figure class="cf-figure">
        {fig_egg}
        <figcaption>The Fresh EGGS coop crate fills outside the open nesting box for quick collection before Market runs.</figcaption>
      </figure>
    </div>
  </section>

  <section id="milk-business" class="cf-section">
    <h2>Dairy Cows &amp; Fastest Path to Milk Business (20,000 ml)</h2>
    <div class="cf-prose-col">
      <p>Inside the red barn, dairy cows stand in individual gated stalls with floating percentage progress bars overhead. Reaching <strong>20,000 ml of sold milk</strong> is the #1 completion bottleneck on Steam (only <strong>{by_slug['milk-business']['steam_pct']:.1f}%</strong> unlocked).</p>
      <ol class="cf-steps-ol">
        <li><strong>Fill all barn cow stalls early:</strong> One cow alone stretches 20,000 ml into an unnecessary late-game wait. Expand your herd as soon as mid-game mutated crops cover cow and hay costs.</li>
        <li><strong>Carry hay bales straight to empty stall racks:</strong> Watch the overhead percentage gauges—an unfed stall stalls at 0.0% while fed cows push to 100.0% for collection.</li>
        <li><strong>Sell milk every cycle:</strong> Milk counts toward <em>Milk Business</em> when sold, and the steady payouts help fund the most expensive final field beds for <em>Full Farm</em> (5.0%).</li>
      </ol>
      <p>Track every animal and pet milestone alongside crop achievements in our <a href="/cozy-farm-life-simulator/trophies-achievements/?cat=pets#trophy-table">filtered Pets &amp; Livestock Trophy Table</a>.</p>
    </div>
    <figure class="cf-figure">
      {fig_cow}
      <figcaption>Barn interior with four cow stalls, overhead production gauges (100.0% ready vs 0.0% waiting), and a green hay bale held in hand.</figcaption>
    </figure>
  </section>

  {render_faq_block(faqs, 'Pets & Livestock FAQ')}
  {render_related(data, st, page['related'])}
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
</main>"""

    return render_shell(
        data,
        st,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        include_ads=True,
    )


def build_beginner_crops(data: dict, st: dict, page: dict) -> str:
    fig_water = img_tag(
        "/assets/cozy-farm-life-simulator/frames/watering-tomatoes.webp",
        "First-person view holding a green watering can beside rows of staked red tomato plants",
        loading="eager",
    )
    fig_mut = img_tag(
        "/assets/cozy-farm-life-simulator/frames/mutated-crops-fertilizer.webp",
        "Nighttime beds with glowing red mushrooms and frost-blue mutated pumpkins while holding green fertilizer",
    )
    fig_spray = img_tag(
        "/assets/cozy-farm-life-simulator/frames/greenhouse-sprayer.webp",
        "Inside the glass greenhouse holding an orange crop sprayer with manual garden tools leaning against the wall",
    )
    fig_seedling = img_tag(
        "/assets/cozy-farm-life-simulator/frames/seedling-greenhouse.webp",
        "Three raised wooden seedling boxes glowing bright green inside a covered tunnel greenhouse with a storage crate",
    )
    fig_market = img_tag(
        "/assets/cozy-farm-life-simulator/frames/market-entrance.webp",
        "Stone path climbing toward the wooden Market entrance sign and farm windmill",
    )

    faqs = [
        {
            "q": "What causes crop mutations in Cozy Farm Life Simulator?",
            "a": "Dynamic weather events—specifically rain, frost, and lightning—can trigger rare high-value mutations alongside natural crop size variations. Specialized plot tools and certain companion pets further improve mutation odds.",
        },
        {
            "q": "Should you sell every harvest or store crops in storage?",
            "a": "Sell your earliest harvests to buy more field beds and starter tools, then divert surplus fast crops into storage to finish Stored Goods (50 crops), Fruit Warehouse (200 crops), and 5 Global Storage Goals for Global Supplier.",
        },
        {
            "q": "Is there a time limit, energy bar, or debt penalty in Cozy Farm Life Simulator?",
            "a": "No. Both the Steam and PlayStation listings confirm the game has no fixed endpoint and lets you expand beds, tend animals, and farm at your own pace without stamina or debt penalties.",
        },
    ]

    main_html = f"""<main id="main-content" class="cf-main">
  <nav class="cf-breadcrumb" aria-label="Breadcrumb">
    <a href="/cozy-farm-life-simulator/">Cozy Farm Life Simulator</a>
    <span class="cf-bc-sep-home" aria-hidden="true">›</span>
    <span class="cf-bc-current" aria-current="page">Beginner, Crops &amp; Mutations</span>
  </nav>
  <div class="cf-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="cf-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="cf-meta-date">Updated {esc(data['updated'])}</span>
      <span>·</span>
      <span>First 30 Minutes, Weather Mutations, Tools &amp; Expansion</span>
    </p>
  </div>

  <div class="cf-answer-box">
    <p><strong>First-30-minute priority:</strong> Reinvest early Market sales into planting beds first, water and fertilize by hand for tool milestones, leave beds planted through rain/frost/lightning for mutations, and plant every newly unlocked seed type.</p>
  </div>

  <p class="cf-scroll-hint">Swipe horizontally to inspect the priority crop milestones.</p>
  <div id="crop-milestones" class="cf-table-wrap">
    <table>
      <thead>
        <tr><th>Target Crop / Category</th><th>Required Volume</th><th>Linked Achievement</th><th>Recommended Timing</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>Carrots</strong></td><td>10 harvested</td><td>Carrot Farmer (86.9%)</td><td>Opening 10 minutes on starter beds</td></tr>
        <tr><td><strong>Potatoes</strong></td><td>25 harvested</td><td>Potato Farmer (28.1%)</td><td>Early-mid leveling alongside extra beds</td></tr>
        <tr><td><strong>Strawberries</strong></td><td>25 harvested</td><td>Strawberry Farmer (44.1%)</td><td>Mid-game multi-fruit cash &amp; storage filler</td></tr>
        <tr><td><strong>Fruit Trees</strong></td><td>100 tree harvests</td><td>Tree Farmer (21.4%)</td><td>Plant trees early so recurring yields add up passively</td></tr>
        <tr><td><strong>Pumpkins</strong></td><td>10 harvested</td><td>Pumpkin Farmer (18.4%)</td><td>Mid-to-late beds; great target during frost weather</td></tr>
        <tr><td><strong>Watermelons</strong></td><td>10 harvested</td><td>Watermelon Farmer (10.0%)</td><td>Late-game unlocked beds paired with fertilizer</td></tr>
        <tr><td><strong>All Crop Varieties</strong></td><td>30 different types</td><td>Everything Grows (10.9%)</td><td>Plant at least 1 batch of every newly unlocked seed</td></tr>
      </tbody>
    </table>
  </div>

  <ol id="first-30-minutes" class="cf-steps-ol">
    <li><strong>Plant full starter rows:</strong> Fill starter beds with fast seeds (including 10 carrots for <em>Carrot Farmer</em>).</li>
    <li><strong>Water manually every cycle:</strong> Keep pouring with the Watering Can toward <em>Water Master</em> (70 uses).</li>
    <li><strong>Buy an extra bed first:</strong> Sell early produce at the Market and unlock <em>New Field</em> before side tools.</li>
    <li><strong>Farm across weather shifts:</strong> Let rain, frost, and lightning mutate crops toward <em>Mutation Collector</em> (50).</li>
    <li><strong>Reach Farm Level 4 (<em>New Horizon</em>):</strong> Unlock mid-tier seeds and start planting all 30 varieties.</li>
    <li><strong>Start pets &amp; cows early:</strong> Launch incubators and dairy stalls alongside crops (<a href="/cozy-farm-life-simulator/pets-animals-guide/">Pets &amp; Livestock Guide</a>).</li>
  </ol>

  <nav class="toc" aria-label="On this page">
    <a href="#crop-milestones">Priority Crop Milestones</a>
    <a href="#first-30-minutes">First 30 Minutes</a>
    <a href="#weather-mutations">Weather &amp; Mutations</a>
    <a href="#tools-expansion">Tools, Storage &amp; Plots</a>
    <a href="#mistakes">Common Beginner Mistakes</a>
    <a href="#faq">FAQ</a>
  </nav>

  <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

  <section id="farming-loop" class="cf-section">
    <h2>Core Crop Loop &amp; Harvest Pacing</h2>
    <p class="cf-prose-col">Even if you prefer sticking to one high-margin crop for cash, progressing efficiently across your <a href="https://store.steampowered.com/app/5070270/Cozy_Farm_Life_Simulator/" rel="noopener noreferrer" target="_blank">Cozy Farm Life Simulator</a> farm means balancing fast starter cash with the seven milestone categories in the table above.</p>
    <figure class="cf-figure">
      {fig_water}
      <figcaption>Staked tomato beds and the handheld green watering can during the core first-person farming loop.</figcaption>
    </figure>
  </section>

  <section id="weather-mutations" class="cf-section">
    <h2>Dynamic Weather &amp; High-Value Crop Mutations</h2>
    <div class="cf-prose-col">
      <p>The game's full day-and-night cycle pairs with changing weather—specifically <strong>rain</strong>, <strong>frost</strong>, and <strong>lightning</strong>. Weather does two things: it modifies growth speed or puts vulnerable plants at risk, and it produces rare <strong>mutated crops</strong> and larger crop sizes that sell far above standard base produce.</p>
      <ul class="cf-bullet-list">
        <li><strong>Watch incoming weather before harvesting:</strong> If rain, frost, or a storm rolls in over a mature bed, letting the weather event roll over your crops gives you extra mutation chances toward <em>Mutation Collector (50 mutated crops)</em>.</li>
        <li><strong>Use protective and mutation-boosting plot tools:</strong> Specialized equipment lets you speed growth, shield sensitive plants from harsh conditions, and increase mutation odds on high-value plots.</li>
        <li><strong>Apply fertilizer packets consistently:</strong> Fertilizer improves bed output and progresses <em>Fertilizer Expert (30 uses, 7.1%)</em>, one of the seven rarest Steam achievements.</li>
      </ul>
    </div>
    <figure class="cf-figure">
      {fig_mut}
      <figcaption>Nighttime field beds showing glowing red mushrooms, frost-blue mutated pumpkins, and a handheld fertilizer packet.</figcaption>
    </figure>
  </section>

  <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

  <section id="tools-expansion" class="cf-section">
    <h2>Equipment, Greenhouse Tools, Storage &amp; Plot Expansion</h2>
    <div class="cf-prose-col">
      <p>Once your starter plot is full, balance spending across three lanes so no late-game milestone falls behind:</p>
      <ul class="cf-bullet-list">
        <li><strong>Land &amp; Field Beds (<em>Full Farm</em>, 5.0%):</strong> Expanding into new land plots and unlocking every bed inside them is the single biggest driver of hourly income and XP.</li>
        <li><strong>5 Different Tools &amp; 4 Tools on One Plot:</strong> Buy five distinct tools over time (<em>Tool Collector</em>, 14.7%) and install four <em>different</em> plot-mounted tools onto a single land plot at the same time to unlock <em>Tool Master</em> (7.5%).</li>
        <li><strong>Storage &amp; Global Storage Goals:</strong> Route surplus crops into storage until you hit 50 stored crops (<em>Stored Goods</em>), 200 stored crops (<em>Fruit Warehouse</em>), and 5 completed global storage goals (<em>Global Supplier</em>, 9.6%).</li>
      </ul>
    </div>
    <div class="cf-grid-2">
      <figure class="cf-figure">
        {fig_spray}
        <figcaption>Greenhouse interior showing the orange handheld sprayer and farm tools stored along the glass wall.</figcaption>
      </figure>
      <figure class="cf-figure">
        {fig_seedling}
        <figcaption>Covered seedling tunnel with three illuminated planter boxes and a wooden harvest crate.</figcaption>
      </figure>
    </div>
    <figure class="cf-figure">
      {fig_market}
      <figcaption>The stone walkway leading up to the Market stand where you sell crops, eggs, and milk.</figcaption>
    </figure>
  </section>

  <section id="mistakes" class="cf-section">
    <h2>5 Common Beginner Mistakes to Avoid</h2>
    <ol class="cf-steps-ol">
      <li><strong>Skipping new seed varieties as they unlock:</strong> Ignoring low-margin seeds forces tedious backtracking later for <em>Everything Grows (30 different crop types)</em>.</li>
      <li><strong>Dropping the handheld Watering Can too early:</strong> Switching purely to automated tools before 70 manual pours stalls <em>Water Master (6.7%)</em>.</li>
      <li><strong>Selling 100% of crops without checking storage goals:</strong> Always inspect active global storage goals before walking to the Market stand.</li>
      <li><strong>Waiting until endgame to buy cows and hatch pets:</strong> Both <em>Milk Business (20,000 ml)</em> and <em>Pet Caretaker (30 feeds)</em> are time-gated passive loops—start them mid-game.</li>
      <li><strong>Assuming duplicate plot tools unlock Tool Master:</strong> The requirement specifically asks for four <em>different</em> tools installed on one plot.</li>
    </ol>
    <p class="cf-prose-col">See the full checklist of all {st['trophy_total']} milestones on our <a href="/cozy-farm-life-simulator/trophies-achievements/">Trophies &amp; Achievements Database</a>.</p>
  </section>

  {render_faq_block(faqs, 'Beginner & Crops FAQ')}
  {render_related(data, st, page['related'])}
  <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
</main>"""

    return render_shell(
        data,
        st,
        page,
        main_html,
        schemas=[breadcrumb_schema(page), faq_schema(SITE + route_for(page["slug"]), faqs)],
        include_ads=True,
    )


def build_about(data: dict, st: dict, page: dict) -> str:
    main_html = f"""<main id="main-content" class="cf-main">
  <div class="cf-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="cf-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="cf-meta-date">Updated {esc(data['updated'])}</span>
      <span>·</span>
      <span>Unofficial Fan Section</span>
    </p>
  </div>
  <section class="cf-section">
    <h2>Scope &amp; Independence</h2>
    <div class="cf-prose-col">
      <p>The Cozy Farm Life Simulator section on Heartopia.Life is an unofficial fan guide dedicated to the first-person farming simulator developed by {esc(data['developer'])} (published on PlayStation 5 by {esc(data['ps5_publisher'])}). We are not affiliated with, endorsed by, or sponsored by the developer, Valve, or Sony Interactive Entertainment.</p>
      <p>This section covers {st['guide_count']} core topic areas: our searchable {st['trophy_total']}-trophy / {st['steam_ach_total']}-achievement tracker, PS5 vs Steam pricing and system requirements, companion pet hatching and dairy/poultry production, and beginner crop, weather mutation, and plot expansion routes.</p>
    </div>
  </section>
  <section class="cf-section">
    <h2>How Information Is Verified</h2>
    <div class="cf-prose-col">
      <p>Storefront pricing, release dates, supported languages, hardware requirements, and platform features are checked directly against the official Steam store API/page (AppID {data['steam_appid']}) and the US PlayStation Store product page. Achievement names, descriptions, icons, and global completion percentages come from Steam's public achievement statistics as of {esc(data['updated'])}.</p>
      <p>Unconfirmed values from older level-capped demo builds are excluded from our main tables so players do not rely on outdated demo limits when planning full-game progression. If an update changes pricing, trophy rules, or platform support, please send details through our <a href="/cozy-farm-life-simulator/contact/">Contact page</a>.</p>
    </div>
  </section>
</main>"""
    return render_shell(data, st, page, main_html, schemas=[], include_ads=False)


def build_contact(data: dict, st: dict, page: dict) -> str:
    email = data["contact_email"]
    main_html = f"""<main id="main-content" class="cf-main">
  <div class="cf-page-head">
    <h1>{esc(page['h1'])}</h1>
    <p class="cf-meta-line">
      <span>Heartopia.Life</span>
      <span>·</span>
      <span class="cf-meta-date">Updated {esc(data['updated'])}</span>
      <span>·</span>
      <span>Corrections &amp; Updates</span>
    </p>
  </div>
  <section class="cf-section">
    <h2>How to Reach the Editorial Team</h2>
    <div class="cf-prose-col">
      <p>Spotted a changed Steam or PlayStation Store price, a newly released platform port, a trophy description update, or a broken page link in our Cozy Farm Life Simulator section? Email us at <a href="mailto:{esc(email)}">{esc(email)}</a>.</p>
      <p>To help us verify updates quickly, include the page URL, your platform (PS5, Windows, or Linux / SteamOS), and a brief note describing what changed in the current game build.</p>
      <p>For site-wide data and analytics disclosures covering this section, review our <a href="/privacy/#cozy-farm-life-simulator">Privacy Policy notice</a>.</p>
    </div>
  </section>
</main>"""
    return render_shell(data, st, page, main_html, schemas=[], include_ads=False)


def update_root_more_games(data: dict, st: dict) -> None:
    idx_path = ROOT / "index.html"
    raw_bytes = idx_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")

    card = (
        '<!-- COZY FARM CARD --><a href="/cozy-farm-life-simulator/" '
        'class="card-hover flex items-center gap-4 rounded-xl bg-white p-4 border border-cozy-peach/30">'
        '<img src="/assets/cozy-farm-life-simulator/promo/hero-barn.webp" '
        'alt="Cozy Farm Life Simulator red barn and pumpkin farm" width="120" height="68" loading="lazy" '
        'class="shrink-0" style="width:120px;height:68px;object-fit:cover;border-radius:8px">'
        f'<span class="min-w-0"><strong class="block text-cozy-bark">{esc(data["name"])}</strong>'
        f'<span class="block text-sm text-cozy-wood mt-1">{st["trophy_total"]} trophies &amp; achievements, PS5 vs Steam price, pets &amp; mutations</span></span></a>'
        "<!-- END COZY FARM CARD -->"
    )

    pat = re.compile(r"<!-- COZY FARM CARD -->[\s\S]*?<!-- END COZY FARM CARD -->")
    if pat.search(text):
        new_text, count = pat.subn(card, text, count=1)
        if count != 1:
            raise RuntimeError("Failed to update existing COZY FARM CARD in index.html")
    else:
        anchor = "</div></div></section><!-- END LOFTIA RECOMMENDATION -->"
        if anchor not in text:
            anchor = "</section><!-- END LOFTIA RECOMMENDATION -->"
        if anchor not in text:
            raise RuntimeError("Missing #more-games anchor in index.html")
        new_text = text.replace(anchor, card + anchor, 1)

    if new_text != text:
        idx_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def update_privacy_notice(data: dict) -> None:
    priv_path = ROOT / "privacy/index.html"
    raw_bytes = priv_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")

    section = (
        '            <section id="cozy-farm-life-simulator" class="mt-8">\n'
        '                <h2 class="font-display text-xl font-bold mb-3">16. Cozy Farm Life Simulator Section Privacy Notice</h2>\n'
        '                <p class="text-cozy-wood leading-relaxed">\n'
        '                    Pages under <code>/cozy-farm-life-simulator/</code> operate under this same Heartopia.Life Privacy Policy, including Cloudflare hosting/performance telemetry, Google Analytics (GA4), self-hosted Umami analytics, and NitroPay advertising on regular guide pages. The Cozy Farm Life Simulator About and Contact pages (<code>/cozy-farm-life-simulator/about/</code> and <code>/cozy-farm-life-simulator/contact/</code>) do not load advertising scripts, and the trophy/achievement search and category filters run locally in your browser without transmitting personal data.\n'
        "                </p>\n"
        "            </section>"
    )

    pat = re.compile(r'            <section id="cozy-farm-life-simulator"[\s\S]*?</section>')
    if pat.search(text):
        new_text, count = pat.subn(section, text, count=1)
        if count != 1:
            raise RuntimeError("Failed to update cozy-farm-life-simulator privacy section")
    else:
        anchor_re = re.compile(r'(<section id="cozy-game-restoration"[\s\S]*?</section>)')
        m = anchor_re.search(text)
        if not m:
            raise RuntimeError("Missing petit-planet section anchor in privacy/index.html")
        new_text = text[: m.end()] + "\n\n" + section + text[m.end() :]

    if new_text != text:
        priv_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def update_sitemap(data: dict) -> None:
    sm_path = ROOT / "sitemap.xml"
    raw_bytes = sm_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    text = raw_bytes.decode("utf-8").replace("\r\n", "\n")

    # In-place order-preserving rewrite with monotonic lastmod preservation (00 §0.2 #9).
    cfls_re = re.compile(
        r"[ \t]*<url>\s*<loc>(https://heartopia\.life/cozy-farm-life-simulator/[^<]*)</loc>[\s\S]*?</url>[ \t]*\n?",
        re.M,
    )
    existing_lastmod: dict[str, str] = {}
    for m in cfls_re.finditer(text):
        lm_m = re.search(r"<lastmod>(\d{4}-\d{2}-\d{2})</lastmod>", m.group(0))
        if lm_m:
            existing_lastmod[m.group(1)] = lm_m.group(1)

    entries = []
    for p in data["pages"]:
        loc = SITE + route_for(p["slug"])
        prio = "0.8" if p["slug"] == "" else ("0.5" if p.get("plain") else "0.7")
        freq = "weekly" if not p.get("plain") else "monthly"
        lastmod = max(p["updated"], existing_lastmod.get(loc, ""))
        entries.append(
            f"  <url>\n"
            f"    <loc>{loc}</loc>\n"
            f"    <lastmod>{lastmod}</lastmod>\n"
            f"    <changefreq>{freq}</changefreq>\n"
            f"    <priority>{prio}</priority>\n"
            f"  </url>\n"
        )
    block = "".join(entries)
    first_match = cfls_re.search(text)
    if first_match:
        placeholder = "__CFLS_SITEMAP_SLOT__"
        new_text = cfls_re.sub(placeholder, text, count=1)
        new_text = cfls_re.sub("", new_text)
        new_text = new_text.replace(placeholder, block, 1)
    else:
        if "</urlset>" not in text:
            raise RuntimeError("Missing </urlset> in sitemap.xml")
        new_text = text.replace("</urlset>", block + "</urlset>", 1)
    if new_text != text:
        sm_path.write_bytes(new_text.replace("\n", eol).encode("utf-8"))


def build_all(data: dict) -> dict[str, str]:
    st = compute_stats(data)
    builders = {
        "": build_hub,
        "trophies-achievements": build_trophies,
        "ps5-steam-platforms": build_platforms,
        "pets-animals-guide": build_pets_animals,
        "crops-mutations-beginner-guide": build_beginner_crops,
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
    """In-memory mutation test proving dynamic counts propagate across pages, metadata, FAQs, footer, and JS."""
    base_pages = build_all(DATA)
    mutated = copy.deepcopy(DATA)
    mutated["trophies"] = [t for t in mutated["trophies"] if t["slug"] != "carrot-farmer"]
    mut_pages = build_all(mutated)

    checks = [
        ("trophies-achievements", "Showing 31 of 31 PS5 trophies (30 matching Steam achievements)", "Showing 30 of 30 PS5 trophies (29 matching Steam achievements)"),
        ("trophies-achievements", "Trophy &amp; Achievement Guide (31)", "Trophy &amp; Achievement Guide (30)"),
        ("trophies-achievements", "Filter all 31 PS5 trophies and 30 Steam achievements", "Filter all 30 PS5 trophies and 29 Steam achievements"),
        ("trophies-achievements", "Why does PS5 have 31 trophies while Steam has 30 achievements?", "Why does PS5 have 30 trophies while Steam has 29 achievements?"),
        ("trophies-achievements", "adds the 31st trophy, Farm Master (Platinum)", "adds the 30th trophy, Farm Master (Platinum)"),
        ("", "All 31 Trophies &amp; Guide", "All 30 Trophies &amp; Guide"),
        ("", "31 trophies &amp; 30 achievements tracker", "30 trophies &amp; 29 achievements tracker"),
        ("", "Track all 31 PS5 trophies and 30 Steam achievements", "Track all 30 PS5 trophies and 29 Steam achievements"),
        ("ps5-steam-platforms", "30 achievements, Steam Cloud", "29 achievements, Steam Cloud"),
        ("ps5-steam-platforms", "the 31-trophy Platinum hunt", "the 30-trophy Platinum hunt"),
        ("ps5-steam-platforms", "31 Trophies &amp; 30 Achievements Tracker", "30 Trophies &amp; 29 Achievements Tracker"),
    ]
    for slug, base_tok, mut_tok in checks:
        if base_tok not in base_pages[slug]:
            raise RuntimeError(f"Self-test failed: base token missing on '{slug}': {base_tok}")
        if mut_tok not in mut_pages[slug]:
            raise RuntimeError(f"Self-test failed: mutated token missing on '{slug}': {mut_tok}")
    if "30st" in mut_pages["trophies-achievements"]:
        raise RuntimeError("Self-test failed: malformed ordinal '30st' found in mutated trophies page")
    if "31-trophy" in mut_pages["ps5-steam-platforms"] or "31 Trophies" in mut_pages["ps5-steam-platforms"]:
        raise RuntimeError("Self-test failed: stale 31 count leaked into mutated platform page")

    filter_src = (ROOT / "assets/cozy-farm-life-simulator/trophies-filter.js").read_text(encoding="utf-8")
    if "(30 matching Steam achievements)" in filter_src or "steamTotal" not in filter_src:
        raise RuntimeError("Self-test failed: trophies-filter.js still hardcodes Steam achievement count")
    print("PASS build_cozy_farm_life_simulator --self-test (11 HTML mutation assertions + ordinal + JS dynamic count verified)")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return

    st = compute_stats(DATA)
    outputs = build_all(DATA)
    for slug, out_html in outputs.items():
        target = ROOT / "cozy-farm-life-simulator" / (f"{slug}/index.html" if slug else "index.html")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(out_html.encode("utf-8"))

    update_root_more_games(DATA, st)
    update_privacy_notice(DATA)
    update_sitemap(DATA)
    print(
        f"Built {len(outputs)} Cozy Farm Life Simulator pages "
        f"({st['trophy_total']} PS5 trophies / {st['steam_ach_total']} Steam achievements / {st['rare_count']} rare, "
        f"{st['region_count']} Steam regions, {st['steam_lang_count']}/{st['ps5_lang_count']} languages) "
        "and synced More games + Privacy + sitemap."
    )


if __name__ == "__main__":
    main()
