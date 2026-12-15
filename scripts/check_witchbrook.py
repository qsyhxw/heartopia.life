"""Validate the Witchbrook section structure, links, theme isolation, and ad boundaries."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/witchbrook-pages.json").read_text(encoding="utf-8"))
SITE = "https://heartopia.life"


def main() -> None:
    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    ET.fromstring(sitemap)

    for page in DATA["pages"]:
        slug = page["slug"]
        rel = f"witchbrook/{slug}/index.html" if slug else "witchbrook/index.html"
        file_path = ROOT / rel
        assert file_path.exists(), f"Missing {rel}"
        raw = file_path.read_text(encoding="utf-8")
        soup = BeautifulSoup(raw, "html.parser")

        # Brand return & no host domain in header subtitle
        brand = soup.select_one("header a.wb-brand")
        assert brand and brand.get("href") == "/witchbrook/", f"{rel}: header brand must point to /witchbrook/"
        assert "heartopia" not in brand.get_text(" ", strip=True).lower(), f"{rel}: host domain in header brand"

        # Theme isolation: must load /assets/witchbrook/theme.css and no other game's CSS
        css_hrefs = [link.get("href", "").split("?")[0] for link in soup.select('link[rel="stylesheet"]')]
        assert "/assets/witchbrook/theme.css" in css_hrefs, f"{rel}: missing Witchbrook theme.css"
        for href in css_hrefs:
            if href.startswith("/assets/"):
                parts = href.split("/")
                if len(parts) >= 4 and parts[2] not in ("witchbrook", "css", "js"):
                    raise AssertionError(f"{rel}: foreign game CSS {href}")

        # Canonical & H1
        route = f"/witchbrook/{slug}/" if slug else "/witchbrook/"
        canonical = soup.select_one('link[rel="canonical"]')
        assert canonical and canonical.get("href") == SITE + route, f"{rel}: bad canonical"
        assert f"<loc>{SITE + route}</loc>" in sitemap, f"{rel}: missing in sitemap.xml"
        h1s = soup.select("h1")
        assert len(h1s) == 1 and "witchbrook" in h1s[0].get_text().lower(), f"{rel}: bad H1"

        # Trust pages must have ZERO Nitro ads; regular pages must inherit Nitro + 3 containers
        if page.get("plain"):
            assert "ads-2368.js" not in raw and "createAd(" not in raw, f"{rel}: trust page must not load ads"
            assert "heartopia_in_content" not in raw, f"{rel}: trust page must not have ad slots"
        else:
            assert "ads-2368.js" in raw and "createAd('heartopia_anchor'" in raw, f"{rel}: missing NitroPay integration"
            for slot in ("heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"):
                assert f'id="{slot}"' in raw, f"{rel}: missing ad slot {slot}"
            assert soup.select_one("body[data-format]"), f"{rel}: missing data-format"

        # JSON-LD validity & FAQ parity
        faq_nodes = soup.select("#faq details summary")
        ld_scripts = [json.loads(s.string) for s in soup.select('script[type="application/ld+json"]') if s.string]
        faq_schemas = [s for s in ld_scripts if s.get("@type") == "FAQPage"]
        if faq_nodes:
            assert len(faq_schemas) == 1, f"{rel}: visible FAQ missing FAQPage schema"
            schema_qs = [q["name"] for q in faq_schemas[0]["mainEntity"]]
            visible_qs = [n.get_text(" ", strip=True) for n in faq_nodes]
            assert schema_qs == visible_qs, f"{rel}: FAQ schema mismatch with visible questions"

        # Footer privacy anchor & More games link
        footer = soup.select_one("footer.site-footer")
        assert footer, f"{rel}: missing site-footer"
        f_hrefs = [a.get("href") for a in footer.select("a")]
        assert "/witchbrook/about/" in f_hrefs, f"{rel}: footer missing /witchbrook/about/"
        assert "/witchbrook/contact/" in f_hrefs, f"{rel}: footer missing /witchbrook/contact/"
        assert "/privacy/#witchbrook" in f_hrefs, f"{rel}: footer missing /privacy/#witchbrook"
        assert "/#more-games" in f_hrefs, f"{rel}: footer missing /#more-games"

        # Images exist locally
        for img in soup.select("main img"):
            src = img.get("src", "")
            assert src.startswith("/assets/witchbrook/"), f"{rel}: unexpected img src {src}"
            assert (ROOT / src.lstrip("/")).exists(), f"{rel}: missing image file {src}"
            assert img.get("alt") is not None and img.get("width") and img.get("height"), f"{rel}: img missing alt/width/height"

    # Root More games card check
    root_home = BeautifulSoup((ROOT / "index.html").read_text(encoding="utf-8"), "html.parser")
    more = root_home.select_one("#more-games")
    assert more, "Root index.html missing #more-games"
    wb_cards = [a for a in more.select("a") if a.get("href") == "/witchbrook/"]
    assert len(wb_cards) == 1, "Root #more-games must have exactly one /witchbrook/ card"

    # Privacy section anchor check
    privacy_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    assert 'id="witchbrook"' in privacy_html, "privacy/index.html missing id=\"witchbrook\" section"

    print(f"PASS Witchbrook section ({len(DATA['pages'])} pages, theme isolation, ads, FAQ, More games, privacy anchor)")


if __name__ == "__main__":
    main()
