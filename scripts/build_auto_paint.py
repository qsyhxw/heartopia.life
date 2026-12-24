#!/usr/bin/env python3
"""Build Heartopia Auto Paint guide & safe pixel grid converter (/guides/auto-paint/) (stdlib only)."""
import argparse
import hashlib
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_HTML = ROOT / "guides" / "auto-paint" / "index.html"
CSS_FILE = ROOT / "assets" / "css" / "auto-paint.css"
JS_FILE = ROOT / "assets" / "js" / "auto-paint-planner.js"
BOARD_IMG = ROOT / "img" / "items" / "Drawing-Board.webp"
BOARD_CANVAS_IMG = ROOT / "img" / "guides" / "heartopia-drawing-board-canvas.webp"

UPDATED_DATE = "2026-12-24"

CANVAS_PRESETS = [
    {"id": "1x1-1", "ratio": "1:1 Square", "precision": "1x", "w": 30, "h": 30, "effort": "Beginner (fast hand-paint)"},
    {"id": "1x1-2", "ratio": "1:1 Square", "precision": "2x", "w": 50, "h": 50, "effort": "Balanced icons & emblems"},
    {"id": "1x1-3", "ratio": "1:1 Square", "precision": "3x", "w": 100, "h": 100, "effort": "Detailed portraits (multi-session)"},
    {"id": "1x1-4", "ratio": "1:1 Square", "precision": "4x", "w": 150, "h": 150, "effort": "Max square detail (high time cost)"},
    {"id": "16x9-1", "ratio": "16:9 Landscape", "precision": "1x", "w": 30, "h": 18, "effort": "Quick wide signs & banners"},
    {"id": "16x9-2", "ratio": "16:9 Landscape", "precision": "2x", "w": 50, "h": 28, "effort": "Medium wall posters"},
    {"id": "16x9-3", "ratio": "16:9 Landscape", "precision": "3x", "w": 100, "h": 56, "effort": "Scenic art & room murals"},
    {"id": "16x9-4", "ratio": "16:9 Landscape", "precision": "4x", "w": 140, "h": 84, "effort": "Max widescreen detail"},
    {"id": "4x3-1", "ratio": "4:3 Landscape", "precision": "1x", "w": 30, "h": 24, "effort": "Simple framed art"},
    {"id": "4x3-2", "ratio": "4:3 Landscape", "precision": "2x", "w": 50, "h": 38, "effort": "Standard paintings & clothing motifs"},
    {"id": "4x3-3", "ratio": "4:3 Landscape", "precision": "3x", "w": 100, "h": 76, "effort": "High-detail wall canvases"},
    {"id": "4x3-4", "ratio": "4:3 Landscape", "precision": "4x", "w": 150, "h": 114, "effort": "Max 4:3 detail (17,100 pixels)"},
]

METHODS = [
    {
        "name": "In-Game Drawing Board (Manual)",
        "platforms": "PC, Android, iOS",
        "touches_input": "Native game UI only",
        "risk_label": "Zero risk",
        "risk_class": "badge-safe",
        "verdict": "Built-in Drawing Board unlocked at DG Level 14 (2,000 Gold from Ka Ching). Pair with the bucket-fill tool for large backgrounds.",
    },
    {
        "name": "Browser Pixel Grid Reference (This Page)",
        "platforms": "PC, Android, iOS",
        "touches_input": "No (runs only in your browser)",
        "risk_label": "Zero risk",
        "risk_class": "badge-safe",
        "verdict": "Converts any photo into exact Heartopia canvas grids with 10-pixel rulers and color counts so you can redraw safely by hand.",
    },
    {
        "name": "Mobile Transparent Reference Overlay",
        "platforms": "Android, iOS (split-screen / PiP)",
        "touches_input": "No (visual overlay only)",
        "risk_label": "Low risk",
        "risk_class": "badge-caution",
        "verdict": "Displays a static reference grid over or beside the game screen. Safe only if the app does NOT request automated touch/click input.",
    },
    {
        "name": "Auto-Paint Macros & Clicker Bots (GitHub / Python / Paid)",
        "platforms": "Windows PC / Emulators",
        "touches_input": "Yes (simulated mouse/touch clicks)",
        "risk_label": "High ban risk",
        "risk_class": "badge-high",
        "verdict": "Tools that control your cursor to click palette swatches and canvas cells violate online-game automation rules and risk suspension or malware.",
    },
]

