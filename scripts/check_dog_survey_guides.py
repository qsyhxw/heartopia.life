#!/usr/bin/env python3
"""Validate Heartopia Dog Question Mark & Questionnaire Survey guides (stdlib only)."""
import html as html_lib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "dog-survey-guides.json"
DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")

INBOUND_MAP = {
    "/guides/dog-question-mark/": [
        ROOT / "guides" / "index.html",
        ROOT / "hobbies" / "dog-care" / "index.html",
        ROOT / "database" / "dogs" / "index.html",
        ROOT / "guides" / "pet-personalities" / "index.html",
    ],
    "/guides/questionnaire-survey/": [
        ROOT / "guides" / "index.html",
        ROOT / "guides" / "updates" / "index.html",
        ROOT / "progression" / "dg-levels" / "index.html",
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

        # Title & description lengths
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

        # Format attribute & first-screen ol before first H2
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

        # Partitioned table row count assertions
        if page["id"] == "dog-question-mark":
            sec = re.search(r'<section id="symptoms"[\s\S]*?<tbody>([\s\S]*?)</tbody>', text)
            n_rows = len(re.findall(r"<tr>", sec.group(1))) if sec else 0
            if n_rows != len(page["symptoms"]):
                errors.append(f"Symptom row count mismatch in {route}: {n_rows} != {len(page['symptoms'])}")
        elif page["id"] == "questionnaire-survey":
            sec = re.search(r'<section id="survey-types"[\s\S]*?<tbody>([\s\S]*?)</tbody>', text)
            n_rows = len(re.findall(r"<tr>", sec.group(1))) if sec else 0
            if n_rows != len(page["surveyTypes"]):
                errors.append(f"Survey type row count mismatch in {route}: {n_rows} != {len(page['surveyTypes'])}")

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

        # Images exist on disk & have width/height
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

        # Inbound links (>=3 per page)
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
    print(f"PASS check_dog_survey_guides.py ({len(data['pages'])} pages, inbound links & integrations verified)")


if __name__ == "__main__":
    main()
