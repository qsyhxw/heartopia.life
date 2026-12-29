#!/usr/bin/env python3
"""Build Heartopia F2P Gacha & Pass Value (/guides/is-heartopia-pay-to-win/) & Player Feedback Wishlist (/guides/player-feedback-wishlist/) guides (stdlib only)."""
import argparse
import copy
import html as html_lib
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "player-insight-guides.json"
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


def render_p2w_sections(page: dict, root: Path) -> tuple[str, list[tuple[str, str]]]:
    w1, h1 = webp_dimensions(root / page["heroImage"].lstrip("/"))
    w2, h2 = webp_dimensions(root / page["secondaryImage"].lstrip("/"))

    tier_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(r["tier"])}</td>'
        f'<td>{esc(r["access"])}</td><td>{esc(r["painPoint"])}</td><td>{esc(r["verdict"])}</td></tr>'
        for r in page["tierRows"]
    )
    f2p_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(r["source"])}</td>'
        f'<td>{esc(r["yield"])}</td><td>{esc(r["cadence"])}</td><td>{esc(r["tip"])}</td></tr>'
        for r in page["f2pSources"]
    )
    rule_cards = "".join(
        f'<div class="bg-cozy-cream rounded-xl p-4 border border-cozy-peach/60">'
        f'<h3 class="font-bold text-base text-cozy-bark mb-1">{esc(r["title"])}</h3>'
        f'<p class="text-sm text-cozy-wood leading-relaxed">{esc(r["body"])}</p></div>'
        for r in page["spendingRules"]
    )

    toc = [
        ("tier-comparison", f"F2P vs Pass vs Gacha ({len(page['tierRows'])} Tiers)"),
        ("f2p-sources", f"Free Pull Sources ({len(page['f2pSources'])})"),
        ("spending-rules", f"Smart Spending Rules ({len(page['spendingRules'])})"),
        ("faq", f"FAQ ({len(page['faqs'])})"),
    ]

    sections_html = f"""
<section id="tier-comparison" class="guide-card">
  <h2>F2P vs. Pass vs. Gacha Reality Check ({len(page['tierRows'])} Tiers)</h2>
  <p class="mb-4 text-cozy-wood">Players asking whether Heartopia is pay-to-win usually mean two different things: whether free accounts can progress through core gameplay, and whether they can earn desirable furniture and outfits. The breakdown below separates gameplay access from cosmetic monetization.</p>
  <figure class="my-5">
    <img src="{esc(page['heroImage'])}" width="{w1}" height="{h1}" alt="{esc(page['heroAlt'])}" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['heroCaption'])}</figcaption>
  </figure>
  <div class="table-wrap">
    <table class="guide-table">
      <thead>
        <tr>
          <th>Player Tier</th>
          <th>What You Get</th>
          <th>Main Limitation</th>
          <th>Practical Verdict</th>
        </tr>
      </thead>
      <tbody>{tier_rows}</tbody>
    </table>
  </div>
  <p class="mt-4 text-sm text-cozy-wood">Want exact odds before pulling? Open our <a href="/guides/gacha/" class="guide-link">Heartopia Gacha Rates &amp; Cost Calculator</a> or verify the live <a href="{esc(page['officialLink']['href'])}" target="_blank" rel="noopener noreferrer" class="guide-link">{esc(page['officialLink']['label'])}</a>.</p>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot my-6 text-center"></div>

<section id="f2p-sources" class="guide-card">
  <h2>Best Ways to Earn Free Passes &amp; Pulls ({len(page['f2pSources'])} Sources)</h2>
  <p class="mb-4 text-cozy-wood">While Heartopia's permanent gacha income is modest between festivals, stacking every recurring source lets F2P accounts target priority banners like <a href="/events/wintertide-wishes/rosa-time/" class="guide-link">Gilded Acorn Exhibition: Rosa Time</a> without opening their wallet.</p>
  <div class="table-wrap">
    <table class="guide-table">
      <thead>
        <tr>
          <th>Free Source</th>
          <th>Typical Reward</th>
          <th>Frequency</th>
          <th>How to Maximize</th>
        </tr>
      </thead>
      <tbody>{f2p_rows}</tbody>
    </table>
  </div>
  <p class="mt-4 text-sm text-cozy-wood">Grab any live giveaways right now on our <a href="/codes/" class="guide-link">Active Heartopia Codes</a> tracker and review upcoming free-pass dates in the <a href="/events/wintertide-wishes/" class="guide-link">Wintertide Wishes Hub</a>.</p>
</section>

<section id="spending-rules" class="guide-card">
  <h2>Pass Value &amp; Smart Spending Rules ({len(page['spendingRules'])} Rules)</h2>
  <p class="mb-4 text-cozy-wood">Even veteran spenders frequently point out the gap between Heartopia's generous seasonal passes and its unpredictable limited gacha pools. Follow these {len(page['spendingRules'])} safeguards before buying currency:</p>
  <figure class="my-5">
    <img src="{esc(page['secondaryImage'])}" width="{w2}" height="{h2}" alt="{esc(page['secondaryAlt'])}" loading="lazy" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['secondaryCaption'])}</figcaption>
  </figure>
  <div class="space-y-3">{rule_cards}</div>
  <p class="mt-4 text-sm text-cozy-wood">Comparing cozy game monetization? See how Heartopia stacks up in <a href="/petit-planet/vs-heartopia/" class="guide-link">Petit Planet vs Heartopia</a>, or check our <a href="/guides/top-up/" class="guide-link">Heartopia Top-Up Comparison Guide</a> before checkout.</p>
</section>
"""
    return sections_html, toc