FAQS = [
    (
        "Does Heartopia have an official built-in auto paint feature?",
        "No. Heartopia does not include an official auto-paint or image-import button. All custom artwork, clothing patterns, and furniture designs must be drawn inside the in-game Drawing Board (unlocked at D.G. Member Level 14 from Ka Ching for 2,000 Gold).",
    ),
    (
        "Can you get banned for using a Heartopia auto painter or painting bot?",
        "Yes, there is real account risk. Third-party auto-paint scripts and GitHub Python clickers simulate rapid mouse or touch inputs directly inside the game window, which can violate online-game Terms of Service and trigger anti-cheat warnings, temporary 3-day lockouts, or longer suspensions.",
    ),
    (
        "Is there a safe Heartopia auto paint option for Android or iOS mobile?",
        "Avoid any mobile app that requests Accessibility Service auto-tapping permissions. On Android and iOS, the safest option is using this browser Pixel Reference Generator to export a numbered grid PNG and viewing it in split-screen, picture-in-picture, or on a second device while painting by hand.",
    ),
    (
        "What canvas pixel sizes does Heartopia's Drawing Board use?",
        "Based on community-reported canvas measurements across the 1x to 4x precision tiers, 1:1 square canvases map to 30x30, 50x50, 100x100, and 150x150 pixels; 16:9 canvases map to 30x18, 50x28, 100x56, and 140x84; and 4:3 canvases map to 30x24, 50x38, 100x76, and 150x114.",
    ),
    (
        "How can I hand-paint detailed art faster without risking an auto-clicker?",
        "Generate a 12-to-16 color reference grid on this page, start with the 30x30 or 50x50 tier for fast results, use the bucket-fill tool on the largest pixel-count color first, and then work section by section using the 10-pixel ruler lines.",
    ),
]

DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")


def esc(value: str) -> str:
    return html_lib.escape(str(value), quote=True)


