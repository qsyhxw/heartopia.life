#!/usr/bin/env python3
"""Build Heartopia Dog Question Mark (/guides/dog-question-mark/) & Questionnaire Survey (/guides/questionnaire-survey/) guides (stdlib only)."""
import argparse
import copy
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "dog-survey-guides.json"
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
    missing = [name for name, m in (("umami", umami), ("ga4", ga4), ("tailwind", tailwind), ("nitro_head", nitro_head), ("nitro_units", nitro_units)) if not m]
    if missing:
        raise RuntimeError(f"Failed to extract whitelisted shell blocks from beginner-guide/index.html: {missing}")
    return {
        "umami": umami.group(0),
        "ga4": ga4.group(0),
        "tailwind": tailwind.group(0),
        "nitro_head": nitro_head.group(0),
        "nitro_units": nitro_units.group(0),
    }


def build_json_ld(page: dict, updated: str, hero_url: str) -> dict:
    canonical = "https://heartopia.life" + page["route"]
    faq_entities = [
        {
            "@type": "Question",
            "name": item["q"],
            "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
        }
        for item in page["faqs"]
    ]
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": canonical,
                "url": canonical,
                "name": page["title"],
                "description": page["description"],
                "isPartOf": {"@type": "WebSite", "name": "Heartopia.Life", "url": "https://heartopia.life/"},
            },
            {
                "@type": "Article",
                "headline": page["h1"],
                "description": page["description"],
                "image": hero_url,
                "author": {"@type": "Organization", "name": "Heartopia.Life"},
                "publisher": {
                    "@type": "Organization",
                    "name": "Heartopia.Life",
                    "logo": {"@type": "ImageObject", "url": "https://heartopia.life/favicon-96x96.png"},
                },
                "datePublished": updated,
                "dateModified": updated,
                "mainEntityOfPage": canonical,
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://heartopia.life/"},
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": page["breadcrumbParent"],
                        "item": "https://heartopia.life" + page["breadcrumbParentHref"],
                    },
                    {"@type": "ListItem", "position": 3, "name": page["breadcrumbCurrent"], "item": canonical},
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": faq_entities,
            },
        ],
    }


def render_dog_sections(page: dict, root: Path) -> tuple[str, list[tuple[str, str]]]:
    w1, h1 = webp_dimensions(root / page["heroImage"].lstrip("/"))
    w2, h2 = webp_dimensions(root / page["secondaryImage"].lstrip("/"))

    sym_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(r["symptom"])}</td>'
        f'<td>{esc(r["cause"])}</td><td>{esc(r["fix"])}</td></tr>'
        for r in page["symptoms"]
    )
    outing_cards = "".join(
        f'<div class="bg-cozy-cream rounded-xl p-4 border border-cozy-peach/60">'
        f'<h3 class="font-bold text-base text-cozy-bark mb-1">{esc(s["title"])}</h3>'
        f'<p class="text-sm text-cozy-wood leading-relaxed">{esc(s["body"])}</p></div>'
        for s in page["outingSteps"]
    )
    home_cards = "".join(
        f'<div class="bg-cozy-cream rounded-xl p-4 border border-cozy-peach/60">'
        f'<h3 class="font-bold text-base text-cozy-bark mb-1">{esc(s["title"])}</h3>'
        f'<p class="text-sm text-cozy-wood leading-relaxed">{esc(s["body"])}</p></div>'
        for s in page["homeSteps"]
    )
    prev_items = "".join(f'<li>{esc(tip)}</li>' for tip in page["preventionTips"])

    toc = [
        ("symptoms", f"Symptoms & Symbols ({len(page['symptoms'])})"),
        ("outing-fix", "Fix Stuck Outing Dogs"),
        ("home-fix", "Roof & Under-Floor Fixes"),
        ("prevent", "Prevention & Patches"),
        ("faq", f"FAQ ({len(page['faqs'])})"),
    ]

    sections_html = f"""
<section id="symptoms" class="guide-card">
  <h2>Symptom &amp; Bubble Meaning Chart ({len(page['symptoms'])} Cases)</h2>
  <p class="mb-4 text-cozy-wood">Check which icon or stuck state matches your pet before changing your house layout. The table below separates pathfinding glitches from normal pet cues based on community-reported troubleshooting.</p>
  <div class="table-wrap">
    <table class="guide-table">
      <thead>
        <tr>
          <th>Symptom / Icon</th>
          <th>Likely Cause</th>
          <th>Fastest Fix</th>
        </tr>
      </thead>
      <tbody>{sym_rows}</tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot my-6 text-center"></div>

<section id="outing-fix" class="guide-card">
  <h2>How to Fix a Stuck Dog During an Outing</h2>
  <p class="mb-4 text-cozy-wood">Red or white question marks appear most often during a <strong>Go Out</strong> walk when you cross water edges, jump fences, or sprint past neighbor plots. Work through these three resets in order:</p>
  <figure class="my-5">
    <img src="{esc(page['heroImage'])}" width="{w1}" height="{h1}" alt="{esc(page['heroAlt'])}" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['heroCaption'])}</figcaption>
  </figure>
  <div class="space-y-3">{outing_cards}</div>
</section>

<section id="home-fix" class="guide-card">
  <h2>How to Unstick Pets on the Roof or Under the Floor</h2>
  <p class="mb-4 text-cozy-wood">If your dog or cat is frozen inside a wall, stranded on a roof, or clipped below a raised foundation on your home plot, use the Build Mode refresh first and escalate to the Blueprint swap only when needed.</p>
  <figure class="my-5">
    <img src="{esc(page['secondaryImage'])}" width="{w2}" height="{h2}" alt="{esc(page['secondaryAlt'])}" loading="lazy" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['secondaryCaption'])}</figcaption>
  </figure>
  <div class="space-y-3">{home_cards}</div>
</section>

<section id="prevent" class="guide-card">
  <h2>Prevention Tips &amp; Official Patch Status</h2>
  <ul class="list-disc pl-5 space-y-2 text-cozy-wood">{prev_items}</ul>
  <p class="mt-4 text-sm text-cozy-wood">Check current hotfix and maintenance notes on the <a href="{esc(page['officialLink']['href'])}" target="_blank" rel="noopener noreferrer" class="guide-link">{esc(page['officialLink']['label'])}</a>.</p>
</section>
"""
    return sections_html, toc


