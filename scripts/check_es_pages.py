#!/usr/bin/env python3
"""Validate Spanish Heartopia pages (/es/, /es/download/) and cross-locale hreflang wiring (stdlib only)."""
import html as html_lib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")
ALLOWED_EXT_HOSTS = {
    "heartopia.xd.com",
    "store.steampowered.com",
    "play.google.com",
    "apps.apple.com",
}


def strip_tags(raw: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", "", raw))).strip()


def extract_json_ld(html: str) -> dict:
    m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', html)
    if not m:
        raise RuntimeError("Missing JSON-LD block")
    return json.loads(m.group(1))


def check_faq_sync(label: str, html: str) -> None:
    sec_m = re.search(r'<section id="faq"[^>]*>([\s\S]*?)</section>', html)
    if not sec_m:
        raise RuntimeError(f"{label}: missing <section id=\"faq\">")
    sec = sec_m.group(1)
    dom_pairs = []
    for dm in re.finditer(r"<details[^>]*>([\s\S]*?)</details>", sec):
        block = dm.group(1)
        qm = re.search(r"<summary[^>]*>([\s\S]*?)</summary>", block)
        am = re.search(r"<p[^>]*>([\s\S]*?)</p>", block)
        if not qm or not am:
            raise RuntimeError(f"{label}: malformed FAQ details block")
        dom_pairs.append((strip_tags(qm.group(1)), strip_tags(am.group(1))))
    ld = extract_json_ld(html)
    faq_node = next((n for n in ld.get("@graph", []) if n.get("@type") == "FAQPage"), None)
    if not faq_node:
        raise RuntimeError(f"{label}: missing FAQPage in JSON-LD")
    ld_pairs = [
        (q.get("name", "").strip(), q.get("acceptedAnswer", {}).get("text", "").strip())
        for q in faq_node.get("mainEntity", [])
    ]
    if dom_pairs != ld_pairs or len(dom_pairs) < 4:
        raise RuntimeError(f"{label}: visible FAQ ({len(dom_pairs)}) != JSON-LD FAQ ({len(ld_pairs)})")


def check_page(rel: str, expected_format: str, max_ext: int, min_imgs: int, required_tokens: list[str]) -> None:
    p = ROOT / rel
    if not p.is_file():
        raise RuntimeError(f"Missing generated file: {rel}")
    html = p.read_text(encoding="utf-8")

    if f'data-format="{expected_format}"' not in html:
        raise RuntimeError(f"{rel}: missing data-format=\"{expected_format}\"")
    if DECOR_EMOJI_RE.search(html):
        raise RuntimeError(f"{rel}: contains decorative emoji")

    # Title & description lengths
    tm = re.search(r"<title>(.*?)</title>", html)
    dm = re.search(r'<meta name="description" content="(.*?)">', html)
    if not tm or not dm:
        raise RuntimeError(f"{rel}: missing title or meta description")
    title = html_lib.unescape(tm.group(1))
    desc = html_lib.unescape(dm.group(1))
    if len(title) > 65:
        raise RuntimeError(f"{rel}: title too long ({len(title)}): {title}")
    if not (110 <= len(desc) <= 160):
        raise RuntimeError(f"{rel}: meta description length out of range ({len(desc)}): {desc}")

    # External links inside <main>
    main_m = re.search(r"<main[^>]*>([\s\S]*?)</main>", html)
    if not main_m:
        raise RuntimeError(f"{rel}: missing <main>")
    main_html = main_m.group(1)
    ext_links = re.findall(r'<a[^>]+href="(https?://[^"]+)"', main_html)
    ext_links = [u for u in ext_links if not u.startswith("https://heartopia.life/")]
    if len(ext_links) > max_ext:
        raise RuntimeError(f"{rel}: external links in <main> ({len(ext_links)}) > {max_ext}: {ext_links}")
    for u in ext_links:
        host = u.split("/")[2].lower()
        if host not in ALLOWED_EXT_HOSTS:
            raise RuntimeError(f"{rel}: disallowed external host {host} in {u}")

    # Images inside <main>
    imgs = re.findall(r'<img[^>]+src="([^"]+)"', main_html)
    if len(imgs) < min_imgs:
        raise RuntimeError(f"{rel}: main images ({len(imgs)}) < {min_imgs}")
    for src in imgs:
        asset = ROOT / src.lstrip("/")
        if not asset.is_file():
            raise RuntimeError(f"{rel}: broken image asset {src}")

    # Required dynamic tokens
    for tok in required_tokens:
        if tok not in html:
            raise RuntimeError(f"{rel}: missing required dynamic token: {tok}")

    check_faq_sync(rel, html)


def check_hreflangs() -> None:
    home_targets = ["index.html", "ko/index.html", "es/index.html"]
    for rel in home_targets:
        html = (ROOT / rel).read_text(encoding="utf-8")
        for href in ["https://heartopia.life/", "https://heartopia.life/ko/", "https://heartopia.life/es/"]:
            if f'href="{href}"' not in html:
                raise RuntimeError(f"{rel}: missing bidirectional hreflang link to {href}")

    dl_targets = ["download/index.html", "id/download/index.html", "pt-br/download/index.html", "es/download/index.html"]
    for rel in dl_targets:
        html = (ROOT / rel).read_text(encoding="utf-8")
        for href in [
            "https://heartopia.life/download/",
            "https://heartopia.life/id/download/",
            "https://heartopia.life/pt-br/download/",
            "https://heartopia.life/es/download/",
        ]:
            if f'href="{href}"' not in html:
                raise RuntimeError(f"{rel}: missing bidirectional download hreflang link to {href}")

    es_codes = (ROOT / "es" / "codes" / "index.html").read_text(encoding="utf-8")
    for required_link in ['href="/es/"', 'href="/es/download/"']:
        if required_link not in es_codes:
            raise RuntimeError(f"es/codes/index.html: missing cross-link {required_link}")


def main() -> int:
    totals = json.loads((ROOT / "data" / "heartopia-hub-totals.json").read_text(encoding="utf-8"))["totals"]
    codes = json.loads((ROOT / "data" / "heartopia-codes.json").read_text(encoding="utf-8"))
    active_n = len(codes["active"])

    check_page(
        "es/index.html",
        expected_format="beginner",
        max_ext=2,
        min_imgs=3,
        required_tokens=[
            f"{active_n} activos",
            f">{totals['recipes']}<",
            f">{totals['fish']}<",
            f">{totals['birds']}<",
            f">{totals['insects']}<",
        ],
    )
    check_page(
        "es/download/index.html",
        expected_format="platform",
        max_ext=3,
        min_imgs=2,
        required_tokens=[
            f"Códigos activos ({active_n})",
            "com.xd.xdtglobal.gp",
            "iOS 13.0",
            "3,87 GB",
            "steam-heartopia-es.webp",
        ],
    )
    check_hreflangs()
    print(f"PASS check_es_pages.py (es/index.html, es/download/index.html, bidirectional hreflang & {active_n} active codes verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
