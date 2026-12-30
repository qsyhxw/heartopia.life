"""Strict stdlib-only validator for Cozy Farm Life Simulator GAME_HUB section (B01-B04 hardened)."""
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
DATA = json.loads((ROOT / "data/cozy-farm-life-simulator-pages.json").read_text(encoding="utf-8"))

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
    "other": (3, 0),
}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


def fail(msg: str) -> None:
    raise RuntimeError(f"Cozy Farm Life Simulator check FAILED: {msg}")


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
            return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
        if chunk == b"VP8 " and len(data) >= 30:
            return struct.unpack("<H", data[26:28])[0] & 0x3FFF, struct.unpack("<H", data[28:30])[0] & 0x3FFF
        if chunk == b"VP8L" and len(data) >= 25:
            bits = struct.unpack("<I", data[21:25])[0]
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    fail(f"unsupported image header: {rel_path}")
    return (0, 0)


def route_for(slug: str) -> str:
    return f"/cozy-farm-life-simulator/{slug}/" if slug else "/cozy-farm-life-simulator/"


def fmt(text: str, st: dict) -> str:
    return str(text).format(**st)


def main() -> None:
    trophies = DATA["trophies"]
    steam_achs = [t for t in trophies if t["steam_pct"] is not None]
    rare_achs = [t for t in steam_achs if t["rare"]]
    rarest = min(steam_achs, key=lambda t: t["steam_pct"])
    st = {
        "trophy_total": len(trophies),
        "steam_ach_total": len(steam_achs),
        "rare_count": len(rare_achs),
        "rarest_name": rarest["name"],
        "rarest_desc": rarest["desc"].rstrip("."),
        "rarest_pct": f"{rarest['steam_pct']:.1f}",
    }
    require(len(trophies) == 31, f"expected 31 PS5 trophies, got {len(trophies)}")
    require(len(steam_achs) == 30, f"expected 30 Steam achievements, got {len(steam_achs)}")
    require(len(rare_achs) == 7, f"expected 7 rare achievements (<10%), got {len(rare_achs)}")
    require(len(DATA["pages"]) == 7, f"expected 7 pages, got {len(DATA['pages'])}")

    # Verify Linux recommended storage matches Steam API (10 GB) in both data and rendered HTML
    linux_rec = [r for r in DATA["system_requirements"] if r["tier"] == "Linux / SteamOS Recommended"]
    require(len(linux_rec) == 1 and linux_rec[0]["storage"] == "10 GB", "Linux recommended storage must be 10 GB in data")

    # Verify stdlib-only imports for section builder & validator (CI zero-dependency guard)
    stdlib_names = set(getattr(sys, "stdlib_module_names", set())) | {"__future__"}
    for py_rel in ("scripts/build_cozy_farm_life_simulator.py", "scripts/check_cozy_farm_life_simulator.py"):
        tree = ast.parse((ROOT / py_rel).read_text(encoding="utf-8"), filename=py_rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    require(top in stdlib_names, f"{py_rel}: non-stdlib import '{top}'")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                require(top in stdlib_names, f"{py_rel}: non-stdlib import '{top}'")

    # Verify _worker.js internal path isolation rule in non-comment executable code
    worker_raw = (ROOT / "_worker.js").read_text(encoding="utf-8")
    worker_code = re.sub(r"//[^\n]*|/\*[\s\S]*?\*/", "", worker_raw)
    require(
        re.search(r"/\^\\/.*?scripts.*?config.*?_private.*?\$\/i\.test\(pathname\)", worker_code, re.S) is not None
        or (
            re.search(r"scripts\|tests\|config\|src\|outputs\|_private", worker_code) is not None
            and re.search(r"status\s*:\s*404", worker_code) is not None
            and "env.ASSETS.fetch" in worker_code
        ),
        "_worker.js missing executable internal path 404 isolation rule",
    )

    # Verify trophies-filter.js does not hardcode Steam total
    filter_js = (ROOT / "assets/cozy-farm-life-simulator/trophies-filter.js").read_text(encoding="utf-8")
    require("(30 matching Steam achievements)" not in filter_js and "steamTotal" in filter_js, "trophies-filter.js must compute steamTotal dynamically")

    # Sitemap exact set check
    sm_root = ET.fromstring((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sm_urls = [u.findtext("s:loc", "", ns).strip() for u in sm_root.findall("s:url", ns)]
    cfls_sm = [u for u in sm_urls if u.startswith(f"{SITE}/cozy-farm-life-simulator/")]
    expected_sm = [SITE + route_for(p["slug"]) for p in DATA["pages"]]
    require(len(cfls_sm) == len(set(cfls_sm)), "duplicate /cozy-farm-life-simulator/ URLs in sitemap.xml")
    require(set(cfls_sm) == set(expected_sm), f"sitemap mismatch: {set(cfls_sm)} vs {set(expected_sm)}")

    # Root More games directory wiring + /games/ full-directory card check
    root_idx = (ROOT / "index.html").read_text(encoding="utf-8")
    require('id="more-games"' in root_idx and 'href="/games/"' in root_idx, "root index.html missing #more-games or /games/ link")
    games_dom = parse_dom((ROOT / "games/index.html").read_text(encoding="utf-8"))
    card_links = [n for n in games_dom.find_all(lambda n: n.tag == "a") if n.get("href") == "/cozy-farm-life-simulator/"]
    require(len(card_links) == 1, "/games/index.html must have 1 card link to /cozy-farm-life-simulator/")
    card_dom = card_links[0]

    # Privacy anchor check
    priv_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="cozy-farm-life-simulator"' in priv_html, "missing #cozy-farm-life-simulator section in privacy/index.html")

    doms: dict[str, Node] = {}
    raws: dict[str, str] = {}
    ids_by_route: dict[str, set[str]] = {}
    referenced_imgs: set[str] = set()
    for img in card_dom.find_all(lambda n: n.tag == "img"):
        if img.get("src"):
            referenced_imgs.add(img.get("src"))

    for page in DATA["pages"]:
        slug = page["slug"]
        fpath = ROOT / "cozy-farm-life-simulator" / (f"{slug}/index.html" if slug else "index.html")
        require(fpath.is_file(), f"missing built HTML: {fpath}")
        raw_bytes = fpath.read_bytes()
        require(b"\r\n" not in raw_bytes, f"CRLF found in {fpath}")
        raw = raw_bytes.decode("utf-8")
        require(not EMOJI_RE.search(raw), f"decorative emoji found in {fpath}")
        dom = parse_dom(raw)
        route = route_for(slug)
        doms[route] = dom
        raws[route] = raw
        ids_by_route[route] = {n.get("id") for n in dom.find_all(lambda n: bool(n.get("id")))}

    for page in DATA["pages"]:
        slug = page["slug"]
        route = route_for(slug)
        dom = doms[route]
        raw = raws[route]
        exp_title = fmt(page["title"], st)
        exp_desc = fmt(page["description"], st)

        title_node = dom.find_one(lambda n: n.tag == "title")
        require(title_node is not None and title_node.text() == exp_title, f"{route}: title mismatch")
        require(len(exp_title) <= 60, f"{route}: title > 60 chars ({len(exp_title)})")
        desc_node = dom.find_one(lambda n: n.tag == "meta" and n.get("name") == "description")
        require(desc_node is not None and desc_node.get("content") == exp_desc, f"{route}: description mismatch")
        require(120 <= len(exp_desc) <= 155, f"{route}: description len {len(exp_desc)} outside 120-155")
        canon_node = dom.find_one(lambda n: n.tag == "link" and n.get("rel") == "canonical")
        require(canon_node is not None and canon_node.get("href") == SITE + route, f"{route}: canonical mismatch")

        body = dom.find_one(lambda n: n.tag == "body")
        require(body is not None and "cfls-theme" in body.classes(), f"{route}: missing body.cfls-theme")
        require(body.get("data-format") == page["format"], f"{route}: data-format mismatch")
        css_hrefs = [l.get("href", "") for l in dom.find_all(lambda n: n.tag == "link" and n.get("rel") == "stylesheet")]
        require(any("/assets/cozy-farm-life-simulator/theme.css?v=" in h for h in css_hrefs), f"{route}: missing theme.css")
        for h in css_hrefs:
            for other in ("loftia", "witchbrook", "petit-planet", "dreadmoor"):
                require(other not in h, f"{route}: cross-game CSS leak {h}")

        # Content gate checks integrated for all 7 pages (trust pages exempt from min-images rule)
        main_node = dom.find_one(lambda n: n.tag == "main")
        require(main_node is not None, f"{route}: missing <main>")
        main_text = main_node.text()
        for pat in BANNED_PATTERNS:
            require(not re.search(pat, main_text, re.I), f"{route}: banned phrase matched /{pat}/")
        for h2 in main_node.find_all(lambda n: n.tag == "h2"):
            require(not BANNED_H2_RE.match(h2.text()), f"{route}: sources-style H2 {h2.text()}")
        ext_links = []
        for a in main_node.find_all(lambda n: n.tag == "a" and (n.get("href") or "").startswith("http")):
            host = (urlparse(a.get("href", "")).hostname or "").lower()
            if host == "heartopia.life" or host.endswith(".heartopia.life"):
                continue
            ext_links.append(a.get("href"))
        max_ext, min_imgs = FORMAT_LIMITS[page["format"]]
        if page.get("plain"):
            min_imgs = 0
        require(len(ext_links) <= max_ext, f"{route}: external links {len(ext_links)} > {max_ext}")
        main_imgs = main_node.find_all(lambda n: n.tag == "img")
        require(len(main_imgs) >= min_imgs, f"{route}: main images {len(main_imgs)} < {min_imgs}")

        header = dom.find_one(lambda n: n.tag == "header")
        require(header is not None, f"{route}: missing header")
        brand = header.find_one(lambda n: n.tag == "a" and "cf-brand" in n.classes())
        require(brand is not None and brand.get("href") == "/cozy-farm-life-simulator/", f"{route}: header brand must point to /cozy-farm-life-simulator/")
        require("heartopia" not in brand.text().lower(), f"{route}: header brand must not display host domain")

        footer = dom.find_one(lambda n: n.tag == "footer" and "site-footer" in n.classes())
        require(footer is not None, f"{route}: missing footer.site-footer")
        footer_links = footer.find_all(lambda n: n.tag == "a")
        require(15 <= len(footer_links) <= 25, f"{route}: footer link count {len(footer_links)} outside 15-25")

        if page.get("plain"):
            require("ads-2368.js" not in raw and "createAd(" not in raw and "heartopia_in_content" not in raw, f"{route}: trust page must have zero ads")
        else:
            require("ads-2368.js" in raw and raw.count("createAd(") == 6, f"{route}: regular page must inherit 6 NitroPay createAd calls")
            for slot_id in ("heartopia_in_content", "heartopia_in_content_2", "heartopia_in_content_3"):
                require(f'id="{slot_id}"' in raw, f"{route}: missing ad container #{slot_id}")

        for img in dom.find_all(lambda n: n.tag == "img"):
            src = img.get("src", "")
            require(src.startswith("/assets/cozy-farm-life-simulator/"), f"{route}: unexpected image src {src}")
            referenced_imgs.add(src)
            rw, rh = real_image_dims(src)
            require(str(rw) == img.get("width") and str(rh) == img.get("height"), f"{route}: img {src} dims mismatch ({img.get('width')}x{img.get('height')} vs {rw}x{rh})")

        for a in dom.find_all(lambda n: n.tag == "a" and "#" in (n.get("href") or "")):
            href = a.get("href", "")
            if href.startswith("http"):
                continue
            path_part, frag = href.split("#", 1)
            path_only = path_part.split("?", 1)[0]
            if path_only in ("", route):
                require(frag in ids_by_route[route], f"{route}: broken self anchor #{frag}")
            elif path_only in ids_by_route:
                require(frag in ids_by_route[path_only], f"{route}: broken cross-page anchor {path_only}#{frag}")

        # Verify all JSON-LD blocks parse cleanly and escape '<'
        ld_scripts = dom.find_all(lambda n: n.tag == "script" and n.get("type") == "application/ld+json")
        faq_ld = None
        for sc in ld_scripts:
            raw_ld = sc.text(strip=False)
            require("<" not in raw_ld, f"{route}: unescaped '<' in JSON-LD")
            obj = json.loads(raw_ld)
            if obj.get("@type") == "FAQPage":
                faq_ld = obj

        if not page.get("plain"):
            faq_sec = dom.find_one(lambda n: n.tag == "section" and n.get("id") == "faq")
            require(faq_sec is not None, f"{route}: missing section#faq")
            details = faq_sec.find_all(lambda n: n.tag == "details")
            require(len(details) >= 3, f"{route}: expected >= 3 FAQ items")
            vis_pairs = []
            for d in details:
                sm = d.find_one(lambda n: n.tag == "summary")
                p_el = d.find_one(lambda n: n.tag == "p")
                require(sm is not None and p_el is not None, f"{route}: malformed FAQ details")
                vis_pairs.append((sm.text(), p_el.text()))
            require(faq_ld is not None, f"{route}: missing FAQPage JSON-LD")
            ld_pairs = [(q["name"].strip(), q["acceptedAnswer"]["text"].strip()) for q in faq_ld["mainEntity"]]
            require(vis_pairs == ld_pairs, f"{route}: FAQ visible/JSON-LD mismatch")

    # Zero unreferenced disk images under assets/cozy-farm-life-simulator/
    disk_imgs = {
        "/" + p.relative_to(ROOT).as_posix()
        for p in (ROOT / "assets/cozy-farm-life-simulator").rglob("*.webp")
    }
    unused = disk_imgs - referenced_imgs
    require(not unused, f"unreferenced disk images: {sorted(unused)}")

    tr_dom = doms["/cozy-farm-life-simulator/trophies-achievements/"]
    tbody = tr_dom.find_one(lambda n: n.tag == "tbody" and n.get("id") == "cf-trophy-tbody")
    require(tbody is not None, "missing #cf-trophy-tbody")
    tr_rows = tbody.find_all(lambda n: n.tag == "tr" and bool(n.get("data-slug")))
    require(len(tr_rows) == 31, f"expected 31 trophy rows, got {len(tr_rows)}")
    for row in tr_rows:
        require(row.find_one(lambda n: n.tag == "img") is not None, f"trophy row {row.get('data-slug')} missing icon")
    cnt = tr_dom.find_one(lambda n: n.get("id") == "cf-trophy-count")
    require(cnt is not None and "Showing 31 of 31 PS5 trophies (30 matching Steam achievements)" in cnt.text(), "trophy count text mismatch")

    # Verify rendered platform HTML table contains exact Linux / SteamOS Recommended = 10 GB
    plat_dom = doms["/cozy-farm-life-simulator/ps5-steam-platforms/"]
    linux_rec_rows = [
        tr for tr in plat_dom.find_all(lambda n: n.tag == "tr")
        if tr.find_all(lambda n: n.tag == "td") and tr.find_all(lambda n: n.tag == "td")[0].text() == "Linux / SteamOS Recommended"
    ]
    require(len(linux_rec_rows) == 1, "rendered platform page missing Linux / SteamOS Recommended row")
    linux_rec_cells = [td.text() for td in linux_rec_rows[0].find_all(lambda n: n.tag == "td")]
    require(len(linux_rec_cells) >= 6 and linux_rec_cells[5] == "10 GB", f"rendered Linux Recommended storage mismatch: {linux_rec_cells}")

    print(
        f"PASS Cozy Farm Life Simulator validator: {len(DATA['pages'])}/7 pages, 31/31 trophies, "
        f"{len(disk_imgs)}/{len(disk_imgs)} disk images referenced, stdlib-only AST, content/theme/FAQ/worker/ads & rendered Linux 10GB verified."
    )


if __name__ == "__main__":
    main()