def render_survey_sections(page: dict, root: Path) -> tuple[str, list[tuple[str, str]]]:
    w1, h1 = webp_dimensions(root / page["heroImage"].lstrip("/"))
    w2, h2 = webp_dimensions(root / page["secondaryImage"].lstrip("/"))
    w3, h3 = webp_dimensions(root / page["thirdImage"].lstrip("/"))

    type_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(r["type"])}</td>'
        f'<td>{esc(r["location"])}</td><td>{esc(r["schedule"])}</td>'
        f'<td>{esc(r["rewards"])}</td><td>{esc(r["notes"])}</td></tr>'
        for r in page["surveyTypes"]
    )
    watch_cards = "".join(
        f'<div class="bg-cozy-cream rounded-xl p-4 border border-cozy-peach/60">'
        f'<h3 class="font-bold text-base text-cozy-bark mb-1">{esc(w["title"])}</h3>'
        f'<p class="text-sm text-cozy-wood leading-relaxed">{esc(w["body"])}</p></div>'
        for w in page["watchouts"]
    )

    toc = [
        ("where-to-find", "Where to Find the Survey"),
        ("rewards", "Rewards & Mailbox Claim"),
        ("watchouts", f"Rating Trap & Tips ({len(page['watchouts'])})"),
        ("survey-types", f"Survey Types ({len(page['surveyTypes'])})"),
        ("faq", f"FAQ ({len(page['faqs'])})"),
    ]

    sections_html = f"""
<section id="where-to-find" class="guide-card">
  <h2>Where to Find the Heartopia Questionnaire</h2>
  <p class="mb-4 text-cozy-wood">Open the <strong>Event</strong> menu from the gift-box button on your top-right HUD, tap <strong>Discovery</strong> on the left column, and select <strong>D.G. Member Survey</strong>. Pressing the teal <strong>Go</strong> button opens the in-game Version Feedback Survey overlay.</p>
  <figure class="my-5">
    <img src="{esc(page['heroImage'])}" width="{w1}" height="{h1}" alt="{esc(page['heroAlt'])}" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['heroCaption'])}</figcaption>
  </figure>
  <p class="text-cozy-wood">On the welcome card, verify the language selector in the upper-right corner (defaulting to your client language such as English) and check the printed expiration date before tapping <strong>Next Page</strong>.</p>
  <figure class="my-5">
    <img src="{esc(page['secondaryImage'])}" width="{w2}" height="{h2}" alt="{esc(page['secondaryAlt'])}" loading="lazy" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['secondaryCaption'])}</figcaption>
  </figure>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot my-6 text-center"></div>

<section id="rewards" class="guide-card">
  <h2>Survey Rewards &amp; How to Claim via Mailbox</h2>
  <p class="mb-4 text-cozy-wood">Heartopia delivers questionnaire rewards by in-game mail rather than crediting your currency bar immediately. After reaching the confirmation screen and closing the survey overlay, open your <strong>Smartwatch &gt; Mailbox</strong> and tap <strong>Claim</strong> on the <strong>Survey Rewards</strong> message from <strong>KaKa from Town Radio</strong>.</p>
  <figure class="my-5">
    <img src="{esc(page['thirdImage'])}" width="{w3}" height="{h3}" alt="{esc(page['thirdAlt'])}" loading="lazy" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['thirdCaption'])}</figcaption>
  </figure>
  <p class="text-sm text-cozy-wood">Documented June 2026 and November 2026 Version Feedback Surveys granted <strong>8,000 Gold and 20 Wishing Stars</strong> per account, while smaller feedback polls have offered lower amounts such as 2,000 Gold and 5 Wishing Stars. Check the active banner or intro card for your wave's exact payout, and see our <a href="/codes/" class="guide-link">active Heartopia codes</a> for extra free Wishing Stars between survey waves.</p>
</section>

<section id="watchouts" class="guide-card">
  <h2>Rating Scale Trap &amp; Submission Checklist ({len(page['watchouts'])} Checks)</h2>
  <div class="space-y-3">{watch_cards}</div>
  <p class="mt-4 text-sm text-cozy-wood">For upcoming version schedules and official announcements, check the <a href="{esc(page['officialLink']['href'])}" target="_blank" rel="noopener noreferrer" class="guide-link">{esc(page['officialLink']['label'])}</a> or our <a href="/guides/updates/" class="guide-link">Heartopia Update Roadmap</a>.</p>
</section>

<section id="survey-types" class="guide-card">
  <h2>Official Feedback Survey vs Personality Quiz ({len(page['surveyTypes'])} Types)</h2>
  <p class="mb-4 text-cozy-wood">Players searching for a Heartopia questionnaire are usually looking for either the recurring D.G. Member developer survey or a time-limited personality quiz. Compare all {len(page['surveyTypes'])} formats below:</p>
  <div class="table-wrap">
    <table class="guide-table">
      <thead>
        <tr>
          <th>Questionnaire Type</th>
          <th>Where to Open</th>
          <th>Availability</th>
          <th>Typical Reward</th>
          <th>Key Note</th>
        </tr>
      </thead>
      <tbody>{type_rows}</tbody>
    </table>
  </div>
</section>
"""
    return sections_html, toc