def render_wishlist_sections(page: dict, root: Path) -> tuple[str, list[tuple[str, str]]]:
    w1, h1 = webp_dimensions(root / page["heroImage"].lstrip("/"))
    w2, h2 = webp_dimensions(root / page["secondaryImage"].lstrip("/"))

    wish_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(r["area"])}</td>'
        f'<td>{esc(r["playerFeedback"])}</td><td>{esc(r["currentStatus"])}</td>'
        f'<td><a href="{esc(r["helpfulGuide"])}" class="guide-link">{esc(r["helpfulLabel"])}</a></td></tr>'
        for r in page["wishlistRows"]
    )
    deep_cards = "".join(
        f'<div id="{esc(d["id"])}" class="bg-cozy-cream rounded-xl p-4 border border-cozy-peach/60">'
        f'<h3 class="font-bold text-base text-cozy-bark mb-1">{esc(d["title"])}</h3>'
        f'<p class="text-sm text-cozy-wood leading-relaxed">{esc(d["body"])}</p></div>'
        for d in page["deepDives"]
    )
    tip_items = "".join(f'<li>{esc(t)}</li>' for t in page["betweenEventTips"])
    channel_rows = "".join(
        f'<tr><td class="font-semibold text-cozy-bark">{esc(c["channel"])}</td>'
        f'<td>{esc(c["destination"])}</td><td>{esc(c["bestFor"])}</td><td>{esc(c["note"])}</td></tr>'
        for c in page["feedbackChannels"]
    )

    toc = [
        ("wishlist-summary", f"Top Requests ({len(page['wishlistRows'])} Areas)"),
        ("deep-dive", f"Detailed Breakdown ({len(page['deepDives'])})"),
        ("between-events", "What to Do Now"),
        ("send-feedback", f"Official Feedback Channels ({len(page['feedbackChannels'])})"),
        ("faq", f"FAQ ({len(page['faqs'])})"),
    ]

    sections_html = f"""
<section id="wishlist-summary" class="guide-card">
  <h2>The {len(page['wishlistRows'])} Biggest Improvements Heartopia Players Want Next</h2>
  <p class="mb-4 text-cozy-wood">Based on long-time player feedback shared across the Heartopia community—especially from early-launch fans comparing Heartopia with newer cozy life sims—four recurring themes rise to the top. The summary table contrasts each player request with the current live-service status as of late December 2026.</p>
  <figure class="my-5">
    <img src="{esc(page['heroImage'])}" width="{w1}" height="{h1}" alt="{esc(page['heroAlt'])}" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['heroCaption'])}</figcaption>
  </figure>
  <div class="table-wrap">
    <table class="guide-table">
      <thead>
        <tr>
          <th>Focus Area</th>
          <th>What Players Are Asking For</th>
          <th>Current Live Status</th>
          <th>Related Guide</th>
        </tr>
      </thead>
      <tbody>{wish_rows}</tbody>
    </table>
  </div>
</section>

<div id="heartopia_in_content" class="heartopia-ad-slot my-6 text-center"></div>

<section id="deep-dive" class="guide-card">
  <h2>Why These {len(page['deepDives'])} Areas Matter for Long-Term Retention</h2>
  <p class="mb-4 text-cozy-wood">Players who write detailed improvement lists are usually Heartopia's most dedicated fans—the ones who love its seaside atmosphere, passes, and housing tools and want the town to thrive for years to come.</p>
  <figure class="my-5">
    <img src="{esc(page['secondaryImage'])}" width="{w2}" height="{h2}" alt="{esc(page['secondaryAlt'])}" loading="lazy" class="guide-shot">
    <figcaption class="text-xs text-cozy-wood mt-2">{esc(page['secondaryCaption'])}</figcaption>
  </figure>
  <div class="space-y-3">{deep_cards}</div>
  <p class="mt-4 text-sm text-cozy-wood">Curious how these exact strengths and trade-offs compare with HoYoverse's newest cozy sim? Read our <a href="/petit-planet/vs-heartopia/" class="guide-link">Petit Planet vs Heartopia comparison</a>.</p>
</section>

<section id="between-events" class="guide-card">
  <h2>How to Make the Most of Heartopia Right Now</h2>
  <p class="mb-3 text-cozy-wood">While waiting to see which community requests XD Entertainment prioritizes in 2027, these practical goals help bridge quieter stretches between seasonal festivals:</p>
  <ul class="list-disc pl-5 space-y-2 text-cozy-wood">{tip_items}</ul>
  <p class="mt-4 text-sm text-cozy-wood">Useful links for your next session: <a href="/guides/buying-plot/" class="guide-link">Buying Home Plots</a> · <a href="/guides/build-ideas/" class="guide-link">Build Ideas</a> · <a href="/guides/hidden-achievements/" class="guide-link">Hidden Achievements</a> · <a href="/guides/flower-crossbreeding/" class="guide-link">Flower Crossbreeding</a> · <a href="/guides/pet-personalities/" class="guide-link">Pet Personalities</a>.</p>
</section>

<section id="send-feedback" class="guide-card">
  <h2>How to Send Your Feedback Directly to XD Entertainment ({len(page['feedbackChannels'])} Channels)</h2>
  <p class="mb-4 text-cozy-wood"><strong>Important note:</strong> Heartopia.Life is an independent fan guide site, not the official developer. To make sure XD Entertainment actually logs your suggestions, submit them through one of the official channels below:</p>
  <div class="table-wrap">
    <table class="guide-table">
      <thead>
        <tr>
          <th>Official Channel</th>
          <th>Where to Go</th>
          <th>Best Used For</th>
          <th>Key Tip</th>
        </tr>
      </thead>
      <tbody>{channel_rows}</tbody>
    </table>
  </div>
  <p class="mt-4 text-sm text-cozy-wood">Join the <a href="{esc(page['officialLink']['href'])}" target="_blank" rel="noopener noreferrer" class="guide-link">{esc(page['officialLink']['label'])}</a> for community suggestion threads, or check our <a href="/contact/" class="guide-link">Official Support &amp; Contact directory</a> if you need account or bug assistance.</p>
</section>
"""
    return sections_html, toc


