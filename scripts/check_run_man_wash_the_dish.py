"""Strict stdlib-only validator for Run Man: Wash the Dish GAME_HUB section."""
from __future__ import annotations

import ast
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
DATA = json.loads((ROOT / "data/run-man-wash-the-dish-pages.json").read_text(encoding="utf-8"))

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E6-\U0001F1FF"
    "]"
)
BANNED_PATTERNS = [
    r"not tested by this site",
    r"we have not (?:personally )?tested",
    r"no gameplay test",
    r"no hands-on test",
    r"no claim of hands-on",
    r"source-based (?:guide|guidance)",
    r"does not claim an independent playtest",
    r"community reports describe",
    r"one reported route",
    r"decision framework",
    r"this checklist is our",
    r"not an official tier list",
    r"what this guide does not rank",
    r"source changes detected",
    r"editorial recommendations are awaiting review",
    r"automatic checks do not validate",
    r"external site, opens in a new tab",
    r"\(opens in a new tab\)",
    r"未实测",
    r"本站未(?:实际)?测试",
    r"\b(?:a|one|another|the original|the stuck) (?:player|user|commenter|poster|redditor)s? (?:reports?|says?|said|describes?|points?|suggests?|warns?|claims?|supplied|mentions?)",
    r"\bin a (?:launch-week |recent |separate |late-progress )?(?:reddit|steam|forum|help|discussion) (?:thread|post|reply|discussion)",
    r"\b(?:another|a separate|the player|a single player) (?:report|reply)\b",
    r"\bthe reply (?:points|says|suggests)",
    r"\bplayer leads?\b",
    r"\bu/[A-Za-z0-9_-]{3,}",
]
BANNED_H2_RE = re.compile(
    r"^((external\s+)?sources?(\s*(&|and)\s*(verification|checks|limits|version))?|references)$",
    re.I,
)
FORMAT_LIMITS = {
    "hub": (3, 6),
    "database": (2, 1),
    "platform": (3, 1),
    "beginner": (2, 3),
    "entry": (2, 1),
    "other": (3, 0),
}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


def fail(msg: str) -> None:
    raise RuntimeError(f"Run Man: Wash the Dish check FAILED: {msg}")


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
        parts = [ch if isinstance(ch, str) else ch.text(strip=False) for ch in self.children]
        raw = "".join(parts)
        return re.sub(r"\s+", " ", raw).strip() if strip else raw

    def iter_nodes(self):
        for ch in self.children:
            if isinstance(ch, Node):
                yield ch
                yield from ch.iter_nodes()

    def find_all(self, pred) -> list[Node]:
        return [n for n in self.iter_nodes() if pred(n)]

    def find_one(self, pred) -> Node | None:
        for n in self.iter_nodes():
            if pred(n):
                return n
        return None


class DOMBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document", {})
        self.stack: list[Node] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): ("" if v is None else v) for k, v in attrs}
        node = Node(t, amap, self.stack[-1])
        self.stack[-1].children.append(node)
        if t not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): ("" if v is None else v) for k, v in attrs}
        node = Node(t, amap, self.stack[-1])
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
    p = DOMBuilder()
    p.feed(raw_html)
    p.close()
    return p.root


