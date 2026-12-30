"""Strict stdlib-only validator for Garden Horizons Calculator GAME_HUB section."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
DATA = json.loads((ROOT / "data/garden-horizons-calculator-pages.json").read_text(encoding="utf-8"))

EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")
BANNED_RE = [
    re.compile(p, re.I)
    for p in [
        r"not tested by this site",
        r"we have not (?:personally )?tested",
        r"no gameplay test",
        r"source-based (?:guide|guidance)",
        r"community reports describe",
        r"decision framework",
        r"not an official tier list",
        r"\(opens in a new tab\)",
        r"external site, opens in a new tab",
    ]
]


def fail(msg: str) -> None:
    raise RuntimeError(f"Garden Horizons Calculator check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def verify_pages() -> None:
    plant_count = len(DATA["plants"])
    mut_count = len(DATA["mutations"])
    pages = DATA["pages"]
    require(len(pages) == 9, f"Expected 9 pages, got {len(pages)}")

    seen_titles = set()
    seen_descs = set()
    seen_canonicals = set()

    for page in pages:
        slug = page["slug"]
        rel = f"garden-horizons-calculator/{slug}/index.html" if slug else "garden-horizons-calculator/index.html"
        fpath = ROOT / rel
        require(fpath.is_file(), f"Missing generated HTML: {rel}")
        raw = fpath.read_bytes()
        require(b"\r\n" not in raw, f"CRLF detected in {rel}")
        html = raw.decode("utf-8")

        # No emojis anywhere in HTML
        require(not EMOJI_RE.search(html), f"Emoji detected in {rel}")

        # No cross-game CSS
        for other in ("loftia", "petit-planet", "witchbrook", "dreadmoor", "cozy-farm", "cozy-game", "run-man"):
            require(f"/assets/{other}/" not in html, f"Foreign game CSS/asset '{other}' leaked into {rel}")

        # Shared theme CSS + app.js loaded with matching 8-hex LF hash
        require("/assets/garden-horizons-calculator/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/garden-horizons-calculator/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/garden-horizons-calculator/hub.css?v=" in html, "Hub page missing hub.css")

        for asset_path, ver in re.findall(r'(?:href|src)="(/[^"?]+\.(?:css|js))\?v=([0-9a-f]{8})"', html):
            ap = ROOT / asset_path.lstrip("/")
            require(ap.is_file(), f"Missing versioned asset {asset_path} in {rel}")
            expect_v = hashlib.sha256(ap.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
            require(ver == expect_v, f"Hash mismatch for {asset_path} in {rel}: {ver} != {expect_v}")

        # Unique Title, Description, Canonical, single H1
        tm = re.search(r"<title>(.*?)</title>", html, re.S)
        dm = re.search(r'<meta name="description" content="([^"]*)"', html)
        cm = re.search(r'<link rel="canonical" href="([^"]*)"', html)
        h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        require(tm and dm and cm, f"Missing meta tags in {rel}")
        require(len(h1s) == 1, f"Expected 1 H1 in {rel}, got {len(h1s)}")
        title = tm.group(1).strip()
        desc = dm.group(1).strip()
        canon = cm.group(1).strip()
        require(title not in seen_titles, f"Duplicate title: {title}")
        require(desc not in seen_descs, f"Duplicate description: {desc}")
        require(canon == SITE + page["url"], f"Canonical mismatch in {rel}: {canon}")
        seen_titles.add(title)
        seen_descs.add(desc)
        seen_canonicals.add(canon)

        # Header primary brand must return to /garden-horizons-calculator/ and never display host domain
        hm = re.search(r'<header class="gh-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="gh-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/garden-horizons-calculator/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into section header in {rel}")

        # 5-block footer link count 15-25 and More games only cross-game exit
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#garden-horizons-calculator" in f_links, f"Footer missing privacy anchor in {rel}")

        # Ad isolation check
        is_plain = bool(page.get("plain"))
        has_nitro = "s.nitropay.com/ads-2368.js" in html
        has_create_ad = "createAd('heartopia_anchor'" in html
        if is_plain:
            require(not has_nitro and not has_create_ad, f"Trust page {rel} must have ZERO ad scripts")
            require("heartopia_in_content" not in html, f"Trust page {rel} must have ZERO ad slots")
        else:
            require(has_nitro and has_create_ad, f"Regular page {rel} missing NitroPay baseline")
            for slot in ("heartopia_in_content", "heartopia_in_content_2"):
                require(f'id="{slot}"' in html, f"Regular page {rel} missing slot {slot}")
        require("G-FRJ91G3VRR" in html, f"Missing GA4 in {rel}")
        require("c26db431-b7f2-41af-8453-25f9017d12ff" in html, f"Missing Umami in {rel}")

        # Banned prose patterns
        main_m = re.search(r"<main[^>]*>([\s\S]*?)</main>", html)
        require(main_m is not None, f"Missing <main> in {rel}")
        main_txt = re.sub(r"<script[\s\S]*?</script>|<[^>]+>", " ", main_m.group(1))
        for pat in BANNED_RE:
            require(not pat.search(main_txt), f"Banned phrase {pat.pattern} found in {rel}")

        # All local <img> exist and have width/height
        for tag in re.findall(r"<img\b[^>]*>", html):
            sm = re.search(r'src="([^"]+)"', tag)
            require(sm is not None, f"<img> missing src in {rel}")
            src = sm.group(1)
            require(src.startswith("/assets/"), f"Non-local img src {src} in {rel}")
            require((ROOT / src.lstrip("/")).is_file(), f"Missing image file {src} in {rel}")
            require('width="' in tag and 'height="' in tag, f"Missing width/height on {src} in {rel}")

        # Specific page data assertions
        if slug == "plants-tier-list":
            rows = re.findall(r'<tr id="crop-([^"]+)"', html)
            require(len(rows) == plant_count, f"plants-tier-list rows {len(rows)} != {plant_count}")
        elif slug == "mutations":
            rows = re.findall(r'<tr id="mut-([^"]+)"', html)
            require(len(rows) == mut_count, f"mutations rows {len(rows)} != {mut_count}")


def verify_shared_wiring() -> None:
    # Sitemap contains all 7 URLs
    sm_path = ROOT / "sitemap.xml"
    tree = ET.parse(sm_path)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in tree.findall(".//s:loc", ns) if el.text}
    for page in DATA["pages"]:
        full = SITE + page["url"]
        require(full in locs, f"Missing from sitemap.xml: {full}")

    # Privacy page has anchor #garden-horizons-calculator
    priv = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="garden-horizons-calculator"' in priv, "privacy/index.html missing #garden-horizons-calculator section")

    # Root homepage #more-games directory link + /games/ full-directory entry
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    mg_m = re.search(r'<section id="more-games"[\s\S]*?</section>', idx)
    require(mg_m is not None, "index.html missing #more-games")
    require('href="/games/"' in mg_m.group(0), "index.html #more-games missing /games/ link")
    games_idx = (ROOT / "games/index.html").read_text(encoding="utf-8")
    require('href="/garden-horizons-calculator/"' in games_idx, "games/index.html missing /garden-horizons-calculator/ card")


def verify_calc_truth_table() -> None:
    # Pure Node check of the BigInt rational math contract against boundary cases (03 §8 v3.56)
    js_test = r"""
