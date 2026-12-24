#!/usr/bin/env python3
"""Validate Heartopia Auto Paint guide (/guides/auto-paint/), assets, counts, and inbound links (stdlib only)."""
import hashlib
import html as html_lib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "guides" / "auto-paint" / "index.html"
CSS_FILE = ROOT / "assets" / "css" / "auto-paint.css"
JS_FILE = ROOT / "assets" / "js" / "auto-paint-planner.js"
BOARD_IMG = ROOT / "img" / "items" / "Drawing-Board.webp"

INBOUND_PAGES = [
    ROOT / "guides" / "index.html",
    ROOT / "guides" / "painting-tools" / "index.html",
    ROOT / "guides" / "cheats-trainer-truth" / "index.html",
]

DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")


def sha12(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]


def main():
    errors = []
    for p in (PAGE, CSS_FILE, JS_FILE, BOARD_IMG, *INBOUND_PAGES):
        if not p.is_file():
            errors.append(f"Missing required file: {p.relative_to(ROOT).as_posix()}")
    if errors:
        for e in errors:
            print("FAIL:", e)
        raise SystemExit(1)

    raw_bytes = PAGE.read_bytes()
    if b"\r\n" in raw_bytes:
        errors.append("CRLF line endings found in guides/auto-paint/index.html (expected LF)")
    html = raw_bytes.decode("utf-8")

    # 1. Exact versioned asset hashes
    for asset_path, prefix in (
        (CSS_FILE, "/assets/css/auto-paint.css?v="),
        (JS_FILE, "/assets/js/auto-paint-planner.js?v="),
    ):
        expected_ref = f"{prefix}{sha12(asset_path)}"
        if expected_ref not in html:
            errors.append(f"Missing or stale asset hash reference: {expected_ref}")

    # 2. Title & description lengths + dynamic count parity (12 presets)
    title_m = re.search(r"<title>([^<]+)</title>", html)
    if not title_m:
        errors.append("Missing <title>")
    else:
        t = html_lib.unescape(title_m.group(1))
        if len(t) > 60:
            errors.append(f"Title too long ({len(t)} > 60): {t}")

    desc_m = re.search(r'<meta name="description" content="([^"]+)"', html)
    if not desc_m:
        errors.append("Missing meta description")
    else:
        d = html_lib.unescape(desc_m.group(1))
        if not (120 <= len(d) <= 155):
            errors.append(f"Meta description length {len(d)} outside 120-155")
        if "12 Drawing Board canvas sizes" not in d:
            errors.append("Meta description missing exact 12 preset count")

    # Partitioned block assertions for 12 presets
    select_m = re.search(r'<select id="ap-preset">([\s\S]*?)</select>', html)
    option_count = len(re.findall(r"<option\b", select_m.group(1))) if select_m else 0
    if option_count != 12:
        errors.append(f"Expected 12 <option> presets in #ap-preset, got {option_count}")

    sizes_m = re.search(r'<section id="canvas-sizes"[\s\S]*?<tbody>([\s\S]*?)</tbody>', html)
    size_rows = len(re.findall(r"<tr>", sizes_m.group(1))) if sizes_m else 0
    if size_rows != 12:
        errors.append(f"Expected 12 canvas size rows in #canvas-sizes, got {size_rows}")

    # 3. Visible FAQ parity with FAQPage JSON-LD
    faq_sec_m = re.search(r'<section id="faq"[\s\S]*?</section>', html)
    if not faq_sec_m:
        errors.append("Missing visible <section id=\"faq\">")
    ld_m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', html)
    if not ld_m:
        errors.append("Missing JSON-LD script")
    else:
        ld = json.loads(ld_m.group(1))
        faq_nodes = [n for n in ld.get("@graph", []) if n.get("@type") == "FAQPage"]
        if len(faq_nodes) != 1:
            errors.append(f"Expected 1 FAQPage node in JSON-LD, found {len(faq_nodes)}")
        elif faq_sec_m:
            visible_faq = html_lib.unescape(re.sub(r"<[^>]+>", " ", faq_sec_m.group(0)))
            visible_norm = re.sub(r"\s+", " ", visible_faq)
            for item in faq_nodes[0].get("mainEntity", []):
                q = re.sub(r"\s+", " ", item["name"]).strip()
                a = re.sub(r"\s+", " ", item["acceptedAnswer"]["text"]).strip()
                if q not in visible_norm or a not in visible_norm:
                    errors.append(f"FAQ mismatch between JSON-LD and visible #faq: {q}")

    # 4. Formatting, integrations & inbound links
    if DECOR_EMOJI_RE.search(html):
        errors.append("Decorative emoji found in guides/auto-paint/index.html")
    if any(line.endswith((" ", "\t")) for line in html.splitlines()):
        errors.append("Trailing whitespace found in guides/auto-paint/index.html")
    if 'data-format="other"' not in html:
        errors.append('Missing body data-format="other"')
    if html.count("s.nitropay.com/ads-2368.js") != 1:
        errors.append("Expected exactly 1 NitroPay ads-2368.js")
    if html.count("googletagmanager.com/gtag/js?id=G-FRJ91G3VRR") != 1:
        errors.append("Expected exactly 1 GA4 tag")
    if html.count("stats.megabonk.org/script.js") != 1:
        errors.append("Expected exactly 1 Umami script")

    for src_page in INBOUND_PAGES:
        txt = src_page.read_text(encoding="utf-8")
        if 'href="/guides/auto-paint/"' not in txt:
            errors.append(f"Missing inbound link to /guides/auto-paint/ in {src_page.relative_to(ROOT).as_posix()}")

    # 5. Verify Whimsy Business Wave #the-two-annies update & FAQ parity
    whimsy_path = ROOT / "events" / "whimsy-business-wave" / "index.html"
    whimsy_html = whimsy_path.read_text(encoding="utf-8")
    if 'id="the-two-annies"' not in whimsy_html:
        errors.append("Missing #the-two-annies anchor in events/whimsy-business-wave/index.html")
    if "December 26, 2026 at 6:00 AM (Server Time)" not in whimsy_html:
        errors.append("Missing Dec 26 6:00 AM time-gate answer in events/whimsy-business-wave/index.html")

    if errors:
        for e in errors:
            print("FAIL:", e)
        raise SystemExit(1)

    print("PASS check_auto_paint.py (12 presets, FAQ parity, 3 inbound links, NitroPay/GA4/Umami, Whimsy #the-two-annies)")


if __name__ == "__main__":
    main()
