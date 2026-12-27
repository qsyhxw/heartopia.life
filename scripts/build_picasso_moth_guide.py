#!/usr/bin/env python3
"""Build Heartopia Picasso Moth Location & Whimsy Business Wave Insects guide (/guides/picasso-moth/) — stdlib only."""
import argparse
import copy
import html as html_lib
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "picasso-moth-guide.json"
REF_HTML = ROOT / "beginner-guide" / "index.html"
DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")


def esc(val: str) -> str:
    return html_lib.escape(str(val), quote=True)


def webp_dimensions(path: Path) -> tuple[int, int]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing required image: {path}")
    b = path.read_bytes()
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        raise ValueError(f"Expected WebP image: {path}")
    chunk = b[12:16]
    if chunk == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if chunk == b"VP8 ":
        return struct.unpack("<H", b[26:28])[0] & 0x3FFF, struct.unpack("<H", b[28:30])[0] & 0x3FFF
    if chunk == b"VP8L":
        bits = struct.unpack("<I", b[21:25])[0]
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    raise ValueError(f"Unknown WebP chunk {chunk!r} in {path}")


def json_ld_dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2).replace("<", "\\u003c")


def extract_shell_blocks(ref_html: str) -> dict:
    """Explicitly whitelist-extract Umami, GA4, Tailwind, and NitroPay blocks from beginner-guide/index.html."""
    umami = re.search(r'<script defer src="https://stats\.megabonk\.org/script\.js"[^>]*></script>', ref_html)
    ga4 = re.search(
        r'<script async src="https://www\.googletagmanager\.com/gtag/js\?id=G-FRJ91G3VRR"></script>\s*<script>[\s\S]*?G-FRJ91G3VRR[\s\S]*?</script>',
        ref_html,
    )
    tailwind = re.search(
        r'<script src="https://cdn\.tailwindcss\.com"></script>\s*<script>[\s\S]*?tailwind\.config[\s\S]*?</script>',
        ref_html,
    )
    nitro_head = re.search(
        r'<script data-cfasync="false">window\.nitroAds=[\s\S]*?</script>\s*<script data-cfasync="false" async src="https://s\.nitropay\.com/ads-2368\.js"></script>',
        ref_html,
    )
    nitro_units = re.search(
        r'<script>\s*if\s*\(\s*window\[\'nitroAds\'\]\s*\)\s*\{[\s\S]*?</script>',
        ref_html,
    )
    missing = [
        name
        for name, m in (
            ("umami", umami),
            ("ga4", ga4),
            ("tailwind", tailwind),
            ("nitro_head", nitro_head),
            ("nitro_units", nitro_units),
        )
        if not m
    ]
    if missing:
        raise RuntimeError(f"Failed to extract whitelisted shell blocks from beginner-guide/index.html: {missing}")
    return {
        "umami": umami.group(0),
        "ga4": ga4.group(0),
        "tailwind": tailwind.group(0),
        "nitro_head": nitro_head.group(0),
        "nitro_units": nitro_units.group(0),
    }


def build_json_ld(data: dict) -> dict:
    canonical = "https://heartopia.life" + data["route"]
    hero_url = "https://heartopia.life" + data["heroImage"]
    faq_entities = [
        {
            "@type": "Question",
            "name": item["q"],
            "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
        }
        for item in data["faqs"]
    ]
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": canonical,
                "url": canonical,
                "name": data["title"],
                "description": data["description"],
                "isPartOf": {"@type": "WebSite", "name": "Heartopia.Life", "url": "https://heartopia.life/"},
            },
            {
                "@type": "Article",
                "headline": data["h1"],
                "description": data["description"],
                "image": hero_url,
                "author": {"@type": "Organization", "name": "Heartopia.Life"},
                "publisher": {
                    "@type": "Organization",
                    "name": "Heartopia.Life",
                    "logo": {"@type": "ImageObject", "url": "https://heartopia.life/favicon-96x96.png"},
                },
                "datePublished": data["updated"],
                "dateModified": data["updated"],
                "mainEntityOfPage": canonical,
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://heartopia.life/"},
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": data["breadcrumbParent"],
                        "item": "https://heartopia.life" + data["breadcrumbParentHref"],
                    },
                    {"@type": "ListItem", "position": 3, "name": data["breadcrumbCurrent"], "item": canonical},
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": faq_entities,
            },
        ],
    }


