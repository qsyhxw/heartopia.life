#!/usr/bin/env python3
"""Validator for data/more-games.json, index.html#more-games, and /games/index.html.

Enforces SOP 02 §2.7 (v3.94):
- Root homepage #more-games has 6-8 cards (hard cap <= 10) matching select_home_games()
- Root homepage links to /games/ with accurate total count
- /games/index.html lists every registered game exactly once, grouped cleanly
- Zero external links, zero target="_blank", zero onclick in discovery cards
- Every thumbnail exists on disk and every destination route exists on disk
- /games/index.html is pure LF, noindex/follow, zero ads, and excluded from sitemap.xml
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_more_games import load_data, select_home_games  # noqa: E402


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


class AnchorImgParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.anchors: list[dict[str, str]] = []
        self.imgs: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        if tag.lower() == "a":
            self.anchors.append(amap)
        elif tag.lower() == "img":
            self.imgs.append(amap)


def parse_fragment(fragment: str) -> AnchorImgParser:
    p = AnchorImgParser()
    p.feed(fragment)
    p.close()
    return p


def check_route_exists(route: str) -> None:
    require(route.startswith("/") and route.endswith("/"), f"Route must be slash-bounded internal path: {route}")
    target = ROOT / route.strip("/") / "index.html"
    require(target.is_file(), f"Missing target page on disk for route {route}: {target}")


def check_image_exists(src: str) -> None:
    clean = urlsplit(src).path
    require(clean.startswith("/"), f"Image src must be root-relative: {src}")
    target = ROOT / clean.lstrip("/")
    require(target.is_file(), f"Missing thumbnail file on disk: {src}")


def verify_all() -> None:
    data = load_data(ROOT / "data/more-games.json")
    games = data["games"]
    groups = data["groups"]
    max_cards = int(data.get("max_home_cards", 8))
    hard_cap = int(data.get("hard_max_home_cards", 10))

    require(6 <= max_cards <= hard_cap <= 10, f"Invalid limits: max={max_cards}, hard={hard_cap}")
    require(len(games) > 8, f"Expected > 8 games for /games/ directory, got {len(games)}")

    ids = [g["id"] for g in games]
    require(len(ids) == len(set(ids)), "Duplicate game IDs in data/more-games.json")
    group_ids = {grp["id"] for grp in groups}
    for g in games:
        require(g["group"] in group_ids, f"Unknown group for {g['id']}: {g['group']}")
        require(g["url"] == f'/{g["id"]}/', f"Game URL mismatch for {g['id']}: {g['url']}")
        check_route_exists(g["url"])
        check_image_exists(g["image"])

    # 1. Verify root index.html#more-games
    home_html = (ROOT / "index.html").read_text(encoding="utf-8")
    require("<title>Heartopia Wiki, Database & Tools: Codes, Map, Events</title>" in home_html, "Root <title> changed unexpectedly")
    require('<link rel="canonical" href="https://heartopia.life/">' in home_html, "Root canonical changed unexpectedly")

    mg_matches = re.findall(r'<section id="more-games"[\s\S]*?</section>', home_html)
    require(len(mg_matches) == 1, f"Expected exactly 1 #more-games section in index.html, found {len(mg_matches)}")
    mg_html = mg_matches[0]
    mg_parsed = parse_fragment(mg_html)

    expected_home = select_home_games(data)
    expected_home_urls = [g["url"] for g in expected_home]

    card_links = []
    dir_links = []
    for a in mg_parsed.anchors:
        href = a.get("href", "")
        require(href and not urlsplit(href).scheme and not href.startswith("//"), f"External link in #more-games: {href}")
        require("target" not in a and "onclick" not in a, f"Disallowed target/onclick on #more-games link: {href}")
        if href == "/games/":
            dir_links.append(a)
        else:
            card_links.append(a)

    require(len(dir_links) >= 1, "Root #more-games missing /games/ directory link")
    require(f"View all {len(games)} games" in mg_html, f"Root #more-games missing accurate count 'View all {len(games)} games'")
    require(6 <= len(card_links) <= hard_cap, f"Root #more-games card count out of bounds (6..{hard_cap}): {len(card_links)}")
    actual_home_urls = [a["href"] for a in card_links]
    require(actual_home_urls == expected_home_urls, f"Root #more-games cards drift: actual={actual_home_urls} expected={expected_home_urls}")
    require(len(mg_parsed.imgs) == len(expected_home), f"Root #more-games image count mismatch: {len(mg_parsed.imgs)} vs {len(expected_home)}")
    for img in mg_parsed.imgs:
        check_image_exists(img.get("src", ""))

    # 2. Verify /games/index.html
    games_path = ROOT / "games/index.html"
    require(games_path.is_file(), "Missing games/index.html")
    raw_bytes = games_path.read_bytes()
    require(b"\r\n" not in raw_bytes, "games/index.html must use pure LF")
    games_html = raw_bytes.decode("utf-8")

    require('<meta name="robots" content="noindex, follow">' in games_html, "games/index.html must be noindex, follow")
    require('<link rel="canonical" href="https://heartopia.life/games/">' in games_html, "games/index.html canonical mismatch")
    require("ads-2368.js" not in games_html and "createAd(" not in games_html, "games/index.html must not contain ads")
    require(f"All {len(games)} Games Covered on Heartopia.Life" in games_html, "games/index.html heading count mismatch")

    main_m = re.search(r"<main\b[\s\S]*?</main>", games_html)
    require(main_m is not None, "games/index.html missing <main>")
    main_parsed = parse_fragment(main_m.group(0))
    dir_cards = [a for a in main_parsed.anchors if "gi-card" in a.get("class", "").split()]
    dir_urls = [a.get("href", "") for a in dir_cards]
    expected_all_urls = {g["url"] for g in games}

    require(len(dir_cards) == len(games), f"games/index.html card count mismatch: {len(dir_cards)} vs {len(games)}")
    require(set(dir_urls) == expected_all_urls and len(dir_urls) == len(set(dir_urls)), "games/index.html cards do not match data/more-games.json 1:1")
    for a in dir_cards:
        href = a.get("href", "")
        require(not urlsplit(href).scheme and "target" not in a and "onclick" not in a, f"Invalid card link in games/index.html: {href}")
        check_route_exists(href)
    for img in main_parsed.imgs:
        check_image_exists(img.get("src", ""))

    # 3. Verify /games/ is NOT in sitemap.xml (because noindex, follow)
    sm_root = ET.parse(ROOT / "sitemap.xml").getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in sm_root.findall(".//sm:loc", ns) if el.text}
    require("https://heartopia.life/games/" not in locs, "noindex /games/ must not appear in sitemap.xml")

    print(
        f"PASS check_more_games.py: home={len(card_links)}/{max_cards} (hard cap {hard_cap}), "
        f"/games/={len(dir_cards)}/{len(games)} in {len(groups)} groups, 0 external links, noindex/0-ads verified."
    )


if __name__ == "__main__":
    verify_all()
