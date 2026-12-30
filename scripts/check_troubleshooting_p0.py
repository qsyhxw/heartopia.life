#!/usr/bin/env python3
"""Validate Heartopia P0 troubleshooting pages (stdlib only)."""
import html as html_lib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "troubleshooting-p0-guides.json"
DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")

INBOUND_MAP = {
    "/troubleshooting/negative-heart-diamonds-muted/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "troubleshooting" / "top-up-not-received-order-error" / "index.html",
    ],
    "/troubleshooting/account-binding-steam-mobile-link/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "troubleshooting" / "login-glitch-overlapping" / "index.html",
    ],
    "/troubleshooting/lost-progress-new-uid-wrong-server/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "troubleshooting" / "login-glitch-overlapping" / "index.html",
    ],
    "/troubleshooting/lost-house-switched-blueprint/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "troubleshooting" / "lost-progress-new-uid-wrong-server" / "index.html",
    ],
    "/troubleshooting/top-up-not-received-order-error/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "troubleshooting" / "negative-heart-diamonds-muted" / "index.html",
    ],
    "/troubleshooting/home-door-permission-strangers-entering/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "guides" / "friends-invites-gifting" / "index.html",
        ROOT / "guides" / "building" / "index.html",
    ],
    "/ja/troubleshooting/home-door-permission-strangers-entering/": [
        ROOT / "ja" / "index.html",
        ROOT / "ja" / "guides" / "building" / "index.html",
        ROOT / "troubleshooting" / "home-door-permission-strangers-entering" / "index.html",
    ],
    "/troubleshooting/merge-two-accounts-transfer-items/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "troubleshooting" / "account-binding-steam-mobile-link" / "index.html",
        ROOT / "troubleshooting" / "lost-progress-new-uid-wrong-server" / "index.html",
    ],
    "/troubleshooting/cooking-glitch-stove-burnt-food/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "guides" / "cooking" / "index.html",
        ROOT / "guides" / "kitchen-upgrade" / "index.html",
    ],
    "/troubleshooting/cant-place-furniture-house-load-limit/": [
        ROOT / "guides" / "index.html",
        ROOT / "community" / "index.html",
        ROOT / "guides" / "decoration" / "index.html",
        ROOT / "guides" / "meteor-shower" / "index.html",
    ],
}


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    errors = []

    for page in data["pages"]:
        route = page["route"]
        html_path = ROOT / route.strip("/") / "index.html"
        if not html_path.is_file():
            errors.append(f"Missing generated HTML: {html_path.relative_to(ROOT).as_posix()}")
            continue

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
            min_desc, max_desc = (70, 130) if page.get("lang") == "ja" else (120, 155)
            if not (min_desc <= len(d) <= max_desc):
                errors.append(f"Description length {len(d)} outside {min_desc}-{max_desc} in {route}")

        for alt in page.get("alternates", []):
            expected_alt = f'rel="alternate" hreflang="{alt["hreflang"]}" href="https://heartopia.life{alt["href"]}"'
            if expected_alt not in text:
                errors.append(f"Missing hreflang link ({alt['hreflang']}) in {route}")

        fmt = page["dataFormat"]
        if f'data-format="{fmt}"' not in text:
            errors.append(f'Missing data-format="{fmt}" in {route}')

        main_m = re.search(r"<main\b[^>]*>([\s\S]*?)</main>", text)
        if not main_m:
            errors.append(f"Missing <main> in {route}")
        else:
            before_h2 = main_m.group(1).split("<h2", 1)[0]
            if "<ol" not in before_h2:
                errors.append(f"Missing first-screen <ol> before first H2 in {route}")

        sec = re.search(r'<section id="symptoms"[\s\S]*?<tbody>([\s\S]*?)</tbody>', text)
        n_rows = len(re.findall(r"<tr>", sec.group(1))) if sec else 0
        if n_rows != len(page["symptomRows"]):
            errors.append(f"symptomRows count mismatch in {route}: {n_rows} != {len(page['symptomRows'])}")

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

        for img_src in re.findall(r'<img\b[^>]*src="([^"]+)"', main_m.group(1) if main_m else ""):
            if img_src.startswith("/"):
                if not (ROOT / img_src.lstrip("/")).is_file():
                    errors.append(f"Missing image asset {img_src} referenced in {route}")

        if text.count("s.nitropay.com/ads-2368.js") != 1:
            errors.append(f"Expected 1 NitroPay ads-2368.js in {route}")
        if text.count("googletagmanager.com/gtag/js?id=G-FRJ91G3VRR") != 1:
            errors.append(f"Expected 1 GA4 tag in {route}")
        if text.count("stats.megabonk.org/script.js") != 1:
            errors.append(f"Expected 1 Umami tag in {route}")
        if text.count("createAd(") < 6:
            errors.append(f"Expected 6 NitroPay createAd calls in {route}")

        for src_p in INBOUND_MAP.get(route, []):
            if not src_p.is_file():
                errors.append(f"Missing inbound source page {src_p.relative_to(ROOT).as_posix()}")
                continue
            if f'href="{route}"' not in src_p.read_text(encoding="utf-8"):
                errors.append(f"Missing inbound link to {route} in {src_p.relative_to(ROOT).as_posix()}")

    if errors:
        for err in errors:
            print("FAIL:", err)
        raise SystemExit(1)
    print(f"PASS check_troubleshooting_p0.py ({len(data['pages'])} pages, inbound links & integrations verified)")


if __name__ == "__main__":
    main()
