"""Strict stdlib-only validator for Build a Power Grid GAME_HUB section."""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_DATA = json.loads((ROOT / "data/build-a-power-grid-pages.json").read_text(encoding="utf-8"))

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
    raise RuntimeError(f"Build a Power Grid check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def verify_pages() -> None:
    pages = PAGES_DATA["pages"]
    require(len(pages) == 7, f"Expected 7 pages, got {len(pages)}")

    seen_titles: set[str] = set()
    seen_descs: set[str] = set()
    seen_canonicals: set[str] = set()
    all_ids_by_url: dict[str, set[str]] = {}
    html_by_url: dict[str, str] = {}

    for page in pages:
        slug = page["slug"]
        rel = f"build-a-power-grid/{slug}/index.html" if slug else "build-a-power-grid/index.html"
        fpath = ROOT / rel
        require(fpath.is_file(), f"Missing generated HTML: {rel}")
        raw = fpath.read_bytes()
        require(b"\r\n" not in raw, f"CRLF detected in {rel}")
        html = raw.decode("utf-8")
        html_by_url[page["url"]] = html
        all_ids_by_url[page["url"]] = set(re.findall(r'\bid="([^"]+)"', html))

        require(not EMOJI_RE.search(html), f"Emoji detected in {rel}")

        # Zero foreign game CSS/assets
        for other in (
            "loftia", "petit-planet", "witchbrook", "dreadmoor",
            "cozy-farm", "cozy-game", "run-man", "garden-horizons",
            "pull-a-seed", "bake-or-die", "build-a-school", "decorate-a-cake",
        ):
            require(f"/assets/{other}/" not in html, f"Foreign game asset '{other}' leaked into {rel}")

        # Versioned static assets must match LF SHA-256[:8]
        require("/assets/build-a-power-grid/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/build-a-power-grid/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/build-a-power-grid/hub.css?v=" in html, "Hub missing hub.css")

        for asset_path, ver in re.findall(r'(?:href|src)="(/[^"?]+\.(?:css|js))\?v=([0-9a-f]{8})"', html):
            ap = ROOT / asset_path.lstrip("/")
            require(ap.is_file(), f"Missing versioned asset {asset_path} in {rel}")
            expect_v = hashlib.sha256(ap.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
            require(ver == expect_v, f"Hash mismatch for {asset_path} in {rel}: {ver} != {expect_v}")

        # Unique Title <=60, Description 115-160, Canonical, single H1
        tm = re.search(r"<title>(.*?)</title>", html, re.S)
        dm = re.search(r'<meta name="description" content="([^"]*)"', html)
        cm = re.search(r'<link rel="canonical" href="([^"]*)"', html)
        h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        require(tm and dm and cm, f"Missing meta tags in {rel}")
        require(len(h1s) == 1, f"Expected 1 H1 in {rel}, got {len(h1s)}")
        title = html_lib.unescape(tm.group(1)).strip()
        desc = html_lib.unescape(dm.group(1)).strip()
        canon = cm.group(1).strip()
        require(len(title) <= 60, f"Title >60 chars ({len(title)}) in {rel}: {title}")
        require(115 <= len(desc) <= 160, f"Desc length {len(desc)} outside 115-160 in {rel}")
        require(title not in seen_titles, f"Duplicate title: {title}")
        require(desc not in seen_descs, f"Duplicate description: {desc}")
        require(canon == SITE + page["url"], f"Canonical mismatch in {rel}: {canon}")
        seen_titles.add(title)
        seen_descs.add(desc)
        seen_canonicals.add(canon)

        # Header brand must return to /build-a-power-grid/ and never display host domain
        hm = re.search(r'<header class="bapg-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="bapg-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/build-a-power-grid/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into header in {rel}")

        # Footer link count 15-25, privacy anchor, More games exit
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#build-a-power-grid" in f_links, f"Footer missing privacy anchor in {rel}")

        # Ad isolation check
        is_plain = bool(page.get("plain"))
        has_nitro = "s.nitropay.com/ads-2368.js" in html
        has_create_ad = "createAd('heartopia_anchor'" in html
        if is_plain:
            require(not has_nitro and not has_create_ad, f"Trust page {rel} must have ZERO ad scripts")
            require("heartopia_in_content" not in html, f"Trust page {rel} must have ZERO ad slots")
        else:
            require(has_nitro and has_create_ad, f"Regular page {rel} missing NitroPay baseline")
            for slot in ("heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"):
                require(f'id="{slot}"' in html, f"Regular page {rel} missing slot {slot}")
        require("G-FRJ91G3VRR" in html, f"Missing GA4 in {rel}")
        require("c26db431-b7f2-41af-8453-25f9017d12ff" in html, f"Missing Umami in {rel}")

        # Banned prose & JSON-LD checks
        main_m = re.search(r"<main[^>]*>([\s\S]*?)</main>", html)
        require(main_m is not None, f"Missing <main> in {rel}")
        main_txt = re.sub(r"<script[\s\S]*?</script>|<[^>]+>", " ", main_m.group(1))
        for pat in BANNED_RE:
            require(not pat.search(main_txt), f"Banned phrase {pat.pattern} found in {rel}")

        for ld_raw in re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', html):
            require("<" not in ld_raw, f"Unescaped '<' in JSON-LD in {rel}")
            obj = json.loads(ld_raw)
            if obj.get("@type") == "FAQPage":
                faq_m = re.search(r'<section class="bapg-section" id="faq">[\s\S]*?</section>', html)
                require(faq_m is not None, f"FAQPage schema without visible #faq section in {rel}")
                vis_q = [html_lib.unescape(x).strip() for x in re.findall(r"<summary>(.*?)</summary>", faq_m.group(0), re.S)]
                vis_a = [html_lib.unescape(x).strip() for x in re.findall(r"</summary><p>(.*?)</p>", faq_m.group(0), re.S)]
                ent = obj.get("mainEntity", [])
                require(len(vis_q) == len(ent) == len(vis_a), f"FAQ count mismatch in {rel}")
                for idx_q, (q_txt, a_txt, ld_item) in enumerate(zip(vis_q, vis_a, ent)):
                    require(q_txt == ld_item.get("name"), f"FAQ Q#{idx_q} mismatch in {rel}")
                    require(a_txt == ld_item.get("acceptedAnswer", {}).get("text"), f"FAQ A#{idx_q} mismatch in {rel}")

        # All local <img> exist and have width/height
        for tag in re.findall(r"<img\b[^>]*>", html):
            sm = re.search(r'src="([^"]+)"', tag)
            require(sm is not None, f"<img> missing src in {rel}")
            src = sm.group(1)
            require(src.startswith("/assets/"), f"Non-local img src {src} in {rel}")
            require((ROOT / src.lstrip("/")).is_file(), f"Missing image file {src} in {rel}")
            require('width="' in tag and 'height="' in tag, f"Missing width/height on {src} in {rel}")

        # Page-specific data assertions
        if slug == "night-report-contracts":
            rows = re.findall(r'<tr id="badge-([^"]+)" data-slug=', html)
            require(len(rows) == len(PAGES_DATA["badges"]), f"badges rows {len(rows)} != {len(PAGES_DATA['badges'])}")
        elif slug == "gamepasses-profit-calculator":
            rows = re.findall(r'<tr id="pass-([^"]+)" data-slug=', html)
            require(len(rows) == len(PAGES_DATA["game_passes"]), f"passes rows {len(rows)} != {len(PAGES_DATA['game_passes'])}")
            require('id="bapg-profit-calc"' in html, "Missing grid profit calculator form")
        elif slug == "":
            cards = re.findall(r'class="bapg-entry-card', html)
            require(len(cards) == len(PAGES_DATA["hub_cards"]), f"Hub cards count mismatch: {len(cards)}")

    # Cross-page internal #fragment verification
    for url, html in html_by_url.items():
        for href in re.findall(r'href="([^"]+)"', html):
            if href.startswith("#") and len(href) > 1:
                frag = href[1:]
                require(frag in all_ids_by_url[url], f"Broken same-page anchor #{frag} on {url}")
            elif href.startswith("/build-a-power-grid/") and "#" in href:
                base, frag = href.split("#", 1)
                base_path = base.split("?", 1)[0]
                require(base_path in all_ids_by_url, f"Broken target path {base_path} from {url}")
                require(frag in all_ids_by_url[base_path], f"Broken cross-page anchor {href} from {url}")


def verify_wiring() -> None:
    # 1. Sitemap contains exact 7 URLs
    sm_path = ROOT / "sitemap.xml"
    tree = ET.parse(sm_path)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in tree.getroot().findall(".//s:loc", ns) if el.text}
    expected_locs = {SITE + p["url"] for p in PAGES_DATA["pages"]}
    found_bapg = {u for u in locs if "/build-a-power-grid/" in u}
    require(found_bapg == expected_locs, f"Sitemap mismatch: expected {sorted(expected_locs)}, found {sorted(found_bapg)}")

    # 2. Root index.html #more-games directory link + /games/ full-directory card
    idx_html = (ROOT / "index.html").read_text(encoding="utf-8")
    mg_m = re.search(r'<section id="more-games"[\s\S]*?</section>', idx_html)
    require(mg_m is not None, "Missing #more-games on root index.html")
    require('href="/games/"' in mg_m.group(0), "Missing /games/ link in #more-games on root index.html")
    games_html = (ROOT / "games/index.html").read_text(encoding="utf-8")
    hits = re.findall(r'href="/build-a-power-grid/"', games_html)
    require(len(hits) == 1, f"Expected 1 Build a Power Grid card in /games/index.html, found {len(hits)}")

    # 3. Privacy section anchor
    priv_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="build-a-power-grid"' in priv_html, "Missing #build-a-power-grid section in privacy/index.html")


def main() -> None:
    verify_pages()
    verify_wiring()
    print("check_build_a_power_grid.py PASS (7 pages + sitemap + #more-games + privacy)")


if __name__ == "__main__":
    main()
