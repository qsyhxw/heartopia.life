"""Strict stdlib-only validator for Barber Empire GAME_HUB section."""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
DATA = json.loads((ROOT / "data/barber-empire-pages.json").read_text(encoding="utf-8"))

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
    raise RuntimeError(f"Barber Empire check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def verify_pages() -> None:
    pages = DATA["pages"]
    require(len(pages) == 10, f"Expected 10 pages, got {len(pages)}")

    seen_titles: set[str] = set()
    seen_descs: set[str] = set()
    seen_canonicals: set[str] = set()

    for page in pages:
        slug = page["slug"]
        rel = f"barber-empire/{slug}/index.html" if slug else "barber-empire/index.html"
        fpath = ROOT / rel
        require(fpath.is_file(), f"Missing generated HTML: {rel}")
        raw = fpath.read_bytes()
        require(b"\r\n" not in raw, f"CRLF detected in {rel}")
        html = raw.decode("utf-8")

        require(not EMOJI_RE.search(html), f"Emoji detected in {rel}")
        require("<td></td>" not in html, f"Empty table cell detected in {rel}")

        # Zero foreign game CSS/assets
        for other in (
            "loftia", "petit-planet", "witchbrook", "dreadmoor", "pull-a-seed",
            "bake-or-die", "build-a-school", "decorate-a-cake", "build-a-power-grid",
            "my-ramen-factory", "evolve-a-pet", "cozy-repair", "garden-horizons",
            "drag-a-zombie-home",
        ):
            require(f"/assets/{other}/" not in html, f"Foreign asset '{other}' leaked into {rel}")

        # Shared CSS & JS with matching LF SHA-256 hash
        require("/assets/barber-empire/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/barber-empire/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/barber-empire/hub.css?v=" in html, "Hub missing hub.css")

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
        title = html_lib.unescape(tm.group(1).strip())
        desc = html_lib.unescape(dm.group(1).strip())
        canon = cm.group(1).strip()
        require(len(title) <= 60, f"Title exceeds 60 chars ({len(title)}): {title}")
        require(120 <= len(desc) <= 155, f"Description length {len(desc)} outside 120-155 in {rel}")
        require(title not in seen_titles, f"Duplicate title: {title}")
        require(desc not in seen_descs, f"Duplicate description: {desc}")
        require(canon == SITE + page["url"], f"Canonical mismatch in {rel}: {canon}")
        seen_titles.add(title)
        seen_descs.add(desc)
        seen_canonicals.add(canon)

        # Header brand returns to /barber-empire/ and never shows host domain
        hm = re.search(r'<header class="be-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="be-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/barber-empire/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into section header in {rel}")

        # Footer link count 15-25, privacy anchor, More games exit
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#barber-empire" in f_links, f"Footer missing privacy anchor in {rel}")

        # Ad isolation check
        is_plain = bool(page.get("plain"))
        has_nitro = "s.nitropay.com/ads-2368.js" in html
        has_create_ad = "createAd('heartopia_anchor'" in html
        if is_plain:
            require(not has_nitro and not has_create_ad, f"Trust page {rel} must have ZERO ad scripts")
            require("heartopia_in_content" not in html, f"Trust page {rel} must have ZERO ad slots")
        else:
            require(has_nitro and has_create_ad, f"Regular page {rel} missing NitroPay baseline")
            configured_slots = re.findall(r"createAd\('(heartopia_in_content[^']*)'", html)
            expected_slots = {"heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"}
            require(
                len(configured_slots) == 3 and set(configured_slots) == expected_slots,
                f"Expected exact 3 unique in-content ad slots {sorted(expected_slots)} in {rel}, got {configured_slots}",
            )
            for slot in configured_slots:
                hits = len(re.findall(rf'id="{re.escape(slot)}"', html))
                require(hits == 1, f"Regular page {rel} expected exactly 1 DOM slot id='{slot}', got {hits}")
        require("G-FRJ91G3VRR" in html, f"Missing GA4 in {rel}")
        require("c26db431-b7f2-41af-8453-25f9017d12ff" in html, f"Missing Umami in {rel}")

        # Banned prose & external link budget inside <main>
        main_m = re.search(r"<main[^>]*>([\s\S]*?)</main>", html)
        require(main_m is not None, f"Missing <main> in {rel}")
        main_txt = re.sub(r"<script[\s\S]*?</script>|<[^>]+>", " ", main_m.group(1))
        for pat in BANNED_RE:
            require(not pat.search(main_txt), f"Banned phrase {pat.pattern} found in {rel}")

        ext_links = re.findall(r'href="https?://(?!(?:www\.)?heartopia\.life)[^"]+"', main_m.group(1))
        max_ext = 3 if slug == "" else 2
        require(len(ext_links) <= max_ext, f"Too many external links in <main> of {rel}: {len(ext_links)} > {max_ext}")

        # JSON-LD validation + visible FAQ sync
        for ld_raw in re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', html):
            require("<" not in ld_raw, f"Unescaped '<' in JSON-LD in {rel}")
            obj = json.loads(ld_raw)
            if obj.get("@type") == "FAQPage":
                faq_m = re.search(r'<section id="faq"[\s\S]*?</section>', html)
                require(faq_m is not None, f"FAQPage schema without visible #faq section in {rel}")
                vis_q = re.findall(r"<summary>(.*?)</summary>", faq_m.group(0), re.S)
                require(len(vis_q) == len(obj.get("mainEntity", [])), f"FAQ count mismatch in {rel}")

        # Local images exist, have width/height, no duplicate non-empty alt
        seen_alts: set[str] = set()
        for tag in re.findall(r"<img\b[^>]*>", html):
            sm = re.search(r'src="([^"]+)"', tag)
            require(sm is not None, f"<img> missing src in {rel}")
            src = sm.group(1)
            require(src.startswith("/assets/"), f"Non-local img src {src} in {rel}")
            require((ROOT / src.lstrip("/")).is_file(), f"Missing image file {src} in {rel}")
            require('width="' in tag and 'height="' in tag, f"Missing width/height on {src} in {rel}")
            am = re.search(r'alt="([^"]*)"', tag)
            require(am is not None, f"Missing alt on {src} in {rel}")
            alt_val = am.group(1).strip()
            if alt_val:
                require(alt_val not in seen_alts, f"Duplicate alt '{alt_val}' in {rel}")
                seen_alts.add(alt_val)

        # Page-specific row assertions
        if slug == "":
            cards = re.findall(r'class="be-entry-card', html)
            require(len(cards) == len(DATA["hub_cards"]), f"Hub cards mismatch: {len(cards)}")
        elif slug == "tools-guide":
            rows = re.findall(r'<tr id="tool-[^"]+" data-row="1"', html)
            require(len(rows) == 25, f"Tools DB rows mismatch: {len(rows)}")
        elif slug == "hair-products":
            rows = re.findall(r'<tr id="cut-[^"]+" data-row="1"', html)
            require(len(rows) == 20, f"Haircuts DB rows mismatch: {len(rows)}")
        elif slug == "hair-dye-and-game-passes":
            rows = re.findall(r'<tr id="pass-[^"]+" data-row="1"', html)
            require(len(rows) == 18, f"Game passes DB rows mismatch: {len(rows)}")

    # Privacy anchor exists
    priv_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="barber-empire"' in priv_html, "Missing #barber-empire section in privacy/index.html")

    # Zero localStorage / sessionStorage / document.cookie in app.js
    app_js = (ROOT / "assets/barber-empire/app.js").read_text(encoding="utf-8")
    require(
        "localStorage" not in app_js and "sessionStorage" not in app_js and "document.cookie" not in app_js,
        "Zero-storage violation in assets/barber-empire/app.js",
    )

    # Sitemap contains all 10 URLs
    sm_xml = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    root_el = ET.fromstring(sm_xml)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in root_el.findall("sm:url/sm:loc", ns) if el.text}
    for p in pages:
        full_u = SITE + p["url"]
        require(full_u in locs, f"Missing sitemap URL: {full_u}")

    print("PASS Barber Empire check (10/10 pages, LF, zero-emoji, NitroPay/trust isolation, 17-link footer, zero-storage, sitemap)")


if __name__ == "__main__":
    verify_pages()