const fs = require('fs');
const code = fs.readFileSync('assets/garden-horizons-calculator/app.js', 'utf8');
const fnStart = code.indexOf('function parseDecimalToScaledBigInt');
const fnEnd = code.indexOf('function formatMoney');
if (fnStart === -1 || fnEnd === -1) throw new Error('Could not locate math functions');
const fn = new Function(code.slice(fnStart, fnEnd) + '; return { parseDecimalToScaledBigInt, formatScaledDecimal, calcExactPriceFromMilli, calcExactPrice };')();

function assertEq(actual, expect, label) {
  if (actual !== expect) throw new Error(`${label}: got ${actual}, expected ${expect}`);
}

// 1. Carrot avg weight 0.07kg, Lush 3x, None 1x, no mutations => 30 * 3 = 90
assertEq(fn.calcExactPrice(30, '0.07', '0.07', '3.0', 1, []).price, 90n, 'Carrot Lush');
// 2. Gold (5x) * Lush (3x) = 15x on Carrot => 30 * 15 = 450 (NOT 8x = 240)
assertEq(fn.calcExactPrice(30, '0.07', '0.07', '3.0', 5, []).price, 450n, 'Carrot Gold Lush 15x');
// 3. Double weight = 4x value on Carrot Lush => 30 * 4 * 3 = 360
assertEq(fn.calcExactPrice(30, '0.14', '0.07', '3.0', 1, []).price, 360n, 'Carrot 2x weight');
// 4. Additive mutations: Shocked (4.5x) + Starstruck (6.5x) => 10.0x => 30 * 3 * 10 = 900
assertEq(fn.calcExactPrice(30, '0.07', '0.07', '3.0', 1, [4.5, 6.5]).price, 900n, 'Shocked+Starstruck 10x');
// 5. Meteoric (10x) + Foggy (1.25x) => 10.25x => 1000 * 1 * 1 * 10.25 = 10250
assertEq(fn.calcExactPrice(1000, '0.10', '0.10', '1.0', 1, [10, 1.25]).price, 10250n, 'Meteoric+Foggy 10.25x');
// 6. IEEE-754 floor boundary case: 10250 * 1.40 exact = 14350
assertEq(fn.calcExactPrice(10250, '0.10', '0.10', '1.4', 1, []).price, 14350n, 'Exact BigInt floor 10250*1.4=14350');
// 7. B02 decimal half-up rounding: '4.0005' at 3 decimals => 4001n (not float 4000n)
assertEq(fn.parseDecimalToScaledBigInt('4.0005', 3, 1n, 5000000n), 4001n, 'Decimal half-up 4.0005->4001');
// 8. B02 thousandth precision & display parity: 1.099 -> '1.099', 1.10 -> '1.10'
assertEq(fn.formatScaledDecimal(1099n, 3, 2), '1.099', 'Thousandth display 1.099');
assertEq(fn.formatScaledDecimal(1100n, 3, 2), '1.10', 'Hundredth display 1.10');
assertEq(fn.calcExactPrice(60000, '1.099', '1.1', '3.0', 1, []).price, 179672n, 'Cabbage 1.099kg');
assertEq(fn.calcExactPrice(60000, '1.101', '1.1', '3.0', 1, []).price, 180327n, 'Cabbage 1.101kg');
// 9. B02 upper clamp boundary at 5000 kg
assertEq(fn.parseDecimalToScaledBigInt('5000.005', 3, 1n, 5000000n), 5000000n, 'Upper clamp 5000 kg');
console.log('CALC_TRUTH_TABLE_PASS (12/12 cases incl. IEEE-754 floor & B02 decimal precision)');
"""
    res = subprocess.run(["node", "-e", js_test], cwd=str(ROOT), capture_output=True, text=True)
    if res.returncode != 0:
        fail(f"Calculator truth-table failed: {res.stderr or res.stdout}")
    print(res.stdout.strip())


if __name__ == "__main__":
    verify_pages()
    verify_shared_wiring()
    verify_calc_truth_table()
    print("Garden Horizons Calculator check PASS (9/9 pages, shared wiring, BigInt truth table)")