def sha12(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Missing required asset: {path}")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:12]


def webp_dimensions(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        raise ValueError(f"Unsupported image format (expected WebP): {path}")
    chunk = b[12:16]
    if chunk == b"VP8X":
        w = 1 + int.from_bytes(b[24:27], "little")
        h = 1 + int.from_bytes(b[27:30], "little")
        return w, h
    if chunk == b"VP8 ":
        w = struct.unpack("<H", b[26:28])[0] & 0x3FFF
        h = struct.unpack("<H", b[28:30])[0] & 0x3FFF
        return w, h
    if chunk == b"VP8L":
        bits = struct.unpack("<I", b[21:25])[0]
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        return w, h
    raise ValueError(f"Unknown WebP chunk {chunk!r} in {path}")


def json_ld_dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2).replace("<", "\\u003c")


def render_html(presets=None, root: Path = ROOT) -> str:
    presets = CANVAS_PRESETS if presets is None else presets
    preset_count = len(presets)
    css_v = sha12(root / "assets" / "css" / "auto-paint.css")
    js_v = sha12(root / "assets" / "js" / "auto-paint-planner.js")

    board_path = root / "img" / "items" / "Drawing-Board.webp"
    board_w, board_h = webp_dimensions(board_path)

    canvas_img_path = root / "img" / "guides" / "heartopia-drawing-board-canvas.webp"
    has_gameplay_frame = canvas_img_path.is_file()
    if has_gameplay_frame:
        frame_w, frame_h = webp_dimensions(canvas_img_path)
    else:
        frame_w, frame_h = 0, 0

    title = "Heartopia Auto Paint: Ban Risk, Safe Pixel Grid Tool & Sizes"
    description = (
        f"Is Heartopia auto paint safe? Check macro ban risks on PC and mobile, "
        f"all {preset_count} Drawing Board canvas sizes, and use our safe browser pixel grid converter."
    )
    canonical = "https://heartopia.life/guides/auto-paint/"
    og_image = (
        "https://heartopia.life/img/guides/heartopia-drawing-board-canvas.webp"
        if has_gameplay_frame
        else "https://heartopia.life/img/items/Drawing-Board.webp"
    )

    ld_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": f"{canonical}#webpage",
                "url": canonical,
                "name": title,
                "description": description,
                "inLanguage": "en",
                "isPartOf": {"@type": "WebSite", "name": "Heartopia.Life", "url": "https://heartopia.life/"},
            },
            {
                "@type": "Article",
                "@id": f"{canonical}#article",
                "headline": title,
                "description": description,
                "author": {"@type": "Organization", "name": "Heartopia.Life"},
                "publisher": {
                    "@type": "Organization",
                    "name": "Heartopia.Life",
                    "logo": {"@type": "ImageObject", "url": "https://heartopia.life/favicon-96x96.png"},
                },
                "datePublished": UPDATED_DATE,
                "dateModified": UPDATED_DATE,
                "mainEntityOfPage": {"@id": f"{canonical}#webpage"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://heartopia.life/"},
                    {"@type": "ListItem", "position": 2, "name": "Guides", "item": "https://heartopia.life/guides/"},
                    {"@type": "ListItem", "position": 3, "name": "Auto Paint Guide", "item": canonical},
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a},
                    }
                    for q, a in FAQS
                ],
            },
        ],
    }

    preset_options_html = "\n".join(
        f'              <option value="{esc(p["id"])}"{" selected" if p["id"] == "1x1-2" else ""}>'
        f'{esc(p["ratio"])} — {p["w"]}x{p["h"]} ({esc(p["precision"])} Precision)</option>'
        for p in presets
    )

    methods_rows_html = "\n".join(
        f"""            <tr>
              <td><strong>{esc(m["name"])}</strong></td>
              <td>{esc(m["platforms"])}</td>
              <td>{esc(m["touches_input"])}</td>
              <td><span class="badge {esc(m["risk_class"])}">{esc(m["risk_label"])}</span></td>
              <td>{esc(m["verdict"])}</td>
            </tr>"""
        for m in METHODS
    )

    canvas_rows_html = "\n".join(
        f"""            <tr>
              <td><strong>{esc(p["ratio"])}</strong></td>
              <td>{esc(p["precision"])}</td>
              <td>{p["w"]} &times; {p["h"]}</td>
              <td>{p["w"] * p["h"]:,}</td>
              <td>{esc(p["effort"])}</td>
            </tr>"""
        for p in presets
    )

    gameplay_section_html = ""
    if has_gameplay_frame:
        gameplay_section_html = f"""
    <section id="in-game-preview" class="content-section">
      <h2>In-Game Drawing Board Layout Preview</h2>
      <p class="section-lead">Once unlocked at D.G. Member Level 14 (2,000 Gold from Ka Ching), place the Drawing Board in your home to access pixel grid tiers, brush sizes, and color swatches directly inside Heartopia.</p>
      <figure class="media-figure">
        <img src="/img/guides/heartopia-drawing-board-canvas.webp" alt="Heartopia in-game Drawing Board painting interface showing the pixel grid canvas, tool bar, and color palette" width="{frame_w}" height="{frame_h}" loading="lazy">
        <figcaption>In-game Drawing Board interface showing the canvas grid, brush tools, and swatch palette used for manual pixel painting.</figcaption>
      </figure>
    </section>"""

    faq_items_html = "\n".join(
        f"""        <details class="faq-item"{" open" if idx == 0 else ""}>
          <summary>{esc(q)}</summary>
          <p>{esc(a)}</p>
        </details>"""
        for idx, (q, a) in enumerate(FAQS)
    )

    html_out = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"><script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag() {{ dataLayer.push(arguments); }}
    gtag('js', new Date());
    gtag('config', 'G-FRJ91G3VRR');
  </script>
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <meta name="author" content="Heartopia.Life">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:site_name" content="Heartopia.Life">
  <meta property="og:image" content="{esc(og_image)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{esc(og_image)}">
  <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="shortcut icon" href="/favicon.ico">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="stylesheet" href="/assets/css/auto-paint.css?v={css_v}">
  <script type="application/ld+json">
{json_ld_dump(ld_graph)}
  </script>
  <!-- NitroPay Global Header -->
  <script data-cfasync="false">window.nitroAds=window.nitroAds||{{createAd:function(){{return new Promise(e=>{{window.nitroAds.queue.push(["createAd",arguments,e])}})}},addUserToken:function(){{window.nitroAds.queue.push(["addUserToken",arguments])}},queue:[]}};</script>
  <script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script>