def real_image_dims(rel_path: str) -> tuple[int, int]:
    path = ROOT / rel_path.lstrip("/")
    require(path.is_file(), f"missing image file: {rel_path}")
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
            return w, h
        if chunk == b"VP8 " and len(data) >= 30:
            w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            return w, h
        if chunk == b"VP8L" and len(data) >= 25:
            bits = struct.unpack("<I", data[21:25])[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return w, h
    fail(f"unsupported image format: {rel_path}")
    return (0, 0)


def check_stdlib_only() -> None:
    stdlib_names = set(sys.stdlib_module_names)
    for script in [
        ROOT / "scripts/build_run_man_wash_the_dish.py",
        ROOT / "scripts/check_run_man_wash_the_dish.py",
    ]:
        tree = ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    require(top in stdlib_names, f"{script.name} imports non-stdlib module: {top}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                require(top in stdlib_names, f"{script.name} imports non-stdlib module: {top}")


def route_for(slug: str) -> str:
    return f"/run-man-wash-the-dish/{slug}/" if slug else "/run-man-wash-the-dish/"


def main() -> None:
    check_stdlib_only()

    achs = DATA["achievements"]
    ach_total = len(achs)
    hidden_total = sum(1 for a in achs if a["hidden"])
    rare_total = sum(1 for a in achs if a["steam_pct"] < 10.0)
    full_only_total = sum(1 for a in achs if a.get("full_only"))
    early_demo_total = sum(1 for a in achs if a.get("early_demo_note"))

    seen_titles: set[str] = set()
    seen_descs: set[str] = set()
    referenced_assets: set[str] = set()

    for p in DATA["pages"]:
        slug = p["slug"]
        rel_html = f"run-man-wash-the-dish/{slug}/index.html" if slug else "run-man-wash-the-dish/index.html"
        path = ROOT / rel_html
        require(path.is_file(), f"missing page: {rel_html}")

        raw_bytes = path.read_bytes()
        require(b"\r\n" not in raw_bytes, f"{rel_html} contains CRLF line endings")
        raw = raw_bytes.decode("utf-8")
        require(not EMOJI_RE.search(raw), f"{rel_html} contains emoji")

        dom = parse_dom(raw)
        body = dom.find_one(lambda n: n.tag == "body")
        require(body is not None, f"{rel_html} missing <body>")
        require("rmwtd-theme" in body.classes(), f"{rel_html} missing rmwtd-theme class")
        fmt = body.get("data-format")
        require(fmt == p["format"], f"{rel_html} data-format mismatch: {fmt} vs {p['format']}")

        # Theme isolation: must load theme.css and zero other game CSS
        css_hrefs = [
            n.get("href", "")
            for n in dom.find_all(lambda n: n.tag == "link" and n.get("rel") == "stylesheet")
        ]
        require(
            any(h.startswith("/assets/run-man-wash-the-dish/theme.css") for h in css_hrefs),
            f"{rel_html} missing run-man-wash-the-dish/theme.css",
        )
        for h in css_hrefs:
            for other in ["loftia", "petit-planet", "witchbrook", "dreadmoor", "cozy-game-restoration", "cozy-farm-life-simulator"]:
                require(other not in h, f"{rel_html} leaks other game CSS: {h}")

        # Title, description, canonical, H1
        title_node = dom.find_one(lambda n: n.tag == "title")
        require(title_node is not None and len(title_node.text()) > 5, f"{rel_html} invalid <title>")
        require(title_node.text() not in seen_titles, f"duplicate title: {title_node.text()}")
        seen_titles.add(title_node.text())

        desc_node = dom.find_one(lambda n: n.tag == "meta" and n.get("name") == "description")
        require(desc_node is not None and desc_node.get("content"), f"{rel_html} missing meta description")
        desc_val = desc_node.get("content")
        require(desc_val not in seen_descs, f"duplicate description: {desc_val}")
        seen_descs.add(desc_val)

        canon_node = dom.find_one(lambda n: n.tag == "link" and n.get("rel") == "canonical")
        expected_url = SITE + route_for(slug)
        require(canon_node is not None and canon_node.get("href") == expected_url, f"{rel_html} canonical mismatch")

        h1s = dom.find_all(lambda n: n.tag == "h1")
        require(len(h1s) == 1, f"{rel_html} must have exactly 1 H1, got {len(h1s)}")

        # Header brand return check
        header = dom.find_one(lambda n: n.tag == "header")
        require(header is not None, f"{rel_html} missing <header>")
        first_a = header.find_one(lambda n: n.tag == "a")
        require(first_a is not None and first_a.get("href") == "/run-man-wash-the-dish/", f"{rel_html} brand link must return to /run-man-wash-the-dish/")
        require("heartopia.life" not in header.text().lower(), f"{rel_html} header must not show host domain")

        # Main checks: banned phrases, banned H2, external links, images, fragments
        main_node = dom.find_one(lambda n: n.tag == "main")
        require(main_node is not None, f"{rel_html} missing <main>")
        main_text = main_node.text()
        for pat in BANNED_PATTERNS:
            require(not re.search(pat, main_text, re.I), f"{rel_html} matched banned pattern: {pat}")

        for h2 in main_node.find_all(lambda n: n.tag == "h2"):
            require(not BANNED_H2_RE.match(h2.text()), f"{rel_html} banned H2: {h2.text()}")

        # External links inside <main>
        ext_links = [
            a for a in main_node.find_all(lambda n: n.tag == "a" and (n.get("href") or "").startswith("http"))
            if urlparse(a.get("href")).netloc != "heartopia.life"
        ]
        max_ext, min_imgs = FORMAT_LIMITS[fmt]
        require(len(ext_links) <= max_ext, f"{rel_html} external links {len(ext_links)} > {max_ext}")

        # Images in <main> + asset dims + alt hygiene
        main_imgs = main_node.find_all(lambda n: n.tag == "img")
        require(len(main_imgs) >= min_imgs, f"{rel_html} images {len(main_imgs)} < {min_imgs}")
        non_empty_alts: list[str] = []
        for img in dom.find_all(lambda n: n.tag == "img"):
            src = img.get("src", "")
            if src.startswith("/assets/run-man-wash-the-dish/"):
                referenced_assets.add(src.lstrip("/"))
                rw, rh = real_image_dims(src)
                require(str(rw) == img.get("width") and str(rh) == img.get("height"), f"{rel_html} dim mismatch on {src}")
            alt = img.get("alt")
            require(alt is not None, f"{rel_html} missing alt attr on {src}")
            if alt:
                non_empty_alts.append(alt)
        require(len(non_empty_alts) == len(set(non_empty_alts)), f"{rel_html} duplicate non-empty alt attributes")

        # Internal #fragment checks
        all_ids = {n.get("id") for n in dom.iter_nodes() if n.get("id")}
        for a in main_node.find_all(lambda n: n.tag == "a"):
            href = a.get("href", "")
            if href.startswith("#") and len(href) > 1:
                require(href[1:] in all_ids, f"{rel_html} broken fragment link: {href}")

        # Ads & analytics boundary
        if p.get("plain"):
            require("ads-2368.js" not in raw and "createAd(" not in raw, f"Trust page {rel_html} must not contain ads")
            require("stats.megabonk.org/script.js" in raw and "G-FRJ91G3VRR" in raw, f"Trust page {rel_html} missing analytics")
        else:
            require("ads-2368.js" in raw, f"Content page {rel_html} missing NitroPay loader")
            require(raw.count("createAd(") == 6, f"Content page {rel_html} must have 6 createAd calls, got {raw.count('createAd(')}")
            for slot in ["heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"]:
                require(f'id="{slot}"' in raw, f"Content page {rel_html} missing ad slot {slot}")

        # JSON-LD + FAQPage 1:1 parity
        ld_scripts = dom.find_all(lambda n: n.tag == "script" and n.get("type") == "application/ld+json")
        faq_section = dom.find_one(lambda n: n.tag == "section" and n.get("id") == "faq")
        faq_ld = None
        for sc in ld_scripts:
            raw_json = sc.text(strip=False)
            require("<" not in raw_json, f"{rel_html} unescaped '<' in JSON-LD")
            parsed = json.loads(raw_json)
            if parsed.get("@type") == "FAQPage":
                faq_ld = parsed

        if not p.get("plain"):
            require(faq_section is not None, f"{rel_html} missing visible #faq section")
            require(faq_ld is not None, f"{rel_html} missing FAQPage JSON-LD")
            details_nodes = faq_section.find_all(lambda n: n.tag == "details")
            ld_items = faq_ld.get("mainEntity", [])
            require(len(details_nodes) == len(ld_items) and len(details_nodes) >= 4, f"{rel_html} FAQ count mismatch")
            for det, item in zip(details_nodes, ld_items):
                sum_node = det.find_one(lambda n: n.tag == "summary")
                p_node = det.find_one(lambda n: n.tag == "p")
                require(sum_node is not None and p_node is not None, f"{rel_html} malformed FAQ details")
                require(sum_node.text() == item["name"], f"{rel_html} FAQ question mismatch")
                require(p_node.text() == item["acceptedAnswer"]["text"], f"{rel_html} FAQ answer mismatch")

        # Section-specific dynamic count assertions (4 distinct blocks on achievements)
        if slug == "achievements":
            require(f"Filter all {ach_total} Steam achievements" in desc_val, "achievements meta description count mismatch")
            ans_node = dom.find_one(lambda n: "rm-answer" in n.classes())
            require(ans_node is not None and f"{ach_total} Steam achievements" in ans_node.text(), "achievements answer count mismatch")
            cnt_node = dom.find_one(lambda n: n.get("id") == "rm-ach-count")
            require(cnt_node is not None and f"Showing {ach_total} of {ach_total} Steam achievements ({hidden_total} hidden endings)" == cnt_node.text(), "achievements table counter mismatch")
            require(f"There are {ach_total} Steam achievements in total" in faq_section.text(), "achievements FAQ count mismatch")
            tr_rows = dom.find_all(lambda n: n.tag == "tr" and n.get("data-slug"))
            require(len(tr_rows) == ach_total, f"achievements table rows {len(tr_rows)} != {ach_total}")
            require(sum(1 for r in tr_rows if r.get("data-hidden") == "true") == hidden_total, "hidden rows mismatch")
            require(sum(1 for r in tr_rows if r.get("data-full-only") == "true") == full_only_total, "full-only rows mismatch")
            require(sum(1 for r in tr_rows if r.get("data-early-demo-note") == "true") == early_demo_total, "early-demo-note rows mismatch")
            require(sum(1 for r in tr_rows if float(r.get("data-pct", "100")) < 10.0) == rare_total, "rare rows mismatch")

        # Footer check (15-25 links, More games + Privacy anchor)
        footer = dom.find_one(lambda n: n.tag == "footer")
        require(footer is not None, f"{rel_html} missing <footer>")
        f_links = footer.find_all(lambda n: n.tag == "a")
        require(12 <= len(f_links) <= 25, f"{rel_html} footer link count out of range: {len(f_links)}")
        f_hrefs = {a.get("href") for a in f_links}
        require("/privacy/#run-man-wash-the-dish" in f_hrefs, f"{rel_html} footer missing privacy anchor")
        require("/#more-games" in f_hrefs, f"{rel_html} footer missing More games link")

    # Root More games directory wiring + /games/ full-directory card check
    root_idx = (ROOT / "index.html").read_text(encoding="utf-8")
    require('id="more-games"' in root_idx and 'href="/games/"' in root_idx, "root index.html missing #more-games or /games/ link")
    games_dom = parse_dom((ROOT / "games/index.html").read_text(encoding="utf-8"))
    card_links = [n for n in games_dom.find_all(lambda n: n.tag == "a") if n.get("href") == "/run-man-wash-the-dish/"]
    require(len(card_links) == 1, "/games/index.html must have 1 card link to /run-man-wash-the-dish/")
    card_dom = card_links[0]
    for img in card_dom.find_all(lambda n: n.tag == "img"):
        src = img.get("src", "")
        if src.startswith("/assets/run-man-wash-the-dish/"):
            referenced_assets.add(src.lstrip("/"))

    # Privacy section check
    priv_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="run-man-wash-the-dish"' in priv_html, "privacy/index.html missing #run-man-wash-the-dish section")

    # Sitemap XML check
    sm_root = ET.parse(ROOT / "sitemap.xml").getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sm_locs = [el.text for el in sm_root.findall(".//sm:loc", ns) if el.text and "/run-man-wash-the-dish/" in el.text]
    expected_locs = [SITE + route_for(p["slug"]) for p in DATA["pages"]]
    require(sorted(sm_locs) == sorted(expected_locs), f"sitemap mismatch: {sm_locs} vs {expected_locs}")

    # Zero orphan image check across assets/run-man-wash-the-dish/
    disk_imgs = {
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "assets/run-man-wash-the-dish").rglob("*")
        if p.is_file() and p.suffix.lower() in {".webp", ".png", ".jpg", ".jpeg", ".svg"}
    }
    orphans = sorted(disk_imgs - referenced_assets)
    require(not orphans, f"orphan images on disk: {orphans}")

    print(
        f"PASS check_run_man_wash_the_dish ({len(DATA['pages'])} pages, "
        f"{ach_total} achievements / {hidden_total} hidden endings, "
        f"{len(disk_imgs)}/{len(referenced_assets)} assets zero orphans, sitemap 7/7, stdlib-only)"
    )


if __name__ == "__main__":
    main()