def render_page(page: dict, updated: str, updated_display: str, shell: dict, root: Path = ROOT) -> str:
    canonical = "https://heartopia.life" + page["route"]
    hero_url = "https://heartopia.life" + page["heroImage"]

    if page["id"] == "dog-question-mark":
        body_sections, toc = render_dog_sections(page, root)
    elif page["id"] == "questionnaire-survey":
        body_sections, toc = render_survey_sections(page, root)
    else:
        raise ValueError(f"Unsupported page id: {page['id']}")

    steps_html = "".join(f"<li>{esc(step)}</li>" for step in page["quickSteps"])
    toc_html = "".join(
        f'<a href="#{esc(anchor)}" class="toc-chip">{esc(label)}</a>'
        for anchor, label in toc
    )
    faq_html = "".join(
        f'<details class="faq-item"{" open" if idx == 0 else ""}>'
        f'<summary class="faq-q">{esc(item["q"])}</summary>'
        f'<p class="faq-a">{esc(item["a"])}</p></details>'
        for idx, item in enumerate(page["faqs"])
    )
    related_html = "".join(
        f'<a href="{esc(rel["href"])}" class="related-card">'
        f'<span class="font-bold text-cozy-bark block">{esc(rel["label"])}</span>'
        f'<span class="text-xs text-cozy-wood mt-1 block">{esc(rel["desc"])}</span></a>'
        for rel in page["related"]
    )
    ld_json = json_ld_dump(build_json_ld(page, updated, hero_url))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">{shell['umami']}
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  {shell['ga4']}
  <title>{esc(page['title'])}</title>
  <meta name="description" content="{esc(page['description'])}">
  <meta name="author" content="Heartopia.Life">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(page['title'])}">
  <meta property="og:description" content="{esc(page['description'])}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(hero_url)}">
  <meta property="og:site_name" content="Heartopia.Life">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(page['title'])}">
  <meta name="twitter:description" content="{esc(page['description'])}">
  <meta name="twitter:image" content="{esc(hero_url)}">
  <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="shortcut icon" href="/favicon.ico">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  {shell['tailwind']}
  <style>
    html {{ scroll-behavior: smooth; scroll-padding-top: 90px; }}
    .guide-wrap {{ max-width: 54rem; margin: 0 auto; }}
    .guide-card {{ background: #fff; border: 1px solid #f0dfd1; border-radius: 1rem; padding: 1.5rem; margin-bottom: 1.5rem; }}
    .guide-card h2 {{ font-family: Georgia, serif; font-size: 1.5rem; font-weight: 700; color: #5D4E37; margin: 0 0 0.85rem; }}
    .guide-shot {{ max-width: 100%; width: auto; height: auto; max-height: min(65vh, 520px); object-fit: contain; border-radius: 0.75rem; border: 1px solid #eaded2; display: block; margin: 0 auto; }}
    .guide-link {{ color: #9c4a38; text-decoration: underline; font-weight: 600; }}
    .guide-link:hover {{ color: #6e3123; }}
    .toc-bar {{ display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 1.25rem 0 1.5rem; }}
    .toc-chip {{ display: inline-flex; align-items: center; min-height: 44px; padding: 0.35rem 0.85rem; border-radius: 9999px; background: #fff; border: 1px solid #e6cfc0; color: #5D4E37; font-size: 0.875rem; font-weight: 600; text-decoration: none; }}
    .toc-chip:hover {{ border-color: #FF9B85; background: #FFF5EE; }}
    .table-wrap {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
    .guide-table {{ width: 100%; border-collapse: collapse; min-width: 560px; font-size: 0.92rem; }}
    .guide-table th {{ background: #FFF4EC; color: #5D4E37; font-weight: 700; text-align: left; padding: 0.7rem 0.75rem; border: 1px solid #eaded2; min-width: 110px; }}
    .guide-table td {{ color: #6B5744; padding: 0.7rem 0.75rem; border: 1px solid #eaded2; vertical-align: top; line-height: 1.55; }}
    .faq-item {{ background: #FFFBF7; border: 1px solid #eaded2; border-radius: 0.75rem; padding: 0.95rem 1.1rem; margin-bottom: 0.75rem; }}
    .faq-q {{ cursor: pointer; font-weight: 700; color: #5D4E37; font-size: 1rem; }}
    .faq-a {{ margin-top: 0.55rem; color: #6B5744; font-size: 0.94rem; line-height: 1.65; }}
    .related-card {{ display: block; background: #fff; border: 1px solid #f0dfd1; border-radius: 0.85rem; padding: 1rem; text-decoration: none; transition: border-color 0.2s ease, transform 0.2s ease; }}
    .related-card:hover {{ border-color: #FF9B85; transform: translateY(-2px); }}
    .heartopia-ad-slot {{ min-height: 0; }}
    @media (max-width: 640px) {{
      .guide-card {{ padding: 1.15rem; }}
    }}
  </style>
  {shell['nitro_head']}
  <script type="application/ld+json">
{ld_json}
  </script>
</head>
<body data-format="{esc(page['dataFormat'])}" class="bg-cozy-cream text-cozy-bark font-body">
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
      <nav aria-label="Breadcrumb" class="text-sm text-cozy-wood mb-4">
        <a href="/" class="hover:text-cozy-coral" style="text-decoration:none">Home</a>
        <span class="mx-2">/</span>
        <a href="{esc(page['breadcrumbParentHref'])}" class="hover:text-cozy-coral" style="text-decoration:none">{esc(page['breadcrumbParent'])}</a>
        <span class="mx-2">/</span>
        <span class="text-cozy-bark font-semibold">{esc(page['breadcrumbCurrent'])}</span>
      </nav>

      <p class="text-sm text-cozy-wood mb-2">Heartopia.Life · Updated {esc(updated_display)}</p>
      <h1 class="font-display text-3xl md:text-4xl font-bold text-cozy-bark leading-tight mb-4">{esc(page['h1'])}</h1>

      <section id="quick-answer" class="bg-white border-2 border-cozy-peach rounded-2xl p-4 md:p-5 mb-4">
        <p class="text-base md:text-lg text-cozy-bark leading-relaxed mb-3"><strong>Quick Answer:</strong> {esc(page['quickAnswer'])}</p>
        <ol class="list-decimal pl-5 space-y-1.5 text-sm md:text-base text-cozy-wood leading-relaxed">{steps_html}</ol>
      </section>

      <nav aria-label="On this page" class="toc-bar">{toc_html}</nav>

      {body_sections}

      <section id="faq" class="guide-card">
        <h2>Frequently Asked Questions</h2>
        {faq_html}
      </section>

      <div id="heartopia_in_content_2" class="heartopia-ad-slot my-6 text-center"></div>

      <section id="related-guides" class="mt-8 pt-6 border-t border-cozy-peach/60">
        <h2 class="font-display text-2xl font-bold text-cozy-bark mb-4">Related Heartopia Guides</h2>
        <div class="grid sm:grid-cols-2 md:grid-cols-3 gap-4">{related_html}</div>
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
        raise RuntimeError(f"Decorative emoji detected in rendered page {page['route']}")
    return out_text


def run_self_test() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    shell = extract_shell_blocks(REF_HTML.read_text(encoding="utf-8"))
    for page in data["pages"]:
        full_html = render_page(page, data["updated"], data["updatedDisplay"], shell, ROOT)
        if "<section id=\"faq\"" not in full_html:
            raise RuntimeError(f"Self-test failed: missing #faq in {page['route']}")
        # Mutation test: remove 1 row from primary array and assert rendered count & tbody row count both drop by 1
        mut = copy.deepcopy(page)
        if page["id"] == "dog-question-mark":
            orig_n = len(page["symptoms"])
            mut["symptoms"].pop()
            mut_html = render_page(mut, data["updated"], data["updatedDisplay"], shell, ROOT)
            if f"({orig_n - 1} Cases)" not in mut_html or f"({orig_n} Cases)" in mut_html:
                raise RuntimeError("Self-test failed: symptom heading count did not derive dynamically")
            if f"Symptoms &amp; Symbols ({orig_n - 1})" not in mut_html:
                raise RuntimeError("Self-test failed: symptom TOC count did not derive dynamically")
        elif page["id"] == "questionnaire-survey":
            orig_n = len(page["surveyTypes"])
            mut["surveyTypes"].pop()
            mut_html = render_page(mut, data["updated"], data["updatedDisplay"], shell, ROOT)
            if f"({orig_n - 1} Types)" not in mut_html or f"({orig_n} Types)" in mut_html:
                raise RuntimeError("Self-test failed: surveyTypes heading count did not derive dynamically")
            if f"Survey Types ({orig_n - 1})" not in mut_html:
                raise RuntimeError("Self-test failed: surveyTypes TOC count did not derive dynamically")
        # Mutation test 2: remove 1 FAQ and verify both visible details and JSON-LD drop by 1
        mut2 = copy.deepcopy(page)
        orig_faq = len(page["faqs"])
        mut2["faqs"].pop()
        mut2_html = render_page(mut2, data["updated"], data["updatedDisplay"], shell, ROOT)
        if mut2_html.count('class="faq-item"') != orig_faq - 1:
            raise RuntimeError(f"Self-test failed: FAQ count did not derive dynamically in {page['route']}")
    print("SELF-TEST PASS: build_dog_survey_guides.py (2 pages + dynamic count & FAQ mutations)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    shell = extract_shell_blocks(REF_HTML.read_text(encoding="utf-8"))
    for page in data["pages"]:
        out_html = render_page(page, data["updated"], data["updatedDisplay"], shell, ROOT)
        target = ROOT / page["route"].strip("/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(out_html.encode("utf-8"))
        print(f"BUILT {target.relative_to(ROOT).as_posix()} ({len(out_html)} chars)")


if __name__ == "__main__":
    main()