</head>
<body data-format="other">
  <header class="site-header">
    <div class="header-inner">
      <a href="/" class="brand">
        <img src="/favicon-96x96.png" alt="" width="28" height="28">
        <span>Heartopia<span class="brand-accent">.Life</span></span>
      </a>
      <nav aria-label="Primary">
        <ul class="nav-links">
          <li><a href="/guides/map/">Map</a></li>
          <li><a href="/codes/">Codes</a></li>
          <li><a href="/guides/" aria-current="page">Guides</a></li>
          <li><a href="/hobbies/">Hobbies</a></li>
          <li><a href="/events/">Events</a></li>
          <li><a href="/database/">Database</a></li>
          <li><a href="/tools/">Tools</a></li>
        </ul>
      </nav>
      <button id="ap-menu-toggle" class="menu-toggle" type="button" aria-expanded="false" aria-controls="ap-mobile-menu">Menu</button>
    </div>
    <div id="ap-mobile-menu" class="mobile-menu">
      <ul>
        <li><a href="/guides/map/">Map</a></li>
        <li><a href="/codes/">Codes</a></li>
        <li><a href="/guides/">Guides</a></li>
        <li><a href="/hobbies/">Hobbies</a></li>
        <li><a href="/events/">Events</a></li>
        <li><a href="/database/">Database</a></li>
        <li><a href="/tools/">Tools</a></li>
      </ul>
    </div>
  </header>

  <main class="page-main">
    <nav class="breadcrumbs" aria-label="Breadcrumb">
      <a href="/">Home</a>
      <span aria-hidden="true">&rsaquo;</span>
      <a href="/guides/">Guides</a>
      <span aria-hidden="true">&rsaquo;</span>
      <span>Auto Paint Guide</span>
    </nav>

    <section class="hero-card">
      <div class="hero-grid">
        <div>
          <p class="meta-line">Heartopia.Life &middot; Updated {UPDATED_DATE}</p>
          <h1>Heartopia Auto Paint: Ban Risk, Canvas Sizes &amp; Safe Pixel Grid Tool</h1>
          <p class="hero-verdict">
            <strong>Short answer:</strong> Heartopia has <strong>no official auto-paint feature</strong>. Third-party mouse macros and Python painting bots simulate clicks inside the game client and carry real suspension risks. Use the <strong>zero-ban browser pixel grid converter</strong> below to map images to all {preset_count} Drawing Board sizes and hand-paint faster with bucket-fill priority.
          </p>
          <div class="hero-actions">
            <a href="#pixel-converter" class="btn btn-primary">Open Safe Pixel Converter</a>
            <a href="#comparison" class="btn btn-secondary">Check Ban Risk Table</a>
          </div>
        </div>
        <div class="hero-art">
          <img src="/img/items/Drawing-Board.webp" alt="Heartopia in-game wooden Drawing Board easel used for custom pixel art" width="{board_w}" height="{board_h}">
        </div>
      </div>
      <div class="quick-facts">
        <div class="fact-pill">
          <div class="fact-label">Official Auto Paint</div>
          <div class="fact-value">None (Manual Only)</div>
        </div>
        <div class="fact-pill">
          <div class="fact-label">Macro / Bot Risk</div>
          <div class="fact-value risk-high">High (Anti-Cheat / ToS)</div>
        </div>
        <div class="fact-pill">
          <div class="fact-label">Safe Alternative</div>
          <div class="fact-value risk-safe">Browser Pixel Grid</div>
        </div>
        <div class="fact-pill">
          <div class="fact-label">Canvas Presets</div>
          <div class="fact-value">{preset_count} Sizes (1x&ndash;4x)</div>
        </div>
      </div>
    </section>

    <nav class="toc-bar" aria-label="On this page">
      <a href="#pixel-converter">Safe Pixel Converter</a>
      <a href="#comparison">Ban Risk Comparison</a>
      <a href="#canvas-sizes">All {preset_count} Canvas Sizes</a>
      <a href="#mobile-pc">PC vs Android &amp; iOS</a>
      <a href="#faq">Auto Paint FAQ</a>
    </nav>

    <section id="pixel-converter" class="content-section">
      <h2>Safe Heartopia Pixel Grid Converter ({preset_count} Canvas Presets)</h2>
      <p class="section-lead">
        Upload any reference image to build a clean grid matching Heartopia's Drawing Board proportions. Everything runs locally in your browser&mdash;nothing is uploaded and nothing touches your game window or mouse.
      </p>
      <div class="planner-layout">
        <div class="planner-controls">
          <div class="filter-field">
            <label for="ap-image">Upload Reference Image (PNG / JPG / WebP)</label>
            <input id="ap-image" type="file" accept="image/*">
          </div>
          <div class="filter-field">
            <label for="ap-preset">Heartopia Canvas Preset ({preset_count} Sizes)</label>
            <select id="ap-preset">
{preset_options_html}
            </select>
          </div>
          <div class="control-row-2">
            <div class="filter-field">
              <label for="ap-colors">Max Colors (4&ndash;24)</label>
              <input id="ap-colors" type="number" min="4" max="24" value="12">
            </div>
            <div class="filter-field">
              <label for="ap-fit">Image Fit</label>
              <select id="ap-fit">
                <option value="contain">Contain (Full Art)</option>
                <option value="cover">Cover (Fill Canvas)</option>
              </select>
            </div>
          </div>
          <div class="checkbox-row">
            <label><input id="ap-grid" type="checkbox" checked> Show 10px Grid</label>
            <label><input id="ap-rulers" type="checkbox" checked> Show Coordinate Rulers</label>
          </div>
          <div class="planner-btn-row">
            <button id="ap-sample" type="button" class="btn btn-secondary">Load Sample Art</button>
            <button id="ap-download" type="button" class="btn btn-primary">Download Grid PNG</button>
          </div>
        </div>
        <div class="planner-stage">
          <div class="canvas-frame">
            <canvas id="ap-canvas" width="420" height="420" aria-label="Heartopia pixel grid reference preview"></canvas>
          </div>
          <p id="ap-status" class="planner-status" aria-live="polite">Loading sample 50x50 grid...</p>
          <div class="palette-table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Hex Color</th>
                  <th>Pixels</th>
                  <th>Share</th>
                  <th>Manual Painting Order</th>
                </tr>
              </thead>
              <tbody id="ap-palette-body">
                <tr>
                  <td>1</td>
                  <td>Sample loading</td>
                  <td>-</td>
                  <td>-</td>
                  <td>Bucket-fill base first</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <div id="heartopia_in_content" class="ad-slot"></div>

    <section id="comparison" class="content-section">
      <h2>Heartopia Auto Paint Safety &amp; Ban Risk Comparison</h2>
      <div class="warning-banner">
        <strong>Account Warning:</strong> Community desktop tools (such as GitHub Python image painters or paid clicker bots) automate mouse movement and palette clicks. Because they inject automated input into an online game, accounts using them face suspension warnings, temporary lockouts, or malware risk from unverified binaries.
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Method / Tool Type</th>
              <th>Platforms</th>
              <th>Touches Game Input?</th>
              <th>Account Risk</th>
              <th>Practical Verdict</th>
            </tr>
          </thead>
          <tbody>
{methods_rows_html}
          </tbody>
        </table>
      </div>
    </section>

    <section id="canvas-sizes" class="content-section">
      <h2>All {preset_count} Heartopia Drawing Board Canvas Sizes (Community-Reported)</h2>
      <p class="section-lead">
        Heartopia scales each Drawing Board canvas by aspect ratio and precision level (1x through 4x). Start with <strong>1x or 2x</strong> for quick signs and shirt emblems; reserve <strong>3x and 4x</strong> for multi-session wall murals.
      </p>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Aspect Ratio</th>
              <th>Precision Tier</th>
              <th>Pixel Grid</th>
              <th>Total Pixels</th>
              <th>Best For</th>
            </tr>
          </thead>
          <tbody>
{canvas_rows_html}
          </tbody>
        </table>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="ad-slot"></div>

    <section id="mobile-pc" class="content-section">
      <h2>PC vs Android &amp; iOS: Fastest Safe Painting Workflow</h2>
      <div class="card-grid-2">
        <div class="info-card">
          <h3>Android &amp; iOS Mobile Players</h3>
          <ol>
            <li><strong>Skip auto-clicker APKs:</strong> Do not grant Accessibility Service tap automation or install modified game clients.</li>
            <li><strong>Export the numbered grid PNG:</strong> Pick your canvas tier above (50x50 or 50x38 is ideal for touchscreens) and tap <em>Download Grid PNG</em>.</li>
            <li><strong>Paint in split-screen or on a second screen:</strong> Keep the grid open beside Heartopia or use a visual-only floating image viewer with zero touch injection.</li>
          </ol>
        </div>
        <div class="info-card">
          <h3>PC Players (No Macro Needed)</h3>
          <ol>
            <li><strong>Limit colors to 8&ndash;14 swatches:</strong> Fewer shades make palette matching much faster and keep artwork readable from across the room.</li>
            <li><strong>Bucket-fill the #1 color first:</strong> Follow the Palette Order table above&mdash;filling the largest background color in one click removes 30%&ndash;50% of manual work.</li>
            <li><strong>Block out 10x10 quadrants:</strong> Follow the darker 10-pixel grid lines to keep faces and proportions aligned without recounting from the corner.</li>
          </ol>
        </div>
      </div>
    </section>{gameplay_section_html}

    <div id="heartopia_in_content_3" class="ad-slot"></div>

    <section id="faq" class="content-section">
      <h2>Heartopia Auto Paint FAQ</h2>
      <div class="faq-list">
{faq_items_html}
      </div>
    </section>

    <section class="content-section">
      <h2>Related Heartopia Painting &amp; Safety Guides</h2>
      <div class="related-grid">
        <a href="/guides/painting-tools/" class="related-card">
          <div class="related-title">Painting Tools &amp; Drawing Board</div>
          <div class="related-desc">DG Level 14 unlock quest, Paint Can, Tailoring Ticket, and Drawing Pad fixes.</div>
        </a>
        <a href="/guides/gallery/" class="related-card">
          <div class="related-title">Design Gallery Guide</div>
          <div class="related-desc">Unlock Brushstroke Whimsy and browse or save custom designs.</div>
        </a>
        <a href="/guides/cheats-trainer-truth/" class="related-card">
          <div class="related-title">Mods &amp; Auto Clicker Truth</div>
          <div class="related-desc">Full account-safety breakdown for trainers, mod APKs, and clicker tools.</div>
        </a>
        <a href="/guides/decoration/" class="related-card">
          <div class="related-title">Home Decoration Guide</div>
          <div class="related-desc">Pair custom canvas art and painted furniture with room color palettes.</div>
        </a>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="footer-grid">
      <div>
        <a href="/" class="brand" style="color:#ffffff;">
          <img src="/favicon-96x96.png" alt="" width="28" height="28">
          <span>Heartopia<span style="color:#a8c686;">.Life</span></span>
        </a>
        <p style="margin:10px 0 0;color:#dfd2c2;font-size:0.88rem;">Unofficial Heartopia fan guide and browser tools. Not affiliated with XD Entertainment.</p>
      </div>
      <div class="footer-col">
        <h2>Painting &amp; Building</h2>
        <a href="/guides/painting-tools/">Painting Tools Guide</a>
        <a href="/guides/gallery/">Design Gallery</a>
        <a href="/guides/decoration/">Decoration Guide</a>
        <a href="/guides/house-ideas/">House Ideas</a>
      </div>
      <div class="footer-col">
        <h2>Core Tools &amp; Guides</h2>
        <a href="/tools/spreadsheet/">Guide Spreadsheet</a>
        <a href="/codes/">Active Codes</a>
        <a href="/events/whimsy-business-wave/">Whimsy Business Wave</a>
        <a href="/guides/cheats-trainer-truth/">Mods &amp; Safety Guide</a>
      </div>
    </div>
    <div class="footer-bottom">
      <p style="margin:0;">&copy; 2026 Heartopia.Life</p>
      <nav class="footer-legal" aria-label="Site information">
        <a href="/about/">About</a>
        <a href="/contact/">Contact</a>
        <a href="/privacy/">Privacy Policy</a>
      </nav>
    </div>
  </footer>

  <script src="/assets/js/auto-paint-planner.js?v={js_v}"></script>
  <!-- NitroPay Ad Units -->
  <script>
    if (window['nitroAds']) {{
      window['nitroAds'].createAd('heartopia_anchor', {{
        "format": "anchor-v2",
        "anchor": "bottom",
        "anchorBgColor": "rgb(0 0 0 / 80%)",
        "anchorClose": true,
        "anchorPersistClose": false,
        "anchorStickyOffset": 0,
        "mediaQuery": "(max-width: 1024px)",
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "top-right" }}
      }});
      window['nitroAds'].createAd('heartopia_floating_video', {{
        "format": "floating",
        "floating": {{ "position": "left" }},
        "mediaQuery": "(min-width: 1025px)",
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "top-left" }}
      }});
      window['nitroAds'].createAd('heartopia_side_rail', {{
        "format": "rail",
        "rail": "right",
        "railOffsetTop": 0,
        "railOffsetBottom": 0,
        "railCollisionWhitelist": [],
        "railCloseColor": "#666666",
        "railSpacing": 10,
        "railStack": false,
        "railStickyTop": 70,
        "railVerticalAlign": "top",
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "top-left" }},
        "mediaQuery": "(min-width: 1025px)"
      }});
      window['nitroAds'].createAd('heartopia_in_content', {{
        "format": "display",
        "sizes": [[970, 90], [970, 250], [728, 90], [300, 250], [320, 100], [320, 50]],
        "collapseEmpty": true,
        "renderVisibleOnly": true,
        "visibleMargin": 800,
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "bottom-right" }}
      }});
      window['nitroAds'].createAd('heartopia_in_content_2', {{
        "format": "display",
        "sizes": [[970, 90], [970, 250], [728, 90], [300, 250], [320, 100], [320, 50]],
        "collapseEmpty": true,
        "renderVisibleOnly": true,
        "visibleMargin": 800,
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "bottom-right" }}
      }});
      window['nitroAds'].createAd('heartopia_in_content_3', {{
        "format": "display",
        "sizes": [[970, 90], [970, 250], [728, 90], [300, 250], [320, 100], [320, 50]],
        "collapseEmpty": true,
        "renderVisibleOnly": true,
        "visibleMargin": 800,
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "bottom-right" }}
      }});
    }}
  </script>
