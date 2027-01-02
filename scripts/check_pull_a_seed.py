"""Strict stdlib-only validator for Pull a Seed GAME_HUB section."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_DATA = json.loads((ROOT / "data/pull-a-seed-pages.json").read_text(encoding="utf-8"))
CODES_DATA = json.loads((ROOT / "data/pull-a-seed-codes.json").read_text(encoding="utf-8"))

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
    raise RuntimeError(f"Pull a Seed check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def verify_pages() -> None:
    pages = PAGES_DATA["pages"]
    pass_count = len(PAGES_DATA["game_passes"])
    require(len(pages) == 6, f"Expected 6 pages, got {len(pages)}")

    seen_titles = set()
    seen_descs = set()
    seen_canonicals = set()

    for page in pages:
        slug = page["slug"]
        rel = f"pull-a-seed/{slug}/index.html" if slug else "pull-a-seed/index.html"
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
        ):
            require(f"/assets/{other}/" not in html, f"Foreign game asset '{other}' leaked into {rel}")

        # Shared CSS & JS with matching LF SHA-256 hash
        require("/assets/pull-a-seed/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/pull-a-seed/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/pull-a-seed/hub.css?v=" in html, "Hub missing hub.css")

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

        # Header brand must return to /pull-a-seed/ and never display host domain
        hm = re.search(r'<header class="pas-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="pas-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/pull-a-seed/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into section header in {rel}")

        # Footer link count 15-25, privacy anchor, More games exit
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#pull-a-seed" in f_links, f"Footer missing privacy anchor in {rel}")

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
                require(len(vis_q) == len(obj.get("mainEntity", [])), f"FAQ count mismatch in {rel}")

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
            require(f"R${sum(p['price'] for p in PAGES_DATA['game_passes']):,}" in desc, "meta description total Robux mismatch")
        elif slug == "":
            cards = re.findall(r'class="pas-entry-card', html)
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
    require('id="pull-a-seed"' in priv, "privacy/index.html missing #pull-a-seed section")

    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    mg_m = re.search(r'<section id="more-games"[\s\S]*?</section>', idx)
    require(mg_m is not None, "index.html missing #more-games")
    require('href="/games/"' in mg_m.group(0), "index.html #more-games missing /games/ link")
    games_idx = (ROOT / "games/index.html").read_text(encoding="utf-8")
    require('href="/pull-a-seed/"' in games_idx, "games/index.html missing /pull-a-seed/ card")


def verify_js_truth_table() -> None:
    js_test = r"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync('assets/pull-a-seed/app.js', 'utf8');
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
const M = sandbox.window.__PAS_MATH__;
if (!M) throw new Error('Missing __PAS_MATH__ export');

function eq(a, b, label) {
  if (a !== b) throw new Error(`${label}: got ${a}, expected ${b}`);
}

// 1. Base 60 min unwatered (1x) => 3600s = 1h
eq(M.calcEffectiveSeconds(60n, 1n, 1n), 3600n, '60m at 1x');
eq(M.formatDurationSeconds(3600n), '1h', 'format 1h');
// 2. Manual 5x on 60 min => 720s = 12m
eq(M.calcEffectiveSeconds(60n, 5n, 1n), 720n, '60m at 5x');
eq(M.formatDurationSeconds(720n), '12m', 'format 12m');
// 3. Sprinkler (5x) + Green Thumb (+25% = 5/4) => 25/4 = 6.25x => 60m = 576s = 9m 36s
const fr1 = M.computeMultiplierFraction({ activeBucketMult: 5, hasGreenThumb: true, hasSprinkler: true });
eq(M.formatMultRatio(fr1.afkNum, fr1.afkDen), '6.25x', 'Sprinkler+GT ratio');
eq(M.calcEffectiveSeconds(60n, fr1.afkNum, fr1.afkDen), 576n, '60m at 6.25x');
eq(M.formatDurationSeconds(576n), '9m 36s', 'format 9m 36s');
// 4. Rainbow Bucket (100x) + Green Thumb (+25%) => 125x => 60m = 29s (28.8s rounded half-up)
const fr2 = M.computeMultiplierFraction({ activeBucketMult: 100, hasGreenThumb: true, hasSprinkler: false });
eq(M.formatMultRatio(fr2.activeNum, fr2.activeDen), '125x', 'Rainbow+GT ratio');
eq(M.calcEffectiveSeconds(60n, fr2.activeNum, fr2.activeDen), 29n, '60m at 125x half-up');
// 4b. Gold Sprinkler (15x) + Green Thumb => 18.75x => 60m = 192s = 3m 12s
const fr3 = M.computeMultiplierFraction({ activeBucketMult: 5, hasGreenThumb: true, afkSprinklerMult: 15 });
eq(M.formatMultRatio(fr3.afkNum, fr3.afkDen), '18.75x', 'GoldSprinkler+GT ratio');
eq(M.calcEffectiveSeconds(60n, fr3.afkNum, fr3.afkDen), 192n, '60m at 18.75x');
eq(M.formatDurationSeconds(192n), '3m 12s', 'format 3m 12s');
// 4c. Diamond Sprinkler (35x) + Green Thumb => 43.75x => 60m = 82s = 1m 22s
const fr4 = M.computeMultiplierFraction({ activeBucketMult: 5, hasGreenThumb: true, afkSprinklerMult: 35 });
eq(M.formatMultRatio(fr4.afkNum, fr4.afkDen), '43.75x', 'DiamondSprinkler+GT ratio');
eq(M.calcEffectiveSeconds(60n, fr4.afkNum, fr4.afkDen), 82n, '60m at 43.75x');
eq(M.formatDurationSeconds(82n), '1m 22s', 'format 1m 22s');
// 5. Clamp bounds [1, 10080]
eq(M.clampBaseMinutes('0'), 1n, 'lower clamp 0->1');
eq(M.clampBaseMinutes('999999999999'), 10080n, 'upper clamp 10080');
eq(M.clampBaseMinutes('abc'), 60n, 'invalid string fallback 60');
console.log('PAS_MATH_TRUTH_TABLE_PASS (17/17 cases)');
"""
    res = subprocess.run(["node", "-e", js_test], cwd=str(ROOT), capture_output=True, text=True)
    if res.returncode != 0:
        fail(f"JS math truth-table failed: {res.stderr or res.stdout}")
    print(res.stdout.strip())


if __name__ == "__main__":
    verify_pages()
    verify_shared_wiring()
    verify_js_truth_table()
    print("Pull a Seed check PASS (6/6 pages, shared wiring, BigInt math truth table)")
