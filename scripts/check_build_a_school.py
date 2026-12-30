"""Strict stdlib-only validator for Build A School GAME_HUB section."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_DATA = json.loads((ROOT / "data/build-a-school-pages.json").read_text(encoding="utf-8"))
CODES_DATA = json.loads((ROOT / "data/build-a-school-codes.json").read_text(encoding="utf-8"))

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
    raise RuntimeError(f"Build A School check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def verify_pages() -> None:
    pages = PAGES_DATA["pages"]
    pass_count = len(PAGES_DATA["game_passes"])
    total_robux = sum(int(p["price"]) for p in PAGES_DATA["game_passes"])
    require(len(pages) == 6, f"Expected 6 pages, got {len(pages)}")

    seen_titles = set()
    seen_descs = set()
    seen_canonicals = set()

    for page in pages:
        slug = page["slug"]
        rel = f"build-a-school/{slug}/index.html" if slug else "build-a-school/index.html"
        fpath = ROOT / rel
        require(fpath.is_file(), f"Missing generated HTML: {rel}")
        raw = fpath.read_bytes()
        require(b"\r\n" not in raw, f"CRLF detected in {rel}")
        html = raw.decode("utf-8")

        require(not EMOJI_RE.search(html), f"Emoji detected in {rel}")

        # No foreign game CSS/assets
        for other in (
            "loftia", "petit-planet", "witchbrook", "dreadmoor",
            "cozy-farm", "cozy-game", "run-man", "garden-horizons",
            "pull-a-seed", "bake-or-die",
        ):
            require(f"/assets/{other}/" not in html, f"Foreign game asset '{other}' leaked into {rel}")

        # Shared CSS & JS with matching LF SHA-256 hash
        require("/assets/build-a-school/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/build-a-school/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/build-a-school/hub.css?v=" in html, "Hub missing hub.css")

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

        # Header brand must return to /build-a-school/ and never display host domain
        hm = re.search(r'<header class="bas-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="bas-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/build-a-school/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into section header in {rel}")

        # Footer link count 15-25, privacy anchor, More games exit
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#build-a-school" in f_links, f"Footer missing privacy anchor in {rel}")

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

        # Banned prose & valid JSON-LD
        main_m = re.search(r"<main[^>]*>([\s\S]*?)</main>", html)
        require(main_m is not None, f"Missing <main> in {rel}")
        main_txt = re.sub(r"<script[\s\S]*?</script>|<[^>]+>", " ", main_m.group(1))
        for pat in BANNED_RE:
            require(not pat.search(main_txt), f"Banned phrase {pat.pattern} found in {rel}")

        for ld_raw in re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', html):
            require("<" not in ld_raw, f"Unescaped '<' in JSON-LD in {rel}")
            obj = json.loads(ld_raw)
            if obj.get("@type") == "FAQPage":
                faq_m = re.search(r'<section id="faq"[\s\S]*?</section>', html)
                require(faq_m is not None, f"FAQPage schema without visible #faq section in {rel}")
                vis_q = re.findall(r"<summary>(.*?)</summary>", faq_m.group(0), re.S)
                vis_a = re.findall(r"</summary>\s*<p>(.*?)</p>", faq_m.group(0), re.S)
                entities = obj.get("mainEntity", [])
                require(len(vis_q) == len(entities) and len(vis_a) == len(entities), f"FAQ count mismatch in {rel}")

        # All local <img> exist and have width/height
        for tag in re.findall(r"<img\b[^>]*>", html):
            sm = re.search(r'src="([^"]+)"', tag)
            require(sm is not None, f"<img> missing src in {rel}")
            src = sm.group(1)
            require(src.startswith("/assets/"), f"Non-local img src {src} in {rel}")
            require((ROOT / src.lstrip("/")).is_file(), f"Missing image file {src} in {rel}")
            require('width="' in tag and 'height="' in tag, f"Missing width/height on {src} in {rel}")

        # Page-specific data assertions
        if slug == "game-passes":
            rows = re.findall(r'<tr id="pass-([^"]+)"', html)
            require(len(rows) == pass_count, f"game-passes rows {len(rows)} != {pass_count}")
            require(f"R${total_robux:,}" in desc, "meta description total Robux mismatch")
        elif slug == "":
            cards = re.findall(r'class="bas-entry-card', html)
            require(len(cards) == len(PAGES_DATA["hub_cards"]), f"Hub cards count mismatch: {len(cards)}")


def verify_shared_wiring() -> None:
    sm_path = ROOT / "sitemap.xml"
    tree = ET.parse(sm_path)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in tree.findall(".//s:loc", ns) if el.text}
    for page in PAGES_DATA["pages"]:
        full = SITE + page["url"]
        require(full in locs, f"Missing from sitemap.xml: {full}")

    priv = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="build-a-school"' in priv, "privacy/index.html missing #build-a-school section")

    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    mg_m = re.search(r'<section id="more-games"[\s\S]*?</section>', idx)
    require(mg_m is not None, "index.html missing #more-games")
    require('href="/games/"' in mg_m.group(0), "index.html #more-games missing /games/ link")
    games_idx = (ROOT / "games/index.html").read_text(encoding="utf-8")
    require('href="/build-a-school/"' in games_idx, "games/index.html missing /build-a-school/ card")


def verify_js_truth_table() -> None:
    js_test = r"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync('assets/build-a-school/app.js', 'utf8');
const sandbox = {
  window: {},
  document: { addEventListener: () => {} },
  BigInt,
  Object,
  String,
  Array,
  Math,
  parseInt,
};
vm.runInNewContext(code, sandbox);
const M = sandbox.window.__BAS_MATH__;
if (!M) throw new Error('Missing __BAS_MATH__ export');

function eq(a, b, label) {
  if (a !== b) throw new Error(`${label}: got ${a}, expected ${b}`);
}

// 1. F2P empty selection
const r0 = M.evaluateSelection([], '100');
eq(r0.totalRobux, 0n, 'F2P robux');
eq(r0.addMultText, '1.00x', 'F2P mult');
eq(r0.addIncomePerSec, 100n, 'F2P income');
eq(r0.hasControlOverlap, false, 'F2P overlap');

// 2. 2x Money only (199R => 2.00x, +50.25% / 100 R$)
const r1 = M.evaluateSelection(['2x-money'], '100');
eq(r1.totalRobux, 199n, '2x Money price');
eq(r1.sameModel, true, '2x Money same model');
eq(r1.addMultText, '2.00x', '2x Money mult');
eq(r1.bonusPer100RText, '+50.25% / 100 R$', '2x Money eff');

// 3. VIP Principal only (299R => 1.20x, +6.69% / 100 R$)
const r2 = M.evaluateSelection(['vip-principal'], '100');
eq(r2.totalRobux, 299n, 'VIP price');
eq(r2.addMultText, '1.20x', 'VIP mult');
eq(r2.bonusPer100RText, '+6.69% / 100 R$', 'VIP eff');

// 4. Both income passes (498R => 2.20x additive vs 2.40x multiplicative)
const r3 = M.evaluateSelection(['2x-money', 'vip-principal'], '10250');
eq(r3.totalRobux, 498n, 'Both income price');
eq(r3.sameModel, false, 'Both income dual model');
eq(r3.addMultText, '2.20x', 'Additive 2.20x');
eq(r3.mulMultText, '2.40x', 'Multiplicative 2.40x');
eq(r3.addIncomePerSec, 22550n, 'Exact additive income 10250*2.2');
eq(r3.mulIncomePerSec, 24600n, 'Exact multiplicative income 10250*2.4');

// 5. Overlap detection: Head Teacher + Megaphone
const r4 = M.evaluateSelection(['head-teacher', 'megaphone'], '100');
eq(r4.totalRobux, 398n, 'Overlap price');
eq(r4.hasControlOverlap, true, 'Overlap flag true');

// 6. Duplicate slug deduplication + full store total 995R
const r5 = M.evaluateSelection(['2x-money', '2x-money', 'head-teacher', 'megaphone', 'vip-principal', 'brain-o-meter'], '100');
eq(r5.totalRobux, 995n, 'Full store dedup total 995R');

// 7. Clamping bounds [1, 10000000] & invalid fallback
eq(M.clampBaseIncome('0'), 1n, 'Clamp lower 0->1');
eq(M.clampBaseIncome('999999999999999'), 10000000n, 'Clamp upper');
eq(M.clampBaseIncome('abc'), 100n, 'Invalid string fallback 100');

// 8. Dynamic catalog deletion parity (B04): removed slug ignored when custom catalog omits it
const reducedCat = {
  '2x-money': { price: 199n, bonusPct: 100n, multNum: 2n, multDen: 1n, control: false },
  'head-teacher': { price: 249n, bonusPct: 0n, multNum: 1n, multDen: 1n, control: true },
  'megaphone': { price: 149n, bonusPct: 0n, multNum: 1n, multDen: 1n, control: true },
  'vip-principal': { price: 299n, bonusPct: 20n, multNum: 6n, multDen: 5n, control: false },
};
const r6 = M.evaluateSelection(['brain-o-meter'], '100', reducedCat);
eq(r6.totalRobux, 0n, 'Removed pass ignored by customCatalog');
const r7 = M.evaluateSelection(['2x-money', 'head-teacher', 'megaphone', 'vip-principal', 'brain-o-meter'], '100', reducedCat);
eq(r7.totalRobux, 896n, 'Reduced 4-pass catalog sums to 896R');

console.log('BAS_MATH_TRUTH_TABLE_PASS (20/20 assertions)');
"""
    res = subprocess.run(["node", "-e", js_test], cwd=str(ROOT), capture_output=True, text=True)
    if res.returncode != 0:
        fail(f"JS math truth-table failed: {res.stderr or res.stdout}")
    print(res.stdout.strip())


if __name__ == "__main__":
    verify_pages()
    verify_shared_wiring()
    verify_js_truth_table()
    print("Build A School check PASS (6/6 pages, shared wiring, BigInt math truth table)")
