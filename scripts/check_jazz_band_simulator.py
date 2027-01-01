#!/usr/bin/env python3
"""Validate all Jazz Band Simulator section pages, schemas, links, assets, and ads (stdlib-only)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/jazz-band-simulator-pages.json").read_text(encoding="utf-8"))
PAGES = DATA["pages"]
AD_SLOTS = ("heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3")

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001F9FF\U00002600-\U000027BF\U0001FA00-\U0001FAFF]"
)
BANNED_PHRASES = (
    "not tested by this site",
    "we have not tested",
    "no hands-on testing",
    "source-based guide",
    "community reports describe",
    "decision framework",
    "not an official tier list",
    "sources & verification",
)


def main() -> int:
    errors: list[str] = []
    valid_urls = {p["url"] for p in PAGES}

    for p in PAGES:
        fp = ROOT / p["file"]
        if not fp.is_file():
            errors.append(f"MISSING FILE: {p['file']}")
            continue
        raw = fp.read_bytes()
        if b"\r\n" in raw:
            errors.append(f"CRLF FOUND: {p['file']}")
        html = raw.decode("utf-8")

        # 1. Title & Description length + canonical + H1
        tm = re.search(r"<title>(.*?)</title>", html, re.S)
        dm = re.search(r'<meta name="description" content="(.*?)"', html)
        cm = re.search(r'<link rel="canonical" href="(.*?)"', html)
        h1s = re.findall(r"<h1\b[^>]*>(.*?)</h1>", html, re.S)
        if not tm or len(tm.group(1)) > 65:
            errors.append(f"BAD TITLE ({len(tm.group(1)) if tm else 0}): {p['file']}")
        if not dm or not (100 <= len(dm.group(1)) <= 165):
            errors.append(f"BAD DESC ({len(dm.group(1)) if dm else 0}): {p['file']}")
        expected_canon = "https://heartopia.life" + p["url"]
        if not cm or cm.group(1) != expected_canon:
            errors.append(f"BAD CANONICAL: {p['file']}")
        if len(h1s) != 1:
            errors.append(f"H1 COUNT != 1 ({len(h1s)}): {p['file']}")

        # 2. Zero emoji & zero banned phrases & zero foreign game CSS
        if EMOJI_RE.search(html):
            errors.append(f"EMOJI FOUND: {p['file']}")
        lower = html.lower()
        for bp in BANNED_PHRASES:
            if bp in lower:
                errors.append(f"BANNED PHRASE '{bp}': {p['file']}")
        if "/assets/loftia/" in html or "/assets/drag-a-zombie-home/" in html or "/assets/petit-planet/" in html:
            errors.append(f"FOREIGN CSS/ASSET LEAK: {p['file']}")

        # 3. Ads isolation (trust pages = 0 ads, regular pages = exact 3 slots + NitroPay)
        is_plain = bool(p.get("plain"))
        has_nitro = "s.nitropay.com/ads-2368.js" in html
        present_slots = [s for s in AD_SLOTS if f'id="{s}"' in html]
        if is_plain:
            if has_nitro or present_slots or "createAd(" in html:
                errors.append(f"AD LEAK ON TRUST PAGE: {p['file']}")
        else:
            if not has_nitro or present_slots != list(AD_SLOTS) or "createAd('heartopia_anchor'" not in html:
                errors.append(f"MISSING NITRO/SLOTS ON REGULAR PAGE: {p['file']} slots={present_slots}")

        # 4. JSON-LD parseable & strict section#faq 1:1 question/answer/count/order parity (A04)
        lds = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        for idx, blk in enumerate(lds):
            try:
                obj = json.loads(blk)
            except Exception as exc:
                errors.append(f"INVALID JSON-LD #{idx} in {p['file']}: {exc}")
                continue
            if obj.get("@type") == "FAQPage":
                sec_m = re.search(r'<section\b[^>]*id="faq"[^>]*>([\s\S]*?)</section>', html)
                if not sec_m:
                    errors.append(f"MISSING VISIBLE section#faq for FAQPage in {p['file']}")
                    continue
                dom_pairs = re.findall(
                    r'<details\b[^>]*>\s*<summary>(.*?)</summary>\s*<p>(.*?)</p>\s*</details>',
                    sec_m.group(1),
                    re.S,
                )
                import html as html_lib
                dom_norm = [(html_lib.unescape(q).strip(), html_lib.unescape(a).strip()) for q, a in dom_pairs]
                ld_norm = [
                    (str(qobj.get("name", "")).strip(), str(qobj.get("acceptedAnswer", {}).get("text", "")).strip())
                    for qobj in obj.get("mainEntity", [])
                ]
                if dom_norm != ld_norm or not ld_norm:
                    errors.append(f"FAQ 1:1 PARITY MISMATCH in {p['file']}: dom={len(dom_norm)} ld={len(ld_norm)}")

        # 5. Internal section links & assets exist
        for href in re.findall(r'href="(/jazz-band-simulator/[^"#?]*)"', html):
            if href not in valid_urls:
                errors.append(f"BROKEN SECTION LINK '{href}' in {p['file']}")
        for src in re.findall(r'src="(/assets/[^"?]+)"', html):
            if not (ROOT / src.lstrip("/")).is_file():
                errors.append(f"MISSING ASSET '{src}' in {p['file']}")

        # 6. Footer link count (15-25 range, 02 §5.2)
        fm = re.search(r"<footer\b[^>]*>([\s\S]*?)</footer>", html)
        if not fm:
            errors.append(f"MISSING FOOTER: {p['file']}")
        else:
            flinks = re.findall(r"<a\b", fm.group(1))
            if not (15 <= len(flinks) <= 25):
                errors.append(f"FOOTER LINKS OUT OF RANGE ({len(flinks)}): {p['file']}")

        # 7. Brand header links to /jazz-band-simulator/ (never host root)
        hm = re.search(r"<header\b[^>]*>([\s\S]*?)</header>", html)
        if not hm or 'class="jbs-brand" href="/jazz-band-simulator/"' not in hm.group(1):
            errors.append(f"BAD HEADER BRAND RETURN: {p['file']}")

    if errors:
        print("CHECK FAILED:")
        for e in errors:
            print(" -", e)
        return 1

    print(f"CHECK PASS: {len(PAGES)} Jazz Band Simulator pages verified (0 errors, pure LF, ads/FAQ/links/footer OK).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