def render_page(page: dict, updated: str, updated_display: str, shell: dict, root: Path = ROOT) -> str:
    canonical = "https://heartopia.life" + page["route"]
    hero_url = "https://heartopia.life" + page["heroImage"]

    if page["id"] == "is-heartopia-pay-to-win":
        body_sections, toc = render_p2w_sections(page, root)
    elif page["id"] == "player-feedback-wishlist":
        body_sections, toc = render_wishlist_sections(page, root)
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
        if '<section id="faq"' not in full_html:
            raise RuntimeError(f"Self-test failed: missing #faq in {page['route']}")
        mut = copy.deepcopy(page)
        if page["id"] == "is-heartopia-pay-to-win":
            orig_n = len(page["f2pSources"])
            mut["f2pSources"].pop()
            mut_html = render_page(mut, data["updated"], data["updatedDisplay"], shell, ROOT)
            if f"({orig_n - 1} Sources)" not in mut_html or f"({orig_n} Sources)" in mut_html:
                raise RuntimeError("Self-test failed: f2pSources count did not derive dynamically")
        elif page["id"] == "player-feedback-wishlist":
            orig_n = len(page["wishlistRows"])
            mut["wishlistRows"].pop()
            mut_html = render_page(mut, data["updated"], data["updatedDisplay"], shell, ROOT)
            if f"Top Requests ({orig_n - 1} Areas)" not in mut_html:
                raise RuntimeError("Self-test failed: wishlistRows count did not derive dynamically")
        mut2 = copy.deepcopy(page)
        orig_faq = len(page["faqs"])
        mut2["faqs"].pop()
        mut2_html = render_page(mut2, data["updated"], data["updatedDisplay"], shell, ROOT)
        if mut2_html.count('class="faq-item"') != orig_faq - 1:
            raise RuntimeError(f"Self-test failed: FAQ count did not derive dynamically in {page['route']}")
    print("SELF-TEST PASS: build_player_insight_guides.py (2 pages + dynamic count & FAQ mutations)")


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
