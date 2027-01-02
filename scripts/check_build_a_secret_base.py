"""Strict stdlib-only validator for Build a Secret Base GAME_HUB section."""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_DATA = json.loads((ROOT / "data/build-a-secret-base-pages.json").read_text(encoding="utf-8"))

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
    raise RuntimeError(f"Build a Secret Base check FAILED: {msg}")


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def verify_js_zero_storage() -> None:
    js_path = ROOT / "assets/build-a-secret-base/app.js"
    require(js_path.is_file(), "Missing assets/build-a-secret-base/app.js")
    raw = js_path.read_bytes()
    require(b"\r\n" not in raw, "CRLF detected in assets/build-a-secret-base/app.js")
    txt = raw.decode("utf-8")
    for forbidden in ("localStorage", "sessionStorage", "document.cookie"):
        require(forbidden not in txt, f"Forbidden browser storage API '{forbidden}' in app.js")
    require("querySelector('option[value=" not in txt and 'querySelector("option[value=' not in txt, "Unsafe CSS selector option lookup in app.js")


def verify_pages() -> None:
    pages = PAGES_DATA["pages"]
    require(len(pages) == 9, f"Expected 9 pages, got {len(pages)}")

    seen_titles: set[str] = set()
    seen_descs: set[str] = set()
    seen_canonicals: set[str] = set()
    page_ids: dict[str, set[str]] = {}
    page_htmls: dict[str, str] = {}

    for page in pages:
        slug = page["slug"]
        rel = f"build-a-secret-base/{slug}/index.html" if slug else "build-a-secret-base/index.html"
        fpath = ROOT / rel
        require(fpath.is_file(), f"Missing generated HTML: {rel}")
        raw = fpath.read_bytes()
        require(b"\r\n" not in raw, f"CRLF detected in {rel}")
        html = raw.decode("utf-8")
        page_htmls[page["url"]] = html
        page_ids[page["url"]] = set(re.findall(r'\bid="([^"]+)"', html))

        require(not EMOJI_RE.search(html), f"Emoji detected in {rel}")
        require("<td></td>" not in html, f"Empty table cell detected in {rel}")

        for pat in BANNED_RE:
            require(not pat.search(html), f"Banned phrase '{pat.pattern}' in {rel}")

        # Zero foreign game CSS/assets
        for other in (
            "loftia", "petit-planet", "witchbrook", "dreadmoor", "pull-a-seed",
            "bake-or-die", "build-a-school", "decorate-a-cake", "build-a-power-grid",
            "my-ramen-factory", "evolve-a-pet", "cozy-repair", "garden-horizons",
            "drag-a-zombie-home", "cozy-game-restoration", "cozy-farm-life-simulator",
        ):
            require(f"/assets/{other}/" not in html, f"Foreign asset '{other}' leaked into {rel}")

        # Shared CSS & JS with matching LF SHA-256 hash
        require("/assets/build-a-secret-base/theme.css?v=" in html, f"Missing theme.css in {rel}")
        require("/assets/build-a-secret-base/app.js?v=" in html, f"Missing app.js in {rel}")
        if slug == "":
            require("/assets/build-a-secret-base/hub.css?v=" in html, "Hub missing hub.css")

        for asset_path, ver in re.findall(r'(?:href|src)="(/[^"?]+\.(?:css|js))\?v=([0-9a-f]{8})"', html):
            ap = ROOT / asset_path.lstrip("/")
            require(ap.is_file(), f"Missing versioned asset {asset_path} in {rel}")
            expect_v = hashlib.sha256(ap.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
            require(ver == expect_v, f"Hash mismatch for {asset_path} in {rel}: {ver} != {expect_v}")

        # Verify all local images exist on disk
        for img_src in re.findall(r'<img\b[^>]*\bsrc="(/[^"]+)"', html):
            require((ROOT / img_src.lstrip("/")).is_file(), f"Missing image {img_src} referenced in {rel}")

        # Unique Title, Description, Canonical, single H1
        tm = re.search(r"<title>(.*?)</title>", html, re.S)
        dm = re.search(r'<meta name="description" content="([^"]*)"', html)
        cm = re.search(r'<link rel="canonical" href="([^"]*)"', html)
        h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        require(tm and dm and cm, f"Missing meta tags in {rel}")
        require(len(h1s) == 1, f"Expected 1 H1 in {rel}, got {len(h1s)}")
        title = html_lib.unescape(tm.group(1).strip())
        desc = html_lib.unescape(dm.group(1).strip())
        canon = cm.group(1).strip()
        require(len(title) <= 60, f"Title exceeds 60 chars ({len(title)}) in {rel}: {title}")
        require(110 <= len(desc) <= 160, f"Description length {len(desc)} out of target range in {rel}")
        require(title not in seen_titles, f"Duplicate title: {title}")
        require(desc not in seen_descs, f"Duplicate description: {desc}")
        require(canon == SITE + page["url"], f"Canonical mismatch in {rel}: {canon}")
        seen_titles.add(title)
        seen_descs.add(desc)
        seen_canonicals.add(canon)

        # Header brand returns to /build-a-secret-base/ and never shows host domain
        hm = re.search(r'<header class="bsb-header">([\s\S]*?)</header>', html)
        require(hm is not None, f"Missing header in {rel}")
        header_html = hm.group(1)
        bm = re.search(r'<a class="bsb-brand" href="([^"]+)"', header_html)
        require(bm and bm.group(1) == "/build-a-secret-base/", f"Brand link wrong in {rel}")
        require("heartopia.life" not in header_html.lower(), f"Host domain leaked into section header in {rel}")

        # Footer link count 15-25, privacy anchor, More games exit
        fm = re.search(r'<footer class="site-footer">([\s\S]*?)</footer>', html)
        require(fm is not None, f"Missing footer in {rel}")
        f_links = re.findall(r'href="([^"]+)"', fm.group(1))
        require(15 <= len(f_links) <= 25, f"Footer links count {len(f_links)} outside 15-25 in {rel}")
        require("/#more-games" in f_links, f"Footer missing /#more-games in {rel}")
        require("/privacy/#build-a-secret-base" in f_links, f"Footer missing privacy anchor in {rel}")

        # Ad isolation check (strict 6-unit createAd set & order check + exact 3 in-content slots matching createAd targets)
        is_plain = bool(page.get("plain"))
        has_nitro = "s.nitropay.com/ads-2368.js" in html
        create_ads = re.findall(r"createAd\('([^']+)'", html)
        slots = re.findall(r'<div\s+id="(heartopia_in_content(?:_[23])?)"\s+class="bsb-ad-slot"></div>', html)
        if is_plain:
            require(not has_nitro and not create_ads and not slots, f"Trust page {rel} must have ZERO ad scripts/slots")
        else:
            require(has_nitro, f"Regular page {rel} missing NitroPay loader")
            ref_ads = re.findall(r"createAd\('([^']+)'", (ROOT / "loftia/fishing/index.html").read_text(encoding="utf-8"))
            require(len(create_ads) == 6 and create_ads == ref_ads, f"createAd sequence mismatch in {rel}: {create_ads} != {ref_ads}")
            expected_slots = [u for u in create_ads if u.startswith("heartopia_in_content")]
            require(slots == expected_slots, f"In-content slot IDs mismatch createAd targets in {rel}: {slots} != {expected_slots}")

        # JSON-LD parse & exact 1:1 visible FAQ text consistency
        ld_blocks = re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', html)
        require(len(ld_blocks) >= 1, f"Missing JSON-LD in {rel}")
        parsed_lds = [json.loads(b) for b in ld_blocks]
        faq_lds = [x for x in parsed_lds if x.get("@type") == "FAQPage"]
        if page["faqs"]:
            require(len(faq_lds) == 1, f"Expected 1 FAQPage JSON-LD in {rel}")
            require('<section id="faq"' in html, f"Missing visible #faq section in {rel}")
            visible_pairs = [
                (html_lib.unescape(q).strip(), html_lib.unescape(a).strip())
                for q, a in re.findall(r'<details class="bsb-faq-item"><summary>(.*?)</summary><p>(.*?)</p></details>', html, re.S)
            ]
            ld_pairs = [(e["name"].strip(), e["acceptedAnswer"]["text"].strip()) for e in faq_lds[0]["mainEntity"]]
            require(visible_pairs == ld_pairs, f"Visible FAQ text differs from FAQPage JSON-LD in {rel}")
        else:
            require(len(faq_lds) == 0, f"Unexpected FAQPage JSON-LD on {rel}")

    # Verify all internal /build-a-secret-base/...#fragment anchors resolve
    for src_url, html in page_htmls.items():
        for href in re.findall(r'href="([^"]+)"', html):
            if href.startswith("#"):
                frag = href[1:]
                require(frag in page_ids[src_url], f"Broken local anchor #{frag} in {src_url}")
            elif href.startswith("/build-a-secret-base/") and "#" in href:
                base_u, frag = href.split("#", 1)
                base_u = base_u.split("?", 1)[0]
                require(base_u in page_ids, f"Broken target URL {base_u} in {src_url}")
                require(frag in page_ids[base_u], f"Broken cross-page anchor {base_u}#{frag} from {src_url}")


def verify_sitemap_and_privacy() -> None:
    sm = ET.parse(ROOT / "sitemap.xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in sm.findall("s:url/s:loc", ns) if el.text}
    expected = {SITE + p["url"] for p in PAGES_DATA["pages"]}
    actual = {u for u in locs if u.startswith(SITE + "/build-a-secret-base/")}
    require(actual == expected, f"sitemap.xml mismatch: missing={expected - actual}, extra={actual - expected}")

    priv_html = (ROOT / "privacy/index.html").read_text(encoding="utf-8")
    require('id="build-a-secret-base"' in priv_html, "privacy/index.html missing #build-a-secret-base anchor")


def verify_calculator_truth_table() -> None:
    """Execute actual app.js in Node VM across all 4,096 live pass combinations (B01 & A01 gate)."""
    live = [p for p in PAGES_DATA["game_passes"] if p["for_sale"]]
    require(len(live) == 12, f"Expected 12 live passes, got {len(live)}")

    node_script = r"""
const fs = require('fs');
const vm = require('vm');
const data = JSON.parse(fs.readFileSync('data/build-a-secret-base-pages.json', 'utf8'));
const live = data.game_passes.filter(p => p.for_sale);
const PRICES = Object.fromEntries(live.map(p => [p.id, Number(p.price)]));
const PARTS = new Set(live.filter(p => p.included_in_bundle).map(p => p.id));
const IDS = Object.keys(PRICES);
const code = fs.readFileSync('assets/build-a-secret-base/app.js', 'utf8');
const fnMatch = code.match(/function computeOptimal\(sel\) \{[\s\S]*?\n    \}/);
if (!fnMatch) throw new Error('computeOptimal not found in app.js');
const ctx = { PASS_PRICES: PRICES, BUNDLE_PARTS: [...PARTS] };
vm.runInNewContext(fnMatch[0] + '\nthis.fn = computeOptimal;', ctx);

function refOpt(sel) {
  let raw = 0;
  for (const s of sel) raw += PRICES[s];
  if (!sel.length) return [0, 0];
  const set = new Set(sel);
  const hasB = set.has('builder-bundle');
  const hasT = hasB || set.has('turbo-tools');
  let dup = 0, other = 0;
  for (const s of sel) {
    if (s === 'builder-bundle') continue;
    if (PARTS.has(s)) { if (hasB) dup += PRICES[s]; }
    else if (s !== 'fast-builder') other += PRICES[s];
  }
  const planA = raw - dup - (set.has('fast-builder') && hasT ? 99 : 0);
  const planB = PRICES['builder-bundle'] + other;
  return [raw, hasB ? planA : Math.min(planA, planB)];
}

for (let mask = 0; mask < (1 << IDS.length); mask++) {
  const sel = [];
  for (let i = 0; i < IDS.length; i++) if (mask & (1 << i)) sel.push(IDS[i]);
  const [rRaw, rOpt] = refOpt(sel);
  const got = ctx.fn(sel);
  if (got.rawTotal !== rRaw || got.optimal !== rOpt) {
    throw new Error('4096 mismatch on ' + sel.join(',') + ': got ' + got.rawTotal + '/' + got.optimal + ' expected ' + rRaw + '/' + rOpt);
  }
}
const b01 = ctx.fn(['fast-builder', 'tile-pro', 'infinite-storage']);
if (b01.rawTotal !== 397 || b01.optimal !== 349) throw new Error('B01 tuple failed');
const empty = ctx.fn([]);
if (empty.rawTotal !== 0 || empty.optimal !== 0) throw new Error('Empty tuple failed');

// Execute real DOM/URL roundtrip behavior for Clear -> ?passes=none -> Reload -> R$ 0
function runAppWithSearch(search) {
  let currentUrl = 'https://heartopia.life/build-a-secret-base/game-passes-calculator/' + search;
  const listeners = {};
  const elsById = {};
  const makeEl = (id, props) => {
    const el = Object.assign({ id, textContent: '', value: '', checked: false, listeners: {}, children: [],
      addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); },
      dispatch(ev) { (this.listeners[ev] || []).forEach(fn => fn({ currentTarget: this })); },
      getAttribute(k) { return this[k] || ''; },
      setAttribute(k, v) { this[k] = v; },
      appendChild(c) { this.children.push(c); },
      classList: { toggle() {}, add() {}, remove() {}, contains() { return false; } }
    }, props || {});
    if (id) elsById[id] = el;
    return el;
  };
  const cbs = IDS.map(id => makeEl('', { name: 'bsb-pass', value: id }));
  const totalEl = makeEl('calc-total-robux');
  const optEl = makeEl('calc-optimal-robux');
  const alertsEl = makeEl('calc-alerts');
  const baseEl = makeEl('calc-base-payout', { value: '14' });
  const actEl = makeEl('calc-actions-count', { value: '100' });
  const roiEl = makeEl('calc-roi-output');
  const shareBtn = makeEl('calc-share-btn');
  const resetBtn = makeEl('calc-reset-btn');
  const statusEl = makeEl('calc-share-status');
  const rootEl = makeEl('pass-calculator', {
    querySelectorAll(sel) { return sel.includes('bsb-pass') ? cbs : []; }
  });
  const win = {
    location: new URL(currentUrl),
    history: { replaceState(_s, _t, u) { currentUrl = new URL(u, 'https://heartopia.life').href; win.location = new URL(currentUrl); } },
    addEventListener() {},
    setTimeout(fn) { fn(); }
  };
  const doc = {
    addEventListener(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
    getElementById(id) { return elsById[id] || null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    createElement() { return makeEl(''); },
    body: { appendChild() {}, removeChild() {} },
    execCommand() { return true; }
  };
  const sandbox = { window: win, document: doc, navigator: {}, URL, URLSearchParams, Math, parseInt, isNaN, Object, Array, String };
  vm.runInNewContext(code, sandbox);
  (listeners['DOMContentLoaded'] || []).forEach(fn => fn());
  return { cbs, totalEl, optEl, resetBtn, shareBtn, getUrl: () => currentUrl };
}
const s1 = runAppWithSearch('');
s1.resetBtn.dispatch('click');
const clearedUrl = new URL(s1.getUrl());
if (clearedUrl.searchParams.get('passes') !== 'none') throw new Error('A01 clear did not write ?passes=none');
const s2 = runAppWithSearch(clearedUrl.search);
if (s2.totalEl.textContent !== 'R$ 0' || s2.optEl.textContent !== 'R$ 0' || s2.cbs.some(c => c.checked)) {
  throw new Error('A01 ?passes=none reload failed: ' + s2.totalEl.textContent);
}

// Verify #party-planner URL roundtrip (?party=3&dock=1&inf=0)
function runPartyWithSearch(search) {
  let currentUrl = 'https://heartopia.life/build-a-secret-base/multiplayer-party-guide/' + search;
  const listeners = {};
  const elsById = {};
  const makeEl = (id, props) => {
    const el = Object.assign({ id, textContent: '', value: '', checked: false, listeners: {},
      addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); },
      dispatch(ev) { (this.listeners[ev] || []).forEach(fn => fn({ currentTarget: this })); },
      getAttribute(k) { return this[k] || ''; },
      setAttribute(k, v) { this[k] = v; },
      classList: { toggle() {}, add() {}, remove() {}, contains() { return false; } }
    }, props || {});
    if (id) elsById[id] = el;
    return el;
  };
  const btns = [1, 2, 3, 4].map(n => makeEl('', { 'data-party-size': String(n) }));
  const dockCb = makeEl('party-opt-dock');
  const infCb = makeEl('party-opt-inf');
  const carryEl = makeEl('party-carry-out');
  const robuxEl = makeEl('party-robux-out');
  const rolesEl = makeEl('party-roles-out');
  const shareBtn = makeEl('party-share-btn');
  const statusEl = makeEl('party-share-status');
  makeEl('party-planner', {
    querySelectorAll(sel) { return sel.includes('data-party-size') ? btns : []; }
  });
  const win = {
    location: new URL(currentUrl),
    history: { replaceState(_s, _t, u) { currentUrl = new URL(u, 'https://heartopia.life').href; win.location = new URL(currentUrl); } },
    addEventListener() {},
    setTimeout(fn) { fn(); }
  };
  const doc = {
    addEventListener(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
    getElementById(id) { return elsById[id] || null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    createElement() { return makeEl(''); },
    body: { appendChild() {}, removeChild() {} },
    execCommand() { return true; }
  };
  const sandbox = { window: win, document: doc, navigator: {}, URL, URLSearchParams, Math, parseInt, isNaN, Object, Array, String };
  vm.runInNewContext(code, sandbox);
  (listeners['DOMContentLoaded'] || []).forEach(fn => fn());
  return { btns, dockCb, infCb, carryEl, robuxEl, rolesEl, getUrl: () => currentUrl };
}
const p1 = runPartyWithSearch('');
p1.btns[2].dispatch('click');
p1.dockCb.checked = true;
p1.dockCb.dispatch('change');
const pUrl = new URL(p1.getUrl());
if (pUrl.searchParams.get('party') !== '3' || pUrl.searchParams.get('dock') !== '1') {
  throw new Error('Party planner URL sync failed: ' + p1.getUrl());
}
const p2 = runPartyWithSearch(pUrl.search);
if (!p2.carryEl.textContent.includes('24 units') || !p2.robuxEl.textContent.includes('R$ 49')) {
  throw new Error('Party planner reload failed: ' + p2.carryEl.textContent + ' | ' + p2.robuxEl.textContent);
}
// B02 guards: malformed party params fall back to 4; all 16 combos produce exact carry & non-misleading labels
for (const bad of ['?party=2junk', '?party=2.9', '?party=0', '?party=9']) {
  const pb = runPartyWithSearch(bad);
  if (new URL(pb.getUrl()).searchParams.get('party') !== '4') {
    throw new Error('B02 malformed party accepted: ' + bad + ' -> ' + pb.getUrl());
  }
}
for (let n = 1; n <= 4; n++) {
  for (const d of [0, 1]) {
    for (const inf of [0, 1]) {
      const pr = runPartyWithSearch(`?party=${n}&dock=${d}&inf=${inf}`);
      const expRobux = d * 49 + inf * 199;
      if (!pr.robuxEl.textContent.startsWith('R$ ' + expRobux + ' ')) {
        throw new Error(`B02 robux mismatch for ${n}/${d}/${inf}: ${pr.robuxEl.textContent}`);
      }
      if (expRobux > 0 && pr.robuxEl.textContent.includes('F2P')) {
        throw new Error(`B02 paid combo mislabeled F2P for ${n}/${d}/${inf}: ${pr.robuxEl.textContent}`);
      }
      if (inf === 0 && !pr.carryEl.textContent.startsWith(`${n * 8} units`)) {
        throw new Error(`B02 carry mismatch for ${n}/${d}/${inf}: ${pr.carryEl.textContent}`);
      }
      if (inf === 1 && !pr.carryEl.textContent.includes(`+ ${(n - 1) * 8} units`)) {
        throw new Error(`B02 inf carry mismatch for ${n}/${d}/${inf}: ${pr.carryEl.textContent}`);
      }
    }
  }
}
"""
    proc = subprocess.run(["node", "-e", node_script], cwd=str(ROOT), capture_output=True, text=True)
    require(proc.returncode == 0, f"Node VM 4096-subset calculator check failed: {proc.stderr or proc.stdout}")


def main() -> int:
    verify_js_zero_storage()
    verify_calculator_truth_table()
    verify_pages()
    verify_sitemap_and_privacy()
    print("PASS check_build_a_secret_base.py (9 pages, zero-storage JS, B01/A01 calculator + party planner guard, 6-unit Nitro/trust ads, exact FAQPage, anchors, sitemap, privacy)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
