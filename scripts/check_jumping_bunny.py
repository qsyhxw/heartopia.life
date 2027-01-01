"""Strict stdlib-only validator for Jumping Bunny GAME_HUB section."""
from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_DATA = json.loads((ROOT / "data/jumping-bunny-pages.json").read_text(encoding="utf-8"))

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
        r"a player reports",
        r"one player reports",
    ]
]


def fail(msg: str) -> None:
    raise RuntimeError(f"Jumping Bunny check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def verify_pages() -> None:
    pages = PAGES_DATA["pages"]
    require(len(pages) == 10, f"Expected 10 pages, got {len(pages)}")

    seen_titles: set[str] = set()
    seen_descs: set[str] = set()
    seen_canonicals: set[str] = set()
    html_by_url: dict[str, str] = {}

    for page in pages:
        slug = page["slug"]
        rel = f"jumping-bunny/{slug}/index.html" if slug else "jumping-bunny/index.html"
        fpath = ROOT / rel
        require(fpath.is_file(), f"Missing generated HTML: {rel}")
        raw = fpath.read_bytes()
        require(b"\r\n" not in raw, f"CRLF detected in {rel}")
        html = raw.decode("utf-8")
        html_by_url[page["url"]] = html

        require(not EMOJI_RE.search(html), f"Emoji detected in {rel}")
        require("<td></td>" not in html, f"Empty table cell detected in {rel}")

        for pat in BANNED_RE:
            require(not pat.search(html), f"Banned phrase matched ({pat.pattern}) in {rel}")

        # Zero foreign game CSS/assets
        for other in (
            "loftia", "petit-planet", "witchbrook", "dreadmoor", "pull-a-seed",
            "bake-or-die", "build-a-school", "decorate-a-cake", "build-a-power-grid",
            "my-ramen-factory", "evolve-a-pet", "cozy-repair", "garden-horizons",
            "drag-a-zombie-home", "run-man-wash-the-dish",
        ):
            require(f"/assets/{other}/" not in html, f"Foreign asset '{other}' leaked into {rel}")

        # Shared CSS & JS with matching LF SHA-256 hash
        require("/assets/jumping-bunny/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/jumping-bunny/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/jumping-bunny/hub.css?v=" in html, "Hub missing hub.css")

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
        require(len(title) <= 65, f"Title too long ({len(title)} chars) in {rel}: {title}")
        require(110 <= len(desc) <= 160, f"Description length ({len(desc)}) out of bounds in {rel}")
        require(title not in seen_titles, f"Duplicate title: {title}")
        require(desc not in seen_descs, f"Duplicate description: {desc}")
        require(canon == SITE + page["url"], f"Canonical mismatch in {rel}: {canon}")
        seen_titles.add(title)
        seen_descs.add(desc)
        seen_canonicals.add(canon)

        # Header brand returns to /jumping-bunny/ and never shows host domain
        hm = re.search(r'<header class="jb-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="jb-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/jumping-bunny/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into section header in {rel}")

        # Footer link count 15-25, privacy anchor, More games exit
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#jumping-bunny" in f_links, f"Footer missing privacy anchor in {rel}")

        # Ad isolation check
        is_plain = bool(page.get("plain"))
        has_nitro = "s.nitropay.com/ads-2368.js" in html
        has_create_ad = "createAd('heartopia_anchor'" in html
        if is_plain:
            require(not has_nitro and not has_create_ad, f"Trust page {rel} must have ZERO ad scripts")
        else:
            require(has_nitro and has_create_ad, f"Regular content page {rel} missing NitroPay baseline scripts")

        # Validate all JSON-LD blocks parse cleanly
        for ld_raw in re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', html):
            json.loads(ld_raw)

        # Verify local image files exist
        for img_src in re.findall(r'<img\b[^>]*\bsrc="(/[^"]+)"', html):
            require((ROOT / img_src.lstrip("/")).is_file(), f"Missing image {img_src} referenced in {rel}")

    # Verify all internal /jumping-bunny/...#fragment anchors resolve
    for url, html in html_by_url.items():
        for href in re.findall(r'href="(/jumping-bunny/[^"]*)"', html):
            path_part, _, frag = href.partition("#")
            path_only = path_part.split("?", 1)[0]
            require(path_only in html_by_url, f"Broken internal link {href} in {url}")
            if frag:
                target_html = html_by_url[path_only]
                require(f'id="{frag}"' in target_html, f"Missing anchor #{frag} on {path_only} (linked from {url})")


def verify_registrations() -> None:
    # Sitemap check
    tree = ET.parse(ROOT / "sitemap.xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in tree.findall(".//s:loc", ns) if el.text}
    for page in PAGES_DATA["pages"]:
        full = SITE + page["url"]
        require(full in locs, f"Missing URL in sitemap.xml: {full}")

    # Privacy anchor check
    priv_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="jumping-bunny"' in priv_html, "Missing #jumping-bunny section in privacy/index.html")

    # More games registration check
    mg = json.loads((ROOT / "data/more-games.json").read_text(encoding="utf-8"))
    ids = {g["id"] for g in mg["games"]}
    require("jumping-bunny" in ids, "Missing jumping-bunny entry in data/more-games.json")

    # Zero-storage JS check
    js_txt = (ROOT / "assets/jumping-bunny/app.js").read_text(encoding="utf-8")
    require("localStorage" not in js_txt and "sessionStorage" not in js_txt and "document.cookie" not in js_txt,
            "app.js must be strictly zero-storage (no localStorage/sessionStorage/cookie)")


def main() -> None:
    verify_pages()
    verify_registrations()
    print("PASS Jumping Bunny GAME_HUB checks (10 pages, assets, anchors, ads isolation, zero-storage JS, sitemap, privacy)")


if __name__ == "__main__":
    main()
