"""Build the complete Petit Planet Version 1.0 section on Heartopia.Life."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import html as html_lib
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
DATA = json.loads((ROOT / "data/petit-planet-pages.json").read_text(encoding="utf-8"))

# Explicit allowlist extraction from reviewed regular reference (00 §0.2 rule 7, unified with check-petit-planet.mjs).
REF_HTML = (ROOT / "witchbrook/co-op-multiplayer/index.html").read_text(encoding="utf-8")
REF_SCRIPTS = re.findall(r"<script\b[^>]*>[\s\S]*?</script>", REF_HTML, re.I)


def pick_one(predicate, label: str) -> str:
    hits = [b for b in REF_SCRIPTS if predicate(b)]
    if len(hits) != 1:
        raise RuntimeError(f"Expected exactly 1 {label} script in reference, got {len(hits)}")
    return hits[0]


UMAMI_SCRIPT = pick_one(lambda b: 'data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"' in b, "Umami")
GA_LOADER = pick_one(lambda b: "googletagmanager.com/gtag/js?id=G-FRJ91G3VRR" in b, "GA4 loader")
GA_CONFIG = pick_one(lambda b: "gtag('config', 'G-FRJ91G3VRR')" in b, "GA4 config")
NITRO_QUEUE = pick_one(lambda b: "window.nitroAds=window.nitroAds||" in b, "NitroPay queue")
NITRO_LOADER = pick_one(lambda b: "s.nitropay.com/ads-2368.js" in b, "NitroPay loader")
AD_UNITS = pick_one(lambda b: "createAd('heartopia_anchor'" in b, "NitroPay createAd units")

UMAMI_GA_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG])
REGULAR_HEAD_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG, NITRO_QUEUE, NITRO_LOADER])

# Dynamic counts from single source of truth (00 §0.2 rule 5; filter active non-expired codes against real UTC+8 clock or --as-of).
UTC8 = timezone(timedelta(hours=8))


def parse_as_of(raw: str | None) -> datetime:
    if raw:
        if "T" in raw:
            dt = datetime.fromisoformat(raw)
            return dt.astimezone(UTC8) if dt.tzinfo else dt.replace(tzinfo=UTC8)
        return datetime.fromisoformat(raw + "T00:00:00+08:00")
    now_utc8 = datetime.now(UTC8)
    data_floor = datetime.fromisoformat(DATA["updated"] + "T00:00:00+08:00")
    return now_utc8 if now_utc8 >= data_floor else data_floor


def is_code_active(code_row: dict, as_of: datetime) -> bool:
    if code_row.get("status", "active") != "active":
        return False
    exp = code_row.get("expires_at")
    if exp:
        return datetime.fromisoformat(exp) > as_of
    exp_iso = code_row.get("expires_iso")
    if exp_iso:
        return datetime.fromisoformat(exp_iso + "T23:59:59+08:00") > as_of
    return True


AS_OF_UTC8 = parse_as_of(None)
ALL_CODES = DATA["codes"]
CODES: list[dict] = []
EXPIRED_CODES: list[dict] = []
CODES_COUNT = 0
TOTAL_CURIO_WHISTLES = 0
TOTAL_LUCASPROUTS = 0
TOTAL_DOUGH = 0
SCHEDULED_CODES: list[dict] = []
SERVERS = DATA["servers"]
SERVER_NAMES_TEXT = ", ".join(s["name"] for s in SERVERS)
SERVER_RESET_FAQ_TEXT = "; ".join(f'{s["name"]} ({s["timezone"]}): {s["reset"]}' for s in SERVERS)
NEIGHBORS = DATA["neighbors"]
NEIGHBORS_COUNT = len(NEIGHBORS)
SEASONAL_NEIGHBORS = [n for n in NEIGHBORS if n["group"] == "seasonal"]
SEASONAL_COUNT = len(SEASONAL_NEIGHBORS)
STAFF_NPCS = DATA["staff_npcs"]
STAFF_COUNT = len(STAFF_NPCS)
BAZAAR_NPCS = DATA.get("bazaar_npcs", [])
BAZAAR_COUNT = len(BAZAAR_NPCS)
RECIPES = DATA.get("recipes", [])
RECIPES_COUNT = len(RECIPES)
VOICE_ACTORS = DATA.get("voice_actors", [])
VA_COUNT = len(VOICE_ACTORS)
COUNTDOWN_MILESTONES = DATA.get("countdown_milestones", [])
MILESTONES_COUNT = len(COUNTDOWN_MILESTONES)
STARRY_PICKS = DATA.get("loomix_starry_picks", [])
STARRY_PICKS_COUNT = len(STARRY_PICKS)
STARLIGHT_OUTFIT = [item for item in STARRY_PICKS if item["category"] == "outfit"]
STARLIGHT_OUTFIT_COUNT = len(STARLIGHT_OUTFIT)
STARLIGHT_OUTFIT_TOTAL = sum(int(item["footprints"]) for item in STARLIGHT_OUTFIT)
STARLIGHT_CORE = [item for item in STARLIGHT_OUTFIT if item.get("core_outfit")]
STARLIGHT_CORE_COUNT = len(STARLIGHT_CORE)
STARLIGHT_CORE_TOTAL = sum(int(item["footprints"]) for item in STARLIGHT_CORE)
STARRY_DECOR = [item for item in STARRY_PICKS if item["category"] == "decor"]
STARRY_DECOR_COUNT = len(STARRY_DECOR)
STARRY_DECOR_TOTAL = sum(int(item["footprints"]) for item in STARRY_DECOR)
STARRY_PICKS_TOTAL = sum(int(item["footprints"]) for item in STARRY_PICKS)
STARLIGHT_HAT = next(item for item in STARRY_PICKS if item["slug"] == "starlight-parade-hat")
STARLIGHT_HAT_PRICE = int(STARLIGHT_HAT["footprints"])
STAR_ANCHOR_CONF = DATA.get("star_anchor_tiers", {"daily_prices": [100, 200, 200], "backpack_cap": 10})
STAR_ANCHOR_PRICES = [int(x) for x in STAR_ANCHOR_CONF["daily_prices"]]
STAR_ANCHOR_DAILY_CAP = len(STAR_ANCHOR_PRICES)
STAR_ANCHOR_DAILY_TOTAL = sum(STAR_ANCHOR_PRICES)
STAR_ANCHOR_BAG_CAP = int(STAR_ANCHOR_CONF["backpack_cap"])
MAP_SPECS = DATA.get("map_specs", {})
MAP_WIDTH = int(MAP_SPECS.get("width", 169))
MAP_HEIGHT = int(MAP_SPECS.get("height", 140))
CHUNK_SIZE = int(MAP_SPECS.get("chunk_size", 16))
CHUNK_COLS = int(MAP_SPECS.get("chunk_cols", 13))
CHUNK_ROWS = int(MAP_SPECS.get("chunk_rows", 12))
CHUNK_LOAD_LIMIT = int(MAP_SPECS.get("chunk_load_limit", 10000))
MAX_CLIFF_LAYERS = int(MAP_SPECS.get("max_cliff_layers", 9))
MAX_TOTAL_LAYER = int(MAP_SPECS.get("max_total_layer", 10))
HEXIA_GRASS = int(MAP_SPECS.get("hexia_grass", 16340))
HEXIA_BEACH = int(MAP_SPECS.get("hexia_beach", 4849))
TAFFEH_GRASS = int(MAP_SPECS.get("taffeh_grass", 16375))
TAFFEH_BEACH = int(MAP_SPECS.get("taffeh_beach", 4843))
FARM_PLOTS_CFG = MAP_SPECS.get("farm_plots", {"base": 35, "step": 5, "step_levels": [3, 6, 8, 11, 16, 18, 21, 22, 26, 27, 29], "max_level": 40})
FARM_PLOTS_BASE = int(FARM_PLOTS_CFG["base"])
FARM_PLOTS_STEP = int(FARM_PLOTS_CFG["step"])
FARM_PLOTS_STEPS = [int(lv) for lv in FARM_PLOTS_CFG["step_levels"]]
FARM_PLOTS_MAX = FARM_PLOTS_BASE + FARM_PLOTS_STEP * len(FARM_PLOTS_STEPS)
MAP_LOAD_WEIGHTS = MAP_SPECS.get("load_weights", {"crop": 200, "tree": 385, "fence": 80, "decor": 30})
MAP_FOOTPRINTS = MAP_SPECS.get("footprints", [])
MAP_PRESETS = MAP_SPECS.get("presets", [])
FLOWER_FAMILIES = DATA.get("flower_families", [])
FLOWER_FAMILIES_COUNT = len(FLOWER_FAMILIES)
STARTER_FLOWERS = [f for f in FLOWER_FAMILIES if f.get("group") == "starter"]
EXPLORE_FLOWERS = [f for f in FLOWER_FAMILIES if f.get("group") != "starter"]
QUESTLINE_CHAPTERS = DATA.get("questline_chapters", [])
QUESTLINE_QUESTS = DATA.get("questline_quests", [])
LUCA_MILESTONES = DATA.get("luca_milestones", [])
QUEST_CHAPTERS_COUNT = len(QUESTLINE_CHAPTERS)
QUEST_STEPS_COUNT = len(QUESTLINE_QUESTS)
BUILD_IDEAS = DATA.get("build_ideas", [])
BUILD_IDEAS_COUNT = len(BUILD_IDEAS)
HOUSE_TIERS = DATA.get("house_tiers", [])
HOUSE_TIERS_COUNT = len(HOUSE_TIERS)
MODS_POLICY = DATA.get("mods_policy", {})
MODS_MATRIX = MODS_POLICY.get("matrix", [])
BANNED_ACCOUNTS_TOTAL = (
    int(MODS_POLICY.get("banned_wave1_count", 460))
    + int(MODS_POLICY.get("banned_wave2_count", 230))
    + int(MODS_POLICY.get("banned_wave3_count", 0))
)
REVIEW_DATA = DATA.get("review_data", {})
REVIEW_CATEGORIES = REVIEW_DATA.get("categories", [])
APP_STORE_RATING = str(REVIEW_DATA.get("app_store_rating", "4.09"))
APP_STORE_COUNT = int(REVIEW_DATA.get("app_store_count", 1230))


def refresh_code_metrics(as_of: datetime) -> None:
    global AS_OF_UTC8, CODES, EXPIRED_CODES, CODES_COUNT, TOTAL_CURIO_WHISTLES, TOTAL_LUCASPROUTS, TOTAL_DOUGH, SCHEDULED_CODES
    AS_OF_UTC8 = as_of
    CODES = [c for c in ALL_CODES if is_code_active(c, as_of)]
    EXPIRED_CODES = [c for c in ALL_CODES if not is_code_active(c, as_of)]
    CODES_COUNT = len(CODES)
    TOTAL_CURIO_WHISTLES = sum(int(c.get("whistles", 0)) for c in CODES)
    TOTAL_LUCASPROUTS = sum(int(c.get("lucasprouts", 0)) for c in CODES)
    TOTAL_DOUGH = sum(int(c.get("dough", 0)) for c in CODES)
    SCHEDULED_CODES = sorted(
        [c for c in CODES if c.get("expires_at") or c.get("expires_iso")],
        key=lambda c: c.get("expires_at") or (c["expires_iso"] + "T23:59:59+08:00"),
    )


refresh_code_metrics(AS_OF_UTC8)


def esc(value: str) -> str:
    return html_lib.escape(str(value), quote=True)


def fmt(text: str) -> str:
    return text.format(
        codes_count=CODES_COUNT,
        neighbors_count=NEIGHBORS_COUNT,
        seasonal_count=SEASONAL_COUNT,
        staff_count=STAFF_COUNT,
        recipes_count=RECIPES_COUNT,
        va_count=VA_COUNT,
        starlight_hat_price=STARLIGHT_HAT_PRICE,
        starry_picks_count=STARRY_PICKS_COUNT,
        starry_picks_total=STARRY_PICKS_TOTAL,
        map_width=MAP_WIDTH,
        map_height=MAP_HEIGHT,
        chunk_load_limit=CHUNK_LOAD_LIMIT,
        flower_families_count=FLOWER_FAMILIES_COUNT,
        quest_chapters_count=QUEST_CHAPTERS_COUNT,
        quest_steps_count=QUEST_STEPS_COUNT,
        build_ideas_count=BUILD_IDEAS_COUNT,
        house_tiers_count=HOUSE_TIERS_COUNT,
        banned_accounts_total=BANNED_ACCOUNTS_TOTAL,
        app_store_rating=APP_STORE_RATING,
        app_store_count=APP_STORE_COUNT,
    )


def asset_ver(rel_path: str) -> str:
    raw = (ROOT / rel_path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:10]


def img_dims(web_path: str) -> tuple[int, int]:
    fp = ROOT / web_path.lstrip("/")
    if not fp.exists():
        raise FileNotFoundError(f"Missing image asset: {fp}")
    with Image.open(fp) as im:
        return im.width, im.height


def fig(web_path: str, alt: str, caption: str = "", eager: bool = False) -> str:
    w, h = img_dims(web_path)
    load_attr = ' fetchpriority="high"' if eager else ' loading="lazy"'
    cap = f"<figcaption>{esc(caption)}</figcaption>" if caption else ""
    return f'<figure><img src="{esc(web_path)}" width="{w}" height="{h}" alt="{esc(alt)}"{load_attr}>{cap}</figure>'


THEME_CSS = f"/assets/petit-planet/theme.css?v={asset_ver('assets/petit-planet/theme.css')}"
HUB_CSS = f"/assets/petit-planet/hub.css?v={asset_ver('assets/petit-planet/hub.css')}"
COPY_JS = f"/assets/petit-planet/codes-copy.js?v={asset_ver('assets/petit-planet/codes-copy.js')}"
FILTER_JS = f"/assets/petit-planet/neighbors-filter.js?v={asset_ver('assets/petit-planet/neighbors-filter.js')}"
RECIPES_JS = f"/assets/petit-planet/recipes-filter.js?v={asset_ver('assets/petit-planet/recipes-filter.js')}"
COUNTDOWN_JS = f"/assets/petit-planet/updates-countdown.js?v={asset_ver('assets/petit-planet/updates-countdown.js')}"
MAP_PLANNER_JS = f"/assets/petit-planet/map-planner.js?v={asset_ver('assets/petit-planet/map-planner.js')}"
QUESTLINE_JS = f"/assets/petit-planet/questline-filter.js?v={asset_ver('assets/petit-planet/questline-filter.js')}"
BUILD_IDEAS_JS = f"/assets/petit-planet/build-ideas-filter.js?v={asset_ver('assets/petit-planet/build-ideas-filter.js')}"
REVIEW_FIT_JS = f"/assets/petit-planet/review-fit.js?v={asset_ver('assets/petit-planet/review-fit.js')}"

PAGE_MAP = {p["slug"]: p for p in DATA["pages"]}


def route_for(slug: str) -> str:
    return f"/petit-planet/{slug}/" if slug else "/petit-planet/"


def render_nav(current_slug: str) -> str:
    out = []
    for item in DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        out.append(f'<a href="{item["href"]}"{cur}>{esc(item["label"])}</a>')
    return "".join(out)


def render_header(current_slug: str) -> str:
    nav = render_nav(current_slug)
    cur_brand = ' aria-current="page"' if current_slug == "" else ""
    planet_svg = (
        '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" aria-hidden="true">'
        '<circle cx="16" cy="16" r="8.5" fill="#f6cf54"/>'
        '<ellipse cx="16" cy="16.5" rx="13.5" ry="4.4" transform="rotate(-20 16 16.5)" stroke="#7dd3fc" stroke-width="2.2"/>'
        '<circle cx="13.2" cy="13.5" r="2" fill="#fff7d6"/>'
        '<circle cx="24.5" cy="8" r="1.4" fill="#fef08a"/>'
        '</svg>'
    )
    return (
        '<header class="pp-header">'
        '<div class="pp-header-inner">'
        f'<a class="brand" href="/petit-planet/"{cur_brand}>'
        f'<span class="planet-mark" aria-hidden="true">{planet_svg}</span>'
        f'<span>Petit Planet<small>{esc(DATA["subtitle"])}</small></span>'
        "</a>"
        f'<nav class="pp-nav" aria-label="Petit Planet">{nav}</nav>'
        f'<details class="pp-mobile-nav"><summary>Menu</summary>{nav}</details>'
        "</div>"
        "</header>"
    )


def render_footer() -> str:
    col1_slugs = ["", "codes", "updates", "neighbors", "tika", "medowlyn", "heyu", "starsea-voyage", "recipes", "materials", "map", "build-ideas", "incline", "snowberry-islet", "galactic-bazaar", "beginner-guide", "questline"]
    col2_slugs = ["loomix-mart", "dough-farming", "flower-breeding", "monetization", "multiplayer", "platforms", "mac", "mods", "review", "hexia-vs-taffeh", "voice-actors", "vs-heartopia", "ja", "ja/codes", "zh-tw/flower-breeding"]

    def ul_links(slugs: list[str]) -> str:
        items = []
        for s in slugs:
            p = PAGE_MAP[s]
            if s == "":
                label = "Petit Planet Hub"
            elif s == "ja":
                label = "日本語攻略（プチプラネット）"
            elif s == "ja/codes":
                label = "日本語：交換コード一覧"
            elif s == "zh-tw/flower-breeding":
                label = "繁體中文：花朵配種攻略"
            else:
                label = fmt(p["h1"]).replace("Petit Planet ", "")
            items.append(f'<li><a href="{route_for(s)}">{esc(label)}</a></li>')
        return "".join(items)

    official_items = "".join(
        f'<li><a href="{esc(o["url"])}" rel="noopener noreferrer" target="_blank">{esc(o["label"])}</a></li>'
        for o in DATA["official_links"]
    )
    return (
        '<footer class="site-footer" data-reg="petit-planet">'
        '<div class="pp-footer-inner">'
        '<div class="pp-footer-grid">'
        '<div class="pp-footer-brand">'
        "<strong>Petit Planet Guides</strong>"
        f"<p>Version 1.0 launch coverage: {CODES_COUNT} active codes, all {NEIGHBORS_COUNT} movable Neighbors, official Starsea Call rates, dough farming, flower breeding, and platform specs.</p>"
        "<p>Independent fan section on Heartopia.Life. Not affiliated with HoYoverse or COGNOSPHERE.</p>"
        "</div>"
        f'<div class="pp-footer-col"><h3>Core Guides</h3><ul>{ul_links(col1_slugs)}</ul></div>'
        f'<div class="pp-footer-col"><h3>Systems &amp; Farming</h3><ul>{ul_links(col2_slugs)}</ul></div>'
        f'<div class="pp-footer-col"><h3>Official Links</h3><ul>{official_items}</ul></div>'
        "</div>"
        '<div class="pp-footer-bottom">'
        f'<span>Updated {esc(DATA["updated"])} · {esc(DATA["version"])}</span>'
        '<nav class="pp-footer-info" aria-label="Petit Planet section information">'
        '<a href="/petit-planet/about/">About</a>'
        '<a href="/petit-planet/contact/">Contact</a>'
        '<a href="/privacy/#petit-planet">Privacy</a>'
        '<a href="/#more-games">More games</a>'
        "</nav>"
        "</div>"
        "</div>"
        "</footer>"
    )


def render_breadcrumb(page: dict) -> tuple[str, dict | None]:
    if page.get("plain") or page["slug"] == "":
        return "", None
    route = route_for(page["slug"])
    h1_text = fmt(page["h1"])
    crumb_html = (
        '<nav class="breadcrumb" aria-label="Breadcrumb">'
        '<a href="/petit-planet/">Petit Planet</a>'
        '<span aria-hidden="true">›</span>'
        f'<span>{esc(h1_text)}</span>'
        "</nav>"
    )
    crumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Petit Planet", "item": f"{SITE}/petit-planet/"},
            {"@type": "ListItem", "position": 2, "name": h1_text, "item": f"{SITE}{route}"},
        ],
    }
    return crumb_html, crumb_ld


def render_related(slugs: list[str], lang: str = "en") -> str:
    cards = []
    for s in slugs:
        p = PAGE_MAP[s]
        title = "Petit Planet Hub & All Guides" if s == "" else fmt(p["h1"])
        desc = fmt(p["description"])
        cards.append(
            f'<a class="related-card" href="{route_for(s)}">'
            f"<strong>{esc(title)}</strong>"
            f"<span>{esc(desc)}</span>"
            "</a>"
        )
    if lang == "ja":
        heading = "関連ガイド（日本語・英語詳細データベース）"
    elif lang == "zh-Hant":
        heading = "相關攻略與英語詳細資料庫"
    else:
        heading = "More Petit Planet Guides"
    return (
        '<section class="related-box">'
        f"<h2>{esc(heading)}</h2>"
        f'<div class="related-grid">{"".join(cards)}</div>'
        "</section>"
    )


def render_faq(faqs: list[tuple[str, str]], url: str, lang: str = "en") -> tuple[str, dict]:
    items = "".join(
        f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>"
        for q, a in faqs
    )
    if lang == "ja":
        heading = "よくある質問（FAQ）"
    elif lang == "zh-Hant":
        heading = "常見問題（FAQ）"
    else:
        heading = "Frequently Asked Questions"
    html = f'<section id="faq"><h2>{esc(heading)}</h2><div class="faq-list">{items}</div></section>'
    ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "@id": f"{url}#faq",
        "url": url,
        "inLanguage": lang,
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faqs
        ],
    }
    return html, ld


def render_toc(items: list[tuple[str, str]], aria_label: str = "On this page") -> str:
    links = "".join(f'<a href="#{hid}">{esc(label)}</a>' for hid, label in items)
    return f'<nav class="toc" aria-label="{esc(aria_label)}">{links}</nav>'


def render_tool_strip(label: str, links: list[tuple[str, str, bool]]) -> str:
    pills = "".join(
        f'<a class="pp-tool-pill{" is-primary" if primary else ""}" href="{esc(href)}">{esc(text)}</a>'
        for text, href, primary in links
    )
    return (
        f'<div class="pp-tool-strip" role="region" aria-label="{esc(label)}">'
        f'<span class="pp-tool-strip-label">{esc(label)}</span>'
        f'{pills}'
        "</div>"
    )


# ---------------------------------------------------------------------------
# Page bodies
# ---------------------------------------------------------------------------

def build_hub() -> tuple[str, list[tuple[str, str]], list[str]]:
    w_hero, h_hero = img_dims("/assets/petit-planet/planet.webp")
    cards_html = []
    for c in DATA["hub_cards"]:
        cw, ch = img_dims(c["thumb"])
        cards_html.append(
            f'<a class="task-card" href="{esc(c["href"])}">'
            f'<img class="task-card-thumb" src="{esc(c["thumb"])}" width="{cw}" height="{ch}" alt="{esc(c["alt"])}" loading="lazy">'
            '<div class="task-card-body">'
            f'<span class="task-card-kicker">{esc(c["kicker"])}</span>'
            f'<h3>{esc(fmt(c["title"]))}</h3>'
            f'<p>{esc(fmt(c["summary"]))}</p>'
            "</div></a>"
        )

    top_codes = "".join(
        f'<li><span class="code-pill">{esc(c["code"])}</span><span>{esc(c["reward"])}</span></li>'
        for c in CODES[:4]
    )
    seasonal_minis = "".join(
        f'<a class="neighbor-mini" href="{("/petit-planet/" + esc(n["slug"]) + "/") if n["slug"] in ("medowlyn", "heyu") else "/petit-planet/neighbors/?group=seasonal#" + esc(n["slug"])}">'
        f'<img src="{esc(n["avatar"])}" width="34" height="34" alt="{esc(n["name"])} official portrait" loading="lazy">'
        f'<span>{esc(n["name"])} ({esc(n["role"])})</span></a>'
        for n in SEASONAL_NEIGHBORS
    )

    faqs = [
        ("Is Petit Planet out now?", "Yes. Petit Planet launched globally on December 4, 2026 for Windows PC (HoYoPlay, Epic Games Store, and Google Play Games PC), iOS, and Android. Nintendo Switch 2 is planned for 2027."),
        ("Is Petit Planet free to play or a gacha game?", "Petit Planet is free to play with a cosmetic-only gacha system called Starsea Call for outfits and furniture. All 10 movable Neighbors and their stories are free to unlock through gameplay."),
        ("How big is the Petit Planet download on PC and mobile?", "PC requires about 18 GB of free storage (SSD recommended). Mobile installs require roughly 10 GB on iOS and 12 GB on Android."),
        ("Is Petit Planet on Nintendo Switch 1, PS5, or Steam Deck?", "Nintendo Switch 1, PS5, and Xbox have no announced versions. Nintendo Switch 2 is scheduled for 2027. Steam Deck has no native Steam or Linux build and Version 1.0 has no native controller support; community players use unofficial Proton setups with keyboard/mouse mapping."),
        ("Does Petit Planet have offline mode or autosave?", "Petit Planet requires an active internet connection and uses server-side cloud autosave tied to your HoYoverse account. There is no offline single-player mode."),
        ("What time is the Petit Planet daily reset?", f"Daily reset occurs at 06:00 server time across all {len(SERVERS)} independent servers ({SERVER_RESET_FAQ_TEXT}). Asia and TW,HK,MO remain separate servers with no transfers."),
        ("How many Neighbors can live on your planet?", "Version 1.0 features 10 movable Neighbors (7 permanent and 3 Season of Snowfall limited) plus 5 stationary coordinators. You expand planet housing slots by upgrading the Luca Arbor at Lv. 17, Lv. 24, and Lv. 28."),
        ("Did Final Beta progress carry over to launch?", "No. Final Beta closed on October 19, 2026 as a data-wipe test. Only players who completed the pre-closure feedback survey could retain Nalo's memories; decorated planets and inventories did not transfer."),
        ("Does Petit Planet support mods or custom blueprints?", f"Petit Planet has no official mod support, and HoYoverse actively enforces account bans against client mods, scripts, and unauthorized plug-ins ({BANNED_ACCOUNTS_TOTAL} accounts penalized in Dec 2026). For safe customization, use in-game Planetmaker, Decorating Skill Lv. 4–5 Blueprint Codes, and browser map planners."),
    ]
    faq_html, _ = render_faq(faqs, f"{SITE}/petit-planet/")

    hero_codes = "".join(
        f'<a class="hub-mini-code-row" href="/petit-planet/codes/">'
        f'<span class="code-pill">{esc(c["code"])}</span>'
        f'<span>{esc(c["reward"])}</span></a>'
        for c in CODES[:2]
    )
    hero_seasonal = "".join(
        f'<a class="hub-mini-avatar-link" href="{("/petit-planet/" + esc(n["slug"]) + "/") if n["slug"] in ("medowlyn", "heyu") else "/petit-planet/neighbors/?group=seasonal#" + esc(n["slug"])}">'
        f'<img src="{esc(n["avatar"])}" width="24" height="24" alt="{esc(n["name"])}">'
        f'<span>{esc(n["name"])}</span></a>'
        for n in SEASONAL_NEIGHBORS
    )

    hub_tool_strip = render_tool_strip(
        "Jump straight to pre-filtered tools:",
        [
            ("90-Plot 4-Chunk Farm Planner →", "/petit-planet/map/?preset=four-chunk-farm#planner-tool", True),
            ("Season of Snowfall Neighbors →", "/petit-planet/neighbors/?group=seasonal", False),
            ("Highest-Strength Recipes →", "/petit-planet/recipes/?sort=strength-desc", False),
            ("Chapter 1 Story Quests →", "/petit-planet/questline/?chapter=ch1", False),
            ("Live Server Reset Timer →", "/petit-planet/updates/?server=america#countdown", False),
        ],
    )

    main_html = f"""
    <section class="hub-hero">
      <div class="hub-hero-copy">
        <p class="hub-status-line">
          <span class="hub-live-badge">Live Now · Dec 4, 2026</span>
          <span>Free-to-Play · PC / iOS / Android · Switch 2 (2027) · Updated {esc(DATA['updated'])}</span>
          <span class="hub-unofficial-tag">Unofficial</span>
        </p>
        <h1>Petit Planet Guide &amp; Wiki</h1>
        <p class="hub-intro">Actionable Version 1.0 guides for HoYoverse's cosmic life sim: copy all {CODES_COUNT} active codes, search all {NEIGHBORS_COUNT} Neighbors and loved gifts, check official Starsea Call rates, and plan your planet.</p>
        <div class="hub-actions">
          <a class="btn-primary" href="/petit-planet/codes/">Copy {CODES_COUNT} Active Codes →</a>
          <a class="btn-secondary" href="/petit-planet/neighbors/">All {NEIGHBORS_COUNT} Neighbors</a>
          <a class="btn-secondary" href="/petit-planet/monetization/">Gacha Rates</a>
        </div>
      </div>
      <div class="hub-spotlight">
        <figure class="hub-art">
          <img src="/assets/petit-planet/planet.webp" width="{w_hero}" height="{h_hero}" alt="Petit Planet player crossing a wooden garden bridge beside a home and flowering trees" fetchpriority="high">
        </figure>
        <div class="hub-live-preview" aria-label="Live Version 1.0 data preview">
          <div>
            <span class="hub-preview-col-label">Top Active Codes ({CODES_COUNT} Live)</span>
            <div class="hub-mini-codes">{hero_codes}</div>
          </div>
          <div>
            <span class="hub-preview-col-label">Season of Snowfall (Until Feb 22)</span>
            <div class="hub-mini-avatars">{hero_seasonal}</div>
          </div>
        </div>
      </div>
    </section>

    <section class="hub-section">
      <div class="hub-section-head">
        <h2>Core Petit Planet Guides</h2>
        <p>Start with the most-searched Version 1.0 tasks below.</p>
      </div>
      <div class="task-cards" aria-label="Core Petit Planet guides">
        {"".join(cards_html)}
      </div>
      {hub_tool_strip}
    </section>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section class="preview-band">
      <div class="preview-panel">
        <h2>Latest Active Codes ({CODES_COUNT} Live)</h2>
        <p>Redeem via Phone → Settings → Account → Redemption Code or on the <a href="https://planet.hoyoverse.com/redeem" rel="noopener noreferrer" target="_blank">official Petit Planet redemption site</a>.</p>
        <ul class="preview-codes">{top_codes}</ul>
        <a class="btn-primary" href="/petit-planet/codes/">View &amp; Copy All {CODES_COUNT} Codes →</a>
      </div>
      <div class="preview-panel accent">
        <h2>Season of Snowfall ({SEASONAL_COUNT} Limited Neighbors)</h2>
        <p>Active through <strong>February 22, 2027 (UTC+8)</strong>. Meet each seasonal Neighbor twice in the Starsea and reach <strong>Bond Lv. 2</strong> before the planet drifts away:</p>
        <div class="neighbor-strip">{seasonal_minis}</div>
        <a class="btn-secondary" href="/petit-planet/neighbors/?group=seasonal">Filter All 3 Seasonal Neighbors →</a>
      </div>
    </section>

    <section class="hub-section" id="section-2">
      <div class="hub-section-head">
        <h2>All Petit Planet Guides by Topic</h2>
        <p>Every guide in this section is linked directly below.</p>
      </div>
      <div class="dir-grid">
        <div class="dir-card">
          <h3>Start, Building &amp; Winter Event</h3>
          <p>Day-one priorities, starter galaxy choice, inclines, and Season of Snowfall puzzles.</p>
          <ul>
            <li><a href="/petit-planet/hexia-vs-taffeh/">Hexia vs Taffeh Starter Galaxy</a></li>
            <li><a href="/petit-planet/beginner-guide/">Beginner Guide, Map &amp; 06:00 Reset</a></li>
            <li><a href="/petit-planet/questline/">Main Questline, Story Memos &amp; Unlocks ({QUEST_STEPS_COUNT})</a></li>
            <li><a href="/petit-planet/starsea-voyage/">Starsea Voyage: Unlock, Encounter Islets &amp; Companions</a></li>
            <li><a href="/petit-planet/map/">Planet Map Size, Area Load Planner &amp; Layout Ideas</a></li>
            <li><a href="/petit-planet/build-ideas/">Build Ideas, Entrance Design, House Upgrades &amp; Tours ({BUILD_IDEAS_COUNT})</a></li>
            <li><a href="/petit-planet/incline/">Incline &amp; Ramp Unlock (Luca Arbor Lv. 13)</a></li>
            <li><a href="/petit-planet/snowberry-islet/">Snowberry Islet &amp; Blueberry Puzzle</a></li>
            <li><a href="/petit-planet/updates/">Updates, Live Countdown &amp; Patch Notes</a></li>
            <li><a href="/petit-planet/codes/">Active Codes &amp; Web Redeem ({CODES_COUNT})</a></li>
          </ul>
        </div>
        <div class="dir-card">
          <h3>Neighbors, Recipes &amp; Gathering</h3>
          <p>Full Neighbor roster, searchable recipes, rare materials, and hybrid flowers.</p>
          <ul>
            <li><a href="/petit-planet/neighbors/">All {NEIGHBORS_COUNT} Neighbors, Gifts &amp; Slot Limits</a></li>
            <li><a href="/petit-planet/medowlyn/">Medowlyn Guide: Cloudslumber Islet, Drifting Plushie &amp; Gifts</a></li>
            <li><a href="/petit-planet/heyu/">Heyu (Hayu) Guide: Home of Yesteryear, Winter Plum &amp; Gifts</a></li>
            <li><a href="/petit-planet/tika/">Tika Guide: Fruit-Laden Islet, Missing Shears &amp; Gifts</a></li>
            <li><a href="/petit-planet/voice-actors/">English &amp; Japanese Voice Actors ({VA_COUNT} Cast)</a></li>
            <li><a href="/petit-planet/recipes/">Cooking Recipes &amp; Cookware ({RECIPES_COUNT} Dishes)</a></li>
            <li><a href="/petit-planet/materials/">Rare Materials (Wood, Sap &amp; Meteorite Ore)</a></li>
            <li><a href="/petit-planet/loomix-mart/">Loomix Mart, Starlight Parade Hat &amp; Footprints</a></li>
            <li><a href="/petit-planet/dough-farming/">Dough Farming &amp; Glenn's Goods Hot Picks</a></li>
            <li><a href="/petit-planet/flower-breeding/">Flower Breeding &amp; Rare Hybrid Layouts</a></li>
          </ul>
        </div>
        <div class="dir-card">
          <h3>Social Hub, Platforms &amp; Economy</h3>
          <p>Galactic Bazaar NPCs, device specs, co-op rules, cosmetic gacha odds, and comparisons.</p>
          <ul>
            <li><a href="/petit-planet/galactic-bazaar/">Galactic Bazaar: Goodman, Aleo &amp; Wheel</a></li>
            <li><a href="/petit-planet/multiplayer/">Multiplayer, Star Codes &amp; Co-Op Rules</a></li>
            <li><a href="/petit-planet/monetization/">Starsea Call Gacha Rates &amp; Travel Pass</a></li>
            <li><a href="/petit-planet/platforms/">Platforms, 18 GB PC Specs &amp; Switch 2</a></li>
            <li><a href="/petit-planet/mac/">Play on Mac? macOS Status &amp; Workarounds</a></li>
            <li><a href="/petit-planet/mods/">Mods Policy, Fair Play Ban Risks &amp; Safe Tools</a></li>
            <li><a href="/petit-planet/review/">Version 1.0 Review: Worth Playing, Pros &amp; Cons</a></li>
            <li><a href="/petit-planet/vs-heartopia/">Petit Planet vs Heartopia Comparison</a></li>
            <li><a href="/petit-planet/ja/" lang="ja">日本語攻略まとめ（プチプラネット）</a></li>
            <li><a href="/petit-planet/ja/codes/" lang="ja">日本語：交換コード一覧・入力方法（{CODES_COUNT}件）</a></li>
            <li><a href="/petit-planet/zh-tw/flower-breeding/" lang="zh-Hant">繁體中文：星布谷地花朵配種與雜交配方表（{FLOWER_FAMILIES_COUNT}花系）</a></li>
          </ul>
        </div>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section class="hub-section">
      <h2>Latest Version 1.0 Updates</h2>
      <ul class="updates-list">
        <li><span class="updates-date">2027-01-01</span><span>Expanded our searchable <a href="/petit-planet/recipes/">Cooking Recipes database to {RECIPES_COUNT} verified dishes</a>—adding <a href="/petit-planet/recipes/#mille-feuille-cabbage-pot">Mille-Feuille Cabbage Pot</a> (Chef Lv. 6 Pot), <a href="/petit-planet/recipes/#seasonal-veggie-bbq-party">Seasonal Veggie BBQ Party</a> (Chef Lv. 8 Banquet Oven), <a href="/petit-planet/recipes/#granny-s-veggie-fried-rice">Granny's Veggie Fried Rice</a> (Yunguo Loved Gift), full Chef Lv. 1–8 Banquet unlock rules, 15 more high-demand dishes, and a zero-storage shareable filter link; archived expired Dec 31 codes (<code>PEPXMAS1225</code>, <code>QB6TGE3Q4R4V</code>) and added New Year code <code>9ANAGW395R5Z</code> (60 Lucasprouts, through Feb 14) on <a href="/petit-planet/codes/">Codes ({CODES_COUNT} active)</a> and <a href="/petit-planet/ja/codes/" lang="ja">日本語交換コード</a>.</span></li>
        <li><span class="updates-date">2026-12-30</span><span>Launched two dedicated Season of Snowfall Neighbor guides—<a href="/petit-planet/medowlyn/">Medowlyn (Cloudslumber Islet, The Drifting Plushie, furniture wishes, Wildgrass/Cloudlet Cookies &amp; Plushie Exchange)</a> and <a href="/petit-planet/heyu/">Heyu / Hayu (Home of Yesteryear Islet, beach lounger move-in, Winter Plum decor, Di San Xian &amp; voyage perks)</a>—wired one-click <code>?preset=</code>, <code>?group=</code>, <code>?cookware=</code>, <code>?chapter=</code>, and <code>?server=</code> tool links across the section, and added verified Version 1.0 screenshots to our About and Contact pages.</span></li>
        <li><span class="updates-date">2026-12-30</span><span>Published three new Version 1.0 guides: <a href="/petit-planet/build-ideas/">Build Ideas, Entrance Design &amp; Island Tours</a> ({BUILD_IDEAS_COUNT} filterable blueprints, {HOUSE_TIERS_COUNT}-tier house upgrade calculator, Decorating Skill Lv. 4–5 Blueprint imports, and Star Code tours), <a href="/petit-planet/mods/">Mods Policy &amp; Ban Risks</a> ({BANNED_ACCOUNTS_TOTAL} penalized accounts across Dec 16, Dec 24 &amp; Dec 30 notices + safe design alternatives), and our <a href="/petit-planet/review/">2026 Petit Planet Review</a> ({APP_STORE_RATING}/5 App Store rating across {APP_STORE_COUNT:,} reviews, 7-category scores, and fit checker); updated <a href="/petit-planet/updates/">Updates</a> following the Dec 28 Starry Surprise Day wrap-up and aligned <a href="/petit-planet/vs-heartopia/">vs Heartopia</a> planet grid specs to {MAP_WIDTH}×{MAP_HEIGHT}.</span></li>
        <li><span class="updates-date">2026-12-27</span><span>Published our <a href="/petit-planet/questline/">Petit Planet Questline &amp; Story Memos guide</a> mapping all {QUEST_CHAPTERS_COUNT} main chapters ({QUEST_STEPS_COUNT} sequential quests from <em>When the Planet Was Born</em> through <em>When the Planet Flourishes</em>), searchable chapter filters, Luca Arbor Lv. 1–40 unlocks (35–{FARM_PLOTS_MAX} farm plots and neighbor slots), and stuck-quest fixes for <em>A Prettier Home</em> (350 Home Rating), Glenn's top-price furniture task, and Lv. 23 terraforming; updated <a href="/petit-planet/dough-farming/#glenn-hot-pick">Dough Farming</a> with exact Glenn dialogue steps.</span></li>
        <li><span class="updates-date">2026-12-26</span><span>Added two late-December codes (<code>PEPXMAS1225</code> and <code>QB6TGE3Q4R4V</code>, both expired Dec 31 UTC+8; previously 17 live codes) and launched a dedicated Japanese <a href="/petit-planet/ja/codes/" lang="ja">プチプラネット交換コード一覧・入力方法</a> page; expanded <a href="/petit-planet/flower-breeding/">Flower Breeding</a> to all {FLOWER_FAMILIES_COUNT} flower families (adding 8 complete Starsea &amp; starter chains, 2×2 layouts, and daily spawn caps) alongside a Traditional Chinese <a href="/petit-planet/zh-tw/flower-breeding/" lang="zh-Hant">星布谷地花朵配種與雜交配方表</a> guide.</span></li>
        <li><span class="updates-date">2026-12-25</span><span>Published our <a href="/petit-planet/map/">Petit Planet Map Size, Planner &amp; Layout Ideas guide</a> featuring an interactive <strong>{CHUNK_LOAD_LIMIT:,} Area Load &amp; Farm Grid Planner</strong> (Luca Arbor Lv. 1–40 farm cap {FARM_PLOTS_BASE}–{FARM_PLOTS_MAX} plots), community-measured {MAP_WIDTH}×{MAP_HEIGHT} planet dimensions, all {len(MAP_FOOTPRINTS)} landmark/building footprints, Lv. 23 cliff/waterfall rules, and 4 layout blueprints; updated <a href="/petit-planet/beginner-guide/#planet-maker">Beginner Guide</a> cliff cap notes to Layer {MAX_TOTAL_LAYER} ({MAX_CLIFF_LAYERS} layers above ground) and linked ramp footprints from <a href="/petit-planet/incline/#placement">Incline</a>.</span></li>
        <li><span class="updates-date">2026-12-23</span><span>Published our <a href="/petit-planet/loomix-mart/">Loomix Mart &amp; Starlight Parade Hat guide</a> with the full {STARRY_PICKS_COUNT}-item <strong>Starry Surprise Picks</strong> Footprints price table (<strong>Starlight Parade Hat {STARLIGHT_HAT_PRICE:,}</strong>, {STARLIGHT_OUTFIT_COUNT}-piece outfit {STARLIGHT_OUTFIT_TOTAL:,}, full buyout {STARRY_PICKS_TOTAL:,} until Dec 28), <strong>Star Anchor</strong> daily limits ({STAR_ANCHOR_PRICES[0]}/{STAR_ANCHOR_PRICES[1]}/{STAR_ANCHOR_PRICES[2]} = {STAR_ANCHOR_DAILY_TOTAL}), and Footprints farming tips; corrected fixed holiday stock notes on <a href="/petit-planet/updates/#starry-surprise">Updates</a> and added Sold Out neighbor outfit warnings on <a href="/petit-planet/neighbors/#neighbor-outfits">Neighbors</a>.</span></li>
        <li><span class="updates-date">2026-12-22</span><span>Added a live 4-server <a href="/petit-planet/updates/#countdown">Update &amp; Reset Countdown tracker</a> (America, Europe, Asia, TW/HK/MO) covering all 8 official deadlines, clarified <strong>Version 1.1 &amp; update cycle status</strong>, and logged the <strong>Dec 21 Neighbor hangout hotfix</strong>; expanded our searchable <a href="/petit-planet/recipes/">Cooking Recipes database to 52 verified dishes</a>—adding <a href="/petit-planet/recipes/#pitaya-berry-bowl">Pitaya Berry Bowl</a> (Chef Lv. 7 Pot), <a href="/petit-planet/recipes/#berry-bloom-milk">Berry Bloom Milk</a> (Chef Lv. 6 Blender), <a href="/petit-planet/recipes/#spicy-smashatouille-rice">Spicy Smashatouille Rice</a> (Chef Lv. 6 Pot), <a href="/petit-planet/recipes/#seafood-clay-pot-rice">Seafood Clay Pot Rice</a> (Chef Lv. 4 Oven), and 6 additional high-demand dishes.</span></li>
        <li><span class="updates-date">2026-12-21</span><span>Published the dedicated <a href="/petit-planet/tika/">Tika Neighbor guide</a> (Taffeh Zone T31 Fruit-Laden Islet unlock, <em>Search for the Missing Shears!</em> beach location, furniture quest, Bond Lv. 4 weeding skill, and JP VA) and <a href="/petit-planet/mac/">Petit Planet on Mac guide</a> (native macOS/App Store status, Apple Silicon vs Intel comparison, PlayCover crash notes, and Fair Play account rules); added <strong>Fruit Fiesta Donut</strong> to our <a href="/petit-planet/recipes/">Cooking Recipes database (42 dishes)</a> and updated <a href="/petit-planet/platforms/#mac">Platforms</a> with macOS status.</span></li>
        <li><span class="updates-date">2026-12-20</span><span>Published the full <a href="/petit-planet/starsea-voyage/">Starsea Voyage &amp; Encounter Islets guide</a> (Heyu, Medowlyn, and Rebella seasonal islets, 2-companion perks, and depletion) and a dedicated <a href="/petit-planet/ja/" lang="ja">日本語攻略まとめ（プチプラネット）</a>; expanded <a href="/petit-planet/recipes/">Cooking Recipes to 41 dishes</a> (adding Simmered Fish and Bamboo Soup and Carrot and Meat Stew) and added <a href="/petit-planet/neighbors/#neighbor-outfits">Neighbor Outfit gifting steps</a> plus corrected Likes/Dislikes across all {NEIGHBORS_COUNT} Neighbors.</span></li>
        <li><span class="updates-date">2026-12-18</span><span>Launched our <a href="/petit-planet/updates/">Updates &amp; Patch Notes hub</a> tracking <strong>Jingle! It's Starry Surprise Day!</strong> (Dec 16–28) and Dec 14–17 hotfixes (including Planetmaker <em>Repair Damaged Terrain</em>); expanded <a href="/petit-planet/beginner-guide/#gameplay-loop">core gameplay &amp; Lv. 23 terraforming</a>, <a href="/petit-planet/neighbors/#bazaar-characters">Galactic Bazaar characters</a>, <a href="/petit-planet/multiplayer/#best-friend">Best Friend Ceremony</a>, and <a href="/petit-planet/materials/#frostpine-wood">Frostpine Wood &amp; Dreamcrown crops</a>.</span></li>
        <li><span class="updates-date">2026-12-18</span><span>Added six new guides covering <a href="/petit-planet/incline/">Incline crafting</a>, <a href="/petit-planet/snowberry-islet/">Snowberry Islet Blueberry Puzzle</a>, <a href="/petit-planet/galactic-bazaar/">Galactic Bazaar NPCs</a>, <a href="/petit-planet/recipes/">Cooking Recipes</a>, <a href="/petit-planet/materials/">Rare Materials</a>, and <a href="/petit-planet/voice-actors/">Voice Actors</a>; archived expired code <code>8BPTGJZNWM8Z</code>.</span></li>
        <li><span class="updates-date">2026-12-16</span><span>Published Version 1.0 guides across Neighbors, official Starsea Call probability tables, Dough farming, and flower breeding.</span></li>
        <li><span class="updates-date">2026-12-11</span><span><strong>Season of Snowfall</strong> launched with 3 limited Neighbors (Rebella, Medowlyn, Heyu) and Solo/Duo Travel Pass tiers running until Feb 22, 2027 (UTC+8).</span></li>
        <li><span class="updates-date">2026-12-04</span><span>Global launch on PC (HoYoPlay, Epic Games Store, Google Play Games PC), iOS, and Android. Check <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">planet.hoyoverse.com</a> for official notices.</span></li>
      </ul>
    </section>

    <section class="hub-section" id="beta-progress">
      <h2>Returning from Final Beta?</h2>
      <p class="pp-prose">Final Beta ended on October 19, 2026 (10:00 UTC+8) as a full data-wipe test. Decorated planets, items, and progression did not carry over into Version 1.0; only accounts that submitted the pre-closure survey kept Nalo's memories. Start fresh on your launch server and verify you pick the same regional server as your friends before inviting them via <a href="/petit-planet/multiplayer/">YooHoo multiplayer</a>.</p>
    </section>

    {faq_html}
    <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
    """
    return main_html, faqs, []


def build_codes() -> tuple[str, list[tuple[str, str]], list[str]]:
    rows = "".join(
        f'<tr>'
        f'<td><span class="code-pill">{esc(c["code"])}</span></td>'
        f'<td><button type="button" class="copy-btn" data-copy-code="{esc(c["code"])}">Copy</button></td>'
        f'<td>{esc(c["reward"])}</td>'
        f'<td>{esc(c["expiry"])}</td>'
        f'<td>{esc(c["added"])}</td>'
        f"</tr>"
        for c in CODES
    )
    if SCHEDULED_CODES:
        first_exp = SCHEDULED_CODES[0]
        next_exp_note = (
            f' while {SCHEDULED_CODES[1]["code"]} ({SCHEDULED_CODES[1]["reward"]}) is scheduled for {SCHEDULED_CODES[1]["expiry"]}'
            if len(SCHEDULED_CODES) > 1 else ""
        )
        expiry_faq_answer = f'{first_exp["code"]} ({first_exp["reward"]}) is scheduled to expire first on {first_exp["expiry"]}{next_exp_note}.'
        first_exp_inline = f', and grab <strong>{esc(first_exp["code"])}</strong> before {esc(first_exp["expiry"])}'
        scheduled_items = "".join(
            f'<li><strong>{esc(c["code"])}</strong> ({esc(c["reward"])}) — scheduled to expire {esc(c["expiry"])}.</li>'
            for c in SCHEDULED_CODES
        )
    else:
        expiry_faq_answer = "None of the currently listed active codes have an announced expiration date yet; redeem them in-game promptly."
        first_exp_inline = ""
        scheduled_items = "<li>No currently listed active code has an announced expiration timestamp.</li>"
    whistle_codes = [c["code"] for c in CODES if int(c.get("whistles", 0)) > 0]
    whistle_lead = " and ".join(f'<strong>{esc(code)}</strong>' for code in whistle_codes)
    whistle_summary = (
        f' Redeem {whistle_lead} first for {TOTAL_CURIO_WHISTLES} free Curio Sea Whistles'
        if whistle_codes else ""
    )
    expired_rows = "".join(
        f'<tr><td><span class="code-pill">{esc(c["code"])}</span></td>'
        f'<td>{esc(c["reward"])}</td>'
        f'<td>{esc(c["expiry"])}</td>'
        f'<td>Expired</td></tr>'
        for c in EXPIRED_CODES
    )
    expired_block = (
        '<h3>Recently Expired Codes</h3>'
        '<div class="table-wrap"><table>'
        '<thead><tr><th>Code</th><th>Former Reward</th><th>Expired</th><th>Status</th></tr></thead>'
        f'<tbody>{expired_rows}</tbody></table></div>'
        if EXPIRED_CODES else ""
    )
    faqs = [
        ("Why does the redemption website say no character was found?", "You must launch Petit Planet, select your regional server, and finish creating your character before redeeming codes on the web portal."),
        ("Where do redeemed Petit Planet code rewards appear?", "All redeemed Curio Sea Whistles, Lucasprouts, Quartz, Dough, and materials arrive inside your in-game PuffPost Box mail."),
        ("Which code expires first?", expiry_faq_answer),
    ]
    body = f"""
    <div class="answer-box">
      <strong>{CODES_COUNT} active codes</strong> · checked {esc(DATA['updated'])} for Version 1.0 (totaling {TOTAL_CURIO_WHISTLES} Curio Sea Whistles, {TOTAL_LUCASPROUTS} Lucasprouts, and {TOTAL_DOUGH:,} Dough).{whistle_summary}{first_exp_inline}. Looking for Japanese steps? Open <a href="/petit-planet/ja/codes/" lang="ja">プチプラネット交換コード一覧・入力方法</a>.
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Code</th><th>Copy</th><th>Reward</th><th>Expiry</th><th>Added</th></tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
    </div>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="how-to-redeem">
      <h2>How to Redeem Petit Planet Codes</h2>
      <p class="pp-prose">Use either the in-game phone menu or HoYoverse's official redemption portal. Both deliver items directly to your in-game PuffPost Box.</p>
      <h3>Method 1: Redeem In-Game (PC, iOS &amp; Android)</h3>
      <ol class="quick-steps">
        <li>Open your in-game <strong>Phone</strong> (press <code>ESC</code> on PC or tap the phone icon on mobile).</li>
        <li>Select <strong>Settings</strong> (gear icon) on the bottom toolbar.</li>
        <li>Open the <strong>Account</strong> tab on the right side of the settings menu.</li>
        <li>Select <strong>Redeem</strong> next to Redemption Code, paste a code from the table above, and confirm.</li>
        <li>Open your <strong>PuffPost Box</strong> mail to claim your whistles, Lucasprouts, Quartz, and Dough.</li>
      </ol>
      {fig('/assets/petit-planet/store-ui/redeem-portal.webp', 'Official Petit Planet web code redemption portal with Server, Character Name, Redemption Code, and Confirm Redemption fields', 'Official web portal at planet.hoyoverse.com/redeem: select your exact server, wait for your character name to load, and paste a code.', eager=True)}

      <h3>Method 2: Official Redemption Website</h3>
      <ol class="quick-steps">
        <li>Open the <a href="https://planet.hoyoverse.com/redeem" rel="noopener noreferrer" target="_blank">official Petit Planet code redemption website</a>.</li>
        <li>Sign in with your HoYoverse Account and pick your exact regional server ({esc(SERVER_NAMES_TEXT)}) and character name.</li>
        <li>Paste a code, click <strong>Confirm Redemption</strong>, and collect the reward from PuffPost Box in-game.</li>
      </ol>
      {fig('/assets/petit-planet/store-ui/seven-cups-whistles.webp', 'Official Seven Cups of Tea Beneath the Boughs check-in notice showing 10 free Curio Sea Whistles', 'Alongside launch codes, the official Seven Cups of Tea 7-day check-in event grants 10 additional free Curio Sea Whistles.')}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="expired">
      <h2>Expired Codes &amp; Upcoming Deadlines</h2>
      <p class="pp-prose">All {CODES_COUNT} listed Version 1.0 promotional codes remain active as of {esc(DATA['updated'])} based on launch announcements and tracker listings (redeem in-game to confirm regional eligibility). Watch these {len(SCHEDULED_CODES)} tracked expiration windows (UTC+8) or track live local timers in our <a href="/petit-planet/updates/?server=america#countdown">Update &amp; Reset Countdown tool</a>:</p>
      <ul>
        {scheduled_items}
      </ul>
      {expired_block}
    </section>

    <section id="where-posted">
      <h2>Where New Petit Planet Codes Drop</h2>
      <p class="pp-prose">HoYoverse releases new codes during version livestreams, seasonal event kickoffs (such as Season of Snowfall), partnered creator drops, and milestones on the <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">official Petit Planet site</a> and official Discord. Pair free pulls with our <a href="/petit-planet/monetization/">Starsea Call pity guide</a> and spend early Dough wisely using our <a href="/petit-planet/dough-farming/">Dough farming guide</a>.</p>
    </section>
    """
    return body, faqs, [COPY_JS]


def build_neighbors() -> tuple[str, list[tuple[str, str]], list[str]]:
    rows = []
    for idx, n in enumerate(NEIGHBORS):
        badge_cls = "limited" if n["group"] == "seasonal" else ("starter" if n["group"] == "starter" else "")
        search_blob = (
            f'{n["name"]} {n.get("ja_name", "")} {n["role"]} {n["group_label"]} '
            f'{n["loved_gifts"]} {n["likes"]} {n["dislikes"]} {n["unlock"]} {n.get("encounter_islet", "")}'
        )
        entity_slugs = {"tika": "Full Tika guide", "medowlyn": "Full Medowlyn guide", "heyu": "Full Heyu guide"}
        name_html = f'<a href="/petit-planet/{esc(n["slug"])}/">{esc(n["name"])}</a>' if n["slug"] in entity_slugs else esc(n["name"])
        unlock_extra = f' <a href="/petit-planet/{esc(n["slug"])}/">{entity_slugs[n["slug"]]}</a>' if n["slug"] in entity_slugs else ""
        rows.append(
            f'<tr id="{esc(n["slug"])}" data-neighbor-row="1" data-order="{idx}" data-name="{esc(n["name"])}" data-group="{esc(n["group"])}" data-search="{esc(search_blob)}">'
            f'<td><div class="avatar-cell">'
            f'<img src="{esc(n["avatar"])}" width="52" height="52" alt="{esc(n["name"])} ({esc(n["role"])}) official portrait" loading="lazy">'
            f'<div><span class="avatar-name">{name_html}</span><span class="avatar-role">{esc(n["role"])}</span></div>'
            f"</div></td>"
            f'<td><span class="tag {badge_cls}">{esc(n["group_label"])}</span></td>'
            f'<td>{esc(n["unlock"])}{unlock_extra}</td>'
            f'<td><strong>Loved:</strong> {esc(n["loved_gifts"])}<br><small><strong>Likes:</strong> {esc(n["likes"])}</small><br><small><strong>Avoid:</strong> {esc(n["dislikes"])}</small></td>'
            f"</tr>"
        )
    staff_rows = "".join(
        f'<tr id="{esc(s["name"].lower())}"><td><strong>{esc(s["name"])}</strong></td><td>{esc(s["role"])}</td><td>{esc(s["function"])}</td></tr>'
        for s in STAFF_NPCS
    )
    bazaar_rows = "".join(
        f'<tr id="char-{esc(b["slug"])}"><td><strong>{esc(b["name"])}</strong></td><td>{esc(b["role"])}</td><td>{esc(b["location"])}</td><td>{esc(b["function"])}</td></tr>'
        for b in BAZAAR_NPCS
    )
    toc = render_toc([
        ("roster", f"All {NEIGHBORS_COUNT} Neighbors"),
        ("unlock", "How to Invite Neighbors"),
        ("neighbor-outfits", "Change Neighbor Clothes"),
        ("limits", "Slot Limits & Luca Arbor"),
        ("staff", f"{STAFF_COUNT} Coordinator NPCs"),
        ("bazaar-characters", f"{BAZAAR_COUNT} Bazaar & AI Characters"),
        ("character-customization", "Player Avatar Customization"),
        ("gifting", "Daily Gifting Tips"),
    ])
    faqs = [
        ("How many Neighbors can live on your planet in Petit Planet?", "Version 1.0 includes 10 movable Neighbors (7 permanent and 3 Season of Snowfall limited). You expand your planet's housing capacity by upgrading the Luca Arbor at Lv. 17, Lv. 24, and Lv. 28."),
        ("Can you evict or replace a Neighbor after they move in?", "No. Petit Planet currently has no option to make a settled Neighbor move out, so save open slots for priority Neighbors—especially the three Season of Snowfall limited characters before February 22, 2027."),
        ("How many gifts can you give a Neighbor each day?", "You can give each Neighbor one accepted gift per day. If you offer a disliked item (for example, a meat dish to Heyu or seafood to Medowlyn), they politely hand it back without spending your daily gift turn. Check Expand Preference List before gifting."),
        ("How do you change a Neighbor's clothes in Petit Planet?", "Raise that Neighbor to Bond Lv. 5, visit the green Neighbor Wardrobe kiosk inside Glenn's Goods to trade spare personal clothes for Neighbor Outfit Tokens, buy a neighbor-sized outfit you already own personally, then gift it via Got a sec? -> Please accept this gift! -> Clothing or use Suggest Outfit."),
        ("Can you change your player character appearance later in Petit Planet?", "Yes. Avatar creation has no gender lock, and you can edit your hairstyle, eye shape, skin tone, and outfits later through the Dress Up and Appearance menus on your in-game phone, or dye your hair at Nimue's Spell Salon in the Galactic Bazaar."),
    ]
    body = f"""
    <div class="answer-box">
      Petit Planet Version 1.0 has <strong>{NEIGHBORS_COUNT} movable Neighbors</strong> (all free, zero gacha lock): 3 starter-path characters, 4 permanent Starsea Voyage characters, and <strong>{SEASONAL_COUNT} Season of Snowfall limited Neighbors</strong> (Rebella, Medowlyn, Heyu) available until February 22, 2027 (UTC+8). Names, roles, and portraits come from official HoYoverse data; Loved, Likes, and Avoid gift tags below are community-reported—verify in-game via <em>Expand Preference List</em>.
    </div>

    <div class="filter-bar" role="region" aria-label="Filter Petit Planet Neighbors">
      <input type="search" id="neighbor-search" placeholder="Search by Neighbor name, role, or loved gift..." aria-label="Search Petit Planet Neighbors">
      <select id="neighbor-sort" aria-label="Sort Neighbors">
        <option value="default">Sort: Default</option>
        <option value="name-asc">Sort: Name (A–Z)</option>
        <option value="name-desc">Sort: Name (Z–A)</option>
        <option value="group">Sort: Availability</option>
      </select>
      <div class="filter-chips">
        <button type="button" class="filter-chip active" data-neighbor-filter="all" aria-pressed="true">All ({NEIGHBORS_COUNT})</button>
        <button type="button" class="filter-chip" data-neighbor-filter="starter" aria-pressed="false">Starter (3)</button>
        <button type="button" class="filter-chip" data-neighbor-filter="permanent" aria-pressed="false">Starsea (4)</button>
        <button type="button" class="filter-chip" data-neighbor-filter="seasonal" aria-pressed="false">Season of Snowfall ({SEASONAL_COUNT})</button>
      </div>
    </div>
    <div class="filter-status">
      <span id="neighbor-filter-status">Showing {NEIGHBORS_COUNT} of {NEIGHBORS_COUNT} movable Neighbors</span>
      <button type="button" id="neighbor-filter-clear" class="filter-clear" hidden>Clear filters</button>
    </div>

    <div class="table-wrap" id="roster">
      <table>
        <thead>
          <tr><th>Neighbor</th><th>Availability</th><th>How to Unlock</th><th>Loved, Likes &amp; Avoid Gifts (Community-Reported)</th></tr>
        </thead>
        <tbody id="neighbor-tbody">{"".join(rows)}</tbody>
      </table>
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="unlock">
      <h2>How to Unlock and Invite Neighbors</h2>
      <ol class="quick-steps">
        <li>Buy <strong>Star Anchors</strong> from <a href="/petit-planet/loomix-mart/#star-anchors">Loomix Mart</a> and depart from Elsasani Pier on <a href="/petit-planet/starsea-voyage/">Starsea Voyages</a> to outer islets.</li>
        <li>Land on <strong>Encounter Islets</strong> to introduce yourself—during Season of Snowfall in Hexia Zone H84, look for <strong>Home of Yesteryear</strong> (Heyu), <strong>Cloudslumber Islet</strong> (Medowlyn), and <strong>Mineral Maze Islet</strong> (Rebella).</li>
        <li>Track the same Neighbor down a <strong>second time</strong> on the Starsea to exchange contact details, then chat and deliver loved gifts daily until you reach <strong>Bond Lv. 3</strong> (permanent Neighbors) or <strong>Bond Lv. 2</strong> (Season of Snowfall Neighbors).</li>
        <li>Select <strong>Invite to Move In</strong> once you have an open housing slot on your planet, then complete their welcome quest.</li>
      </ol>
      <div class="callout warn">
        <strong>Season of Snowfall deadline (Official Notice):</strong> Heyu, Medowlyn, and Rebella require two Starsea encounters and <strong>Bond Lv. 2 or higher before February 22, 2027 (05:59:59 UTC+8)</strong>. If you have not reached Bond Lv. 2 before the seasonal planet drifts away, they can no longer be invited to move in.
      </div>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/neighbors-voyage.webp', 'Petit Planet gameplay scene showing the player harvesting crops next to starter Neighbor Yunguo', 'Starter Neighbor Yunguo joins automatically during the opening story and helps around your planet.')}
        {fig('/assets/petit-planet/frames/neighbors-gift.webp', 'Petit Planet gameplay scene showing close-up daily interaction with Neighbor Yunguo', 'Chat and gift daily to raise Bond Level; check Expand Preference List in-game before gifting.')}
      </div>
    </section>

    <section id="neighbor-outfits">
      <h2>How to Change Neighbor Clothes &amp; Gift Outfits</h2>
      <p class="pp-prose">You cannot hand your own personal outfit directly to a Neighbor. Changing a Neighbor's clothes—and clearing the <strong>Neighbor Clothing</strong> life quest—uses the dedicated kiosk inside <strong>Glenn's Goods</strong> once you hit <strong>Bond Lv. 5</strong>:</p>
      <ol class="quick-steps">
        <li><strong>Reach Bond Lv. 5:</strong> Raise your target Neighbor (Yunguo is usually fastest) to Bond Level 5 and clear their Bond story step to unlock outfit gifting and outfit recommendations.</li>
        <li><strong>Own the personal item first:</strong> The kiosk only lets you buy neighbor-compatible versions of clothing pieces you already own in your own wardrobe (bought from Glenn's Goods or <a href="/petit-planet/loomix-mart/">Loomix Mart</a>). Single-purchase event pieces like the <a href="/petit-planet/loomix-mart/#starlight-parade">Starlight Parade Hat</a> mark <strong>Sold Out</strong> once bought—keep them in your own wardrobe and order the neighbor-sized copy through the green kiosk instead of trying to gift your only copy.</li>
        <li><strong>Use the green Neighbor Wardrobe kiosk in Glenn's Goods:</strong> Walk to the back of Glenn's shop, open the green terminal, select <strong>Trade In</strong> to recycle spare or duplicate personal clothes into <strong>Neighbor Outfit Tokens</strong>, and buy a neighbor-sized outfit.</li>
        <li><strong>Gift the outfit:</strong> Talk to your Bond Lv. 5+ Neighbor, choose <strong>Got a sec?</strong> → <strong>Please accept this gift!</strong>, switch to the <strong>Clothing</strong> tab, and hand over the kiosk outfit. They put it on immediately.</li>
        <li><strong>Fix the empty "Suggest Outfit" quest menu:</strong> Because a newly gifted piece equips right away, their recommendation wardrobe can look blank. Open <strong>Suggest Outfit</strong>, unequip the piece they are currently wearing so it returns to the list, then select <strong>Put On</strong> to complete the quest objective.</li>
      </ol>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="limits">
      <h2>Planet Slot Limits &amp; Luca Arbor Upgrades</h2>
      <p class="pp-prose">You cannot invite every Neighbor on day one. Housing capacity scales with your <strong>Luca Arbor</strong> level, with major +1 slot milestones reported at <strong>Arbor Lv. 17, Lv. 24, and Lv. 28</strong>. Because settled Neighbors currently <strong>cannot move out or be evicted</strong>, keep slots open for limited seasonal residents before inviting lower-priority permanent characters. Upgrading your Luca Arbor up to Lv. 30 also unlocks 10 free Sea Whistles through the official Planet Growth Rewards event. Note that choosing <a href="/petit-planet/hexia-vs-taffeh/">Hexia vs Taffeh</a> decides whether Isaki or Msafiri joins second, while the other moves to the Starsea pool.</p>
      {fig('/assets/petit-planet/store-ui/luca-arbor-growth.webp', 'Official Planet Growth Rewards event graphic highlighting Luca Arbor upgrade rewards of 10 Sea Whistles', 'Upgrading the Luca Arbor expands planet progression and grants 10 free Sea Whistles by Lv. 30.')}
    </section>

    <section id="staff">
      <h2>Stationary Planet Coordinators ({STAFF_COUNT} Non-Movable NPCs)</h2>
      <p class="pp-prose">Five core coordinators run shops, voyages, and donations without taking up a Neighbor housing slot. Progressing Mors's Omni-Gallery quests also unlocks the <a href="/petit-planet/galactic-bazaar/#giftarium">Giftarium shop</a> for Omni-Voucher rewards, and you can look up confirmed EN/JP cast credits on our <a href="/petit-planet/voice-actors/">Petit Planet Voice Actors list</a>:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>NPC</th><th>Role</th><th>What They Handle</th></tr></thead>
          <tbody>{staff_rows}</tbody>
        </table>
      </div>
    </section>

    <section id="bazaar-characters">
      <h2>Galactic Bazaar &amp; AI Chat Characters ({BAZAAR_COUNT} Hub NPCs)</h2>
      <p class="pp-prose">Beyond your home planet's {NEIGHBORS_COUNT} movable Neighbors and {STAFF_COUNT} coordinators, six stationed characters anchor the <a href="/petit-planet/galactic-bazaar/">Galactic Bazaar</a>—including three interactive AI-chat hosts (<strong>Nalo</strong>, <strong>Riffe</strong>, and <strong>Goodman</strong>) who respond directly to typed player messages. Pre-launch previews also introduced Mystic Scholar <strong>Frostia</strong>, who is not part of the Version 1.0 movable Neighbor pool yet:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Character</th><th>Role / Type</th><th>Location</th><th>Activity or Service</th></tr></thead>
          <tbody>{bazaar_rows}</tbody>
        </table>
      </div>
    </section>

    <section id="character-customization">
      <h2>Player Character Creation &amp; Appearance Customization</h2>
      <p class="pp-prose">Your own Planet Tender avatar is created freely at launch with no strict gender lock—mix skin tones, eye shapes, colors, and hairstyles from the start, then adjust your look anytime afterward:</p>
      <ul>
        <li><strong>Edit face, hair &amp; outfits anytime:</strong> Open the <strong>Dress Up / Appearance</strong> menus on your in-game phone to change hairstyles, eyes, skin tone, and clothing.</li>
        <li><strong>Buy everyday outfits with Dough:</strong> Check <strong>Glenn's Goods</strong> daily after the <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server reset</a> for rotating clothing stock, alongside seasonal Loomix Mart sets (<a href="/petit-planet/updates/#starry-surprise">Starry Surprise Day</a>) and <a href="/petit-planet/monetization/">Starsea Call</a> banners.</li>
        <li><strong>Hair dye &amp; highlights:</strong> Visit <strong>Nimue's Spell Salon</strong> at the Galactic Bazaar to dye base hair colors with flowers or roll highlights with Spellbubbles (<a href="/petit-planet/monetization/#hair-dye">official dye odds</a>).</li>
      </ul>
    </section>

    <section id="gifting">
      <h2>Daily Gifting &amp; Bond Perks</h2>
      <p class="pp-prose">Each Neighbor accepts <strong>one gift per day</strong> (resetting at <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server time</a>). Loved gifts grant the fastest Bond growth, while matching color or category tags (such as desserts for <a href="/petit-planet/heyu/">Heyu</a>, plushies or flowers for <a href="/petit-planet/medowlyn/">Medowlyn</a>, or stews for Harpeno) work as reliable backups. If you accidentally offer a disliked item, the Neighbor politely returns it without consuming your daily gift turn. Raising Bond levels unlocks custom house decor options, daily helper actions, <a href="/petit-planet/neighbors/#neighbor-outfits">Neighbor outfit changes at Bond Lv. 5</a>, and exclusive BFF diaries; you can also cook loved dishes directly from our <a href="/petit-planet/recipes/">Cooking Recipes database</a>.</p>
      {render_tool_strip(
        "Jump to Neighbor recipes & housing tools:",
        [
          ("Cook Di San Xian (Heyu) →", "/petit-planet/recipes/?cookware=pot&q=Di+San+Xian", True),
          ("Bake Cloudlet Cookies (Medowlyn) →", "/petit-planet/recipes/?cookware=oven&q=Cloudlet+Cookies", False),
          ("Bake Fruit Fiesta Donut (Tika) →", "/petit-planet/recipes/?cookware=oven&q=Fruit+Fiesta+Donut", False),
          ("Cook BBQ Meatshrooms (Rebella) →", "/petit-planet/recipes/?cookware=pot&q=BBQ+Meatshrooms", False),
          ("Plan Village Housing Load →", "/petit-planet/map/?preset=plaza-village#planner-tool", False),
        ],
      )}
    </section>
    """
    return body, faqs, [FILTER_JS]


def build_monetization() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("starsea-call", "Starsea Call Odds & Pity"),
        ("currencies", "Passes, Prices & Safety Rules"),
        ("hair-dye", "Hair Dye Odds"),
        ("p2w", "Pay-to-Win Verdict"),
    ])
    faqs = [
        ("Will I need to pay to get Neighbors in Petit Planet?", "No. All 10 movable Neighbors—including the three Season of Snowfall seasonal Neighbors—and their stories are free to unlock through Starsea Voyages and Bond progression."),
        ("When does gacha (Starsea Call) unlock in Petit Planet?", "The Starsea Call app unlocks on your in-game phone immediately after completing the Miracle Parade Station main story memo."),
        ("Do Curio Cloth, Curio Blocks, Yarn, or Blocks expire when a banner ends?", "No. Official Version 1.0 Starsea Call notices confirm that Curio Cloth (outfit New Curios), Curio Blocks (furniture New Curios), Yarn (outfit Seasonal Picks), and Blocks (furniture Seasonal Picks) all carry forward into future seasons without expiring."),
        ("How do Season of Snowfall Travel Pass tiers and pricing work?", "Season of Snowfall offers Travel Pass and Wonder Travel Pass, each in Solo and Duo versions (purchase deadline Feb 22, 2027 at 02:59:59 UTC+8). Official notices do not list fixed fiat prices across all regions—check your in-game Curio Emporium for local currency pricing."),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Yes, Petit Planet has cosmetic gacha</strong> via <strong>Starsea Call</strong> (unlocked after the <em>Miracle Parade Station</em> story memo), plus seasonal Travel Passes and the 30-day Planet Nurturing Pass. However, <strong>all {NEIGHBORS_COUNT} Neighbors, stories, terraforming, and core life-sim progression are free</strong>—spending buys outfits, furniture sets, and rare hair dyes, not gameplay power.
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="starsea-call">
      <h2>Starsea Call Banners, Rates &amp; Pity (Official Version 1.0 Rules)</h2>
      <div class="media-grid">
        {fig('/assets/petit-planet/store-ui/starsea-dreamseeker-banner.webp', 'Official Galactic Dreamseeker and Astral Dreamseeker Limited-Time Starsea Call outfit banner', 'New Curios outfit banners run through Jan 13, 2027 (05:59:59 server time) using Curio Sea Whistles.', eager=True)}
        {fig('/assets/petit-planet/store-ui/starsea-floradise-banner.webp', 'Official Floradise Limited-Time Starsea Call themed furniture set banner', 'Floradise is a separate furniture New Curios banner running through Feb 24, 2027 (05:29:59 UTC+8) with Curio Blocks.')}
      </div>
      <p class="pp-prose">Launch Starsea Call splits into <strong>four distinct banner groups</strong> across outfits and furniture, each with its own deadline, guarantee, and duplicate/production exchange currency. Community store checks report <strong>1 Curio Sea Whistle = 80 Lucasprouts</strong> for New Curios banners and <strong>1 regular Sea Whistle = 60 Lucasprouts</strong> for Seasonal Picks. All four exchange currencies carry over permanently between seasons.</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Banner Group</th><th>Launch Banners &amp; Official End Time</th><th>Ticket / Pull Cost</th><th>Official Odds &amp; 10-Pull Guarantee</th><th>Exchange Currency &amp; Carryover</th></tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>New Curios — Outfits</strong><br>(Direct Drop)</td>
              <td><strong>Galactic Dreamseeker</strong> &amp; <strong>Astral Dreamseeker</strong><br>Ends Jan 13, 2027 (05:59:59 Server Time)</td>
              <td>1 Curio Sea Whistle<br>(80 Lucasprouts / pull)</td>
              <td>Outfit set base <strong>7.0000%</strong> (<strong>13.5654%</strong> incl. guarantee); <strong>at least 1 set piece every 10 calls</strong>. Specific Miracle base 0.0350% (0.4070% overall).</td>
              <td>Duplicates convert to <strong>Curio Cloth</strong> (never expires, carries to next New Curios). Official disclosed single Miracle outfit item range: <strong>$1.16 – $224.40 USD</strong>.</td>
            </tr>
            <tr>
              <td><strong>New Curios — Furniture</strong><br>(Direct Drop)</td>
              <td><strong>Floradise</strong> themed furniture set<br>Ends <strong>Feb 24, 2027 (05:29:59 UTC+8)</strong></td>
              <td>1 Curio Sea Whistle<br>(80 Lucasprouts / pull)</td>
              <td>Guaranteed at least <strong>1 seasonal Miracle- or Stellar-quality furniture item within every 10 calls</strong>.</td>
              <td>Duplicate unlocked furniture converts to <strong>Curio Blocks</strong> (never expires; re-redeeming unlocked pieces costs far fewer Curio Blocks). Shares 50%/30%-off Whistle Bundle limits with Dreamseeker.</td>
            </tr>
            <tr>
              <td><strong>Seasonal Picks — Outfits</strong><br>(Production Exchange)</td>
              <td><strong>Cloud Waltz</strong> &amp; <strong>Unfallen Rain</strong><br>Ends Jan 5, 2027 (05:59:59 Server Time)</td>
              <td>1 regular Sea Whistle<br>(60 Lucasprouts / pull)</td>
              <td>Produces <strong>Yarn</strong>: ×100 at 2.00% base (1.8664% overall); ×20–24 at 8.00% base (14.1440% overall), guaranteed within <strong>10 productions</strong>; ×5–8 at 90.00%.</td>
              <td>Redeem chosen seasonal outfits directly with <strong>Yarn</strong>. <strong>Yarn never expires</strong> and carries into future Seasonal Picks.</td>
            </tr>
            <tr>
              <td><strong>Seasonal Picks — Furniture</strong><br>(Production Exchange)</td>
              <td><strong>Sprouting Star</strong> themed furniture<br>Ends Jan 5, 2027 (05:59:59 Server Time)</td>
              <td>1 regular Sea Whistle<br>(60 Lucasprouts / pull)</td>
              <td>Produces <strong>Blocks</strong>: guaranteed <strong>20–24 Blocks within at most 10 productions</strong>.</td>
              <td>Redeem chosen seasonal furniture directly with <strong>Blocks</strong>. <strong>Blocks never expire</strong> and carry into future Seasonal Picks.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="pp-prose">Before spending, claim free pulls from our <a href="/petit-planet/codes/">Petit Planet active codes list</a> ({TOTAL_CURIO_WHISTLES} Curio Sea Whistles + {TOTAL_LUCASPROUTS} Lucasprouts across {CODES_COUNT} active codes), plus official launch events: <strong>Seven Cups of Tea Beneath the Boughs</strong> (7-day check-in for 10 Curio Sea Whistles) and <strong>Planet Growth Rewards</strong> (10 regular Sea Whistles by Luca Arbor Lv. 30).</p>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="currencies">
      <h2>Passes, Currencies &amp; Official Purchase Rules</h2>
      <p class="pp-prose">Season of Snowfall Travel Pass purchasing runs from <strong>December 11, 2026 (06:00 UTC+8) to February 22, 2027 (02:59:59 UTC+8)</strong> after completing <em>First Starsea Voyage</em>, while pass benefits stay active until <strong>05:59:59 UTC+8</strong> on February 22. Official announcements list in-game benefits and conversion rules without fixed regional fiat tables—always confirm local currency totals in the Curio Emporium before buying.</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Item / Pass</th><th>Official / Reference Price</th><th>Confirmed Version 1.0 Benefits &amp; Rules</th></tr></thead>
          <tbody>
            <tr><td><strong>Planet Nurturing Pass</strong></td><td>Community-reported US store: $2.99 (30 days)</td><td>Official notice (167613): grants <strong>180 Starberries</strong> upfront + <strong>40 Lucasprouts/day</strong> (1,200 over 30 days). Stackable up to 179 days; missed daily claims store for up to 3 days while active.</td></tr>
            <tr><td><strong>Travel Pass (Solo)</strong></td><td>Community-reported US store: $9.99 / 680 Starberries</td><td>Unlocks the Season of Snowfall Neighbor Keepsake track + 1 extra Snowspring Archiboo daily. Upgradeable to Wonder Travel Pass during the purchase window.</td></tr>
            <tr><td><strong>Travel Pass (Duo)</strong></td><td>Community-reported US store: $15.99 / 1,080 Starberries</td><td>Includes 1 Solo Travel Pass + 1 giftable Companion Pass. Unclaimed gifts return after 24 hours; ungifted passes auto-convert to <strong>400 Starberries</strong> via PuffPost at season end.</td></tr>
            <tr><td><strong>Wonder Travel Pass (Solo)</strong></td><td>Check in-game store (varies by region)</td><td>All Travel Pass benefits plus <strong>300 Lucasprouts</strong>, <strong>30 Snowspring Archiboos</strong>, and the <em>"Merry Idler"</em> title immediately.</td></tr>
            <tr><td><strong>Wonder Travel Pass (Duo)</strong></td><td>Community-reported US store: $25.99 / 1,680 Starberries</td><td>Includes 1 Wonder Travel Pass + 1 giftable Wonder Companion Pass. Ungifted Wonder Companion Passes auto-convert to <strong>700 Starberries</strong> via PuffPost when the season ends.</td></tr>
            <tr><td><strong>Dough &amp; Quartz</strong></td><td>Earned in-game (Free)</td><td>Dough buys shops, seeds, and upgrades (<a href="/petit-planet/dough-farming/">farming guide</a>); Quartz supports crafting and styling.</td></tr>
          </tbody>
        </table>
      </div>
      <div class="callout warn">
        <strong>Official Companion Pass Safety Warning (HoYoverse Notice 168255 &amp; 167485):</strong> Do not buy or split Duo Companion Passes with strangers or through third-party sellers. HoYoverse explicitly warns that if a sender requests a refund on a gifted Companion Pass, the system may revoke the pass and deduct the equivalent value in Lucasprouts—potentially leaving your account with a negative Lucasprout balance and restricting features until restored to 0 or above.
      </div>
      {fig('/assets/petit-planet/store-ui/travel-pass-snowfall.webp', 'Official Season of Snowfall Travel Pass announcement banner featuring seasonal Neighbors Rebella, Medowlyn, and Heyu', 'Season of Snowfall Travel Pass purchase closes Feb 22, 2027 at 02:59:59 UTC+8; unredeemed Keepsakes expire when the seasonal planet drifts away.')}
    </section>

    <section id="hair-dye">
      <h2>Hair Dyeing Odds &amp; Free Spellbubble Route</h2>
      <p class="pp-prose">Base hair colors use flowers while highlights use <strong>Spellbubbles</strong>, each rolling an equal <strong>16.6667%</strong> across color families (duplicates convert into Spellbound Musing Tags or Spellbound Whisper Tags to redeem any color directly). Spellbubble dyes also roll a bonus <strong>Resplendent Chroma Bubble</strong> at 0.01% base rate (1.348% overall, guaranteed within 102 draws; official disclosed cost range $2.595 – $304.98 USD). Free-to-play players can trade Gold Stellar flowers from <a href="/petit-planet/flower-breeding/">flower crossbreeding</a> to <strong>Nimue at the Galactic Bazaar</strong> for periodic Spellbubbles.</p>
    </section>

    <section id="p2w">
      <h2>Is Petit Planet Pay-to-Win? Player Decision Table</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Your Playstyle</th><th>Best Approach in Version 1.0</th></tr></thead>
          <tbody>
            <tr><td><strong>Strict Free-to-Play</strong></td><td>Zero gameplay wall. Unlock all {NEIGHBORS_COUNT} Neighbors free, earn event whistles (7-day check-in + Luca Arbor Lv. 30), and redeem <a href="/petit-planet/codes/">launch codes</a>.</td></tr>
            <tr><td><strong>Low Spender</strong></td><td>Evaluate the permanent 30-day Planet Nurturing Pass (180 Starberries + 1,200 Lucasprouts) first. Only gift Duo Companion Passes to trusted friends—never via third-party cash splits.</td></tr>
            <tr><td><strong>Specific Miracle Outfit / Furniture Collector</strong></td><td>Check whether your target uses Curio Cloth (outfits) or Curio Blocks (Floradise furniture), and verify exact banner cutoff dates on <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">planet.hoyoverse.com</a> before pulling.</td></tr>
            <tr><td><strong>Comparing Cozy Sims</strong></td><td>See how Petit Planet's cosmetic gacha stacks up in <a href="/petit-planet/vs-heartopia/">Petit Planet vs Heartopia</a>.</td></tr>
          </tbody>
        </table>
      </div>
    </section>
    """
    return body, faqs, []


def build_hexia_taffeh() -> tuple[str, list[tuple[str, str]], list[str]]:
    faqs = [
        ("Can I get Hexia items if I choose Taffeh (or vice versa)?", "Yes. Almost all opposite-galaxy fruits, flowers, crops, fish, bugs, and the other starter Neighbor (Isaki or Msafiri) can be unlocked later through Starsea Voyages and visiting friends' planets."),
        ("Can I change my grass color after picking Hexia or Taffeh?", "Yes. Later progression unlocks Lucafruit variants that let you alter your planet's grass color and environmental mood."),
        ("Which galaxy gives Isaki and which gives Msafiri?", "Picking Hexia makes Isaki (Beetle Trainer) your second Neighbor. Picking Taffeh makes Msafiri (Adventure Guide) your second Neighbor."),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Pick Hexia</strong> for bright spring-green grass, plum trees, roses/lilies, rice crops, and <strong>Isaki</strong> as your second Neighbor. <strong>Pick Taffeh</strong> for golden savanna tones, mango trees, sunflowers, wheat/corn crops, and <strong>Msafiri</strong> first. Almost every item and Neighbor from the other galaxy unlocks later—so choose the starting color palette you prefer.
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Feature</th><th>Hexia Galaxy</th><th>Taffeh Galaxy</th></tr>
        </thead>
        <tbody>
          <tr><td><strong>Visual Vibe</strong></td><td>Lush, humid spring valley</td><td>Warm, dry golden savanna</td></tr>
          <tr><td><strong>Initial Terrain</strong></td><td>Verdant Plains</td><td>Golden Savanna</td></tr>
          <tr><td><strong>Default Grass Color</strong></td><td>Bright emerald green</td><td>Warm golden-yellow green</td></tr>
          <tr><td><strong>Starting Fruit Tree</strong></td><td>Plum</td><td>Mango</td></tr>
          <tr><td><strong>Native Flowers</strong></td><td>Roses, daisies, lilies</td><td>Sunflowers, king proteas, amaryllis</td></tr>
          <tr><td><strong>Signature Crop</strong></td><td>Rice</td><td>Wheat / Corn variant</td></tr>
          <tr><td><strong>Starter Outfit &amp; Furniture</strong></td><td>Lotus Leaf set (greens &amp; browns)</td><td>Sunseeker set (oranges &amp; yellows)</td></tr>
          <tr><td><strong>Second Neighbor</strong></td><td><strong>Isaki</strong> (Beetle Trainer)</td><td><strong>Msafiri</strong> (Adventure Guide)</td></tr>
          <tr><td><strong>Early Inspo Cards</strong></td><td>Nelumbra / Grainharvester theme</td><td>Baridi / Sunflower theme</td></tr>
        </tbody>
      </table>
    </div>

    <div class="media-grid">
      {fig('/assets/petit-planet/frames/hexia-biome.webp', 'Lush green plains and leafy trees on a Petit Planet island environment', 'Hexia opens with bright verdant plains, plum trees, and Isaki as your second Neighbor.', eager=True)}
      {fig('/assets/petit-planet/frames/flower-layout.webp', 'Petit Planet central plaza setup featuring tables, balloons, stalls, and the glowing Luca Arbor', 'Customize your central plaza, garden paths, and Luca Arbor area as you unlock furniture and plants from both galaxies.')}
    </div>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="permanent-vs-unlockable">
      <h2>What Stays Permanent vs What Unlocks Later</h2>
      <div class="card-grid">
        <div class="info-card">
          <h3>Unlockable From Both Galaxies</h3>
          <ul>
            <li>Opposite-galaxy fruit trees, native flowers, crops, fish, and bugs via <strong>Starsea Voyages</strong> and <a href="/petit-planet/multiplayer/">friend planet visits</a>.</li>
            <li>Both <strong>Isaki</strong> and <strong>Msafiri</strong> can live on your planet—whichever you skip enters the Starsea Voyage Neighbor pool (see <a href="/petit-planet/neighbors/">Neighbors guide</a>).</li>
            <li>Grass tint and scenery feel can be adjusted later using <strong>Lucafruit</strong> variants.</li>
          </ul>
        </div>
        <div class="info-card">
          <h3>Subtle Permanent Details</h3>
          <ul>
            <li>Main plaza square floor tile patterns and certain permanent central doorway trims reflect your starting galaxy.</li>
            <li>Your first several hours of tutorial furniture, outfits, and initial <a href="/petit-planet/flower-breeding/">flower crossbreeding</a> stock come straight from your chosen biome.</li>
          </ul>
        </div>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="recommendation">
      <h2>Which Starter Galaxy Should You Choose?</h2>
      <p class="pp-prose">There is no statistical, map-size, or Dough-earning advantage between Hexia and Taffeh—both planets share the same community-measured <strong>{MAP_WIDTH}×{MAP_HEIGHT}</strong> grid with virtually identical buildable grass ({HEXIA_GRASS:,} cells on Hexia vs {TAFFEH_GRASS:,} on Taffeh; see our <a href="/petit-planet/map/?preset=plaza-village#planner-tool">Planet Map Size &amp; Layout Planner</a>). Pick <strong>Hexia</strong> if you want a classic bright-green cozy village with roses, lilies, and beetle-hunting buddy Isaki right away. Pick <strong>Taffeh</strong> if you love warm autumn/golden-hour palettes, mango orchards, sunflowers, and early adventure buddy Msafiri. Once you land, follow our <a href="/petit-planet/beginner-guide/">Beginner Guide</a> to unlock the Planet Maker App and redeem your <a href="/petit-planet/codes/">launch codes</a>.</p>
      {render_tool_strip(
        "Compare starter tools directly:",
        [
          ("Filter Starter Neighbors (Isaki & Msafiri) →", "/petit-planet/neighbors/?group=starter", True),
          ("Load Plaza-Centric Early Layout →", "/petit-planet/map/?preset=plaza-village#planner-tool", False),
          ("View Chapter 1 Day-1 Quests →", "/petit-planet/questline/?chapter=ch1", False),
        ],
      )}
    </section>
    """
    return body, faqs, []


def build_beginner() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("gameplay-loop", "Core Gameplay Loop"),
        ("daily-reset", "06:00 Daily Reset Table"),
        ("planet-maker", "Planet Maker & Lv. 23 Terraforming"),
        ("world-map", "World Map & Starsea Navigation"),
        ("starsea-donate", "Starsea & Omnigallery Donations"),
        ("mistakes", "5 Early Mistakes to Avoid"),
    ])
    faqs = [
        ("What is Petit Planet gameplay like—does it have combat?", "Petit Planet is a zero-combat cozy cosmic life simulator focused on crop farming, flower crossbreeding, fishing, bug catching, cooking, terraforming your floating planet, recruiting animal Neighbors via Starsea Voyages, and socializing at the Galactic Bazaar."),
        ("How do you unlock full terraforming (Landscaping) in Petit Planet?", f"Unlock the basic Planet Maker App through Mobai's early memos, unlock inclines at Luca Arbor Lv. 13, and unlock full Landscaping (Cliff Mode up to {MAX_CLIFF_LAYERS} layers above ground / Layer {MAX_TOTAL_LAYER} max and Water Mode) at Luca Arbor Lv. 23 by setting up the Stargazing Campsite for the Meteor Shower and finishing Mobai's Planet Landscaping Galore quest."),
        ("What time does Petit Planet reset every day?", f"Daily reset happens at 06:00 server time across all {len(SERVERS)} independent servers ({SERVER_RESET_FAQ_TEXT})."),
        ("Should I sell or donate my first fish and bugs?", "Always donate your first catch of every fish, insect, and marine creature to Mors at the Omnigallery / Eco Centre before cooking or selling duplicates for Dough."),
    ]
    server_rows = "".join(
        f'<tr><td><strong>{esc(s["name"])}</strong></td><td>{esc(s["timezone"])}</td><td>{esc(s["reset"])}</td><td>{esc(s["note"])}</td></tr>'
        for s in SERVERS
    )
    body = f"""
    <div class="answer-box">
      Start Petit Planet 1.0 in 30 minutes: pick the same server as your friends ({esc(SERVER_NAMES_TEXT)}), redeem {CODES_COUNT} codes, unlock <strong>Planet Maker</strong>, and donate first catches.
    </div>

    <ol class="quick-steps">
      <li><strong>Match servers</strong> ({esc(SERVER_NAMES_TEXT)} — {len(SERVERS)} separate servers, no transfers).</li>
      <li><strong>Pick galaxy:</strong> <a href="/petit-planet/hexia-vs-taffeh/">Hexia (Isaki) or Taffeh (Msafiri)</a>.</li>
      <li><strong>Redeem {CODES_COUNT} codes:</strong> <a href="/petit-planet/codes/">{TOTAL_CURIO_WHISTLES} Curio Sea Whistles &amp; {TOTAL_DOUGH:,} Dough</a>.</li>
      <li><strong>Push Mobai memos:</strong> unlock <em>First Starsea Voyage</em> &amp; <strong>Planet Maker</strong> (<a href="/petit-planet/questline/?chapter=ch1">full Story Memo questline order</a>).</li>
      <li><strong>Donate first catches</strong> to Mors; gift Neighbors before 06:00.</li>
    </ol>

    {render_tool_strip(
      "Launch interactive tools with beginner presets:",
      [
        ("Chapter 1 Story Quests →", "/petit-planet/questline/?chapter=ch1", True),
        ("Plaza Village Load Planner →", "/petit-planet/map/?preset=plaza-village#planner-tool", False),
        ("Filter Starter Neighbors →", "/petit-planet/neighbors/?group=starter", False),
        ("Live 06:00 Reset Countdown →", "/petit-planet/updates/?server=america#countdown", False),
      ],
    )}

    <section id="gameplay-loop">
      <h2>Core Gameplay Loop: What You Do Each Day</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <p class="pp-prose">Petit Planet has <strong>no combat or battle timers</strong>. Daily gameplay revolves around six interconnected cozy loops that grow your <strong>Luca Arbor</strong> and open new terrain, recipes, and Neighbors:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Gameplay Pillar</th><th>Core Activities</th><th>Progression Payoff</th></tr></thead>
          <tbody>
            <tr><td><strong>Farming &amp; Hybrids</strong></td><td>Plant crops, water paired beds before 06:00, breed rare colors (<a href="/petit-planet/flower-breeding/">Flower Breeding</a>)</td><td>Greenmarket Dough, Dreamcrown crops, and free Spellbubbles via Gold Stellar flowers</td></tr>
            <tr><td><strong>Gathering &amp; Omnidex</strong></td><td>Fish, catch nocturnal insects, dig Meteorite Ore mounds, donate first catches to Mors</td><td>Omni-Vouchers for <a href="/petit-planet/galactic-bazaar/#giftarium">Giftarium</a> and Luca Arbor EXP</td></tr>
            <tr><td><strong>Cooking &amp; StarDash</strong></td><td>Cook Pot/Oven/Blender dishes (<a href="/petit-planet/recipes/">{RECIPES_COUNT} verified recipes</a>) and fulfill phone deliveries</td><td>Fastest daily <a href="/petit-planet/dough-farming/">Dough income</a> and stamina/farming buffs</td></tr>
            <tr><td><strong>Planet Sculpting</strong></td><td>Arrange layouts with Planet Maker, craft <a href="/petit-planet/incline/">Lv. 13 Inclines</a>, sculpt cliffs &amp; rivers at Lv. 23</td><td>Custom multi-tier floating planet shared via Star Codes</td></tr>
            <tr><td><strong>Starsea Voyages</strong></td><td>Buy Star Anchors, sail from Elsasani Pier to Hexia/Taffeh/Snowfall outer islets</td><td>Opposite-galaxy materials (<a href="/petit-planet/materials/">Materials</a>) and all <a href="/petit-planet/neighbors/">10 free Neighbors</a></td></tr>
            <tr><td><strong>Social &amp; Events</strong></td><td>Visit friends (up to 7 guests), join Galactic Bazaar mini-games, clear seasonal events (<a href="/petit-planet/updates/">Updates</a>)</td><td>Limited furniture, Keepsakes, and Best Friend ceremonies</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="daily-reset">
      <h2>Daily Reset Time Across All {len(SERVERS)} Official Servers</h2>
      <p class="pp-prose">Shops (Glenn's Goods Hot Picks, Greenmarket prices), Neighbor daily gift limits, StarDash refreshes, flower crossbreeding rolls, and 7-day check-ins reset every day at <strong>06:00 server time</strong>. Note that <strong>Asia</strong> and <strong>TW,HK,MO</strong> share the UTC+8 reset clock but remain two separate servers whose data cannot be transferred:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Official Server</th><th>Timezone</th><th>Daily Reset Time</th><th>Transfer / Separation Rule</th></tr></thead>
          <tbody>{server_rows}</tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/store-ui/seven-cups-whistles.webp', 'Official Seven Cups of Tea Beneath the Boughs check-in event granting 10 Curio Sea Whistles across 7 daily logins', 'Daily check-in rewards (including Seven Cups of Tea for 10 Curio Sea Whistles) reset at 06:00 server time.')}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="planet-maker">
      <h2>Unlock &amp; Master the Planet Maker App</h2>
      <p class="pp-prose">Speak with <strong>Mobai</strong> and follow the outdoor building quests to unlock the <strong>Planet Maker</strong> app on your in-game phone. Beyond reshaping paths and yards, it speeds up daily cleanup:</p>
      <ul>
        <li><strong>Bulk resource gathering:</strong> Enter Planet Maker's overhead view, box-select scattered fruit, wood, or flowers, and move them into a single pile for faster pickup.</li>
        <li><strong>Multi-select layouts:</strong> Tap the <strong>three-dot menu</strong> in the upper-right corner of Planet Maker to enable multi-select, letting you shift whole crop grids or <a href="/petit-planet/flower-breeding/">flower breeding beds</a> intact.</li>
        <li><strong>Inclines &amp; upper cliffs (Luca Arbor Lv. 13):</strong> Claim Mobai's <em>Simple Wooden Ramp</em> Inspo Card to connect terraces—see our <a href="/petit-planet/incline/">Incline unlock and crafting guide</a>.</li>
        <li><strong>Full Terraforming / Landscaping (Luca Arbor Lv. 23):</strong> Reach Lv. 23, build the <em>Stargazing Campsite</em> Vignette for the Meteor Shower milestone, and complete Mobai's <strong>Planet Landscaping Galore</strong> quest to unlock <strong>Cliff Mode</strong> (up to {MAX_CLIFF_LAYERS} layers above ground, Layer {MAX_TOTAL_LAYER} max) and <strong>Water Mode</strong> inside Planet Maker—plan cliffs, rivers, and {CHUNK_LOAD_LIMIT:,} Area Load chunks on our <a href="/petit-planet/map/">Map Size &amp; Layout Planner</a>.</li>
        <li><strong>Fix broken terrain tiles:</strong> If landscaping leaves glitched or uneditable ground, open <strong>Planet Maker → <code>[...]</code> menu → Repair Damaged Terrain</strong> (added in the <a href="/petit-planet/updates/#patch-notes">Dec 14–17 hotfix</a>).</li>
      </ul>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/beginner-planetmaker.webp', 'Petit Planet outdoor table and garden decor preview shown in an illustrated scrapbook layout', 'Preview of decorated outdoor seating and garden layouts; unlock the Planet Maker App via Mobai to move crops and furniture in bulk.')}
        {fig('/assets/petit-planet/store-ui/luca-arbor-growth.webp', 'Official Planet Growth Rewards event graphic showing 10 Sea Whistles from Luca Arbor upgrades', 'Leveling your Luca Arbor unlocks planet milestones and 10 free Sea Whistles by Lv. 30.')}
      </div>
    </section>

    <section id="world-map">
      <h2>World Map, Starsea Zones &amp; Fast Navigation</h2>
      <p class="pp-prose">Petit Planet does not use one giant seamless continent—instead, navigation splits across three map layers: your personal <strong>Home Planet</strong> (plaza, coast, and unlocked Highland terraces—check dimensions and building footprints in our <a href="/petit-planet/map/">Planet Map &amp; Layout Planner</a>), the <strong>Starsea Map</strong> (outer Hexia, Taffeh, and Season of Snowfall zones reached from Elsasani Pier with Star Anchors), and the <strong>Galactic Bazaar</strong> social hub. Use the Starsea Map to check first-encounter silhouettes and zone progress before teleporting to islets for <a href="/petit-planet/materials/">Dracaena Wood, Baobab Wood, and rare materials</a> or <a href="/petit-planet/snowberry-islet/">Snowberry Islet puzzles</a>.</p>
      {fig('/assets/petit-planet/frames/starsea-map-ui.webp', 'Petit Planet Starsea Map navigation screen showing Taffeh Zone T31 progress, first-encounter silhouettes, and Teleport button', 'The Starsea Map tracks zone progress (0/12), available Neighbor encounters, and direct Teleport points across outer islets.')}
    </section>

    <section id="starsea-donate">
      <h2>Starsea Voyages, Omnigallery Donations &amp; Autosave</h2>
      <p class="pp-prose">Buy <strong>Star Anchors</strong> from <a href="/petit-planet/loomix-mart/#star-anchors">Loomix Mart</a> and depart from Elsasani Pier to visit outer islets for opposite-galaxy materials and new Neighbors (meet any Neighbor twice to invite them—see our <a href="/petit-planet/neighbors/">full Neighbors roster</a>). Always donate first-time catches to Mors at the Omnigallery. Your progress autosaves continuously to HoYoverse's cloud servers, so there is no manual save button to worry about.</p>
      {fig('/assets/petit-planet/frames/beginner-terraform.webp', 'Petit Planet gameplay scene showing the player fishing in a pond with a bobber and fish', 'Donate your first catch of every fish and creature to Mors at the Omnigallery before cooking or selling duplicates.')}
    </section>

    <section id="mistakes">
      <h2>Five Early Mistakes to Avoid</h2>
      <ol>
        <li><strong>Filling every Neighbor slot before meeting seasonal characters:</strong> Settled Neighbors cannot move out yet—reserve slots for Season of Snowfall's Rebella, Medowlyn, and Heyu before Feb 22, 2027.</li>
        <li><strong>Selling raw fish or bugs before donating:</strong> Always log first discoveries at the Omnigallery, then cook duplicates for higher Dough payouts.</li>
        <li><strong>Selling core upgrade materials to Glenn:</strong> Keep timber, stone, and ore buffers for house and Luca Arbor upgrades (Lv. 17/24/28 unlock Neighbor slots).</li>
        <li><strong>Ignoring Glenn's daily Hot Pick:</strong> Crafting one featured furniture piece often beats selling raw wood and stone by a wide margin.</li>
        <li><strong>Picking a different server from your friends:</strong> Official launch offers {len(SERVERS)} separate servers ({esc(SERVER_NAMES_TEXT)}) with no transfers (<a href="/petit-planet/multiplayer/">multiplayer rules</a>).</li>
      </ol>
    </section>
    """
    return body, faqs, []


def build_dough() -> tuple[str, list[tuple[str, str]], list[str]]:
    faqs = [
        ("What is the fastest way to earn Dough in Petit Planet?", "Completing StarDash food delivery orders on your in-game phone and crafting Glenn's Goods daily furniture Hot Pick are the highest-yield daily Dough earners."),
        ("How do you sell furniture at top price to Glenn?", "Visit Glenn's Goods after the 06:00 daily reset to check his featured furniture Hot Pick. Craft extra copies of that exact piece from surplus materials and sell them to Glenn for a boosted buyback price."),
        ("Should I sell raw fish and crops or cook them first?", "Donate your first catch to the Omnigallery, then cook duplicate fish and crops—especially recipes where you have unlocked mastery—before selling for significantly higher Dough."),
    ]
    body = f"""
    <div class="answer-box">
      Earn <strong>Dough</strong> fastest by running <strong>StarDash deliveries</strong>, crafting <strong>Glenn's Goods daily furniture Hot Pick</strong>, and cooking duplicate catches into mastered dishes.
    </div>

    <ol class="quick-steps">
      <li><strong>Run StarDash phone orders</strong> daily to scale Delivery Skill payouts.</li>
      <li><strong>Craft Glenn's daily Hot Pick</strong> furniture from spare wood and stone.</li>
      <li><strong>Cook mastered dishes</strong> from duplicate catches instead of selling raw (<a href="/petit-planet/recipes/">full cooking recipes list</a>).</li>
      <li><strong>Compare Greenmarket rates</strong> on friends' planets via <a href="/petit-planet/multiplayer/">Star Codes</a>.</li>
      <li><strong>Sweep beach shells &amp; corals</strong> for zero-cost passive Dough.</li>
    </ol>

    {render_tool_strip(
      "Open pre-filtered money & farm tools:",
      [
        ("90-Plot 4-Chunk Farm Planner →", "/petit-planet/map/?preset=four-chunk-farm#planner-tool", True),
        ("Highest-Strength Recipes →", "/petit-planet/recipes/?sort=strength-desc", False),
        ("Glenn Top-Price Quest Filter →", "/petit-planet/questline/?q=Glenn", False),
      ],
    )}

    <section id="ranked-methods">
      <h2>Best Ways to Make Money (Dough) Ranked</h2>
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Method</th><th>Effort</th><th>Why It Pays Best</th><th>Best Timing</th></tr></thead>
          <tbody>
            <tr><td><strong>StarDash Orders</strong></td><td>Low–Medium</td><td>Top daily earner; pays base dish value plus delivery fee that scales with Delivery Skill.</td><td>Every day after 06:00 reset</td></tr>
            <tr><td><strong>Glenn's Goods Hot Pick</strong></td><td>Medium</td><td>Boosted buyback multiplier on one rotating furniture item each day.</td><td>When Hot Pick uses abundant wood/stone</td></tr>
            <tr><td><strong>Mastered Cooking Dishes</strong></td><td>Medium</td><td>Cooking raw fish, crops, and critters boosts sale value—especially after unlocking recipe mastery.</td><td>After Omnigallery first-time donations</td></tr>
            <tr><td><strong>Greenmarket Crop Timing</strong></td><td>Low</td><td>Dynamic daily crop prices; comparing prices on friends' planets locks in peak multipliers.</td><td>Harvest bulk crops, sell on spike days</td></tr>
            <tr><td><strong>Shoreline Shells &amp; Corals</strong></td><td>Very Low</td><td>Free respawning beach pickups require zero investment and convert straight into Dough.</td><td>Between voyages or waiting on crops</td></tr>
          </tbody>
        </table>
      </div>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/dough-stardash.webp', 'Petit Planet kitchen cooking interface showing ingredient slots and meal preparation', 'Process raw fish and harvested crops into cooked dishes in your kitchen before selling or delivering via StarDash.')}
        {fig('/assets/petit-planet/frames/dough-glenn.webp', 'Petit Planet indoor kitchen stove cooking a dish in a pot', 'Mastered cooked recipes pay more Dough than selling raw ingredients directly.')}
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="glenn-hot-pick">
      <h2>How to Sell Furniture at Top Price to Glenn</h2>
      <p class="pp-prose">Glenn rotates his featured furniture request every day at <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server time</a>. For the <strong>All Sorts of Money-Making Tips</strong> quest objective (<em>Sell furniture at top price to Glenn</em>), do not dump the crafted piece into his regular <em>I have something to sell</em> menu—talk to Glenn, pick the dedicated <strong>"What furniture are you buying today?"</strong> prompt to check today's Hot Pick, craft it at the DIY Bench, and turn it in through that same top-price prompt (see our <a href="/petit-planet/questline/#stuck-quests">stuck-quest walkthrough</a> for all three quest sub-steps). Crafting the requested piece multiplies your Dough return per raw resource without costing Lucasprouts or stamina potions. Also claim all <a href="/petit-planet/codes/">active Petit Planet codes</a> for an instant {TOTAL_DOUGH:,} bonus Dough boost early on.</p>
      {fig('/assets/petit-planet/frames/neighbors-voyage.webp', 'Petit Planet farm plot harvest scene with crops and Neighbor Yunguo', 'Harvest crops daily and pair cooked meals with StarDash orders and Glenn Hot Picks.')}
    </section>

    <section id="do-not-sell">
      <h2>Items You Should Not Sell Early</h2>
      <ul>
        <li><strong>First-time fish, insects &amp; marine life:</strong> Always donate the first specimen to Mors at the Omnigallery.</li>
        <li><strong>Rare hybrid flowers:</strong> Keep unharvested parent pairs for <a href="/petit-planet/flower-breeding/">crossbreeding</a> and save Gold Stellar flowers to trade for free Spellbubbles at Nimue's shop.</li>
        <li><strong>Luca Arbor &amp; house upgrade buffers:</strong> Keep a baseline stock of iron ore, specialty wood, and stone before crafting bulk furniture for Glenn.</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_multiplayer() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("add-friends", "Unlock & Add Friends (UID)"),
        ("star-codes", "Star Codes & Galactic Bazaar"),
        ("best-friend", "Best Friend Ceremony & Kindred Gate"),
        ("eco-vitality", "Eco Vitality & Permissions"),
        ("gifting-coop", "Gifting & Co-Op Limits"),
    ])
    faqs = [
        ("Does Petit Planet have shared-world co-op where two players build one planet?", "No. Each player owns and builds their own personal planet. Friends visit your planet (up to 7 visitors at once) to explore, water crops, trade, and socialize, or meet at the Galactic Bazaar."),
        ("Can PC, iOS, and Android players play together?", f"Same-server PC, iOS, and Android co-op is community-reported at launch, while Official Launch FAQ (167464) confirms shared HoYoverse Account cloud sync on the same server and {len(SERVERS)} strictly separate servers ({SERVER_NAMES_TEXT}) with no cross-server play or transfers. Official notices have not published a pairwise platform crossplay matrix."),
        ("Why can't my friend harvest items or use tools on my planet?", "In Version 1.0 (community-reported), visiting tools and harvesting are governed by the host's Visitor Management settings and multiplayer Eco Vitality limits. Update Visitor Management if you want friends to gather resources."),
    ]
    body = f"""
    <div class="answer-box">
      Official Launch FAQ (167464) confirms shared HoYoverse Account sync within each of the <strong>{len(SERVERS)} independent servers ({esc(SERVER_NAMES_TEXT)})</strong> with no cross-server play or transfers. Community launch reports document <strong>same-server PC, iOS, and Android co-op</strong> (up to <strong>7 visitors + host</strong>), a 75-friend YooHoo roster, offline tours via <strong>Star Codes</strong>, and the <strong>Galactic Bazaar</strong> hub.
    </div>

    <div class="table-wrap">
      <table>
        <thead><tr><th>Multiplayer Feature</th><th>Version 1.0 Rule</th></tr></thead>
        <tbody>
          <tr><td><strong>Unlock Requirement</strong></td><td>Progress early story memos (<em>Another Mysterious Visitor</em>) and build the new pier.</td></tr>
          <tr><td><strong>Visitors per Planet</strong></td><td>Up to <strong>7 guests + 1 host</strong> simultaneously (developer-reported &amp; community-verified).</td></tr>
          <tr><td><strong>Friend List Cap</strong></td><td>Up to <strong>75 friends</strong> in the YooHoo phone app (plus up to 5 Best Friends and 60 Acquaintances; community-reported).</td></tr>
          <tr><td><strong>Cross-Play &amp; Cross-Save</strong></td><td><span class="tag yes">Same-Server</span> Shared HoYoverse Account across Windows PC, iOS, and Android; PC/mobile same-server play is community-verified.</td></tr>
          <tr><td><strong>Cross-Server Play</strong></td><td><span class="tag no">Unsupported</span> Official FAQ (167464): {len(SERVERS)} separate servers (<strong>{esc(SERVER_NAMES_TEXT)}</strong>); Asia and TW,HK,MO are separate, and server transfers are not supported.</td></tr>
          <tr><td><strong>Shared Permanent World</strong></td><td><span class="tag no">No</span> Every player manages an individual planet; co-op centers on visits, trading, and events.</td></tr>
          <tr><td><strong>Offline Planet Tours</strong></td><td><span class="tag yes">Supported</span> Share a <strong>Star Code</strong> from your Planet Owner Panel so online friends can tour your planet while you are offline.</td></tr>
        </tbody>
      </table>
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="add-friends">
      <h2>How to Unlock Multiplayer &amp; Add Friends via UID</h2>
      <ol class="quick-steps">
        <li>Follow the opening story until you finish <em>Another Mysterious Visitor</em> and construct the new pier, unlocking the <strong>YooHoo</strong> app on your phone.</li>
        <li>Open <strong>YooHoo</strong> → <strong>Friend Requests</strong>.</li>
        <li>Enter your friend's unique <strong>UID</strong> and send the request (confirm both accounts are on the exact same server: {esc(SERVER_NAMES_TEXT)}).</li>
        <li>Once accepted, select their profile in YooHoo to visit their planet, chat, or send gifts.</li>
      </ol>
      {fig('/assets/petit-planet/frames/multiplayer-friends.webp', 'Petit Planet in-game multiplayer photo and postcard sharing screen with players posing together', 'Take group photos and share postcards with friends after visiting each other on the same server.')}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="star-codes">
      <h2>Visit Planets With Star Codes &amp; the Galactic Bazaar</h2>
      <p class="pp-prose">Generate a <strong>Star Code</strong> from your Planet Owner Panel (or dock Planet Name Board) to share your planet layout publicly or with friends—Star Codes allow online players on your server to tour even while you are offline. To visit another player's planet for an island tour, tap the <strong>planet-with-house icon</strong> in your menu, choose <strong>Stellar Code</strong>, and enter their code—or look up at the sky and press <strong>Stargaze</strong> to browse public planets nearby (see our full <a href="/petit-planet/build-ideas/#island-tours">Island Tour &amp; Entrance Design guide</a>). For live matchmaking, head to <strong>Elsasani Pier</strong> to visit the <a href="/petit-planet/galactic-bazaar/"><strong>Galactic Bazaar</strong></a>, where you can complete Goodman's photo task, join Aleo's Stage games, spin Civilla's Hat-Trick Magic Wheel, trade Gold Stellar flowers with Nimue for Spellbubbles, and host <strong>Best Friend ceremonies</strong>. When visiting a friend's planet, you can also craft and drop a <a href="/petit-planet/materials/#friendship-surprise-box">Friendship Surprise Box</a> for Loomix Footprints tasks.</p>
      {fig('/assets/petit-planet/frames/multiplayer-visit.webp', 'Petit Planet characters gathered around an outdoor table with cake, food, and candlelight', 'Host friends on your planet for outdoor gatherings, watering hybrid flowers, and checking Greenmarket prices.')}
    </section>

    <section id="best-friend">
      <h2>Best Friend Ceremony &amp; Kindred Gate</h2>
      <p class="pp-prose">Beyond your 75-slot YooHoo friend list, Petit Planet lets you bond with up to <strong>5 Best Friends</strong>—unlocking a shared memories space, sailing across the Starsea together, and clearing late-game Luca Arbor co-op milestones:</p>
      <ol class="quick-steps">
        <li>Build your friendship level with a same-server friend through daily visits, chatting, watering crops, and exchanging gifts.</li>
        <li>Once your friendship level meets the threshold, travel together to the <strong>Kindred Gate</strong> at the <strong>Galactic Bazaar harbor</strong>.</li>
        <li>Send a <strong>Best Friend request</strong> at the Kindred Gate to trigger the Best Friend Ceremony cutscene and lock in your shared Best Friend slot.</li>
      </ol>
    </section>

    <section id="eco-vitality">
      <h2>Eco Vitality &amp; Visitor Permissions (Community-Reported)</h2>
      <p class="pp-prose">In Version 1.0 (community-reported), visitor gathering on another player's star is governed by multiplayer <strong>Eco Vitality</strong> limits to protect the host's ecosystem. If a visitor cannot use tools or gather materials on your planet, check your <strong>Visitor Management</strong> settings in-game as host and explicitly toggle harvesting permissions on.</p>
    </section>

    <section id="gifting-coop">
      <h2>Best Co-Op Activities &amp; Gifting Friends</h2>
      <ul>
        <li><strong>Boost flower mutations:</strong> Having friends water your paired flowers significantly raises rare hybrid odds (<a href="/petit-planet/flower-breeding/">flower breeding guide</a>).</li>
        <li><strong>Sell at better Greenmarket rates:</strong> Check a friend's Greenmarket crop prices before selling big harvests (<a href="/petit-planet/dough-farming/">Dough guide</a>).</li>
        <li><strong>Gift Duo Travel Passes:</strong> Duo and Wonder Duo Season of Snowfall passes include a giftable companion pass for a friend on your YooHoo list (<a href="/petit-planet/monetization/">pricing details</a>).</li>
        <li><strong>Msafiri Co-Op Expedition note (Dec 2026 hotfix):</strong> HoYoverse temporarily disabled the cancel button on Msafiri's Co-Op Expedition while resolving a tracking bug—finishing all expedition steps still delivers full rewards (<a href="/petit-planet/updates/#patch-notes">patch tracker</a>).</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_platforms() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("specs", "Download Size & PC Requirements"),
        ("mac", "Mac / macOS Status"),
        ("steam-deck", "Steam Deck & Controller Support"),
        ("offline-save", "Offline Mode & Autosave"),
    ])
    faqs = [
        ("Is Petit Planet coming to Nintendo Switch 1 or PS5?", "No. Nintendo Switch 1, PS5, and Xbox have no announced versions. Only Nintendo Switch 2 is officially scheduled for 2027."),
        ("Can you play Petit Planet on Mac or macOS?", "No native macOS version exists, and the official iOS/iPadOS App Store listing (id6776621908) does not enable Apple Silicon Mac downloads. Intel Macs can run the official Windows PC client via Boot Camp, while Apple Silicon workarounds like PlayCover, CrossOver, and Parallels are unofficial and carry crash or Fair Play account risks."),
        ("How many GB is Petit Planet on PC, iOS, and Android?", "Official Recommended Devices notices list 18 GB of free storage on PC (SSD recommended), 10 GB on iOS, and 12 GB on Android."),
        ("Does Petit Planet support controllers or Steam Deck at launch?", "No native controller support is available in the Version 1.0 launch build (official FAQ 167464 recommends keyboard and mouse on PC, with controller support planned for future updates). Petit Planet is not natively on Steam; Steam Deck users rely on unofficial Desktop Mode Proton setups with keyboard/mouse input mapping."),
        ("Does Petit Planet work offline or have manual saves?", f"No. Petit Planet requires an active internet connection and automatically saves progress to your HoYoverse cloud account, locked to your chosen server ({SERVER_NAMES_TEXT})."),
    ]
    body = f"""
    <div class="answer-box">
      Petit Planet is live now on <strong>Windows PC</strong> (HoYoPlay, Epic Games Store, and Google Play Games PC), <strong>iOS</strong>, and <strong>Android</strong> (compatible with HarmonyOS; emulators not supported), with <strong>Nintendo Switch 2 planned for 2027</strong>. There is <strong>no native macOS version</strong> (<a href="/petit-planet/mac/">full Mac options &amp; limits</a>), and native <strong>controller support is not available in Version 1.0</strong>.
    </div>

    <div class="table-wrap">
      <table>
        <thead><tr><th>Platform</th><th>Status</th><th>Price</th><th>Online Sub</th><th>Crossplay / Account Sync</th></tr></thead>
        <tbody>
          <tr><td><strong>Windows PC</strong> (HoYoPlay / Epic / Google Play Games)</td><td><span class="tag yes">Live (Dec 4, 2026)</span></td><td>Free-to-Play</td><td>None</td><td><span class="tag yes">Same-Server Sync</span> Shared HoYoverse Account; PC/mobile same-server play community-verified</td></tr>
          <tr><td><strong>iOS / iPadOS</strong> (App Store)</td><td><span class="tag yes">Live (Dec 4, 2026)</span></td><td>Free-to-Play</td><td>None</td><td><span class="tag yes">Same-Server Sync</span> Shared HoYoverse Account; PC/mobile same-server play community-verified</td></tr>
          <tr><td><strong>Android</strong> (Google Play; HarmonyOS compatible)</td><td><span class="tag yes">Live (Dec 4, 2026)</span></td><td>Free-to-Play</td><td>None</td><td><span class="tag yes">Same-Server Sync</span> Shared HoYoverse Account; official notice states emulators are not currently supported</td></tr>
          <tr><td><strong>macOS / MacBook</strong> (Apple Silicon &amp; Intel)</td><td><span class="tag no">Not Available</span></td><td>—</td><td>—</td><td>No native Mac client or Mac App Store listing; <a href="/petit-planet/mac/">compare Mac workarounds &amp; Boot Camp</a></td></tr>
          <tr><td><strong>Nintendo Switch 2</strong></td><td><span class="tag tbd">Planned 2027</span></td><td>TBA (F2P expected)</td><td>TBA</td><td><span class="tag tbd">TBD</span> (console launch window &amp; crossplay/transfer rules pending)</td></tr>
          <tr><td><strong>Nintendo Switch 1</strong></td><td><span class="tag no">Not Available</span></td><td>—</td><td>—</td><td>No release plan announced</td></tr>
          <tr><td><strong>PS5 &amp; Xbox Series X|S</strong></td><td><span class="tag no">Not Available</span></td><td>—</td><td>—</td><td>No PlayStation or Xbox version announced</td></tr>
          <tr><td><strong>Steam Deck</strong></td><td><span class="tag tbd">Unofficial (Proton)</span></td><td>Free-to-Play</td><td>None</td><td>No native Steam build or native gamepad support; requires unofficial Proton + keyboard/mouse mapping</td></tr>
        </tbody>
      </table>
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="specs">
      <h2>Official Download Size &amp; Device System Requirements</h2>
      <p class="pp-prose">Download the PC client directly via the <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">official Petit Planet site (HoYoPlay)</a> or the <a href="https://store.epicgames.com/p/petit-planet-5f821d" rel="noopener noreferrer" target="_blank">Epic Games Store</a>. Official Recommended Devices notices (167463 / 167465) specify <strong>18 GB free on PC (SSD recommended)</strong>, <strong>10 GB on iOS</strong>, and <strong>12 GB on Android</strong>:</p>
      {fig('/assets/petit-planet/store-ui/official-device-specs.webp', 'Official Petit Planet Recommended and Minimum Devices specification chart covering PC, iOS, and Android', 'Official HoYoverse launch device chart: 18 GB PC (SSD recommended), 10 GB iOS, and 12 GB Android.', eager=True)}
      <div class="table-wrap">
        <table>
          <thead><tr><th>Platform &amp; Spec</th><th>Minimum (Official)</th><th>Recommended (Official)</th></tr></thead>
          <tbody>
            <tr><td><strong>PC OS</strong></td><td>Windows 8</td><td>Windows 10 (64-bit) or later</td></tr>
            <tr><td><strong>PC CPU</strong></td><td>Intel Core i7-7700 / AMD Ryzen 5 3600 Series</td><td>Intel Core i5 (12th Gen) / AMD Ryzen 5 5600 Series or better</td></tr>
            <tr><td><strong>PC GPU</strong></td><td>NVIDIA GeForce GTX 1060 / AMD Radeon RX 590</td><td>NVIDIA GeForce RTX 2060 / AMD Radeon RX 5600 XT or better</td></tr>
            <tr><td><strong>PC RAM &amp; Storage</strong></td><td>8 GB RAM · DirectX 11.1 · 18 GB free</td><td>16 GB+ RAM · DirectX 11.1+ · 18 GB SSD</td></tr>
            <tr><td><strong>iOS / iPadOS</strong></td><td>iOS 15 · iPhone XS / iPad Air (2019) · 4 GB RAM · 10 GB</td><td>iOS 26+ · iPhone 12 Pro+ / iPad Air (2020)+ · 6 GB+ RAM · 10 GB</td></tr>
            <tr><td><strong>Android</strong></td><td>Android 9 · Snapdragon 855 / Dimensity 1000 / Kirin 990 · 6 GB RAM · 12 GB</td><td>Android 16+ · Snapdragon 8 Gen 1 / Dimensity 9000 / Kirin 9010+ · 8 GB+ RAM · 12 GB</td></tr>
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/store-ui/hoyoplay-library.webp', 'Official HoYoPlay PC launcher screenshot showing the bottom-left game library button and Petit Planet card', 'Install Petit Planet on Windows PC through HoYoPlay: open the bottom-left library icon and select Petit Planet (uninstall any older test client first).')}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="mac">
      <h2>Mac &amp; macOS Status (Apple Silicon vs Intel)</h2>
      <p class="pp-prose">Petit Planet has <strong>no native macOS build</strong>, and HoYoverse has not opted the iOS/iPadOS App Store app (<code>id6776621908</code>) into Apple Silicon Mac App Store downloads. Older <strong>Intel Macs</strong> can run the official Windows version natively through Boot Camp if they meet the GPU and 18 GB storage specs above. On <strong>Apple Silicon Macs (M1–M4)</strong>, community options such as PlayCover, CrossOver, Parallels, or third-party wrappers remain unofficial and face startup crashes or Fair Play account-enforcement risks. Read our full <a href="/petit-planet/mac/">Petit Planet on Mac compatibility &amp; workaround breakdown</a> before testing unofficial tools.</p>
    </section>

    <section id="steam-deck">
      <h2>Controller Support &amp; Unofficial Steam Deck Notes</h2>
      <div class="callout warn">
        <strong>Official Launch FAQ (167464):</strong> Native controller support is <strong>not available</strong> in the current Version 1.0 build. HoYoverse recommends using a keyboard and mouse on PC and states that controller support is planned for future versions.
      </div>
      <p class="pp-prose"><strong>Third-party remapping vs native support:</strong> Mapping keyboard/mouse inputs to a gamepad via Steam Input or third-party tools is not native controller support, and on-screen prompts remain keyboard/mouse. <strong>Unofficial Steam Deck workaround:</strong> Because Petit Planet is not natively listed on Steam and does not officially support Linux/Proton, handheld testing is community-driven—players install the HoYoPlay Windows launcher in Desktop Mode as a non-Steam game under Proton with a keyboard/mouse control layout, and compatibility can break after launcher updates.</p>
    </section>

    <section id="offline-save">
      <h2>Offline Mode, Autosave &amp; {len(SERVERS)}-Server Lock</h2>
      <p class="pp-prose">Petit Planet is an always-online live-service life simulator with <strong>automatic cloud saving</strong> linked to your HoYoverse account. There is no offline single-player mode. Official Launch FAQ (167464) confirms {len(SERVERS)} separate servers—<strong>{esc(SERVER_NAMES_TEXT)}</strong>—where data is completely independent and <strong>server transfers are not supported</strong> (Asia and TW,HK,MO are separate servers even though both reset at UTC+8). Check our <a href="/petit-planet/multiplayer/">multiplayer guide</a> before creating your character.</p>
    </section>
    """
    return body, faqs, []


def build_flower_breeding() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("rules", "Core Rules & Daily Caps"),
        ("layouts", "2×2 & Dual-Row Layouts"),
        ("recipes", f"All {FLOWER_FAMILIES_COUNT} Flower Hybrid Chains"),
        ("families", "Hair Dye & Seasonal Tips"),
    ])
    starter_rows = "".join(
        f'<tr id="flower-{esc(f["slug"])}">'
        f'<td><strong>{esc(f["en_name"])}</strong><br><small>{esc(f["en_source"])}</small></td>'
        f'<td><strong>{esc(f["en_target"])}</strong></td>'
        f'<td>{esc(f["en_chain"])}</td>'
        f'<td>{esc(f["en_use"])}</td>'
        f"</tr>"
        for f in STARTER_FLOWERS
    )
    explore_rows = "".join(
        f'<tr id="flower-{esc(f["slug"])}">'
        f'<td><strong>{esc(f["en_name"])}</strong><br><small>{esc(f["en_source"])}</small></td>'
        f'<td><strong>{esc(f["en_target"])}</strong></td>'
        f'<td>{esc(f["en_chain"])}</td>'
        f'<td>{esc(f["en_use"])}</td>'
        f"</tr>"
        for f in EXPLORE_FLOWERS
    )
    faqs = [
        ("Why did my rare hybrid flower turn back into a common color?", "Community breeding logs note that rare hybrid plants revert to a common color after repeated harvests (commonly observed around 5 harvests for Gold, 6 for Purple, and 7 for Blue). Keep dedicated breeding parent pairs unharvested."),
        ("Can two different flower species crossbreed in Petit Planet?", "No. You must plant two mature flowers of the exact same species next to each other with an empty adjacent soil tile."),
        ("Is there a daily cap on how many rare hybrid flowers can sprout?", "Community gardening logs note daily quality spawn limits of roughly 10 Blue, 8 Purple, and 6 Gold new hybrid sprouts per reset. Surround common beds you are not breeding with path tiles so they do not consume your daily high-tier cap."),
        ("How do you increase rare flower mutation chances?", "Water both parent flowers every day before the 06:00 server reset, and have visiting friends, Neighbors, or a Friend Star water the same beds."),
    ]
    body = f"""
    <div class="answer-box">
      Plant two mature flowers of the <strong>same species</strong> beside an empty tile, water daily before 06:00, and leave parent pairs unharvested so rare <strong>Violet, Black Velvet, Starlace, Nightstar, Champagne, and Frostwhite</strong> hybrids never revert. Covers all <strong>{FLOWER_FAMILIES_COUNT} flower families</strong> (<a href="/petit-planet/zh-tw/flower-breeding/" lang="zh-Hant">繁體中文配種配方表</a>).
    </div>

    <figure class="lead-figure"><img src="/assets/petit-planet/frames/flower-layout.webp" width="960" height="540" alt="Petit Planet central plaza with outdoor tables, balloons, market stalls, and the glowing Luca Arbor" fetchpriority="high"></figure>

    <section id="rules">
      <h2>Core Rules, Daily Caps &amp; Highland Unlocks</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <ol class="quick-steps">
        <li><strong>Same species only:</strong> Only two mature flowers of the exact same species can crossbreed.</li>
        <li><strong>Leave an adjacent empty tile:</strong> Keep at least one empty soil tile touching both parent plants horizontally or vertically for the new sprout.</li>
        <li><strong>Water daily before 06:00 reset:</strong> Both parents must be watered each day (rain and snow count automatically) before the <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server reset</a>.</li>
        <li><strong>Stack visitor watering boosts:</strong> Having visiting friends (<a href="/petit-planet/multiplayer/">multiplayer guide</a>), Neighbors, or a Friend Star water your beds boosts rare mutation odds.</li>
        <li><strong>Protect your daily spawn cap (Community-Reported):</strong> Garden logs observe daily caps around <strong>10 Blue, 8 Purple, and 6 Gold</strong> new hybrid sprouts. Frame decorative beds you do not want breeding with stone paths so common species never eat your Gold quota.</li>
        <li><strong>Prevent color reversion &amp; unlock Highland base colors:</strong> Rare hybrids revert after repeated picking (roughly 5 harvests for Gold, 6 for Purple, 7 for Blue). Keep dedicated parent plants untouched, and upgrade your <strong>Luca Arbor to Lv. 13</strong> to unlock Highland base colors (Teal Daisy/Lily/Mooncycle Rose and Green Sunflower).</li>
      </ol>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="layouts">
      <h2>Best Garden Layouts (Dual-Row Paired &amp; 2×2 Self-Cross)</h2>
      <p class="pp-prose">Use a <strong>Dual-Row Alternating Grid</strong> for two-color recipes (such as White × Yellow) and a <strong>2×2 Square Block</strong> with open dirt around the outside for same-color self-crosses (such as Teal × Teal or Mauve × Mauve). Separate species with a 2-tile gap or stone path and relocate full beds using <a href="/petit-planet/map/?preset=four-chunk-farm#planner-tool">Planetmaker multi-select &amp; 4-Chunk Area Load planning</a>.</p>
      <pre class="layout-diagram">Dual-Row Alternating (A × B)        2×2 Self-Cross Block (A × A)
[ Empty ] [ Empty ] [ Empty ]       [ Empty ] [ Empty ] [ Empty ] [ Empty ]
[   A   ] [   B   ] [   A   ]       [ Empty ] [   A   ] [   A   ] [ Empty ]
[   B   ] [   A   ] [   B   ]       [ Empty ] [   A   ] [   A   ] [ Empty ]
[ Empty ] [ Empty ] [ Empty ]       [ Empty ] [ Empty ] [ Empty ] [ Empty ]</pre>
      {fig('/assets/petit-planet/frames/flower-hybrids.webp', 'Petit Planet garden scene with blooming orange and red flower clusters beside a grassy path', 'Keep dedicated parent flower pairs in isolated beds with open soil borders so stray blooms do not mix your target lineage.')}
    </section>

    <section id="recipes">
      <h2>All {FLOWER_FAMILIES_COUNT} Flower Families: Multi-Generation Hybrid Chains</h2>
      <p class="pp-prose">HoYoverse has not published an official flower breeding formula chart; every multi-step chain and harvest reversion threshold below is labeled <strong>Community-Reported</strong> from Version 1.0 breeding logs and cross-checked across English and Asian player charts.</p>
      <h3>Starter &amp; Glenn's Goods Flower Families ({len(STARTER_FLOWERS)})</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Flower &amp; Source</th><th>Target Rare Color</th><th>Community-Reported Multi-Step Chain</th><th>Highlight Value / Use</th></tr></thead>
          <tbody>{starter_rows}</tbody>
        </table>
      </div>
      <h3>Starsea Voyage &amp; Season of Snowfall Flower Families ({len(EXPLORE_FLOWERS)})</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Flower &amp; Source</th><th>Target Rare Color</th><th>Community-Reported Multi-Step Chain</th><th>Highlight Value / Use</th></tr></thead>
          <tbody>{explore_rows}</tbody>
        </table>
      </div>
    </section>

    <section id="families">
      <h2>Breezy Flower Bed Uses &amp; Free Hair Dye Exchange</h2>
      <p class="pp-prose">Collect starter seeds from Glenn's Goods (<a href="/petit-planet/hexia-vs-taffeh/">Hexia vs Taffeh native sets</a>) and dig wild Starsea Voyage seedlings (<a href="/petit-planet/starsea-voyage/">Starsea Voyage islets</a>) to complete all {FLOWER_FAMILIES_COUNT} families. Prioritize the five Starsea &amp; winter Gold-tier targets—<strong>Winter Adonis (Frostwhite), Bellflower (Starlace), Purple Stock (Nightstar), Canna (Champagne), and Moss Rose (Alpenglow/Amberglow)</strong>—and bring surplus Gold Stellar blooms to <strong>Nimue at the Galactic Bazaar</strong> to exchange for free <strong>Spellbubbles</strong> (highlight hair dye pulls) without spending Starberries (<a href="/petit-planet/monetization/#hair-dye">hair dye odds</a>). Excess blooms also craft high-value floral tea recipes or sell for steady <a href="/petit-planet/dough-farming/">Dough</a>.</p>
    </section>
    """
    return body, faqs, []


def build_vs_heartopia() -> tuple[str, list[tuple[str, str]], list[str]]:
    faqs = [
        ("Are Petit Planet and Heartopia made by the same company?", "No. Petit Planet is developed and published by HoYoverse (COGNOSPHERE), while Heartopia is developed by XD Entertainment. They use completely separate accounts, currencies, and servers."),
        ("Which game is better for house building: Petit Planet or Heartopia?", "Heartopia offers deeper traditional house construction (cottages to multi-story mansions with blueprint sharing), while Petit Planet focuses on sculpting an entire floating planet's terrain, coastline, and sky."),
        ("Which game is on Steam and which is on Nintendo Switch 2?", "Heartopia is available on Steam, iOS, and Android with no announced Switch version. Petit Planet is on HoYoPlay, Epic Games Store, iOS, and Android, with a Nintendo Switch 2 version confirmed for 2027."),
        ("Why do some long-time Heartopia players also try Petit Planet?", "Community discussions frequently point to four contrasts: Petit Planet's 10 movable animal Neighbors build quick emotional attachment, Heartopia's lulls between major seasonal events leave veterans looking for a second cozy sim, Heartopia's gacha furniture feels harder for F2P accounts to chase, and builders who want giant full-scale castle plots look for wider terrain freedom."),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Choose Heartopia</strong> if you want a grounded seaside town, organic neighborhood multiplayer, and deep multi-story house building on Steam/mobile. <strong>Choose Petit Planet</strong> if you want full-planet terraforming (land, coasts, and skies), whimsical Starsea voyages with animal Neighbors, and upcoming Nintendo Switch 2 support.
    </div>

    <div class="table-wrap">
      <table>
        <thead><tr><th>Category</th><th>Petit Planet (HoYoverse)</th><th>Heartopia (XD Entertainment)</th></tr></thead>
        <tbody>
          <tr><td><strong>Global Launch</strong></td><td>December 4, 2026 (Version 1.0)</td><td>January 2026 (Live Service)</td></tr>
          <tr><td><strong>Platforms</strong></td><td>PC (HoYoPlay, Epic, Google Play Games), iOS, Android; <strong>Switch 2 in 2027</strong></td><td>PC (<strong>Steam</strong>), iOS, Android; no Switch version announced</td></tr>
          <tr><td><strong>World Structure</strong></td><td>Personal floating mini-planet + Starsea Voyage islets + Galactic Bazaar</td><td>Contiguous shared-world seaside town with persistent neighborhoods</td></tr>
          <tr><td><strong>Building Focus</strong></td><td>Full-planet terraforming (hills, coastlines, sky tint) via Planet Maker App</td><td>Deep architectural house building + 1,000+ outfits + blueprint sharing</td></tr>
          <tr><td><strong>NPCs &amp; Companions</strong></td><td>{NEIGHBORS_COUNT} free animal-like Neighbors moving onto your planet + {STAFF_COUNT} coordinators</td><td>Town NPCs (Doris, hobby mentors) + adoptable cats &amp; pets</td></tr>
          <tr><td><strong>Multiplayer Style</strong></td><td>Visit friends' planets (up to 7 guests, offline Star Codes) + Galactic Bazaar</td><td>Shared open town neighborhoods, watering groups, and town events</td></tr>
          <tr><td><strong>Core Hobbies</strong></td><td>Farming, flower crossbreeding, fishing, bugs, cooking, StarDash deliveries</td><td>Fishing, cooking, gardening, birdwatching, insect catching, music</td></tr>
          <tr><td><strong>Monetization</strong></td><td>Cosmetic Starsea Call gacha (4 banner groups, 10-pull pity, non-expiring Curio Cloth/Blocks/Yarn), 30-day Planet Nurturing Pass, Solo/Duo Travel Passes</td><td>Free-to-play with high-value passes, cosmetic fashion/housing gacha, and seasonal event passes</td></tr>
          <tr><td><strong>Daily Reset</strong></td><td>06:00 server time ({esc(SERVER_NAMES_TEXT)} — {len(SERVERS)} independent servers)</td><td>Daily server schedule + rotating weather events (Rainbow/Snow)</td></tr>
          <tr><td><strong>Account Link</strong></td><td>HoYoverse Account (separate from Heartopia)</td><td>XD / Steam Account (separate from Petit Planet)</td></tr>
        </tbody>
      </table>
    </div>

    <div class="media-grid">
      {fig('/assets/petit-planet/frames/beginner-planetmaker.webp', 'Petit Planet outdoor table and garden decor preview shown in an illustrated scrapbook layout', 'Petit Planet centers on decorating and sculpting your own private floating planet.', eager=True)}
      {fig('/assets/petit-planet/frames/neighbors-voyage.webp', 'Petit Planet farm harvest scene alongside animal Neighbor Yunguo', 'Move in up to 10 free Version 1.0 animal Neighbors who live and help around your planet.')}
    </div>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="gameplay-monetization">
      <h2>Building, Multiplayer &amp; Monetization Differences</h2>
      <p class="pp-prose"><strong>World &amp; Social Feel:</strong> Heartopia feels closer to a bustling shared coastal town where you run into other players naturally while pursuing hobbies like birdwatching or rainbow-weather fishing. Petit Planet feels closer to <em>Animal Crossing</em> in space—your planet stays completely private until you invite friends via <a href="/petit-planet/multiplayer/">YooHoo or Star Codes</a>, while public socializing happens at the Galactic Bazaar.</p>
      <p class="pp-prose"><strong>Gacha &amp; F2P Clarity:</strong> Both titles are free-to-play and monetize cosmetics rather than combat power. Petit Planet publishes full Starsea Call drop tables and permanent Curio Cloth/Yarn carryover (see our <a href="/petit-planet/monetization/">monetization breakdown</a>) and keeps all {NEIGHBORS_COUNT} Neighbors free. In Heartopia, paid passes are widely praised for strong furniture value, while limited gacha sets feel tighter for free-to-play collectors (read our <a href="/guides/is-heartopia-pay-to-win/">Heartopia F2P &amp; pass value guide</a>).</p>
    </section>

    <section id="player-experience-gaps">
      <h2>What Long-Time Players Notice After Playing Both</h2>
      <p class="pp-prose">Since Petit Planet launched in December 2026, many early Heartopia players have tested both cozy sims side by side. Across community feedback, four everyday differences stand out more than spec sheets alone:</p>
      <div class="card-grid">
        <div class="info-card">
          <h3>NPC Depth &amp; Emotional Attachment</h3>
          <p>Petit Planet's {NEIGHBORS_COUNT} movable animal Neighbors have distinct personalities, gift loops, and daily chores that make your planet feel lived-in within the first two weeks (<a href="/petit-planet/neighbors/">full roster</a>). Heartopia's town is large and scenic, but town NPCs offer fewer deep relationship moments outside hobbies and pets.</p>
        </div>
        <div class="info-card">
          <h3>Event Pacing &amp; Between-Update Lulls</h3>
          <p>Heartopia's seasonal celebrations and paid passes create exciting spikes, yet players often report quiet lulls once a major event wraps up (check the <a href="/guides/updates/">Heartopia update schedule</a>). Many cozy players rotate Petit Planet's 06:00 daily loop and Starsea voyages during those quieter weeks.</p>
        </div>
        <div class="info-card">
          <h3>House Architecture vs. Full-Scale Space</h3>
          <p>Heartopia remains unmatched for detailed multi-story cottages, interiors, and shareable blueprints, though ambitious builders hoping for a giant, full-scale castle frequently run into plot size and height limits. Petit Planet trades intricate indoor architecture for open <a href="/petit-planet/map/">{MAP_WIDTH}×{MAP_HEIGHT} planet terraforming</a> and sky customization (read our full <a href="/petit-planet/review/">Petit Planet 2026 Review</a> for pros and cons).</p>
        </div>
        <div class="info-card">
          <h3>F2P Cosmetics &amp; Progression Feel</h3>
          <p>Even paying Heartopia fans note that chasing limited gacha furniture purely through gameplay can feel restrictive outside occasional free pass waves. Petit Planet separates core gameplay progression and all {NEIGHBORS_COUNT} Neighbors from Starsea Call banners. See what veterans want changed next in our <a href="/guides/player-feedback-wishlist/">Heartopia player feedback wishlist</a>.</p>
        </div>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="which-to-play">
      <h2>Which Cozy Sim Should You Play First?</h2>
      <div class="card-grid">
        <div class="info-card">
          <h3>Start With Petit Planet If You Want…</h3>
          <ul>
            <li>Complete terraforming control over a private floating planet (<a href="/petit-planet/map/">map planner</a>).</li>
            <li>Animal Neighbors who move in, help water crops, and gift keepsakes (<a href="/petit-planet/neighbors/">roster</a>).</li>
            <li>Planned Nintendo Switch 2 support alongside PC and mobile (<a href="/petit-planet/platforms/">specs</a>).</li>
          </ul>
        </div>
        <div class="info-card">
          <h3>Start With Heartopia If You Want…</h3>
          <ul>
            <li>Native Steam launch with a shared, lively seaside town.</li>
            <li>Intricate multi-story house building, pets, and weather-based collection hunts.</li>
            <li>Ready to try Heartopia? Browse our <a href="/beginner-guide/">Heartopia Beginner Guide</a> on the main site.</li>
          </ul>
        </div>
      </div>
    </section>
    """
    return body, faqs, []


def build_about() -> tuple[str, list[tuple[str, str]], list[str]]:
    body = f"""
    <div class="pp-prose">
      <p>This <strong>Petit Planet</strong> guide section on Heartopia.Life is an independent, unofficial fan resource built for English-speaking players across Windows PC, iOS, and Android. It is not affiliated with, endorsed by, or sponsored by HoYoverse or COGNOSPHERE.</p>
      {fig('/assets/petit-planet/frames/build-entrance-bridge.webp', 'Petit Planet Version 1.0 in-game view showing the Season of Snowfall, Event Center, Starsea Call, Starcove, Loomix Footprints, Planetmaker, and Backpack shortcuts', 'Version 1.0 live client HUD used to verify menu paths, shortcuts, and feature unlocks across our Petit Planet guides.', eager=True)}
      <h2>What This Section Covers</h2>
      <ul>
        <li><strong>Live Rewards &amp; Events:</strong> Active redemption codes ({CODES_COUNT} verified for Version 1.0), <a href="/petit-planet/updates/?server=america#countdown">patch notes and live server countdowns</a> (Season of Snowfall through Feb 22, 2027), and Snowberry Islet puzzle steps.</li>
        <li><strong>Verified Rosters &amp; Interactive Databases:</strong> All {NEIGHBORS_COUNT} official movable Neighbors with dedicated deep-dive guides for <a href="/petit-planet/medowlyn/">Medowlyn</a>, <a href="/petit-planet/heyu/">Heyu</a>, and <a href="/petit-planet/tika/">Tika</a>, {RECIPES_COUNT} searchable cooking recipes, {VA_COUNT} EN/JP voice actor credits, official Starsea Call probability disclosures, and an interactive <a href="/petit-planet/map/?preset=four-chunk-farm#planner-tool">10,000 Area Load Map Planner</a>.</li>
        <li><strong>Practical Gameplay Loops:</strong> Hexia vs Taffeh starter guidance, 06:00 server daily reset tables, Story Memo questline filters, build ideas, mods policy, Version 1.0 review, Incline crafting, rare materials gathering, Galactic Bazaar NPC guides, Dough farming, flower crossbreeding, and multiplayer setup.</li>
      </ul>
      <h2>Editorial Verification Standards</h2>
      <p>Core facts—including Starsea Call drop rates, hair-dye guarantees, Travel Pass rules, official Neighbor rosters, and store listings—are checked directly against official HoYoverse notices, store pages, and current Version 1.0 gameplay footage. Every guide carries an explicit update date at the top so you know which version it reflects (currently <strong>{esc(DATA['version'])}</strong>, checked <strong>{esc(DATA['updated'])}</strong>).</p>
      {fig('/assets/petit-planet/frames/mors-omnidex.webp', 'Petit Planet in-game Omnidex collection screen used to cross-check fish, insects, crops, and item records', 'In-game Omnidex and official HoYoverse Version 1.0 notices anchor our databases, gift tags, and progression tables.')}
      <h2>Corrections &amp; Updates</h2>
      <p>Spotted an expired code, a changed Neighbor gift preference, or a new patch update? Send details through our <a href="/petit-planet/contact/">Petit Planet contact page</a>.</p>
    </div>
    """
    return body, [], []


def build_contact() -> tuple[str, list[tuple[str, str]], list[str]]:
    email = DATA["contact_email"]
    body = f"""
    <div class="pp-prose">
      <p>Use this page to reach the Heartopia.Life editorial team regarding the <strong>Petit Planet</strong> guide section.</p>
      <h2>Editorial Contact</h2>
      <p>Email: <a href="mailto:{esc(email)}">{esc(email)}</a></p>
      <h2>Helpful Reports to Send</h2>
      <ul>
        <li>Newly released or expired Petit Planet redemption codes (<a href="/petit-planet/codes/">Active Codes table</a>).</li>
        <li>Updated Neighbor gift preferences, Bond milestones, or seasonal deadlines (<a href="/petit-planet/neighbors/?group=seasonal">Season of Snowfall roster</a>).</li>
        <li>Corrections to PC/mobile specs, platform availability, or Starsea Call banner schedules.</li>
        <li>Broken links, layout issues, or image problems on mobile or desktop.</li>
      </ul>
      <h2>Game Account &amp; Payment Support</h2>
      <p>Heartopia.Life is an independent fan site and cannot access HoYoverse accounts, recover missing Starberries, or resolve launcher errors. For official account, redemption, or billing support, use the <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">official Petit Planet website</a> or in-game customer service.</p>
      {fig('/assets/petit-planet/store-ui/redeem-portal.webp', 'Official HoYoverse Petit Planet web code redemption portal showing Server, Character Name, and Redemption Code fields', 'Official HoYoverse redemption portal (planet.hoyoverse.com/redeem): contact HoYoverse directly for account, server, or missing-reward issues; email Heartopia.Life for guide corrections only.', eager=True)}
    </div>
    """
    return body, [], []


def build_incline() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("unlock", "Unlock Requirement (Luca Arbor Lv. 13)"),
        ("craft-steps", "How to Craft an Incline"),
        ("placement", "Placement & Terraforming Tips"),
        ("stuck-fixes", "Mission Not Counting? Quick Fixes"),
    ])
    faqs = [
        ("What Luca Arbor level unlocks inclines in Petit Planet?", "Reach Luca Arbor Level 13 to open the Highland Area and receive Mobai's Simple Wooden Ramp Inspo Card recipe."),
        ("What materials do you need to craft a Simple Wooden Ramp?", "Craft a Simple Wooden Ramp at your DIY Bench using 10 Broken Wood and 5 Stone."),
        ("Why did buying or placing a ramp not finish the Craft an Incline task?", "The Craft an Incline and Master of Paths objectives only count when you physically craft a ramp at your DIY Bench. Buying a pre-made ramp from a shop or moving an existing incline will not trigger completion."),
    ]
    body = f"""
    <div class="answer-box">
      Reach <strong>Luca Arbor Lv. 13</strong> for Mobai's <strong>Simple Wooden Ramp</strong> Inspo Card, then craft it at your <strong>DIY Bench</strong> (<strong>10 Broken Wood + 5 Stone</strong>)—buying a ramp will not count.
    </div>

    <figure class="lead-figure"><img src="/assets/petit-planet/frames/incline-terraces.webp" width="960" height="540" alt="Petit Planet multi-level island cliffs connected by crafted wooden and stone inclines leading toward a hilltop house" fetchpriority="high"></figure>

    <section id="unlock">
      <h2>How to Unlock Inclines (Luca Arbor Lv. 13)</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <p class="pp-prose">If no ramp or incline appears in your DIY Bench menu, your planet progression has not reached the Highland unlock milestone yet. Follow these prerequisites in order:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Milestone</th><th>Requirement</th><th>What Unlocks</th></tr></thead>
          <tbody>
            <tr><td><strong>Planet Maker App</strong></td><td>Complete Mobai's early outdoor construction memos</td><td>Overhead placement and multi-select layout tools (<a href="/petit-planet/beginner-guide/#planet-maker">Beginner Guide</a>)</td></tr>
            <tr><td><strong>Simple Wooden Ramp (Incline)</strong></td><td><strong>Luca Arbor Lv. 13</strong> + Highland Area story memo</td><td><strong>Simple Wooden Ramp</strong> Inspo Card from Mobai (clears <em>Craft an Incline</em> &amp; <em>Master of Paths</em>)</td></tr>
            <tr><td><strong>Advanced Landscaping &amp; Campsite</strong></td><td><strong>Luca Arbor Lv. 23</strong> + Meteor Shower story milestone</td><td>Expanded mountain sculpting, cliff edges, and Stargazing Campsite Vignette (uses <a href="/petit-planet/materials/#meteorite-ore">Meteorite Ore</a>)</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="craft-steps">
      <h2>Step-by-Step: Craft an Incline at the DIY Bench</h2>
      <ol class="quick-steps">
        <li>Upgrade your <strong>Luca Arbor to Level 13</strong> by completing daily planet growth memos and Omnigallery donations.</li>
        <li>Speak with <strong>Mobai</strong> during the Highland Area unlock memo to claim the <strong>Simple Wooden Ramp</strong> Inspo Card.</li>
        <li>Gather <strong>10× Broken Wood</strong> (chop trees or grab launch packs from <a href="/petit-planet/codes/">active codes</a>) and <strong>5× Stone</strong>.</li>
        <li>Interact with your <strong>DIY Bench</strong>, select <strong>Simple Wooden Ramp</strong> under terrain/path structures, and press <strong>Craft</strong>.</li>
        <li>The <em>Craft an Incline</em> task completes immediately once the crafting animation finishes—even before placing the ramp outdoors.</li>
      </ol>
      {fig('/assets/petit-planet/frames/incline-ramp-place.webp', 'Petit Planet Planet Maker build view showing a wooden incline and bridge placed beside a green cliff ledge', 'Open Planet Maker to align your crafted incline cleanly against a flat cliff edge or waterway bridge.')}
    </section>

    <section id="placement">
      <h2>Placing Inclines &amp; Connecting Cliffs</h2>
      <ul>
        <li><strong>Flat cliff face required:</strong> Clear trees, flowers, and rocks along the base and top tiles of the cliff edge before snapping the incline into place in Planet Maker.</li>
        <li><strong>Leave a 1-tile landing pad:</strong> Keep at least one unobstructed tile at the top and bottom of every ramp so Neighbors and visitors can walk up smoothly.</li>
        <li><strong>Check ramp width before terraforming:</strong> A <strong>Simple Wooden Ramp</strong> uses a <strong>1×3</strong> footprint, whereas upgraded stairs and slopes (such as Grassy Ramp, Mossy Stone Slope, and Garden/Park/Fluorite Steps) use <strong>2×3</strong>—verify cliff support and building spacing on our <a href="/petit-planet/map/?preset=mountain-terraces#planner-tool">Mountain Terraces Map Planner preset</a>.</li>
        <li><strong>Move whole builds safely:</strong> Use Planet Maker's upper-right three-dot menu for multi-select if you need to shift nearby <a href="/petit-planet/flower-breeding/">flower breeding beds</a> out of the way.</li>
      </ul>
      {render_tool_strip(
        "Plan terraced inclines & Lv. 13 unlocks:",
        [
          ("Load Mountain Terraces Planner (Lv. 25) →", "/petit-planet/map/?preset=mountain-terraces#planner-tool", True),
          ("Filter Lv. 13 Questline Milestone →", "/petit-planet/questline/?q=Incline", False),
        ],
      )}
    </section>

    <section id="stuck-fixes">
      <h2>Why Isn't "Craft an Incline" Completing?</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Problem</th><th>Cause</th><th>Fix</th></tr></thead>
          <tbody>
            <tr><td><strong>No incline recipe in DIY Bench</strong></td><td>Luca Arbor is still below Level 13 or Mobai's Inspo Card has not been learned from your bag.</td><td>Reach Lv. 13, finish Mobai's Highland memo, and open your inventory to learn the Simple Wooden Ramp Inspo Card.</td></tr>
            <tr><td><strong>Bought or placed a ramp, still 0/1</strong></td><td>Mission strictly tracks the DIY Bench crafting action, not shop purchases or relocation.</td><td>Craft one fresh Simple Wooden Ramp (10 Broken Wood + 5 Stone) directly at your DIY Bench.</td></tr>
            <tr><td><strong>Need an incline on your island before Lv. 13</strong></td><td>Terrain layout feels blocked while leveling your Luca Arbor.</td><td>Use Planet Maker to shift key stations onto the main tier first, or browse shared planet layout Star Codes until Lv. 13 unlocks full DIY crafting.</td></tr>
          </tbody>
        </table>
      </div>
    </section>
    """
    return body, faqs, []


def build_snowberry_islet() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("blueberry-puzzle", "Blueberry Puzzle 4-Step Solution"),
        ("snowberry-chest", "Wandering Star & Chest Rewards"),
        ("winter-activities", "Season of Snowfall Activities"),
        ("seasonal-rewards", "Keepsakes, Furniture & Deadlines"),
    ])
    faqs = [
        ("How do you solve the Blueberry Puzzle on Snowberry Islet?", "Find the single Blueberry Seedling inside the pink-tile ring on the lower level near the Traveler's Audio Log, dig it up with Precision Farming set to Dig Only, carry it up the wooden stairs to the fenced blueberry bed beside the windmill, and plant it in the single empty soil tile to spawn the purple Wandering Star."),
        ("Where is Snowberry Islet located in Petit Planet?", "Snowberry Islet is a Season of Snowfall winter Starsea Voyage destination inside Hexia Zone H84, active through February 22, 2027 (05:59:59 UTC+8)."),
        ("When does the Season of Snowfall winter event end?", "Season of Snowfall runs from December 11, 2026 through February 22, 2027 (05:59:59 UTC+8). Travel Pass purchases close three hours earlier at 02:59:59 UTC+8 on February 22."),
    ]
    body = f"""
    <div class="answer-box">
      Dig the lone <strong>Blueberry Seedling</strong> in the lower pink-brick ring (<em>Dig Only</em>), climb the stairs to the windmill, and plant it in the empty bed slot to spawn the purple <strong>Wandering Star</strong>.
    </div>

    <figure class="lead-figure"><img src="/assets/petit-planet/frames/snowberry-island.webp" width="960" height="540" alt="Petit Planet Season of Snowfall snowy islet exploration path surrounded by frosted pine trees and winter terrain" fetchpriority="high"></figure>

    <section id="blueberry-puzzle">
      <h2>Snowberry Islet Blueberry Puzzle: 4-Step Solution</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <p class="pp-prose">When you land on <strong>Snowberry Islet</strong> during Season of Snowfall, the carrot-shaped Traveler's Audio Log hints at <em>"The Blueberry's Epic Solo Journey"</em>—meaning one stray blueberry plant is separated from the main windmill patch:</p>
      <ol class="quick-steps">
        <li><strong>Find the lone seedling:</strong> Stay on the lower snowy terrace near the fenced flower boxes and the carrot-shaped <strong>Traveler's Audio Log</strong>. Spot the single <strong>Blueberry Seedling</strong> sitting alone inside a small ring of pink bricks.</li>
        <li><strong>Switch to Precision Farming (Dig Only):</strong> Equip your shovel, open <strong>Precision Farming</strong>, and set the mode to <strong>Dig Only</strong> so you uproot the whole Blueberry Seedling cleanly into your inventory instead of harvesting or clearing it.</li>
        <li><strong>Climb to the windmill flowerbed:</strong> Walk up the wooden stairs to the upper terrace beside the windmill and inspect the fenced blueberry patch—one dirt tile in the grid is empty.</li>
        <li><strong>Plant and claim the Wandering Star:</strong> Select the <strong>Blueberry Seedling</strong> from your farming quickslot and plant it into that bare tile. A purple <strong>Wandering Star</strong> spawns immediately on the snow beside the bed.</li>
      </ol>
      <div class="callout warn">
        <strong>Do not leave without the chest:</strong> Before departing Snowberry Islet, check right beside the wooden windmill stairs for the island's bonus <strong>treasure chest</strong> containing extra seasonal materials.
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="snowberry-chest">
      <h2>Snowberry Islet Checklist &amp; Other Winter Islets</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Winter Islet / Objective</th><th>Zone / Access</th><th>Key Action &amp; Reward</th></tr></thead>
          <tbody>
            <tr><td><strong>Snowberry Islet (Blueberry Puzzle)</strong></td><td>Season of Snowfall · Hexia Zone H84</td><td>Move lone pink-tile Blueberry Seedling to upper windmill flowerbed → Purple <strong>Wandering Star</strong> + stair-side chest.</td></tr>
            <tr><td><strong>Snowspring Planet &amp; Story Volumes</strong></td><td>Season of Snowfall seasonal route</td><td>Follow sequential winter chapters (starting with Vol. 1 <em>Snowstorm at the Hot Springs</em>) and meet the 3 seasonal Neighbors.</td></tr>
            <tr><td><strong>Daily Snowman &amp; Snow Clearing</strong></td><td>Home Planet during winter snowfall</td><td>Build snowmen for <strong>Pure Snowflakes</strong> and clear snow piles for <strong>Snow Crystals</strong> to craft seasonal furniture.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="winter-activities">
      <h2>Season of Snowfall Winter Event Overview</h2>
      <p class="pp-prose"><strong>Season of Snowfall</strong> is Petit Planet's first Version 1.0 seasonal event, running from <strong>December 11, 2026 to February 22, 2027 (05:59:59 UTC+8)</strong>. Alongside winter Starsea islets like Snowberry Islet, focus on three time-limited goals before the seasonal planet drifts away:</p>
      <ul>
        <li><strong>Recruit all 3 seasonal Neighbors:</strong> Meet <a href="/petit-planet/neighbors/?group=seasonal#rebella">Rebella</a>, <a href="/petit-planet/medowlyn/">Medowlyn</a>, and <a href="/petit-planet/heyu/">Heyu</a> twice on Starsea voyages and hit <strong>Bond Lv. 2</strong> before Feb 22 (lower than the usual Bond Lv. 3 requirement).</li>
        <li><strong>Level Neighbor Keepsakes (Free Track):</strong> Each seasonal Neighbor carries 12 Keepsake levels awarding themed furniture, outfit pieces, Lucasprouts, Sea Whistles, Dough, and seasonal emotes.</li>
        <li><strong>Gather Snowflakes &amp; Snow Crystals:</strong> Daily winter weather on your planet lets you build snowmen and clear snow drifts for limited crafting blueprints, including Winter Adonis seeds for <a href="/petit-planet/flower-breeding/">Frostwhite hybrid breeding</a>.</li>
      </ul>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/snowfall-rewards.webp', 'Official Season of Snowfall winter event furniture preview showing Florium Gift Sleigh, Florium Secret Bench, Florium Waltz Pillar, and Medowlyn', 'Participate in Season of Snowfall activities and Keepsake tracks to unlock winter furniture such as the Florium Gift Sleigh, Florium Secret Bench, and Florium Waltz Pillar.')}
        {fig('/assets/petit-planet/frames/medowlyn-snowfall-outfits.webp', 'Official Season of Snowfall Keepsake outfits and reactions showcasing Rebella Rawr, Medowlyn Brush Hair dress, and Heyu Crane Stance hot-spring outfit', 'Keepsake tracks also award seasonal outfits and emotes tied to Rebella, Medowlyn (Brush Hair), and Heyu (Crane Stance).')}
      </div>
      {render_tool_strip(
        "Jump to Season of Snowfall guides & timers:",
        [
          ("Filter All 3 Seasonal Neighbors →", "/petit-planet/neighbors/?group=seasonal", True),
          ("Medowlyn Full Guide →", "/petit-planet/medowlyn/", False),
          ("Heyu Full Guide →", "/petit-planet/heyu/", False),
          ("Feb 22 Countdown Timer →", "/petit-planet/updates/?server=america#countdown", False),
        ],
      )}
    </section>

    <section id="seasonal-rewards">
      <h2>Key Season of Snowfall Deadlines</h2>
      <p class="pp-prose">If you plan to buy the optional Solo or Duo <strong>Season of Snowfall Travel Pass</strong>, note that pass purchasing closes at <strong>02:59:59 UTC+8 on February 22, 2027</strong>—three hours before the season ends at 05:59:59 UTC+8 (see full pass tiers and refund warnings in our <a href="/petit-planet/monetization/#currencies">Monetization &amp; Travel Pass guide</a>). For the concurrent December holiday event (<strong>Jingle! It's Starry Surprise Day!</strong>, Dec 16–28) and latest hotfixes, check our <a href="/petit-planet/updates/#starry-surprise">Petit Planet Updates &amp; Events hub</a> alongside all working <a href="/petit-planet/codes/">active codes</a>.</p>
    </section>
    """
    return body, faqs, []


def build_galactic_bazaar() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("npc-map", "All Bazaar NPCs & Giftarium Quick Table"),
        ("goodman", "Goodman Location & Daily Photo Task"),
        ("aleo", "Aleo's Stage Games (Pitch & Profit / Beat Boogie)"),
        ("magic-wheel", "Civilla & Hat-Trick Magic Wheel"),
        ("giftarium", "Mors's Giftarium & Omni-Vouchers"),
    ])
    faqs = [
        ("How do you complete the Goodman photo task in Petit Planet?", "Travel to the Galactic Bazaar via Elsasani Pier, find the green-and-white rabbit NPC Goodman patrolling near the Bazaar entrance and Notice Board, open text chat beside him, and type a direct photo request such as 'Can you take my picture?' or 'Take a photo of me'."),
        ("Where is the Giftarium in Petit Planet?", "The Giftarium is not in the Galactic Bazaar plaza—it is located inside Mors's Omni-Gallery on your home planet, unlocked after progressing Mors's museum questline around Chapter 4."),
        ("How do you play the Hat-Trick Magic Wheel?", "Redeem or earn Hat-Trick Magic Tickets at the Prize Kiosk, talk to Civilla (the bunny in the purple wizard hat) at the central Galactic Bazaar plaza booth, pick numbers from 1 to 6, and spin for gold, silver, or bronze prizes."),
    ]
    body = f"""
    <div class="answer-box">
      At the <strong>Galactic Bazaar</strong>, chat with <strong>Goodman</strong> by the entrance for his photo task, play <strong>Aleo's Stage</strong> games, and spin <strong>Civilla's Magic Wheel</strong>; find the <strong>Giftarium</strong> inside <strong>Mors's Omni-Gallery</strong>.
    </div>

    <figure class="lead-figure"><img src="/assets/petit-planet/frames/bazaar-magic-wheel.webp" width="960" height="540" alt="Petit Planet Galactic Bazaar scene showing Civilla in a purple wizard hat beside the illuminated Hat-Trick Magic Wheel booth" fetchpriority="high"></figure>

    <section id="npc-map">
      <h2>Galactic Bazaar NPCs &amp; Giftarium Quick Directory</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>NPC / Location</th><th>Where to Find</th><th>Main Task or Shop</th></tr></thead>
          <tbody>
            <tr><td><strong>Goodman</strong> (Green-and-white rabbit)</td><td>Galactic Bazaar entrance, near the Notice Board</td><td>Daily Mingle social prompt: open text chat and ask him to take your photo.</td></tr>
            <tr><td><strong>Aleo</strong> (Pink bunny with star sunglasses)</td><td><strong>Aleo's Stage</strong> inside Galactic Bazaar</td><td>Hosts <em>Pitch &amp; Profit</em> (selling game) and <em>Beat Boogie</em> (rhythm/dance mini-game).</td></tr>
            <tr><td><strong>Civilla</strong> (Purple wizard-hat bunny)</td><td>Central Bazaar plaza (Hat-Trick booth)</td><td>Runs the <strong>Hat-Trick Magic Wheel</strong> (1–6 number draw using Hat-Trick Magic Tickets).</td></tr>
            <tr><td><strong>Prize Kiosk</strong></td><td>Galactic Bazaar central hub</td><td>Exchanges Bazaar rewards and issues <strong>Hat-Trick Magic Tickets</strong>.</td></tr>
            <tr><td><strong>Nimue</strong></td><td>Galactic Bazaar exchange stall</td><td>Trades Gold Stellar flowers (<a href="/petit-planet/flower-breeding/">breeding guide</a>) for free hair-dye Spellbubbles.</td></tr>
            <tr><td><strong>Giftarium</strong> (Mors's shop)</td><td><strong>Inside Omni-Gallery</strong> (Home Planet, ~Ch. 4)</td><td>Spends <strong>Omni-Vouchers</strong> from Omnidex donations on rotating furniture and outfit pieces.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="goodman">
      <h2>Where to Find Goodman &amp; Clear the Photo Task</h2>
      <p class="pp-prose"><strong>Goodman</strong> is a roaming green-and-white rabbit NPC patrolling around the Galactic Bazaar entrance and Notice Board. Unlike standard dialogue NPCs, Goodman reacts directly to chat text:</p>
      <ol class="quick-steps">
        <li>Sail from <strong>Elsasani Pier</strong> to the <strong>Galactic Bazaar</strong> (<a href="/petit-planet/multiplayer/">multiplayer unlock steps</a>).</li>
        <li>Walk near the entrance Notice Board until you spot <strong>Goodman</strong>.</li>
        <li>Stand beside him, open the <strong>text chat box</strong>, and type a clear request such as <code>Can you take my picture?</code> or <code>Take a photo of me</code>.</li>
        <li>Follow his camera prompt to snap the photo and tick off the Daily Mingle objective.</li>
      </ol>
      {fig('/assets/petit-planet/frames/bazaar-stage-night.webp', 'Petit Planet players gathered at the Galactic Bazaar night stage with costumed rabbit NPCs Goodman and Aleo performing under string lights', 'Check the Bazaar entrance and main stage area to spot Goodman and Aleo during evening hub gatherings.')}
    </section>

    <section id="aleo">
      <h2>Aleo's Stage: Pitch &amp; Profit &amp; Beat Boogie</h2>
      <p class="pp-prose">Look for <strong>Aleo</strong>—the pink-and-white rabbit wearing star-shaped sunglasses—hosting activities on <strong>Aleo's Stage</strong>. Completing either stage mini-game counts toward the <strong>Bazaar Peel Palooza</strong> checklist:</p>
      <ul>
        <li><strong>Pitch &amp; Profit:</strong> An AI-judged sales pitch mini-game where you persuade the stage audience to earn Bazaar points.</li>
        <li><strong>Beat Boogie:</strong> A dance and rhythm mini-game on the lit stage that pairs cleanly with friends during <a href="/petit-planet/multiplayer/">Galactic Bazaar meetups</a>.</li>
      </ul>
      {fig('/assets/petit-planet/frames/bazaar-peel-palooza.webp', 'Petit Planet Bazaar Peel Palooza task panel listing Aleo Game (Beat Boogie or Pitch & Profit), Hat-Trick Magic Wheel, Jelly for Goodies, and Cafe Untamed', 'Track all six Galactic Bazaar weekly/event objectives directly inside the Bazaar Peel Palooza checklist.')}
    </section>

    <section id="magic-wheel">
      <h2>How to Play Civilla's Hat-Trick Magic Wheel</h2>
      <ol class="quick-steps">
        <li>Visit the <strong>Prize Kiosk</strong> at the Bazaar or complete daily Bazaar tasks to stock up on <strong>Hat-Trick Magic Tickets</strong>.</li>
        <li>Walk to the glowing wheel booth in the central plaza and speak with <strong>Civilla</strong>.</li>
        <li>Spend a ticket, choose numbers from <strong>1 to 6</strong>, and spin the wheel.</li>
        <li>Matching numbers pay out Bronze, Silver, or Gold grand prizes—including exclusive Bazaar plushies and decorative items.</li>
      </ol>
    </section>

    <section id="giftarium">
      <h2>How to Unlock Mors's Giftarium &amp; Spend Omni-Vouchers</h2>
      <p class="pp-prose">Players often search the Galactic Bazaar for the <strong>Giftarium</strong>, but it actually lives inside <strong>Mors's Omni-Gallery</strong> on your planet. Progress through <a href="/petit-planet/neighbors/#mors">Mors's</a> museum questline (around Chapter 4) to open the Giftarium counter. Every first-time fish, insect, or marine donation you log in the Omnidex earns <strong>Omni-Vouchers</strong>, which buy rotating exclusive furniture sets, gifts, and outfit pieces at the Giftarium.</p>
      {fig('/assets/petit-planet/frames/mors-omnidex.webp', 'Petit Planet Omnidex fish collection gallery showing discovered specimens donated to Mors at the Omni-Gallery', 'Donate first-time catches to Mors to fill your Omnidex and earn Omni-Vouchers for the Giftarium shop.')}
    </section>
    """
    return body, faqs, []


def build_recipes() -> tuple[str, list[tuple[str, str]], list[str]]:
    pot_count = sum(1 for r in RECIPES if r["cookware_key"] == "pot")
    oven_count = sum(1 for r in RECIPES if r["cookware_key"] == "oven")
    blender_count = sum(1 for r in RECIPES if r["cookware_key"] == "blender")
    rows = []
    for idx, r in enumerate(RECIPES):
        badge_cls = "limited" if r.get("hot") else ""
        hot_tag = ' <span class="tag starter">Popular</span>' if r.get("hot") else ""
        row_slug = re.sub(r"[^a-z0-9]+", "-", r["name"].lower()).strip("-")
        aliases = f' {r["aliases"]}' if r.get("aliases") else ""
        lv_val = r.get("level")
        lv_attr = "" if lv_val is None else str(lv_val)
        lv_token = "" if lv_val is None else f" Lv.{lv_val}"
        unlock_tag = r.get("unlock_label") or (f'Chef Lv. {lv_val} · {r["tier"]}' if lv_val is not None else r["tier"])
        search_blob = f'{r["name"]} {r["cookware"]}{lv_token} {r["tier"]} {unlock_tag} {r["ingredients"]} {r["effect"]}{aliases}'
        rows.append(
            f'<tr id="{esc(row_slug)}" data-recipe-row="1" data-order="{idx}" data-name="{esc(r["name"])}" data-level="{esc(lv_attr)}" data-strength="{r["strength"]}" data-cookware="{esc(r["cookware_key"])}" data-search="{esc(search_blob)}">'
            f'<td><strong>{esc(r["name"])}</strong>{hot_tag}<br><small>{esc(unlock_tag)}</small></td>'
            f'<td><span class="tag {badge_cls}">{esc(r["cookware"])}</span></td>'
            f'<td>{esc(r["ingredients"])}</td>'
            f'<td>+{r["strength"]}</td>'
            f'<td>{esc(r["effect"])}</td>'
            f"</tr>"
        )
    toc = render_toc([
        ("recipe-table", f"Searchable {RECIPES_COUNT} Recipes"),
        ("cookware-rules", "Pot vs Oven vs Blender & Unlocks"),
        ("chef-levels", "Chef Level 1–8, Banquet & Rare Tiers"),
        ("dough-tip", "Best Dishes for Dough, Mastery & Gifting"),
    ])
    faqs = [
        ("How do you make Mille-Feuille Cabbage Pot in Petit Planet?", "Cook Mille-Feuille Cabbage Pot in the Cooking Pot at Chef Level 6+ using 1 Purple/Rare Cabbage (Plump or Strange quality), 1 Meat, and 1 Garlic. It restores +60 Strength and grants Quick Tilling I. Using regular-grade Cabbage instead of Rare/Purple Cabbage causes cooking to fail into a Mysterious Dish."),
        ("How do you make Seasonal Veggie BBQ Party in Petit Planet?", "Bake Seasonal Veggie BBQ Party in the Oven at Chef Level 8 (Banquet 4-ingredient slot) using 1 Purple/Rare Potato, 1 Purple/Rare Tomato, 1 Purple/Rare Carrot, and 1 Purple/Rare Cucumber (all four crops must be Purple/Rare or better). It restores +100 Strength and grants Quick Tilling II."),
        ("How do you make Pitaya Berry Bowl and Berry Bloom Milk in Petit Planet?", "Pitaya Berry Bowl (Chef Lv. 7) uses the Cooking Pot with 1 Dragon Fruit, 1 Blueberry, and 1 Milk (+50 Strength, Spreading Joy I). Berry Bloom Milk (Chef Lv. 6) uses the Blender with 1 Purple/Rare Strawberry (Plump or Strange), 1 Flower, and 1 Milk (+60 Strength, Spreading Joy I)."),
        ("How do you make Spicy Smashatouille Rice (Ratatouille Rice) and Seafood Clay Pot Rice?", "Spicy Smashatouille Rice (Chef Lv. 6, often searched as Spicy Smash Ratatouille Rice) uses the Cooking Pot with 1 Purple/Rare Eggplant, 1 Pepper or Chili, and 1 Rice (+70 Strength, Power Spread I). Seafood Clay Pot Rice (Claypot Rice, Chef Lv. 4) uses the Oven with 1 Purple/Rare Seafood and 1 Grain (+70 Strength, Lightfoot I); using regular Fish instead of Rare Seafood makes Fish Baked Clay Pot Rice (+45 Strength)."),
        ("How do you make Simmered Fish and Bamboo Soup and Carrot and Meat Stew?", "Both use the Cooking Pot. Simmered Fish and Bamboo Soup (Chef Lv. 6) takes 1 Purple/Rare Fish, 1 Vegetable, and 1 Bamboo Shoot (+80 Strength, Angler's Strength I). Carrot and Meat Stew (Chef Lv. 4) takes 1 Purple/Plump Carrot and 1 Meat (+50 Strength, Mighty Strike I)."),
        ("How do you make Sea Urchin Lobster Bisque in Petit Planet?", "Use a Cooking Pot at Chef Level 2+ with 1 Sea Urchin and 1 Lobster. It restores 40 Strength."),
        ("How do you make Shrimp & Fish Tempura and Crystal Fish Rice?", "Both are Chef Level 5 Cooking Pot recipes. Shrimp & Fish Tempura takes 1 Fish, 1 Grain, and 1 Purple/Rare Shrimp or Lobster (+80 Strength, Angler's Strength I). Crystal Fish Rice takes 1 Purple/Rare Freshwater Fish, 1 Rice, and 1 Vegetable (+90 Strength, Angler's Strength II)."),
        ("Why did my recipe turn into a Mysterious Dish?", "Using the wrong appliance (for example putting Seasonal Veggie BBQ Party or Seafood Clay Pot Rice in a Cooking Pot instead of an Oven, or Berry Bloom Milk in a Pot instead of a Blender) or missing a required Purple/Plump or Gold/Stellar rarity ingredient causes cooking to fail into a Mysterious Dish."),
    ]
    body = f"""
    <div class="answer-box">
      Search all <strong>{RECIPES_COUNT} verified Version 1.0 recipes</strong> (Chef Lv. 1–8, including 4-ingredient <strong>Banquet</strong> dishes) by dish, cookware (<strong>Cooking Pot</strong>, <strong>Oven</strong>, <strong>Blender</strong>), or ingredient—including <strong>Mille-Feuille Cabbage Pot</strong> (Lv. 6 Pot), <strong>Seasonal Veggie BBQ Party</strong> (Lv. 8 Oven), <strong>Granny's Veggie Fried Rice</strong>, <strong>Pitaya Berry Bowl</strong>, <strong>Berry Bloom Milk</strong>, and <strong>Spicy Smashatouille Rice</strong>.
    </div>

    <div class="filter-bar" role="region" aria-label="Filter Petit Planet cooking recipes">
      <input type="search" id="recipe-search" placeholder="Search dish, ingredient, or buff (e.g. Mille-Feuille, BBQ Party, Banquet, Oven)..." aria-label="Search Petit Planet recipes">
      <select id="recipe-sort" aria-label="Sort cooking recipes">
        <option value="default">Sort: Featured First</option>
        <option value="level-asc">Sort: Chef Level (1–8)</option>
        <option value="strength-desc">Sort: Highest Strength</option>
        <option value="name-asc">Sort: Name (A–Z)</option>
      </select>
      <div class="filter-chips">
        <button type="button" class="filter-chip active" data-recipe-filter="all" aria-pressed="true">All ({RECIPES_COUNT})</button>
        <button type="button" class="filter-chip" data-recipe-filter="pot" aria-pressed="false">Cooking Pot ({pot_count})</button>
        <button type="button" class="filter-chip" data-recipe-filter="oven" aria-pressed="false">Oven ({oven_count})</button>
        <button type="button" class="filter-chip" data-recipe-filter="blender" aria-pressed="false">Blender ({blender_count})</button>
      </div>
    </div>
    <div class="filter-status">
      <span id="recipe-filter-status" aria-live="polite">Showing {RECIPES_COUNT} of {RECIPES_COUNT} verified cooking recipes</span>
      <button type="button" id="recipe-filter-clear" class="filter-clear" hidden>Clear filters</button>
      <button type="button" id="recipe-share-btn" class="pp-share-btn">Copy Share Link</button>
      <span id="recipe-share-status" class="pp-share-status" aria-live="polite"></span>
    </div>

    <div class="table-wrap" id="recipe-table">
      <table>
        <thead>
          <tr><th>Dish &amp; Chef Lv.</th><th>Cookware</th><th>Ingredients (Community-Verified)</th><th>Strength</th><th>Buff / Notes</th></tr>
        </thead>
        <tbody id="recipe-tbody">
          {"".join(rows)}
          <tr id="recipe-empty-row" hidden><td colspan="5">No matching recipes found. Clear filters or try another dish name or ingredient.</td></tr>
        </tbody>
      </table>
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="cookware-rules">
      <h2>Cooking Pot vs Oven vs Blender (How to Unlock Appliances)</h2>
      <p class="pp-prose">Matching the exact appliance is mandatory—even the right ingredients fail if placed into the wrong kitchen station. You start with the <strong>Cooking Pot</strong> during your introductory dinner quest (used for soups, stews, noodles, and <strong>Mille-Feuille Cabbage Pot</strong>); reaching <strong>Cooking Skill Lv. 2</strong> triggers Mobai's <em>More New Kitchen Appliances</em> Life quest to unlock the <strong>Blender</strong> (for drinks like <strong>Berry Bloom Milk</strong>, <strong>Fruity Wheat Milk</strong>, and <strong>Prime Veggie Wheat Blend</strong>), and reaching <strong>Cooking Skill Lv. 4</strong> after raising dish proficiencies unlocks the <strong>Oven</strong> (for baked and banquet dishes like <strong>Seasonal Veggie BBQ Party</strong>, <strong>Seafood Clay Pot Rice</strong>, <strong>Blueberry Souffle</strong>, <strong>Cream Cheese Garlic Bun</strong>, and <strong>Fruit Fiesta Donut</strong>).</p>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/recipes-cooking-ui.webp', 'Petit Planet in-game cooking screen showing Simple recipe slots, Mushroom Soup Proficiency Level 1, and Cooking Skill badge', 'Track recipe Proficiency Level in the kitchen menu—mastered dishes sell for more Dough and fill StarDash requests.', eager=True)}
        {fig('/assets/petit-planet/frames/recipes-appliances.webp', 'Petit Planet kitchen counter displaying the Cooking Pot, Oven, and Blender side by side', 'Always confirm whether a recipe requires the Cooking Pot, Oven, or Blender before committing rare Purple-tier ingredients.')}
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="chef-levels">
      <h2>Chef Level 1–8 Unlocks, Banquet Slots &amp; Rare Ingredients</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Chef Level</th><th>Unlock Condition</th><th>What Opens Up</th></tr></thead>
          <tbody>
            <tr><td><strong>Chef Lv. 1</strong></td><td>Starter kitchen setup</td><td>Basic 2-ingredient teas, soups, salads, and Steamed Eggs with Meat Patty in the Cooking Pot.</td></tr>
            <tr><td><strong>Chef Lv. 2</strong></td><td>Cook 5 total dishes</td><td>Unlocks the <strong>Blender</strong> via Mobai's appliance quest, plus Seafood soups, Grain Porridge (Mighty Strike I), Tomato Lobster Bisque, and Sea Urchin Lobster Bisque.</td></tr>
            <tr><td><strong>Chef Lv. 3</strong></td><td>Learn 7 total recipes</td><td>Spring Noodle Soup, Country-Style Congee, Shellfish Congee, plus first Purple-tier seafood and fish broths.</td></tr>
            <tr><td><strong>Chef Lv. 4</strong></td><td>200 EXP + 3 Proficient dishes</td><td>Unlocks the <strong>Oven</strong> plus Seafood Clay Pot Rice (Lightfoot I), Fish Baked Clay Pot Rice, Wheat Cake, Fruit-Crusted Baked Fish, Four Seasons Soup, and Baked Rice Pudding.</td></tr>
            <tr><td><strong>Chef Lv. 5</strong></td><td>400 EXP + 25 learned recipes</td><td>3-ingredient Signature dishes: Hearty Fish and Veggie Ramen (Quick Tilling II), Prime Veggie Wheat Blend, Fruity Wheat Milk, Fried Fish and Tomato Pizza, and Crystal Fish Rice.</td></tr>
            <tr><td><strong>Chef Lv. 6</strong></td><td>680 EXP + 200 total dishes cooked</td><td>Mid-late Signature recipes including <strong>Mille-Feuille Cabbage Pot</strong> (Cooking Pot, Rare Cabbage + Meat + Garlic), Berry Bloom Milk (Blender), Spicy Smashatouille Rice, Spicy Lobster Soup (Lightfoot II), and Strawberry Shortcake.</td></tr>
            <tr><td><strong>Chef Lv. 7</strong></td><td>980 EXP + 4 dishes at 3 Chef Hats</td><td>High-tier Signature &amp; Gold/Stellar dishes: Pitaya Berry Bowl, Blueberry Souffle (Oven), Cream Cheese Garlic Bun (Oven), <strong>Dreamy Fish Trio</strong> (+130 Strength, Angler's Strength III), and <strong>Dreamy Miracle Garlic Lobster</strong> (+140 Strength, Lightfoot III).</td></tr>
            <tr><td><strong>Chef Lv. 8 (Banquet)</strong></td><td>High EXP + 8 dishes at 3 Chef Hats</td><td>Unlocks <strong>4-ingredient Banquet dishes</strong>: <strong>Seasonal Veggie BBQ Party</strong> (Oven, 4× Purple crops, +100 Strength, Quick Tilling II), <strong>Granny's Veggie Fried Rice</strong> (Pot, Yunguo loved gift, +110 Strength), <strong>Seabreeze Lobster Stew</strong> (+120 Strength), and <strong>Fruity Rice Cake Trio</strong> (+100 Strength).</td></tr>
          </tbody>
        </table>
      </div>
      <p class="pp-prose">Generic ingredient slots (<em>Fruit</em>, <em>Vegetable</em>, <em>Grain</em>, <em>Fish</em>) accept any item in that category. Whenever a recipe lists a <strong>Purple / Plump / Rare</strong> ingredient—such as Purple Cabbage for <strong>Mille-Feuille Cabbage Pot</strong> or all four Purple crops (Potato, Tomato, Carrot, Cucumber) for <strong>Seasonal Veggie BBQ Party</strong>—every marked slot must be filled with a Purple/Rare (Plump or Strange) or higher harvest, and <em>Dreamy</em> dishes require a <strong>Gold/Stellar</strong> main ingredient. To clear the <strong>Chef Lv. 6 (200 dishes)</strong> and <strong>Lv. 7–8 (3 Chef Hats mastery)</strong> walls efficiently, repeat simple 2-ingredient teas and congees daily to max proficiency hats before committing rare crops.</p>
    </section>

    <section id="dough-tip">
      <h2>Best Recipes for Dough, Stamina Buffs &amp; Gifting</h2>
      <ul>
        <li><strong>Fast farming &amp; gathering buffs:</strong> Cook <strong>Seasonal Veggie BBQ Party</strong> (+100 Strength, <em>Quick Tilling II</em>), <strong>Granny's Veggie Fried Rice</strong> (+110 Strength, <em>Quick Tilling II</em>), or <strong>Hearty Fish and Veggie Ramen</strong> (+90 Strength, <em>Quick Tilling II</em>) before big planting sessions; use <strong>Mille-Feuille Cabbage Pot</strong> (+60 Strength, <em>Quick Tilling I</em>) as a lighter Lv. 6 Pot option, <strong>Carrot and Meat Stew</strong> (<em>Mighty Strike I</em>) for tree/ore clearing, and <strong>Dreamy Miracle Garlic Lobster</strong> (+140 Strength, <em>Lightfoot III</em>) or <strong>Spicy Lobster Soup</strong> (+90 Strength, <em>Lightfoot II</em>) for fast island travel.</li>
        <li><strong>Fishing &amp; co-op sharing buffs:</strong> Cook <strong>Dreamy Fish Trio</strong> (+130 Strength, <em>Angler's Strength III</em>), <strong>Seabreeze Lobster Stew</strong> (+120 Strength, <em>Angler's Strength II</em>), or <strong>Crystal Fish Rice</strong> (+90 Strength, <em>Angler's Strength II</em>) before hunting rare fish; share <strong>Berry Bloom Milk</strong> (+60 Strength), <strong>Fruity Wheat Milk</strong> (+60 Strength), or <strong>Pitaya Berry Bowl</strong> (+50 Strength) for <em>Spreading Joy I</em>.</li>
        <li><strong>Neighbor loved gifts, mastery &amp; Dough:</strong> Donate your first catch to Mors first, then raise easy recipes to <strong>3 Chef Hats (Mastery)</strong> for higher Dough payouts via <a href="/petit-planet/dough-farming/">StarDash &amp; Glenn's Goods</a>. Cook loved dishes like <strong>Granny's Veggie Fried Rice</strong> and <strong>Bamboo Apple Slushie</strong> (<a href="/petit-planet/neighbors/?group=starter#yunguo">Yunguo</a>), <strong>Fruit Fiesta Donut</strong> (<a href="/petit-planet/tika/">Tika</a>), <strong>Di San Xian</strong> (<a href="/petit-planet/heyu/">Heyu</a>), <strong>Cloudlet Cookies</strong> (<a href="/petit-planet/medowlyn/">Medowlyn</a>), and <strong>BBQ Meatshrooms</strong> (<a href="/petit-planet/neighbors/?group=seasonal#rebella">Rebella</a>) for Bond growth (<a href="/petit-planet/neighbors/?group=seasonal">filter seasonal Neighbors</a>).</li>
      </ul>
      {render_tool_strip(
        "Quick recipe & farm tool presets:",
        [
          ("Mille-Feuille Cabbage Pot →", "/petit-planet/recipes/?q=Mille-Feuille#mille-feuille-cabbage-pot", True),
          ("Seasonal Veggie BBQ Party →", "/petit-planet/recipes/?q=Seasonal%20Veggie%20BBQ#seasonal-veggie-bbq-party", False),
          ("Lv. 8 Banquet Recipes →", "/petit-planet/recipes/?q=Banquet", False),
          ("Sort by Highest Strength →", "/petit-planet/recipes/?sort=strength-desc", False),
          ("Oven Recipes Only →", "/petit-planet/recipes/?cookware=oven", False),
          ("Plan 90-Plot Ingredient Farm →", "/petit-planet/map/?preset=four-chunk-farm#planner-tool", False),
        ],
      )}
    </section>
    """
    return body, faqs, [RECIPES_JS]


def build_materials() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("quick-table", "All 8 High-Demand Materials at a Glance"),
        ("dracaena-baobab", "Dracaena Wood & Baobab Wood Locations"),
        ("frostpine-wood", "Frostpine Wood (Welcoming Pine)"),
        ("tree-sap", "Tree Sap & Silkworm Farming"),
        ("meteorite-ore", "Meteorite Ore (Shovel Dirt Mounds)"),
        ("dreamcrown", "Dreamcrown Giant Crops"),
        ("friendship-surprise-box", "Friendship Surprise Box Unlock & Use"),
    ])
    faqs = [
        ("How do you get Meteorite Ore in Petit Planet?", "Do not mine rocks with a pickaxe. After reaching Luca Arbor Level 9, walk around your planet looking for small dark brown dirt mounds and dig them up with your Shovel to collect Meteorite Ore."),
        ("Where do you find Dracaena Wood and Baobab Wood?", "Chop Dragon Blood Trees on Starsea Voyage islets (such as Nightshore Islet) for Dracaena Wood. Chop Baobab Trees in Taffeh mountain zones and Taffeh Starsea islets for Baobab Wood."),
        ("How do you get Frostpine Wood in Petit Planet?", "Sail to Pinespring Islet (or Snowspring Islet) inside Hexia Zone H84 during Season of Snowfall and chop Welcoming Pine trees with your Mattock. You can also dig up saplings to plant at home or buy spare logs from a friend's Trading Rack."),
        ("How do you unlock and use the Friendship Surprise Box?", "Complete the early Brand-New Planet Station story quest to unlock the Friendship Surprise Box Inspo Card, craft it, then bring it when visiting a friend's planet to leave a wrapped gift and complete Loomix Footprints tasks."),
    ]
    body = f"""
    <div class="answer-box">
      Chop <strong>Dragon Blood</strong> (Starsea islets) and <strong>Baobab</strong> (Taffeh) trees for rare wood, open Starsea boxes for <strong>Tree Sap</strong>, and <strong>dig brown dirt mounds with a Shovel</strong> (Lv. 9+) for <strong>Meteorite Ore</strong>.
    </div>

    <figure class="lead-figure"><img src="/assets/petit-planet/frames/materials-dracaena-tree.webp" width="960" height="540" alt="Petit Planet player chopping a Dragon Blood tree on an outer Starsea Voyage islet to harvest Dracaena Wood" fetchpriority="high"></figure>

    <section id="quick-table">
      <h2>Rare Materials &amp; Special Items Quick Reference</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Material / Item</th><th>Where to Find</th><th>Required Tool / Unlock</th><th>Key Use</th></tr></thead>
          <tbody>
            <tr><td><strong>Dracaena Wood</strong></td><td>Starsea Voyage islets (e.g., Nightshore Islet Dragon Blood Trees)</td><td>Star Anchors + Axe / Mattock</td><td>Mid-game furniture blueprints &amp; Neighbor house upgrades</td></tr>
            <tr><td><strong>Baobab Wood</strong></td><td>Taffeh mountain areas &amp; Taffeh Starsea islets (Baobab Trees)</td><td>Highland access / Starsea Voyage + Axe</td><td>Msafiri's house upgrades &amp; savanna furniture sets</td></tr>
            <tr><td><strong>Frostpine Wood</strong></td><td>Hexia Zone H84 — <strong>Pinespring Islet</strong> / Snowspring Islet (Welcoming Pine)</td><td>Season of Snowfall Starsea Voyage + Mattock (or friend's Trading Rack)</td><td>Heyu timed requests, bulletin board orders &amp; winter furniture</td></tr>
            <tr><td><strong>Tree Sap</strong></td><td>Starsea Travel Surprise Boxes/chests (primary) + rare tree-chopping drops</td><td>Starsea Voyages or Mattock on trees</td><td>Early construction &amp; Neighbor residence upgrades</td></tr>
            <tr><td><strong>Meteorite Ore</strong></td><td>Random dark brown dirt mounds on your home planet</td><td><strong>Luca Arbor Lv. 9+</strong> &amp; <strong>Shovel</strong> (not Pickaxe)</td><td>Lv. 23 Stargazing Campsite Vignette &amp; progression milestones</td></tr>
            <tr><td><strong>Dreamcrown Crops</strong></td><td>Home planet grouped farm plots (adjacent 2×3 or double-row beds)</td><td>Fast 1-day crops (wheat/rice/peppers) after unlocking Plump &amp; Strange variants</td><td>High-value mutant harvests for requests, cooking &amp; Dough profit</td></tr>
            <tr><td><strong>Silkworm (Silk Moth)</strong></td><td>Resting on tree trunks after <strong>18:00 (6:00 PM)</strong> server time</td><td>Bug Net (walk slowly to avoid spooking)</td><td>Omnigallery donation; sells to Glenn for 14–18 Dough (winter Satin Moth: 37–48 Dough)</td></tr>
            <tr><td><strong>Friendship Surprise Box</strong></td><td>Crafted after unlocking Inspo Card in <em>Brand-New Planet Station</em></td><td>DIY Bench + visiting a friend's planet</td><td>Wrapped mystery gift for Loomix Footprints social tasks &amp; exclusive furniture</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="dracaena-baobab">
      <h2>Dracaena Wood &amp; Baobab Wood Gathering Routes</h2>
      <p class="pp-prose">Buy <strong>Star Anchors</strong> from Loomix Mart and depart from Elsasani Pier to cycle outer Starsea islets. Use the <strong>Starsea Map</strong> to target Taffeh-biome zones when you need <strong>Baobab Wood</strong> (tall thick-trunk savanna trees, especially needed if you picked <a href="/petit-planet/hexia-vs-taffeh/">Hexia at launch</a>) and Nightshore-type Starsea islets for <strong>Dracaena Wood</strong> from Dragon Blood Trees.</p>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/materials-baobab-trees.webp', 'Petit Planet Taffeh highland cliffs covered with thick-trunked Baobab trees beside blue water', 'Spot thick-trunked Baobab trees along Taffeh mountain terraces and outer Taffeh Starsea zones.')}
        {fig('/assets/petit-planet/frames/starsea-map-ui.webp', 'Petit Planet Starsea Map showing Taffeh Zone T31 progress and Teleport button for material voyages', 'Check zone names and Teleport options on the Starsea Map to farm opposite-galaxy wood efficiently.')}
      </div>
    </section>

    <section id="frostpine-wood">
      <h2>How to Get Frostpine Wood (Welcoming Pine)</h2>
      <p class="pp-prose"><strong>Frostpine Wood</strong> is a Season of Snowfall specialty timber frequently requested by <a href="/petit-planet/heyu/#winter-plum">Heyu (Winter Plum furniture recipes)</a> and winter bulletin board tasks. Sail into <strong>Hexia Zone H84</strong> and land on <strong>Pinespring Islet</strong> (also reported on Snowspring Islet), then chop <strong>Welcoming Pine</strong> trees with your Mattock. To avoid repeated voyages, dig up Welcoming Pine trees or gather saplings to transplant back on your home planet—or visit a same-server friend's <strong>Trading Rack</strong> if you are short for a timed order.</p>
    </section>

    <section id="tree-sap">
      <h2>How to Farm Tree Sap &amp; Catch Silkworms</h2>
      <ul>
        <li><strong>Tree Sap:</strong> Do not waste stamina chopping dozens of home trees hoping for low-rate mattock drops. Instead, loot <strong>Travel Surprise Boxes and treasure chests</strong> during Starsea Voyages—they drop reliable stacks of Tree Sap alongside wood and stone.</li>
        <li><strong>Silkworm (Silk Moth):</strong> Wait until nighttime (<strong>after 18:00 server time</strong>) and walk slowly past tree trunks with your Bug Net ready. Running too close scares Silkworms away. Donate your first specimen to <a href="/petit-planet/galactic-bazaar/#giftarium">Mors's Omni-Gallery</a>, then sell extras to Glenn for 14–18 Dough (look for winter <strong>Satin Moths</strong> at 37–48 Dough during <a href="/petit-planet/snowberry-islet/">Season of Snowfall</a>).</li>
      </ul>
    </section>

    <section id="meteorite-ore">
      <h2>How to Get Meteorite Ore (Use a Shovel, Not a Pickaxe)</h2>
      <p class="pp-prose">The biggest mistake players make when stuck on <strong>Meteorite Ore</strong> is hitting rocks with a pickaxe. Meteorite Ore only begins appearing once your <strong>Luca Arbor reaches Level 9</strong>, spawning as small <strong>dark brown dirt mounds</strong> on your planet's ground. Equip your <strong>Shovel</strong> and dig every mound you spot each day so you have enough stockpiled before the <a href="/petit-planet/questline/?q=Meteorite">Lv. 23 Stargazing Campsite Vignette quest</a> and late <a href="/petit-planet/incline/">terrain upgrades</a>.</p>
    </section>

    <section id="dreamcrown">
      <h2>How to Grow Dreamcrown Giant Crops</h2>
      <p class="pp-prose"><strong>Dreamcrown</strong> crops are rare giant mutations prized for profit and late-game requests. Community farming setups use fast 1-day crops (such as wheat, rice, or peppers) planted in tight adjacent groups (2×3 blocks or double rows) and watered daily. Harvest and cycle <strong>Plump</strong> and <strong>Strange</strong> mutations side-by-side within the same plot block to trigger Dreamcrown formations—pair with <a href="/petit-planet/recipes/?q=Quick+Tilling">Quick Tilling dishes</a> and our <a href="/petit-planet/map/?preset=four-chunk-farm#planner-tool">4-Chunk 90-Plot Farm Planner</a> when resetting large beds.</p>
    </section>

    <section id="friendship-surprise-box">
      <h2>How to Craft &amp; Gift a Friendship Surprise Box</h2>
      <ol class="quick-steps">
        <li>Finish the early <em>Brand-New Planet Station</em> story memo to unlock the <strong>Friendship Surprise Box</strong> Inspo Card.</li>
        <li>Craft the box at your <strong>DIY Bench</strong> and wrap an item inside as a mystery gift.</li>
        <li>Visit a friend's planet through the <a href="/petit-planet/multiplayer/">YooHoo app</a> on the same regional server.</li>
        <li>Place the Friendship Surprise Box on their island to complete the <strong>Loomix Footprints</strong> social mission and unlock themed furniture rewards.</li>
      </ol>
    </section>
    """
    return body, faqs, []


def build_voice_actors() -> tuple[str, list[tuple[str, str]], list[str]]:
    en_confirmed = sum(1 for v in VOICE_ACTORS if not v["en_va"].startswith("TBA"))
    jp_confirmed = sum(1 for v in VOICE_ACTORS if not v["jp_va"].startswith("TBA"))
    rows = []
    for v in VOICE_ACTORS:
        target_href = f'/petit-planet/{esc(v["slug"])}/' if v["slug"] in ("tika", "medowlyn", "heyu") else f'/petit-planet/neighbors/#{esc(v["slug"])}'
        if v["avatar"]:
            lead = (
                f'<div class="avatar-cell">'
                f'<img src="{esc(v["avatar"])}" width="52" height="52" alt="" loading="lazy">'
                f'<div><span class="avatar-name"><a href="{target_href}">{esc(v["name"])}</a></span>'
                f'<span class="avatar-role">{esc(v["role"])}</span></div></div>'
            )
        else:
            lead = (
                f'<div class="avatar-cell">'
                f'<div><span class="avatar-name"><a href="{target_href}">{esc(v["name"])}</a></span>'
                f'<span class="avatar-role">{esc(v["role"])}</span></div></div>'
            )
        rows.append(
            f'<tr id="{esc(v["slug"])}">'
            f'<td>{lead}</td>'
            f'<td><strong>{esc(v["en_va"])}</strong></td>'
            f'<td>{esc(v["jp_va"])}</td>'
            f'<td><small>{esc(v["known_for"])}</small></td>'
            f"</tr>"
        )
    toc = render_toc([
        ("cast-list", f"All {VA_COUNT} Characters (EN & JP)"),
        ("mors-va", "Mors & Yunguo Cast Highlights"),
        ("change-voice", "How to Switch Voice Language"),
    ])
    faqs = [
        ("Who voices Mors in Petit Planet?", "Mors (the Omni-Gallery curator) is voiced by John Patneaude in English and Makoto Furukawa in Japanese."),
        ("Who voices Yunguo and Manna in Petit Planet?", "Suzie Yeung voices both Yunguo and Manna in English. In Japanese, Hinaki Yano voices Yunguo and Hana Hishikawa voices Manna."),
        ("Why are some English or Japanese voice actors listed as TBA?", "HoYoverse has not published a single complete in-game cast sheet for every language yet. Roles without an official announcement or verified actor disclosure are marked TBA until confirmed."),
    ]
    body = f"""
    <div class="answer-box">
      Verified Version 1.0 voice cast covering <strong>{VA_COUNT} major Petit Planet characters</strong> ({en_confirmed} confirmed English VAs and {jp_confirmed} confirmed Japanese VAs)—including <strong>Mors</strong> (John Patneaude EN / Makoto Furukawa JP), <strong>Yunguo</strong> (Suzie Yeung EN / Hinaki Yano JP), <strong>Rebella</strong> (Amber Lee Connors EN), and <strong>Glenn</strong> (Kendell Byrd EN / Ikumi Hasegawa JP). Unannounced credits remain marked <em>TBA</em> rather than guessed.
    </div>

    <div class="table-wrap" id="cast-list">
      <table>
        <thead>
          <tr><th>Character</th><th>English VA</th><th>Japanese VA</th><th>Notable Credits / Notes</th></tr>
        </thead>
        <tbody>{"".join(rows)}</tbody>
      </table>
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="mors-va">
      <h2>Standout Cast Highlights (Mors, Yunguo &amp; Seasonal Trio)</h2>
      <p class="pp-prose">Several HoYoverse favorites appear across both dubs. <strong>Mors</strong>—curator of the Omni-Gallery and <a href="/petit-planet/galactic-bazaar/#giftarium">Giftarium shop</a>—is voiced by <strong>John Patneaude</strong> (EN) and <strong>Makoto Furukawa</strong> (JP, known for Gepard in <em>Honkai: Star Rail</em>). <strong>Suzie Yeung</strong> pulls double duty in English as both starter cultivator <strong>Yunguo</strong> and action actor <strong>Manna</strong>, while <strong>Amber Lee Connors</strong> (Furina in <em>Genshin Impact</em>) voices Season of Snowfall's <strong>Rebella</strong> and <strong>Howard Wang</strong> voices <strong>Heyu</strong>.</p>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/mors-profile-card.webp', 'Official Petit Planet Planet Neighbor Scoop profile card featuring Omni-Gallery curator Mors holding an orange notebook', 'Mors (John Patneaude EN / Makoto Furukawa JP) runs the Omni-Gallery and unlocks the Giftarium.', eager=True)}
        {fig('/assets/petit-planet/frames/voice-cast-group.webp', 'Petit Planet Version 1.0 launch scene showing Yunguo, Medowlyn, and players gathered around a glowing candlelight table', 'Browse loved gifts, Bond unlock levels, and Season of Snowfall deadlines for all 10 movable Neighbors.')}
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="change-voice">
      <h2>How to Switch Voice-Over Language In-Game</h2>
      <ol class="quick-steps">
        <li>Open your in-game <strong>Phone</strong> (press <code>ESC</code> on PC or tap the phone icon on mobile).</li>
        <li>Open <strong>Settings</strong> (gear icon) and switch to the <strong>Language</strong> tab.</li>
        <li>Choose your preferred <strong>Voice-Over Language</strong> (English or Japanese) independently from your on-screen text language.</li>
        <li>Download the selected voice pack if prompted—keep extra free storage beyond the base <a href="/petit-planet/platforms/#specs">18 GB PC / 10–12 GB mobile requirements</a>.</li>
      </ol>
      <p class="pp-prose">Looking for gift preferences and Starsea invite requirements? Check the full searchable <a href="/petit-planet/neighbors/">Petit Planet Neighbors roster</a>.</p>
    </section>
    """
    return body, faqs, []


def build_updates() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("countdown", f"Live Countdown ({MILESTONES_COUNT} Official Timers)"),
        ("update-cycle", "Version 1.1 & Update Cycle"),
        ("starry-surprise", "Jingle! It's Starry Surprise Day! (Dec 16–28)"),
        ("patch-notes", "Dec 4–21 Patch Notes & Hotfixes"),
        ("schedule", "Daily Reset & Official Channels"),
    ])
    server_btns = "".join(
        f'<button type="button" class="pp-server-btn{" is-active" if idx == 0 else ""}" '
        f'data-server-btn="{esc(s["id"])}" aria-pressed="{"true" if idx == 0 else "false"}">'
        f'{esc(s["name"])} ({esc(s["timezone"])})</button>'
        for idx, s in enumerate(SERVERS)
    )
    milestone_rows = []
    for m in COUNTDOWN_MILESTONES:
        attrs = [
            f'data-milestone-row="{esc(m["id"])}"',
            f'data-clock-mode="{esc(m["clock_mode"])}"',
            f'data-title="{esc(m["title"])}"',
            f'data-ended-label="{esc(m["ended_label"])}"',
        ]
        if m.get("target_local"):
            attrs.append(f'data-target-local="{esc(m["target_local"])}"')
        if m.get("target_iso"):
            attrs.append(f'data-target-iso="{esc(m["target_iso"])}"')
        title_cell = (
            f'<a href="{esc(m["href"])}"><strong>{esc(m["title"])}</strong></a>'
            if m.get("href")
            else f'<strong>{esc(m["title"])}</strong>'
        )
        milestone_rows.append(
            f'<tr {" ".join(attrs)}>'
            f'<td>{title_cell}<br><span class="cd-cat">{esc(m["category"])}</span></td>'
            f'<td><span class="cd-pill cd-live" data-row-timer>{esc(m["official_label"])}</span>'
            f'<span class="cd-local-note" data-row-local>{esc(m["official_label"])}</span></td>'
            f'<td><strong>{esc(m["official_label"])}</strong></td>'
            f'<td>{esc(m["action"])}</td>'
            f'</tr>'
        )
    milestone_tbody = "\n          ".join(milestone_rows)

    server_rows = "\n          ".join(
        f'<tr><td><strong>{esc(s["name"])}</strong></td><td><code>{esc(s["timezone"])}</code></td>'
        f'<td><strong>{esc(s["reset"])}</strong></td><td>{esc(s["note"])}</td></tr>'
        for s in SERVERS
    )

    faqs = [
        (
            "Is there a Petit Planet update countdown or Version 1.1 release date?",
            "As of January 1, 2027, HoYoverse has not announced a Version 1.1 client patch date or scheduled maintenance countdown (the latest CMS notice is the December 30 Account Penalty Notice, CMS 168577). Petit Planet runs on Version 1.0 (Season of Snowfall) through February 22, 2027 (05:59:59 UTC+8) with rolling hotfixes (latest December 21); Starry Surprise Day wrapped on December 28 and late-December holiday codes expired December 31, so the next official deadlines are code PTPL1204 expiring January 3 and Seasonal Picks ending January 5.",
        ),
        (
            "What is the Petit Planet update cycle and daily reset time?",
            f"Daily quests, event phases, Balloon Pop spawns, and shop inventories reset every day at 06:00 server time ({SERVER_RESET_FAQ_TEXT}). Unlike fixed 6-week patch schedules, Version 1.0 uses a 10.5-week seasonal arc (Season of Snowfall, Dec 11 to Feb 22) paired with staggered Starsea Call rotations and seamless server-side hotfixes.",
        ),
        (
            "When does Jingle! It's Starry Surprise Day! end and when do Stockings open?",
            "Jingle! It's Starry Surprise Day! runs from December 16 (06:00 server time) to December 28, 2026 (05:59:59 server time). Talk to Mobai starting December 20 to claim and hang your Starry Surprise Stocking, then open your glowing stocking on December 25 for return player gifts.",
        ),
        (
            "How do you fix the Planetmaker damaged terrain bug after landscaping?",
            "Following the mid-December hotfix, open Planet Maker on your in-game phone, tap the [...] menu in the corner, and select Repair Damaged Terrain to restore glitched tiles.",
        ),
    ]
    body = f"""
    <div class="answer-box">
      <strong>No Version 1.1 maintenance countdown is announced yet</strong>: <strong>Version 1.0 (Season of Snowfall)</strong> is live through <strong>Feb 22, 2027 (UTC+8)</strong> with rolling server-side hotfixes (latest <strong>Dec 21</strong> Neighbor hangout fix). Pick your server below to track the live <strong>06:00 daily reset</strong> and all <strong>{MILESTONES_COUNT} official event, banner, and code deadlines</strong> (<a href="/petit-planet/codes/">{CODES_COUNT} active codes</a>).
    </div>

    <section id="countdown" class="pp-countdown-panel" aria-label="Petit Planet Live Update and Reset Countdown">
      <div id="pp-countdown-app" data-milestone-count="{MILESTONES_COUNT}">
        <div class="pp-countdown-head">
          <h2>Live Update, Event &amp; Daily Reset Countdown</h2>
          <span class="pp-server-clock" id="pp-cd-server-clock">Server time · 06:00 daily reset</span>
        </div>
        <div class="pp-server-switch" role="group" aria-label="Select Petit Planet regional server">
          {server_btns}
        </div>
        <div class="pp-countdown-cards">
          <div class="pp-cd-card">
            <span class="pp-cd-kicker">Next Daily Reset (06:00 Server Time)</span>
            <span class="pp-cd-value" id="pp-cd-reset-value">06:00 Server Time</span>
            <span class="pp-cd-sub" id="pp-cd-reset-sub">Select your regional server above to convert to local time.</span>
          </div>
          <div class="pp-cd-card pp-cd-card-alt">
            <span class="pp-cd-kicker" id="pp-cd-next-title">Next Official Milestone</span>
            <span class="pp-cd-value" id="pp-cd-next-value">Jan 3 · 10:00 UTC+8</span>
            <span class="pp-cd-sub" id="pp-cd-next-sub">Code PTPL1204 (10× Curio Sea Whistles) expires first; Dec 31 codes have expired.</span>
          </div>
        </div>
        <div class="table-wrap" id="active-events">
          <table>
            <thead><tr><th>Official Milestone / Banner</th><th>Countdown &amp; Local Time</th><th>Official Schedule</th><th>Key Rewards &amp; Action</th></tr></thead>
            <tbody>
              {milestone_tbody}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="update-cycle">
      <h2>Version 1.1 Status, Update Cycle &amp; Maintenance Schedule</h2>
      <p class="pp-prose">HoYoverse has not published a fixed multi-week Version 1.1 client patch date or downtime calendar for Petit Planet. Instead, Version 1.0 follows a seasonal calendar backed by seamless hotfixes and staggered Starsea Call end dates:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Update Layer</th><th>Current Official Pattern</th><th>Next Confirmed Window</th></tr></thead>
          <tbody>
            <tr><td><strong>Version 1.1 / Major Client Patch</strong></td><td><strong>Not officially announced</strong>. Do not treat a 6-week HoYoverse RPG cadence as confirmed for Petit Planet.</td><td>Current <strong>Season of Snowfall</strong> runs 10.5 weeks through <strong>Feb 22, 2027 (05:59:59 UTC+8)</strong>.</td></tr>
            <tr><td><strong>Hotfixes &amp; Optimizations</strong></td><td>Rolling server-side and small client patches posted via HoYoLAB Known Issues logs without long weekly maintenance windows.</td><td>Deployed Dec 5–6, Dec 14–17, and <strong>Dec 21, 2026</strong> as issues are resolved.</td></tr>
            <tr><td><strong>Starsea Call Banner Rotations</strong></td><td>Staggered closing dates across Seasonal Picks, New Curios Outfits, and New Curios Furniture.</td><td><strong>Jan 5</strong> (Server Time) → <strong>Jan 13</strong> (Server Time) → <strong>Feb 24</strong> (05:29:59 UTC+8).</td></tr>
            <tr><td><strong>Daily Reset &amp; Event Rollover</strong></td><td>Every day at <strong>06:00 server time</strong> across all 4 independent regional servers.</td><td>Resets Daily Footprints, Balloon Pop spawns, Glenn's Goods Hot Picks, and Loomix Mart stock.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="starry-surprise">
      <h2>Jingle! It's Starry Surprise Day! (Dec 16–28, 2026 · Ended)</h2>
      <p class="pp-prose"><strong>Status as of December 30, 2026:</strong> Petit Planet's December holiday celebration concluded at 05:59:59 server time on December 28, 2026 (Season of Snowfall and Snowberry Islet remain active through February 22, 2027). Reference archive of its four phases:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Phase &amp; Dates</th><th>How to Participate</th><th>Event Rewards</th></tr></thead>
          <tbody>
            <tr><td><strong>1. Balloon Pop &amp; Bells</strong><br>Dec 16 – Dec 27</td><td>Pick up <strong>Starry Surprise Bells</strong> on the ground, hold the action button to aim the arc, and throw at the <strong>3 daily star balloons</strong> drifting overhead.</td><td><strong>Starry Balloon Boxes</strong> containing crafting materials, holiday recipes, titles, reactions, a toggleable fireplace, and a Starry Surprise Candle Stand.</td></tr>
            <tr><td><strong>2. Loomix Mart Holiday Stock</strong><br>Dec 16 – Dec 28</td><td>Open <a href="/petit-planet/loomix-mart/">Loomix Mart</a> (via Mobai's plaza terminal or the Event menu's <strong>Loomix Store</strong> button) and spend <strong>Footprints</strong> on the fixed <strong>Starry Surprise Picks</strong> shelf before Dec 28 reset (not daily RNG).</td><td><strong>Starlight Parade Hat</strong> ({STARLIGHT_HAT_PRICE:,} Footprints), full {STARLIGHT_OUTFIT_COUNT}-piece <strong>Starlight Parade</strong> outfit ({STARLIGHT_OUTFIT_TOTAL:,}), plus Night Wallpaper &amp; Flooring ({STARRY_DECOR_TOTAL:,} — {STARRY_PICKS_TOTAL:,} total for all {STARRY_PICKS_COUNT} items).</td></tr>
            <tr><td><strong>3. Gift Planet &amp; Stocking</strong><br>Starts Dec 20</td><td>Talk to <strong>Mobai</strong> for the <em>Surprise from the Stars</em> quest, stargaze to spot the passing Gift Planet, write a wish, wrap a gift to send across the Starsea, and hang your <strong>Starry Surprise Stocking</strong> indoors.</td><td>Prepares your return Surprise Box and unlocks the Christmas Day exchange.</td></tr>
            <tr><td><strong>4. Starry Surprise Eve &amp; Day</strong><br>Dec 24 – Dec 25</td><td>Check your glowing <strong>Starry Surprise Stocking</strong> on December 25 (from 06:00 server time) and speak with Mobai.</td><td>Return Surprise Boxes gifted by other players plus special holiday recipes from Mobai.</td></tr>
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/snowfall-rewards.webp', 'Official Season of Snowfall winter event furniture preview showing Florium Gift Sleigh, Florium Secret Bench, Florium Waltz Pillar, and Medowlyn', 'Alongside Starry Surprise Day, Season of Snowfall runs through Feb 22, 2027 with limited Neighbors and Florium furniture rewards.', eager=True)}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="patch-notes">
      <h2>December 2026 Patch Notes, Hotfixes &amp; Known Issues</h2>
      <p class="pp-prose">HoYoverse deploys small Version 1.0 fixes through seamless hotfixes and official notices rather than long weekly maintenance windows. Key confirmed changes since launch:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Date</th><th>Update / Notice</th><th>Key Fixes &amp; Player Impact</th></tr></thead>
          <tbody>
            <tr><td><strong>2026-12-30</strong></td><td>Account Penalty Notice (CMS 168577)</td><td>Published third fair-play enforcement notice (29 additional accounts penalized via account bans, chat bans, and recovery of illicit gains; notice text cites the Dec 16–23 review window) and reiterated warnings against automated scripting tools, third-party assistance programs, account sharing/piloting, and unofficial top-ups. No client patch, Starsea Call banner, or code changes.</td></tr>
            <tr><td><strong>2026-12-24</strong></td><td>Account Penalty Notice (CMS 168497)</td><td>Published second fair-play enforcement notice (230 accounts penalized Dec 16–23 via account bans, chat bans, and recovery of illicit gains) and specifically warned against automated scripting tools and third-party assistance programs (forced logouts, in-game mail warnings, and account bans). No client patch, Starsea Call banner, or code changes.</td></tr>
            <tr><td><strong>2026-12-21</strong></td><td>Neighbor Hangout Hotfix</td><td>Fixed an issue causing abnormal Neighbor behavior during hangouts.</td></tr>
            <tr><td><strong>2026-12-16 – 12-17</strong></td><td>Account Penalty Notice (CMS 168410) &amp; Holiday Event Fixes</td><td>Published fair-play enforcement notice (460 accounts penalized Dec 4–15) and launched <strong>Jingle! It's Starry Surprise Day!</strong>; fixed Heyu Neighbor Memo tasks failing to complete, <em>Surprise from the Stars</em> completion glitches, Cooking Counter failures, mobile Life Guide control prompts, and localization typos; temporarily disabled canceling <strong>Msafiri's Co-Op Expedition</strong> while fixing progression tracking (full rewards still grant on completion).</td></tr>
            <tr><td><strong>2026-12-14 – 12-15</strong></td><td>Landscaping &amp; Economy Hotfixes</td><td>Fixed damaged terrain failing to repair after landscaping (manual fix: <strong>Planet Maker → <code>[...]</code> → Repair Damaged Terrain</strong>); patched an exploit moving immovable facilities, fixed Today's Greenmarket abnormal crop price spikes, improved mobile gathering/expression UI, and removed rich-text color tags in MiniCorner.</td></tr>
            <tr><td><strong>2026-12-11</strong></td><td>Season of Snowfall Launch &amp; Fan Creations Guide v1.0</td><td>Opened Season of Snowfall (Hexia Zone H84, <a href="/petit-planet/snowberry-islet/">Snowberry Islet</a>, 3 limited Neighbors, Solo/Duo Travel Pass) and released official Fan Creations guidelines.</td></tr>
            <tr><td><strong>2026-12-05 – 12-06</strong></td><td>Launch Week Hotfixes</td><td>Fixed Omnidex search failures, Today's Greenmarket price-change icon display, stuck Memo objectives, photo-capture errors, furniture rendering glitches, and Neighbor dialogue loops.</td></tr>
            <tr><td><strong>2026-12-04</strong></td><td>Version 1.0 Global Launch</td><td>Servers opened across America, Europe, Asia, and TW,HK,MO on PC (HoYoPlay, Epic, Google Play Games PC), iOS, and Android.</td></tr>
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/incline-ramp-place.webp', 'Petit Planet Planet Maker overhead build view showing cliff ledges, a wooden incline, water, and placement controls', 'If landscaping leaves glitched terrain after an edit, open Planet Maker, tap the [...] menu, and run Repair Damaged Terrain.')}
    </section>

    <section id="schedule">
      <h2>Server Daily Reset Times &amp; Official Channels</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Regional Server</th><th>Server Timezone</th><th>Daily Reset (06:00 Server)</th><th>Transfer Rule</th></tr></thead>
          <tbody>
            {server_rows}
          </tbody>
        </table>
      </div>
      <ul>
        <li><strong>Check server time in-game:</strong> View your live server clock in the upper-left corner of your in-game phone or check the daily rollover timer in the lower-left corner of the Loomix Mart terminal (<a href="/petit-planet/beginner-guide/#daily-reset">full daily checklist</a>).</li>
        <li><strong>Season of Snowfall cutoffs:</strong> Travel Pass purchases close at <strong>02:59:59 UTC+8 on Feb 22, 2027</strong>—three hours before Season of Snowfall ends at <strong>05:59:59 UTC+8</strong>.</li>
        <li><strong>Official announcements:</strong> Check full probability disclosures, fair-play notices, and major version announcements directly on the <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">official Petit Planet website</a>, and bookmark our <a href="/petit-planet/codes/">Petit Planet Codes page</a> for newly dropped promotional codes.</li>
      </ul>
    </section>
    """
    return body, faqs, [COUNTDOWN_JS]


def build_starsea_voyage() -> tuple[str, list[tuple[str, str]], list[str]]:
    seasonal_rows = []
    for n in SEASONAL_NEIGHBORS:
        prof_href = f'/petit-planet/{esc(n["slug"])}/' if n["slug"] in ("medowlyn", "heyu") else f'/petit-planet/neighbors/?group=seasonal#{esc(n["slug"])}'
        prof_label = f'Full {n["name"]} guide' if n["slug"] in ("medowlyn", "heyu") else "Loved & Avoid gifts"
        seasonal_rows.append(
            f'<tr>'
            f'<td><div class="avatar-cell">'
            f'<img src="{esc(n["avatar"])}" width="52" height="52" alt="{esc(n["name"])} ({esc(n["role"])}) official portrait" loading="lazy">'
            f'<div><span class="avatar-name"><a href="{prof_href}">{esc(n["name"])}</a></span><span class="avatar-role">{esc(n["role"])}</span></div>'
            f'</div></td>'
            f'<td><strong>{esc(n.get("encounter_islet", "Hexia Zone H84"))}</strong></td>'
            f'<td>Meet twice on Starsea Encounter Islets + Bond Lv. 2 before Feb 22, 2027 (05:59:59 UTC+8).</td>'
            f'<td><a href="{prof_href}">{esc(prof_label)}</a></td>'
            f'</tr>'
        )
    toc = render_toc([
        ("unlock", "Unlock & Star Anchors"),
        ("encounter-islets", "Encounter Islets & Seasonal Trio"),
        ("companions", "Bringing 2 Companions"),
        ("depletion", "Islet Depletion & Co-Op Voyages"),
    ])
    faqs = [
        ("How do you unlock Starsea Voyage in Petit Planet?", "Progress your Main Memo until the Day 2 Travel Preparations task under When the Planet Grows, hand the Pink Toolbox to Elsasani at your planet's pier, and buy Star Anchors at Loomix Mart to launch."),
        ("Where do you find Medowlyn, Heyu, and Rebella on Starsea Voyages?", "During Season of Snowfall (until February 22, 2027 UTC+8), all three seasonal Neighbors spawn on Encounter Islets in Hexia Zone H84: Cloudslumber Islet for Medowlyn, Home of Yesteryear Islet for Heyu, and Mineral Maze Islet for Rebella."),
        ("How many companions can you bring on a Starsea Voyage?", "You can bring up to two settled Neighbors as companions on a Starsea Voyage. Each Neighbor has gathering specialties (such as harvesting, mining, or woodcutting) and weaker activities, so match companions to the materials you are farming."),
        ("Why did an islet turn red and stop giving resources?", "Gathering too many materials on one trip depletes that islet's local ecosystem (shown in red). Leave and revisit on a later voyage to reroll fresh randomized resources, fish, and bugs."),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Starsea Voyage</strong> unlocks on Day 2 via <strong>Travel Preparations</strong> (give Elsasani the Pink Toolbox + buy <strong>Star Anchors</strong> at Loomix Mart). Sail to reveal <code>?</code> islets and recruit <strong>Heyu</strong>, <strong>Medowlyn</strong>, and <strong>Rebella</strong> in Hexia H84 before Feb 22, 2027.
    </div>

    {fig('/assets/petit-planet/frames/starsea-map-ui.webp', 'Petit Planet Starsea Map showing Hexia Zone H83, Taffeh Zone T31, First Encounters Available Here silhouettes, 0/12 zone progress, and Teleport button', '', eager=True)}

    <section id="unlock">
      <h2>How to Unlock Starsea Voyage &amp; Get Star Anchors</h2>
      {toc}
      <ol class="quick-steps">
        <li><strong>Advance the Main Memo to Day 2:</strong> Follow Mobai's early planet progression until you receive <a href="/petit-planet/questline/?q=Travel+Preparations"><strong>Travel Preparations</strong></a> under <em>When the Planet Grows</em>.</li>
        <li><strong>Deliver the Pink Toolbox to Elsasani:</strong> Meet Elsasani down at your planet's pier to activate departure routes into the Starsea.</li>
        <li><strong>Claim tutorial Star Anchors &amp; restock at Loomix Mart:</strong> You receive starter Star Anchors during the intro quest; afterward, exchange footprints/currency at Loomix Mart before setting sail.</li>
        <li><strong>Pick your target galaxy zone:</strong> Switch between <strong>Hexia</strong>, <strong>Taffeh</strong>, and seasonal <strong>Hexia Zone H84</strong> tabs at the bottom of the Starsea Map to gather opposite-galaxy wood, crops, and bugs (<a href="/petit-planet/materials/">Rare Materials routes</a>).</li>
      </ol>
    </section>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="encounter-islets">
      <h2>Encounter Islets, Unexplored (?) Nodes &amp; Seasonal Neighbors</h2>
      <p class="pp-prose">Unvisited outer islands appear as <strong><code>?</code></strong> nodes on the Starsea Map. Landing once reveals the island's permanent name and ecosystem so you can revisit it directly. Whenever a voyage rolls a <strong>Chance Encounter</strong> or <strong>Encounter Islet</strong>, dock immediately—dynamic encounter nodes disappear once you leave the area without landing.</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Seasonal Neighbor</th><th>Encounter Islet (Community-Reported)</th><th>Recruit Rule (Before Feb 22, 2027)</th><th>Gift Profile</th></tr>
          </thead>
          <tbody>{"".join(seasonal_rows)}</tbody>
        </table>
      </div>
      <div class="callout warn">
        <strong>Two encounters required:</strong> Your first meeting introduces the Neighbor and adds them to your tracker; find them a <strong>second time</strong> on a Starsea Encounter Islet to exchange contacts, then raise Bond to <strong>Lv. 2</strong> (Season of Snowfall trio) or <strong>Lv. 3</strong> (permanent Starsea quartet: Dorjelang, Manna, Harpeno, <a href="/petit-planet/tika/">Tika on Fruit-Laden Islet in Taffeh T31</a>, plus the opposite starter Isaki or Msafiri) with an open <a href="/petit-planet/neighbors/#limits">Luca Arbor housing slot</a>.
      </div>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/snowberry-island.webp', 'Player carrying a suitcase along a snow-covered pine path on a Season of Snowfall winter islet', 'Season of Snowfall islets in Hexia Zone H84 host winter puzzles like Snowberry Islet alongside seasonal Neighbor encounters.')}
        {fig('/assets/petit-planet/frames/materials-dracaena-tree.webp', 'Player gathering specialty wood beside a large tree near the shoreline on a night Starsea islet', 'Outer galaxy islets supply specialty wood, crops, and bugs missing from your starting galaxy.')}
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="companions">
      <h2>Bringing Up to 2 Companions on Voyages</h2>
      <p class="pp-prose">Before launching from Elsasani Pier, you can invite up to <strong>two settled Neighbors</strong> to ride along as voyage companions. Each Neighbor carries distinct gathering strengths and weak spots—matching companions to your farming goal saves stamina and boosts drop efficiency:</p>
      <ul>
        <li><strong>Check activity affinities before sailing:</strong> For example, <strong>Heyu</strong> excels at harvesting, mining, and woodcutting while struggling with fishing, bug-catching, and beachcombing, whereas <a href="/petit-planet/tika/#voyage-voice">Tika</a> brings Expert-tier harvesting and beachcombing plus fishing and bug-catching support. Pair complementary Neighbors for full islet clears.</li>
        <li><strong>Donate first catches before selling:</strong> Every new fish, insect, or marine creature found on an outer islet should go straight to Mors at the Omnigallery before cooking surplus catches (<a href="/petit-planet/recipes/">Cooking Recipes guide</a>).</li>
        <li><strong>Bring precision tools:</strong> Pack your shovel, axe, fishing rod, net, and watering can before departing—winter islets like <a href="/petit-planet/snowberry-islet/">Snowberry Islet</a> require <em>Precision Farming (Dig Only)</em> to solve the Blueberry Puzzle.</li>
      </ul>
    </section>

    <section id="depletion">
      <h2>Islet Depletion, Refresh Rules &amp; Co-Op Sailing</h2>
      <ul>
        <li><strong>Ecosystem depletion (red indicator):</strong> Harvesting too heavily in a single run pushes an islet into depletion, stopping further spawns on that visit. Leave the islet and dock again on a fresh voyage to roll a new randomized resource, fish, and bug pool.</li>
        <li><strong>Zone progress tracking:</strong> Watch the <code>Progress (0/12)</code> counter and silhouette icons on the right side of the Starsea Map to see which sectors still hold uncollected First Encounters.</li>
        <li><strong>Sailing with friends:</strong> Friends on the same regional server (America, Europe, Asia, or TW,HK,MO) can team up for Starsea exploration via <a href="/petit-planet/multiplayer/">YooHoo multiplayer &amp; Best Friend voyages</a>, though you still need to watch each server's independent <a href="/petit-planet/beginner-guide/#daily-reset">06:00 daily reset</a>.</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_ja() -> tuple[str, list[tuple[str, str]], list[str]]:
    neighbor_ja_rows = []
    ja_unlock_map = {
        "yunguo": "序盤ストーリーで自動加入（ヘシャ／タファ共通）",
        "isaki": "ヘシャ選択で2人目に加入（タファの場合は星の海の旅で2回遭遇＋親密度Lv.3）",
        "msafiri": "タファ選択で2人目に加入（ヘシャの場合は星の海の旅で2回遭遇＋親密度Lv.3）",
        "dorjelang": "星の海の旅「出会いの島」で2回遭遇＋親密度Lv.3＋空き枠",
        "manna": "星の海の旅「出会いの島」で2回遭遇＋親密度Lv.3＋空き枠",
        "harpeno": "星の海の旅「出会いの島」で2回遭遇＋親密度Lv.3＋空き枠",
        "tika": "星の海の旅「出会いの島」で2回遭遇＋親密度Lv.3＋空き枠",
        "rebella": "雪見シーズン限定（ヘシャH84・鉱石迷路の島で2回遭遇＋親密度Lv.2／2027年2月22日まで）",
        "medowlyn": "雪見シーズン限定（ヘシャH84・まどろむ雲の島で2回遭遇＋親密度Lv.2／2027年2月22日まで）",
        "heyu": "雪見シーズン限定（ヘシャH84・故郷の島で2回遭遇＋親密度Lv.2／2027年2月22日まで）",
    }
    ja_pref_map = {
        "yunguo": ("リンゴ、竹の丸太、竹リンゴスムージー、おばあちゃんの野菜チャーハン", "竹・農業家具・肥料・緑/赤", "黒・プラスチック"),
        "isaki": ("カブトムシ、素朴な犬小屋、黄金ダイカブトマル像、カブトおにぎり", "虫・木製・ストリート/スポーツ・黄", "魚/水棲生物・クラシック"),
        "msafiri": ("キバナサボテン鉢、干し草の山、手作りトラ猫ぬいぐるみ、オレンジスニーカー", "茶色・天然繊維・グリル料理", "飲み物・バスタブ・サラダ"),
        "dorjelang": ("帽子職人の箱、冬虫夏草の薬、夢の貝類シーフード盛り合わせ", "赤/オレンジ・天然繊維・帽子・魚介・グリル", "カブトムシ・金属"),
        "manna": ("桃林マスターの木人・梅花杭、プロ用プロジェクター", "黒/白・スリッパ・フルーツ料理", "唐辛子/スパイシー料理・クリーム色ゴミ箱"),
        "harpeno": ("ハーバーライト照明/充電本棚、カラプルクラシチュー、EV充電スタンド", "マルチカラー・シチュー・木製・メガネ", "ノートPC・ガラス製品"),
        "tika": ("アボカド、黒キャットアイサングラス、フルーツドーナツ、アボカドプランター", "農業家具・緑・木製・果実・毛糸", "雑草・勉強道具"),
        "rebella": ("ゴールドフラックス鉱石、BBQミートシュルーム", "緑/ティール・石材・肉料理・冷蔵庫", "野菜料理・プラスチック・クラシック"),
        "medowlyn": ("雲のクッキー、ふわふわ雲のぬいぐるみ、スリーピーナイトガウン", "ぬいぐるみ・青/白・ドレス・花・トマト料理", "金属・岸辺の生き物・魚介料理"),
        "heyu": ("地三鮮、のんびり茶炉、長寿鶴の書道セット、迎客松の種", "白/黒・デザート・バスタブ・水辺家具", "肉料理（魚介類も拒否）"),
    }
    for n in NEIGHBORS:
        loved_ja, likes_ja, dislikes_ja = ja_pref_map[n["slug"]]
        badge_cls = "limited" if n["group"] == "seasonal" else ("starter" if n["group"] == "starter" else "")
        group_ja = "雪見シーズン限定" if n["group"] == "seasonal" else ("初期/ストーリー" if n["group"] == "starter" else "常設（星の海）")
        neighbor_ja_rows.append(
            f'<tr id="ja-{esc(n["slug"])}">'
            f'<td><div class="avatar-cell">'
            f'<img src="{esc(n["avatar"])}" width="52" height="52" alt="{esc(n.get("ja_name", n["name"]))}（{esc(n["name"])}）公式アイコン" loading="lazy">'
            f'<div><span class="avatar-name">{esc(n.get("ja_name", n["name"]))}</span><span class="avatar-role">{esc(n.get("ja_role", n["role"]))} · {esc(n["name"])}</span></div>'
            f'</div></td>'
            f'<td><span class="tag {badge_cls}">{esc(group_ja)}</span><br><small>{esc(ja_unlock_map[n["slug"]])}</small></td>'
            f'<td><strong>大好物:</strong> {esc(loved_ja)}<br><small><strong>好き:</strong> {esc(likes_ja)}</small><br><small><strong>嫌い:</strong> {esc(dislikes_ja)}</small></td>'
            f'</tr>'
        )
    toc = render_toc([
        ("neighbors-ja", f"ご近所さん一覧({NEIGHBORS_COUNT}名)"),
        ("medowlyn", "メードリンの出会い方"),
        ("neighbor-outfits", "ご近所さんの服・着せ替え"),
        ("starsea-voyage", "星の海の旅のやり方"),
        ("flower-breeding", "花の交配・希少色"),
        ("friends", "フレンド・マルチプレイ"),
        ("recipes-ja", "人気料理レシピ速見表"),
    ], aria_label="ページ内目次")
    faqs = [
        ("ご近所さんの服はどうやって着せ替え・プレゼントしますか？", "対象のご近所さんとの親密度をLv.5以上に上げた後、グレンのお店（Glenn's Goods）奥にある緑色の端末で不要な服を回収して「ご近所服コイン」と交換し、自分が所持している服のご近所さん版を購入します。その後「ちょっといい？」→「プレゼントを渡す」の衣類タブから渡すと即着用します。"),
        ("メードリンはどこで出会えますか？いつまで移住に誘えますか？", "メードリンは雪見シーズン（2027年2月22日 05:59:59 UTC+8まで）限定のご近所さんです。星の海の旅でヘシャ星系 H84区の「出会い・まどろむ雲の島（Cloudslumber Islet）」に上陸して合計2回出会い、親密度をLv.2以上にすると自分の星へ招待できます。"),
        ("メードリンやホーユイに嫌いな物を渡したらどうなりますか？", "嫌いな物（メードリンの場合は金属・岸辺の生き物・魚介料理、ホーユイの場合は肉料理や魚介）を渡しても丁寧に返却され、1日1回のプレゼント枠は消費されません。別の好物を渡し直せます。"),
        ("星の海の旅はいつ解放されますか？", "メインメモを2日目付近の「旅の準備」まで進め、港のエルササニにピンクのツールボックスを渡すと解放されます。航海にはLoomix Martで購入できるスターアンカーを使います。"),
        ("プチプラネットは基本無料ですか？どのサーバーを選べばいいですか？", "基本プレイ無料（PC・iOS・Android配信中、Switch 2は2027年予定）で、全10名のご近所さんはガチャ不要で解放できます。サーバーはAmerica・Europe・Asia・TW,HK,MOの4つが完全独立しておりデータ移行不可のため、フレンドと同じサーバー（日本からはAsiaが一般的）を選んでください。"),
    ]
    body = f"""
    <div class="answer-box">
      <strong>『プチプラネット（Petit Planet）』Ver.1.0 日本語攻略</strong>（基本無料／PC・iOS・Android・Switch 2は2027年予定）。ご近所さん<strong>{NEIGHBORS_COUNT}名</strong>の好物と嫌いな物、<strong>服の着せ替え</strong>、<strong>メードリン出会い方</strong>、<strong>星の海の旅</strong>、<strong>花の交配</strong>、<strong>フレンド手順</strong>を網羅。最新交換コード（<strong>{CODES_COUNT}件</strong>・入力手順つき）は<a href="/petit-planet/ja/codes/">日本語・交換コード一覧ページ</a>へ。
    </div>

    {toc}

    <section id="neighbors-ja">
      <h2>ご近所さん全{NEIGHBORS_COUNT}名一覧＆好きなもの・嫌いなもの</h2>
      <p class="pp-prose">ご近所さんの名前・職業・アイコンはHoYoverse公式日本語データに準拠し、好物・嫌いな物タグはコミュニティ検証をもとに整理しています。全{NEIGHBORS_COUNT}名ともガチャ不要で仲間にでき、現在移住済みの住民を追い出す機能はないため、<strong>雪見シーズン限定3名（リベーラ・メードリン・ホーユイ／2027年2月22日 05:59:59 UTC+8まで）</strong>のためにルカの樹（Lv.17／24／28で枠拡張）の空き枠を残しておくのが鉄則です。英語の絞り込み検索テーブルは<a href="/petit-planet/neighbors/">Neighborsデータベース</a>をご覧ください。</p>
      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead>
            <tr><th>ご近所さん（公式名）</th><th>区分・出現／移住条件</th><th>大好物・好きなもの・嫌いなもの（コミュニティ検証）</th></tr>
          </thead>
          <tbody>{"".join(neighbor_ja_rows)}</tbody>
        </table>
      </div>
    </section>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="medowlyn">
      <h2>メードリン（＆季節限定住民）の出会い方と移住手順</h2>
      <p class="pp-prose">ぬいぐるみデザイナーの<strong>メードリン（<a href="/petit-planet/medowlyn/">Medowlyn 詳細ガイド</a>）</strong>と温泉館オーナーの<strong>ホーユイ（<a href="/petit-planet/heyu/">Heyu 詳細ガイド</a>）</strong>は、雪見シーズン（2026年12月11日〜2027年2月22日 05:59:59 UTC+8）限定のご近所さんです（全3名の一覧は<a href="/petit-planet/neighbors/?group=seasonal">季節限定フィルター</a>へ）。期間終了後は移住に誘えなくなるため、以下の手順で早めに2回遭遇しておきましょう。</p>
      <ol class="quick-steps">
        <li><strong>ヘシャ星系 H84区へ航海：</strong>港のエルササニから星の海の旅へ出発し、雪見シーズン対象エリア（Hexia H84）の未探索島・出会いの島を巡ります。</li>
        <li><strong>「出会い・まどろむ雲の島（Cloudslumber Islet）」で2回遭遇：</strong>1回目で自己紹介、2回目の遭遇で連絡先を交換できます（同時期のホーユイは<em>Home of Yesteryear</em>、リベーラは<em>Mineral Maze Islet</em>に出現）。</li>
        <li><strong>親密度をLv.2へ上げる：</strong>常設住民はLv.3必要ですが、雪見シーズン限定3名は<strong>親密度Lv.2</strong>で移住招待が可能です。大好物の<strong>雲のクッキー</strong>（オーブン：レア小麦×1＋ミルク×1）や花・青/白アイテム、トマト料理を贈るのが近道です。</li>
        <li><strong>NGギフトに注意：</strong>メードリンは<strong>金属・岸辺の生き物・魚介料理</strong>が苦手です（ホーユイは肉料理・魚介が苦手）。返却されても1日1回の枠は減りません。</li>
      </ol>
    </section>

    <section id="neighbor-outfits">
      <h2>ご近所さんの服：着せ替え・プレゼントのやり方と注意点</h2>
      <p class="pp-prose">プレイヤー自身が着ている服をそのまま渡すことはできず、<strong>親密度Lv.5</strong>とグレンのお店にある<strong>緑色の専用端末</strong>を使うのが正解です。</p>
      <ol class="quick-steps">
        <li><strong>親密度Lv.5まで上げる：</strong>対象のご近所さん（最初はユンカが最速）を親密度Lv.5にし、関連ストーリーを進めると着せ替え機能が解放されます。</li>
        <li><strong>自分用の服を先に所持する：</strong>端末に並ぶご近所さん用の服は、プレイヤーがすでに所有している衣装（グレンのお店やLoomix Martで購入済み）に対応したラインナップです。</li>
        <li><strong>グレンのお店の緑の端末で交換：</strong>店内奥の緑の端末（ご近所ワードローブ）を開き、不要な重複衣装を回収（Trade In）して<strong>ご近所服コイン</strong>を入手し、ご近所さん用の服を購入します。</li>
        <li><strong>話しかけてプレゼントする：</strong>親密度Lv.5以上のご近所さんに話しかけ、「ちょっといい？」→「プレゼントを渡す」→衣類タブから渡すと即座に着替えてくれます。</li>
        <li><strong>「コーディネートをおすすめする」が空欄に見える時の対処：</strong>渡した服をすぐ着用するため、手持ち一覧が空に見えることがあります。画面下部の装備枠から一度現在の服を外すと一覧に再表示され、選び直すことでクエスト目標を達成できます。</li>
      </ol>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="starsea-voyage">
      <h2>星の海の旅（Starsea Voyage）：解放条件・出会いの島・枯渇仕様</h2>
      <p class="pp-prose">メインメモを2日目付近の<strong>「旅の準備」</strong>まで進め、港のエルササニにピンクのツールボックスを渡すと<strong>星の海の旅</strong>が解放されます（詳細な英語解説は<a href="/petit-planet/starsea-voyage/">Starsea Voyage詳細ガイド</a>）。</p>
      <ul>
        <li><strong>未探索「？」島と出会いの島：</strong>マップ上の「？」島に一度上陸すると名前と生態系が判明し再訪可能になります。航海中に「出会いの島／Chance Encounter」が出た場合は、エリアを離れると消えるため最優先で上陸しましょう。</li>
        <li><strong>同行者は最大2名：</strong>自分の星に住んでいるご近所さんを最大2名まで連れて行けます。採掘・伐採・収穫など得意分野が異なるため（例：ホーユイは伐採・採掘・収穫が得意だが釣り・虫取りは苦手）、目的に合わせて編成しましょう。</li>
        <li><strong>生態系の枯渇とリセット：</strong>1回の航海で資源を採り尽くすと島が赤く表示されて枯渇状態になり、その場では再湧きしません。帰還後に改めて再訪すると資源・魚・虫が再抽選されます。</li>
      </ul>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/starsea-map-ui.webp', '星の海の旅のマップ画面（ヘシャ区・タファ区・未遭遇シルエット・進捗0/12・テレポート表示）', 'マップ右側のシルエット表示で、その星域に未遭遇のご近所さんが残っているか確認できます。', eager=True)}
        {fig('/assets/petit-planet/frames/snowberry-island.webp', '雪見シーズンの雪林の小道を探索するゲーム内画面', '雪見シーズン限定の冬島（スノーベリー小島のブルーベリー謎解きなど）もヘシャH84区から向かえます。')}
      </div>
    </section>

    <section id="flower-breeding">
      <h2>花の交配（花交配）の基本ルールと希少カラー</h2>
      <p class="pp-prose">花の交配で希少色（バイオレット、ブラックベルベット、スターレース、冬限定フロストホワイトなど）を狙うコツは<strong>隣接配置・毎日水やり・摘み取り注意</strong>の3点です（全配合表は<a href="/petit-planet/flower-breeding/">英語・花交配テーブル</a>）。</p>
      <ul>
        <li><strong>市松（チェッカーボード）配置：</strong>親株となる2色の花を斜め・隣接マスに並べ、周囲に新芽が出る空き土マスを確保します。</li>
        <li><strong>水やりとフレンド協力：</strong>毎日欠かさず水をやり、日次リセット（Asiaサーバーは朝06:00 UTC+8）後の開花を確認します。</li>
        <li><strong>冬限定フロストホワイト：</strong>雪見シーズンの雪かきや雪だるま報酬で手に入るウィンターアドニス（Winter Adonis）の種が鍵になります。</li>
      </ul>
      {fig('/assets/petit-planet/frames/flower-hybrids.webp', '自分の星の水辺に並べて育てた赤・オレンジ系の花壇のゲーム内画面', '空きマスを確保して隣接植えし、開花前の不要な摘み取りを避けると希少カラーを安定量産できます。')}
    </section>

    <section id="friends">
      <h2>フレンド追加・星コード・マルチプレイ権限</h2>
      <p class="pp-prose">マルチプレイは<strong>同じサーバー（America／Europe／Asia／TW,HK,MO）同士のみ</strong>合流できます。後からサーバー移行はできないため、フレンドと必ず同じサーバーを選んでください（英語の詳細は<a href="/petit-planet/multiplayer/">Multiplayerガイド</a>）。</p>
      <ul>
        <li><strong>UIDと星コード（Star Code）：</strong>スマホ画面のフレンド機能からUID検索で申請するか、一時訪問用の星コードを共有して互いの星へ遊びに行けます。</li>
        <li><strong>来客権限とエコバイタリティ：</strong>見知らぬ来客による採取や編集を防ぎたい場合は訪問権限設定を確認しましょう。仲良くなったフレンドとは<strong>親友の儀式（Best Friend Ceremony）</strong>で最大5名まで親友枠を結べます。</li>
        <li><strong>銀河バザール（Galactic Bazaar）：</strong>港から行ける共有広場では、グッドマン写真タスク、アレオのステージ、魔帽ルーレット、ニムエの髪染めサロンなどを他プレイヤーと一緒に楽しめます（<a href="/petit-planet/galactic-bazaar/">銀河バザール攻略</a>）。</li>
      </ul>
      {fig('/assets/petit-planet/frames/multiplayer-friends.webp', 'フレンド同士で並んでポーズを取るゲーム内フォト画面', '同じサーバーのフレンドとはUID・星コードで互いの星を訪問でき、親友の儀式で星海探索も一緒に楽しめます。')}
    </section>

    <section id="recipes-ja">
      <h2>人気料理レシピ速見表（全{RECIPES_COUNT}種データベース連携）</h2>
      <p class="pp-prose">調理器具（<strong>鍋／オーブン／ミキサー</strong>）を間違えたり、紫ランク（レア／ぷっくり）指定の素材を通常品で代用すると失敗料理になります。全{RECIPES_COUNT}種の検索・絞り込みは<a href="/petit-planet/recipes/">英語レシピ検索データベース</a>をご活用ください。</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>料理名（英語表記）</th><th>器具・Lv</th><th>必要素材</th><th>効果・用途</th></tr>
          </thead>
          <tbody>
            <tr><td><strong>竹筍と魚の煮込みスープ</strong><br><small>Simmered Fish and Bamboo Soup</small></td><td>鍋 · Lv.6</td><td>レア魚×1、野菜×1、タケノコ×1</td><td>体力+80・釣り強化 I</td></tr>
            <tr><td><strong>ニンジンと肉のシチュー</strong><br><small>Carrot and Meat Stew</small></td><td>鍋 · Lv.4</td><td>レア/ぷっくりニンジン×1、肉×1</td><td>体力+50・一撃採集 I</td></tr>
            <tr><td><strong>地三鮮（ディサンシェン）</strong><br><small>Di San Xian</small></td><td>鍋 · 隠しレシピ (ホーユイ絆Lv.3)</td><td>ジャガイモ×1、レアナス×1、ピーマン×1</td><td>体力+80・Power Spread I・ホーユイ大好物</td></tr>
            <tr><td><strong>雲のクッキー</strong><br><small>Cloudlet Cookies</small></td><td>オーブン · 隠しレシピ (メードリン絆Lv.3)</td><td>レア小麦×1、ミルク×1</td><td>体力+70・Spreading Joy II・メードリン大好物</td></tr>
            <tr><td><strong>BBQミートシュルーム</strong><br><small>BBQ Meatshrooms</small></td><td>鍋 · Lv.4</td><td>キノコ×1、レア魚介×1</td><td>体力+65・リベーラ大好物</td></tr>
            <tr><td><strong>竹リンゴスムージー</strong><br><small>Bamboo Apple Slushie</small></td><td>鍋 · Lv.3</td><td>タケノコ×1、レア果物×1</td><td>体力+55・ユンカ大好物</td></tr>
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/recipes-cooking-ui.webp', '料理スキル画面と調理鍋インターフェースのゲーム内スクリーンショット', '熟練度を上げた料理はグレンのお店での売却額や依頼達成効率も上がります。')}
    </section>
    """
    return body, faqs, []


def build_ja_codes() -> tuple[str, list[tuple[str, str]], list[str]]:
    rows = "".join(
        f'<tr>'
        f'<td><span class="code-pill">{esc(c["code"])}</span></td>'
        f'<td><button type="button" class="copy-btn" data-copy-code="{esc(c["code"])}" data-copied-label="コピー済み" data-manual-label="手動でコピー">コピー</button></td>'
        f'<td>{esc(c.get("ja_reward", c["reward"]))}</td>'
        f'<td>{esc(c.get("ja_expiry", c["expiry"]))}</td>'
        f'<td>{esc(c["added"])}</td>'
        f"</tr>"
        for c in CODES
    )
    if SCHEDULED_CODES:
        first_exp = SCHEDULED_CODES[0]
        next_exp_ja = (
            f'、続けて{SCHEDULED_CODES[1]["code"]}（{SCHEDULED_CODES[1].get("ja_reward", SCHEDULED_CODES[1]["reward"])}）が{SCHEDULED_CODES[1].get("ja_expiry", SCHEDULED_CODES[1]["expiry"])}'
            if len(SCHEDULED_CODES) > 1 else ""
        )
        expiry_faq_ja = f'最も早い期限は{first_exp["code"]}（{first_exp.get("ja_reward", first_exp["reward"])}）の{first_exp.get("ja_expiry", first_exp["expiry"])}{next_exp_ja}までです。期限切れ前に早めに入力してください。'
        first_exp_inline_ja = f'特に期限が早い <strong>{esc(first_exp["code"])}</strong>（{esc(first_exp.get("ja_expiry", first_exp["expiry"]))}）から優先して入力しましょう。'
        scheduled_items_ja = "".join(
            f'<li><strong>{esc(c["code"])}</strong>（{esc(c.get("ja_reward", c["reward"]))}）— {esc(c.get("ja_expiry", c["expiry"]))} まで</li>'
            for c in SCHEDULED_CODES
        )
    else:
        expiry_faq_ja = "現在掲載中の交換コードに公式公表済みの締切日時はありませんが、予告なく終了する場合があるため早めの入力をおすすめします。"
        first_exp_inline_ja = ""
        scheduled_items_ja = "<li>現在、公式に締切日時が告知されている有効コードはありません。</li>"

    whistle_codes = [c["code"] for c in CODES if int(c.get("whistles", 0)) > 0]
    whistle_lead = "・".join(f'<strong>{esc(code)}</strong>' for code in whistle_codes)
    whistle_summary_ja = (
        f'まずはガチャアイテムがもらえる {whistle_lead}（計キュリオの海笛×{TOTAL_CURIO_WHISTLES}）と、'
        if whistle_codes else ""
    )

    expired_rows_ja = "".join(
        f'<tr><td><span class="code-pill">{esc(c["code"])}</span></td>'
        f'<td>{esc(c.get("ja_reward", c["reward"]))}</td>'
        f'<td>{esc(c.get("ja_expiry", c["expiry"]))}</td>'
        f'<td>期限切れ</td></tr>'
        for c in EXPIRED_CODES
    )
    expired_block_ja = (
        '<h3>期限切れの交換コード</h3>'
        '<div class="table-wrap"><table>'
        '<thead><tr><th>コード</th><th>過去の報酬</th><th>終了日時</th><th>状態</th></tr></thead>'
        f'<tbody>{expired_rows_ja}</tbody></table></div>'
        if EXPIRED_CODES else ""
    )

    faqs = [
        ("交換コードを入力したのにキャラクターが見つからない・使えないのはなぜですか？", "公式Webページで入力する場合は、先にゲーム内で対象サーバー（日本からはAsiaが一般的）を選んでキャラクター作成を完了させる必要があります。また、前後スペースの混入・全角入力・既に使用済み・有効期限切れでもエラーになるため、上のコピーボタンからそのまま貼り付けてください。"),
        ("交換コードの報酬はどこに届きますか？", "交換に成功したキュリオの海笛・ルカの芽・クォーツ・コインなどの報酬は、すべてゲーム内のメール機能「パフポスト（PuffPost Box）」に届きます。"),
        ("「交換コード」と「星コード（訪問コード）」は何が違いますか？", "交換コード（シリアルコード）は設定＞アカウントまたは公式Webでアイテムを受け取るギフトコードです。一方、星コード（Star Code）はフレンドの星へ一時訪問するためのマルチプレイ招待コードであり、入力場所も用途も完全に異なります。"),
        ("どの交換コードが一番早く期限切れになりますか？", expiry_faq_ja),
    ]
    body = f"""
    <div class="answer-box">
      <strong>有効な交換コード {CODES_COUNT}件</strong> · {esc(DATA['updated'])} 確認（Ver.1.0／合計：キュリオの海笛×{TOTAL_CURIO_WHISTLES}、ルカの芽×{TOTAL_LUCASPROUTS}、コイン×{TOTAL_DOUGH:,}）。{whistle_summary_ja}{first_exp_inline_ja}（英語版の最新一覧は<a href="/petit-planet/codes/">English Codes</a>へ）
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>交換コード</th><th>コピー</th><th>報酬内容</th><th>有効期限（UTC+8／JST目安）</th><th>確認日</th></tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
    </div>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="how-to-redeem">
      <h2>交換コードの入力方法（ゲーム内＆公式Web）</h2>
      <p class="pp-prose">『プチプラネット』の交換コードは、<strong>ゲーム内の設定メニュー</strong>または<strong>HoYoverse公式コード入力ページ</strong>のどちらからでも入力できます。報酬はいずれもゲーム内の<strong>パフポスト（メール）</strong>に届きます。</p>
      <h3>方法1：ゲーム内から入力する（PC・iOS・Android）</h3>
      <ol class="quick-steps">
        <li>画面左上の<strong>スマホアイコン</strong>（PCは <code>ESC</code> キー）を押してメニューを開きます。</li>
        <li>メニュー下部にある<strong>設定（歯車アイコン）</strong>を選択します。</li>
        <li>設定画面の右側タブから<strong>「アカウント」</strong>（人のアイコン）を開きます。</li>
        <li>「交換コード」横の<strong>「交換へ」</strong>を押し、上の表からコピーしたコードを貼り付けて確定します。</li>
        <li>ゲーム内の<strong>パフポスト（PuffPost Box）</strong>を開き、届いた報酬を受け取ります。</li>
      </ol>
      {fig('/assets/petit-planet/store-ui/redeem-portal.webp', 'プチプラネット公式Web交換コード入力画面（サーバー選択・キャラクター名・交換コード入力欄・確認ボタン）', '公式Web交換ページ（planet.hoyoverse.com/redeem）：正しいサーバーを選ぶとキャラクター名が自動表示されます。', eager=True)}

      <h3>方法2：公式Webページから入力する</h3>
      <ol class="quick-steps">
        <li><a href="https://planet.hoyoverse.com/redeem" rel="noopener noreferrer" target="_blank">プチプラネット公式コード交換ページ（planet.hoyoverse.com/redeem）</a>を開きます。</li>
        <li>HoYoverse通行証でログインし、プレイ中のサーバー（{esc(SERVER_NAMES_TEXT)}／日本からは通常 Asia）とキャラクター名を選択します。</li>
        <li>コピーした交換コードを貼り付けて<strong>交換を確定</strong>し、ゲーム内のパフポストから受け取ります。</li>
      </ol>
      {fig('/assets/petit-planet/store-ui/seven-cups-whistles.webp', '公式7日間ログインイベント案内画面（キュリオの海笛×10配布）', '交換コードとは別に、7日間ログインイベントでもキュリオの海笛×10を無料入手できます。')}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="star-code-diff">
      <h2>注意：「交換コード」と「星コード」「衣装コード」の違い</h2>
      <p class="pp-prose">「プチプラネット コード」と検索すると複数種類のコードが混在します。目的ごとに入力先が異なるため混同しないよう注意してください。</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>コードの種類</th><th>用途</th><th>入力場所・関連ガイド</th></tr></thead>
          <tbody>
            <tr><td><strong>交換コード（シリアルコード）</strong></td><td>キュリオの海笛・ルカの芽・コイン等の無料アイテム受取</td><td>スマホ＞設定＞アカウント＞交換コード、または公式Web（本ページ上部）</td></tr>
            <tr><td><strong>星コード（訪問コード）</strong></td><td>同じサーバーのフレンドの星へ一時訪問するマルチ招待用</td><td>スマホのフレンド／訪問メニュー（手順は<a href="/petit-planet/ja/#friends">日本語フレンド攻略</a>・<a href="/petit-planet/multiplayer/">Multiplayer</a>）</td></tr>
            <tr><td><strong>サーバー別データ注意</strong></td><td>America / Europe / Asia / TW,HK,MO は完全独立</td><td>コード受取キャラとフレンド合流先サーバーは一致必須（移行不可）</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="expired">
      <h2>締切が近いコード＆期限切れ一覧</h2>
      <p class="pp-prose">{esc(DATA['updated'])} 時点で有効な {CODES_COUNT}件のうち、終了日時が告知されている {len(SCHEDULED_CODES)}件の締切目安（公式基準 UTC+8／日本時間 JST は +1時間）は以下の通りです：</p>
      <ul>
        {scheduled_items_ja}
      </ul>
      {expired_block_ja}
    </section>

    <section id="where-posted">
      <h2>新しい交換コードの配布元とガチャ・攻略リンク</h2>
      <p class="pp-prose">新規シリアルコードはバージョン特別番組、季節イベント開始時（雪見シーズン等）、クリスマス等の記念日、コラボ企画で<a href="https://planet.hoyoverse.com/ja-jp/home" rel="noopener noreferrer" target="_blank">プチプラネット公式サイト</a>や公式SNSにて告知されます。受け取ったキュリオの海笛は<a href="/petit-planet/monetization/">星海の呼び舟（ガチャ確率・天井ガイド）</a>を確認して計画的に使い、ご近所さんの好物や星の海の旅は<a href="/petit-planet/ja/">プチプラネット日本語攻略まとめ</a>をご覧ください。</p>
    </section>
    """
    return body, faqs, [COPY_JS]


def build_zhtw_flower_breeding() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("rules", "雜交核心規則與每日上限"),
        ("layouts", "2×2 與棋盤格高效擺法"),
        ("recipes", f"全 {FLOWER_FAMILIES_COUNT} 花系完整雜交表"),
        ("uses", "微風花叢地與金花用途"),
    ], aria_label="本頁目錄")
    starter_rows = "".join(
        f'<tr id="tw-flower-{esc(f["slug"])}">'
        f'<td><strong>{esc(f["zhtw_name"])}</strong><br><small>{esc(f["zhtw_source"])}</small></td>'
        f'<td><strong>{esc(f["zhtw_target"])}</strong></td>'
        f'<td>{esc(f["zhtw_chain"])}</td>'
        f'<td>{esc(f["zhtw_use"])}</td>'
        f"</tr>"
        for f in STARTER_FLOWERS
    )
    explore_rows = "".join(
        f'<tr id="tw-flower-{esc(f["slug"])}">'
        f'<td><strong>{esc(f["zhtw_name"])}</strong><br><small>{esc(f["zhtw_source"])}</small></td>'
        f'<td><strong>{esc(f["zhtw_target"])}</strong></td>'
        f'<td>{esc(f["zhtw_chain"])}</td>'
        f'<td>{esc(f["zhtw_use"])}</td>'
        f"</tr>"
        for f in EXPLORE_FLOWERS
    )
    faqs = [
        ("為什麼辛苦配出的稀有花（金花／紫花）採摘幾次後退回普通色？", "依 1.0 社群花圃紀錄，高階雜交花過度採收會觸發降階退化（社群常見紀錄約為藍花 7 次、紫花 6 次、金花 5 次）。剛配出稀有色時務必保留幾株當作母本不採摘，才能持續繁殖。"),
        ("每天長出的雜交花有數量上限嗎？要怎麼避免普通花搶走配額？", "社群實測指出每日高品質新花有產出上限（常見紀錄為藍花 10 朵、紫花 8 朵、金花 6 朵）。建議把暫時不需要配種的商店普通花用裝飾石磚或圍欄圍起來「絕育」，將每天有限的高階額度留給正在攻略的冰凌花或星海金花。"),
        ("沐雪季限定的「寒霜冰凌花」要怎麼配種？", "先到禾夏 H84 區沐雪季星海島嶼（雪濤嶼、松泉嶼等）挖回基礎冰凌花苗，接著按社群多代鏈依序雜交：白 × 橙 → 奶黃；白 × 奶黃 → 淺藍；白 × 淺藍 → 寒霜（金色品質）。另外 白 × 紅 → 奶桃可用於補齊圖鑑。"),
        ("「微風花叢地」和種出來的高階金花有什麼用途？", "微風花叢地是星球家園種植與佈置雜交花圃的核心玩法區域。培育出的金色特等花除了高價出售（如星漫風鈴草單朵 240 幣）與製作花茶料理外，最重要的用途是帶到銀河集市找 Nimue 兌換免費的「魔髮泡泡」，用來解鎖角色頭髮挑染而免花星砂。"),
    ]
    body = f"""
    <div class="answer-box">
      《星布谷地》花朵配種口訣：<strong>同品種成熟花相鄰種植 ＋ 四周留空地 ＋ 每日 06:00 重置前澆水</strong>（邀請好友澆水可再提機率），配出稀有花務必保留母本切勿過度採摘以免退化。本頁整理全 <strong>{FLOWER_FAMILIES_COUNT} 大花系</strong>完整多代雜交配方（英文資料庫見 <a href="/petit-planet/flower-breeding/">English Flower Breeding Guide</a>）。
    </div>

    <figure class="lead-figure"><img src="/assets/petit-planet/frames/flower-layout.webp" width="960" height="540" alt="星布谷地中央廣場、戶外花壇攤位與露卡樹實機畫面" fetchpriority="high"></figure>

    <section id="rules">
      <h2>花朵配種 5 大核心規則與每日產出上限</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <ol class="quick-steps">
        <li><strong>限同品種配對：</strong>只有相同花系（例如月季配月季、冰凌花配冰凌花）的成熟花朵彼此相鄰才會觸發雜交或同色自交。</li>
        <li><strong>四周必留空土格：</strong>雜交小苗只會長在親本周圍的空土地上，花田旁至少保留一圈無地磚空地。</li>
        <li><strong>每日 06:00 重置前澆水：</strong>每天須為親本澆水（下雨或下雪天會自動補水）；邀請同伺服器好友（TW,HK,MO 與 Asia 獨立分服，見<a href="/petit-planet/multiplayer/">連線與好友規則</a>）或友鄰幫忙澆水可額外提高稀有突變機率。</li>
        <li><strong>露卡樹 13 級解鎖高山基礎色：</strong>青雛菊、青百合、青月季與綠向日葵等高山基礎花種，須將<strong>露卡樹升至 Lv.13</strong> 後才能於格連商店或星球區域取得（可搭配 <a href="/petit-planet/incline/">Lv.13 斜坡解鎖攻略</a>同步規劃高地）。</li>
        <li><strong>控管每日品質上限與防退化（社群整理）：</strong>社群實測指出每日雜交新苗有品質上限（藍花約 10 朵、紫花約 8 朵、金花約 6 朵），且稀有花採收過多次會降階退化（藍 7 次／紫 6 次／金 5 次）。將不需要再配種的普通花用地磚圍住絕育，並為每一種高階稀色保留數株不採摘母本。</li>
      </ol>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="layouts">
      <h2>高效率花圃擺法：雙色棋盤格 vs 同色 2×2 方陣</h2>
      <p class="pp-prose">不同配方對應不同擺法最省體力：<strong>異色雜交（如白 × 黃）</strong>用雙排交錯／棋盤格排列，讓每朵花都貼著異色親本；<strong>同色自交（如青 × 青、紫霞 × 紫霞）</strong>用巴哈與社群最推崇的 <strong>2×2 正方形陣</strong>，外圈留空格長苗，不同花系之間再隔 2 格石磚避免串粉。整區搬移可用 <a href="/petit-planet/map/?preset=four-chunk-farm#planner-tool">星球編輯器（Planetmaker）與 4 區塊負載規劃器</a>一次框選移動。</p>
      <pre class="layout-diagram">【異色雜交：雙排交錯／棋盤格】       【同色自交：2×2 方陣（四周留空）】
[ 空地 ] [ 空地 ] [ 空地 ]           [ 空地 ] [ 空地 ] [ 空地 ] [ 空地 ]
[  A色 ] [  B色 ] [  A色 ]           [ 空地 ] [  A色 ] [  A色 ] [ 空地 ]
[  B色 ] [  A色 ] [  B色 ]           [ 空地 ] [  A色 ] [  A色 ] [ 空地 ]
[ 空地 ] [ 空地 ] [ 空地 ]           [ 空地 ] [ 空地 ] [ 空地 ] [ 空地 ]</pre>
      {fig('/assets/petit-planet/frames/flower-hybrids.webp', '星布谷地水岸旁成排盛開的紅橙色系雜交花圃實機截圖', '為每組目標花色保留獨立花床與外圍空土格，可大幅降低每日澆水與巡苗時間。')}
    </section>

    <section id="recipes">
      <h2>全 {FLOWER_FAMILIES_COUNT} 大花系完整多代配種與雜交配方表</h2>
      <p class="pp-prose">官方目前未公開完整雜交機率表，以下 {FLOWER_FAMILIES_COUNT} 花系配方皆標註為<strong>社群整理（Version 1.0 跨語系花圃實測核對）</strong>，依「常駐商店初始花系」與「星海旅行／沐雪季特產花系」兩大類排列，方便對照現有花苗直接開配：</p>
      <h3>一、常駐商店與初始星球花系（禾夏／塔法共 {len(STARTER_FLOWERS)} 種）</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>花系與來源</th><th>最終目標稀色</th><th>多代配種／自交配方鏈（社群整理）</th><th>培育重點與用途</th></tr></thead>
          <tbody>{starter_rows}</tbody>
        </table>
      </div>
      <h3>二、星海旅行與沐雪季限定花系（五大金花與星海共 {len(EXPLORE_FLOWERS)} 種）</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>花系與來源</th><th>最終目標稀色</th><th>多代配種／自交配方鏈（社群整理）</th><th>培育重點與用途</th></tr></thead>
          <tbody>{explore_rows}</tbody>
        </table>
      </div>
    </section>

    <section id="uses">
      <h2>微風花叢地、沐雪季冰凌花與金花 4 大用途</h2>
      <p class="pp-prose">在星球家園整理微風花叢地與雜交花圃時，建議將每日高品質配額優先留給五大高價值金花（<strong>寒霜冰凌花、星漫風鈴草、星什紫羅蘭、香檳美人蕉、綺霞／琥珀光松葉牡丹</strong>），其中冰凌花須於沐雪季（至 2027 年 2 月 22 日 UTC+8）前往禾夏 H84 區星海島嶼挖回花苗（路線見 <a href="/petit-planet/snowberry-islet/">雪莓小島與沐雪季攻略</a> 與 <a href="/petit-planet/starsea-voyage/">星海旅行島嶼指南</a>）。收穫的稀有花主要有四大用途：</p>
      <ul>
        <li><strong>免費兌換「魔髮泡泡」挑染：</strong>將多餘的金色特等花帶到銀河集市找 <strong>Nimue</strong> 交換魔髮泡泡，免費解鎖頭髮挑染外觀而無須消耗課金星砂（詳見 <a href="/petit-planet/monetization/#hair-dye">挑染機率說明</a>）。</li>
        <li><strong>高單價變現賺金幣（Dough）：</strong>如星漫風鈴草單朵可賣 240 幣，搭配 <a href="/petit-planet/dough-farming/">快速賺錢攻略</a> 穩定累積家園建設資金。</li>
        <li><strong>製作花茶料理與送禮：</strong>部分友鄰（如沐雪季限定的梅朵琳／メードリン）偏好花卉主題禮物，也能結合 <a href="/petit-planet/recipes/">料理食譜資料庫</a> 製作花茶飲品。</li>
        <li><strong>解鎖全圖鑑與小棲地藍圖造景：</strong>用石磚隔開觀賞區與育種區，既能維持高顏值花園，又不會稀釋每日金花突變額度。</li>
      </ul>
      {fig('/assets/petit-planet/frames/snowberry-island.webp', '沐雪季冬島雪林探索實機畫面（取得限定冰凌花與冬季素材的星海區域）', '沐雪季期間優先在禾夏 H84 星海島嶼帶回白、紅、橙基礎冰凌花苗，回家排成棋盤格即可一路配出寒霜金花。')}
    </section>
    """
    return body, faqs, []


def build_tika() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("how-to-get", "Find & Unlock Tika (Taffeh T31)"),
        ("missing-shears", "Missing Shears Beach Location"),
        ("furniture-quest", "Invitation & Furniture Quest"),
        ("gifts", "Loved, Likes & Avoid Gifts"),
        ("bond-rewards", "Bond Lv. 1–7 & Weeding Skill"),
        ("voyage-voice", "Voyage Perks & Voice Actor"),
    ])
    faqs = [
        ("Where do you find Tika in Petit Planet?", "Meet Tika on Fruit-Laden Islet inside Taffeh Zone T31 during Starsea Voyages. Encounter her twice to exchange contacts, finish Search for the Missing Shears!, and reach Bond Lv. 3 with an open planet slot to invite her to move in."),
        ("Where are Tika's Big Shears in Petit Planet?", "Leave the Starsea islet and return to your home planet's beach. Walk along the sandy shoreline near the water to find Tika's Big Shears buried in the sand, dig them up, and invite Tika via Starcove to hand them back."),
        ("What are Tika's favorite gifts in Petit Planet?", "Community-reported loved gifts for Tika are Avocado, Fruit Fiesta Donut (Oven: 1 Wheat + 1 Purple/Rare Fruit), Chic Black Cat-Eye Sunglasses, and the Avocuddle Experimental Planter Box. Avoid Wildgrass and study supplies."),
        ("Can you marry Tika, or what is Tika's weeding ability?", "Petit Planet does not have a marriage or romance system. Searches for Tika wedding usually refer to Weeding Practice Lesson, unlocked at Bond Lv. 4, which lets you ask Tika to clear Wildgrass from your planet."),
        ("Who voices Tika in Petit Planet and what animal is she?", "Tika is an alpaca-themed Agriculture Student (official Japanese name: ティカ). She is voiced by Sumire Uesaka in Japanese, while her English voice actor is currently TBA."),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Tika</strong> (JP: ティカ) is a permanent Starsea Neighbor—an alpaca-themed <strong>Agriculture Student</strong> from the <strong>Taffeh</strong> galaxy. Meet her twice on <strong>Fruit-Laden Islet (Taffeh Zone T31)</strong>, dig up her <strong>Big Shears</strong> on your home planet's beach, and reach <strong>Bond Lv. 3</strong> to invite her in. At <strong>Bond Lv. 4</strong>, she unlocks <strong>Weeding Practice Lesson</strong> to clear Wildgrass on your planet.
    </div>

    <div class="table-wrap" id="profile">
      <table>
        <thead><tr><th>Attribute</th><th>Verified Details</th></tr></thead>
        <tbody>
          <tr><td><strong>Name &amp; Official Role</strong></td><td><div class="avatar-cell"><img src="/assets/petit-planet/avatars/tika.webp" width="52" height="52" alt="" fetchpriority="high"><div><span class="avatar-name">Tika (ティカ)</span><span class="avatar-role">Agriculture Student · "A Little More Grown-Up Today!" (Official)</span></div></div></td></tr>
          <tr><td><strong>Availability</strong></td><td><span class="tag ">Starsea Permanent</span> Free to recruit (no seasonal deadline or gacha lock)</td></tr>
          <tr><td><strong>Species &amp; Birthday</strong></td><td>Alpaca · August 16 (Community-Reported)</td></tr>
          <tr><td><strong>Encounter Location</strong></td><td><strong>Fruit-Laden Islet</strong> in <strong>Taffeh Zone T31</strong> (<a href="/petit-planet/starsea-voyage/">Starsea Voyage</a>, Community-Reported)</td></tr>
          <tr><td><strong>Move-In Requirement</strong></td><td>2 Starsea encounters + <em>Search for the Missing Shears!</em> + <strong>Bond Lv. 3</strong> + open <a href="/petit-planet/neighbors/#limits">Luca Arbor slot</a></td></tr>
          <tr><td><strong>Loved Gifts</strong></td><td>Avocado, Fruit Fiesta Donut, Chic Black Cat-Eye Sunglasses, Avocuddle Experimental Planter Box (Community-Reported)</td></tr>
          <tr><td><strong>Voyage Specialties</strong></td><td>Harvesting (Expert), Beachcombing (Expert), Fishing (Enthusiast), Bug-Catching (Enthusiast) (Community-Reported)</td></tr>
          <tr><td><strong>Voice Actor</strong></td><td>Japanese: <strong>Sumire Uesaka</strong> · English: <strong>TBA</strong> (<a href="/petit-planet/voice-actors/#tika">full cast list</a>)</td></tr>
        </tbody>
      </table>
    </div>

    {render_tool_strip(
      "Jump to Tika recipes & planning tools:",
      [
        ("Bake Fruit Fiesta Donut (Oven) →", "/petit-planet/recipes/?cookware=oven&q=Fruit+Fiesta+Donut", True),
        ("Filter Permanent Starsea Neighbors →", "/petit-planet/neighbors/?group=permanent", False),
        ("Plan Plaza Village Housing Load →", "/petit-planet/map/?preset=plaza-village#planner-tool", False),
      ],
    )}

    {fig('/assets/petit-planet/frames/tika-official-art.webp', 'Official Petit Planet illustration of Neighbor Tika standing inside a halved avocado holding her gardening shears beside a planter box', 'Official HoYoverse artwork of Tika with her signature gardening shears and avocado planter.')}

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="how-to-get">
      <h2>How to Find &amp; Unlock Tika (Taffeh Zone T31)</h2>
      <p class="pp-prose">Unlike starter Neighbors (<a href="/petit-planet/hexia-vs-taffeh/">Isaki or Msafiri</a>), Tika belongs to the permanent Starsea Voyage pool and never expires. Follow these steps after unlocking voyages on Day 2:</p>
      <ol class="quick-steps">
        <li><strong>Unlock Starsea Voyage:</strong> Complete <em>Travel Preparations</em> for Elsasani and buy <strong>Star Anchors</strong> at Loomix Mart (<a href="/petit-planet/starsea-voyage/#unlock">voyage unlock steps</a>).</li>
        <li><strong>Sail to Taffeh Zone T31:</strong> Switch to the <strong>Taffeh</strong> tab on the Starsea Map and dock at <strong>Fruit-Laden Islet</strong> (unvisited nodes appear as <code>?</code>) to register Tika in Starcove on your first meeting.</li>
        <li><strong>Trigger the Second Encounter:</strong> Find Tika a <strong>second time</strong> on an Encounter Islet to exchange contacts and start her Bond Lv. 2 quest, <em>Search for the Missing Shears!</em></li>
        <li><strong>Reach Bond Lv. 3 &amp; Place Her House:</strong> Return her missing shears, invite her to move in once you have an open Luca Arbor slot, collect <strong>Tika's Building Kit</strong> from Mobai, and place it on your planet.</li>
      </ol>
      {fig('/assets/petit-planet/frames/starsea-map-ui.webp', 'Petit Planet Starsea Map showing Taffeh Zone T31 and First Encounters Available Here silhouettes', 'Check the Taffeh Zone T31 sector on the Starsea Map for First Encounters and Fruit-Laden Islet.')}
    </section>

    <section id="missing-shears">
      <h2>Search for the Missing Shears! (Where to Find Tika's Big Shears)</h2>
      <p class="pp-prose">Many players get stuck looking around the Starsea islet after Tika mentions losing her shears to a fish. The quest item does <strong>not</strong> spawn on the voyage island—it spawns back on your home planet:</p>
      <ol class="quick-steps">
        <li><strong>Return to your home planet:</strong> Sail back from the Starsea after Tika starts <em>Search for the Missing Shears!</em></li>
        <li><strong>Walk your home beach shoreline:</strong> Inspect the wet sand along your coast until you spot a dig prompt for <strong>Tika's Big Shears</strong> buried in the sand.</li>
        <li><strong>Dig up and deliver:</strong> Pick up the Big Shears, open <strong>Starcove</strong> to invite Tika for a visit (or talk to her during her next visit), and hand them over.</li>
        <li><strong>Invite to Move In:</strong> Turning in the shears advances Tika toward <strong>Bond Lv. 3</strong>, unlocking her permanent move-in option if you have a free housing slot.</li>
      </ol>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="furniture-quest">
      <h2>Tika's Invitation &amp; Desired Furniture Quest</h2>
      <p class="pp-prose">Once Tika settles on your planet and sends her message for <strong>Tika's Invitation</strong>, visit her doorstep to start <strong>Prepare Tika's Furniture</strong> and <strong>Tika's Desired Furniture</strong> (Community-Reported checklist):</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Required Item</th><th>How to Get It</th><th>Notes</th></tr></thead>
          <tbody>
            <tr><td><strong>Sunlit Pendant Light</strong></td><td>Buy directly from <strong>Glenn's Goods</strong></td><td>Check daily stock after the <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server reset</a>.</td></tr>
            <tr><td><strong>Avocuddle Lounge Chair</strong></td><td>Craft at your <strong>DIY Bench</strong></td><td>Learn the Inspo Card from Tika's quest step before crafting.</td></tr>
            <tr><td><strong>1×1 Potted Plant</strong></td><td>Any 1×1 footprint potted plant</td><td>Keep the plant in your inventory before entering Tika's house.</td></tr>
          </tbody>
        </table>
      </div>
      <p class="pp-prose">Submit all three items inside Tika's home to trigger her room setup cutscene and claim completion rewards such as the <strong>Rainbow Fruit Rice Bowl</strong>. Her separate planter request also introduces the <strong>Avocuddle Experimental Planter Box</strong> (DIY recipe: <strong>10× Dracaena Wood + 2× Tree Sap</strong>—check our <a href="/petit-planet/materials/">Rare Materials guide</a> for fast farming routes).</p>
    </section>

    <section id="gifts">
      <h2>Tika's Loved Gifts, Likes &amp; Avoid List (Community-Reported)</h2>
      <p class="pp-prose">Each Neighbor accepts <strong>one gift per day</strong> (resetting at 06:00 server time). Giving Tika a disliked item returns it without spending your daily gift turn. Always verify tags in-game via <em>Expand Preference List</em>:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Tier</th><th>Items / Categories</th><th>Easiest Way to Source</th></tr></thead>
          <tbody>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Avocado</strong></td><td>Shake mature Avocado Trees on Taffeh home planets or Starsea Voyage islets (digging and replanting an existing Avocado Tree also counts for tree-planting steps).</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Fruit Fiesta Donut</strong></td><td>Bake in the <strong>Oven</strong> (Chef Lv. 4): <code>1× Wheat + 1× Purple/Rare Fruit</code> (+80 Strength, <em>Spreading Joy II</em>). Open pre-filtered in <a href="/petit-planet/recipes/?cookware=oven&amp;q=Fruit+Fiesta+Donut">Cooking Recipes</a>.</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Chic Black Cat-Eye Sunglasses</strong></td><td>Rotating clothing stock at Glenn's Goods or Loomix Mart.</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Avocuddle Experimental Planter Box</strong></td><td>Craft via Inspo Card at DIY Bench: <code>10× Dracaena Wood + 2× Tree Sap</code>.</td></tr>
            <tr><td><span class="tag starter">Likes (Easy Backup)</span></td><td>Farm decor, green items, wood items, tree fruit, fruit dishes, yarn</td><td>Use spare tree fruit or simple fruit dishes whenever you lack Avocados or Purple Fruit.</td></tr>
            <tr><td><span class="tag no">Avoid (Disliked)</span></td><td><strong>Wildgrass</strong>, <strong>study supplies</strong></td><td>Politely refused; never hand over weeds or desk study items.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="bond-rewards">
      <h2>Bond Level Rewards (Lv. 1–7) &amp; Weeding Skill</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Bond Level</th><th>Quest / Milestone (Community-Reported)</th><th>Key Unlock or Benefit</th></tr></thead>
          <tbody>
            <tr><td><strong>Lv. 1</strong></td><td>Reunite with the Neighbor in the Starsea</td><td>Registers Tika in Starcove after your first Fruit-Laden Islet meeting.</td></tr>
            <tr><td><strong>Lv. 2</strong></td><td>Search for the Missing Shears!</td><td>Unlocks Casual Visits via Starcove and starts the beach shears hunt.</td></tr>
            <tr><td><strong>Lv. 3</strong></td><td>Tika's Handy Tools</td><td>Unlocks <strong>Invite to Move In</strong> (requires an open Luca Arbor housing slot).</td></tr>
            <tr><td><strong>Lv. 4</strong></td><td>Weeding Practice Lesson / The Mysterious Gaze</td><td>Ask Tika to clear <strong>Wildgrass</strong> across your planet + unlocks Photo Together.</td></tr>
            <tr><td><strong>Lv. 5</strong></td><td>Tika's Secret</td><td>Unlocks <a href="/petit-planet/neighbors/#neighbor-outfits">Neighbor Outfit gifting</a> via Glenn's Goods green terminal.</td></tr>
            <tr><td><strong>Lv. 6</strong></td><td>Grown-Up Tika</td><td>Unlocks <strong>Homi Decor</strong> to help renovate and redecorate Tika's house.</td></tr>
            <tr><td><strong>Lv. 7</strong></td><td>Tika Palta</td><td>Continued Bond story progression and milestone rewards.</td></tr>
          </tbody>
        </table>
      </div>
      <div class="callout">
        <strong>"Tika wedding" vs "Weeding":</strong> Petit Planet has no romance or marriage system. Queries about a Tika wedding come from a spelling mix-up with her Bond Lv. 4 perk, <strong>Weeding Practice Lesson</strong>, which helps keep Wildgrass off your planet.
      </div>
    </section>

    <section id="voyage-voice">
      <h2>Starsea Voyage Companion Perks &amp; Voice Actor</h2>
      <ul>
        <li><strong>Top-tier gathering partner:</strong> Community companion logs rate Tika as an <strong>Expert</strong> at both <strong>Harvesting</strong> and <strong>Beachcombing</strong>, and an <strong>Enthusiast</strong> at <strong>Fishing</strong> and <strong>Bug-Catching</strong>—making her an easy pick for one of your two <a href="/petit-planet/starsea-voyage/#companions">Starsea Voyage companion slots</a> alongside a woodcutting/mining specialist like <a href="/petit-planet/heyu/">Heyu</a> or Msafiri.</li>
        <li><strong>Voice cast:</strong> Tika's Japanese voice actor is <strong>Sumire Uesaka</strong> (上坂すみれ; also known for Obsidian in <em>Honkai: Star Rail</em> and Shalltear in <em>Overlord</em>). Her English voice actor has not been officially announced yet (listed as TBA on our <a href="/petit-planet/voice-actors/#tika">Voice Actors page</a>).</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_medowlyn() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("how-to-get", "Find Medowlyn (Cloudslumber H84)"),
        ("drifting-plushie", "The Drifting Plushie Beach Quest"),
        ("furniture-quest", "Furniture Wishes (3 Items)"),
        ("gifts", "Loved, Likes & Avoid Gifts"),
        ("bond-rewards", "Bond Lv. 1–8 & Plushie Exchange"),
        ("voyage-voice", "Voyage Perks & Voice Actor"),
    ])
    faqs = [
        (
            "Where do you find Medowlyn in Petit Planet?",
            "Find Medowlyn on Cloudslumber Islet inside Hexia Zone H84 during Season of Snowfall Starsea Voyages (active until February 22, 2027, 05:59:59 UTC+8). If Cloudslumber Islet is not visible on your map, keep using Star Anchors to land on already-explored H84 islets—hidden Encounter Islets can randomly transform on arrival.",
        ),
        (
            "How do you complete The Drifting Plushie quest for Medowlyn?",
            "According to Version 1.0 community-reported walkthroughs, after your second Starsea encounter raises Medowlyn to Bond Lv. 2 and starts The Runaway Plushie at the Tea Party / The Drifting Plushie, return to your own home planet and walk along the beach shoreline to pick up the Washed-Ashore Plushie. Open Starcove to invite Medowlyn over and hand it back to reach Bond Lv. 3 and unlock Invite to Move In.",
        ),
        (
            "What are Medowlyn's loved gifts and what should you avoid?",
            "Community-reported loved gifts for Medowlyn are Wildgrass (free from your own flower beds), Cloudlet Cookies (Secret Recipe unlocked via Medowlyn Bond Lv. 3; Oven: 1 Purple/Rare Wheat + 1 Milk, +70 Strength, Spreading Joy II), Fluffy Clouds Plushie, and Sleepymoon Nightgown. Avoid giving Metal, Seafood, or Shore-Dweller tagged items—she politely rejects even decorative furniture if it carries a Metal tag.",
        ),
        (
            "What items do you need for Prepare Medowlyn's Furniture / Furniture Wishes?",
            "According to Version 1.0 community walkthroughs, prepare three items for her indoor afternoon tea room: a Pink & White Ceramic Cup (buy from Glenn's Goods for 60 Dough), a Cuddly Nook Plushie Stand (learn the Inspo Card from your backpack and craft at the DIY Bench), and any 1x1 Table in your inventory. Completing the quest awards Dough and a Fruity Rice Cake Trio.",
        ),
        (
            "What does Medowlyn's Plushie Exchange perk do, and what animal is she?",
            "Medowlyn is a sheep-themed Plushie Designer (official Japanese name: メードリン, voiced by Takako Tanaka in Japanese; English VA TBA). At Bond Lv. 2 she unlocks Plushie Exchange, allowing you to trade duplicate Inspo Cards for collectible plushies once per day.",
        ),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Medowlyn</strong> (JP: メードリン) is a <strong>Season of Snowfall limited Neighbor</strong>—a sheep-themed <strong>Plushie Designer</strong> available through <strong>February 22, 2027 (05:59:59 UTC+8)</strong>. Meet her twice in <strong>Hexia Zone H84 (Cloudslumber Islet)</strong>, pick up the <strong>Washed-Ashore Plushie</strong> on your home beach, and hit <strong>Bond Lv. 2</strong> before the season ends (Bond Lv. 3 to move her in). Gift free <strong>Wildgrass</strong> or Oven-baked <strong>Cloudlet Cookies</strong> for fast Bond XP.
    </div>

    <div class="table-wrap" id="profile">
      <table>
        <thead><tr><th>Attribute</th><th>Details</th></tr></thead>
        <tbody>
          <tr><td><strong>Name &amp; Official Role</strong></td><td><div class="avatar-cell"><img src="/assets/petit-planet/avatars/medowlyn.webp" width="52" height="52" alt="" fetchpriority="high"><div><span class="avatar-name">Medowlyn (メードリン)</span><span class="avatar-role">Plushie Designer · "Stitching Beautiful Memories into Fluffy Plushies" (Official)</span></div></div></td></tr>
          <tr><td><strong>Availability</strong></td><td><span class="tag limited">Season of Snowfall (Limited)</span> Complete 2 encounters &amp; reach <strong>Bond Lv. 2 before Feb 22, 2027 (05:59:59 UTC+8)</strong> to keep invite eligibility (Official)</td></tr>
          <tr><td><strong>Species &amp; Birthday</strong></td><td>Sheep · July 5 (Community-Reported)</td></tr>
          <tr><td><strong>Encounter Location</strong></td><td><strong>Cloudslumber Islet</strong> in <strong>Hexia Zone H84</strong> (<a href="/petit-planet/starsea-voyage/">Starsea Voyage</a>, Community-Reported)</td></tr>
          <tr><td><strong>Move-In Requirement</strong></td><td>2 Starsea encounters + Bond Lv. 2 before Feb 22 + <em>The Drifting Plushie</em> + <strong>Bond Lv. 3</strong> &amp; open <a href="/petit-planet/neighbors/#limits">Luca Arbor slot</a> (Community-Reported)</td></tr>
          <tr><td><strong>Signature Perk</strong></td><td><strong>Plushie Exchange (Bond Lv. 2)</strong> — trade spare duplicate Inspo Cards for plushies (Community-Reported)</td></tr>
          <tr><td><strong>Loved Gifts</strong></td><td>Wildgrass, Cloudlet Cookies, Fluffy Clouds Plushie, Sleepymoon Nightgown (Community-Reported)</td></tr>
          <tr><td><strong>Voyage Specialties</strong></td><td>Harvesting (Expert), Bug-Catching (Enthusiast), Woodcutting (Enthusiast) (Community-Reported)</td></tr>
          <tr><td><strong>Voice Actor</strong></td><td>Japanese: <strong>Takako Tanaka</strong> · English: <strong>TBA</strong> (<a href="/petit-planet/voice-actors/#medowlyn">full cast list</a>)</td></tr>
        </tbody>
      </table>
    </div>

    {render_tool_strip(
      "Open Medowlyn recipes & planning tools:",
      [
        ("Bake Cloudlet Cookies (Oven) →", "/petit-planet/recipes/?cookware=oven&q=Cloudlet+Cookies", True),
        ("Filter Season of Snowfall Neighbors →", "/petit-planet/neighbors/?group=seasonal", False),
        ("Plan Village Housing Load →", "/petit-planet/map/?preset=plaza-village#planner-tool", False),
        ("Track Feb 22 Seasonal Cutoff →", "/petit-planet/updates/?server=america#countdown", False),
      ],
    )}

    {fig('/assets/petit-planet/frames/medowlyn-official-art.webp', 'Official Petit Planet illustration of Neighbor Medowlyn surrounded by thread spools, buttons, needles, and fluffy sheep plushies', 'Official HoYoverse artwork of Medowlyn, the Season of Snowfall Plushie Designer.')}

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="how-to-get">
      <h2>How to Find &amp; Unlock Medowlyn (Cloudslumber Islet, Hexia H84)</h2>
      <p class="pp-prose">Because settled Neighbors currently cannot move out and <strong>Season of Snowfall closes on February 22, 2027 (05:59:59 UTC+8)</strong>, prioritize meeting Medowlyn and <a href="/petit-planet/heyu/">Heyu</a> before filling all <a href="/petit-planet/neighbors/#limits">Luca Arbor housing slots</a>:</p>
      <ol class="quick-steps">
        <li><strong>Stock Star Anchors:</strong> Finish Day 2 <a href="/petit-planet/questline/?q=Travel+Preparations"><em>Travel Preparations</em></a> and buy up to 3 daily <strong>Star Anchors</strong> from <a href="/petit-planet/loomix-mart/#star-anchors">Loomix Mart</a> (100 / 200 / 200 Footprints).</li>
        <li><strong>Enter Hexia Zone H84 (1st Encounter):</strong> Switch to the seasonal <strong>Hexia Zone H84</strong> sector on your Starsea Map and land on <strong>Cloudslumber Islet</strong> to trigger <em>A Chance Encounter</em> and reach <strong>Bond Lv. 1</strong>.</li>
        <li><strong>Use the Hidden Islet Trick if Missing:</strong> If all visible H84 nodes are already explored and Cloudslumber Islet does not show up, keep landing on any explored H84 islet with a Star Anchor—hidden encounter islets can randomly transform on arrival.</li>
        <li><strong>Trigger the Second Encounter:</strong> Meet Medowlyn a <strong>second time</strong> in the Starsea (she can also appear on follow-up islets such as Little Jar Islet or Countryside Islet) to hit <strong>Bond Lv. 2</strong>, lock in her seasonal invite eligibility, and unlock <em>The Runaway Plushie at the Tea Party</em> / <em>The Drifting Plushie</em>.</li>
      </ol>
      {fig('/assets/petit-planet/frames/starsea-map-ui.webp', 'General Petit Planet Starsea Map interface showing sector selector, First Encounters silhouettes, and Teleport controls', 'General Starsea Map UI reference (shown on Taffeh T31)—switch sectors to Hexia Zone H84 and watch First Encounters silhouettes for Cloudslumber Islet.')}
    </section>

    <section id="drifting-plushie">
      <h2>The Drifting Plushie: Beach Location &amp; Move-In Steps</h2>
      <p class="pp-prose">Do not burn extra Star Anchors searching outer islets for Medowlyn's missing plushie—just like <a href="/petit-planet/tika/#missing-shears">Tika's Big Shears</a>, the quest item washes up back on your own coast:</p>
      <ol class="quick-steps">
        <li><strong>Return to your home planet:</strong> Sail home after Medowlyn mentions the missing tea party guest during her Bond Lv. 2 encounter.</li>
        <li><strong>Walk your home beach shoreline:</strong> Inspect the sand along the water's edge to find and pick up the <strong>Washed-Ashore Plushie</strong>.</li>
        <li><strong>Invite Medowlyn via Starcove:</strong> Open <strong>Starcove</strong> (press <code>X</code> on PC), select Medowlyn's profile card to invite her for a Casual Visit, and hand back the plushie.</li>
        <li><strong>Place her 4×5 cottage:</strong> Handing over the plushie pushes Medowlyn to <strong>Bond Lv. 3 (Like-Minded Buddy)</strong>, unlocking <strong>Invite to Move In</strong>. Speak with <strong>Mobai</strong> for her Building Kit and check door clearance (1.5 flat tiles before drops, 2.5 before cliffs/water) in our <a href="/petit-planet/map/?preset=plaza-village#planner-tool">Planet Map &amp; Area Load Planner</a>.</li>
      </ol>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="furniture-quest">
      <h2>Prepare Medowlyn's Furniture &amp; Furniture Wishes (3 Items)</h2>
      <p class="pp-prose">After Medowlyn moves onto your planet and requests help decorating her afternoon tea room, gather these three exact pieces (Community-Reported from Version 1.0 walkthroughs):</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Required Item</th><th>Where to Get It</th><th>Cost / Notes</th></tr></thead>
          <tbody>
            <tr><td><strong>Pink &amp; White Ceramic Cup</strong></td><td>Buy from <strong>Glenn's Goods</strong></td><td><strong>60 Dough</strong> (unlocks cleanly via Omnidex/shop stock).</td></tr>
            <tr><td><strong>Cuddly Nook Plushie Stand</strong></td><td>Craft at your <strong>DIY Bench</strong></td><td>Open your backpack first to learn <em>Inspo Card: Cuddly Nook Plushie Stand</em>, then craft.</td></tr>
            <tr><td><strong>Any 1×1 Table</strong></td><td>Inventory / DIY Bench / Glenn</td><td>Keep any standard 1×1 footprint table in your backpack before talking to Medowlyn.</td></tr>
          </tbody>
        </table>
      </div>
      <p class="pp-prose">Handing in all three items completes <strong>Prepare Medowlyn's Furniture</strong>, sets up her cozy afternoon tea room, and rewards Dough plus a <strong>Fruity Rice Cake Trio</strong>.</p>
    </section>

    <section id="gifts">
      <h2>Medowlyn's Loved Gifts, Likes &amp; Avoid Tags (Community-Reported)</h2>
      <p class="pp-prose">Medowlyn is one of the cheapest Neighbors to level in Version 1.0 because she loves plain <strong>Wildgrass</strong> pulled straight from your yard—making daily gifting effortless. Each Neighbor accepts one gift per day before the <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server reset</a>:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Tier</th><th>Items / Tags</th><th>Fastest Way to Source</th></tr></thead>
          <tbody>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Wildgrass</strong></td><td>Zero-cost daily gift: pluck weeds around your planet or flower beds (keep wrapping paper handy for bonus Bond XP).</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Cloudlet Cookies</strong></td><td><strong>Secret Recipe</strong> (unlocked via Medowlyn Bond Lv. 3; bake in the <strong>Oven</strong>): <code>1× Purple/Rare Wheat (Strange or Plump Wheat) + 1× Milk</code> (+70 Strength, <em>Spreading Joy II</em>; Community-Reported). Open pre-filtered in <a href="/petit-planet/recipes/?cookware=oven&amp;q=Cloudlet+Cookies">Cooking Recipes</a>.</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Fluffy Clouds Plushie</strong></td><td>Furniture stock / plushie collection.</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Sleepymoon Nightgown</strong></td><td>Clothing stock at Glenn's Goods or <a href="/petit-planet/loomix-mart/">Loomix Mart</a> (remember Bond Lv. 5 kiosk rules for equipping).</td></tr>
            <tr><td><span class="tag starter">Likes (Easy Backup)</span></td><td>Plushies, blue or white items, dresses, flowers, tomato dishes</td><td>Spare hybrid blooms from <a href="/petit-planet/flower-breeding/">Flower Breeding</a> or blue/white decor.</td></tr>
            <tr><td><span class="tag no">Avoid (Disliked)</span></td><td><strong>Metal items</strong>, <strong>Shore-Dwellers</strong>, <strong>Seafood dishes</strong></td><td>Politely refused (daily gift turn is not wasted). Watch out for decorative furniture that secretly carries a <em>Metal</em> material tag!</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="bond-rewards">
      <h2>Bond Lv. 1–8 Unlocks, Plushie Exchange &amp; Season Keepsakes</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Bond Level</th><th>Key Unlock (Community-Reported)</th><th>Why It Matters</th></tr></thead>
          <tbody>
            <tr><td><strong>Lv. 1</strong></td><td>Exchange Contacts</td><td>Adds Medowlyn's profile and status tracker inside Starcove.</td></tr>
            <tr><td><strong>Lv. 2</strong></td><td><strong>Plushie Exchange</strong> &amp; Casual Visit</td><td>Locks in Season of Snowfall eligibility before Feb 22 + lets you trade duplicate Inspo Cards for plushies once daily.</td></tr>
            <tr><td><strong>Lv. 3</strong></td><td><strong>Invite to Move In</strong></td><td>Unlocks permanent planet residency after completing <em>The Drifting Plushie</em>.</td></tr>
            <tr><td><strong>Lv. 4</strong></td><td>Take Photos Together</td><td>Unlocks joint photo poses and Bond story scenes.</td></tr>
            <tr><td><strong>Lv. 5</strong></td><td>Recommended Outfits</td><td>Unlocks <a href="/petit-planet/neighbors/#neighbor-outfits">Neighbor Wardrobe outfit gifting</a> via Glenn's Goods green kiosk.</td></tr>
            <tr><td><strong>Lv. 6</strong></td><td>Homi Decor</td><td>Unlocks full interior home remodeling for Medowlyn's cottage.</td></tr>
            <tr><td><strong>Lv. 7–8</strong></td><td>Hangouts, Exclusive Title &amp; Bond 8 Outfit</td><td>Invite her to roam your planet and earn her exclusive Bond 8 title and outfit.</td></tr>
          </tbody>
        </table>
      </div>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/medowlyn-snowfall-outfits.webp', 'Official Season of Snowfall Keepsake outfits showing Medowlyn blue-and-white ruffled dress with Reaction: Brush Hair alongside Rebella and Heyu sets', 'Medowlyn Keepsake track awards her themed pastel dress set and Reaction: Brush Hair during Season of Snowfall.')}
        {fig('/assets/petit-planet/frames/snowfall-rewards.webp', 'Official Season of Snowfall event graphic showing Medowlyn beside Florium Gift Sleigh, Florium Secret Bench, and Florium Waltz Pillar', 'Pair Medowlyn Keepsake milestones with Snowberry Islet puzzles before February 22, 2027 (UTC+8).')}
      </div>
    </section>

    <section id="voyage-voice">
      <h2>Starsea Voyage Companion Perks &amp; Voice Actor</h2>
      <ul>
        <li><strong>Gathering specialties:</strong> Community companion logs rate Medowlyn as an <strong>Expert</strong> in <strong>Harvesting</strong> and an <strong>Enthusiast</strong> in both <strong>Bug-Catching</strong> and <strong>Woodcutting</strong>. Pair her with a mining/logging partner like <a href="/petit-planet/heyu/">Heyu</a> or a beachcombing/fishing specialist like <a href="/petit-planet/tika/">Tika</a> across your two <a href="/petit-planet/starsea-voyage/#companions">Starsea Voyage companion slots</a>.</li>
        <li><strong>Voice cast:</strong> Medowlyn's Japanese voice actor is <strong>Takako Tanaka</strong> (known for Hina in <em>Hinamatsuri</em>). Her English voice actor has not been officially announced yet (listed as TBA on our <a href="/petit-planet/voice-actors/#medowlyn">Voice Actors directory</a>).</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_heyu() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("how-to-get", "Find Heyu (Home of Yesteryear H84)"),
        ("vacation-quest", "As My Heart Desired & Beach Lounger"),
        ("winter-plum", "Winter Plum Decor & Frostpine Wood"),
        ("gifts", "Loved, Likes & Avoid Gifts"),
        ("bond-rewards", "Bond Lv. 1–8, Keepsakes & Lore"),
        ("voyage-voice", "Voyage Perks & Voice Actor"),
    ])
    faqs = [
        (
            "Where do you find Heyu (often spelled Hayu) in Petit Planet?",
            "Find Heyu on Home of Yesteryear Islet inside Hexia Zone H84 during Season of Snowfall Starsea Voyages (active until February 22, 2027, 05:59:59 UTC+8). If the islet does not appear directly on your Starsea Map, keep using Star Anchors to land on already-explored H84 islets—hidden Encounter Islets can randomly transform on arrival.",
        ),
        (
            "How do you invite Heyu to move in and finish As My Heart Desired?",
            "Official Season of Snowfall rules require meeting Heyu twice during Starsea Voyages and reaching Bond Lv. 2 before Feb 22, 2027 (UTC+8) to keep invite eligibility. According to Version 1.0 community-reported walkthroughs for his Bond Memo As My Heart Desired, buy a beach lounger from Glenn's Goods, place it on your home planet's beach, invite Heyu via Starcove, and talk to him to reach Bond Lv. 3, then claim his Building Kit from Mobai.",
        ),
        (
            "What are Heyu's favorite gifts and what items does he dislike?",
            "Community-reported loved gifts for Heyu are Welcoming Pine Seed (one is gifted on first meeting), Di San Xian (Secret Recipe unlocked via Heyu Bond Lv. 3; Cooking Pot: 1 Potato + 1 Purple/Rare Eggplant + 1 Pepper, +80 Strength, Power Spread I), Leisurely Pause Tea Stove, and Crane of Longevity Calligraphy Set. He likes white or black items, desserts, bathtubs, and water features, and refuses meat dishes as well as fish/seafood.",
        ),
        (
            "How do you get Heyu's Winter Plum furniture set and Frostpine Wood?",
            "Community-reported gifting logs indicate that giving Heyu preferred or higher-rarity purple items prompts him to mail back pieces and Inspo Cards from his signature Winter Plum set (including Miniature Landscape, Crane Incense Burner, Floor Cushion, Bath Towel Rack, Desk, and Bathtub). Gather Frostpine Wood by chopping Welcoming Pine trees on Pinespring Islet / Snowspring Islet in Hexia Zone H84.",
        ),
        (
            "What animal is Heyu, who voices him, and is Heyu actually sick?",
            "Heyu (official Japanese name: ホーユイ, frequently searched as Hayu) is a Red-crowned Crane who runs a hot spring inn, voiced by Howard Wang in English and Shohei Komatsu in Japanese. Queries asking if Heyu is sick stem from his wellness-obsessed innkeeper personality (soaking in hot springs, burning incense, meditating, and turning in early) and the Season of Snowfall Vol. 1 quest Snowstorm at the Hot Springs.",
        ),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Heyu</strong> (JP: ホーユイ; often searched as <em>Hayu</em>) is a <strong>Season of Snowfall limited Neighbor</strong>—a Red-crowned Crane <strong>Hot Spring Innkeeper</strong> available through <strong>February 22, 2027 (05:59:59 UTC+8)</strong>. Meet him twice in <strong>Hexia Zone H84 (Home of Yesteryear Islet)</strong>, place a beach lounger on your home coast for <em>As My Heart Desired</em>, and reach <strong>Bond Lv. 2</strong> before Feb 22 (Bond Lv. 3 to move in). Gift <strong>Welcoming Pine Seeds</strong> or Cooking Pot <strong>Di San Xian</strong> to farm his <strong>Winter Plum</strong> furniture set.
    </div>

    <div class="table-wrap" id="profile">
      <table>
        <thead><tr><th>Attribute</th><th>Details</th></tr></thead>
        <tbody>
          <tr><td><strong>Name &amp; Official Role</strong></td><td><div class="avatar-cell"><img src="/assets/petit-planet/avatars/heyu.webp" width="52" height="52" alt="" fetchpriority="high"><div><span class="avatar-name">Heyu (ホーユイ)</span><span class="avatar-role">Hot Spring Innkeeper · "Toss Some Cumin into the Hot Spring, and Let the Way Commune with Nature" (Official)</span></div></div></td></tr>
          <tr><td><strong>Availability</strong></td><td><span class="tag limited">Season of Snowfall (Limited)</span> Complete 2 encounters &amp; reach <strong>Bond Lv. 2 before Feb 22, 2027 (05:59:59 UTC+8)</strong> to keep invite eligibility (Official)</td></tr>
          <tr><td><strong>Species &amp; Birthday</strong></td><td>Red-crowned Crane · February 15 (Community-Reported)</td></tr>
          <tr><td><strong>Encounter Location</strong></td><td><strong>Home of Yesteryear Islet</strong> in <strong>Hexia Zone H84</strong> (<a href="/petit-planet/starsea-voyage/">Starsea Voyage</a>, Community-Reported)</td></tr>
          <tr><td><strong>Move-In Requirement</strong></td><td>2 Starsea encounters + Bond Lv. 2 before Feb 22 + <em>As My Heart Desired</em> beach lounger step + <strong>Bond Lv. 3</strong> &amp; open <a href="/petit-planet/neighbors/#limits">Luca Arbor slot</a> (Community-Reported)</td></tr>
          <tr><td><strong>Signature Return Set</strong></td><td><strong>Winter Plum</strong> furniture set (crafted with <a href="/petit-planet/materials/#frostpine-wood">Frostpine Wood</a>, Community-Reported)</td></tr>
          <tr><td><strong>Loved Gifts</strong></td><td>Welcoming Pine Seed, Di San Xian, Leisurely Pause Tea Stove, Crane of Longevity Calligraphy Set (Community-Reported)</td></tr>
          <tr><td><strong>Voyage Specialties</strong></td><td>Harvesting (Expert), Mining (Enthusiast), Woodcutting (Enthusiast) — Avoids Fishing, Bug-Catching &amp; Beachcombing (Community-Reported)</td></tr>
          <tr><td><strong>Voice Actors</strong></td><td>English: <strong>Howard Wang</strong> · Japanese: <strong>Shohei Komatsu</strong> (<a href="/petit-planet/voice-actors/#heyu">full cast list</a>)</td></tr>
        </tbody>
      </table>
    </div>

    {render_tool_strip(
      "Open Heyu recipes & planning tools:",
      [
        ("Cook Di San Xian (Cooking Pot) →", "/petit-planet/recipes/?cookware=pot&q=Di+San+Xian", True),
        ("Filter Season of Snowfall Neighbors →", "/petit-planet/neighbors/?group=seasonal", False),
        ("Plan Mountain Hot-Spring Layout →", "/petit-planet/map/?preset=mountain-terraces#planner-tool", False),
        ("Track Feb 22 Seasonal Cutoff →", "/petit-planet/updates/?server=america#countdown", False),
      ],
    )}

    {fig('/assets/petit-planet/frames/heyu-official-art.webp', 'Official Petit Planet illustration of Neighbor Heyu, a Red-crowned Crane holding a white feather fan beside red plum blossoms and a crane ink screen', 'Official HoYoverse artwork of Heyu, the Season of Snowfall Hot Spring Innkeeper.')}

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="how-to-get">
      <h2>How to Find &amp; Unlock Heyu (Home of Yesteryear Islet, Hexia H84)</h2>
      <p class="pp-prose">Heyu shares the same <strong>Season of Snowfall February 22, 2027 (05:59:59 UTC+8)</strong> cutoff as <a href="/petit-planet/medowlyn/">Medowlyn</a> and Rebella. Complete at least two Starsea encounters and hit <strong>Bond Lv. 2</strong> before the seasonal planet drifts away so you never lose the option to invite him:</p>
      <ol class="quick-steps">
        <li><strong>Prepare Star Anchors:</strong> Unlock Starsea Voyages via Day 2 <a href="/petit-planet/questline/?q=Travel+Preparations"><em>Travel Preparations</em></a> and buy daily <strong>Star Anchors</strong> from <a href="/petit-planet/loomix-mart/#star-anchors">Loomix Mart</a>.</li>
        <li><strong>Sail to Home of Yesteryear Islet (1st Encounter):</strong> Select <strong>Hexia Zone H84</strong> on the Starsea Map and land on <strong>Home of Yesteryear Islet</strong> to share tea with Heyu, receive a starter <strong>Welcoming Pine Seed</strong>, and hit <strong>Bond Lv. 1</strong>.</li>
        <li><strong>Reroll Explored H84 Nodes if Hidden:</strong> If Home of Yesteryear Islet is not visible after clearing H84, landing on any explored H84 islet with a Star Anchor can randomly convert it into an Encounter Islet.</li>
        <li><strong>Complete the Second Encounter:</strong> Meet Heyu a <strong>second time</strong> on a Starsea islet (players also report Blue Cave Islet follow-ups) to reach <strong>Bond Lv. 2</strong>, enable <em>Meet Anytime</em> in Starcove, and unlock his Bond Memo <em>As My Heart Desired</em>.</li>
      </ol>
      {fig('/assets/petit-planet/frames/heyu-bamboo-winter.webp', 'Official Petit Planet winter scene showing Red-crowned Crane Neighbor Heyu walking through a snowy bamboo grove', 'Heyu spawns in Hexia Zone H84 during Season of Snowfall—save an open Luca Arbor housing slot if you want him permanently on your planet.')}
    </section>

    <section id="vacation-quest">
      <h2>As My Heart Desired &amp; Beach Lounger Move-In Quest</h2>
      <p class="pp-prose">Once your second Starsea encounter unlocks <strong>As My Heart Desired</strong> and Heyu's vacation steps, finish his move-in chain back on your home planet:</p>
      <ol class="quick-steps">
        <li><strong>Buy a Beach Lounger:</strong> Visit <strong>Glenn's Goods</strong> and purchase a lounger suitable for outdoor beach placement.</li>
        <li><strong>Place It on Your Home Coast:</strong> Set the lounger cleanly on your home planet's sand (remember buildings and eligible beach items must sit wholly on sand, never straddling grass and sand).</li>
        <li><strong>Invite Heyu via Starcove:</strong> Open <strong>Starcove</strong> (<code>X</code> on PC), invite Heyu for a Casual Visit, and speak with him to advance his vacation step to <strong>Bond Lv. 3 (Like-Minded Buddy)</strong>.</li>
        <li><strong>Confirm Housing With Mobai:</strong> Select <strong>Invite to Move In</strong>, talk to <strong>Mobai</strong> to finalize Heyu's housing contract, and place his 4×5 cottage—plan a terraced hot-spring corner in our <a href="/petit-planet/map/?preset=mountain-terraces#planner-tool">Mountain Terraces Map Planner</a>.</li>
      </ol>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="winter-plum">
      <h2>Winter Plum Furniture Set &amp; Frostpine Wood Materials</h2>
      <p class="pp-prose">Gifting Heyu preferred items—especially higher-rarity purple furniture—frequently prompts him to mail back pieces and Inspo Cards from his signature <strong>Winter Plum</strong> collection (Community-Reported crafting set):</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Winter Plum Furniture Piece</th><th>Core Crafting Materials</th><th>Gathering Shortcut</th></tr></thead>
          <tbody>
            <tr><td><strong>Winter Plum Miniature Landscape</strong></td><td>Frostpine Wood, Stone / Quartz</td><td>Chop Welcoming Pine on <a href="/petit-planet/materials/#frostpine-wood">Pinespring Islet (H84)</a>.</td></tr>
            <tr><td><strong>Winter Plum Crane Incense Burner</strong></td><td>Frostpine Wood, Quartz / Ore</td><td>Keep daily <a href="/petit-planet/codes/">code Quartz</a> &amp; Starsea ore stocked.</td></tr>
            <tr><td><strong>Winter Plum Floor Cushion &amp; Desk</strong></td><td>Frostpine Wood, Raw Timber / Wildgrass</td><td>Transplant Welcoming Pine saplings home to cut Star Anchor cost.</td></tr>
            <tr><td><strong>Winter Plum Bath Towel Rack &amp; Bathtub</strong></td><td>Frostpine Wood, Flamewood / Broken Wood</td><td>Pairs directly with Heyu's liked <em>Bathtub</em> &amp; <em>Water Feature</em> gift tags.</td></tr>
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/heyu-winter-plum-hotspring.webp', 'Official Petit Planet Wonder Keepsakes preview showing the Snowlit Plum Hot Spring outdoor rock bath decorated with red plum blossoms and a folded towel', 'Season of Snowfall Keepsakes and Heyu return gifts build out an outdoor plum-blossom hot spring zone on your planet.')}
    </section>

    <section id="gifts">
      <h2>Heyu's Loved Gifts, Likes &amp; Avoid List (Community-Reported)</h2>
      <p class="pp-prose">Heyu follows a strict vegetarian hot-spring aesthetic—never hand him meat or seafood dishes. You can give one accepted gift per day before the <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server reset</a>:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Tier</th><th>Items / Categories</th><th>Fastest Way to Source</th></tr></thead>
          <tbody>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Di San Xian</strong></td><td><strong>Secret Recipe</strong> (unlocked via Heyu Bond Lv. 3; cook in the <strong>Cooking Pot</strong>): <code>1× Potato + 1× Purple/Rare Eggplant + 1× Pepper</code> (+80 Strength, <em>Power Spread I</em>; Community-Reported). Open pre-filtered in <a href="/petit-planet/recipes/?cookware=pot&amp;q=Di+San+Xian">Cooking Recipes</a>.</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Welcoming Pine Seed</strong></td><td>Received during your first encounter and gathered from Welcoming Pine trees in Hexia Zone H84 (<a href="/petit-planet/materials/#frostpine-wood">Frostpine route</a>).</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Leisurely Pause Tea Stove</strong></td><td>Specialty tea decor from Glenn's Goods / seasonal Inspo Cards.</td></tr>
            <tr><td><span class="tag yes">Loved (Best)</span></td><td><strong>Crane of Longevity Calligraphy Set</strong></td><td>Themed decor from Glenn's Goods / H84 progression.</td></tr>
            <tr><td><span class="tag starter">Likes (Easy Backup)</span></td><td>White or black items, desserts, bathtubs, water features</td><td>Simple vegetarian desserts or monochrome decor whenever you lack Purple Eggplant for Di San Xian.</td></tr>
            <tr><td><span class="tag no">Avoid (Disliked)</span></td><td><strong>Meat dishes</strong>, <strong>Fish / Seafood items</strong></td><td>Politely declined (does not spend your daily gift limit); check <em>Expand Preference List</em> in-game.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="bond-rewards">
      <h2>Bond Lv. 1–8 Rewards, Keepsakes &amp; "Is Heyu Sick?" Lore</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Bond Level</th><th>Key Unlock (Community-Reported)</th><th>Progression Benefit</th></tr></thead>
          <tbody>
            <tr><td><strong>Lv. 1</strong></td><td>Exchange Contacts</td><td>Unlocks Heyu's Starcove card after sharing tea on Home of Yesteryear Islet.</td></tr>
            <tr><td><strong>Lv. 2</strong></td><td>Casual Visit &amp; <em>As My Heart Desired</em></td><td>Locks in Season of Snowfall invite eligibility before Feb 22, 2027.</td></tr>
            <tr><td><strong>Lv. 3</strong></td><td><strong>Invite to Move In</strong></td><td>Lets you place Heyu's permanent residence through Mobai.</td></tr>
            <tr><td><strong>Lv. 4</strong></td><td>Take Photos Together</td><td>Unlocks joint photo mode with Heyu.</td></tr>
            <tr><td><strong>Lv. 5</strong></td><td>Recommended Outfits</td><td>Unlocks <a href="/petit-planet/neighbors/#neighbor-outfits">Neighbor Wardrobe outfit gifting</a> at Glenn's Goods.</td></tr>
            <tr><td><strong>Lv. 6</strong></td><td>Homi Decor</td><td>Unlocks full indoor renovation for Heyu's house (great for Winter Plum interiors).</td></tr>
            <tr><td><strong>Lv. 7–8</strong></td><td>Invite to Come Along, Title &amp; Bond 8 Outfit</td><td>Roam your planet with Heyu and earn his exclusive <em>"Heyu's"</em> title and matching outfit.</td></tr>
          </tbody>
        </table>
      </div>
      <div class="callout">
        <strong>"Is Heyu (Hayu) actually sick?":</strong> No ailment mechanic affects gameplay. Official HoYoverse character lore frames Heyu as a wellness-focused hot spring innkeeper who lives by soaking in hot springs, burning incense, meditating, turning in early, and sipping herbal tea—paired with the Season of Snowfall Vol. 1 winter storyline <em>Snowstorm at the Hot Springs</em> (<a href="/petit-planet/snowberry-islet/">Snowberry Islet &amp; Winter Event guide</a>).
      </div>
      {fig('/assets/petit-planet/frames/medowlyn-snowfall-outfits.webp', 'Official Season of Snowfall Keepsake outfits showcasing Heyu crane-themed bath towel wrap and Reaction: Crane Stance on the right beside Medowlyn and Rebella sets', 'Leveling Heyu Season of Snowfall Keepsakes unlocks his crane-themed hot spring towel outfit and Reaction: Crane Stance (right panel).')}
    </section>

    <section id="voyage-voice">
      <h2>Starsea Voyage Companion Perks &amp; Voice Actors</h2>
      <ul>
        <li><strong>Best gathering duo (Heyu + Tika):</strong> Community companion logs rate Heyu as an <strong>Expert</strong> in <strong>Harvesting</strong> and an <strong>Enthusiast</strong> in both <strong>Mining</strong> and <strong>Woodcutting</strong>, while he struggles with Fishing, Bug-Catching, and Beachcombing. Bringing Heyu alongside <a href="/petit-planet/tika/#voyage-voice">Tika</a> (Expert Harvesting + Beachcombing, Enthusiast Fishing + Bug-Catching) covers every single resource category on outer <a href="/petit-planet/starsea-voyage/#companions">Starsea Voyage islets</a> in one trip.</li>
        <li><strong>Voice cast:</strong> Heyu is voiced in English by <strong>Howard Wang</strong> (Luka in <em>Honkai: Star Rail</em>) and in Japanese by <strong>Shohei Komatsu</strong> (<a href="/petit-planet/voice-actors/#heyu">full EN/JP cast list</a>).</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_mac() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("official-status", "Official macOS & App Store Status"),
        ("apple-silicon", "Apple Silicon Workarounds & PlayCover"),
        ("intel-bootcamp", "Intel Mac Boot Camp Setup"),
        ("account-safety", "Fair Play & Account Risk Warning"),
        ("best-alternatives", "Safest Cross-Save Alternatives"),
    ])
    faqs = [
        ("Is Petit Planet available on Mac natively?", "No. Petit Planet launched on December 4, 2026 for Windows PC (HoYoPlay, Epic Games Store, Google Play Games PC), iOS/iPadOS, and Android, with Nintendo Switch 2 planned for 2027. HoYoverse has not released or announced a native macOS version."),
        ("Can you download Petit Planet from the Mac App Store on M1, M2, M3, or M4 Macs?", "No. The official Apple App Store listing (id6776621908) supports iPhone and iPadOS 15.0+ only and lists zero Mac devices, so Apple Silicon Macs cannot install the iOS version directly from the Mac App Store."),
        ("Why does Petit Planet crash on startup in PlayCover on Mac?", "Community PlayCover bug reports (Issue #2311) trace the immediate crash to a Unity keyboard initialization conflict. Enabling Ignore Unity Keyboard Initialization Error under PlayCover Settings -> Bypasses/Misc is the standard first step, but recent macOS builds can still crash on foreground launch."),
        ("Can using third-party Mac launchers or emulators get your Petit Planet account banned?", f"HoYoverse officially states emulators are not supported, and its Fair Play Statement plus December 16, December 24, and December 30, 2026 Account Penalty Notices ({BANNED_ACCOUNTS_TOTAL} penalized accounts across CMS 168410, 168497, and 168577) strictly ban unauthorized third-party plug-ins, automated scripting tools, or client modifications, with penalties including forced logouts, in-game mail warnings, and account bans. Avoid tools that alter game files or falsify device environments on your main account."),
        ("Is Petit Planet on GeForce NOW or Steam for Mac?", "No. Petit Planet is not natively listed on Steam and has no official GeForce NOW cloud launch announced as of December 21, 2026."),
    ]
    body = f"""
    <div class="answer-box">
      <strong>No native Mac version exists.</strong> Petit Planet runs officially on <strong>Windows PC</strong>, <strong>iOS/iPadOS</strong>, and <strong>Android</strong>—not macOS—and HoYoverse has disabled Apple Silicon Mac downloads on the official App Store listing (<code>id6776621908</code>). <strong>Intel Macs</strong> can run the official Windows client via Boot Camp; <strong>Apple Silicon (M1–M4)</strong> workarounds remain unofficial, unstable, and carry Fair Play account risks.
    </div>

    <div class="table-wrap" id="mac-options">
      <table>
        <thead><tr><th>Method / Option</th><th>Mac Hardware</th><th>Status (Dec 2026)</th><th>Verdict &amp; Account Risk</th></tr></thead>
        <tbody>
          <tr><td><strong>Native macOS / Mac App Store</strong></td><td>Apple Silicon &amp; Intel</td><td><span class="tag no">Not Available</span></td><td>Official iOS App Store listing (<code>id6776621908</code>) lists 0 Mac devices; no native macOS build announced.</td></tr>
          <tr><td><strong>Windows via Boot Camp</strong></td><td>Intel Macs only</td><td><span class="tag yes">Official Windows Client</span></td><td>Safest Mac option on Intel hardware if your GPU meets GTX 1060 / RX 590 and 18 GB free SSD specs.</td></tr>
          <tr><td><strong>PlayCover (iOS IPA Sideload)</strong></td><td>Apple Silicon (M1–M4)</td><td><span class="tag tbd">Unofficial / Crash-Prone</span></td><td>Community-reported Unity keyboard <code>SIGABRT</code> launch crash; PlayCover GitHub <code>#2311</code> remains open on newer macOS builds even with workaround enabled.</td></tr>
          <tr><td><strong>CrossOver / Wine</strong></td><td>Apple Silicon &amp; Intel</td><td><span class="tag no">Unofficial / Unstable</span></td><td>Community testing reports HoYoPlay launcher and Unity initialization crashes after client updates.</td></tr>
          <tr><td><strong>Parallels Desktop (Win ARM VM)</strong></td><td>Apple Silicon (M1–M4)</td><td><span class="tag tbd">Unofficial / Heavy Stutter</span></td><td>Runs slowly with frame pacing stutters; official notices state emulators/virtual environments are unsupported.</td></tr>
          <tr><td><strong>Third-Party Launchers (e.g., YAAGL)</strong></td><td>Apple Silicon</td><td><span class="tag no">Unofficial / Account Risk</span></td><td>Community wrappers bypass HoYoPlay, but modifying clients or using unauthorized plug-ins violates HoYoverse Fair Play rules.</td></tr>
          <tr><td><strong>Official Alternative (iPad / iPhone / PC)</strong></td><td>Any owner</td><td><span class="tag yes">Official &amp; Safe</span></td><td>Best zero-risk experience: shared HoYoverse account syncs progress automatically on your chosen regional server.</td></tr>
        </tbody>
      </table>
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="official-status">
      <h2>Official macOS, Mac App Store &amp; Cloud Status</h2>
      <p class="pp-prose">According to HoYoverse's Official Launch FAQ (167464) and Recommended Devices notices (167463 / 167465), Petit Planet officially supports <strong>Windows PC</strong> (HoYoPlay, Epic Games Store, Google Play Games PC), <strong>iOS/iPadOS 15.0+</strong>, and <strong>Android 9+</strong> (compatible with HarmonyOS), with Nintendo Switch 2 planned for 2027. Direct verification of the <a href="https://apps.apple.com/us/app/petit-planet/id6776621908" rel="noopener noreferrer" target="_blank">official Apple App Store listing</a> confirms 132 supported iPhone/iPad models (3.76 GB initial download; 10 GB free recommended) and <strong>zero Mac compatibility entries</strong>.</p>
      <p class="pp-prose">Petit Planet is also <strong>not listed on Steam</strong> and has <strong>no official GeForce NOW</strong> cloud streaming release as of December 21, 2026. Check full cross-device requirements on our <a href="/petit-planet/platforms/">Platforms, PC Specs &amp; File Size page</a>.</p>
      {fig('/assets/petit-planet/store-ui/official-device-specs.webp', 'Official Petit Planet Recommended and Minimum Devices specification chart covering Windows PC, iOS, and Android', 'Official HoYoverse device chart lists Windows PC, iOS, and Android only—no macOS client is supported.', eager=True)}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="apple-silicon">
      <h2>Apple Silicon (M1–M4) Community Workarounds &amp; Known Blockers</h2>
      <p class="pp-prose">Because Apple Silicon Macs cannot use Boot Camp and cannot install the iOS app natively from the Mac App Store, players looking at unofficial macOS setups run into four distinct hurdles (Community-Reported):</p>
      <ul>
        <li><strong>PlayCover (decrypted iOS IPA):</strong> Launching <code>com.HoYoverse.Planet</code> under PlayCover triggers a Unity iOS keyboard trampoline crash (<code>SIGABRT</code>). Inside PlayCover, open <strong>Settings → Bypasses/Misc</strong> and enable <strong>Ignore Unity Keyboard Initialization Error</strong>. However, open GitHub tracking (<code>PlayCover/PlayCover#2311</code>) documents that foreground launches on newer macOS builds can still close after one second even with that setting enabled, requiring Nightly updates and community patches.</li>
        <li><strong>CrossOver / Wine:</strong> Standard CrossOver bottles running HoYoPlay frequently hit launcher failures or Unity initialization crashes after game patches, making them unreliable for daily play.</li>
        <li><strong>Parallels Desktop (Windows 11 ARM VM):</strong> While a Windows ARM VM can open Windows apps on M-series Macs, graphical overhead causes heavy stuttering and high battery/memory drain compared to native iPad or Windows hardware.</li>
        <li><strong>Community Mac wrappers (e.g., YAAGL):</strong> Open-source launchers circulate in Mac gaming communities to bypass HoYoPlay, but they require manual patching after HoYoverse updates and sit outside official client support (see account risk warning below).</li>
      </ul>
    </section>

    <section id="intel-bootcamp">
      <h2>Intel Mac: Native Windows via Boot Camp (Only Official Mac Path)</h2>
      <p class="pp-prose">If you own an older <strong>Intel-based Mac</strong> with a dedicated GPU, Apple's Boot Camp lets you boot directly into <strong>Windows 10 (64-bit)</strong> and run the official PC client without emulation or wrappers:</p>
      <ol class="quick-steps">
        <li>Verify your Intel Mac meets the official Windows minimum specs: <strong>Windows 10 (64-bit) recommended</strong>, <strong>8 GB+ RAM</strong> (16 GB recommended), a DirectX 11.1 GPU equivalent to <strong>GTX 1060 / RX 590</strong> or higher, and at least <strong>18 GB free SSD space</strong>.</li>
        <li>Boot into your Windows Boot Camp partition and install the official launcher from the <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">Petit Planet HoYoPlay page</a> (or Epic Games Store).</li>
        <li>Open the bottom-left library icon in HoYoPlay, select <strong>Petit Planet</strong>, and use keyboard and mouse (native controller support is not available in Version 1.0).</li>
      </ol>
      {fig('/assets/petit-planet/store-ui/hoyoplay-library.webp', 'Official HoYoPlay PC launcher screenshot showing the bottom-left game library button and Petit Planet card', 'Install Petit Planet through HoYoPlay on a native Windows 10/11 PC or Intel Mac Boot Camp partition.')}
    </section>

    <section id="account-safety">
      <h2>Official Fair Play Rules &amp; Account Risk Warning</h2>
      <div class="callout warn">
        <strong>Official Enforcement Notices (CMS 168410, 168497 &amp; 168577, Dec 16, Dec 24 &amp; Dec 30, 2026):</strong> HoYoverse penalized <strong>460 accounts</strong> (Dec 4–15), <strong>230 accounts</strong> (Dec 16–23), and <strong>29 additional accounts</strong> (Dec 30 notice)—<strong>{BANNED_ACCOUNTS_TOTAL} accounts total</strong>—under its <em>Fair Play Statement</em>, explicitly warning against automated scripting tools, third-party assistance programs, account sharing/piloting, and unofficial top-ups (forced logouts, in-game mail warnings, chat bans, recovery of illicit gains, and account bans). HoYoverse strictly prohibits unauthorized third-party plug-ins, scripts, or tools that alter operating environments, modify game files, or falsify device information—and official device notices explicitly state that <strong>emulators are not supported</strong>.
      </div>
      <p class="pp-prose">If you care about keeping your cosmetics, Travel Pass, or Starsea Call pulls safe, do <strong>not</strong> use client patchers, decrypted IPA injectors, or unofficial launchers on your primary HoYoverse account. Official customer support for account inquiries is available in-game or via <code>planetcs_en@hoyoverse.com</code>.</p>
    </section>

    <section id="best-alternatives">
      <h2>Safest Cross-Save Alternatives for Mac Owners</h2>
      <ul>
        <li><strong>Play on iPad or iPhone (recommended for Apple users):</strong> Any iPad Air (2019+) or iPhone XS+ on iOS/iPadOS 15+ runs the official App Store build natively (10 GB free), with automatic cloud saves tied to your HoYoverse account.</li>
        <li><strong>Use a Windows PC or Android device:</strong> Progress syncs seamlessly across PC, iOS, and Android as long as you stay on the same regional server (<strong>{esc(SERVER_NAMES_TEXT)}</strong>—no server transfers). Review server lock and co-op rules in our <a href="/petit-planet/multiplayer/">Multiplayer &amp; Cross-Play guide</a> before creating your planet.</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_loomix_mart() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("starlight-parade", f"Starlight Parade Hat & All {STARRY_PICKS_COUNT} Prices"),
        ("how-to-open", "How to Open Loomix Mart & Tabs"),
        ("star-anchors", "Daily Star Anchors & Limits"),
        ("footprints-farming", "Fast Footprints Farming"),
        ("neighbor-warning", "Sold Out & Neighbor Outfits"),
    ])
    pick_rows = "\n          ".join(
        f'<tr id="{esc(item["slug"])}">'
        f'<td><strong>{esc(item["name"])}</strong></td>'
        f'<td>{esc(item["slot"])} · {"Core 4-pc" if item.get("core_outfit") else ("Accessory" if item["category"] == "outfit" else "Decor")}</td>'
        f'<td><strong>{int(item["footprints"]):,}</strong></td>'
        f'<td>{esc(item["appearance"])}</td>'
        f'</tr>'
        for item in STARRY_PICKS
    )
    anchor_rows = "\n          ".join(
        f'<tr><td><strong>Star Anchor #{idx}</strong></td><td><strong>{price:,} Footprints</strong></td>'
        f'<td>{"Best daily value; always buy first." if idx == 1 else ("Buy when hunting Encounter Islets or rare wood." if idx == 2 else "Optional third daily voyage; total daily buyout is " + f"{STAR_ANCHOR_DAILY_TOTAL:,}" + " Footprints.")}</td></tr>'
        for idx, price in enumerate(STAR_ANCHOR_PRICES, start=1)
    )
    faqs = [
        (
            "How do you get the Starlight Parade Hat in Petit Planet?",
            f"Buy the Starlight Parade Hat directly from Loomix Mart under the 24h (Daily New) tab -> Starry Surprise Picks for {STARLIGHT_HAT_PRICE:,} Footprints. It is fixed event stock from December 16 to December 28, 2026 (05:59:59 server time), so you do not need to wait for random daily shop rotation.",
        ),
        (
            "How many Footprints do you need for the full Starlight Parade set?",
            f"All {STARLIGHT_OUTFIT_COUNT} Starlight Parade clothing and accessory pieces total {STARLIGHT_OUTFIT_TOTAL:,} Footprints (Hat {STARLIGHT_HAT_PRICE:,}, Top 1,800, Pants 1,200, Shoes 1,000, Cane 1,200, Cream Mustache 1,200). Skipping the Cane and Mustache drops the core {STARLIGHT_CORE_COUNT}-piece outfit to {STARLIGHT_CORE_TOTAL:,} Footprints, while adding Starry Surprise Night Wallpaper and Flooring ({STARRY_DECOR_TOTAL:,}) brings the full {STARRY_PICKS_COUNT}-item buyout to {STARRY_PICKS_TOTAL:,} Footprints.",
        ),
        (
            "Why does the Starlight Parade Hat say Sold Out, and can I gift it to a Neighbor?",
            "Each Starry Surprise Picks item is limited to 1 purchase per account and turns Sold Out immediately after buying. Do not try to hand your personal hat directly to a Neighbor—keep it in your wardrobe, reach Bond Lv. 5, and buy a neighbor-sized copy from the green Neighbor Wardrobe kiosk inside Glenn's Goods.",
        ),
        (
            "How many Star Anchors can you buy from Loomix Mart each day?",
            f"You can buy up to {STAR_ANCHOR_DAILY_CAP} Star Anchors per day ({STAR_ANCHOR_PRICES[0]} Footprints for the first, {STAR_ANCHOR_PRICES[1]} for the second, and {STAR_ANCHOR_PRICES[2]} for the third, totaling {STAR_ANCHOR_DAILY_TOTAL:,} Footprints), and your backpack holds up to {STAR_ANCHOR_BAG_CAP} Star Anchors at a time.",
        ),
    ]
    body = f"""
    <div class="answer-box">
      <strong>Starlight Parade Hat:</strong> Buy at <strong>Loomix Mart → 24h → Starry Surprise Picks</strong> for <strong>{STARLIGHT_HAT_PRICE:,} Footprints</strong> (fixed stock through <strong>Dec 28, 05:59:59 server time</strong>; {STARLIGHT_OUTFIT_COUNT}-piece outfit <strong>{STARLIGHT_OUTFIT_TOTAL:,}</strong>, all <strong>{STARRY_PICKS_COUNT} items {STARRY_PICKS_TOTAL:,}</strong>).
    </div>

    <section id="starlight-parade">
      <h2>Starlight Parade Hat &amp; All {STARRY_PICKS_COUNT} Starry Surprise Picks Prices</h2>
      <p class="pp-prose">Unlike standard <strong>Daily Styles</strong> clothing at the bottom of Loomix Mart, the <strong>Starry Surprise Picks</strong> shelf does <strong>not</strong> rotate randomly each day. All {STARRY_PICKS_COUNT} items stay available for every player until <strong>Jingle! It's Starry Surprise Day!</strong> closes on <strong>December 28, 2026 at 05:59:59 server time</strong> (check your server's exact rollover on our <a href="/petit-planet/updates/#countdown">live countdown tracker</a>):</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Exact In-Game Item</th><th>Slot &amp; Tier</th><th>Footprints</th><th>Visual &amp; Set Notes</th></tr></thead>
          <tbody>
            {pick_rows}
          </tbody>
          <tfoot>
            <tr><td colspan="2"><strong>Core {STARLIGHT_CORE_COUNT}-Piece Outfit Subtotal (Hat + Top + Pants + Shoes)</strong></td><td><strong>{STARLIGHT_CORE_TOTAL:,}</strong></td><td>Complete wearable look without optional accessories.</td></tr>
            <tr><td colspan="2"><strong>Full {STARLIGHT_OUTFIT_COUNT}-Piece Starlight Parade Outfit Total</strong></td><td><strong>{STARLIGHT_OUTFIT_TOTAL:,}</strong></td><td>All {STARLIGHT_OUTFIT_COUNT} purple wearable items (incl. Cane &amp; Mustache).</td></tr>
            <tr><td colspan="2"><strong>Starry Surprise Night Decor Subtotal ({STARRY_DECOR_COUNT} Items)</strong></td><td><strong>{STARRY_DECOR_TOTAL:,}</strong></td><td>Pairs with free holiday furniture from daily balloons.</td></tr>
            <tr><td colspan="2"><strong>Full {STARRY_PICKS_COUNT}-Item Starry Surprise Picks Buyout</strong></td><td><strong>{STARRY_PICKS_TOTAL:,}</strong></td><td>Exact total ({STARLIGHT_OUTFIT_TOTAL:,} + {STARRY_DECOR_TOTAL:,}) before Dec 28.</td></tr>
          </tfoot>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/loomix-starry-picks.webp', 'Petit Planet Loomix Mart 24h Daily New tab showing Travel Supplies Star Anchor at 100 Footprints above the Starry Surprise Picks grid with Starlight Parade Hat (1,000), Top (1,800), Pants (1,200), Shoes (1,000), Cane (1,200), and Cream Mustache (1,200)', 'Loomix Mart 24h tab: Starlight Parade Hat sits in the top-left slot of Starry Surprise Picks for 1,000 Footprints, directly below Travel Supplies.', eager=True)}
      <div class="callout">
        <strong>Footprints Budget Priority:</strong> Short on Footprints before Dec 28? Grab the <strong>Starlight Parade Hat ({STARLIGHT_HAT_PRICE:,})</strong> and <strong>Starlight Parade Top (1,800)</strong> first for <strong>2,800 Footprints</strong>, then finish the <strong>{STARLIGHT_CORE_COUNT}-piece core outfit ({STARLIGHT_CORE_TOTAL:,})</strong> before adding the Cane, Cream Mustache, or interior walls. Keep at least <strong>{STAR_ANCHOR_PRICES[0]} Footprints/day</strong> in reserve for your first discounted Star Anchor.
      </div>
    </section>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="how-to-open">
      <h2>How to Open Loomix Mart &amp; Navigate Shop Tabs</h2>
      <p class="pp-prose">Loomix Mart unlocks early in your home planet progression when Mobai introduces the <em>Decorate the Planet</em> memo. Once unlocked, you have two fast ways to open the shop:</p>
      <ol class="quick-steps">
        <li><strong>Fastest shortcut during events:</strong> Open the <strong>Events Hub (F2 on PC)</strong>, select <strong>Jingle! It's Starry Surprise Day!</strong>, and click the <strong>Loomix Store</strong> button ("Limited-Time Items Now Available!") in the bottom-left corner.</li>
        <li><strong>Home planet plaza terminal:</strong> Walk to the central plaza beside <strong>Mobai</strong>, interact with the Loomix Mart vending terminal, and select <strong>Loomix Mart</strong>.</li>
        <li><strong>Pick the right tab:</strong> Stay on the top <strong>24h (Daily New)</strong> tab for <em>Travel Supplies</em> (Star Anchors), <em>Starry Surprise Picks</em> (fixed event items), and <em>Daily Styles</em> (player-specific rotating clothes and furniture). Save rare rotating clothes to the <strong>6-slot Heart Wishlist</strong> tab so you can track them across daily 06:00 resets.</li>
      </ol>
      {fig('/assets/petit-planet/frames/loomix-event-shortcut.webp', 'Petit Planet Jingle! Its Starry Surprise Day! event menu highlighting the bottom-left Loomix Store shortcut button with red hat icon and Event Rewards previews', 'During Starry Surprise Day (Dec 16–28), tap Loomix Store in the bottom-left corner of the event screen to jump straight to the Starlight Parade shelf.')}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="star-anchors">
      <h2>Daily Star Anchors: Escalating Prices &amp; Backpack Cap</h2>
      <p class="pp-prose">Outside seasonal outfits, your most important recurring Loomix Mart purchase is the <strong>Star Anchor</strong> under <em>Travel Supplies</em>—required to land on outer islets during <a href="/petit-planet/starsea-voyage/">Starsea Voyages</a>. Prices reset every day at <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server time</a>, and your backpack holds at most <strong>{STAR_ANCHOR_BAG_CAP} Star Anchors</strong>:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Daily Purchase</th><th>Footprints Cost</th><th>Recommended Strategy</th></tr></thead>
          <tbody>
            {anchor_rows}
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/loomix-star-anchor.webp', 'Petit Planet Loomix Mart Star Anchor purchase confirmation dialog showing Available Today 3, Quantity 3, and Total 500 Footprints', 'Buying all 3 daily Star Anchors costs 500 Footprints total (100 + 200 + 200). Your backpack caps at 10 Star Anchors.')}
    </section>

    <section id="footprints-farming">
      <h2>How to Farm Footprints Fast (Reach {STARRY_PICKS_TOTAL:,} Before Dec 28)</h2>
      <p class="pp-prose">Loomix Mart runs exclusively on <strong>Footprints</strong> rather than <a href="/petit-planet/dough-farming/">Dough</a>. If you need to build up {STARLIGHT_OUTFIT_TOTAL:,}–{STARRY_PICKS_TOTAL:,} Footprints quickly before the event closes, stack these four sources in order:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Footprints Source</th><th>Where to Find It</th><th>Fastest Way to Clear</th></tr></thead>
          <tbody>
            <tr><td><strong>1. Daily Footprints Rings</strong></td><td>Phone / Loomix Footprints → <strong>Daily</strong> tab</td><td>Complete your first full daily ring across Life Activities (fishing, cooking, farming), Neighbor chats/gifts, Social, and Planet Building before the 06:00 reset.</td></tr>
            <tr><td><strong>2. Tier-1 Ongoing Achievements</strong></td><td>Loomix Footprints → <strong>Ongoing</strong> tab (16 categories)</td><td>Target fast first-tier milestones—such as <em>Flotsam Salvager</em> (shoreline drifting stars), <em>Shooting Star Catcher</em> (bug net), and early <em>Insect Collector</em> tiers—then open the journal to press <strong>Claim</strong> manually.</td></tr>
            <tr><td><strong>3. Daily Vitality &amp; Archiboos</strong></td><td>Home planet &amp; Starsea islets</td><td>Shake trees, chop wood, fish, beachcomb, and catch <strong>Archiboos</strong> spawned by planet vitality to compound Footprints and Neighbor keepsakes.</td></tr>
            <tr><td><strong>4. Co-Op Vitality Bonus</strong></td><td>Visiting friends (<a href="/petit-planet/multiplayer/">Multiplayer guide</a>)</td><td>Gather, fish, and shake trees alongside friends on the same regional server to accelerate Footprint generation from routine chores.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="neighbor-warning">
      <h2>Sold Out Purchase Limit &amp; Neighbor Outfit Warning</h2>
      <div class="callout warn">
        <strong>1-Per-Account Limit (Sold Out):</strong> Every Starlight Parade piece and Starry Surprise Night wall/floor item can only be bought <strong>once</strong> from Loomix Mart before displaying <strong>Sold Out</strong>. Do not try to give away your personal Starlight Parade Hat directly.
      </div>
      <p class="pp-prose">If you want a Neighbor to wear matching Starlight Parade gear, keep your purchased piece registered in your personal wardrobe, raise that Neighbor to <strong>Bond Lv. 5</strong>, and use the green <strong>Neighbor Wardrobe kiosk</strong> at the back of Glenn's Goods to buy a neighbor-sized copy with Neighbor Outfit Tokens (full steps and the <em>Suggest Outfit</em> blank-menu fix are in our <a href="/petit-planet/neighbors/#neighbor-outfits">Neighbor Outfits guide</a>). For everyday Dough outfits and Starsea Call cosmetic banners, compare all free vs paid wardrobe routes on our <a href="/petit-planet/monetization/">Gacha &amp; Costs page</a>.</p>
    </section>
    """
    return body, faqs, []


def build_map() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("planner-tool", "Interactive Area Load Planner"),
        ("map-size", f"Map Size ({MAP_WIDTH}×{MAP_HEIGHT}) & Chunks"),
        ("footprints", f"Building Footprints ({len(MAP_FOOTPRINTS)})"),
        ("editor-rules", "Planetmaker & Terraforming Rules"),
        ("layout-ideas", f"{len(MAP_PRESETS)} Layout Ideas & Blueprints"),
        ("map-planner", "Planetmaker vs Web Map Editors"),
    ])

    preset_btns = "".join(
        f'<button type="button" class="pp-planner-btn{" is-active" if idx == 0 else ""}" '
        f'data-preset-btn="{esc(pr["id"])}" aria-pressed="{"true" if idx == 0 else "false"}">{esc(pr["name"])}</button>'
        for idx, pr in enumerate(MAP_PRESETS)
    )

    footprint_rows = "\n          ".join(
        f'<tr><td><strong>{esc(f["name"])}</strong></td>'
        f'<td><strong>{esc(f["size"])}</strong></td>'
        f'<td>{esc(f["status"])}</td>'
        f'<td>{esc(f["rule"])}</td></tr>'
        for f in MAP_FOOTPRINTS
    )

    preset_rows = "\n          ".join(
        f'<tr id="idea-{esc(pr["id"])}">'
        f'<td><strong>{esc(pr["name"])}</strong><br><small>{esc(pr["tier"])}</small><br><a href="/petit-planet/map/?preset={esc(pr["id"])}#planner-tool">Load in Planner →</a></td>'
        f'<td>Lv. {int(pr["recommended_level"])}+ · {int(pr["chunks"])} chunks</td>'
        f'<td>{esc(pr["best_for"])}</td>'
        f'<td>{esc(pr["summary"])}</td></tr>'
        for pr in MAP_PRESETS
    )

    # Farm plot progression rows derived from FARM_PLOTS_CFG single source of truth
    milestones_levels = [1, 3, 6, 8, 11, 13, 16, 18, 21, 22, 23, 26, 27, 29]
    def _plots_at(lv: int) -> int:
        return FARM_PLOTS_BASE + FARM_PLOTS_STEP * sum(1 for s in FARM_PLOTS_STEPS if s <= lv)

    farm_milestone_rows = "\n          ".join(
        f'<tr><td><strong>Lv. {lv}{"–40" if lv == 29 else ""}</strong></td>'
        f'<td><strong>{_plots_at(lv)} plots</strong></td>'
        f'<td>{(_plots_at(lv) * int(MAP_LOAD_WEIGHTS["crop"])):,} est. crop load</td>'
        f'<td>{("Starter cap (Item Mode unlocks via early Mobai memos)" if lv == 1 else ("Highland Area + Simple Wooden Ramp (1×3) unlock" if lv == 13 else ("Meteor Shower + Full Terraforming (Cliff Layer 10 & Water Mode)" if lv == 23 else ("Max Version 1.0 farm cap—split across 2–4 chunks to avoid 10,000 cap" if lv == 29 else f"+{FARM_PLOTS_STEP} farm plots"))))}</td></tr>'
        for lv in milestones_levels if lv in (1, 3, 6, 8, 11, 13, 16, 18, 21, 22, 23, 26, 27, 29)
    )

    planner_payload = json.dumps(
        {
            "chunk_load_limit": CHUNK_LOAD_LIMIT,
            "farm_plots": FARM_PLOTS_CFG,
            "load_weights": MAP_LOAD_WEIGHTS,
            "presets": MAP_PRESETS,
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")

    default_preset = MAP_PRESETS[0] if MAP_PRESETS else {
        "name": "Plaza-Centric Village",
        "summary": "Cluster daily stations near the Neighbor Center Plaza.",
        "recommended_level": 13,
        "crops": 35,
        "trees": 8,
        "fences": 20,
        "decor": 18,
        "chunks": 2,
    }

    faqs = [
        (
            "How big is a Petit Planet map, and can you expand its borders?",
            f"Community measurements place both built-in planets (Hexia and Taffeh) on a {MAP_WIDTH}x{MAP_HEIGHT} cell grid divided into {CHUNK_SIZE}x{CHUNK_SIZE} chunks (about {HEXIA_GRASS:,} buildable grass cells on Hexia and {TAFFEH_GRASS:,} on Taffeh). You cannot expand the outer coastline beyond those borders; instead, Luca Arbor levels unlock the Highland Area (Lv. 13), raise your farm plot cap from {FARM_PLOTS_BASE} to {FARM_PLOTS_MAX} (Lv. 29), and unlock full vertical terraforming up to Layer {MAX_TOTAL_LAYER} ({MAX_CLIFF_LAYERS} layers above ground) at Lv. 23.",
        ),
        (
            "What is the best Petit Planet map planner or map editor?",
            "In-game, press K on PC (or open Planetmaker on your phone) to move buildings for free, multi-select layouts, and check your live Area Load meter. HoYoverse has no official web planner, so players planning full-island terraforming in a browser use the free community-made PetitMaker editor (petitmaker.cc), which offers 2D/3D views, building-rule checks, and Hexia/Taffeh templates.",
        ),
        (
            "How does the 10,000 Area Load limit work on your planet?",
            f"Your planet is partitioned into independent {CHUNK_SIZE}x{CHUNK_SIZE} chunks, each capped at {CHUNK_LOAD_LIMIT:,} Area Load. Adjacent chunks do not share spare load—objects crossing a border split their load across touched chunks. Community measurements place each crop plot around {MAP_LOAD_WEIGHTS['crop']} load (about 50 crops max out one chunk) and large trees around 375–400 load, so center large 90-plot farms over a 4-chunk intersection.",
        ),
        (
            "Can you move the Neighbor Center Plaza or Elsasani Pier Station?",
            "No. Both the 20x27 Neighbor Center Plaza and the 16x20 Station (Elsasani Pier) are permanently locked landmarks on every planet. Every other major structure—your 5x5 Cozy Villa, all 4x5 Neighbor houses, 7x7 Glenn's Goods, and 4x6 Omni-Gallery—can be relocated for free anytime inside Planetmaker.",
        ),
        (
            "Why won't my cliff, waterfall, or house place in Planetmaker?",
            "Most placement rejections come from four strict rules: cliffs at 4+ levels above ground require a full 3x3 support base within 3 layers below; waterfall edges must be capped on both sides by same-height cliffs with a flat downstream row; houses require 1.5 flat cells before a drop/coast and 2.5 cells before higher terrain or water in front of the door; and trees or buildings need open clearance around all sides and corners. If a tile glitches permanently, run Planetmaker -> [...] -> Repair Damaged Terrain.",
        ),
    ]

    body = f"""
    <div class="answer-box">
      <strong>Petit Planet Map Quick Facts:</strong> Hexia and Taffeh share a fixed <strong>{MAP_WIDTH}×{MAP_HEIGHT}</strong> cell grid (<strong>{CHUNK_SIZE}×{CHUNK_SIZE} chunks</strong>, each capped at <strong>{CHUNK_LOAD_LIMIT:,} Area Load</strong>; community-measured) with vertical sculpting up to <strong>Layer {MAX_TOTAL_LAYER}</strong> ({MAX_CLIFF_LAYERS} layers above ground) at <strong>Luca Arbor Lv. 23</strong>. Use the free <strong>Area Load &amp; Farm Grid Planner</strong> below before terraforming, pair in-game <strong>Planetmaker (<code>K</code>)</strong> with the community web editor <strong>PetitMaker</strong>, and design around the two locked landmarks (Plaza &amp; Station).
    </div>

    <section id="planner-tool" class="pp-planner-panel" aria-label="Petit Planet Area Load and Farm Grid Planner">
      <div id="pp-map-planner" data-config="{esc(planner_payload)}">
        <div class="pp-planner-head">
          <h2>Interactive Area Load &amp; Farm Grid Planner</h2>
          <span class="pp-planner-badge">{CHUNK_SIZE}×{CHUNK_SIZE} Chunk Cap: {CHUNK_LOAD_LIMIT:,} Load</span>
        </div>
        <div class="pp-planner-presets" role="group" aria-label="Layout blueprint presets">
          {preset_btns}
        </div>
        <p id="pp-preset-summary" class="pp-planner-preset-note">{esc(default_preset["name"])}: {esc(default_preset["summary"])}</p>

        <div class="pp-planner-levels" role="group" aria-label="Quick Luca Arbor level presets">
          <button type="button" class="pp-planner-btn" data-level-btn="1" aria-pressed="false">Lv. 1 (35 plots)</button>
          <button type="button" class="pp-planner-btn is-active" data-level-btn="13" aria-pressed="true">Lv. 13 (Highland)</button>
          <button type="button" class="pp-planner-btn" data-level-btn="23" aria-pressed="false">Lv. 23 (Terraforming)</button>
          <button type="button" class="pp-planner-btn" data-level-btn="29" aria-pressed="false">Lv. 29+ (90 max)</button>
        </div>

        <div class="pp-planner-controls">
          <div class="pp-planner-field">
            <label for="pp-arbor-level">Luca Arbor Level (1–40)</label>
            <input id="pp-arbor-level" type="number" min="1" max="40" value="13">
          </div>
          <div class="pp-planner-field">
            <label for="pp-plan-crops">Planned Crop Plots (0–90)</label>
            <input id="pp-plan-crops" type="number" min="0" max="90" value="35">
          </div>
          <div class="pp-planner-field">
            <label for="pp-plan-trees">Fruit / Timber Trees</label>
            <input id="pp-plan-trees" type="number" min="0" max="60" value="8">
          </div>
          <div class="pp-planner-field">
            <label for="pp-plan-fences">Fences &amp; Bridges</label>
            <input id="pp-plan-fences" type="number" min="0" max="120" value="20">
          </div>
          <div class="pp-planner-field">
            <label for="pp-plan-decor">Small Decor &amp; Flowers</label>
            <input id="pp-plan-decor" type="number" min="0" max="150" value="18">
          </div>
          <div class="pp-planner-field">
            <label for="pp-plan-chunks">16×16 Chunks Spanned</label>
            <select id="pp-plan-chunks">
              <option value="1">1 chunk (Single 16×16 zone)</option>
              <option value="2" selected>2 chunks (Border split)</option>
              <option value="3">3 chunks (L-zone / corridor)</option>
              <option value="4">4 chunks (4-Chunk Cross)</option>
            </select>
          </div>
        </div>

        <div class="pp-planner-readouts">
          <div class="pp-planner-card">
            <span class="pp-planner-kicker">Planet Unlocks at Selected Level</span>
            <span id="pp-out-max-plots" class="pp-planner-val" aria-live="polite">55 plots (Lv. 13)</span>
            <span id="pp-out-tool-tier" class="pp-planner-sub">Highland Area + Inclines (Item Mode)</span>
            <span id="pp-out-neighbor-slots" class="pp-planner-sub">Starter housing slots (first expansion: Lv. 17)</span>
          </div>
          <div class="pp-planner-card pp-planner-card-alt">
            <span class="pp-planner-kicker">Estimated Per-Chunk Area Load</span>
            <span id="pp-out-per-chunk" class="pp-planner-val" aria-live="polite">6,110 / 10,000 (61%)</span>
            <span id="pp-out-total-load" class="pp-planner-sub">12,220 est. load</span>
            <div class="pp-meter-wrap" aria-hidden="true"><div id="pp-out-meter-bar" class="pp-meter-bar is-safe" style="width:61%"></div></div>
            <span id="pp-out-status" class="pp-load-pill is-safe" aria-live="polite">Safe Budget (61%)</span>
          </div>
        </div>

        <p id="pp-out-advice" class="pp-planner-advice" aria-live="polite">Fits comfortably across 2 chunks with 3,890 load headroom per chunk.</p>

        <div id="pp-chunk-grid" class="pp-chunk-grid" aria-label="2x2 chunk load distribution preview">
          <div class="pp-chunk-cell is-active is-safe" data-chunk-cell="1"><span class="pp-chunk-name">Chunk A1 (16×16)</span><span class="pp-chunk-load">6,110 / 10,000</span><span class="pp-chunk-tag">61% used</span></div>
          <div class="pp-chunk-cell is-active is-safe" data-chunk-cell="2"><span class="pp-chunk-name">Chunk A2 (16×16)</span><span class="pp-chunk-load">6,110 / 10,000</span><span class="pp-chunk-tag">61% used</span></div>
          <div class="pp-chunk-cell is-idle" data-chunk-cell="3"><span class="pp-chunk-name">Chunk B1 (16×16)</span><span class="pp-chunk-load">0 / 10,000</span><span class="pp-chunk-tag">Reserve chunk</span></div>
          <div class="pp-chunk-cell is-idle" data-chunk-cell="4"><span class="pp-chunk-name">Chunk B2 (16×16)</span><span class="pp-chunk-load">0 / 10,000</span><span class="pp-chunk-tag">Reserve chunk</span></div>
        </div>
        <div class="pp-planner-share">
          <button type="button" id="pp-copy-share" class="pp-share-btn">Copy Share Link</button>
          <span id="pp-share-status" class="pp-share-status" aria-live="polite">Share this exact layout via URL parameters (no login or cookies required).</span>
        </div>
        <p class="pp-planner-footnote">Community-reported load weights used for planning: ~{MAP_LOAD_WEIGHTS['crop']} per crop plot, ~{MAP_LOAD_WEIGHTS['tree']} per tree (375–400 range), ~{MAP_LOAD_WEIGHTS['fence']} per fence/bridge estimate, ~{MAP_LOAD_WEIGHTS['decor']} per small decor item. Verify exact chunk usage in-game via Planetmaker's <strong>Area Load</strong> gauge.</p>
      </div>
    </section>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="map-size">
      <h2>Petit Planet Map Size, Chunks &amp; Area Load Limit</h2>
      <p class="pp-prose">Neither <strong>Hexia</strong> nor <strong>Taffeh</strong> lets you extend the outer ocean shoreline, so your buildable land area stays fixed across Version 1.0. Both starter planets share nearly identical surface dimensions (community-measured from in-game chunk grids)—the real expansion comes from unlocking the Highland Area at Lv. 13, stacking up to <strong>{MAX_CLIFF_LAYERS} cliff layers above ground (Layer {MAX_TOTAL_LAYER} max)</strong> at Lv. 23, and managing each <strong>{CHUNK_SIZE}×{CHUNK_SIZE} chunk's {CHUNK_LOAD_LIMIT:,} Area Load cap</strong>:</p>
      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead><tr><th>Map Metric (Community-Measured)</th><th>Hexia Planet</th><th>Taffeh Planet</th><th>Planning Takeaway</th></tr></thead>
          <tbody>
            <tr><td><strong>Total Canvas Grid</strong></td><td>{MAP_WIDTH} × {MAP_HEIGHT} cells</td><td>{MAP_WIDTH} × {MAP_HEIGHT} cells</td><td>Identical outer bounds; choose by <a href="/petit-planet/hexia-vs-taffeh/">palette &amp; starter Neighbor</a>.</td></tr>
            <tr><td><strong>Chunk Grid Layout</strong></td><td>{CHUNK_COLS} cols × {CHUNK_ROWS} rows ({CHUNK_SIZE}×{CHUNK_SIZE})</td><td>{CHUNK_COLS} cols × {CHUNK_ROWS} rows ({CHUNK_SIZE}×{CHUNK_SIZE})</td><td>Toggle <em>Display Area Load</em> on the map to spot chunk lines before placing farms.</td></tr>
            <tr><td><strong>Buildable Grass Cells</strong></td><td>{HEXIA_GRASS:,} cells</td><td>{TAFFEH_GRASS:,} cells</td><td>Virtually identical (+{TAFFEH_GRASS - HEXIA_GRASS} grass cells on Taffeh).</td></tr>
            <tr><td><strong>Beach / Sand Cells</strong></td><td>{HEXIA_BEACH:,} cells</td><td>{TAFFEH_BEACH:,} cells</td><td>Houses and eligible build-menu items can sit wholly on sand, never half-grass/half-sand.</td></tr>
            <tr><td><strong>Per-Chunk Area Load Cap</strong></td><td>{CHUNK_LOAD_LIMIT:,} / chunk</td><td>{CHUNK_LOAD_LIMIT:,} / chunk</td><td>Adjacent chunks never share spare budget; split heavy crops and trees across borders.</td></tr>
            <tr><td><strong>Max Elevation</strong></td><td>Layer {MAX_TOTAL_LAYER} ({MAX_CLIFF_LAYERS} above ground)</td><td>Layer {MAX_TOTAL_LAYER} ({MAX_CLIFF_LAYERS} above ground)</td><td>Ground is Layer 1; Layer 5+ cliffs require a full 3×3 base within 3 layers below.</td></tr>
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/map-planetmaker-load.webp', 'Petit Planet Planetmaker overhead grid view showing the top-left Items, Path, and locked Cliff/Water Mode icons alongside the top-right Area Load gauge, three-dot menu, and Layer 3 indicator', 'Planetmaker overhead view: watch the top-right Area Load meter and Layer readout while arranging grids; Cliff and Water icons unlock at Luca Arbor Lv. 23.', eager=True)}

      <h3>Farm Plot Cap &amp; Luca Arbor Expansion Milestones</h3>
      <p class="pp-prose">Farm plots are capped globally by your planet's <strong>Luca Arbor level</strong> (separate from local Area Load). Because each crop plot consumes roughly <strong>{MAP_LOAD_WEIGHTS['crop']} Area Load</strong>, a single {CHUNK_SIZE}×{CHUNK_SIZE} chunk fills up around 50 plots—meaning endgame <strong>{FARM_PLOTS_MAX}-plot farms</strong> must straddle at least two (and ideally four) chunks:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Luca Arbor Level</th><th>Max Farm Plots</th><th>Est. Full-Farm Load</th><th>Map &amp; Building Milestone</th></tr></thead>
          <tbody>
            {farm_milestone_rows}
          </tbody>
        </table>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="footprints">
      <h2>Building Footprints &amp; Fixed Landmarks ({len(MAP_FOOTPRINTS)} Core Structures)</h2>
      <p class="pp-prose">Before drawing roads or carving rivers, anchor your design around the two <strong>permanently locked landmarks</strong>—the <strong>Neighbor Center Plaza</strong> and <strong>Station (Elsasani Pier)</strong>. Every other building can be moved for free anytime in Planetmaker's Item Mode (community-measured cell footprints):</p>
      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead><tr><th>Structure / Landmark</th><th>Footprint (Cells)</th><th>Relocation</th><th>Placement &amp; Clearance Rule</th></tr></thead>
          <tbody>
            {footprint_rows}
          </tbody>
        </table>
      </div>
    </section>

    <section id="editor-rules">
      <h2>Planetmaker App, Terraforming Unlocks &amp; Building Rules</h2>
      <p class="pp-prose">You do not need to wait until endgame to organize your planet, but you should avoid carving permanent rivers or mountains until Lv. 23 unlocks all sculpting brushes:</p>
      <ol class="quick-steps">
        <li><strong>Early Story (Item Mode — Free Relocations):</strong> Finish Mobai's <em>Create a Better Outdoor Space</em> memo to unlock <strong>Planetmaker</strong> (press <code>K</code> on PC). Move your Cozy Villa, Neighbor cottages, Glenn's Goods, and Omni-Gallery for <strong>0 Dough</strong> with instant placement—clear wild grass, trees, and flowers from the footprint first.</li>
        <li><strong>Luca Arbor Lv. 13 (Highland &amp; Inclines):</strong> Unlock the elevated Highland Area and craft Mobai's <strong>1×3 Simple Wooden Ramp</strong> at your DIY Bench (full materials and mission fix in our <a href="/petit-planet/incline/">Incline Guide</a>).</li>
        <li><strong>Luca Arbor Lv. 23 (Full Landscaping):</strong> Build the <em>Stargazing Campsite</em> Vignette for the Meteor Shower milestone, then finish Mobai's <strong>Planet Landscaping Galore</strong> quest to unlock <strong>Cliff Mode</strong> (up to Layer {MAX_TOTAL_LAYER}) and <strong>Water Mode</strong>.</li>
        <li><strong>Use Multi-Select &amp; Terrain Repair:</strong> Open Planetmaker's top-right <code>[...]</code> menu to multi-select entire crop beds or <a href="/petit-planet/flower-breeding/">hybrid flower layouts</a>, or select <strong>Repair Damaged Terrain</strong> if a sculpted tile glitches (<a href="/petit-planet/updates/#patch-notes">Dec 14–17 hotfix</a>).</li>
      </ol>
      <div class="table-wrap">
        <table>
          <thead><tr><th>System</th><th>Strict In-Game Placement Rule</th><th>How to Avoid Red Rejections</th></tr></thead>
          <tbody>
            <tr><td><strong>Tall Cliffs (Layer 5–10)</strong></td><td>Cliffs 1–3 levels above ground stack vertically; cliffs 4+ levels above ground require a full <strong>3×3 base</strong> reaching within 3 layers below.</td><td>Step outer cliff tiers inward as you build past Layer 4 instead of trying to raise a sheer 9-layer pillar.</td></tr>
            <tr><td><strong>Waterfalls &amp; Ponds</strong></td><td>Every raised water edge facing lower ground needs a <strong>same-height mountain cap</strong> on both ends (no taller block on top of the cap), and the full downstream row must sit at one flat level.</td><td>Level the landing trench first, keep both side pillar caps flush with the water surface, and never stack extra cliffs directly on waterfall caps.</td></tr>
            <tr><td><strong>House Doorways</strong></td><td>Houses need <strong>1.5 flat cells</strong> in front of the door before any drop or sea edge, and <strong>2.5 flat cells</strong> before higher terrain or water.</td><td>Leave a 3-tile courtyard pad in front of every Cozy Villa and Neighbor cottage before lining the street with canals or steps.</td></tr>
            <tr><td><strong>Bridges &amp; Ramps</strong></td><td>Bridges span water or lower ground only between two flat banks of equal height; ramps snap strictly onto a flat cliff matching their climb height.</td><td>Clear corner flowers and stray pavement notches on both banks, and account for <strong>2×3</strong> footprints on upgraded stairs.</td></tr>
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/incline-ramp-place.webp', 'Petit Planet Planetmaker build view aligning a wooden incline and bridge beside a flat green cliff edge', 'Bridges require two flat banks of equal height, while inclines snap flush against a cleared cliff face.')}
    </section>

    <section id="layout-ideas">
      <h2>{len(MAP_PRESETS)} Proven Petit Planet Map Layout Ideas</h2>
      <p class="pp-prose">Click any preset button in the <a href="#planner-tool">Area Load Planner above</a> to test its chunk budget, then adapt one of these four planet layouts to your current Luca Arbor level:</p>
      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead><tr><th>Layout Theme</th><th>Best Level &amp; Chunks</th><th>Best For</th><th>Zoning Blueprint</th></tr></thead>
          <tbody>
            {preset_rows}
          </tbody>
        </table>
      </div>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/map-plaza-chunk-grid.webp', 'Petit Planet Plaza-Centric Village build in Planetmaker showing brick paths, flowering plum trees, visible 16x16 chunk boundary line, Area Load gauge, and Layer 10 indicator', 'Plaza-Centric Village in Planetmaker: note the vertical chunk grid line splitting the paved boulevard and the Layer 10 elevation indicator at top right.')}
        {fig('/assets/petit-planet/frames/incline-terraces.webp', 'Petit Planet multi-tier mountain terraces linked by crafted wooden and stone inclines leading up to a hilltop residence', 'Multi-Tier Mountain Village: step cliffs upward with 3x3 base support and connect residential tiers using 1x3 ramps or 2x3 stone steps.')}
      </div>
      <div class="callout">
        <strong>Best Tip for Dreamcrown &amp; Profit Farms:</strong> Do not cram all {FARM_PLOTS_MAX} crop plots plus a fruit orchard into one {CHUNK_SIZE}×{CHUNK_SIZE} chunk. Place your farm grid over a <strong>4-chunk cross intersection</strong> (22–23 plots per chunk) and move dense fruit/timber trees into an adjacent woodland chunk so neither zone hits the {CHUNK_LOAD_LIMIT:,} Area Load wall while you farm <a href="/petit-planet/dough-farming/">Dough</a> or <a href="/petit-planet/materials/">rare materials</a>. Looking for dock-to-plaza entrance concepts, 5-tier house upgrade budgets, or Blueprint import codes? Jump to our <a href="/petit-planet/build-ideas/">Build Ideas, Entrance Design &amp; Island Tours guide</a>.
      </div>
    </section>

    <section id="map-planner">
      <h2>In-Game Planetmaker vs Community Web Map Planner (PetitMaker)</h2>
      <p class="pp-prose">HoYoverse does not provide an official browser-based map editor, so players combine two complementary tools depending on whether they are making quick tweaks or redesigning an entire planet:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Feature</th><th>In-Game Planetmaker (Press <code>K</code>)</th><th>PetitMaker Web Editor (Community Tool)</th></tr></thead>
          <tbody>
            <tr><td><strong>Cost &amp; Account</strong></td><td>Built into Petit Planet (free)</td><td>Free, open-source browser app at <a href="https://petitmaker.cc/" rel="noopener noreferrer" target="_blank">petitmaker.cc</a> (no login required; unofficial fan project)</td></tr>
            <tr><td><strong>Views &amp; Templates</strong></td><td>Overhead build camera on your live save</td><td>Synced 2D grid + 3D preview (Free, Photo, Play &amp; Build cameras) with Hexia &amp; Taffeh starter maps</td></tr>
            <tr><td><strong>Rule Validation</strong></td><td>Live in-game placement &amp; Area Load meter</td><td>Checks cliffs (Layer 10 / 3×3 base), waterfall caps, door clearance, 10,000 chunk load, and 35–90 farm cap</td></tr>
            <tr><td><strong>Import / Export</strong></td><td>Saves directly to your live planet; share via Star Codes (<a href="/petit-planet/multiplayer/">Multiplayer</a>)</td><td>Imports your exact coastline from a max-zoom Regional Load screen recording and exports shareable map images</td></tr>
          </tbody>
        </table>
      </div>
      <p class="pp-prose"><strong>Recommended workflow:</strong> Sketch big Lv. 23 cliff/river overhauls in <strong>PetitMaker</strong> (or check chunk splits in our <a href="#planner-tool">Area Load Planner above</a>) before clearing trees in-game, then execute the layout section by section inside <strong>Planetmaker</strong> using multi-select so you never strand Neighbor houses or run out of load halfway through a build.</p>
    </section>
    """
    return body, faqs, [MAP_PLANNER_JS]


def build_questline() -> tuple[str, list[tuple[str, str]], list[str]]:
    chapter_counts = {
        ch["id"]: sum(1 for q in QUESTLINE_QUESTS if q["chapter"] == ch["id"])
        for ch in QUESTLINE_CHAPTERS
    }
    chip_html = [
        f'<button type="button" class="filter-chip active" data-quest-chapter="all" aria-pressed="true">All Chapters ({QUEST_STEPS_COUNT})</button>'
    ]
    select_opts = [f'<option value="all">All Chapters ({QUEST_STEPS_COUNT})</option>']
    for ch in QUESTLINE_CHAPTERS:
        cnt = chapter_counts.get(ch["id"], 0)
        chip_html.append(
            f'<button type="button" class="filter-chip" data-quest-chapter="{esc(ch["id"])}" aria-pressed="false">{esc(ch["short"])} ({cnt})</button>'
        )
        select_opts.append(
            f'<option value="{esc(ch["id"])}">{esc(ch["short"])} — {esc(ch["timing"])} ({cnt})</option>'
        )

    quest_rows = []
    for q in QUESTLINE_QUESTS:
        search_blob = f'#{q["order"]} {q["name"]} {q["chapter_label"]} {q["timing"]} {q["npc"]} {q["objective"]} {q["unlocks"]}'
        guide_link = (
            f'<br><a href="{esc(q["guide_href"])}">{esc(q["guide_label"])} →</a>'
            if q.get("guide_href") else ""
        )
        quest_rows.append(
            f'<tr id="q-{esc(q["id"])}" data-quest-row="1" data-chapter="{esc(q["chapter"])}" data-search="{esc(search_blob)}">'
            f'<td><strong>#{int(q["order"])}</strong><br><small>{esc(q["timing"])}</small></td>'
            f'<td><strong>{esc(q["name"])}</strong><br><small>{esc(q["chapter_label"])}</small></td>'
            f'<td>{esc(q["npc"])}</td>'
            f'<td>{esc(q["objective"])}</td>'
            f'<td>{esc(q["unlocks"])}{guide_link}</td>'
            f"</tr>"
        )

    def _plots_at(lv: int) -> int:
        return FARM_PLOTS_BASE + FARM_PLOTS_STEP * sum(1 for s in FARM_PLOTS_STEPS if s <= lv)

    luca_rows = []
    for m in LUCA_MILESTONES:
        lv = int(m["level"])
        plots_txt = f"{_plots_at(lv)} plots"
        luca_rows.append(
            f'<tr>'
            f'<td><strong>{esc(m["label"])}</strong></td>'
            f'<td>{esc(plots_txt)}</td>'
            f'<td>{esc(m["unlocks"])}</td>'
            f'<td>{esc(m["reward"])}</td>'
            f'</tr>'
        )

    chapter_cards = "".join(
        f'<div class="dir-card">'
        f'<h3>{esc(ch["short"])}: {esc(ch["name"])}</h3>'
        f'<p><strong>Window:</strong> {esc(ch["timing"])} · {chapter_counts.get(ch["id"], 0)} key quests</p>'
        f'<p class="pp-prose">{esc(ch["summary"])}</p>'
        f'</div>'
        for ch in QUESTLINE_CHAPTERS
    )

    toc = render_toc([
        ("quest-order", f"Full Quest Order ({QUEST_STEPS_COUNT} Quests)"),
        ("day-by-day", "Day 1 to Day 3+ Route"),
        ("luca-milestones", "Luca Arbor Lv. 1–40 Unlocks"),
        ("stuck-quests", "5 Common Stuck-Quest Fixes"),
        ("faq", "Questline & Discord Quest FAQ"),
    ])

    faqs = [
        (
            "What is the main questline order in Petit Planet?",
            f"Petit Planet tracks its main storyline through four sequential Story Memo chapters ({QUEST_STEPS_COUNT} major milestones): Chapter 1 When the Planet Was Born (Day 1 arrival, Luca Seed, Yunguo's house, Time for Bed), Chapter 2 When the Planet Grows (Miracle Parade Station for Event Center, Travel Preparations for First Starsea Voyage, Planetmaker, Glenn money tips), Chapter 3 When the Planet Takes Root (A Prettier Home 350 Home Rating, Glenn walk-in shop, Epistolarian's Desk, Anchor Day, Lv. 13 Inclines), and Chapter 4 When the Planet Flourishes (multi-day progression, Lv. 23 Stargazing Campsite & Planet Landscaping Galore, and Lv. 25 Trixie Star Newscaster).",
        ),
        (
            "How do you finish A Prettier Home (Home Rating 350) and Sell Furniture at Top Price to Glenn?",
            "For A Prettier Home, first wait one real-world daily reset after paying Mobai 1,200 Dough for A New House, then craft interior furniture from Inspo Cards at your DIY Bench and place items inside your cottage (press K to Decorate and P to check Home Rating) until the tracker hits 350/350. For Sell Furniture at Top Price to Glenn (part of All Sorts of Money-Making Tips), talk to Glenn and select What furniture are you buying today? instead of his regular selling menu, craft the requested Hot Pick furniture at your DIY Bench, and hand it in through that same top-price dialogue option.",
        ),
        (
            "Why is my Luca Arbor Grow button greyed out even with enough Jars of Luca?",
            "When you have enough Jars of Luca but Grow stays locked, you have hit a Story Memo or Life Memo prerequisite gate (common around When the Planet Grows -> Takes Root, Lv. 13, Lv. 23, and Lv. 25). Open your in-game Memo app, clear all remaining non-Luca tasks in both Story Memos and Life Memos—including Trixie, Mobai, or Neighbor sub-quests—and wait for the 06:00 server daily reset if an active task tells you to rest until tomorrow.",
        ),
        (
            "Is the Petit Planet Discord Quest part of the in-game questline?",
            "No. The official Version 1.0 Petit Planet Discord Quest (running December 4 to December 31, 2026 at 11:59 PM UTC) is an external Discord promotion that rewards Discord Orbs or a Discord Avatar Decoration—not in-game items or Story Memo progress. Accept it under Discord User Settings -> Quests / Gift Inventory while playing Petit Planet on desktop or mobile before December 31.",
        ),
    ]

    body = f"""
    <div class="answer-box">
      <strong>Petit Planet Questline:</strong> Clear all <strong>{QUEST_CHAPTERS_COUNT} Story Memo chapters</strong> ({QUEST_STEPS_COUNT} core quests)—<strong>When the Planet Was Born</strong> → <strong>When the Planet Grows</strong> → <strong>When the Planet Takes Root</strong> → <strong>When the Planet Flourishes</strong>—paired with 06:00 resets and Luca Arbor milestones (Lv. 13 Inclines, Lv. 23 Terraforming, Lv. 30 for 10 Sea Whistles).
    </div>

    {fig('/assets/petit-planet/frames/questline-prettier-home.webp', 'Petit Planet interior view showing the active A Prettier Home Story Memo tracker (Achieve a Home Rating of 350: 100/350) on the left and F2 Event Center, F3 Starsea Call, P Home Rating, and K Decorate shortcuts at top right', eager=True)}

    <section id="quest-order">
      <h2>Complete Petit Planet Questline Order ({QUEST_STEPS_COUNT} Story Memos)</h2>
      {toc}
      <div id="heartopia_in_content" class="heartopia-ad-slot"></div>
      <p class="pp-prose">Unlike combat RPGs, Petit Planet structures progression around four sequential <strong>Story Memo</strong> chapters—<strong>When the Planet Was Born</strong> (Day 1), <strong>When the Planet Grows</strong> (Day 1–2), <strong>When the Planet Takes Root</strong> (Day 2–3+), and <strong>When the Planet Flourishes</strong> (multi-day mid-to-late game). Use the chapter buttons or search bar below to check exact quest order, NPC triggers, and unlocks (community-verified for Version 1.0):</p>

      <div class="filter-bar" role="region" aria-label="Filter Petit Planet questline">
        <input type="search" id="quest-search" placeholder="Search quest, NPC, or unlock (e.g. Prettier Home, Glenn, Miracle Parade, Lv. 23)..." aria-label="Search Petit Planet quests">
        <select id="quest-chapter-select" aria-label="Filter by Story Memo chapter">
          {"".join(select_opts)}
        </select>
        <div class="filter-chips">
          {"".join(chip_html)}
        </div>
      </div>
      <div class="filter-status">
        <span id="quest-filter-status" aria-live="polite">Showing {QUEST_STEPS_COUNT} of {QUEST_STEPS_COUNT} Story Memo quests</span>
        <button type="button" id="quest-filter-clear" class="filter-clear" hidden>Clear filters</button>
      </div>

      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead>
            <tr><th>Order &amp; Day</th><th>Quest / Story Memo</th><th>Key NPC</th><th>How to Complete (Community-Verified)</th><th>What It Unlocks</th></tr>
          </thead>
          <tbody>
            {"".join(quest_rows)}
            <tr id="quest-empty-row" hidden><td colspan="5">No matching Story Memo quests found. Clear filters or search another quest name or NPC.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="day-by-day">
      <h2>Day 1 to Day 3+ Time-Gated Progression Route</h2>
      <p class="pp-prose">Several major upgrades finish overnight at <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server time</a>. Queue these exact steps on each day so you never lose a full real-world reset waiting on construction:</p>
      <ol class="quick-steps">
        <li><strong>Day 1 (Before First Reset):</strong> Clear <em>When the Planet Was Born</em> through <strong>Yunguo's Home</strong> and <strong>First-Day Dinner</strong>, redeem all <a href="/petit-planet/codes/">{CODES_COUNT} active codes</a> ({TOTAL_DOUGH:,} Dough), push your <strong>Luca Arbor to Lv. 5</strong> (unlocks Farming at Lv. 2 and Weather at Lv. 5), and deposit <strong>1,200 Dough</strong> with Mobai for <em>A New House</em> before resting for <em>Time for Bed</em>.</li>
        <li><strong>Day 2 (Core Unlocks):</strong> Walk into your upgraded cottage to start <strong>A Prettier Home</strong> (Home Rating 350), clear <strong>Miracle Parade Station</strong> with Trixie to open the <strong>Event Center (F2)</strong>, hand the Pink Toolbox to Elsasani in <strong>Travel Preparations</strong> to unlock <a href="/petit-planet/starsea-voyage/">Starsea Voyages</a> and Season of Snowfall, unlock <strong>Planetmaker (K)</strong> via Mobai, and finish Glenn's <strong>All Sorts of Money-Making Tips</strong>.</li>
        <li><strong>Day 3 (Glenn's Walk-In Shop &amp; Chapter 3):</strong> Talk to Glenn to start his shop construction quest—bring <strong>15× Raw Timber + 15× Quartz</strong> on <strong>Hexia</strong> or <strong>15× Flamewood + 15× Quartz</strong> on <strong>Taffeh</strong> (sail to Starsea islets if your planet is short on Quartz; see <a href="/petit-planet/materials/">Rare Materials</a>). Clear pending Life Memos (<em>Epistolarian's Desk</em>, <em>Assorted Floral Goods</em>, kitchen appliances) to advance through <strong>Anchor Day</strong> into Chapter 4.</li>
        <li><strong>Mid-Game to Endgame (Lv. 13 → Lv. 23 → Lv. 30+):</strong> Unlock the Mountain Area and <a href="/petit-planet/incline/">Simple Wooden Ramp</a> at Lv. 13, gather Meteorite Ore from dirt mounds (Lv. 9+) ahead of Lv. 23 so you can build the <em>Stargazing Campsite</em> and unlock full <a href="/petit-planet/map/">Planetmaker terraforming</a> immediately, then clear Trixie's multi-day <em>Star Newscaster</em> chain at Lv. 25.</li>
      </ol>
    </section>

    <section id="luca-milestones">
      <h2>Luca Arbor Lv. 1–40 Milestone Unlocks &amp; Rewards</h2>
      <p class="pp-prose">Growing the <strong>Luca Arbor</strong> with <strong>Jars of Luca</strong> (earned from Story/Life Memos and ongoing Loomix Footprints) is the backbone of planet expansion. Farm plot caps scale from <strong>{FARM_PLOTS_BASE} to {FARM_PLOTS_MAX} plots</strong> across 11 upgrades (Lv. {", ".join(str(x) for x in FARM_PLOTS_STEPS)}), while the official <strong>Planet Growth Rewards</strong> track awards <strong>10 free Sea Whistles</strong> by Lv. 30—remember to claim each Sea Whistle manually inside the <strong>Event Center (F2)</strong>:</p>
      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead>
            <tr><th>Luca Arbor Lv.</th><th>Farm Plot Cap</th><th>Major System / Story Unlock (Community-Reported)</th><th>Key Milestone Reward</th></tr>
          </thead>
          <tbody>
            {"".join(luca_rows)}
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/store-ui/luca-arbor-growth.webp', 'Official Petit Planet Planet Growth Rewards banner showing 10 free Sea Whistles unlocked by upgrading the Luca Arbor to Level 30', 'Claim Planet Growth Rewards (10 cumulative Sea Whistles by Luca Arbor Lv. 30) manually in the Event Center once Miracle Parade Station is completed.')}
    </section>

    <section id="stuck-quests">
      <h2>5 Most Common Stuck Quests &amp; How to Clear Them</h2>
      <p class="pp-prose">Most Petit Planet roadblocks happen because an objective requires a specific dialogue branch, an overnight reset, or clearing a side Life Memo before the next chapter flips:</p>
      <ol>
        <li><strong>A Prettier Home — Achieve a Home Rating of 350 (0/350):</strong> You must first complete <em>A New House</em> (pay Mobai 1,200 Dough and wait one daily reset). Once your cottage upgrades, learn Inspo Cards, craft interior tables, beds, shelves, and lamps at your DIY Bench, and place them indoors (press <code>K</code> to Decorate, <code>Q</code>/<code>E</code> to rotate, <code>P</code> to inspect Home Rating) until the live counter crosses <strong>350</strong>.</li>
        <li><strong>All Sorts of Money-Making Tips — Sell Furniture at Top Price to Glenn:</strong> This quest has three sequential parts—(1) top-price furniture sale, (2) selling creatures to Glenn, and (3) finishing a StarDash order. For step 1, do <strong>not</strong> sell the piece inside Glenn's general <em>I have something to sell</em> shop screen. Pick Glenn's dedicated <strong>"What furniture are you buying today?"</strong> prompt to learn today's Hot Pick (such as a Potted Plant), craft it at the DIY Bench, and submit it through that exact same prompt (<a href="/petit-planet/dough-farming/#glenn-hot-pick">Dough Farming tips</a>).</li>
        <li><strong>Luca Arbor "Grow" Button Greyed Out / Prerequisite Memo Lock:</strong> Raising the Luca Arbor alone never advances a chapter. If you hold enough Jars of Luca around <em>When the Planet Grows</em>, <em>Takes Root</em>, or Lv. 25 <em>When the Planet Flourishes</em> (<em>Trixie, the Planet's Star Newscaster</em>), check both your <strong>Story Memos</strong> and <strong>Life Memos</strong> tabs for unfinished Neighbor, Trixie, or building tasks—and re-log if an NPC dialogue bubble fails to trigger.</li>
        <li><strong>Event Center Locked (Cannot Claim Codes/Login Rewards):</strong> Keep advancing the Day 1–2 Story Memos until you visit the Galactic Bazaar and complete Trixie's <strong>Miracle Parade Station</strong> memo, which unlocks Event Center (<code>F2</code>) and Starsea Call (<code>F3</code>).</li>
        <li><strong>Lv. 23 Stargazing Campsite &amp; Planet Landscaping Galore!:</strong> Dig <strong>Meteorite Ore</strong> from dark dirt mounds on your home planet with a <strong>Shovel</strong> (unlocks at Lv. 9), place the <em>Stargazing Campsite</em> Blueprint in the mountain area, craft and place the required Radiant Star furniture inside the blueprint zone, watch the Meteor Shower cutscene with Mobai and Neighbors, and talk to Mobai afterward to claim the <strong>Landscaping</strong> Planetmaker pack (Cliff Mode Layer 10 &amp; Water Mode).</li>
      </ol>
      <div class="media-grid">
        {fig('/assets/petit-planet/frames/questline-home-decor.webp', 'Petit Planet indoor cottage decoration view placing wooden furniture with Q/E Rotate 90 degrees, F Confirm, and Esc Exit controls visible', 'A Prettier Home (350 Home Rating): craft higher-value interior furniture at your DIY Bench and place pieces inside your upgraded cottage using Decorate mode.')}
        {fig('/assets/petit-planet/frames/questline-glenn-stall.webp', 'Petit Planet dialogue menu at Glenn Stall showing Neighbor Wardrobe, I want to buy something, I have something to sell, and I wanna chat options', 'At Glenn Stall, avoid selling Hot Pick quest furniture through the standard I have something to sell menu—use his dedicated daily furniture prompt instead.')}
      </div>
    </section>
    """
    return body, faqs, [QUESTLINE_JS]


def build_build_ideas() -> tuple[str, list[tuple[str, str]], list[str]]:
    toc = render_toc([
        ("entrance-design", f"Build & Entrance Ideas ({BUILD_IDEAS_COUNT})"),
        ("house-upgrades", f"House Upgrades ({HOUSE_TIERS_COUNT} Tiers) & Calculator"),
        ("blueprints", "Blueprints Unlock & Import Codes (Lv. 4–5)"),
        ("island-tours", "Island Tours, Star Codes & Visitor Rules"),
    ])

    cats = [
        ("all", "All Styles"),
        ("entrance", "Entrance Design"),
        ("coastal", "Coastal"),
        ("neighborhood", "Neighborhood & Farm"),
        ("interior", "House Interior"),
    ]
    cat_btns = "".join(
        f'<button type="button" class="filter-chip{" active" if i == 0 else ""}" '
        f'data-build-cat="{esc(cid)}" aria-pressed="{"true" if i == 0 else "false"}">{esc(clabel)}</button>'
        for i, (cid, clabel) in enumerate(cats)
    )

    idea_cards = []
    for item in BUILD_IDEAS:
        search_blob = f'{item["name"]} {item["category_label"]} {item["stage_label"]} {item["summary"]} {item["key_pieces"]}'.lower()
        idea_cards.append(
            f'<div class="pp-build-card" id="idea-{esc(item["id"])}" data-build-card="1" '
            f'data-cat="{esc(item["category"])}" data-stage="{esc(item["stage"])}" data-search="{esc(search_blob)}">'
            f'<div class="pp-build-tags">'
            f'<span class="tag starter">{esc(item["category_label"])}</span>'
            f'<span class="tag tbd">{esc(item["stage_label"])}</span>'
            f'</div>'
            f'<h3>{esc(item["name"])}</h3>'
            f'<p>{esc(item["summary"])}</p>'
            f'<p class="pp-build-meta"><strong>Budget:</strong> {esc(item["chunks"])} · <strong>Key pieces:</strong> {esc(item["key_pieces"])}</p>'
            f'<a class="pp-build-link" href="/petit-planet/map/?preset={esc(item["map_preset"])}#planner-tool">Test Area Load in Map Planner →</a>'
            f'</div>'
        )

    house_rows = []
    from_opts = []
    to_opts = []
    for idx, t in enumerate(HOUSE_TIERS):
        house_rows.append(
            f'<tr>'
            f'<td><strong>{t["tier"]}. {esc(t["name"])}</strong></td>'
            f'<td>{esc(t["indoor"])}</td>'
            f'<td>{esc(t["outdoor"])}</td>'
            f'<td><strong>{esc(t["dough_label"])}</strong></td>'
            f'<td>{esc(t["rating_label"])}</td>'
            f'<td>{esc(t["unlocks"])}</td>'
            f'</tr>'
        )
        sel_from = " selected" if idx == 0 else ""
        sel_to = " selected" if idx == 2 else ""
        from_opts.append(f'<option value="{idx}"{sel_from}>{t["tier"]}. {esc(t["name"])}</option>')
        to_opts.append(f'<option value="{idx}"{sel_to}>{t["tier"]}. {esc(t["name"])}</option>')

    tiers_json = esc(json.dumps(HOUSE_TIERS, ensure_ascii=False))

    faqs = [
        (
            "What is the best Petit Planet entrance design before unlocking terraforming?",
            "Before Luca Arbor Lv. 23 unlocks Cliff and Water Mode, build around your two locked landmarks—Elsasani Pier (16x20) and Neighbor Center Plaza (20x27)—using a Classic Fountain Plaza or Forestcore Tree Tunnel. Both keep paths completely flat, use free Planetmaker building relocations, and stay well under the 10,000 per-chunk Area Load limit.",
        ),
        (
            "How do you visit another player's island for a Petit Planet tour?",
            "Open your menu, tap the planet-with-house icon, choose Stellar Code (Star Code), and enter the host's code to tour their planet even while they are offline—as long as both accounts share the same regional server. You can also look up at the sky and press Stargaze to browse nearby public planets.",
        ),
        (
            "How do you unlock and import Blueprints in Petit Planet?",
            "Complete Vignettes from your in-game phone to raise your Decorating Skill. Decorating Skill Lv. 4 unlocks the Blueprints system, and Lv. 5 lets you save custom layouts and import other players' blueprint codes under Blueprints -> Saved -> Import.",
        ),
        (
            "How much Dough and Home Rating do Petit Planet house upgrades cost?",
            "Via Mobai's Housing Services, Grasstop Grotto is free, Small Cottage costs 1,200 Dough (0 Rating), Charming Cottage costs 5,000 Dough (350 Rating), Bright Cottage (2 rooms) costs 50,000 Dough (600 Rating), and Cozy Villa (3 rooms) is community-reported at 50,000–150,000 Dough with 900–1,000 Home Rating.",
        ),
        (
            "How do I stop island tour visitors from harvesting my flowers or trees?",
            "Interact with your Planet's Name Board beside Elsasani Pier and open Visitor Management before sharing your Star Code publicly. Keep harvesting and tool permissions toggled off if you only want guests to explore and take photos.",
        ),
    ]

    body = f"""
    <div class="answer-box">
      <strong>Start every Petit Planet build around your two locked landmarks:</strong> the <strong>16×20 Elsasani Pier</strong> and <strong>20×27 Neighbor Center Plaza</strong> cannot move, while every other shop and house relocates for free in <strong>Planetmaker (<code>K</code>)</strong>. Filter all <strong>{BUILD_IDEAS_COUNT} entrance and island build blueprints</strong> below, budget all <strong>{HOUSE_TIERS_COUNT} house upgrades</strong>, unlock <strong>Blueprints at Decorating Skill Lv. 4–5</strong>, and host offline <strong>Island Tours via Star Codes</strong>.
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="entrance-design">
      <h2>Petit Planet Entrance Designs &amp; Build Ideas ({BUILD_IDEAS_COUNT} Blueprints)</h2>
      <p class="pp-prose">Because every Star Code visitor arrives at <strong>Elsasani Pier</strong> and walks straight toward the <strong>Neighbor Center Plaza</strong>, styling that dock-to-plaza corridor creates the biggest impact for island tours. Filter all <strong>{BUILD_IDEAS_COUNT} proven build layouts</strong> by zone or Luca Arbor unlock stage, then test any layout's chunk budget directly in our <a href="/petit-planet/map/#planner-tool">10,000 Area Load Map Planner</a>:</p>

      <div id="pp-build-hub">
        <div class="filter-bar" role="region" aria-label="Filter Petit Planet build ideas">
          <input type="search" id="build-idea-search" placeholder="Search entrance, fountain, bridge, forestcore, villa..." aria-label="Search build ideas">
          <select id="build-stage-select" aria-label="Filter by unlock stage">
            <option value="all">All Unlock Stages</option>
            <option value="early">Lv. 1–12 (Starter / No Terraforming)</option>
            <option value="highland">Lv. 13–22 (Highland &amp; Inclines)</option>
            <option value="terraform">Lv. 23+ (Cliff &amp; Water Terraforming)</option>
          </select>
          <div class="filter-chips" role="group" aria-label="Filter by build category">
            {cat_btns}
          </div>
        </div>
        <div class="filter-status">
          <span id="build-filter-status" aria-live="polite">Showing {BUILD_IDEAS_COUNT} of {BUILD_IDEAS_COUNT} build blueprints</span>
          <button type="button" id="build-filter-clear" class="filter-clear" hidden>Clear filters</button>
        </div>

        <div class="pp-build-grid">
          {"".join(idea_cards)}
        </div>
        <p id="build-empty-state" class="callout" hidden>No build ideas match those filters. Clear your search or switch back to <strong>All Styles</strong>.</p>
      </div>

      <div class="media-grid">
        {fig('/assets/petit-planet/frames/build-entrance-bridge.webp', 'Petit Planet town square entrance featuring star lanterns, cobblestone path, wooden bridge over blue canal water, and stone steps facing Neighbor Center Plaza', 'Lantern Bridge & Canal Entrance: framing the dock-to-plaza axis with twin star lanterns, a 2-wide bridge, and stone steps gives visitors an immediate focal point.', eager=True)}
        {fig('/assets/petit-planet/frames/build-coastal-busstop.webp', 'Petit Planet overhead Planetmaker view showing a coastal bus stop shelter, flower beds, stepping-stone water channel, Layer 10 indicator, and Area Load meter', 'Coastal Bus Stop & Waterfront layout in Planetmaker: keep structures wholly on grass or sand and watch the top-right Area Load gauge as you decorate.', eager=False)}
      </div>

      <div class="callout">
        <strong>4 Placement Rules Every Builder Hits First:</strong> (1) Keep <strong>3 flat tiles</strong> in front of every Cozy Villa and Neighbor cottage door (game requires 1.5 before drops and 2.5 before cliffs/water); (2) cap both ends of any waterfall edge with same-height cliffs; (3) step Layer 5–10 mountains inward on a 3×3 base; and (4) split heavy trees (~385 load) and crops (~200 load) across 16×16 chunk borders. Full technical rules sit on our <a href="/petit-planet/map/#editor-rules">Map &amp; Terraforming guide</a> and <a href="/petit-planet/incline/">Incline guide</a>.
      </div>
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="house-upgrades">
      <h2>House Upgrades ({HOUSE_TIERS_COUNT} Tiers), Costs &amp; Home Rating Calculator</h2>
      <p class="pp-prose">Upgrade your home through <strong>Mobai's Housing Services</strong> as you earn <a href="/petit-planet/dough-farming/">Dough</a> and raise your indoor <strong>Home Rating</strong> (press <code>P</code> inside your house and click <strong>Request Evaluation</strong>—re-evaluations are free and the game always saves your highest score):</p>

      <div id="pp-house-calc" class="pp-planner-panel" data-tiers="{tiers_json}">
        <div class="pp-planner-head">
          <h3>Interactive House Upgrade &amp; Home Rating Calculator</h3>
          <span class="pp-planner-badge">Mobai Housing Services · {HOUSE_TIERS_COUNT} Tiers</span>
        </div>
        <div class="pp-planner-controls">
          <div class="pp-planner-field">
            <label for="pp-house-from">Current House Tier</label>
            <select id="pp-house-from">{"".join(from_opts)}</select>
          </div>
          <div class="pp-planner-field">
            <label for="pp-house-to">Target House Tier</label>
            <select id="pp-house-to">{"".join(to_opts)}</select>
          </div>
          <div class="pp-planner-field">
            <label for="pp-current-rating">Your Current Home Rating</label>
            <input id="pp-current-rating" type="number" min="0" max="5000" value="150">
          </div>
        </div>
        <div class="pp-planner-readouts">
          <div class="pp-planner-card">
            <span class="pp-planner-kicker">Cumulative Dough Needed</span>
            <span id="pp-house-dough" class="pp-planner-val" aria-live="polite">6,200 Dough</span>
            <span id="pp-house-space" class="pp-planner-sub">10×10 (1 Room) indoor · 7×4 outdoor</span>
          </div>
          <div class="pp-planner-card pp-planner-card-alt">
            <span class="pp-planner-kicker">Home Rating Requirement</span>
            <span id="pp-house-rating" class="pp-planner-val" aria-live="polite">+200 Rating needed (350 req.)</span>
            <span class="pp-planner-sub">Press P indoors → Request Evaluation (free retries).</span>
          </div>
        </div>
        <p id="pp-house-note" class="pp-planner-advice" aria-live="polite">Path (2 upgrades): Small Cottage -> Charming Cottage. Clears A Prettier Home quest milestone, widens exterior footprint, and unlocks Loomix Decor 2-star options.</p>
      </div>

      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead><tr><th>Tier &amp; House Name</th><th>Indoor Space</th><th>Outdoor Plot</th><th>Upgrade Cost</th><th>Home Rating</th><th>What It Unlocks (Community-Reported)</th></tr></thead>
          <tbody>
            {"".join(house_rows)}
          </tbody>
        </table>
      </div>
      <ul>
        <li><strong>Fastest way to hit 350 / 600 / 900+ Home Rating:</strong> Place <em>unique</em> DIY Bench furniture pieces from learned Inspo Cards rather than spamming identical duplicates—cohesive color sets and higher-rarity quest/event pieces score significantly higher (<a href="/petit-planet/questline/#stuck-quests">A Prettier Home fix</a>).</li>
        <li><strong>Queue upgrades before 06:00 reset:</strong> House expansions complete at the next <a href="/petit-planet/beginner-guide/#daily-reset">06:00 server daily reset</a>, so deposit Dough before logging off.</li>
      </ul>
      {fig('/assets/petit-planet/frames/questline-home-decor.webp', 'Petit Planet indoor cottage decoration mode placing wooden chairs and tables with Q and E rotation prompts visible', 'Decorating indoors (press K, rotate with Q/E, check score with P): unique crafted furniture sets push Home Rating past 350 and 600 fastest.')}
    </section>

    <section id="blueprints">
      <h2>How to Unlock, Save &amp; Import Blueprints (Decorating Skill Lv. 4–5)</h2>
      <p class="pp-prose">You do not have to rebuild complex entrance plazas or courtyard layouts tile by tile. Complete <strong>Vignettes</strong> (mini furniture checklists on your in-game phone) to level up your <strong>Decorating Skill</strong>:</p>
      <ol class="quick-steps">
        <li><strong>Reach Decorating Skill Lv. 4:</strong> Unlocks the <strong>Blueprints</strong> feature in your phone menu so you can manage saved area templates.</li>
        <li><strong>Reach Decorating Skill Lv. 5:</strong> Unlocks saving your own custom planet zones as shareable Blueprints and importing community layout codes.</li>
        <li><strong>Import a Blueprint Code:</strong> Open your phone → <strong>Vignettes / Blueprints</strong> → <strong>Saved</strong> tab → click <strong>Import</strong> and paste a regional Blueprint Code to preview and place the build on your planet.</li>
        <li><strong>Plan full-island overhauls first:</strong> For whole-map cliff and river layouts before spending time in Planetmaker, sketch your Hexia or Taffeh map in the free browser planner <a href="https://petitmaker.cc/" rel="noopener noreferrer" target="_blank">PetitMaker (petitmaker.cc)</a>, then transfer key districts piece by piece.</li>
      </ol>
    </section>

    <section id="island-tours">
      <h2>Island Tours: How to Visit Planets With Star Codes &amp; Host Safely</h2>
      <p class="pp-prose">Whether you want to browse finished islands for inspiration or invite friends onto your own planet for a tour, Petit Planet supports both live co-op visits (up to 7 guests) and offline <strong>Star Code</strong> showcases:</p>
      <ol class="quick-steps">
        <li><strong>Visit via Star Code (Offline Tours):</strong> Open your game menu, tap the <strong>planet-with-house icon</strong>, select <strong>Stellar Code</strong>, and enter a player's Star Code to warp straight onto their planet (must be on the same server: {esc(SERVER_NAMES_TEXT)}).</li>
        <li><strong>Random Public Tours (Stargazing):</strong> Look up at your planet's sky and press the <strong>Stargaze</strong> prompt to inspect nearby public planets and request visits.</li>
        <li><strong>Share Your Planet &amp; Lock Permissions:</strong> Check your <strong>Planet Owner Panel</strong> or interact with the <strong>Planet's Name Board</strong> by Elsasani Pier to copy your Star Code and open <strong>Visitor Management</strong>—keep resource gathering/tools off during public tours to protect hybrid flowers and crops (<a href="/petit-planet/multiplayer/#eco-vitality">Eco Vitality &amp; permissions</a>).</li>
        <li><strong>Design for Tour Flow:</strong> Connect Elsasani Pier → Entrance Plaza → Neighbor Courtyard → Scenic Overlook in one loop so visitors naturally see your best builds without getting stuck on dead-end cliffs.</li>
      </ol>
      {fig('/assets/petit-planet/frames/multiplayer-visit.webp', 'Petit Planet players enjoying a cozy outdoor table gathering on a decorated host planet during an island visit', 'Create a natural walking loop from Elsasani Pier past your entrance plaza and outdoor hangout zones before publishing your Star Code.')}
    </section>
    """
    return body, faqs, [BUILD_IDEAS_JS]


def build_mods() -> tuple[str, list[tuple[str, str]], list[str]]:
    w1_cnt = int(MODS_POLICY.get("banned_wave1_count", 460))
    w2_cnt = int(MODS_POLICY.get("banned_wave2_count", 230))
    w3_cnt = int(MODS_POLICY.get("banned_wave3_count", 29))
    w1_cms = str(MODS_POLICY.get("banned_wave1_cms", "168410"))
    w2_cms = str(MODS_POLICY.get("banned_wave2_cms", "168497"))
    w3_cms = str(MODS_POLICY.get("banned_wave3_cms", "168577"))
    w3_date = str(MODS_POLICY.get("banned_wave3_date", "2026-12-30"))
    fan_cms = str(MODS_POLICY.get("fan_guide_cms", "168315"))

    toc = render_toc([
        ("risk-matrix", f"Mod & Tool Risk Matrix ({len(MODS_MATRIX)} Categories)"),
        ("official-enforcement", f"Official Ban Enforcement ({BANNED_ACCOUNTS_TOTAL} Accounts)"),
        ("safe-alternatives", "Safe Zero-Ban Customization Alternatives"),
        ("account-safety", "If You Already Installed a Mod or Script"),
    ])

    matrix_rows = "".join(
        f'<tr>'
        f'<td><strong>{esc(r["category"])}</strong></td>'
        f'<td>{esc(r["examples"])}</td>'
        f'<td><span class="tag {esc(r["risk_tag"])}">{esc(r["risk"])}</span></td>'
        f'<td>{esc(r["why"])}</td>'
        f'</tr>'
        for r in MODS_MATRIX
    )

    faqs = [
        (
            "Does Petit Planet support mods on PC, iOS, or Android?",
            "No. HoYoverse provides zero official mod support or Steam Workshop integration for Petit Planet. Its Fair Play Statement strictly prohibits unauthorized third-party plug-ins, scripts, client modifications, and tools that alter the operating environment.",
        ),
        (
            "Can GameBanana visual mods or outline removal get you banned in Petit Planet?",
            f"Yes—they carry high ban risk. Even cosmetic client hooks or shader/model injectors alter how the live-service client operates, which violates HoYoverse's Fair Play Statement. HoYoverse penalized {BANNED_ACCOUNTS_TOTAL} accounts across three December 2026 enforcement waves (CMS {w1_cms}, CMS {w2_cms}, and CMS {w3_cms}).",
        ),
        (
            "Are Petit Planet mod APKs or 'unlimited Dough' mod menus real?",
            "No. Dough, Lucasprouts, Curio Sea Whistles, and planet saves are stored server-side on HoYoverse's servers. Any downloadable mod menu or cracked APK promising unlimited currency is either an instant ban trigger or malware targeting your HoYoverse login.",
        ),
        (
            "Is the PetitMaker web map planner (petitmaker.cc) safe to use?",
            "Yes. PetitMaker runs entirely inside your web browser and never hooks into the Petit Planet client, reads memory, or modifies game files. You use it purely as a visual planning scratchpad before building manually inside Planetmaker.",
        ),
        (
            "What is the safest way to customize Petit Planet without mods?",
            "Use built-in Planetmaker (K) for 10-layer terraforming and free building moves, unlock Decorating Skill Lv. 4–5 Blueprint Codes to share and import designs, and follow HoYoverse's Fan Creations Guide v1.0 (CMS 168315) for non-commercial fan art and videos.",
        ),
    ]

    body = f"""
    <div class="answer-box">
      <strong>No—Petit Planet has no official mod support, and client mods risk permanent bans.</strong> Across three official December 2026 Account Penalty Notices (<strong>CMS {esc(w1_cms)}</strong>, <strong>CMS {esc(w2_cms)}</strong> &amp; <strong>CMS {esc(w3_cms)}</strong>), HoYoverse penalized <strong>{BANNED_ACCOUNTS_TOTAL} accounts</strong> ({w1_cnt} + {w2_cnt} + {w3_cnt}) for cheats, automated scripts, and unauthorized third-party tools. Skip GameBanana injectors and mod APKs—stick to built-in <strong>Planetmaker</strong>, <strong>Blueprints (Lv. 4–5)</strong>, and browser-only map planners.
    </div>

    <div class="table-wrap" id="risk-matrix">
      <table class="pp-wide-table">
        <thead><tr><th>Tool / Mod Category</th><th>Common Examples</th><th>Account Risk</th><th>Why (Official Policy &amp; Technical Basis)</th></tr></thead>
        <tbody>
          {matrix_rows}
        </tbody>
      </table>
    </div>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="client-risk-details">
      <h2>Why Client Mods &amp; Visual Injectors Trigger Bans</h2>
      <p class="pp-prose">Not every community tool touches your game client. Browser-only planners and built-in Blueprints stay strictly outside the game executable, whereas visual shader hooks, outline removers, and modified APKs alter how the live-service client runs:</p>
      {fig('/assets/petit-planet/frames/map-planetmaker-load.webp', 'Petit Planet official in-game Planetmaker overhead editor showing grid placement, Area Load gauge, and Layer controls', 'Use HoYoverse built-in Planetmaker (K) and Decorating Skill Blueprints instead of third-party client plugins or memory hooks.', eager=True)}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="official-enforcement">
      <h2>Official HoYoverse Fair Play &amp; Ban Enforcement Record</h2>
      <p class="pp-prose">Unlike single-player offline sims (such as Stardew Valley), Petit Planet is an always-online live-service title backed by active anti-cheat enforcement. Four official Version 1.0 notices define the exact boundary:</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Official Notice</th><th>Published</th><th>Confirmed Details</th></tr></thead>
          <tbody>
            <tr><td><strong>Account Penalty Notice (CMS {esc(w3_cms)})</strong></td><td>{esc(w3_date)}</td><td>Penalized <strong>{w3_cnt} additional accounts</strong> (notice text cites the Dec 16–23 review window) via account bans, chat bans, and recovery of illicit gains; reiterated warnings against <strong>automated scripting tools, third-party assistance programs</strong>, account sharing/piloting, and unofficial top-up channels.</td></tr>
            <tr><td><strong>Account Penalty Notice (CMS {esc(w2_cms)})</strong></td><td>2026-12-24</td><td>Penalized <strong>{w2_cnt} accounts</strong> (Dec 16–23) via account bans, chat bans, and recovery of illicit gains; explicitly warned against <strong>automated scripting tools and third-party assistance programs</strong> (forced logouts, in-game mail warnings, account bans).</td></tr>
            <tr><td><strong>Account Penalty Notice (CMS {esc(w1_cms)})</strong></td><td>2026-12-16</td><td>Penalized <strong>{w1_cnt} accounts</strong> (Dec 4–15) for cheating, scripts, illicit farming operations, and prohibited content; reiterated zero tolerance for unauthorized plug-ins and bug exploits.</td></tr>
            <tr><td><strong>Fan Creations Guide v1.0 (CMS {esc(fan_cms)})</strong></td><td>2026-12-11</td><td>Permits non-commercial derivative fan art, screenshots, videos, and physical crafts based on publicly released materials—does <strong>not</strong> authorize client patching, asset extraction injectors, or modded builds.</td></tr>
          </tbody>
        </table>
      </div>
      <div class="callout warn">
        <strong>Emulator &amp; Wrapper Overlap:</strong> Official device notices also state that <strong>emulators are not supported</strong>. Unofficial Mac wrappers, cracked IPAs, or modified launchers sit in the same Fair Play danger zone—see our <a href="/petit-planet/mac/#account-safety">Petit Planet on Mac &amp; Account Safety guide</a> before trying workarounds on your main account.
      </div>
    </section>

    <section id="safe-alternatives">
      <h2>Safe Zero-Ban Ways to Customize Your Planet</h2>
      <p class="pp-prose">You can achieve major visual overhauls and community build sharing without ever risking your HoYoverse account:</p>
      <ol class="quick-steps">
        <li><strong>Unlock Blueprints (Decorating Skill Lv. 4–5):</strong> Complete phone Vignettes to save custom districts and import community layout codes directly inside the game (<a href="/petit-planet/build-ideas/#blueprints">full Blueprint import steps</a>).</li>
        <li><strong>Plan Offline in a Browser With PetitMaker:</strong> Design full {MAP_WIDTH}×{MAP_HEIGHT} cliff, canal, and bridge grids in the free open-source browser editor <a href="https://petitmaker.cc/" rel="noopener noreferrer" target="_blank">petitmaker.cc</a> without touching any local game files (<a href="/petit-planet/map/#map-planner">feature comparison</a>).</li>
        <li><strong>Use Built-In Exterior, Path &amp; Sky Tools:</strong> Upgrade your house via Mobai to unlock exterior color swaps, pair brick/dirt paths with outdoor lighting, and adjust sky/terrain themes legally in Planetmaker (<code>K</code>).</li>
        <li><strong>Follow Official Notices Only:</strong> Check official policy updates, patch notes, and Fair Play statements directly on the <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">official Petit Planet website</a> rather than third-party mod download portals.</li>
      </ol>
      {fig('/assets/petit-planet/store-ui/official-device-specs.webp', 'Official Petit Planet Recommended and Minimum Devices chart listing Windows PC, iOS, and Android clients without emulators', 'Stick to official HoYoPlay, Epic Games Store, Google Play Games PC, iOS, or Android clients to stay 100% compliant with Fair Play rules.')}
    </section>

    <section id="account-safety">
      <h2>Already Tried a Third-Party Tool or Mod? What to Do Now</h2>
      <ul>
        <li><strong>Uninstall immediately and repair files:</strong> Remove any overlay injector, script macro, or third-party launcher, then run client file verification inside <strong>HoYoPlay</strong> (or perform a clean reinstall from the official App Store / Google Play).</li>
        <li><strong>Secure your HoYoverse account:</strong> If you ever entered your login inside an unofficial APK, mod menu, or "free Dough" site, immediately change your HoYoverse password and enable two-factor verification.</li>
        <li><strong>Contact official support for disputes:</strong> Use the in-game customer service portal or email <code>planetcs_en@hoyoverse.com</code>—never pay third-party "unban" services.</li>
      </ul>
    </section>
    """
    return body, faqs, []


def build_review() -> tuple[str, list[tuple[str, str]], list[str]]:
    overall = str(REVIEW_DATA.get("overall_score", "8.0 / 10"))
    verdict = str(REVIEW_DATA.get("verdict_short", ""))
    checked_date = str(REVIEW_DATA.get("app_store_checked", "2026-12-30"))
    app_ver = str(REVIEW_DATA.get("app_store_version", "1.0.0"))

    toc = render_toc([
        ("fit-checker", "30-Second Play-or-Skip Fit Checker"),
        ("scorecard", f"7-Category Review Scorecard ({overall})"),
        ("pros-cons", "What Works vs Top Player Complaints"),
        ("nalo-ai", "AI Barista Nalo & How to Toggle It Off"),
        ("who-should-play", "Who Should Play vs Skip"),
    ])

    score_rows = "".join(
        f'<tr>'
        f'<td><strong>{esc(c["area"])}</strong></td>'
        f'<td><span class="pp-score-track" aria-hidden="true"><span class="pp-score-fill" style="width:{int(round(float(c["score"]) * 10))}%"></span></span><strong>{esc(c["label"])}</strong></td>'
        f'<td>{esc(c["takeaway"])}</td>'
        f'</tr>'
        for c in REVIEW_CATEGORIES
    )

    faqs = [
        (
            "Is Petit Planet worth playing in 2026?",
            f"Yes for cozy life-sim fans playing in relaxed daily sessions. Version 1.0 scores {overall} in our breakdown (and {APP_STORE_RATING}/5 across {APP_STORE_COUNT:,} US Apple App Store ratings as of {checked_date}): all 10 Neighbors, full 169x140 terraforming, flower crossbreeding, and Starsea voyages are completely free, though overnight timers, Star Anchor caps, and no launch controller support hold back marathon binge sessions.",
        ),
        (
            "Is Petit Planet pay-to-win or aggressive with gacha?",
            "No—Starsea Call is strictly cosmetic (outfits and furniture sets) with published drop rates, 10-pull guarantees, and non-expiring exchange currency. All 10 movable Neighbors, quests, cooking, farming, and planet terraforming are free to unlock.",
        ),
        (
            "Why do Petit Planet user reviews and complaints look mixed?",
            "Most negative player reviews cluster around four specific pain points: (1) daily time-gates like overnight house upgrades and Star Anchor exploration limits, (2) the strict 10,000 per-chunk Area Load cap for dense builders, (3) missing launch controller and macOS/Steam support, and (4) polarizing reactions to Cafe Untamed's optional AI barista Nalo.",
        ),
        (
            "Can you turn off the AI NPC (Nalo) in Petit Planet?",
            "Yes. Cafe Untamed barista Nalo uses an interactive AI conversation model with cross-session memory by default, but HoYoverse includes an in-game toggle allowing players to switch AI features off and use standard scripted interactions instead.",
        ),
        (
            "Should I play Petit Planet or Heartopia first?",
            "Pick Petit Planet for full-planet outdoor terraforming (10 cliff layers, coastlines, sky tint) and 10 free animal Neighbors. Pick Heartopia if you want native Steam support, a lively shared seaside town, and intricate multi-story house building.",
        ),
    ]

    body = f"""
    <div class="answer-box">
      <strong>Verdict ({esc(overall)}):</strong> {esc(verdict)} Direct US Apple App Store check (<code>id6776621908</code>, Version {esc(app_ver)}, checked {esc(checked_date)}): <strong>{esc(APP_STORE_RATING)} / 5</strong> across <strong>{APP_STORE_COUNT:,} ratings</strong>—praised for lush visuals, 10 free Neighbors, and cosmetic-only gacha, while criticized for daily time-gates, 10,000 Area Load limits, and missing launch controller support.
    </div>

    <section id="fit-checker" class="pp-planner-panel" aria-label="Petit Planet Play or Skip Fit Checker">
      <div id="pp-review-fit">
        <div class="pp-planner-head">
          <h2>30-Second Play-or-Skip Fit Checker</h2>
          <span class="pp-planner-badge">Version 1.0 · Free-to-Play</span>
        </div>
        <div class="pp-fit-grid">
          <div class="pp-fit-group" data-fit-group="priority">
            <span class="pp-fit-label">1. What do you enjoy most?</span>
            <div class="pp-planner-presets">
              <button type="button" class="pp-planner-btn is-active" data-fit-val="terraform" aria-pressed="true">Island Terraforming</button>
              <button type="button" class="pp-planner-btn" data-fit-val="cozy-f2p" aria-pressed="false">Free Neighbors &amp; Farming</button>
              <button type="button" class="pp-planner-btn" data-fit-val="interiors" aria-pressed="false">Multi-Story Mansions</button>
            </div>
          </div>
          <div class="pp-fit-group" data-fit-group="pacing">
            <span class="pp-fit-label">2. How long are your sessions?</span>
            <div class="pp-planner-presets">
              <button type="button" class="pp-planner-btn is-active" data-fit-val="chill" aria-pressed="true">20–45 Min Daily</button>
              <button type="button" class="pp-planner-btn" data-fit-val="binge" aria-pressed="false">6+ Hour Binge Runs</button>
            </div>
          </div>
          <div class="pp-fit-group" data-fit-group="platform">
            <span class="pp-fit-label">3. Where do you want to play?</span>
            <div class="pp-planner-presets">
              <button type="button" class="pp-planner-btn is-active" data-fit-val="pc-mobile" aria-pressed="true">Windows PC / iOS / Android</button>
              <button type="button" class="pp-planner-btn" data-fit-val="console-mac" aria-pressed="false">Controller / Mac / Switch</button>
            </div>
          </div>
          <div class="pp-fit-group" data-fit-group="ai">
            <span class="pp-fit-label">4. Optional AI NPC chat (Nalo)?</span>
            <div class="pp-planner-presets">
              <button type="button" class="pp-planner-btn is-active" data-fit-val="neutral" aria-pressed="true">Curious / Don't Mind</button>
              <button type="button" class="pp-planner-btn" data-fit-val="off" aria-pressed="false">Prefer Scripted Only</button>
            </div>
          </div>
        </div>
        <div class="pp-fit-result">
          <span id="pp-fit-verdict" class="pp-load-pill is-safe" aria-live="polite">Strong Fit — Worth Downloading Free</span>
          <p id="pp-fit-summary" aria-live="polite">Full 169x140 planet sculpting (up to Layer 10 at Luca Arbor Lv. 23) and 10 free animal Neighbors are Petit Planet's strongest selling points.</p>
          <ul id="pp-fit-tips">
            <li>Short 20–40 minute sessions fit the 06:00 daily reset, overnight construction timers, and daily Star Anchor caps naturally.</li>
            <li>Windows PC (HoYoPlay/Epic/Google Play Games PC), iOS, and Android run natively with same-server cloud cross-save.</li>
          </ul>
        </div>
      </div>
    </section>

    {toc}
    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section id="scorecard">
      <h2>Petit Planet Version 1.0 Scorecard ({len(REVIEW_CATEGORIES)} Categories)</h2>
      <p class="pp-prose">Launch reception across critics and players splits along one clear fault line: the core cozy sandbox (visuals, music, 10 free animal Neighbors, terraforming) feels AAA-polished, while live-service limits (real-time waits, Star Anchors, strict chunk load caps) pull down marathon enjoyment:</p>
      <div class="table-wrap">
        <table class="pp-wide-table">
          <thead><tr><th>Category</th><th>Score</th><th>Version 1.0 Reality Check</th></tr></thead>
          <tbody>
            {score_rows}
          </tbody>
        </table>
      </div>
      {fig('/assets/petit-planet/frames/incline-terraces.webp', 'Petit Planet multi-tier landscaped mountain terraces connected by crafted inclines and glowing outdoor decor', 'Once Luca Arbor Lv. 23 unlocks Cliff and Water Mode, Petit Planet delivers some of the smoothest outdoor terraforming in the cozy genre.', eager=True)}
    </section>

    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>

    <section id="pros-cons">
      <h2>What Petit Planet Nails vs Top Player Complaints</h2>
      <div class="card-grid">
        <div class="info-card">
          <h3>4 Biggest Strengths</h3>
          <ul>
            <li><strong>Cosmetic-only monetization:</strong> All <a href="/petit-planet/neighbors/">10 movable Neighbors</a>, quests, cooking, and flower crossbreeding are free; <a href="/petit-planet/monetization/">Starsea Call</a> never gates gameplay power.</li>
            <li><strong>Zero-cost relocation &amp; Planetmaker:</strong> Moving houses and shops costs 0 Dough and completes instantly, paired with Decorating Skill Lv. 4–5 <a href="/petit-planet/build-ideas/#blueprints">Blueprints</a>.</li>
            <li><strong>Expressive Neighbors &amp; cozy polish:</strong> Distinct gift tastes, companion perks on <a href="/petit-planet/starsea-voyage/">Starsea Voyages</a>, and high-production visuals/music.</li>
            <li><strong>Seamless offline tours &amp; Bazaar:</strong> Share a <a href="/petit-planet/multiplayer/">Star Code</a> so friends tour your planet anytime, or play minigames at the Galactic Bazaar.</li>
          </ul>
        </div>
        <div class="info-card">
          <h3>4 Biggest Complaints</h3>
          <ul>
            <li><strong>Time-gated pacing &amp; Star Anchors:</strong> Overnight 06:00 waits for early upgrades, Lv. 23 terraforming unlocks, and daily <a href="/petit-planet/loomix-mart/">Star Anchor</a> caps slow binge sessions.</li>
            <li><strong>10,000 per-chunk Area Load wall:</strong> Heavy farms and dense tree clusters cap out single 16×16 chunks quickly unless split across chunk borders (<a href="/petit-planet/map/#planner-tool">Area Load Planner</a>).</li>
            <li><strong>Launch platform &amp; control gaps:</strong> No native controller support in Version 1.0, no <a href="/petit-planet/mac/">native macOS</a> or Steam build, and Switch 2 waits until 2027.</li>
            <li><strong>Strict server lock &amp; AI NPC debate:</strong> 4 regional servers cannot play together or transfer, and Cafe Untamed's AI barista drew polarized reactions at launch.</li>
          </ul>
        </div>
      </div>
    </section>

    <section id="nalo-ai">
      <h2>Cafe Untamed Barista Nalo (AI NPC) &amp; Opt-Out Toggle</h2>
      <p class="pp-prose">One major source of review-score divergence at launch is <strong>Nalo</strong>, the barista at <em>Cafe Untamed</em> inside the <a href="/petit-planet/galactic-bazaar/">Galactic Bazaar</a>. Unlike scripted Neighbors, Nalo runs an optional HoYoverse conversational AI model that lets you type natural-language chats and retains conversation context across daily resets.</p>
      <p class="pp-prose">While some players enjoy Nalo as a low-stakes companion, others dislike generative-AI features in cozy games. HoYoverse includes an <strong>in-game toggle</strong> so you can disable AI features and fall back to standard scripted interactions—meaning Nalo does not block core story progression, Neighbors, or planet building if you turn it off.</p>
      {fig('/assets/petit-planet/frames/bazaar-stage-night.webp', 'Petit Planet Galactic Bazaar social hub illuminated at night with players gathered near the main plaza', 'The Galactic Bazaar hosts public multiplayer minigames, shops, and Cafe Untamed—all optional alongside your private home planet.')}
    </section>

    <section id="who-should-play">
      <h2>Final Recommendation: Who Should Play vs Skip</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Player Type</th><th>Recommendation</th><th>Best Next Step</th></tr></thead>
          <tbody>
            <tr><td><strong>Animal Crossing / cozy sandbox fans (PC or mobile)</strong></td><td><span class="tag yes">Play Free Now</span></td><td>Download free from the <a href="https://planet.hoyoverse.com/en-us/home" rel="noopener noreferrer" target="_blank">official Petit Planet site</a> and grab all <a href="/petit-planet/codes/">{CODES_COUNT} active launch codes</a>.</td></tr>
            <tr><td><strong>Heartopia players wanting a second cozy loop</strong></td><td><span class="tag yes">Worth Trying</span></td><td>Check exact differences in our <a href="/petit-planet/vs-heartopia/">Petit Planet vs Heartopia comparison</a>.</td></tr>
            <tr><td><strong>Strict controller-only, Mac, or Switch players</strong></td><td><span class="tag tbd">Wait for Updates</span></td><td>Review <a href="/petit-planet/platforms/">Platforms &amp; Switch 2 (2027)</a> or <a href="/petit-planet/mac/">Mac workarounds</a> before installing.</td></tr>
            <tr><td><strong>Offline single-player / anti-time-gate purists</strong></td><td><span class="tag no">Likely Skip</span></td><td>Always-online saves, 06:00 daily timers, and Star Anchor caps remain core to Version 1.0's structure.</td></tr>
          </tbody>
        </table>
      </div>
    </section>
    """
    return body, faqs, [REVIEW_FIT_JS]


BUILDERS = {
    "": build_hub,
    "codes": build_codes,
    "updates": build_updates,
    "neighbors": build_neighbors,
    "tika": build_tika,
    "medowlyn": build_medowlyn,
    "heyu": build_heyu,
    "starsea-voyage": build_starsea_voyage,
    "monetization": build_monetization,
    "hexia-vs-taffeh": build_hexia_taffeh,
    "beginner-guide": build_beginner,
    "questline": build_questline,
    "loomix-mart": build_loomix_mart,
    "map": build_map,
    "build-ideas": build_build_ideas,
    "mods": build_mods,
    "review": build_review,
    "dough-farming": build_dough,
    "multiplayer": build_multiplayer,
    "platforms": build_platforms,
    "mac": build_mac,
    "flower-breeding": build_flower_breeding,
    "vs-heartopia": build_vs_heartopia,
    "incline": build_incline,
    "snowberry-islet": build_snowberry_islet,
    "galactic-bazaar": build_galactic_bazaar,
    "recipes": build_recipes,
    "materials": build_materials,
    "voice-actors": build_voice_actors,
    "ja": build_ja,
    "ja/codes": build_ja_codes,
    "zh-tw/flower-breeding": build_zhtw_flower_breeding,
    "about": build_about,
    "contact": build_contact,
}


def render_page(page: dict) -> str:
    slug = page["slug"]
    route = route_for(slug)
    url = f"{SITE}{route}"
    is_plain = bool(page.get("plain"))
    is_hub = slug == ""
    page_lang = page.get("lang", "en")

    title = fmt(page["title"])
    desc = fmt(page["description"])
    h1 = fmt(page["h1"])
    og_image = f"{SITE}{page['og_image']}"

    inner_html, faqs, extra_js = BUILDERS[slug]()
    crumb_html, crumb_ld = render_breadcrumb(page)

    json_lds = []
    if crumb_ld:
        json_lds.append(crumb_ld)

    faq_block = ""
    if faqs and not is_hub:
        faq_block, faq_ld = render_faq(faqs, url, lang=page_lang)
        json_lds.append(faq_ld)
    elif faqs and is_hub:
        _, faq_ld = render_faq(faqs, url, lang=page_lang)
        json_lds.append(faq_ld)

    ld_tags = "".join(
        f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c")}</script>'
        for obj in json_lds
    )

    hreflang_tags = ""
    if slug in ("", "ja"):
        hreflang_tags = (
            f'<link rel="alternate" hreflang="en" href="{SITE}/petit-planet/">'
            f'<link rel="alternate" hreflang="ja" href="{SITE}/petit-planet/ja/">'
            f'<link rel="alternate" hreflang="x-default" href="{SITE}/petit-planet/">'
        )
    elif slug in ("codes", "ja/codes"):
        hreflang_tags = (
            f'<link rel="alternate" hreflang="en" href="{SITE}/petit-planet/codes/">'
            f'<link rel="alternate" hreflang="ja" href="{SITE}/petit-planet/ja/codes/">'
            f'<link rel="alternate" hreflang="x-default" href="{SITE}/petit-planet/codes/">'
        )
    elif slug in ("flower-breeding", "zh-tw/flower-breeding"):
        hreflang_tags = (
            f'<link rel="alternate" hreflang="en" href="{SITE}/petit-planet/flower-breeding/">'
            f'<link rel="alternate" hreflang="zh-Hant" href="{SITE}/petit-planet/zh-tw/flower-breeding/">'
            f'<link rel="alternate" hreflang="x-default" href="{SITE}/petit-planet/flower-breeding/">'
        )

    css_links = f'<link rel="stylesheet" href="{THEME_CSS}">'
    if is_hub:
        css_links += f'<link rel="stylesheet" href="{HUB_CSS}">'

    head_scripts = UMAMI_GA_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    tail_scripts = "" if is_plain else AD_UNITS
    for js_path in extra_js:
        tail_scripts += f'\n<script defer src="{js_path}"></script>'

    body_cls = ' class="petit-planet-theme petit-planet-hub"' if is_hub else ' class="petit-planet-theme petit-planet-guide"'
    header_html = render_header(slug)
    footer_html = render_footer()

    if is_hub:
        main_content = f'<main id="main">{inner_html}</main>'
    else:
        related_html = "" if is_plain else render_related(page.get("related", []), lang=page_lang)
        ad_tail = "" if is_plain else '<div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>'
        meta_line = f'Heartopia.Life · Updated {esc(page["updated"])}' if is_plain else f'Heartopia.Life · Updated {esc(page["updated"])} · {esc(DATA["version"])}'
        main_content = (
            '<main id="main"><article class="pp-article">'
            f"{crumb_html}"
            f'<p class="pp-meta">{meta_line}</p>'
            f"<h1>{esc(h1)}</h1>"
            f"{inner_html}"
            f"{faq_block}"
            f"{related_html}"
            f"{ad_tail}"
            "</article></main>"
        )

    return (
        "<!doctype html>"
        f'<html lang="{esc(page_lang)}">'
        "<head>"
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(title)}</title>"
        f'<meta name="description" content="{esc(desc)}">'
        f'<link rel="canonical" href="{url}">'
        f"{hreflang_tags}"
        f'<meta property="og:title" content="{esc(title)}">'
        f'<meta property="og:description" content="{esc(desc)}">'
        f'<meta property="og:type" content="{"website" if is_hub else "article"}">'
        f'<meta property="og:url" content="{url}">'
        f'<meta property="og:image" content="{og_image}">'
        '<meta name="twitter:card" content="summary_large_image">'
        '<link rel="icon" href="/favicon.svg">'
        f"{css_links}"
        f"{ld_tags}"
        f"{head_scripts}"
        "</head>"
        f'<body{body_cls}{"" if is_plain else " data-format=\"" + esc(page["format"]) + "\""}>'
        '<a class="skip-link" href="#main">Skip to content</a>'
        f"{header_html}"
        f"{main_content}"
        f"{footer_html}"
        f"{tail_scripts}"
        "</body></html>\n"
    )


def update_root_card() -> None:
    from build_more_games import sync_all
    sync_all(ROOT)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Petit Planet pages on Heartopia.Life.")
    parser.add_argument("--as-of", dest="as_of", default=None, help="Override UTC+8 date/timestamp for deterministic code expiration filtering (e.g. 2026-12-18).")
    parser.add_argument("--as-of-updated", action="store_true", help="Filter codes against DATA['updated'] for deterministic cross-day CI drift checks.")
    args = parser.parse_args()
    as_of_arg = DATA["updated"] if args.as_of_updated else args.as_of
    refresh_code_metrics(parse_as_of(as_of_arg))
    for page in DATA["pages"]:
        slug = page["slug"]
        out_dir = ROOT / "petit-planet" / slug if slug else ROOT / "petit-planet"
        out_dir.mkdir(parents=True, exist_ok=True)
        html = "\n".join(line.rstrip() for line in render_page(page).splitlines()) + "\n"
        (out_dir / "index.html").write_text(html, encoding="utf-8", newline="\n")
    update_root_card()
    print(f"Built {len(DATA['pages'])} Petit Planet pages ({CODES_COUNT} codes, {NEIGHBORS_COUNT} Neighbors, as_of={AS_OF_UTC8.isoformat()}).")


if __name__ == "__main__":
    main()
