"""Strict stdlib-only validator for Mud Fishing GAME_HUB section."""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_DATA = json.loads((ROOT / "data/mud-fishing-pages.json").read_text(encoding="utf-8"))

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
    raise RuntimeError(f"Mud Fishing check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def norm_text(s: str) -> str:
    t = re.sub(r"<[^>]+>", " ", s)
    t = html_lib.unescape(t).replace("\xa0", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", t)


def verify_pages() -> None:
    pages = PAGES_DATA["pages"]
    require(len(pages) == 11, f"Expected 11 pages, got {len(pages)}")

    seen_titles: set[str] = set()
    seen_descs: set[str] = set()
    seen_canonicals: set[str] = set()
    page_ids: dict[str, set[str]] = {}
    inbound_counts: dict[str, int] = {p["url"]: 0 for p in pages}
    all_internal_refs: list[tuple[str, str]] = []

    for page in pages:
        slug = page["slug"]
        rel = f"mud-fishing/{slug}/index.html" if slug else "mud-fishing/index.html"
        fpath = ROOT / rel
        require(fpath.is_file(), f"Missing generated HTML: {rel}")
        raw = fpath.read_bytes()
        require(b"\r\n" not in raw, f"CRLF detected in {rel}")
        html = raw.decode("utf-8")

        require(not EMOJI_RE.search(html), f"Emoji detected in {rel}")
        require("<td></td>" not in html, f"Empty table cell detected in {rel}")

        for pat in BANNED_RE:
            require(not pat.search(html), f"Banned phrase matched {pat.pattern!r} in {rel}")

        for other in (
            "loftia", "petit-planet", "witchbrook", "dreadmoor", "pull-a-seed",
            "bake-or-die", "build-a-school", "decorate-a-cake", "build-a-power-grid",
            "my-ramen-factory", "evolve-a-pet", "cozy-repair", "garden-horizons",
            "drag-a-zombie-home",
        ):
            require(f"/assets/{other}/" not in html, f"Foreign asset '{other}' leaked into {rel}")

        require("/assets/mud-fishing/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/mud-fishing/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/mud-fishing/hub.css?v=" in html, "Hub missing hub.css")

        for asset_path, ver in re.findall(r'(?:href|src)="(/[^"?]+\.(?:css|js))\?v=([0-9a-f]{8})"', html):
            ap = ROOT / asset_path.lstrip("/")
            require(ap.is_file(), f"Missing versioned asset {asset_path} in {rel}")
            expect_v = hashlib.sha256(ap.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
            require(ver == expect_v, f"Hash mismatch for {asset_path} in {rel}: {ver} != {expect_v}")

        tm = re.search(r"<title>(.*?)</title>", html, re.S)
        dm = re.search(r'<meta name="description" content="([^"]*)"', html)
        cm = re.search(r'<link rel="canonical" href="([^"]*)"', html)
        h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        require(tm and dm and cm, f"Missing meta tags in {rel}")
        require(len(h1s) == 1, f"Expected 1 H1 in {rel}, got {len(h1s)}")
        title = html_lib.unescape(tm.group(1).strip())
        desc = html_lib.unescape(dm.group(1).strip())
        canon = cm.group(1).strip()
        require(len(title) <= 60, f"Title too long ({len(title)} > 60) in {rel}: {title}")
        require(120 <= len(desc) <= 165, f"Description length {len(desc)} out of range in {rel}")
        require(title not in seen_titles, f"Duplicate title: {title}")
        require(desc not in seen_descs, f"Duplicate description: {desc}")
        require(canon == SITE + page["url"], f"Canonical mismatch in {rel}: {canon}")
        seen_titles.add(title)
        seen_descs.add(desc)
        seen_canonicals.add(canon)

        # Header check
        hm = re.search(r'<header class="mf-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="mf-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/mud-fishing/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into header in {rel}")

        # Footer check
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#mud-fishing" in f_links, f"Footer missing /privacy/#mud-fishing in {rel}")

        # Ad isolation check
        is_plain = bool(page.get("plain"))
        has_nitro = "s.nitropay.com/ads-2368.js" in html
        has_create_ad = "createAd('heartopia_anchor'" in html
        slots = re.findall(r'id="(heartopia_in_content(?:_2)?)"', html)
        if is_plain:
            require(not has_nitro and not has_create_ad and not slots, f"Trust page {rel} must have ZERO ads")
        else:
            require(has_nitro and has_create_ad, f"Regular page {rel} missing NitroPay scripts")
            require(slots == ["heartopia_in_content", "heartopia_in_content_2"], f"Wrong ad slots in {rel}: {slots}")

        # JSON-LD validity & FAQ parity
        ld_blocks = re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', html)
        faq_ld_pairs = []
        for blk in ld_blocks:
            parsed = json.loads(blk)
            if parsed.get("@type") == "FAQPage":
                for ent in parsed.get("mainEntity", []):
                    faq_ld_pairs.append((norm_text(ent["name"]), norm_text(ent["acceptedAnswer"]["text"])))
        vis_html = re.sub(r"(?is)<script\b[^>]*>.*?</script>", "", html)
        faq_m = re.search(r'(?is)<section\b[^>]*\bid="faq"[^>]*>(.*?)</section>', vis_html)
        if faq_ld_pairs or faq_m:
            require(faq_m is not None and len(faq_ld_pairs) > 0, f"FAQ visibility/JSON-LD mismatch in {rel}")
            vis_pairs = [
                (norm_text(q), norm_text(a))
                for q, a in re.findall(r"(?is)<details\b[^>]*>\s*<summary[^>]*>(.*?)</summary>\s*<p[^>]*>(.*?)</p>\s*</details>", faq_m.group(1))
            ]
            require(vis_pairs == faq_ld_pairs, f"FAQ visible vs JSON-LD mismatch in {rel}")

        # Collect IDs and links inside <main>
        page_ids[page["url"]] = set(re.findall(r'\bid="([^"]+)"', html))
        mm = re.search(r"(?is)<main\b.*?</main>", html)
        if mm:
            for href in re.findall(r'href="([^"]+)"', mm.group(0)):
                href_clean = html_lib.unescape(href)
                if href_clean.startswith("/mud-fishing/"):
                    base = href_clean.split("#")[0].split("?")[0]
                    if base in inbound_counts and base != page["url"]:
                        inbound_counts[base] += 1
                    all_internal_refs.append((rel, href_clean))
                elif href_clean.startswith("#"):
                    all_internal_refs.append((rel, page["url"] + href_clean))

        # Check all local img src files exist
        for src in re.findall(r'<img\b[^>]*\bsrc="(/[^"]+)"', html):
            require((ROOT / src.lstrip("/")).is_file(), f"Missing image {src} referenced in {rel}")

    # Verify all #fragment anchors inside /mud-fishing/ resolve
    for src_rel, href in all_internal_refs:
        if "#" in href:
            base, frag = href.split("#", 1)
            base_url = base.split("?")[0]
            require(base_url in page_ids, f"Unknown internal URL {base_url} in {src_rel}")
            require(frag in page_ids[base_url], f"Broken fragment #{frag} on {base_url} referenced from {src_rel}")

    # Non-plain inner pages must have >= 2 inbound links from main content
    for page in pages:
        if not page["plain"] and page["slug"]:
            require(inbound_counts[page["url"]] >= 2, f"Orphan risk: {page['url']} has only {inbound_counts[page['url']]} main-body inbound links")


def verify_shared_registrations() -> None:
    # sitemap.xml must list all 9 URLs
    sm_text = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    root = ET.fromstring(sm_text)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in root.findall("s:url/s:loc", ns) if el.text}
    for p in PAGES_DATA["pages"]:
        full = SITE + p["url"]
        require(full in locs, f"Missing sitemap URL: {full}")

    # privacy/index.html must contain #mud-fishing
    priv = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="mud-fishing"' in priv, "Missing #mud-fishing section in privacy/index.html")

    # more-games.json must include mud-fishing
    mg = json.loads((ROOT / "data/more-games.json").read_text(encoding="utf-8"))
    ids = {g["id"] for g in mg.get("games", [])}
    require("mud-fishing" in ids, "Missing mud-fishing in data/more-games.json")

    # B02 SSOT check: no redundant manual window_short/window_label in codes JSON, no unresolved placeholders
    codes_raw = json.loads((ROOT / "data/mud-fishing-codes.json").read_text(encoding="utf-8"))
    u2_raw = codes_raw.get("update2_notice", {})
    require("window_utc" in u2_raw, "Missing window_utc in data/mud-fishing-codes.json")
    require("window_short" not in u2_raw and "window_label" not in u2_raw, "Redundant window_short/window_label in codes JSON")
    for p in PAGES_DATA["pages"]:
        rel = f"mud-fishing/{p['slug']}/index.html" if p["slug"] else "mud-fishing/index.html"
        html = (ROOT / rel).read_text(encoding="utf-8")
        require("{u2_" not in html and "{u3_" not in html, f"Unresolved u2/u3 placeholder in {rel}")


def main() -> None:
    verify_pages()
    verify_shared_registrations()
    print("check_mud_fishing.py PASS (11 pages, 0 errors, LF, FAQ parity, anchors, ads, sitemap verified)")


if __name__ == "__main__":
    main()
