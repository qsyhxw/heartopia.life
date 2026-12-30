"""Strict stdlib-only validator for Cozy Game Restoration section (zero third-party deps)."""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
SECTION = "cozy-game-restoration"
DATA_PATH = ROOT / "data/cozy-game-restoration-pages.json"


def fail(msg: str) -> None:
    raise RuntimeError(f"Cozy Game Restoration check FAILED: {msg}")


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
            parts.append(ch if isinstance(ch, str) else ch.text(strip=False))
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


EMOJI_RE = re.compile(
    "[\U0001F300-\U0001F6FF\U0001F700-\U0001F77F\U0001F900-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]"
)


def check_live_pages() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    pages = data["pages"]
    tools_count = len(data["tools"])
    rarity_count = len(data["rarities"])
    shelf_stat_count = len(data["shelf_stats"])
    console_count = len(data["consoles"])
    ach_count = len(data["achievements"])
    lang_count = len(data["languages"])
    mods_count = len(data["mods"])

    require(tools_count == 9, f"expected 9 tools, got {tools_count}")
    require(rarity_count == 5, f"expected 5 rarity tiers, got {rarity_count}")
    require(shelf_stat_count == 11, f"expected 11 shelf stats, got {shelf_stat_count}")
    require(console_count == 6, f"expected 6 consoles, got {console_count}")
    require(ach_count == 20, f"expected 20 achievements, got {ach_count}")
    require(lang_count == 22, f"expected 22 languages, got {lang_count}")
    require(mods_count >= 5, f"expected >= 5 verified mods, got {mods_count}")

    # Sitemap exact check
    sm_root = ET.fromstring((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sm_entries: dict[str, list[str]] = {}
    for url_el in sm_root.findall("s:url", ns):
        loc = (url_el.findtext("s:loc", "", ns) or "").strip()
        lastmod = (url_el.findtext("s:lastmod", "", ns) or "").strip()
        sm_entries.setdefault(loc, []).append(lastmod)

    expected_urls = {
        SITE + (f"/{SECTION}/{p['slug']}/" if p["slug"] else f"/{SECTION}/")
        for p in pages
    }
    actual_urls = {loc for loc in sm_entries if loc.startswith(f"{SITE}/{SECTION}/")}
    require(
        actual_urls == expected_urls,
        f"sitemap /{SECTION}/ mismatch: expected {sorted(expected_urls)}, got {sorted(actual_urls)}",
    )

    # Root More games directory wiring + /games/ full-directory card & Privacy anchor checks
    root_index = (ROOT / "index.html").read_text(encoding="utf-8")
    require('id="more-games"' in root_index and 'href="/games/"' in root_index, "root index.html missing #more-games or /games/ link")
    games_index = (ROOT / "games/index.html").read_text(encoding="utf-8")
    require(f'href="/{SECTION}/"' in games_index, "games/index.html missing section card link")
    priv_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require(f'id="{SECTION}"' in priv_html, "privacy/index.html missing section anchor")

    # Per-page checks
    for page in pages:
        slug = page["slug"]
        rel = f"{SECTION}/{slug}/index.html" if slug else f"{SECTION}/index.html"
        fpath = ROOT / rel
        require(fpath.exists(), f"missing {rel}")
        raw_bytes = fpath.read_bytes()
        require(b"\r\n" not in raw_bytes, f"{rel}: CRLF detected, expected pure LF")
        raw = raw_bytes.decode("utf-8")
        require(not EMOJI_RE.search(raw), f"{rel}: decorative emoji found in HTML")
        dom = parse_dom(raw)

        # Title & description lengths (04 Advisory -> keep strict for new section)
        title_el = dom.find_one(lambda n: n.tag == "title")
        desc_el = dom.find_one(lambda n: n.tag == "meta" and n.get("name") == "description")
        require(title_el is not None and len(title_el.text()) <= 60, f"{rel}: title > 60 chars ({len(title_el.text()) if title_el else 0})")
        require(desc_el is not None and 120 <= len(desc_el.get("content", "")) <= 155, f"{rel}: meta description length out of 120-155 ({len(desc_el.get('content','')) if desc_el else 0})")

        # Brand return & no host domain in header
        header = dom.find_one(lambda n: n.tag == "header")
        brand = header.find_one(lambda n: n.tag == "a" and "cgr-brand" in n.classes()) if header else None
        require(bool(brand and brand.get("href") == f"/{SECTION}/"), f"{rel}: header brand must point to /{SECTION}/")
        require("heartopia" not in brand.text().lower(), f"{rel}: host domain leaked into header brand")

        # Theme isolation
        css_hrefs = [
            (n.get("href") or "").split("?")[0]
            for n in dom.find_all(lambda n: n.tag == "link" and n.get("rel") == "stylesheet")
        ]
        require(f"/assets/{SECTION}/theme.css" in css_hrefs, f"{rel}: missing section theme.css")
        for href in css_hrefs:
            if href.startswith("/assets/"):
                parts = href.split("/")
                if len(parts) >= 4 and parts[2] not in (SECTION, "css", "js", "fonts"):
                    fail(f"{rel}: foreign game CSS {href}")

        # Canonical, H1, sitemap sync
        route = f"/{SECTION}/{slug}/" if slug else f"/{SECTION}/"
        full_url = SITE + route
        canonical = dom.find_one(lambda n: n.tag == "link" and n.get("rel") == "canonical")
        require(bool(canonical and canonical.get("href") == full_url), f"{rel}: bad canonical")
        sm_lms = sm_entries.get(full_url, [])
        require(
            len(sm_lms) == 1 and sm_lms[0] >= page["updated"],
            f"{rel}: sitemap lastmod mismatch (got {sm_lms}, expected >= {page['updated']})",
        )
        h1s = dom.find_all(lambda n: n.tag == "h1")
        require(len(h1s) == 1 and "cozy game restoration" in h1s[0].text().lower(), f"{rel}: bad H1")

        # Script allowlist & ad boundaries
        all_scripts = dom.find_all(lambda n: n.tag == "script")
        exec_scripts = [s for s in all_scripts if (s.get("type") or "").lower() != "application/ld+json"]
        if page.get("plain"):
            require("ads-2368.js" not in raw and "createAd(" not in raw, f"{rel}: trust page must not load ads")
            require("heartopia_in_content" not in raw, f"{rel}: trust page must not have ad slots")
            require(len(exec_scripts) == 3, f"{rel}: trust page must have exactly 3 analytics scripts, got {len(exec_scripts)}")
        else:
            require("ads-2368.js" in raw and "createAd('heartopia_anchor'" in raw, f"{rel}: missing NitroPay integration")
            require(len(re.findall(r"window\['nitroAds'\]\.createAd\(", raw)) == 6, f"{rel}: expected 6 createAd calls")
            for slot in ("heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"):
                require(f'id="{slot}"' in raw, f"{rel}: missing ad slot {slot}")

        # JSON-LD FAQ parity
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
                p_el = d.find_one(lambda n: n.tag == "p" and "cgr-faq-ans" in n.classes())
                require(sm is not None and p_el is not None, f"{rel}: malformed FAQ details")
                v_pairs.append((sm.text(), p_el.text()))
            require(s_pairs == v_pairs, f"{rel}: FAQ schema Q/A mismatch with visible DOM")

        # Footer 5-block + 15-25 link count + required routes
        footer = dom.find_one(lambda n: n.tag == "footer" and "site-footer" in n.classes())
        require(footer is not None, f"{rel}: missing site-footer")
        f_links = footer.find_all(lambda n: n.tag == "a")
        require(15 <= len(f_links) <= 25, f"{rel}: footer link count {len(f_links)} outside 15-25")
        f_hrefs = [a.get("href") for a in f_links]
        for req_href in (f"/{SECTION}/about/", f"/{SECTION}/contact/", f"/privacy/#{SECTION}", "/#more-games"):
            require(req_href in f_hrefs, f"{rel}: footer missing {req_href}")

        # Images exist locally & have width/height
        main_el = dom.find_one(lambda n: n.tag == "main")
        require(main_el is not None, f"{rel}: missing main")
        seen_alts: set[str] = set()
        for img in main_el.find_all(lambda n: n.tag == "img"):
            src = (img.get("src") or "").split("?")[0]
            require(src.startswith(f"/assets/{SECTION}/"), f"{rel}: unexpected image src {src}")
            require((ROOT / src.lstrip("/")).is_file(), f"{rel}: missing image file {src}")
            require(bool(img.get("width") and img.get("height")), f"{rel}: image missing width/height {src}")
            alt = img.get("alt")
            require(alt is not None, f"{rel}: missing alt on {src}")
            if alt:
                require(alt not in seen_alts, f"{rel}: duplicate alt text {alt!r}")
                seen_alts.add(alt)

        # Page-specific scoped assertions (no whole-page includes())
        if slug == "achievements":
            tbody = dom.find_one(lambda n: n.get("id") == "cgr-ach-tbody")
            require(tbody is not None, f"{rel}: missing achievement tbody")
            trs = tbody.find_all(lambda n: n.tag == "tr")
            require(len(trs) == ach_count, f"{rel}: expected {ach_count} achievement rows, got {len(trs)}")
            status_el = dom.find_one(lambda n: n.get("id") == "cgr-ach-count")
            require(status_el is not None and f"Showing {ach_count} of {ach_count}" in status_el.text(), f"{rel}: bad live count status")
            for tr in trs:
                require(bool(tr.get("data-slug") and tr.get("data-category") and tr.get("data-rate")), f"{rel}: row missing filter data-* attrs")
                require(tr.find_one(lambda n: n.tag == "img") is not None, f"{rel}: achievement row missing icon")

        if slug == "mods":
            best_mods = dom.find_one(lambda n: n.get("id") == "best-mods")
            require(best_mods is not None, f"{rel}: missing #best-mods section")
            mod_trs = best_mods.find_all(lambda n: n.tag == "tr")
            require(len(mod_trs) == mods_count + 1, f"{rel}: expected {mods_count} mod rows + header, got {len(mod_trs)}")

        if slug == "":
            entries = dom.find_one(lambda n: n.get("data-hub-entries") == "true")
            require(entries is not None and len(entries.find_all(lambda n: n.tag == "a")) >= 6, f"{rel}: hub must expose >= 6 task entries")
            ans_h1 = dom.find_one(lambda n: n.tag == "h1")
            require(ans_h1 is not None and "guide" in ans_h1.text().lower(), f"{rel}: hub H1 should contain Guide/Wiki")

        # Internal #fragment existence check within same page
        ids = {n.get("id") for n in dom.iter_nodes() if n.get("id")}
        for a in dom.find_all(lambda n: n.tag == "a"):
            href = a.get("href") or ""
            if href.startswith("#") and len(href) > 1:
                require(href[1:] in ids, f"{rel}: broken in-page anchor {href}")

    print(f"PASS Cozy Game Restoration ({len(pages)} pages, {ach_count} achievements, {tools_count} tools, {console_count} consoles, {mods_count} mods, 0 errors)")


def run_self_test() -> None:
    """In-memory mutation test proving derived counts update dynamically (00 §0.2 #5)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_cozy_game_restoration as builder

    mutated = copy.deepcopy(builder.load_data())
    mutated["achievements"].pop()
    mutated["tools"].pop()
    mutated["mods"].pop()
    outputs = builder.build_all(mutated, write_files=False)

    mods_dom = parse_dom(outputs[f"{SECTION}/mods/index.html"])
    best_mods = mods_dom.find_one(lambda n: n.get("id") == "best-mods")
    require(best_mods is not None and len(best_mods.find_all(lambda n: n.tag == "tr")) == len(mutated["mods"]) + 1, "self-test failed: mods table count did not mutate")

    ach_dom = parse_dom(outputs[f"{SECTION}/achievements/index.html"])
    status_el = ach_dom.find_one(lambda n: n.get("id") == "cgr-ach-count")
    require(status_el is not None and "Showing 19 of 19" in status_el.text(), "self-test failed: achievements live count did not mutate to 19")
    ach_tbody = ach_dom.find_one(lambda n: n.get("id") == "cgr-ach-tbody")
    require(ach_tbody is not None and len(ach_tbody.find_all(lambda n: n.tag == "tr")) == 19, "self-test failed: achievements row count did not mutate to 19")

    hub_dom = parse_dom(outputs[f"{SECTION}/index.html"])
    footer = hub_dom.find_one(lambda n: n.tag == "footer" and "site-footer" in n.classes())
    require(footer is not None and "all 8 tools" in footer.text() and "all 19 Steam achievements" in footer.text(), "self-test failed: footer dynamic counts did not mutate")

    # Monotonic sitemap <lastmod> guard: newer existing lastmod must never regress to older page['updated']
    sample_sm = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <url>\n'
        f'    <loc>{SITE}/{SECTION}/achievements/</loc>\n'
        '    <lastmod>2026-12-29</lastmod>\n'
        '    <changefreq>weekly</changefreq>\n'
        '    <priority>0.7</priority>\n'
        '  </url>\n'
        '  <url>\n'
        f'    <loc>{SITE}/{SECTION}/tools-cleaning/</loc>\n'
        '    <lastmod>2026-12-20</lastmod>\n'
        '    <changefreq>weekly</changefreq>\n'
        '    <priority>0.7</priority>\n'
        '  </url>\n'
        '</urlset>\n'
    )
    loaded = builder.load_data()
    tools_updated = next(p["updated"] for p in loaded["pages"] if p["slug"] == "tools-cleaning")
    merged_sm = builder.merge_sitemap_text(sample_sm, loaded)
    require(
        f"<loc>{SITE}/{SECTION}/achievements/</loc>\n    <lastmod>2026-12-29</lastmod>" in merged_sm,
        "self-test failed: merge_sitemap_text regressed newer existing lastmod",
    )
    require(
        f"<loc>{SITE}/{SECTION}/tools-cleaning/</loc>\n    <lastmod>{tools_updated}</lastmod>" in merged_sm,
        "self-test failed: merge_sitemap_text did not advance older lastmod to page updated date",
    )
    print("PASS self-test: dynamic single-source-of-truth & monotonic sitemap lastmod assertions succeeded")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    check_live_pages()
    if args.self_test:
        run_self_test()


if __name__ == "__main__":
    main()
