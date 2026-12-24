#!/usr/bin/env python3
"""Validate Heartopia Guide Spreadsheet page, assets, icons, and hub wiring (stdlib only)."""
import hashlib
import html as html_lib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "tools" / "spreadsheet" / "index.html"
DATA_JS = ROOT / "assets" / "js" / "guide-spreadsheet-data.js"
LOGIC_JS = ROOT / "assets" / "js" / "guide-spreadsheet.js"
CSS_FILE = ROOT / "assets" / "css" / "guide-spreadsheet.css"
TOOLS_HUB = ROOT / "tools" / "index.html"
DB_HUB = ROOT / "database" / "index.html"

DECOR_EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")


def sha12(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]


def main():
    errors = []
    for p in (PAGE, DATA_JS, LOGIC_JS, CSS_FILE, TOOLS_HUB, DB_HUB):
        if not p.is_file():
            errors.append(f"Missing required file: {p.relative_to(ROOT).as_posix()}")
    if errors:
        for e in errors:
            print("FAIL:", e)
        raise SystemExit(1)

    html = PAGE.read_text(encoding="utf-8")
    raw_js = DATA_JS.read_text(encoding="utf-8")
    prefix = "window.heartopiaSpreadsheetData="
    if not raw_js.startswith(prefix) or not raw_js.rstrip().endswith(";"):
        errors.append("guide-spreadsheet-data.js does not match expected assignment wrapper")
        payload = None
    else:
        payload = json.loads(raw_js[len(prefix):].rstrip()[:-1])

    # 1. Verify exact asset version hashes
    for asset_path, url_prefix in (
        (CSS_FILE, "/assets/css/guide-spreadsheet.css?v="),
        (DATA_JS, "/assets/js/guide-spreadsheet-data.js?v="),
        (LOGIC_JS, "/assets/js/guide-spreadsheet.js?v="),
    ):
        expected_ref = f"{url_prefix}{sha12(asset_path)}"
        if expected_ref not in html:
            errors.append(f"Stale or missing versioned asset ref: {expected_ref}")

    # 2. Verify counts match data/heartopia-*.json and partitioned HTML blocks
    if payload:
        source_counts = {
            "recipes": len(json.loads((ROOT / "data/heartopia-recipes.json").read_text(encoding="utf-8"))["recipes"]),
            "fish": len(json.loads((ROOT / "data/heartopia-fish.json").read_text(encoding="utf-8"))["fish"]),
            "birds": len(json.loads((ROOT / "data/heartopia-birds.json").read_text(encoding="utf-8"))["birds"]),
            "insects": len(json.loads((ROOT / "data/heartopia-insects.json").read_text(encoding="utf-8"))["insects"]),
            "achievements": len(json.loads((ROOT / "data/heartopia-achievements.json").read_text(encoding="utf-8"))["achievements"]),
            "collectibles": len(json.loads((ROOT / "data/heartopia-collectibles.json").read_text(encoding="utf-8"))["collectibles"]),
            "ingredients": len(json.loads((ROOT / "data/heartopia-ingredients.json").read_text(encoding="utf-8"))["ingredients"]),
            "items": len(json.loads((ROOT / "data/heartopia-items.json").read_text(encoding="utf-8"))["items"]),
            "crops": len(json.loads((ROOT / "data/heartopia-crops.json").read_text(encoding="utf-8"))["crops"]),
            "npcs": len(json.loads((ROOT / "data/heartopia-npcs.json").read_text(encoding="utf-8"))["npcs"]),
            "wildlife": len(json.loads((ROOT / "data/heartopia-wildlife.json").read_text(encoding="utf-8"))["wildlife"]),
            "flowers": len(json.loads((ROOT / "data/heartopia-flowers.json").read_text(encoding="utf-8"))["flowers"]),
        }
        expected_total = sum(source_counts.values())
        if payload.get("sheetCount") != 12 or len(payload.get("sheets", [])) != 12:
            errors.append(f"Expected 12 sheets in payload, got {payload.get('sheetCount')}")
        if payload.get("totalEntries") != expected_total:
            errors.append(f"Payload totalEntries={payload.get('totalEntries')} != source total {expected_total}")

        missing_imgs = []
        for s in payload.get("sheets", []):
            sid = s["id"]
            if len(s["rows"]) != source_counts.get(sid):
                errors.append(f"Sheet {sid} row count {len(s['rows'])} != source {source_counts.get(sid)}")
            tab_m = re.search(rf'id="sheet-{re.escape(sid)}"[\s\S]*?<span class="sheet-tab-count">(\d+)</span>', html)
            if not tab_m or int(tab_m.group(1)) != len(s["rows"]):
                errors.append(f"Tab count mismatch in HTML for sheet {sid}")
            if not (ROOT / s["icon"].lstrip("/")).is_file():
                missing_imgs.append(s["icon"])
            for r in s["rows"]:
                img = r.get("image") or ""
                if not img or not (ROOT / img.lstrip("/")).is_file():
                    missing_imgs.append(f"{sid}:{r['cells'].get('name')}:{img}")
        if missing_imgs:
            errors.append(f"Missing disk images ({len(missing_imgs)}): {missing_imgs[:5]}")

        meta_m = re.search(r'<meta name="description" content="([^"]+)"', html)
        if not meta_m or str(expected_total) not in meta_m.group(1):
            errors.append("Meta description missing exact totalEntries")
        elif len(html_lib.unescape(meta_m.group(1))) > 155:
            errors.append(f"Meta description length {len(html_lib.unescape(meta_m.group(1)))} > 155")

        title_m = re.search(r"<title>([^<]+)</title>", html)
        if not title_m or len(html_lib.unescape(title_m.group(1))) > 60:
            errors.append(f"Title length {len(html_lib.unescape(title_m.group(1))) if title_m else 0} > 60")

        faq_m = re.search(r'<section class="content-section" id="faq">([\s\S]*?)</section>', html)
        if not faq_m or str(expected_total) not in faq_m.group(1):
            errors.append("#faq section missing exact totalEntries")

    # 3. No decorative emoji, no trailing whitespace, no bulk CSV/TSV export controls, valid NitroPay + GA4 + Umami
    logic_src = LOGIC_JS.read_text(encoding="utf-8")
    for forbidden in ("export-current-csv", "export-master-csv", "copy-sheets-tsv", "Download Sheet (.csv)", "buildMasterCsv"):
        if forbidden in html or forbidden in logic_src:
            errors.append(f"Forbidden bulk export control/code still present: {forbidden}")
    if DECOR_EMOJI.search(html):
        errors.append("Decorative emoji detected in tools/spreadsheet/index.html")
    if any(line.endswith((" ", "\t")) for line in html.splitlines()):
        errors.append("Trailing whitespace detected in tools/spreadsheet/index.html")
    if 'data-format="database"' not in html:
        errors.append('Missing body data-format="database"')
    if html.count("s.nitropay.com/ads-2368.js") != 1:
        errors.append("Expected exactly 1 NitroPay ads-2368.js script")
    if html.count("googletagmanager.com/gtag/js?id=G-FRJ91G3VRR") != 1:
        errors.append("Expected exactly 1 GA4 script")
    if 'data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"' not in html:
        errors.append("Missing Umami analytics script")

    # 4. Hub inbound links (>= 2) and protected TDK preservation
    tools_html = TOOLS_HUB.read_text(encoding="utf-8")
    db_html = DB_HUB.read_text(encoding="utf-8")
    if 'href="/tools/spreadsheet/"' not in tools_html:
        errors.append("tools/index.html missing link to /tools/spreadsheet/")
    if 'href="/tools/spreadsheet/"' not in db_html:
        errors.append("database/index.html missing link to /tools/spreadsheet/")
    if "<title>Heartopia Tools: Calculators & Interactive Helpers</title>" not in tools_html:
        errors.append("Protected title changed on tools/index.html")
    if "<title>Heartopia Database Hub: Fish, Insects, Birds, Recipes & Tools</title>" not in db_html:
        errors.append("Protected title changed on database/index.html")

    if errors:
        for e in errors:
            print("FAIL:", e)
        raise SystemExit(1)
    print(f"SPREADSHEET_CHECK_PASS: 12 sheets, {payload['totalEntries']} rows, all icons verified, hubs linked, protected TDKs intact")


if __name__ == "__main__":
    main()