</body>
</html>
"""
    # Strip trailing whitespace on every line and enforce LF
    cleaned = "\n".join(line.rstrip(" \t") for line in html_out.splitlines()) + "\n"
    if DECOR_EMOJI_RE.search(cleaned):
        raise RuntimeError("Decorative emoji detected in generated auto-paint HTML")
    return cleaned


def run_self_test():
    full_html = render_html(CANVAS_PRESETS, ROOT)
    reduced_html = render_html(CANVAS_PRESETS[:-1], ROOT)
    expected_full = str(len(CANVAS_PRESETS))
    expected_reduced = str(len(CANVAS_PRESETS) - 1)
    if f"all {expected_full} Drawing Board canvas sizes" not in full_html:
        raise RuntimeError("Self-test failed: full meta count missing")
    if f"all {expected_reduced} Drawing Board canvas sizes" not in reduced_html:
        raise RuntimeError("Self-test failed: mutated meta count did not update")
    if f"All {expected_reduced} Heartopia Drawing Board Canvas Sizes" not in reduced_html:
        raise RuntimeError("Self-test failed: mutated table heading count did not update")
    if f"{expected_reduced} Sizes (1x&ndash;4x)" not in reduced_html:
        raise RuntimeError("Self-test failed: mutated hero fact count did not update")
    print(f"PASS build_auto_paint.py --self-test (mutation {expected_full} -> {expected_reduced})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return
    html_out = render_html(CANVAS_PRESETS, ROOT)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_bytes(html_out.encode("utf-8"))
    print(f"Built {OUT_HTML.relative_to(ROOT).as_posix()} ({len(html_out)} bytes, {len(CANVAS_PRESETS)} presets)")


if __name__ == "__main__":
    main()