def render_page(data: dict, shell: dict, root: Path = ROOT) -> str:
    canonical = "https://heartopia.life" + data["route"]
    hero_url = "https://heartopia.life" + data["heroImage"]

    w_hero, h_hero = webp_dimensions(root / data["heroImage"].lstrip("/"))
    w_catch, h_catch = webp_dimensions(root / data["catchImage"].lstrip("/"))
    w_story, h_story = webp_dimensions(root / data["storyImage"].lstrip("/"))
    w_coll, h_coll = webp_dimensions(root / data["collectionImage"].lstrip("/"))

    whimsy_count = len(data["whimsyInsects"])
    star_count = len(data["starValues"])
    comp_count = len(data["comparisonRows"])
    faq_count = len(data["faqs"])

    facts_html = "".join(
        f'<div class="bg-cozy-cream rounded-xl p-3 border border-cozy-peach/60">'
        f'<div class="text-xs font-semibold text-cozy-wood">{esc(f["label"])}</div>'
        f'<div class="text-sm font-bold text-cozy-bark mt-0.5">{esc(f["value"])}</div></div>'
        for f in data["quickFacts"]
    )

    steps_html = "".join(
        f'<li class="bg-cozy-cream rounded-xl p-4 border border-cozy-peach/60">'
        f'<h3 class="font-bold text-base text-cozy-bark mb-1">{idx}. {esc(step["title"])}</h3>'
        f'<p class="text-sm text-cozy-wood leading-relaxed">{esc(step["body"])}</p></li>'
        for idx, step in enumerate(data["routeSteps"], start=1)
    )

    star_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(r["stars"])}</td>'
        f'<td>{int(r["gold"])} Gold</td><td>{int(r["tokens"])} Fashionwave Tokens</td></tr>'
        for r in data["starValues"]
    )

    whimsy_rows_list = []
    for ins in data["whimsyInsects"]:
        iw, ih = webp_dimensions(root / ins["icon"].lstrip("/"))
        whimsy_rows_list.append(
            f'<tr>'
            f'<td class="font-semibold text-cozy-bark"><span class="inline-flex items-center gap-2.5">'
            f'<img src="{esc(ins["icon"])}" alt="" width="{iw}" height="{ih}" loading="lazy" class="insect-icon">'
            f'<span>{esc(ins["name"])}</span></span></td>'
            f'<td>{esc(ins["location"])}</td>'
            f'<td>{esc(ins["level"])}</td>'
            f'<td>{esc(ins["unlock"])}</td>'
            f'<td>{esc(ins["conditions"])}</td>'
            f'<td>{esc(ins["goldRange"])}</td>'
            f'<td>{esc(ins["tokenRange"])}</td>'
            f'</tr>'
        )
    whimsy_rows = "".join(whimsy_rows_list)

    comp_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(r["field"])}</td>'
        f'<td>{esc(r["moth"])}</td><td>{esc(r["bug"])}</td></tr>'
        for r in data["comparisonRows"]
    )

    toc = [
        ("route", f"Whale Mountain Route ({len(data['routeSteps'])} Steps)"),
        ("insects-story", f"Gold & Token Values ({star_count} Tiers)"),
        ("whimsy-insects", f"All {whimsy_count} Whimsy Insects"),
        ("vs-picasso-bug", f"Moth vs. Picasso Bug ({comp_count})"),
        ("faq", f"FAQ ({faq_count})"),
    ]
    toc_html = "".join(
        f'<a href="#{esc(anchor)}" class="toc-chip">{esc(label)}</a>'
        for anchor, label in toc
    )

    faq_html = "".join(
        f'<details class="faq-item"{" open" if idx == 0 else ""}>'
        f'<summary class="faq-q">{esc(item["q"])}</summary>'
        f'<p class="faq-a">{esc(item["a"])}</p></details>'
        for idx, item in enumerate(data["faqs"])
    )

    related_html = "".join(
        f'<a href="{esc(rel["href"])}" class="related-card">'
        f'<span class="font-bold text-cozy-bark block">{esc(rel["label"])}</span>'
        f'<span class="text-xs text-cozy-wood mt-1 block">{esc(rel["desc"])}</span></a>'
        for rel in data["related"]
    )

    ld_json = json_ld_dump(build_json_ld(data))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">{shell['umami']}
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  {shell['ga4']}
  <title>{esc(data['title'])}</title>
  <meta name="description" content="{esc(data['description'])}">
  <meta name="author" content="Heartopia.Life">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(data['title'])}">
  <meta property="og:description" content="{esc(data['description'])}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(hero_url)}">
  <meta property="og:site_name" content="Heartopia.Life">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(data['title'])}">
  <meta name="twitter:description" content="{esc(data['description'])}">
  <meta name="twitter:image" content="{esc(hero_url)}">
  <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="shortcut icon" href="/favicon.ico">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  {shell['tailwind']}
  <style>
    html {{ scroll-behavior: smooth; scroll-padding-top: 90px; }}
    .guide-wrap {{ max-width: 56rem; margin: 0 auto; }}
    .guide-card {{ background: #fff; border: 1px solid #f0dfd1; border-radius: 1rem; padding: 1.5rem; margin-bottom: 1.5rem; }}
    .guide-card h2 {{ font-family: Georgia, serif; font-size: 1.5rem; font-weight: 700; color: #5D4E37; margin: 0 0 0.85rem; }}
    .hero-shot {{ max-width: 100%; width: auto; height: auto; max-height: min(44vh, 360px); object-fit: contain; border-radius: 0.75rem; border: 1px solid #eaded2; display: block; margin: 0 auto; }}
    .guide-shot {{ max-width: 100%; width: auto; height: auto; max-height: min(62vh, 480px); object-fit: contain; border-radius: 0.75rem; border: 1px solid #eaded2; display: block; margin: 0 auto; }}
    .insect-icon {{ width: 38px; height: 38px; max-width: 38px; max-height: 38px; object-fit: contain; flex-shrink: 0; background: #F2FAF6; border-radius: 0.5rem; padding: 3px; border: 1px solid #dceee5; }}
    .guide-link {{ color: #9c4a38; text-decoration: underline; font-weight: 600; }}
    .guide-link:hover {{ color: #6e3123; }}
    .toc-bar {{ display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 1.25rem 0 1.5rem; }}
    .toc-chip {{ display: inline-flex; align-items: center; min-height: 44px; padding: 0.35rem 0.85rem; border-radius: 9999px; background: #fff; border: 1px solid #e6cfc0; color: #5D4E37; font-size: 0.875rem; font-weight: 600; text-decoration: none; }}
    .toc-chip:hover {{ border-color: #FF9B85; background: #FFF5EE; }}
    .table-wrap {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
    .guide-table {{ width: 100%; border-collapse: collapse; min-width: 580px; font-size: 0.9rem; }}
    .guide-table th {{ background: #FFF4EC; color: #5D4E37; font-weight: 700; text-align: left; padding: 0.65rem 0.7rem; border: 1px solid #eaded2; min-width: 104px; }}
    .guide-table td {{ color: #6B5744; padding: 0.65rem 0.7rem; border: 1px solid #eaded2; vertical-align: middle; line-height: 1.5; }}
    .faq-item {{ background: #FFFBF7; border: 1px solid #eaded2; border-radius: 0.75rem; padding: 0.95rem 1.1rem; margin-bottom: 0.75rem; }}
    .faq-q {{ cursor: pointer; font-weight: 700; color: #5D4E37; font-size: 1rem; }}
    .faq-a {{ margin-top: 0.55rem; color: #6B5744; font-size: 0.94rem; line-height: 1.65; }}
    .related-card {{ display: block; background: #fff; border: 1px solid #f0dfd1; border-radius: 0.85rem; padding: 1rem; text-decoration: none; transition: border-color 0.2s ease, transform 0.2s ease; }}
    .related-card:hover {{ border-color: #FF9B85; transform: translateY(-2px); }}
    .heartopia-ad-slot {{ min-height: 0; }}
    @media (max-width: 640px) {{
      .guide-card {{ padding: 1.15rem; }}
      .hero-shot {{ max-height: 240px; }}
    }}
  </style>
  {shell['nitro_head']}
  <script type="application/ld+json">
{ld_json}
  </script>
</head>
<body data-format="{esc(data['dataFormat'])}" class="bg-cozy-cream text-cozy-bark font-body">
  <header class="sticky top-0 z-50 bg-white/95 backdrop-blur-md border-b border-cozy-peach/60">
    <nav class="max-w-6xl mx-auto px-4 py-3">
      <div class="flex items-center justify-between">
        <a href="/" class="flex items-center gap-2 group" style="text-decoration:none">
          <img src="/favicon-96x96.png" alt="Heartopia.Life" width="28" height="28" class="w-7 h-7">
          <span class="font-display text-xl font-bold text-cozy-bark">Heartopia<span class="text-cozy-sage">.Life</span></span>
        </a>
        <ul class="hidden md:flex items-center gap-6 text-sm font-medium">
          <li><a href="/guides/map/" class="hover:text-cozy-coral" style="text-decoration:none">Map</a></li>
          <li><a href="/codes/" class="hover:text-cozy-coral" style="text-decoration:none">Codes</a></li>
          <li><a href="/guides/" class="font-bold" style="color:#a8422d;text-decoration:none">Guides</a></li>
          <li><a href="/hobbies/" class="hover:text-cozy-coral" style="text-decoration:none">Hobbies</a></li>
          <li><a href="/events/" class="hover:text-cozy-coral" style="text-decoration:none">Events</a></li>
          <li><a href="/database/" class="hover:text-cozy-coral" style="text-decoration:none">Database</a></li>
          <li><a href="/npcs/" class="hover:text-cozy-coral" style="text-decoration:none">NPCs</a></li>
        </ul>
        <button type="button" class="md:hidden p-2 hover:bg-cozy-peach/50 rounded-lg min-w-[44px] min-h-[44px] flex items-center justify-center" aria-label="Open menu" onclick="document.getElementById('mobile-menu').classList.toggle('hidden')">
          <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/></svg>
        </button>
      </div>
      <div id="mobile-menu" class="hidden md:hidden mt-3 pb-3 border-t border-cozy-peach/50 pt-3">
        <ul class="flex flex-col gap-2 text-sm font-medium">
          <li><a href="/guides/map/" class="block py-2 hover:text-cozy-coral" style="text-decoration:none">Map</a></li>
          <li><a href="/codes/" class="block py-2 hover:text-cozy-coral" style="text-decoration:none">Codes</a></li>
          <li><a href="/guides/" class="block py-2 font-bold" style="color:#a8422d;text-decoration:none">Guides</a></li>
          <li><a href="/hobbies/" class="block py-2 hover:text-cozy-coral" style="text-decoration:none">Hobbies</a></li>
          <li><a href="/events/" class="block py-2 hover:text-cozy-coral" style="text-decoration:none">Events</a></li>
          <li><a href="/database/" class="block py-2 hover:text-cozy-coral" style="text-decoration:none">Database</a></li>
          <li><a href="/npcs/" class="block py-2 hover:text-cozy-coral" style="text-decoration:none">NPCs</a></li>
        </ul>
      </div>
    </nav>
  </header>

  <main class="max-w-6xl mx-auto px-4 py-6 md:py-8">
    <article class="guide-wrap">
      <nav aria-label="Breadcrumb" class="text-sm text-cozy-wood mb-3">
        <a href="/" class="hover:text-cozy-coral" style="text-decoration:none">Home</a>
        <span class="mx-2">/</span>
        <a href="{esc(data['breadcrumbParentHref'])}" class="hover:text-cozy-coral" style="text-decoration:none">{esc(data['breadcrumbParent'])}</a>
        <span class="mx-2">/</span>
        <span class="text-cozy-bark font-semibold">{esc(data['breadcrumbCurrent'])}</span>
      </nav>

      <p class="text-sm text-cozy-wood mb-2">Heartopia.Life · Updated {esc(data['updatedDisplay'])} · {esc(data['patch'])}</p>
      <h1 class="font-display text-3xl md:text-4xl font-bold text-cozy-bark leading-tight mb-4">{esc(data['h1'])}</h1>

      <section id="quick-answer" class="bg-white border-2 border-cozy-peach rounded-2xl p-4 md:p-5 mb-4">
        <p class="text-sm md:text-base text-cozy-bark leading-relaxed mb-3"><strong>Quick Answer:</strong> {esc(data['quickAnswer'])}</p>
        <figure>
          <img src="{esc(data['heroImage'])}" width="{w_hero}" height="{h_hero}" alt="{esc(data['heroAlt'])}" fetchpriority="high" class="hero-shot">
          <figcaption class="text-xs text-cozy-wood mt-1.5 text-center">{esc(data['heroCaption'])}</figcaption>
        </figure>
        <h2 class="font-display text-lg md:text-xl font-bold text-cozy-bark mt-3 mb-2">Quick Spawn Summary</h2>
        <div class="grid grid-cols-2 md:grid-cols-4 gap-2 mb-2.5">{facts_html}</div>
        <p class="text-xs text-cozy-wood">Looking for the permanent Lv. 8 beach insect instead? Jump to our <a href="/guides/picasso/" class="guide-link">Picasso Bug Location Guide</a> (Amethyst Beach, Dusk/Night).</p>
      </section>

      <nav aria-label="On this page" class="toc-bar">{toc_html}</nav>

      <section id="route" class="guide-card">
        <h2>Exact Whale Mountain Route &amp; Catching Steps</h2>
        <p class="mb-4 text-cozy-wood">Picasso Moth spawns outdoors across the grassy western slope of <strong>Whale Mountain</strong> inside the Flower Field region. Follow this four-step route to catch it quickly and farm seasonal rewards along the way:</p>
        <ol class="space-y-3 list-none p-0 m-0">{steps_html}</ol>
        <figure class="my-5">
          <img src="{esc(data['catchImage'])}" width="{w_catch}" height="{h_catch}" alt="{esc(data['catchAlt'])}" loading="lazy" class="guide-shot">
          <figcaption class="text-xs text-cozy-wood mt-2">{esc(data['catchCaption'])}</figcaption>
        </figure>
        <p class="text-sm text-cozy-wood">If the bushes look empty, walk down to the Meadow Lake path or swap channels, then return to the Whale Mountain fork. For full map landmarks, open the <a href="/guides/map/" class="guide-link">Heartopia Interactive Map</a>.</p>
      </section>

      <div id="heartopia_in_content" class="heartopia-ad-slot my-6 text-center"></div>

      <section id="insects-story" class="guide-card">
        <h2>Picasso Moth Stats, Gold &amp; Event Token Values ({star_count} Tiers)</h2>
        <p class="mb-4 text-cozy-wood">Every Picasso Moth catch registers in the <strong>Current Fashionwave</strong> tab of Insects Story, grants Insect Catching Proficiency, and can be sold for Gold or traded for <strong>Whimsy Business Wave</strong> Fashionwave Tokens (plus a chance to drop <strong>Wonder Oak Leaves</strong> for Special Collector Events).</p>
        <figure class="my-5">
          <img src="{esc(data['storyImage'])}" width="{w_story}" height="{h_story}" alt="{esc(data['storyAlt'])}" loading="lazy" class="guide-shot">
          <figcaption class="text-xs text-cozy-wood mt-2">{esc(data['storyCaption'])}</figcaption>
        </figure>
        <div class="table-wrap">
          <table class="guide-table">
            <thead>
              <tr>
                <th>Quality Tier</th>
                <th>Market Value (Gold)</th>
                <th>Whimsy Event Tokens</th>
              </tr>
            </thead>
            <tbody>{star_rows}</tbody>
          </table>
        </div>
        <p class="text-xs text-cozy-wood mt-3">Spend seasonal tokens at Azure's Store before <strong>January 30, 2027 at 5:59 AM (Server Time)</strong>; unused Fashionwave Tokens convert to Gold at a 1:1 ratio by mail after the season ends.</p>
      </section>

      <section id="whimsy-insects" class="guide-card">
        <h2>All {whimsy_count} Whimsy Business Wave Seasonal Insects</h2>
        <p class="mb-4 text-cozy-wood">Week 2 (December 26, 2026) unlocked four open-world seasonal insects at Insect Catching Level 1, while the fifth Current Fashionwave slot opens on January 2, 2027 inside the Special Wonder Insect Event. All {whimsy_count} seasonal entries are listed below and indexed in our <a href="/database/insects/" class="guide-link">All 116 Insects Database</a>.</p>
        <figure class="my-5">
          <img src="{esc(data['collectionImage'])}" width="{w_coll}" height="{h_coll}" alt="{esc(data['collectionAlt'])}" loading="lazy" class="guide-shot">
          <figcaption class="text-xs text-cozy-wood mt-2">{esc(data['collectionCaption'])}</figcaption>
        </figure>
        <div class="table-wrap">
          <table class="guide-table">
            <thead>
              <tr>
                <th>Insect</th>
                <th>Location</th>
                <th>Level</th>
                <th>Unlock Date</th>
                <th>Time &amp; Weather</th>
                <th>Gold (1-5 Star)</th>
                <th>Event Tokens</th>
              </tr>
            </thead>
            <tbody>{whimsy_rows}</tbody>
          </table>
        </div>
      </section>

      <div id="heartopia_in_content_2" class="heartopia-ad-slot my-6 text-center"></div>

      <section id="vs-picasso-bug" class="guide-card">
        <h2>Picasso Moth vs. Picasso Bug: Key Differences ({comp_count} Checks)</h2>
        <p class="mb-4 text-cozy-wood">Because both insects share the word "Picasso" and sit near the Flower Field region, players often mix up their spawn rules. Use this side-by-side chart to verify which target you need:</p>
        <div class="table-wrap">
          <table class="guide-table">
            <thead>
              <tr>
                <th>Attribute</th>
                <th>Picasso Moth (Seasonal)</th>
                <th>Picasso Bug (Permanent)</th>
              </tr>
            </thead>
            <tbody>{comp_rows}</tbody>
          </table>
        </div>
        <p class="text-sm text-cozy-wood mt-4">Need the permanent Level 8 Amethyst Beach bridge loop instead? Follow the dedicated <a href="/guides/picasso/" class="guide-link">Heartopia Picasso Bug Guide</a>.</p>
      </section>

      <section id="faq" class="guide-card">
        <h2>Frequently Asked Questions</h2>
        {faq_html}
      </section>

      <section id="related-guides" class="mt-8 pt-6 border-t border-cozy-peach/60">
        <h2 class="font-display text-2xl font-bold text-cozy-bark mb-4">Related Heartopia Guides</h2>
        <div class="grid sm:grid-cols-2 gap-4">{related_html}</div>
      </section>

      <div id="heartopia_in_content_3" class="heartopia-ad-slot my-6 text-center"></div>
    </article>
  </main>

  <footer class="bg-cozy-bark text-white py-8 mt-12">
    <div class="max-w-4xl mx-auto px-4 text-center">
      <a href="/" class="inline-flex items-center gap-2 mb-3 text-white" style="text-decoration:none">
        <img src="/favicon-96x96.png" alt="Heartopia.Life" width="24" height="24" class="w-6 h-6">
        <span class="font-display font-bold">Heartopia<span class="text-cozy-sage">.Life</span></span>
      </a>
      <div class="flex justify-center gap-6 text-sm text-white/80 mb-3">
        <a href="/about/" class="hover:text-white" style="text-decoration:none">About</a>
        <a href="/contact/" class="hover:text-white" style="text-decoration:none">Contact</a>
        <a href="/privacy/" class="hover:text-white" style="text-decoration:none">Privacy</a>
      </div>
      <p class="text-white/75 text-sm mb-2">Unofficial fan guide site. Not affiliated with XD Entertainment.</p>
      <p class="text-white/60 text-xs">&copy; 2026 Heartopia.Life</p>
    </div>
  </footer>
  {shell['nitro_units']}
</body>
</html>
"""
    clean_lines = [line.rstrip(" \t") for line in html.splitlines()]
    out_text = "\n".join(clean_lines) + "\n"
    if DECOR_EMOJI_RE.search(out_text):
        raise RuntimeError(f"Decorative emoji detected in rendered page {data['route']}")
    return out_text


def run_self_test() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    shell = extract_shell_blocks(REF_HTML.read_text(encoding="utf-8"))
    full_html = render_page(data, shell, ROOT)
    if '<section id="faq"' not in full_html:
        raise RuntimeError("Self-test failed: missing #faq")
    # Mutation 1: drop 1 seasonal insect and assert dynamic count updates in heading, TOC, and tbody
    mut1 = copy.deepcopy(data)
    orig_n = len(data["whimsyInsects"])
    mut1["whimsyInsects"].pop()
    mut1_html = render_page(mut1, shell, ROOT)
    if f"All {orig_n - 1} Whimsy Business Wave Seasonal Insects" not in mut1_html:
        raise RuntimeError("Self-test failed: whimsyInsects heading count did not derive dynamically")
    if f"All {orig_n - 1} Whimsy Insects" not in mut1_html:
        raise RuntimeError("Self-test failed: whimsyInsects TOC count did not derive dynamically")
    # Mutation 2: drop 1 FAQ and assert visible count drops by 1
    mut2 = copy.deepcopy(data)
    orig_faq = len(data["faqs"])
    mut2["faqs"].pop()
    mut2_html = render_page(mut2, shell, ROOT)
    if mut2_html.count('class="faq-item"') != orig_faq - 1:
        raise RuntimeError("Self-test failed: FAQ count did not derive dynamically")
    print("SELF-TEST PASS: build_picasso_moth_guide.py (1 page + whimsyInsects & FAQ dynamic mutations)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    shell = extract_shell_blocks(REF_HTML.read_text(encoding="utf-8"))
    out_html = render_page(data, shell, ROOT)
    target = ROOT / data["route"].strip("/") / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(out_html.encode("utf-8"))
    print(f"BUILT {target.relative_to(ROOT).as_posix()} ({len(out_html)} chars)")


if __name__ == "__main__":
    main()
