"""Strict validator for Witchbrook section facts, formats, media, schemas, navigation, and ad boundaries."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/witchbrook-pages.json").read_text(encoding="utf-8"))
SITE = "https://heartopia.life"


def fail(msg: str) -> None:
    raise RuntimeError(f"Witchbrook check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def main() -> None:
    sitemap_raw = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    sm_root = ET.fromstring(sitemap_raw)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sm_entries: dict[str, list[str]] = {}
    for url_el in sm_root.findall("s:url", ns):
        loc = (url_el.findtext("s:loc", "", ns) or "").strip()
        lastmod = (url_el.findtext("s:lastmod", "", ns) or "").strip()
        sm_entries.setdefault(loc, []).append(lastmod)

    covenmates = DATA["covenmates"]
    revealed_count = sum(1 for c in covenmates if c["status"] == "revealed")
    area_count = len(DATA["mossport_areas"])
    dev_updates = DATA["dev_blogs"]
    updates_count = len(dev_updates)
    official_blog_count = sum(1 for b in dev_updates if b.get("channel") == "Official Dev Blog")
    steam_only_count = sum(1 for b in dev_updates if b.get("channel") == "Steam Announcement")
    oracle_count = len(DATA["oracle_issues"])
    lang_count = len(DATA["languages"])
    similar_games = DATA["similar_games"]
    similar_total = len(similar_games)
    similar_upcoming = sum(1 for g in similar_games if g["status"] == "upcoming")
    similar_playable = sum(1 for g in similar_games if g["status"] == "playable")
    similar_coop = sum(1 for g in similar_games if g["coop"])
    similar_switch = sum(1 for g in similar_games if g["on_switch"])
    similar_demo = sum(1 for g in similar_games if g["has_demo"])
    require(similar_total == similar_upcoming + similar_playable and similar_total >= 12, f"invalid similar_games split: {similar_total}/{similar_upcoming}/{similar_playable}")

    # A04 / B01 channel count assertions
    require(official_blog_count == 11, f"expected 11 Official Dev Blog entries, got {official_blog_count}")
    require(steam_only_count == 1, f"expected 1 Steam Announcement entry, got {steam_only_count}")
    require(updates_count == official_blog_count + steam_only_count == 12, f"expected 12 merged updates, got {updates_count}")
    require(oracle_count == 5, f"expected 5 Witchbrook Oracle issues, got {oracle_count}")

    # Exact sitemap set parity for /witchbrook/ prefix
    expected_wb_urls = {SITE + (f"/witchbrook/{p['slug']}/" if p["slug"] else "/witchbrook/") for p in DATA["pages"]}
    actual_wb_urls = {loc for loc in sm_entries if loc.startswith(f"{SITE}/witchbrook/")}
    require(actual_wb_urls == expected_wb_urls, f"sitemap /witchbrook/ mismatch: expected {sorted(expected_wb_urls)}, got {sorted(actual_wb_urls)}")

    for page in DATA["pages"]:
        slug = page["slug"]
        rel = f"witchbrook/{slug}/index.html" if slug else "witchbrook/index.html"
        file_path = ROOT / rel
        require(file_path.exists(), f"Missing {rel}")
        raw = file_path.read_text(encoding="utf-8")
        soup = BeautifulSoup(raw, "html.parser")

        # B01-B03 regression guards across all pages
        require("all 12 official dev blogs" not in raw.lower(), f"{rel}: B01 regression - do not call 12 cross-channel updates '12 official dev blogs'")
        require("12 official dev blogs" not in raw.lower(), f"{rel}: B01 regression - distinguish 11 dev blogs + 1 Steam First Look")
        require("console certification passed on dec 16" not in raw.lower(), f"{rel}: B02 regression - Dec 16 is confirmation date, not certification date")
        require("or post-launch physical copy" not in raw.lower(), f"{rel}: B03 regression - physical platforms not yet announced")
        require("game pass core/standard/ultimate" not in raw.lower(), f"{rel}: B03 regression - use current Xbox Game Pass Essential/Premium/Ultimate tiers")

        # 1. Brand return & no host domain in header
        brand = soup.select_one("header a.wb-brand")
        require(bool(brand and brand.get("href") == "/witchbrook/"), f"{rel}: header brand must point to /witchbrook/")
        require("heartopia" not in brand.get_text(" ", strip=True).lower(), f"{rel}: host domain in header brand")

        # 2. Theme isolation
        css_hrefs = [link.get("href", "").split("?")[0] for link in soup.select('link[rel="stylesheet"]')]
        require("/assets/witchbrook/theme.css" in css_hrefs, f"{rel}: missing Witchbrook theme.css")
        for href in css_hrefs:
            if href.startswith("/assets/"):
                parts = href.split("/")
                if len(parts) >= 4 and parts[2] not in ("witchbrook", "css", "js"):
                    fail(f"{rel}: foreign game CSS {href}")

        # 3. Canonical, H1, sitemap uniqueness & lastmod sync
        route = f"/witchbrook/{slug}/" if slug else "/witchbrook/"
        full_url = SITE + route
        canonical = soup.select_one('link[rel="canonical"]')
        require(bool(canonical and canonical.get("href") == full_url), f"{rel}: bad canonical")
        require(full_url in sm_entries and len(sm_entries[full_url]) == 1, f"{rel}: sitemap must contain {full_url} exactly once")
        require(sm_entries[full_url][0] == page["updated"], f"{rel}: sitemap lastmod {sm_entries[full_url][0]} != {page['updated']}")
        h1s = soup.select("h1")
        require(len(h1s) == 1 and "witchbrook" in h1s[0].get_text().lower(), f"{rel}: bad H1")

        # 4. Exact script allowlist & ad boundaries
        exec_scripts = [
            s for s in soup.select("script")
            if (s.get("type") or "").lower() != "application/ld+json"
        ]
        if page.get("plain"):
            require("ads-2368.js" not in raw and "createAd(" not in raw, f"{rel}: trust page must not load ads")
            require("heartopia_in_content" not in raw, f"{rel}: trust page must not have ad slots")
            require(len(exec_scripts) == 3, f"{rel}: trust page must have exactly 3 analytics scripts, got {len(exec_scripts)}")
            require(soup.select_one(".wb-breadcrumb") is None, f"{rel}: plain trust page must not render breadcrumbs")
        else:
            require("ads-2368.js" in raw and "createAd('heartopia_anchor'" in raw, f"{rel}: missing NitroPay integration")
            require(len(re.findall(r"window\['nitroAds'\]\.createAd\(", raw)) == 6, f"{rel}: expected 6 createAd calls")
            for slot in ("heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"):
                require(f'id="{slot}"' in raw, f"{rel}: missing ad slot {slot}")
            require(bool(soup.select_one("body[data-format]")), f"{rel}: missing data-format")
            require(bool(soup.select_one('body[data-lifecycle="pre-release"]')), f"{rel}: missing pre-release data-lifecycle")

        # 5. JSON-LD FAQ parity (question + answer text + order) & BreadcrumbList check
        faq_details = soup.select("#faq details")
        ld_scripts = [json.loads(s.string) for s in soup.select('script[type="application/ld+json"]') if s.string]
        faq_schemas = [s for s in ld_scripts if s.get("@type") == "FAQPage"]
        if faq_details:
            require(len(faq_schemas) == 1, f"{rel}: visible FAQ missing FAQPage schema")
            s_pairs = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq_schemas[0]["mainEntity"]]
            v_pairs = [
                (
                    d.select_one("summary").get_text("", strip=True),
                    re.sub(r"\s+", " ", d.select_one("p").get_text("", strip=False)).strip(),
                )
                for d in faq_details
            ]
            require(s_pairs == v_pairs, f"{rel}: FAQ schema Q/A mismatch with visible DOM")

        bc_schemas = [s for s in ld_scripts if s.get("@type") == "BreadcrumbList"]
        if slug and not page.get("plain"):
            require(len(bc_schemas) == 1 and bool(soup.select_one(".wb-breadcrumb")), f"{rel}: inner guide missing BreadcrumbList")
            items = bc_schemas[0]["itemListElement"]
            require(items[0]["item"] == f"{SITE}/witchbrook/" and items[-1]["item"] == full_url, f"{rel}: bad BreadcrumbList URLs")

        # 6. Footer & privacy anchor
        footer = soup.select_one("footer.site-footer")
        require(bool(footer), f"{rel}: missing site-footer")
        f_hrefs = [a.get("href") for a in footer.select("a")]
        for req_href in ("/witchbrook/about/", "/witchbrook/contact/", "/privacy/#witchbrook", "/#more-games"):
            require(req_href in f_hrefs, f"{rel}: footer missing {req_href}")

        # 7. Images exist locally, non-empty unique descriptive alts
        alts = []
        for img in soup.select("main img"):
            src = img.get("src", "")
            require(src.startswith("/assets/witchbrook/"), f"{rel}: unexpected img src {src}")
            require((ROOT / src.lstrip("/")).exists(), f"{rel}: missing image file {src}")
            alt = (img.get("alt") or "").strip()
            require(bool(alt) and bool(img.get("width")) and bool(img.get("height")), f"{rel}: img missing alt/width/height")
            alts.append(alt.lower())
        require(len(alts) == len(set(alts)), f"{rel}: duplicate alt text detected")

        # 8. Page-specific fact & format assertions
        if slug == "dev-updates":
            upd_rows = soup.select("#wb-upd-tbody tr")
            require(len(upd_rows) == updates_count, f"{rel}: dev update rows {len(upd_rows)} != {updates_count}")
            row_blogs = sum(1 for tr in upd_rows if tr.get("data-channel") == "Official Dev Blog")
            row_steam = sum(1 for tr in upd_rows if tr.get("data-channel") == "Steam Announcement")
            require(row_blogs == 11 and row_steam == 1, f"{rel}: DOM channel split {row_blogs}/{row_steam} != 11/1")
            for tr in upd_rows:
                require(bool(tr.get("data-date")) and tr.get("data-category") in ("milestone", "systems", "world"), f"{rel}: invalid dev update row data attributes")
            oracle_rows = soup.select("#witchbrook-oracle tbody tr")
            require(len(oracle_rows) == oracle_count, f"{rel}: oracle rows {len(oracle_rows)} != {oracle_count}")
            require("/assets/witchbrook/gone-gold-celebration.webp" in raw, f"{rel}: missing Gone Gold image")
            require("/assets/witchbrook/telekinesis-coop-decor.webp" in raw, f"{rel}: missing telekinesis image")
            require(f"{lang_count} Confirmed Launch Languages" in raw, f"{rel}: language count mismatch")
            require("/assets/witchbrook/updates-filter.js?v=" in raw, f"{rel}: missing updates-filter.js")
        elif slug == "characters-romance":
            rows = soup.select("#wb-char-tbody tr")
            require(len(rows) == len(covenmates), f"{rel}: table rows {len(rows)} != {len(covenmates)}")
            avatars = soup.select("#wb-char-tbody img.wb-char-avatar")
            require(len(avatars) == len(covenmates), f"{rel}: every covenmate row must have a portrait icon")
            require("Ann Cotton" in raw, f"{rel}: missing 10th revealed covenmate Ann Cotton")
            require("Going Steady" in raw and "locked off" in raw, f"{rel}: missing Dec 16 Going Steady co-op exclusivity rule")
            require(f"Revealed ({revealed_count})" in raw, f"{rel}: filter revealed count mismatch")
        elif slug == "co-op-multiplayer":
            require("/assets/witchbrook/steam-coop-features.webp" in raw, f"{rel}: missing F7 Steam store feature screenshot")
            require("/assets/witchbrook/steam-pc-specs.webp" in raw, f"{rel}: missing F7 Steam PC specs screenshot")
            require("/assets/witchbrook/multiplayer-session-ui.webp" in raw, f"{rel}: missing Dec 16 Multiplayer Session UI screenshot")
            require("/assets/witchbrook/yew-lane-cottages-map.webp" in raw, f"{rel}: missing Dec 16 Yew Lane cottages map screenshot")
            require("/assets/witchbrook/waterwheel-cottage-winter.webp" in raw, f"{rel}: missing Dec 16 Waterwheel winter cottage screenshot")
            for cottage in ("Sunroom", "Overlook", "Waterwheel"):
                require(cottage in raw, f"{rel}: missing multiplayer cottage {cottage}")
            require("Essential, Premium, or Ultimate" in raw, f"{rel}: missing updated Xbox Game Pass online tier names")
            require("Switch 1 Confirmed (Day 1)" in raw and "Cross-vendor matrix TBD" in raw, f"{rel}: crossplay matrix must distinguish confirmed vs TBD")
        elif slug == "mossport-map":
            require("/assets/witchbrook/mossport-map-overview.webp" in raw, f"{rel}: missing official Mossport map image")
            rows = soup.select("#districts tbody tr")
            require(len(rows) == area_count, f"{rel}: district rows {len(rows)} != {area_count}")
            require("all 11 confirmed" not in raw.lower() and "all 9 confirmed districts" not in raw.lower(), f"{rel}: ambiguous district count wording")
        elif slug == "games-like-witchbrook":
            sim_rows = soup.select("#wb-sim-tbody tr")
            require(len(sim_rows) == similar_total, f"{rel}: similar game rows {len(sim_rows)} != {similar_total}")
            row_up = sum(1 for tr in sim_rows if tr.get("data-status") == "upcoming")
            row_pl = sum(1 for tr in sim_rows if tr.get("data-status") == "playable")
            row_coop = sum(1 for tr in sim_rows if tr.get("data-coop") == "yes")
            row_sw = sum(1 for tr in sim_rows if tr.get("data-switch") == "yes")
            row_demo = sum(1 for tr in sim_rows if tr.get("data-demo") == "yes")
            require(row_up == similar_upcoming and row_pl == similar_playable, f"{rel}: status counts {row_up}/{row_pl} != {similar_upcoming}/{similar_playable}")
            require(row_coop == similar_coop and row_sw == similar_switch and row_demo == similar_demo, f"{rel}: feature counts mismatch")
            thumbs = soup.select("#wb-sim-tbody img.wb-game-thumb")
            require(len(thumbs) == similar_total, f"{rel}: every similar game row must have a thumbnail")
            require("/assets/witchbrook/similar-filter.js?v=" in raw, f"{rel}: missing similar-filter.js")
            meta_desc = (soup.select_one('meta[name="description"]') or {}).get("content", "")
            require(str(similar_total) in meta_desc, f"{rel}: meta description missing dynamic total {similar_total}")
            ans_text = (soup.select_one(".wb-answer-box") or soup).get_text(" ", strip=True)
            require(f"{similar_upcoming} upcoming games" in ans_text, f"{rel}: answer box missing dynamic upcoming count")
            chip_text = (soup.select_one(".wb-chip-bar") or soup).get_text(" ", strip=True)
            for label in (
                f"All ({similar_total})",
                f"Upcoming 2027+ ({similar_upcoming})",
                f"Playable Now ({similar_playable})",
                f"Online Co-Op ({similar_coop})",
                f"Nintendo Switch / 2 ({similar_switch})",
                f"Free Demo ({similar_demo})",
            ):
                require(label in chip_text, f"{rel}: missing chip label {label}")
            faq_text = (soup.select_one("#faq") or soup).get_text(" ", strip=True)
            require(f"{similar_upcoming} unreleased titles" in faq_text and f"{similar_coop} support multiplayer" in faq_text, f"{rel}: FAQ missing dynamic counts")
        elif slug == "":
            require("all 11 confirmed" not in raw.lower(), f"{rel}: hub still contains conflicting 11-area claim")
            require(f"{revealed_count} of {len(covenmates)}" in raw, f"{rel}: hub revealed count mismatch")
            require("/witchbrook/dev-updates/" in raw, f"{rel}: hub missing /witchbrook/dev-updates/ entry")
            require("/witchbrook/games-like-witchbrook/" in raw, f"{rel}: hub missing /witchbrook/games-like-witchbrook/ entry")

    # 9. Root More games card (entire card internal only)
    root_home = BeautifulSoup((ROOT / "index.html").read_text(encoding="utf-8"), "html.parser")
    more = root_home.select_one("#more-games")
    require(bool(more), "Root index.html missing #more-games")
    wb_cards = [a for a in more.select("a") if a.get("href") == "/witchbrook/"]
    require(len(wb_cards) == 1, "Root #more-games must have exactly one /witchbrook/ card")
    require(not wb_cards[0].get("target"), "Root #more-games card must not open in new tab")

    # 10. Privacy section anchor
    privacy_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="witchbrook"' in privacy_html, 'privacy/index.html missing id="witchbrook" section')

    print(
        f"PASS Witchbrook strict check ({len(DATA['pages'])} pages, {updates_count} official updates "
        f"[{official_blog_count} dev blogs + {steam_only_count} Steam First Look], {oracle_count} Oracle issues, "
        f"{revealed_count}/{len(covenmates)} covenmates + portraits, {area_count} area groups, "
        "F7 store & multiplayer UI screenshots, FAQ Q/A parity, B01-B03 guards, ad & script allowlist)"
    )


if __name__ == "__main__":
    main()
