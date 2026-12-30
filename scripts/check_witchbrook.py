"""Strict stdlib-only validator for Witchbrook section facts, formats, media, schemas, navigation, and ad boundaries."""
from __future__ import annotations

import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/witchbrook-pages.json").read_text(encoding="utf-8"))
SITE = "https://heartopia.life"


def fail(msg: str) -> None:
    raise RuntimeError(f"Witchbrook check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


class Node:
    def __init__(self, tag: str, attrs: dict[str, str], parent: Node | None = None) -> None:
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: list[Node | str] = []

    def get(self, key: str, default=None):
        return self.attrs.get(key, default)

    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def text(self, strip: bool = True) -> str:
        parts: list[str] = []
        for ch in self.children:
            if isinstance(ch, str):
                parts.append(ch)
            else:
                parts.append(ch.text(strip=False))
        raw = "".join(parts)
        return re.sub(r"\s+", " ", raw).strip() if strip else raw

    def iter_nodes(self):
        for ch in self.children:
            if isinstance(ch, Node):
                yield ch
                yield from ch.iter_nodes()

    def find_all(self, predicate) -> list[Node]:
        return [n for n in self.iter_nodes() if predicate(n)]

    def find_one(self, predicate) -> Node | None:
        for n in self.iter_nodes():
            if predicate(n):
                return n
        return None


VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


class DOMBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document", {})
        self.stack: list[Node] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): ("" if v is None else v) for k, v in attrs}
        node = Node(tag.lower(), attr_map, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag.lower() not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): ("" if v is None else v) for k, v in attrs}
        node = Node(tag.lower(), attr_map, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == t:
                del self.stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if data:
            self.stack[-1].children.append(data)


def parse_dom(raw_html: str) -> Node:
    parser = DOMBuilder()
    parser.feed(raw_html)
    parser.close()
    return parser.root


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
    store_count = len(DATA["storefronts"])
    regional_price_count = len(DATA["regional_eshop_prices"])
    pending_region_count = len(DATA["pending_eshop_regions"])
    subject_count = len(DATA["magic_subjects"])
    npc_count = len(DATA["non_romance_npcs"])
    similar_games = DATA["similar_games"]
    similar_total = len(similar_games)
    similar_upcoming = sum(1 for g in similar_games if g["status"] == "upcoming")
    similar_playable = sum(1 for g in similar_games if g["status"] == "playable")
    similar_coop = sum(1 for g in similar_games if g["coop"])
    similar_switch = sum(1 for g in similar_games if g["on_switch"])
    similar_demo = sum(1 for g in similar_games if g["has_demo"])

    require(similar_total == similar_upcoming + similar_playable and similar_total >= 12, f"invalid similar_games split: {similar_total}/{similar_upcoming}/{similar_playable}")
    require(official_blog_count == 11, f"expected 11 Official Dev Blog entries, got {official_blog_count}")
    require(steam_only_count == 1, f"expected 1 Steam Announcement entry, got {steam_only_count}")
    require(updates_count == official_blog_count + steam_only_count == 12, f"expected 12 merged updates, got {updates_count}")
    require(oracle_count == 5, f"expected 5 Witchbrook Oracle issues, got {oracle_count}")
    require(store_count == 5, f"expected 5 storefronts, got {store_count}")
    require(regional_price_count >= 9, f"expected >= 9 verified regional eShop prices, got {regional_price_count}")
    require(pending_region_count >= 4, f"expected >= 4 pending eShop regions, got {pending_region_count}")
    require(subject_count == 4, f"expected 4 magic subjects, got {subject_count}")
    require(npc_count == 4, f"expected 4 non-romance NPCs, got {npc_count}")

    expected_wb_urls = {SITE + (f"/witchbrook/{p['slug']}/" if p["slug"] else "/witchbrook/") for p in DATA["pages"]}
    actual_wb_urls = {loc for loc in sm_entries if loc.startswith(f"{SITE}/witchbrook/")}
    require(actual_wb_urls == expected_wb_urls, f"sitemap /witchbrook/ mismatch: expected {sorted(expected_wb_urls)}, got {sorted(actual_wb_urls)}")

    for page in DATA["pages"]:
        slug = page["slug"]
        rel = f"witchbrook/{slug}/index.html" if slug else "witchbrook/index.html"
        file_path = ROOT / rel
        require(file_path.exists(), f"Missing {rel}")
        raw = file_path.read_text(encoding="utf-8")
        dom = parse_dom(raw)

        # Regression guards across all pages (2026-12-21 & 2026-12-23 audits)
        raw_low = raw.lower()
        require("all 12 official dev blogs" not in raw_low, f"{rel}: B01 regression - distinguish 11 dev blogs + 1 Steam First Look")
        require("12 official dev blogs" not in raw_low, f"{rel}: B01 regression - distinguish 11 dev blogs + 1 Steam First Look")
        require("console certification passed on dec 16" not in raw_low, f"{rel}: B02 regression - Dec 16 is confirmation date")
        require("or post-launch physical copy" not in raw_low, f"{rel}: B03 regression - physical platforms not yet announced")
        require("game pass core/standard/ultimate" not in raw_low, f"{rel}: B03 regression - use current Xbox Game Pass Essential/Premium/Ultimate tiers")
        require("digitally everywhere" not in raw_low, f"{rel}: 12-23 B02 regression - do not extrapolate $24.99 USD to all regions")
        require("manufacturing and certification" not in raw_low, f"{rel}: 12-23 B02 regression - do not invent physical delay reasons")
        require("spend merits to pass" not in raw_low, f"{rel}: 12-23 B03 regression - Merits allow entry to exams, not passing")
        require("boosts honey output" not in raw_low, f"{rel}: 12-23 B03 regression - official blog says sweeter honey, not higher output")
        require("only the $24.99 usd digital baseline is confirmed" not in raw_low, f"{rel}: 12-29 regression - 9 Nintendo eShop regional prices are now live")
        require("such as gbp, eur, and jpy) have not been published" not in raw_low, f"{rel}: 12-29 regression - JPY (¥2,980) is live on Nintendo Japan eShop")
        require("with regional prices to be shared closer to launch" not in raw_low, f"{rel}: 12-31 regression - remove stale contradiction with live 9-country eShop table")

        # 1. Brand return & no host domain in header
        header = dom.find_one(lambda n: n.tag == "header")
        brand = header.find_one(lambda n: n.tag == "a" and "wb-brand" in n.classes()) if header else None
        require(bool(brand and brand.get("href") == "/witchbrook/"), f"{rel}: header brand must point to /witchbrook/")
        require("heartopia" not in brand.text().lower(), f"{rel}: host domain in header brand")

        # 2. Theme isolation
        css_hrefs = [
            (n.get("href") or "").split("?")[0]
            for n in dom.find_all(lambda n: n.tag == "link" and n.get("rel") == "stylesheet")
        ]
        require("/assets/witchbrook/theme.css" in css_hrefs, f"{rel}: missing Witchbrook theme.css")
        for href in css_hrefs:
            if href.startswith("/assets/"):
                parts = href.split("/")
                if len(parts) >= 4 and parts[2] not in ("witchbrook", "css", "js"):
                    fail(f"{rel}: foreign game CSS {href}")

        # 3. Canonical, H1, sitemap uniqueness & lastmod sync
        route = f"/witchbrook/{slug}/" if slug else "/witchbrook/"
        full_url = SITE + route
        canonical = dom.find_one(lambda n: n.tag == "link" and n.get("rel") == "canonical")
        require(bool(canonical and canonical.get("href") == full_url), f"{rel}: bad canonical")
        require(full_url in sm_entries and len(sm_entries[full_url]) == 1, f"{rel}: sitemap must contain {full_url} exactly once")
        require(
            bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", sm_entries[full_url][0])) and sm_entries[full_url][0] >= page["updated"],
            f"{rel}: sitemap lastmod {sm_entries[full_url][0]} < {page['updated']}",
        )
        h1s = dom.find_all(lambda n: n.tag == "h1")
        require(len(h1s) == 1 and "witchbrook" in h1s[0].text().lower(), f"{rel}: bad H1")

        # 4. Exact script allowlist & ad boundaries
        all_scripts = dom.find_all(lambda n: n.tag == "script")
        exec_scripts = [s for s in all_scripts if (s.get("type") or "").lower() != "application/ld+json"]
        body = dom.find_one(lambda n: n.tag == "body")
        require(body is not None, f"{rel}: missing body")
        if page.get("plain"):
            require("ads-2368.js" not in raw and "createAd(" not in raw, f"{rel}: trust page must not load ads")
            require("heartopia_in_content" not in raw, f"{rel}: trust page must not have ad slots")
            require(len(exec_scripts) == 3, f"{rel}: trust page must have exactly 3 analytics scripts, got {len(exec_scripts)}")
            require(dom.find_one(lambda n: "wb-breadcrumb" in n.classes()) is None, f"{rel}: plain trust page must not render breadcrumbs")
        else:
            require("ads-2368.js" in raw and "createAd('heartopia_anchor'" in raw, f"{rel}: missing NitroPay integration")
            require(len(re.findall(r"window\['nitroAds'\]\.createAd\(", raw)) == 6, f"{rel}: expected 6 createAd calls")
            for slot in ("heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"):
                require(f'id="{slot}"' in raw, f"{rel}: missing ad slot {slot}")
            require(bool(body.get("data-format")), f"{rel}: missing data-format")
            require(body.get("data-lifecycle") == "pre-release", f"{rel}: missing pre-release data-lifecycle")

        # 5. JSON-LD FAQ parity & BreadcrumbList check
        faq_sec = dom.find_one(lambda n: n.get("id") == "faq")
        faq_details = faq_sec.find_all(lambda n: n.tag == "details") if faq_sec else []
        ld_scripts = [
            json.loads(s.text(strip=False))
            for s in all_scripts
            if (s.get("type") or "").lower() == "application/ld+json" and s.text(strip=False).strip()
        ]
        faq_schemas = [s for s in ld_scripts if s.get("@type") == "FAQPage"]
        if faq_details:
            require(len(faq_schemas) == 1, f"{rel}: visible FAQ missing FAQPage schema")
            s_pairs = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq_schemas[0]["mainEntity"]]
            v_pairs = []
            for d in faq_details:
                sm = d.find_one(lambda n: n.tag == "summary")
                p_el = d.find_one(lambda n: n.tag == "p")
                require(sm is not None and p_el is not None, f"{rel}: malformed FAQ details")
                v_pairs.append((sm.text(), p_el.text()))
            require(s_pairs == v_pairs, f"{rel}: FAQ schema Q/A mismatch with visible DOM")

        bc_schemas = [s for s in ld_scripts if s.get("@type") == "BreadcrumbList"]
        if slug and not page.get("plain"):
            require(len(bc_schemas) == 1 and dom.find_one(lambda n: "wb-breadcrumb" in n.classes()) is not None, f"{rel}: inner guide missing BreadcrumbList")
            items = bc_schemas[0]["itemListElement"]
            require(items[0]["item"] == f"{SITE}/witchbrook/" and items[-1]["item"] == full_url, f"{rel}: bad BreadcrumbList URLs")

        # 6. Footer & privacy anchor
        footer = dom.find_one(lambda n: n.tag == "footer" and "site-footer" in n.classes())
        require(footer is not None, f"{rel}: missing site-footer")
        f_hrefs = [a.get("href") for a in footer.find_all(lambda n: n.tag == "a")]
        for req_href in ("/witchbrook/about/", "/witchbrook/contact/", "/privacy/#witchbrook", "/#more-games"):
            require(req_href in f_hrefs, f"{rel}: footer missing {req_href}")

        # 7. Images exist locally, non-empty unique descriptive alts
        main_el = dom.find_one(lambda n: n.tag == "main")
        require(main_el is not None, f"{rel}: missing main")
        alts = []
        for img in main_el.find_all(lambda n: n.tag == "img"):
            src = img.get("src") or ""
            require(src.startswith("/assets/witchbrook/"), f"{rel}: unexpected img src {src}")
            require((ROOT / src.lstrip("/")).exists(), f"{rel}: missing image file {src}")
            alt = (img.get("alt") or "").strip()
            require(bool(alt) and bool(img.get("width")) and bool(img.get("height")), f"{rel}: img missing alt/width/height")
            alts.append(alt.lower())
        require(len(alts) == len(set(alts)), f"{rel}: duplicate alt text detected")

        # 8. Page-specific fact & format assertions
        if slug == "preorder-editions":
            first_wrap = main_el.find_one(lambda n: "wb-table-wrap" in n.classes())
            store_rows = first_wrap.find_all(lambda n: n.tag == "tr" and n.parent and n.parent.tag == "tbody") if first_wrap else []
            require(len(store_rows) == store_count, f"{rel}: storefront rows {len(store_rows)} != {store_count}")
            for tr in store_rows:
                require(bool(tr.get("data-platform")) and bool(tr.get("data-online")), f"{rel}: storefront row missing data-platform/data-online")
            for img_req in (
                "/assets/witchbrook/store-nintendo-switch2.webp",
                "/assets/witchbrook/store-xbox-gamepass.webp",
                "/assets/witchbrook/store-ps5-wishlist.webp",
                "/assets/witchbrook/store-steam-wishlist.webp",
            ):
                require(img_req in raw, f"{rel}: missing storefront proof image {img_req}")
            require("Xbox Play Anywhere" in raw and "120 Hz" in raw and "1.2 GB" in raw, f"{rel}: missing verified storefront facts")
            require("on the US PlayStation Store only" in raw, f"{rel}: US PS Store release hour must keep single-store qualifier")
            require("PC Game Pass" in raw and "Xbox Game Pass Ultimate" in raw, f"{rel}: missing exact Game Pass tier distinction")
            require("Portugal" in raw and "/assets/witchbrook/preorder-checker.js?v=" in raw, f"{rel}: missing Portugal check or preorder-checker.js")
            checker_sec = dom.find_one(lambda n: n.get("id") == "buying-checker")
            require(checker_sec is not None, f"{rel}: missing #buying-checker interactive section")
            plat_sel = checker_sec.find_one(lambda n: n.get("id") == "wb-buy-platform")
            reg_sel = checker_sec.find_one(lambda n: n.get("id") == "wb-buy-region")
            plat_opts = plat_sel.find_all(lambda n: n.tag == "option") if plat_sel else []
            reg_opts = reg_sel.find_all(lambda n: n.tag == "option") if reg_sel else []
            require(len(plat_opts) == store_count, f"{rel}: checker platform options {len(plat_opts)} != {store_count}")
            require(len(reg_opts) == regional_price_count + pending_region_count, f"{rel}: checker region options {len(reg_opts)} != {regional_price_count + pending_region_count}")
            reg_sec = dom.find_one(lambda n: n.get("id") == "regional-pricing")
            reg_rows = reg_sec.find_all(lambda n: n.tag == "tr" and n.parent and n.parent.tag == "tbody") if reg_sec else []
            require(len(reg_rows) == regional_price_count, f"{rel}: regional eShop price rows {len(reg_rows)} != {regional_price_count}")
            for marker in ("$29.99", "MX$422.00", "2,980", "R$ 83,99"):
                require(marker in raw, f"{rel}: missing verified regional eShop price {marker}")
        elif slug == "gameplay-classes":
            mc_sec = dom.find_one(lambda n: n.get("id") == "magic-curriculum")
            subj_rows = mc_sec.find_all(lambda n: n.tag == "tr" and n.parent and n.parent.tag == "tbody") if mc_sec else []
            require(len(subj_rows) == subject_count, f"{rel}: magic subject rows {len(subj_rows)} != {subject_count}")
            for img_req in (
                "/assets/witchbrook/alchemy-class.webp",
                "/assets/witchbrook/ritual-circle.webp",
                "/assets/witchbrook/cottage-garden.webp",
                "/assets/witchbrook/cottage-interior.webp",
            ):
                require(img_req in raw, f"{rel}: missing gameplay screenshot {img_req}")
            require("40–50 hours" in raw and "11 clothing layers" in raw and "Demon Hunting" in raw, f"{rel}: missing core verified gameplay facts")
            require("Harbour Home" in raw and "Fable" in raw and "Thorn Woods" in raw, f"{rel}: missing cottage/familiar/Thorn Woods details")
        elif slug == "dev-updates":
            tbody = dom.find_one(lambda n: n.get("id") == "wb-upd-tbody")
            upd_rows = tbody.find_all(lambda n: n.tag == "tr") if tbody else []
            require(len(upd_rows) == updates_count, f"{rel}: dev update rows {len(upd_rows)} != {updates_count}")
            row_blogs = sum(1 for tr in upd_rows if tr.get("data-channel") == "Official Dev Blog")
            row_steam = sum(1 for tr in upd_rows if tr.get("data-channel") == "Steam Announcement")
            require(row_blogs == 11 and row_steam == 1, f"{rel}: DOM channel split {row_blogs}/{row_steam} != 11/1")
            for tr in upd_rows:
                require(bool(tr.get("data-date")) and tr.get("data-category") in ("milestone", "systems", "world"), f"{rel}: invalid dev update row data attributes")
            ora_sec = dom.find_one(lambda n: n.get("id") == "witchbrook-oracle")
            oracle_rows = ora_sec.find_all(lambda n: n.tag == "tr" and n.parent and n.parent.tag == "tbody") if ora_sec else []
            require(len(oracle_rows) == oracle_count, f"{rel}: oracle rows {len(oracle_rows)} != {oracle_count}")
            require("/assets/witchbrook/gone-gold-celebration.webp" in raw, f"{rel}: missing Gone Gold image")
            require("/assets/witchbrook/telekinesis-coop-decor.webp" in raw, f"{rel}: missing telekinesis image")
            require(f"{lang_count} Confirmed Launch Languages" in raw, f"{rel}: language count mismatch")
            require("/assets/witchbrook/updates-filter.js?v=" in raw, f"{rel}: missing updates-filter.js")
        elif slug == "characters-romance":
            tbody = dom.find_one(lambda n: n.get("id") == "wb-char-tbody")
            rows = tbody.find_all(lambda n: n.tag == "tr") if tbody else []
            require(len(rows) == len(covenmates), f"{rel}: table rows {len(rows)} != {len(covenmates)}")
            avatars = tbody.find_all(lambda n: n.tag == "img" and "wb-char-avatar" in n.classes()) if tbody else []
            require(len(avatars) == len(covenmates), f"{rel}: every covenmate row must have a portrait icon")
            require("Ann Cotton" in raw, f"{rel}: missing 10th revealed covenmate Ann Cotton")
            require("Going Steady" in raw and "locked off" in raw, f"{rel}: missing Dec 16 Going Steady co-op exclusivity rule")
            require(f"Revealed ({revealed_count})" in raw, f"{rel}: filter revealed count mismatch")
            npc_sec = dom.find_one(lambda n: n.get("id") == "npc-faculty-customization")
            npc_rows = npc_sec.find_all(lambda n: n.tag == "tr" and n.parent and n.parent.tag == "tbody") if npc_sec else []
            require(len(npc_rows) == npc_count, f"{rel}: non-romance NPC rows {len(npc_rows)} != {npc_count}")
            require("marriage" in raw_low and "/witchbrook/gameplay-classes/#character-creation" in raw, f"{rel}: missing marriage boundary or customization link")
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
            require('id="cross-save"' in raw and "Xbox Play Anywhere" in raw and "/witchbrook/preorder-editions/" in raw, f"{rel}: missing #cross-save / Play Anywhere / preorder link")
        elif slug == "mossport-map":
            require("/assets/witchbrook/mossport-map-overview.webp" in raw, f"{rel}: missing official Mossport map image")
            dist_sec = dom.find_one(lambda n: n.get("id") == "districts")
            rows = dist_sec.find_all(lambda n: n.tag == "tr" and n.parent and n.parent.tag == "tbody") if dist_sec else []
            require(len(rows) == area_count, f"{rel}: district rows {len(rows)} != {area_count}")
            require("all 11 confirmed" not in raw_low and "all 9 confirmed districts" not in raw_low, f"{rel}: ambiguous district count wording")
        elif slug == "games-like-witchbrook":
            tbody = dom.find_one(lambda n: n.get("id") == "wb-sim-tbody")
            sim_rows = tbody.find_all(lambda n: n.tag == "tr") if tbody else []
            require(len(sim_rows) == similar_total, f"{rel}: similar game rows {len(sim_rows)} != {similar_total}")
            row_up = sum(1 for tr in sim_rows if tr.get("data-status") == "upcoming")
            row_pl = sum(1 for tr in sim_rows if tr.get("data-status") == "playable")
            row_coop = sum(1 for tr in sim_rows if tr.get("data-coop") == "yes")
            row_sw = sum(1 for tr in sim_rows if tr.get("data-switch") == "yes")
            row_demo = sum(1 for tr in sim_rows if tr.get("data-demo") == "yes")
            require(row_up == similar_upcoming and row_pl == similar_playable, f"{rel}: status counts {row_up}/{row_pl} != {similar_upcoming}/{similar_playable}")
            require(row_coop == similar_coop and row_sw == similar_switch and row_demo == similar_demo, f"{rel}: feature counts mismatch")
            thumbs = tbody.find_all(lambda n: n.tag == "img" and "wb-game-thumb" in n.classes()) if tbody else []
            require(len(thumbs) == similar_total, f"{rel}: every similar game row must have a thumbnail")
            require("/assets/witchbrook/similar-filter.js?v=" in raw, f"{rel}: missing similar-filter.js")
            meta_desc_el = dom.find_one(lambda n: n.tag == "meta" and n.get("name") == "description")
            meta_desc = meta_desc_el.get("content", "") if meta_desc_el else ""
            require(str(similar_total) in meta_desc, f"{rel}: meta description missing dynamic total {similar_total}")
            ans_el = dom.find_one(lambda n: "wb-answer-box" in n.classes())
            ans_text = ans_el.text() if ans_el else ""
            require(f"{similar_upcoming} upcoming games" in ans_text, f"{rel}: answer box missing dynamic upcoming count")
            chip_el = dom.find_one(lambda n: "wb-chip-bar" in n.classes())
            chip_text = chip_el.text() if chip_el else ""
            for label in (
                f"All ({similar_total})",
                f"Upcoming 2027+ ({similar_upcoming})",
                f"Playable Now ({similar_playable})",
                f"Online Co-Op ({similar_coop})",
                f"Nintendo Switch / 2 ({similar_switch})",
                f"Free Demo ({similar_demo})",
            ):
                require(label in chip_text, f"{rel}: missing chip label {label}")
            faq_text = faq_sec.text() if faq_sec else ""
            require(f"{similar_upcoming} unreleased titles" in faq_text and f"{similar_coop} support multiplayer" in faq_text, f"{rel}: FAQ missing dynamic counts")
        elif slug == "":
            require("all 11 confirmed" not in raw_low, f"{rel}: hub still contains conflicting 11-area claim")
            require(f"{revealed_count} of {len(covenmates)}" in raw, f"{rel}: hub revealed count mismatch")
            for req_entry in (
                "/witchbrook/preorder-editions/",
                "/witchbrook/gameplay-classes/",
                "/witchbrook/dev-updates/",
                "/witchbrook/games-like-witchbrook/",
            ):
                require(req_entry in raw, f"{rel}: hub missing {req_entry} entry")
            hub_entries_el = dom.find_one(lambda n: "data-hub-entries" in n.attrs)
            entry_hrefs = [a.get("href", "") for a in hub_entries_el.find_all(lambda n: n.tag == "a")] if hub_entries_el else []
            require(len(entry_hrefs) == 7 and all("#" not in h for h in entry_hrefs), f"{rel}: hub entries must all link to live guide URLs, got {entry_hrefs}")

    # 9. Root More games directory wiring + /games/ full-directory card (entire card internal only)
    root_dom = parse_dom((ROOT / "index.html").read_text(encoding="utf-8"))
    more = root_dom.find_one(lambda n: n.get("id") == "more-games")
    require(more is not None, "Root index.html missing #more-games")
    require(any(a.get("href") == "/games/" for a in more.find_all(lambda n: n.tag == "a")), "Root #more-games missing /games/ link")
    games_dom = parse_dom((ROOT / "games/index.html").read_text(encoding="utf-8"))
    wb_cards = [a for a in games_dom.find_all(lambda n: n.tag == "a") if a.get("href") == "/witchbrook/"]
    require(len(wb_cards) == 1, "/games/index.html must have exactly one /witchbrook/ card")
    require(not wb_cards[0].get("target"), "/games/index.html card must not open in new tab")

    # 10. Privacy section anchor
    privacy_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="witchbrook"' in privacy_html, 'privacy/index.html missing id="witchbrook" section')

    print(
        f"PASS Witchbrook strict check (stdlib-only, {len(DATA['pages'])} pages, {store_count} storefronts, "
        f"{subject_count} magic subjects, {similar_total} similar games, {updates_count} official updates "
        f"[{official_blog_count} dev blogs + {steam_only_count} Steam First Look], {oracle_count} Oracle issues, "
        f"{revealed_count}/{len(covenmates)} covenmates + portraits, {area_count} area groups, "
        "FAQ Q/A parity, B01-B03 guards, ad & script allowlist)"
    )


if __name__ == "__main__":
    main()
