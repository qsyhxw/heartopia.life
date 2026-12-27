#!/usr/bin/env python3
"""Validate Heartopia Picasso Moth Location guide (/guides/picasso-moth/) — stdlib only."""
import html as html_lib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "picasso-moth-guide.json"
DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")

INBOUND_SOURCES = [
    ROOT / "guides" / "index.html",
    ROOT / "guides" / "picasso" / "index.html",
    ROOT / "database" / "insects" / "index.html",
    ROOT / "events" / "whimsy-business-wave" / "index.html",
    ROOT / "events" / "whimsy-business-wave" / "rainbow-fish-event" / "index.html",
    ROOT / "hobbies" / "insect-catching" / "index.html",
]


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    route = data["route"]
    html_path = ROOT / route.strip("/") / "index.html"
    errors = []

    if not html_path.is_file():
        raise RuntimeError(f"Missing generated HTML: {html_path.relative_to(ROOT).as_posix()}")

    raw = html_path.read_bytes()
    if b"\r\n" in raw:
        errors.append(f"CRLF found in {route} (expected LF)")
    text = raw.decode("utf-8")

    if any(line.endswith((" ", "\t")) for line in text.splitlines()):
        errors.append(f"Trailing whitespace in {route}")
    if DECOR_EMOJI_RE.search(text):
        errors.append(f"Decorative emoji found in {route}")

    tm = re.search(r"<title>([^<]+)</title>", text)
    if not tm:
        errors.append(f"Missing <title> in {route}")
    else:
        t = html_lib.unescape(tm.group(1))
        if len(t) > 60:
            errors.append(f"Title > 60 chars ({len(t)}) in {route}: {t}")

    dm = re.search(r'<meta name="description" content="([^"]+)"', text)
    if not dm:
        errors.append(f"Missing meta description in {route}")
    else:
        d = html_lib.unescape(dm.group(1))
        if not (120 <= len(d) <= 155):
            errors.append(f"Description length {len(d)} outside 120-155 in {route}")

    if f'data-format="{data["dataFormat"]}"' not in text:
        errors.append(f'Missing data-format="{data["dataFormat"]}" in {route}')

    main_m = re.search(r"<main\b[^>]*>([\s\S]*?)</main>", text)
    if not main_m:
        errors.append(f"Missing <main> in {route}")
    else:
        before_h2 = main_m.group(1).split("<h2", 1)[0]
        if "<img" not in before_h2:
            errors.append(f"Missing first-screen <img> before first H2 in {route}")

    # Partitioned table row count assertions
    sec_star = re.search(r'<section id="insects-story"[\s\S]*?<tbody>([\s\S]*?)</tbody>', text)
    n_star = len(re.findall(r"<tr>", sec_star.group(1))) if sec_star else 0
    if n_star != len(data["starValues"]):
        errors.append(f"Star value row count mismatch: {n_star} != {len(data['starValues'])}")

    sec_whimsy = re.search(r'<section id="whimsy-insects"[\s\S]*?<tbody>([\s\S]*?)</tbody>', text)
    n_whimsy = len(re.findall(r"<tr>", sec_whimsy.group(1))) if sec_whimsy else 0
    if n_whimsy != len(data["whimsyInsects"]):
        errors.append(f"Whimsy insect row count mismatch: {n_whimsy} != {len(data['whimsyInsects'])}")

    sec_comp = re.search(r'<section id="vs-picasso-bug"[\s\S]*?<tbody>([\s\S]*?)</tbody>', text)
    n_comp = len(re.findall(r"<tr>", sec_comp.group(1))) if sec_comp else 0
    if n_comp != len(data["comparisonRows"]):
        errors.append(f"Comparison row count mismatch: {n_comp} != {len(data['comparisonRows'])}")

    # Visible FAQ parity with FAQPage JSON-LD
    faq_sec = re.search(r'<section id="faq"[\s\S]*?</section>', text)
    ld_m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', text)
    if not faq_sec or not ld_m:
        errors.append(f"Missing visible #faq or JSON-LD in {route}")
    else:
        ld = json.loads(ld_m.group(1))
        faq_nodes = [n for n in ld.get("@graph", []) if n.get("@type") == "FAQPage"]
        if len(faq_nodes) != 1:
            errors.append(f"Expected 1 FAQPage node in {route}, got {len(faq_nodes)}")
        else:
            vis_norm = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", faq_sec.group(0))))
            for item in faq_nodes[0].get("mainEntity", []):
                q = re.sub(r"\s+", " ", item["name"]).strip()
                a = re.sub(r"\s+", " ", item["acceptedAnswer"]["text"]).strip()
                if q not in vis_norm or a not in vis_norm:
                    errors.append(f"FAQ mismatch in {route}: {q}")

    # Images exist on disk
    for img_src in re.findall(r'<img\b[^>]*src="([^"]+)"', main_m.group(1) if main_m else ""):
        if img_src.startswith("/"):
            if not (ROOT / img_src.lstrip("/")).is_file():
                errors.append(f"Missing image asset {img_src} referenced in {route}")

    # Exact whitelisted integrations
    if text.count("s.nitropay.com/ads-2368.js") != 1:
        errors.append(f"Expected 1 NitroPay ads-2368.js in {route}")
    if text.count("googletagmanager.com/gtag/js?id=G-FRJ91G3VRR") != 1:
        errors.append(f"Expected 1 GA4 tag in {route}")
    if text.count("stats.megabonk.org/script.js") != 1:
        errors.append(f"Expected 1 Umami tag in {route}")
    if text.count("createAd(") < 6:
        errors.append(f"Expected 6 NitroPay createAd calls in {route}")

    # Inbound links
    for src_p in INBOUND_SOURCES:
        if not src_p.is_file():
            errors.append(f"Missing inbound source page {src_p.relative_to(ROOT).as_posix()}")
            continue
        if f'href="{route}"' not in src_p.read_text(encoding="utf-8"):
            errors.append(f"Missing inbound link to {route} in {src_p.relative_to(ROOT).as_posix()}")

    if errors:
        for err in errors:
            print("FAIL:", err)
        raise SystemExit(1)
    print(f"PASS check_picasso_moth_guide.py (1 page, {len(INBOUND_SOURCES)} inbound links & integrations verified)")


if __name__ == "__main__":
    main()
