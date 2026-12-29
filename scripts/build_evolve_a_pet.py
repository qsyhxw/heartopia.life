"""Build the Evolve A Pet GAME_HUB section on Heartopia.Life (stdlib-only)."""
from __future__ import annotations

import copy
import hashlib
import html as html_lib
import json
import re
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://heartopia.life"
PAGES_PATH = ROOT / "data/evolve-a-pet-pages.json"
CODES_PATH = ROOT / "data/evolve-a-pet-codes.json"

PAGES_DATA = json.loads(PAGES_PATH.read_text(encoding="utf-8"))
CODES_DATA = json.loads(CODES_PATH.read_text(encoding="utf-8"))

# Extract reviewed regular-page integration blocks from Loftia reference (LF normalized)
REF_HTML = (ROOT / "loftia/fishing/index.html").read_text(encoding="utf-8").replace("\r\n", "\n")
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

TRUST_HEAD_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG])
REGULAR_HEAD_SCRIPTS = "\n".join([UMAMI_SCRIPT, GA_LOADER, GA_CONFIG, NITRO_QUEUE, NITRO_LOADER])


def esc(val: object) -> str:
    return html_lib.escape(str(val), quote=True)


def json_ld_dump(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def asset_ver(rel_path: str) -> str:
    path = ROOT / rel_path.lstrip("/")
    if not path.is_file():
        raise FileNotFoundError(f"Missing static asset: {rel_path}")
    raw = path.read_bytes()
    if path.suffix.lower() in {".css", ".js", ".json", ".svg"}:
        raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:8]


def image_dims(rel_path: str) -> tuple[int, int]:
    path = ROOT / rel_path.lstrip("/")
    if not path.is_file():
        raise FileNotFoundError(f"Missing image asset: {rel_path}")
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
    raise ValueError(f"Unsupported image format: {rel_path}")


def img_tag(src: str, alt: str, *, loading: str = "lazy", cls: str = "") -> str:
    w, h = image_dims(src)
    cls_attr = f' class="{esc(cls)}"' if cls else ""
    return f'<img{cls_attr} src="{esc(src)}" width="{w}" height="{h}" alt="{esc(alt)}" loading="{esc(loading)}">'


def parse_iso_utc(raw: str) -> datetime:
    s = raw.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        y, m, d = (int(x) for x in s.split("-"))
        return datetime(y, m, d, 0, 0, 0, tzinfo=timezone.utc)
    norm = s.replace(" ", "T")
    if norm.endswith(("Z", "z")):
        norm = norm[:-1] + "+00:00"
    dt = datetime.fromisoformat(norm)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def resolve_codes_state(codes_data: dict, as_of: datetime) -> dict:
    live = bool(codes_data.get("live"))
    redeem_ui_present = bool(codes_data.get("redeem_ui_present", live))
    active = []
    expired = list(codes_data.get("expired") or [])
    needs_review = 0

    if live:
        for entry in codes_data.get("codes") or []:
            added_dt = parse_iso_utc(entry["added"])
            if as_of < added_dt:
                continue
            exp_raw = entry.get("expires_at")
            if exp_raw and as_of >= parse_iso_utc(exp_raw):
                expired.append({
                    "code": entry["code"],
                    "reward": entry["reward"],
                    "note": f"Expired {exp_raw[:10]}",
                })
                continue
            rev_raw = entry.get("review_by")
            stale = bool(rev_raw and as_of >= parse_iso_utc(rev_raw))
            if stale:
                needs_review += 1
            active.append({**entry, "stale": stale})

    updated_long = codes_data["updated_long"]
    updated_date = codes_data["updated_date"]
    active_count = len(active)

    if not live:
        badge = "Codes (0 Active)"
        card_desc = (
            f"As of {updated_long}, no active Evolve A Pet promo codes appear in official "
            "listings, and reviewed Dec 11-19 gameplay captures show no Codes button. Check free boosts."
        )
        home_faq_a = (
            f"No. Official Roblox listings and the Progression Addicts group checked on {updated_long} "
            "list no promo codes, and reviewed Dec 11-19 gameplay captures show Shop, Index, your pet panel, and Slow Mode without a Codes icon."
        )
        meta_desc = (
            f"Evolve A Pet codes status ({updated_long}): 0 active codes in official listings, "
            "reviewed HUD captures, lookalike warnings, and 4 free progression boosts."
        )
        lead = (
            f"No active promo codes are listed in official Roblox sources as of {updated_long}, and "
            "reviewed Dec 11-19 gameplay captures show no Codes icon on screen. Skip fake lookalike lists and use the free boosts below."
        )
        status_banner = f"0 active codes · no codes listed · as of {updated_date}"
    elif active_count > 0:
        first_code = active[0]["code"]
        badge = f"Codes ({active_count} Active)"
        if redeem_ui_present:
            card_desc = (
                f"{active_count} active Evolve A Pet code(s) including {first_code} as of {updated_long}. "
                "Copy active codes, follow in-game redeem steps, and check expired rewards."
            )
            home_faq_a = (
                f"Yes. {active_count} active Evolve A Pet code(s) are listed as of {updated_long}, "
                f"starting with {first_code}. Open the in-game Codes menu to claim them before expiry."
            )
            meta_desc = (
                f"{active_count} active Evolve A Pet codes ({updated_long}) including {first_code}, "
                "plus copy buttons, in-game redeem steps, and expired code history."
            )
            lead = (
                f"{active_count} active code(s) listed by the developer as of {updated_long}. "
                "Use the copy buttons below and redeem them in the in-game Codes menu."
            )
        else:
            card_desc = (
                f"{active_count} developer-listed code(s) including {first_code} as of {updated_long}. "
                "Watch for the in-game Codes box rollout before entering them."
            )
            home_faq_a = (
                f"Yes. {active_count} code(s) including {first_code} were announced as of {updated_long}. "
                "Watch for the in-game Codes box rollout in your server to claim them."
            )
            meta_desc = (
                f"{active_count} announced Evolve A Pet codes ({updated_long}) including {first_code}, "
                "plus copy buttons and server rollout notes."
            )
            lead = (
                f"{active_count} code(s) announced by the developer as of {updated_long}; "
                "watch for the in-game Codes menu rollout on fresh servers before redeeming."
            )
        status_banner = f"{active_count} active code(s) · updated {updated_date}"
    else:
        badge = "Codes (0 Active)"
        has_expired = len(expired) > 0
        if has_expired and redeem_ui_present:
            card_desc = (
                f"No active promo codes right now as of {updated_long}; all previous Evolve A Pet codes "
                "have expired. Check the expired log and free progression boosts."
            )
            home_faq_a = (
                f"No active promo codes right now as of {updated_long}. Previously released codes have "
                "expired; check the expired log and use free boosts until Progression Addicts drops new ones."
            )
            meta_desc = (
                f"Evolve A Pet codes ({updated_long}): no active promo codes right now, full expired "
                "code archive, and free progression tips."
            )
            lead = (
                f"No active promo codes right now as of {updated_long}. All previously listed codes have "
                "moved to the expired table below while we wait for the next Progression Addicts drop."
            )
        elif has_expired and not redeem_ui_present:
            card_desc = (
                f"No active promo codes right now as of {updated_long}. Past announced codes are archived "
                "below; watch for the in-game Codes menu rollout alongside new drops."
            )
            home_faq_a = (
                f"No active promo codes right now as of {updated_long}. Past codes have expired, and "
                "the redemption box is not currently active in live servers."
            )
            meta_desc = (
                f"Evolve A Pet codes ({updated_long}): no active promo codes right now, archived past "
                "codes, and free cash/XP tips."
            )
            lead = (
                f"No active promo codes right now as of {updated_long}. Previously listed codes are "
                "archived below; watch for the in-game Codes menu rollout on future updates."
            )
        else:
            card_desc = (
                f"No active promo codes right now as of {updated_long}. Check back when scheduled drops "
                "go live, and use the 4 free boosts below."
            )
            home_faq_a = (
                f"No active promo codes right now as of {updated_long}. No scheduled codes are live yet "
                "and no expired codes are archived; use the free boosts below while waiting."
            )
            meta_desc = (
                f"Evolve A Pet codes ({updated_long}): no active promo codes right now, live status "
                "tracker, lookalike warnings, and free progression tips."
            )
            lead = (
                f"No active promo codes right now as of {updated_long}. Check back once scheduled drops "
                "activate, and use the free progression boosts below in the meantime."
            )
        status_banner = (
            f"0 active codes · {len(expired)} expired · updated {updated_date}"
            if has_expired
            else f"0 active codes · updated {updated_date}"
        )

    return {
        "live": live,
        "redeem_ui_present": redeem_ui_present,
        "active": active,
        "expired": expired,
        "active_count": active_count,
        "needs_review": needs_review,
        "badge": badge,
        "card_desc": card_desc,
        "home_faq_a": home_faq_a,
        "meta_desc": meta_desc,
        "lead": lead,
        "status_banner": status_banner,
        "updated_date": updated_date,
        "updated_long": updated_long,
    }


def compute_planner(
    per_pet: int,
    slots: int,
    x2_cash: bool,
    goal_cash: int,
    fruit_xp: int,
    evo_xp: int,
    x10_xp: bool,
) -> dict:
    per_pet = max(1, min(10_000_000, int(per_pet)))
    slots = max(1, min(20, int(slots)))
    cash_mult = 2 if x2_cash else 1
    goal_cash = max(100, min(1_000_000_000, int(goal_cash)))
    fruit_xp = max(10, min(500_000, int(fruit_xp)))
    evo_xp = max(100, min(50_000_000, int(evo_xp)))
    passive_xp_mult = 10 if x10_xp else 1

    cash_per_sec = per_pet * slots * cash_mult
    cash_per_min = cash_per_sec * 60
    sec_to_goal = (goal_cash + cash_per_sec - 1) // cash_per_sec
    fruits_one = (evo_xp + fruit_xp - 1) // fruit_xp
    fruits_three = fruits_one * 3
    return {
        "cash_per_sec": cash_per_sec,
        "cash_per_min": cash_per_min,
        "sec_to_goal": sec_to_goal,
        "fruits_one": fruits_one,
        "fruits_three": fruits_three,
        "passive_xp_mult": passive_xp_mult,
    }


def ad_slot(slot_id: str) -> str:
    return f'<div class="eap-ad-slot" id="{slot_id}" aria-label="Advertisement"></div>'


def render_faq_section(items: list[dict]) -> str:
    parts = [
        '<section class="eap-section" id="faq">',
        "<h2>Frequently Asked Questions</h2>",
        '<div class="eap-faq-list">',
    ]
    for item in items:
        parts.append(
            f'<details class="eap-faq-item"><summary>{esc(item["q"])}</summary>'
            f'<p>{esc(item["a"])}</p></details>'
        )
    parts.append("</div>")
    parts.append("</section>")
    return "\n".join(parts)


def render_related_section(slugs: list[str], codes_state: dict) -> str:
    by_slug = {p["slug"]: p for p in PAGES_DATA["pages"]}
    cards = []
    for s in slugs:
        p = by_slug.get(s)
        if not p:
            continue
        desc = codes_state["meta_desc"] if s == "codes" else p["description"]
        cards.append(
            f'<a class="eap-related-card" href="{esc(p["url"])}">'
            f'<strong>{esc(p["h1"])}</strong>'
            f'<span>{esc(desc)}</span></a>'
        )
    return (
        '<section class="eap-section" id="related-guides">\n'
        "<h2>Related Evolve A Pet Guides</h2>\n"
        f'<div class="eap-related-grid">{"".join(cards)}</div>\n'
        "</section>"
    )


def render_header(current_slug: str) -> str:
    nav_links = []
    for item in PAGES_DATA["nav"]:
        cur = ' aria-current="page"' if item["slug"] == current_slug else ""
        nav_links.append(f'<a href="{esc(item["href"])}"{cur}>{esc(item["label"])}</a>')
    brand_img = img_tag("/assets/evolve-a-pet/icons/brand-evo-pulse.webp", "", loading="eager")
    return f"""<header class="eap-header">
  <div class="eap-header-inner">
    <a class="eap-brand" href="{esc(PAGES_DATA["hub_url"])}">
      {brand_img}
      <span class="eap-brand-text">
        <span class="eap-brand-name">{esc(PAGES_DATA["brand_title"])}</span>
        <span class="eap-brand-sub">{esc(PAGES_DATA["subtitle"])}</span>
      </span>
    </a>
    <button class="eap-menu-btn" type="button" data-eap-menu-btn aria-expanded="false" aria-controls="eap-primary-nav">Menu</button>
    <nav class="eap-nav" id="eap-primary-nav" data-eap-nav aria-label="Evolve A Pet navigation">
      {"".join(nav_links)}
    </nav>
  </div>
</header>"""


def render_footer() -> str:
    updates_li = []
    for u in PAGES_DATA["latest_updates"][:3]:
        updates_li.append(f'<li><a href="{esc(u["href"])}">{esc(u["title"])}</a></li>')
    return f"""<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-grid">
      <div class="footer-brand">
        <strong>{esc(PAGES_DATA["brand_title"])} Guide &amp; Wiki</strong>
        <p>Independent player guides, verified Fuse Machine mechanics, zone Speed tables, and calculator tools for Evolve A Pet on Roblox.</p>
        <p>Unofficial fan section hosted on Heartopia.Life. Not affiliated with or endorsed by Progression Addicts or Roblox Corporation.</p>
      </div>
      <div class="footer-col">
        <h2>Core Guides</h2>
        <ul>
          <li><a href="/evolve-a-pet/">Evolve A Pet Hub</a></li>
          <li><a href="/evolve-a-pet/how-to-fuse-and-evolve/">How to Fuse &amp; Evo 7</a></li>
          <li><a href="/evolve-a-pet/codes/">Codes &amp; Free Boosts</a></li>
          <li><a href="/evolve-a-pet/beginner-guide/">Beginner &amp; Treadmill Guide</a></li>
          <li><a href="/evolve-a-pet/zones-pets-calculator/">Zones, Pets &amp; Calculator</a></li>
        </ul>
      </div>
      <div class="footer-col">
        <h2>Database Filters</h2>
        <ul>
          <li><a href="/evolve-a-pet/zones-pets-calculator/?category=Zone#catalog-table">All 8 Zones &amp; Speed</a></li>
          <li><a href="/evolve-a-pet/zones-pets-calculator/?category=Pet#catalog-table">Pet Rarities &amp; Income</a></li>
          <li><a href="/evolve-a-pet/zones-pets-calculator/?category=Mutation#catalog-table">Fruit Mutations &amp; Weather</a></li>
          <li><a href="/evolve-a-pet/zones-pets-calculator/?category=GamePass#catalog-table">Official Game Passes</a></li>
          <li><a href="/evolve-a-pet/zones-pets-calculator/#income-calculator">Income &amp; Upgrade Planner</a></li>
        </ul>
      </div>
      <div class="footer-col">
        <h2>Latest Updates &amp; Official</h2>
        <ul>
          {"".join(updates_li)}
          <li><a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play Evolve A Pet on Roblox</a></li>
          <li><a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Progression Addicts Group</a></li>
        </ul>
        <p class="footer-version">Build snapshot: {esc(PAGES_DATA["patch_label"])} · Updated {esc(PAGES_DATA["updated"])}</p>
      </div>
    </div>
    <div class="footer-info">
      <div class="footer-info-links">
        <a href="/evolve-a-pet/about/">About</a>
        <a href="/evolve-a-pet/contact/">Contact</a>
        <a href="/privacy/#evolve-a-pet">Privacy Policy</a>
        <a href="/#more-games">More games</a>
      </div>
      <span>Heartopia.Life · Unofficial Roblox Guide Section</span>
    </div>
  </div>
</footer>"""


def render_shell(
    page: dict,
    main_html: str,
    faq_items: list[dict] | None = None,
    extra_ld: list[dict] | None = None,
) -> str:
    slug = page["slug"]
    is_hub = slug == ""
    is_plain = bool(page.get("plain"))
    theme_v = asset_ver("/assets/evolve-a-pet/theme.css")
    app_v = asset_ver("/assets/evolve-a-pet/app.js")
    hub_link = ""
    if is_hub:
        hub_v = asset_ver("/assets/evolve-a-pet/hub.css")
        hub_link = f'\n  <link rel="stylesheet" href="/assets/evolve-a-pet/hub.css?v={hub_v}">'

    canonical = SITE + page["url"]
    og_img = SITE + page["og_image"]

    ld_blocks: list[dict] = []
    if not is_hub and not is_plain:
        ld_blocks.append({
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Evolve A Pet", "item": SITE + "/evolve-a-pet/"},
                {"@type": "ListItem", "position": 2, "name": page["h1"], "item": canonical},
            ],
        })
    if faq_items:
        ld_blocks.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": item["q"],
                    "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
                }
                for item in faq_items
            ],
        })
    if extra_ld:
        ld_blocks.extend(extra_ld)

    ld_html = "\n".join(
        f'  <script type="application/ld+json">{json_ld_dump(obj)}</script>'
        for obj in ld_blocks
    )

    body_cls = "eap-theme eap-hub" if is_hub else "eap-theme eap-guide"
    head_scripts = TRUST_HEAD_SCRIPTS if is_plain else REGULAR_HEAD_SCRIPTS
    tail_ad_script = "" if is_plain else f"\n{AD_UNITS}"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(page["title"])}</title>
  <meta name="description" content="{esc(page["description"])}">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(page["title"])}">
  <meta property="og:description" content="{esc(page["description"])}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(og_img)}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" type="image/x-icon" href="/favicon.ico">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <link rel="stylesheet" href="/assets/evolve-a-pet/theme.css?v={theme_v}">{hub_link}
{ld_html}
{head_scripts}
</head>
<body class="{body_cls}" data-format="{esc(page["format"])}">
  <a class="eap-skip" href="#main-content">Skip to main content</a>
  {render_header(slug)}
  {main_html}
  {render_footer()}
  <script defer src="/assets/evolve-a-pet/app.js?v={app_v}"></script>{tail_ad_script}
</body>
</html>
""".replace("\r\n", "\n")


def render_hub_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    snap = PAGES_DATA["stats_snapshot"]
    zone_count = len(PAGES_DATA["zones"])
    pet_count = sum(1 for x in PAGES_DATA["catalog_entries"] if x["category"] == "Pet")
    pass_count = len(PAGES_DATA["game_passes"])
    total_robux = sum(p["price"] for p in PAGES_DATA["game_passes"])

    def expand_card_desc(raw: str) -> str:
        return (
            raw.replace("{codes_card_desc}", codes_state["card_desc"])
            .replace("{zone_count}", str(zone_count))
            .replace("{pet_count}", str(pet_count))
            .replace("{pass_count}", str(pass_count))
            .replace("{total_robux}", str(total_robux))
        )

    def expand_card_title(raw: str) -> str:
        return (
            raw.replace("{zone_count}", str(zone_count))
            .replace("{pet_count}", str(pet_count))
            .replace("{pass_count}", str(pass_count))
            .replace("{total_robux}", str(total_robux))
        )

    featured_cards = []
    sub_cards = []
    for c in PAGES_DATA["hub_cards"]:
        badge_txt = codes_state["badge"] if c["id"] == "card-codes" else c["badge"]
        title_txt = expand_card_title(c["title"])
        desc_txt = expand_card_desc(c["desc"])
        icon_html = img_tag(c["icon"], "", loading="eager" if c.get("featured") else "lazy")
        cls = "eap-entry-card eap-entry-card--featured" if c.get("featured") else "eap-entry-card"
        card_html = (
            f'<a class="{cls}" href="{esc(c["href"])}">'
            f'<div class="eap-entry-top">{icon_html}'
            f'<div><span class="eap-entry-badge">{esc(badge_txt)}</span>'
            f'<strong class="eap-entry-title">{esc(title_txt)}</strong></div></div>'
            f'<p class="eap-entry-desc">{esc(desc_txt)}</p></a>'
        )
        if c.get("featured"):
            featured_cards.append(card_html)
        else:
            sub_cards.append(card_html)

    updates_html = []
    codes_update_summary = (
        f"{codes_state['active_count']} active code(s) listed as of {codes_state['updated_long']} with copy buttons and redeem notes."
        if codes_state["active_count"] > 0
        else (
            f"Checked Dec 29 official listings (0 active codes) and Dec 11-19 gameplay captures (no Codes button shown), separated lookalike lists, and mapped 4 free boosts."
            if not codes_state["live"]
            else (
                f"No active promo codes right now as of {codes_state['updated_long']}; archived expired codes and mapped 4 free progression boosts."
                if len(codes_state["expired"]) > 0
                else f"No scheduled promo codes active yet as of {codes_state['updated_long']}; separated lookalike lists and mapped 4 free boosts."
            )
        )
    )
    for u in PAGES_DATA["latest_updates"]:
        summary_txt = u["summary"].replace("{codes_update_summary}", codes_update_summary)
        updates_html.append(
            f'<article class="eap-update-item">'
            f'<span class="eap-update-date">{esc(u["date"])}</span>'
            f'<a href="{esc(u["href"])}">{esc(u["title"])}</a>'
            f'<p>{esc(summary_txt)}</p></article>'
        )

    faq_items = [
        {
            "q": item["q"],
            "a": item["a"].replace("{codes_home_faq_a}", codes_state["home_faq_a"]),
        }
        for item in PAGES_DATA["home_faq"]
    ]

    hero_img = img_tag(
        "/assets/evolve-a-pet/promo/hero-dragon-evolution.webp",
        "Official Evolve A Pet promo artwork showing a $3/s baby dragon evolving into a giant $999,999/s fire dragon",
        loading="eager",
    )

    codes_preview_body = (
        f'{esc(codes_state["status_banner"])}. '
        + (
            f'Top code: <strong>{esc(codes_state["active"][0]["code"])}</strong> ({esc(codes_state["active"][0]["reward"])}).'
            if codes_state["active_count"] > 0
            else (
                "No promo codes appear in official listings yet; check lookalike game warnings and free boosts."
                if not codes_state["live"]
                else (
                    "All prior codes have expired; check the archive and free progression boosts."
                    if len(codes_state["expired"]) > 0
                    else "No scheduled promo codes are live yet; check back soon and use the free boosts."
                )
            )
        )
    )

    main_html = f"""<main id="main-content" class="eap-hub-main">
  <div class="eap-hero-band">
    <div class="eap-hero-inner">
      <div class="eap-hero-copy">
        <span class="eap-hero-kicker">Unofficial Roblox Guide · Progression Addicts</span>
        <h1>{esc(page["h1"])}</h1>
        <p class="eap-hero-status">
          <span>{esc(PAGES_DATA["platform"])}</span>
          <span>{esc(PAGES_DATA["price"])}</span>
          <span>{esc(PAGES_DATA["patch_label"])}</span>
          <span>Updated {esc(PAGES_DATA["updated"])}</span>
        </p>
        <p class="eap-hero-lead">Steal fruit from sleeping zone guards, evolve pets through six stages, and combine three identical Evolution 6 pets in the purple Fuse Machine to unlock Evolution 7.</p>
        <div class="eap-hero-actions">
          <a class="eap-hero-btn-primary" href="/evolve-a-pet/how-to-fuse-and-evolve/">Fuse &amp; Evo 7 Guide</a>
          <a class="eap-hero-btn-secondary" href="/evolve-a-pet/zones-pets-calculator/">Zones, Pets &amp; Calc</a>
        </div>
        <div class="eap-formula-strip" aria-label="Core Fuse Machine formula">
          <div class="eap-formula-step"><strong>1. Feed Evo 1-6</strong><span>Steal picnic fruit &amp; tap Evolve</span></div>
          <div class="eap-formula-step"><strong>2. Stack 3 Identical</strong><span>Raise 3 same Evo 6 pets</span></div>
          <div class="eap-formula-step"><strong>3. Fuse Machine</strong><span>3 hex slots -&gt; Evo 7 pet</span></div>
        </div>
      </div>
      <div class="eap-hero-visual">
        <div class="eap-hero-art">{hero_img}</div>
        <div class="eap-hero-metrics">
          <div class="eap-metric-chip"><strong>{esc(snap["visits"])}</strong><span>Roblox Visits</span></div>
          <div class="eap-metric-chip"><strong>{esc(snap["approval_pct"])}</strong><span>Like Ratio</span></div>
          <div class="eap-metric-chip"><strong>{pass_count} Passes</strong><span>{total_robux} R$ Total</span></div>
        </div>
      </div>
    </div>
  </div>

  <div class="eap-hub-wrap">
    <nav class="eap-quick-jump" aria-label="Quick section jumps">
      <a href="/evolve-a-pet/how-to-fuse-and-evolve/">Fuse Machine</a>
      <a href="/evolve-a-pet/codes/">{esc(codes_state["badge"])}</a>
      <a href="/evolve-a-pet/beginner-guide/">Beginner Route</a>
      <a href="/evolve-a-pet/zones-pets-calculator/?category=Zone#catalog-table">8 Zones Speed</a>
      <a href="/evolve-a-pet/zones-pets-calculator/?category=GamePass#catalog-table">Game Passes</a>
      <a href="/evolve-a-pet/zones-pets-calculator/#income-calculator">Income Calc</a>
    </nav>

    <section class="eap-section" id="guides-hub" data-hub-entries>
      <h2>Start Here: Evolve A Pet Core Guides &amp; Tools</h2>
      <div class="eap-hub-entries">{"".join(featured_cards)}</div>
      <div class="eap-hub-entries-sub">{"".join(sub_cards)}</div>
    </section>

    {ad_slot("heartopia_in_content")}

    <section class="eap-section" id="live-data-preview">
      <h2>Live Data Snapshot ({esc(PAGES_DATA["updated_long"])})</h2>
      <div class="eap-preview-grid">
        <div class="eap-preview-card">
          <h3>Fuse Machine Requirement</h3>
          <p><strong>Place 3 Same Evolution 6 Pets</strong> into the purple hexagon machine to forge an Evolution 7 pet. Mixed species do not count.</p>
          <a class="eap-preview-link" href="/evolve-a-pet/how-to-fuse-and-evolve/">Open Fuse Machine guide -&gt;</a>
        </div>
        <div class="eap-preview-card">
          <h3>{esc(codes_state["badge"])}</h3>
          <p>{codes_preview_body}</p>
          <a class="eap-preview-link" href="/evolve-a-pet/codes/">Check codes &amp; free boosts -&gt;</a>
        </div>
        <div class="eap-preview-card">
          <h3>Official Store Passes ({pass_count})</h3>
          <p><strong>x2 Cash</strong> (249 R$, buy first for treadmills and +1 Equip) and <strong>x10 XP/s</strong> (349 R$, best for raising triple Evo 6 pets).</p>
          <a class="eap-preview-link" href="/evolve-a-pet/zones-pets-calculator/?category=GamePass#catalog-table">Filter all {pass_count} Game Passes -&gt;</a>
        </div>
      </div>
    </section>

    {ad_slot("heartopia_in_content_2")}

    <section class="eap-section" id="latest-updates">
      <h2>Latest Guide Updates</h2>
      <div class="eap-updates-list">{"".join(updates_html)}</div>
    </section>

    <section class="eap-section" id="about-game">
      <h2>What Is Evolve A Pet on Roblox?</h2>
      <p><strong>Evolve A Pet</strong> is a 6-player Roblox pet-evolution tycoon by <strong>Progression Addicts</strong> (released October 21, 2026; updated December 21, 2026). You spawn baby animals on your plot, steal fruit from giant sleeping guards or rival bases, feed fruit to trigger multi-stage evolutions, train Speed on treadmills, and fuse three identical Evolution 6 pets into massive Evolution 7 earners.</p>
      <p><a class="eap-btn" href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Play Evolve A Pet on Roblox</a></p>
    </section>

    {ad_slot("heartopia_in_content_3")}

    {render_faq_section(faq_items)}
  </div>
</main>"""
    return main_html, faq_items


def render_codes_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    if codes_state["active_count"] > 0:
        rows = []
        for c in codes_state["active"]:
            rows.append(
                f'<tr><td><code>{esc(c["code"])}</code></td>'
                f'<td>{esc(c["reward"])}</td>'
                f'<td>{esc(c["added"][:10])}</td>'
                f'<td><button type="button" class="eap-copy-btn" data-copy-code="{esc(c["code"])}">Copy</button></td></tr>'
            )
        active_tbody = "".join(rows)
    elif not codes_state["live"]:
        active_tbody = (
            '<tr><td><code>No active codes yet</code></td>'
            f'<td>No promo codes appear in official Roblox listings or the Progression Addicts group as of {esc(codes_state["updated_long"])}.</td>'
            f'<td>{esc(codes_state["updated_date"])}</td>'
            '<td><span class="eap-pill">Waiting</span></td></tr>'
        )
    elif len(codes_state["expired"]) > 0:
        active_tbody = (
            '<tr><td><code>No active codes right now</code></td>'
            '<td>All previously released Evolve A Pet codes have expired.</td>'
            f'<td>{esc(codes_state["updated_date"])}</td>'
            '<td><span class="eap-pill">Expired</span></td></tr>'
        )
    else:
        active_tbody = (
            '<tr><td><code>No active codes right now</code></td>'
            '<td>No scheduled promo codes are active at this timestamp yet.</td>'
            f'<td>{esc(codes_state["updated_date"])}</td>'
            '<td><span class="eap-pill">Pending</span></td></tr>'
        )

    if codes_state["expired"]:
        exp_rows = "".join(
            f'<tr><td><code>{esc(e["code"])}</code></td><td>{esc(e["reward"])}</td><td>{esc(e.get("note", "Expired"))}</td></tr>'
            for e in codes_state["expired"]
        )
    elif not codes_state["live"]:
        exp_rows = (
            '<tr><td><code>None recorded</code></td>'
            '<td>No expired codes yet because no official promo code drop has been listed.</td>'
            f'<td>As of {esc(codes_state["updated_date"])}</td></tr>'
        )
    else:
        exp_rows = (
            '<tr><td><code>None recorded</code></td>'
            '<td>No expired codes recorded yet.</td>'
            f'<td>As of {esc(codes_state["updated_date"])}</td></tr>'
        )

    lookalike_rows = "".join(
        f'<tr><td><strong>{esc(x["title"])}</strong></td><td>{esc(x["platform"])}</td><td>{esc(x["why_confused"])}</td><td><span class="eap-pill eap-pill--orange">{esc(x["works_in_eap"])}</span></td></tr>'
        for x in CODES_DATA["lookalike_warnings"]
    )

    free_rows = "".join(
        f'<tr><td><strong>{esc(x["source"])}</strong></td><td>{esc(x["reward"])}</td><td>{esc(x["how"])}</td></tr>'
        for x in CODES_DATA["free_alternatives"]
    )

    if not codes_state["live"]:
        redeem_steps = [
            "Open Evolve A Pet on Roblox and check the left HUD column (currently only Shop and Index) and the right HUD column (pet slots and Slow Mode).",
            "Do not enter codes copied from Evolve It!, Pet Evolution Simulator, or Animal Evolution Simulator — those belong to completely different Roblox games.",
            "Skip third-party script or keyless exploit videos; Progression Addicts does not distribute rewards through Pastebin scripts.",
            "Bookmark this page or watch the official Progression Addicts Roblox group for the first milestone update that adds a Codes button.",
        ]
        faq_items = [
            {
                "q": "Where is the Codes button in Evolve A Pet?",
                "a": "Reviewed Dec 11-19 gameplay captures show no Codes button on screen — only Shop and Index on the left, Speed and Cash at the bottom left, the active pet panel and Slow Mode on the right, and the moon timer at the bottom right. Official Roblox listings checked on December 29, 2026 also list no codes.",
            },
            {
                "q": "Why do some websites list Evolve A Pet codes that fail?",
                "a": "Those lists mix in codes from similarly named Roblox experiences such as Evolve It!, Pet Evolution Simulator, or Animal Evolution Simulator, which are separate games with different developers.",
            },
            {
                "q": "Where will official Evolve A Pet codes be posted first?",
                "a": "New codes typically launch in the official Roblox experience description or the Progression Addicts group announcement when the developer adds a redemption menu.",
            },
        ]
    elif codes_state["active_count"] > 0 and codes_state["redeem_ui_present"]:
        redeem_steps = [
            "Launch Evolve A Pet on Roblox and load onto your plot.",
            "Open the in-game Codes menu from the main HUD.",
            "Click Copy in the active codes table above and paste the exact code into the input field.",
            "Press Redeem to claim your reward immediately; re-check capitalization if a code rejects.",
        ]
        faq_items = [
            {
                "q": "How do I redeem Evolve A Pet codes?",
                "a": "Open the in-game Codes menu inside Evolve A Pet, paste an active code from the table above, and confirm to receive the reward immediately.",
            },
            {
                "q": "Why is an active Evolve A Pet code not working?",
                "a": "Codes are case-sensitive and often require a fresh Roblox server right after an update. Rejoin a newer server and paste the code without trailing spaces.",
            },
            {
                "q": "How can I earn fast cash and XP without codes?",
                "a": "Focus on Grass strawberries (+508 XP observed), upgrade your treadmill to reach Desert (1K Speed) and Jungle (10K Speed), and grab floating speed rings during moon cycles.",
            },
        ]
    elif codes_state["active_count"] > 0 and not codes_state["redeem_ui_present"]:
        redeem_steps = [
            "Copy the announced code from the table above and keep it handy.",
            "Watch for the in-game Codes menu rollout on updated Evolve A Pet servers.",
            "Rejoin a freshly updated server once Progression Addicts enables the redemption box.",
            "Verify exact uppercase and lowercase letters when entering the code.",
        ]
        faq_items = [
            {
                "q": "Why can I not find the redemption box for announced codes yet?",
                "a": "The developer has announced codes, so watch for the in-game Codes menu rollout on newly updated servers before trying to enter them.",
            },
            {
                "q": "Do codes from Evolve It! or Pet Evolution Simulator work here?",
                "a": "No. Only codes issued by Progression Addicts for Evolve A Pet apply to this experience.",
            },
            {
                "q": "What are the best free boosts while waiting for a fresh server?",
                "a": "Collect floating speed rings, farm fruit during Frost or Blood Moon cycles, and upgrade your treadmill and Luck board with passive pet cash.",
            },
        ]
    else:
        redeem_steps = (
            [
                "Launch Evolve A Pet on Roblox and open the in-game Codes menu once new codes drop.",
                "Paste any new code from our active table without leading or trailing spaces.",
                "If a code appears in the Expired table below, it can no longer be claimed.",
                "Check the Progression Addicts group page after milestone updates for fresh drops.",
            ]
            if codes_state["redeem_ui_present"]
            else [
                "Check the expired archive below before testing older codes shared in videos.",
                "Watch for the in-game Codes menu rollout alongside future Progression Addicts milestone drops.",
                "Skip lookalike lists from Evolve It! or Pet Evolution Simulator.",
                "Use floating speed rings, moon weather events, and treadmill upgrades for reliable free progress.",
            ]
        )
        faq_items = [
            {
                "q": "Are any Evolve A Pet codes active right now?",
                "a": (
                    f"No active promo codes right now as of {codes_state['updated_long']}. All earlier codes have expired and are archived in the table above."
                    if len(codes_state["expired"]) > 0
                    else f"No active promo codes right now as of {codes_state['updated_long']}. Check back once scheduled drops go live."
                ),
            },
            {
                "q": "Do codes from similarly named Roblox pet games work in Evolve A Pet?",
                "a": "No. Evolve It!, Pet Evolution Simulator, and Animal Evolution Simulator are separate games by different developers.",
            },
            {
                "q": "Where will the next batch of Evolve A Pet codes appear?",
                "a": "Watch the official Roblox experience description and the Progression Addicts group page when a major milestone update goes live.",
            },
        ]

    if codes_state["redeem_ui_present"]:
        hud_alt = "Live Evolve A Pet gameplay screen showing the main left Shop and Index column, right Slow Mode toggle, and GRASS Recommended Speed Any sign"
        hud_cap = "Main gameplay HUD reference: check the left and right HUD edges alongside Shop and Index when opening the in-game Codes menu."
    else:
        hud_alt = "Reviewed Evolve A Pet gameplay screen showing Shop and Index on the left, Slow Mode on the right, GRASS Recommended Speed Any sign ahead, and no Codes button"
        hud_cap = "Reviewed gameplay HUD capture (Dec 2026): Shop and Index sit on the left, Slow Mode on the right, and no Codes icon appears on screen."

    hud_img = img_tag(
        "/assets/evolve-a-pet/frames/hud-no-codes-button.webp",
        hud_alt,
        loading="eager",
    )

    main_html = f"""<main id="main-content" class="eap-main">
  <nav class="eap-breadcrumb" aria-label="Breadcrumb">
    <a href="/evolve-a-pet/">Evolve A Pet</a> <span>/</span> <span aria-current="page">Codes</span>
  </nav>

  <div class="eap-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="eap-byline">
      <span>Heartopia.Life · Updated {esc(codes_state["updated_date"])} · {esc(PAGES_DATA["patch_label"])}</span>
      <span class="eap-pill eap-pill--purple eap-pill--wrap">{esc(codes_state["status_banner"])}</span>
    </p>
    <p class="eap-lead">{esc(codes_state["lead"])}</p>

    <div class="eap-table-wrap">
      <table class="eap-table">
        <thead>
          <tr><th>Code</th><th>Reward / Status</th><th>Checked</th><th>Action</th></tr>
        </thead>
        <tbody>{active_tbody}</tbody>
      </table>
    </div>
  </div>

  <nav class="eap-toc" aria-label="On this page">
    <a href="#how-to-redeem">How to Redeem</a>
    <a href="#lookalike-warnings">Lookalike Fake Codes</a>
    <a href="#free-boosts">Free Cash &amp; XP Boosts</a>
    <a href="#expired-codes">Expired Codes</a>
    <a href="#faq">FAQ</a>
  </nav>

  {ad_slot("heartopia_in_content")}

  <section class="eap-section" id="how-to-redeem">
    <h2>How to Redeem Evolve A Pet Codes</h2>
    <ol class="eap-steps">{"".join(f"<li>{esc(s)}</li>" for s in redeem_steps)}</ol>
    <figure class="eap-figure">
      {hud_img}
      <figcaption>{esc(hud_cap)}</figcaption>
    </figure>
    <p>Check the official <a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">Evolve A Pet Roblox page</a> or the <a href="{esc(PAGES_DATA["group_url"])}" rel="noopener noreferrer" target="_blank">Progression Addicts group</a> whenever a major patch drops.</p>
  </section>

  {ad_slot("heartopia_in_content_2")}

  <section class="eap-section" id="lookalike-warnings">
    <h2>Avoid Fake Codes from Lookalike Roblox Games</h2>
    <p>Because several Roblox experiences share the words <em>Evolve</em> and <em>Pet</em>, code sites routinely paste unrelated codes onto Evolve A Pet pages. None of the titles below share servers or code systems with Progression Addicts' Evolve A Pet:</p>
    <div class="eap-table-wrap">
      <table class="eap-table">
        <thead>
          <tr><th>Lookalike Title</th><th>Platform</th><th>Why Players Mix Them Up</th><th>Works Here?</th></tr>
        </thead>
        <tbody>{lookalike_rows}</tbody>
      </table>
    </div>
  </section>

  <section class="eap-section" id="free-boosts">
    <h2>4 Free Ways to Speed Up Progression Without Codes</h2>
    <div class="eap-table-wrap">
      <table class="eap-table">
        <thead>
          <tr><th>Free Source</th><th>Benefit</th><th>Best Way to Use It</th></tr>
        </thead>
        <tbody>{free_rows}</tbody>
      </table>
    </div>
    <p>Once your base cash climbs past $1,000, follow our <a href="/evolve-a-pet/beginner-guide/">Beginner &amp; Treadmill Guide</a> to break into Desert and Jungle, or plan your triple-duplicate grind in the <a href="/evolve-a-pet/how-to-fuse-and-evolve/">Fuse Machine &amp; Evo 7 Guide</a>.</p>
  </section>

  <section class="eap-section" id="expired-codes">
    <h2>Expired Evolve A Pet Codes Archive</h2>
    <div class="eap-table-wrap">
      <table class="eap-table">
        <thead>
          <tr><th>Code</th><th>Former Reward</th><th>Archive Note</th></tr>
        </thead>
        <tbody>{exp_rows}</tbody>
      </table>
    </div>
  </section>

  {ad_slot("heartopia_in_content_3")}

  {render_faq_section(faq_items)}
  {render_related_section(page["related"], codes_state)}
</main>"""
    return main_html, faq_items


def render_fuse_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    fuse_main_img = img_tag(
        "/assets/evolve-a-pet/frames/fuse-machine-ui.webp",
        "In-game purple Fuse Machine dialog reading Place 3 Same Evolution 6 Pets above three hexagon input slots, a question-mark result slot, FUSE button, and Instant Evo 7 sign",
        loading="eager",
    )
    fuse_alt_img = img_tag(
        "/assets/evolve-a-pet/frames/fuse-machine-slots-alt.webp",
        "Second live capture of the Evolve A Pet Fuse Machine hexagon panel beside the left Shop and Index HUD at 232,580 Speed",
        loading="lazy",
    )
    chicken_img = img_tag(
        "/assets/evolve-a-pet/frames/evolve-chicken-upgrade.webp",
        "Evolved 4,811 kg white Chicken in plot showing top banner Chicken Evolved: $13/s to $45/s and Unlock Your Treadmill prompt",
        loading="lazy",
    )
    hydra_img = img_tag(
        "/assets/evolve-a-pet/frames/hydra-evolution-jump.webp",
        "Large green multi-headed Hydra pet showing evolution income jump banner Hydra Evolved: $179,038/s to $318,313/s",
        loading="lazy",
    )

    sample_rows = "".join(
        f'<tr><td><strong>{esc(r["pet"])}</strong></td><td>{esc(r["stage"])}</td><td>{esc(r["before"])}</td><td><strong>{esc(r["after"])}</strong></td><td><span class="eap-pill">{esc(r["source"])}</span></td></tr>'
        for r in PAGES_DATA["evolution_samples"]
    )

    faq_items = [
        {
            "q": "How many pets do you need to fuse in Evolve A Pet?",
            "a": "You need exactly 3 identical pets that have all reached Evolution 6. The in-game Fuse Machine prompt explicitly states: Place 3 Same Evolution 6 Pets.",
        },
        {
            "q": "Can you fuse three different Evolution 6 species together?",
            "a": "No. All three hexagon input slots require the exact same species at Evolution 6; mixing a Pig, Cat, and Chicken will not unlock the FUSE button.",
        },
        {
            "q": "Does fusing sacrifice your three Evolution 6 pets?",
            "a": "Yes. Fusing consumes all three Evolution 6 inputs to output one Evolution 7 pet, so keep backup earners in your remaining active slots before fusing so your passive $/s does not collapse.",
        },
        {
            "q": "Why does the Evolve button stay locked after feeding fruit?",
            "a": "A pet can only evolve once its XP bar reaches the full stage requirement (for example, 500 XP on a starter Evo 1 Chicken). Steal higher-zone fruit or grab mutated fruits to fill the bar faster.",
        },
    ]

    main_html = f"""<main id="main-content" class="eap-main">
  <nav class="eap-breadcrumb" aria-label="Breadcrumb">
    <a href="/evolve-a-pet/">Evolve A Pet</a> <span>/</span> <span aria-current="page">Fuse &amp; Evolve</span>
  </nav>

  <div class="eap-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="eap-byline">
      <span>Heartopia.Life · Updated {esc(page["updated"])} · {esc(PAGES_DATA["patch_label"])}</span>
      <span class="eap-pill eap-pill--green">Verified In-Game UI</span>
    </p>
    <div class="eap-answer-box">
      <strong>Direct Answer — How to Fuse:</strong> Feed <strong>three copies of the exact same pet</strong> all the way to <strong>Evolution 6</strong>, open the purple <strong>Fuse Machine</strong>, fill all three hexagon <code>+</code> slots (<em>"Place 3 Same Evolution 6 Pets"</em>), and press <strong>FUSE</strong> to unlock its <strong>Evolution 7</strong> form.
    </div>
    <figure class="eap-figure">
      {fuse_main_img}
      <figcaption>The in-game Fuse Machine panel displays the exact rule: Place 3 Same Evolution 6 Pets into the three purple hexagon slots beside the Instant Evo 7 pad.</figcaption>
    </figure>
  </div>

  <nav class="eap-toc" aria-label="On this page">
    <a href="#evo-1-to-6">Stages 1 to 6 (Feeding)</a>
    <a href="#fuse-machine-steps">Fuse Machine (Evo 7)</a>
    <a href="#income-jumps">Observed Income Jumps</a>
    <a href="#fuse-mistakes">Fuse Traps to Avoid</a>
    <a href="#faq">FAQ</a>
  </nav>

  {ad_slot("heartopia_in_content")}

  <section class="eap-section" id="evo-1-to-6">
    <h2>Step 1: How to Evolve Pets from Stage 1 to Stage 6</h2>
    <p>Normal evolutions from Stage 1 through Stage 6 happen directly inside your plot using stolen fruit — no machine required:</p>
    <ol class="eap-steps">
      <li><strong>Equip your pet on your plot:</strong> Open the right-hand active pet panel (starts at <code>1/5 Active</code> up to <code>5/5 Active</code>) or tap <strong>Equip Best</strong> to place your highest earners.</li>
      <li><strong>Steal fruit from the highest biome your Speed allows:</strong> Walk up to a sleeping giant guard's picnic blanket, grab a fruit, and sprint back across the safe-zone line while the <code>RUN!!</code> alert is active.</li>
      <li><strong>Feed the pet until its XP bar fills:</strong> Hold the stolen fruit near your pet and trigger <strong>Feed</strong> (or click the green <strong>Feed</strong> button on its pet card). A single starter Grass strawberry grants around <code>+508 XP</code>, enough to cap an Evo 1 Chicken (<code>500 XP</code>) in one trip.</li>
      <li><strong>Click the purple Evolve button:</strong> Once XP hits 100%, the card button switches from green <strong>Feed</strong> to purple <strong>Evolve</strong>. Pressing it enlarges the pet and immediately jumps its passive $/s income.</li>
      <li><strong>Repeat through Evolution 6:</strong> Push higher biomes in our <a href="/evolve-a-pet/zones-pets-calculator/">Zones &amp; Speed Database</a> so each fruit run covers the steeper XP bars of Stages 4, 5, and 6.</li>
    </ol>
    <figure class="eap-figure">
      {chicken_img}
      <figcaption>Mid-evolution banner in plot: Chicken Evolved jumps from $13/s to $45/s at 4,811 kg while growing visually larger.</figcaption>
    </figure>
  </section>

  {ad_slot("heartopia_in_content_2")}

  <section class="eap-section" id="fuse-machine-steps">
    <h2>Step 2: How to Use the Fuse Machine for Evolution 7</h2>
    <p>You cannot reach Evolution 7 through regular fruit feeding alone. Once you want to break the Stage 6 ceiling, follow this exact Fuse Machine checklist:</p>
    <ol class="eap-steps">
      <li><strong>Collect three copies of the same species:</strong> Keep duplicates of your target pet (for example, three Salamanders, three Lions, or three starter Pigs for a low-risk test) instead of selling extras at the <code>SELL</code> stand.</li>
      <li><strong>Raise all three copies to Evolution 6:</strong> Do not stop at Stage 5 — every slot in the Fuse Machine checks specifically for Evolution 6.</li>
      <li><strong>Walk to the purple Fuse Machine pad:</strong> Approach the glowing purple machine beside the <code>Instant Evo 7</code> stand to open the 3-slot hexagon dialog.</li>
      <li><strong>Fill all three hexagon <code>+</code> slots with the matching Evo 6 pets:</strong> The center <code>?</code> output slot activates once three identical Evolution 6 pets are selected.</li>
      <li><strong>Confirm FUSE and equip the Evolution 7 pet:</strong> Place the fused Evolution 7 pet back into your plot and backfill the two freed active slots with your next best pets.</li>
    </ol>
    <figure class="eap-figure">
      {fuse_alt_img}
      <figcaption>Second gameplay capture confirming the identical three-hexagon Fuse Machine layout at 232,580 Speed and $126.60M Cash.</figcaption>
    </figure>
  </section>

  <section class="eap-section" id="income-jumps">
    <h2>Observed Evolution Income Jumps (In-Game &amp; Community Samples)</h2>
    <p>Exact income depends on pet rarity, weight roll, and stage. The table below separates directly captured gameplay banners from community-reported stage samples so you can benchmark whether a pet is worth raising to triple Evolution 6:</p>
    <div class="eap-table-wrap">
      <table class="eap-table">
        <thead>
          <tr><th>Pet</th><th>Observed Stage</th><th>Income Before</th><th>Income After</th><th>Verification Tier</th></tr>
        </thead>
        <tbody>{sample_rows}</tbody>
      </table>
    </div>
    <figure class="eap-figure">
      {hydra_img}
      <figcaption>Late-game Hydra evolution banner jumping from $179,038/s to $318,313/s on a single active slot.</figcaption>
    </figure>
  </section>

  <section class="eap-section" id="fuse-mistakes">
    <h2>4 Common Fuse Machine Mistakes to Avoid</h2>
    <ul class="eap-list">
      <li><strong>Fusing your entire active team at once:</strong> Sacrificing 3 active earners leaves 2 empty slots in a 5-slot base. Buy the <code>+1 EQUIP ($100K)</code> slot or hold 2 strong backups before clicking FUSE.</li>
      <li><strong>Farming Evolution 6 on low-tier Commons too late:</strong> Fusing three Evolution 6 Chickens teaches the machine cheaply, but your real cash surge comes from saving triples of Epic, Legendary (such as Salamander), or Secret pets.</li>
      <li><strong>Ignoring Treadmill Speed during Evo 5-6 grinds:</strong> Feeding Grass fruit to an Evolution 5 pet takes dozens of trips. Upgrade your treadmill first using our <a href="/evolve-a-pet/beginner-guide/">Beginner &amp; Treadmill Guide</a> so you can steal Jungle or higher fruit worth thousands of XP per run.</li>
      <li><strong>Mixing up Evolution 7 with lookalike "Level 12" games:</strong> Videos advertising Level 12 evolutions belong to <em>Steal to Evolve a Pet</em>, a separate Roblox experience.</li>
    </ul>
    <p>Want to time how long it takes to fund extra equip slots or plan fruit runs for three Evolution 6 pets? Run your numbers in the <a href="/evolve-a-pet/zones-pets-calculator/#income-calculator">Income &amp; Upgrade Planner</a>.</p>
  </section>

  {ad_slot("heartopia_in_content_3")}

  {render_faq_section(faq_items)}
  {render_related_section(page["related"], codes_state)}
</main>"""
    return main_html, faq_items


def render_beginner_page(page: dict, codes_state: dict) -> tuple[str, list[dict]]:
    spawn_img = img_tag(
        "/assets/evolve-a-pet/frames/spawn-baby-chicken.webp",
        "Starting plot showing the green SPAWN BABY sign, $2 Buy The Baby Chicken prompt (1 in 1), $50 starter cash, and Upgrade Pen stand",
        loading="eager",
    )
    steal_img = img_tag(
        "/assets/evolve-a-pet/frames/steal-fruit-active-panel.webp",
        "Gameplay view showing Feed Fruit To Evolve Baby Chick prompt, +508 XP strawberry, Giant Pink Pig guard, 1/5 Active panel, +1 EQUIP ($100K), and Equip Best button",
        loading="lazy",
    )
    treadmill_img = img_tag(
        "/assets/evolve-a-pet/frames/treadmill-speed-training.webp",
        "Player running on upgraded treadmill showing +5/step, 2X SPEED bonus, Jump to get off hint, and left Shop/Index HUD",
        loading="lazy",
    )
    luck_img = img_tag(
        "/assets/evolve-a-pet/frames/luck-upgrade-board.webp",
        "Base upgrade area showing Luck Upgrade sign (x154.0 to x160.0), Trail Shop, SELL stand, 1 in 500 Bunny ($46/s, $1,140 buy), and purple Evolve button",
        loading="lazy",
    )

    treadmill_rows = "".join(
        f'<tr><td><strong>{esc(t["step"])}</strong></td><td>{esc(t["gain"])}</td><td>{esc(t["cost"])}</td><td><span class="eap-pill">{esc(t["source"])}</span></td></tr>'
        for t in PAGES_DATA["treadmill_samples"]
    )

    faq_items = [
        {
            "q": "What is the fastest way to get cash at the start of Evolve A Pet?",
            "a": "Buy your $2 Baby Chicken immediately, place it in your plot, steal one Grass strawberry (+508 XP observed) to evolve it right away, then keep spawning until all 5/5 Active slots earn passive cash simultaneously.",
        },
        {
            "q": "What does Slow Mode on the right side of the screen do?",
            "a": "Once your treadmill Speed reaches tens of thousands, normal walking speed becomes hard to steer inside your plot. Toggle Slow Mode on when placing pets or interacting with signs, then toggle it off before sprinting away from zone guards.",
        },
        {
            "q": "Should I upgrade Treadmill or Luck first?",
            "a": "Buy Treadmill Level 2 ($1,000 for +5/step) first so you can comfortably cross 1,000 Speed for Desert fruit. After your 5 active slots are filled and earning steady cash, alternate Luck Upgrades and Treadmill levels.",
        },
    ]

    main_html = f"""<main id="main-content" class="eap-main">
  <nav class="eap-breadcrumb" aria-label="Breadcrumb">
    <a href="/evolve-a-pet/">Evolve A Pet</a> <span>/</span> <span aria-current="page">Beginner Guide</span>
  </nav>

  <div class="eap-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="eap-byline">
      <span>Heartopia.Life · Updated {esc(page["updated"])} · {esc(PAGES_DATA["patch_label"])}</span>
      <span class="eap-pill eap-pill--green">First 30 Minutes Route</span>
    </p>
    <p class="eap-lead">Follow these seven verified opening steps to go from $50 starter cash to a full 5-pet plot, an upgraded treadmill, and your first Desert fruit steals:</p>
    <ol class="eap-steps">
      <li><strong>Press the green <code>SPAWN BABY</code> button:</strong> Your first roll is a guaranteed <code>1 in 1</code> Baby Chicken for <strong>$2</strong> (out of your $50 starting cash).</li>
      <li><strong>Place the Baby Chicken in your plot:</strong> Open the right-hand panel (<code>0/5 Active</code>) or tap <strong>Equip Best</strong> so passive $/s starts ticking immediately.</li>
      <li><strong>Steal a strawberry from the Grass picnic blanket:</strong> Walk past the sleeping Giant Pink Pig, grab a fruit, and sprint back across the safe line when <code>RUN!!</code> triggers.</li>
      <li><strong>Feed and tap purple <code>Evolve</code>:</strong> A single Grass strawberry (+508 XP sample) fills your starter Chicken's 500 XP bar — click <strong>Feed</strong>, then click <strong>Evolve</strong> to jump from $1/s to $16/s.</li>
      <li><strong>Fill all <code>5/5 Active</code> slots before chasing rare rolls:</strong> Five modest evolved pets generate far more early $/s than one lonely starter pet.</li>
      <li><strong>Unlock and upgrade your Treadmill ($1,000 for Level 2):</strong> Step onto your base treadmill to build Speed toward <strong>1,000 Speed (Desert)</strong> and <strong>10,000 Speed (Jungle)</strong>.</li>
      <li><strong>Invest in <code>Luck Upgrade</code> and <code>+1 EQUIP ($100K)</code>:</strong> Raise Luck beside the <code>TRAIL SHOP</code> sign to unlock Rare/Epic/Legendary babies (like the 1-in-500 Bunny or Salamander), and buy extra equip slots as soon as cash allows.</li>
    </ol>
  </div>

  <nav class="eap-toc" aria-label="On this page">
    <a href="#opening-loop">Spawn, Steal &amp; Active Panel</a>
    <a href="#treadmill-speed">Treadmill &amp; Speed Ladder</a>
    <a href="#luck-and-slots">Luck Upgrades &amp; +1 Equip</a>
    <a href="#beginner-mistakes">5 Mistakes to Avoid</a>
    <a href="#faq">FAQ</a>
  </nav>

  {ad_slot("heartopia_in_content")}

  <section class="eap-section" id="opening-loop">
    <h2>Opening Loop: SPAWN BABY, Stealing Fruit &amp; Active Panel</h2>
    <p>Every server holds up to 6 players on desktop, console, mobile, and tablet. On PC, interact prompts use <code>[E]</code> (tap buttons on mobile/tablet) for Steal, Feed, Evolve, Buy, and Treadmill steps, and press Jump to step off the treadmill cleanly.</p>
    <div class="eap-grid-2">
      <figure class="eap-figure">
        {spawn_img}
        <figcaption>Step 1: Press the green SPAWN BABY pad to claim your guaranteed 1-in-1 Baby Chicken for $2.</figcaption>
      </figure>
      <figure class="eap-figure">
        {steal_img}
        <figcaption>Steps 3-4: Carry stolen Grass strawberries (+508 XP) home, feed from the right-hand 1/5 Active panel, and watch for the $100K +1 EQUIP button.</figcaption>
      </figure>
    </div>
    <p>Remember that you can also steal fruit from other players' paths when safe, and keep an eye on the bottom-right moon timer for Frost and Blood Moon weather cycles that spawn high-XP mutated fruits.</p>
  </section>

  {ad_slot("heartopia_in_content_2")}

  <section class="eap-section" id="treadmill-speed">
    <h2>Treadmill Training, Speed Boosts &amp; Slow Mode</h2>
    <p>Speed controls both how fast you outrun angry sleeping guards and how deep into the map you can farm safely. Early Grass requires <strong>Any Speed</strong> (verified on the overhead Grass sign), while community tables place Desert at <strong>1K</strong>, Jungle at <strong>10K</strong>, Ice at <strong>100K</strong>, and Ocean at <strong>1M</strong>.</p>
    <div class="eap-table-wrap">
      <table class="eap-table">
        <thead>
          <tr><th>Treadmill Tier / Sample</th><th>Per-Step Speed Gain</th><th>Observed Cost</th><th>Verification Tier</th></tr>
        </thead>
        <tbody>{treadmill_rows}</tbody>
      </table>
    </div>
    <figure class="eap-figure">
      {treadmill_img}
      <figcaption>Upgraded treadmill yielding +5/step with 2X SPEED active; press Jump to get off once your target zone Speed is reached.</figcaption>
    </figure>
    <div class="eap-answer-box eap-answer-box--green">
      <strong>Pro Tip — Master Slow Mode:</strong> Once your Speed climbs past 10,000, overshooting base buttons gets frustrating. Flip the <strong>Slow Mode</strong> switch on the right edge of your screen whenever you manage pets or upgrade boards, then switch it back off before entering a fruit zone.
    </div>
  </section>

  <section class="eap-section" id="luck-and-slots">
    <h2>Luck Upgrade Board, Trail Shop &amp; +1 Equip Slot</h2>
    <p>Walking past your plot brings you to three permanent progression stations: <strong>Luck Upgrade</strong> (multiplier board scaling from early tiers past <code>x154.0 -&gt; x160.0</code>), <strong>SELL</strong> (to clear unwanted low-tier spawns), and <strong>TRAIL SHOP</strong>. Upgrade your <strong>Pen</strong> (<code>Upgrade Pen</code> sign) alongside Luck so higher-rarity spawns like the <code>1 in 500</code> Bunny ($46/s baby, $1,140 buy) replace your starter Commons.</p>
    <figure class="eap-figure">
      {luck_img}
      <figcaption>Luck Upgrade sign beside Trail Shop and SELL, alongside a 1-in-500 Bunny roll and an Evo 2 Chicken ready to click purple Evolve.</figcaption>
    </figure>
    <p>Once your five active slots are carrying Rare or Epic pets, prioritize saving <strong>$100K</strong> for the red <strong>+1 EQUIP</strong> button in the top-right pet drawer — adding a 6th active slot compounds your passive income permanently and gives you room to raise three identical Evolution 6 pets for the <a href="/evolve-a-pet/how-to-fuse-and-evolve/">Fuse Machine</a>.</p>
  </section>

  <section class="eap-section" id="beginner-mistakes">
    <h2>5 Common Beginner Mistakes to Skip</h2>
    <ul class="eap-list">
      <li><strong>Running into Desert or Jungle with low Speed:</strong> Getting caught before crossing the safe-zone line wastes the whole trip. Train to the biome's recommended Speed first.</li>
      <li><strong>Selling all duplicate high-tier pets:</strong> Keep three matching copies of your strongest Epic or Legendary pet so you can fuse them into Evolution 7 later.</li>
      <li><strong>Leaving active slots empty:</strong> Always hit <strong>Equip Best</strong> after spawning new babies so every slot earns cash while you run on the treadmill.</li>
      <li><strong>Buying temporary Robux speed boosts before checking permanent passes:</strong> If you spend Robux at all, compare the permanent <a href="/evolve-a-pet/zones-pets-calculator/?category=GamePass#catalog-table">x2 Cash (249 R$) and x10 XP/s (349 R$) Game Passes</a> first.</li>
      <li><strong>Hunting fake promo codes or exploit scripts:</strong> Verify active status on our <a href="/evolve-a-pet/codes/">Evolve A Pet Codes page</a> instead of risking your Roblox account on script videos.</li>
    </ul>
  </section>

  {ad_slot("heartopia_in_content_3")}

  {render_faq_section(faq_items)}
  {render_related_section(page["related"], codes_state)}
</main>"""
    return main_html, faq_items


def render_database_calc_page(page: dict, codes_state: dict) -> tuple[str, list[dict], list[dict]]:
    # Build unified filterable catalog rows (8 Zones + 11 Pets + 4 Mutations + 2 Game Passes = 25 rows, 100% real icons)
    rows_data = []
    order_idx = 0
    for z in PAGES_DATA["zones"]:
        order_idx += 1
        rows_data.append({
            "slug": f"zone-{z['slug']}",
            "name": f"{z['name']} Zone",
            "category": "Zone",
            "tier": f"Speed: {z['speed_req']}",
            "key_val": f"Guard: {z['guard']}",
            "notes": z["fruit_notes"],
            "source": z["status"],
            "icon": z["icon"],
            "order": order_idx,
        })
    for c in PAGES_DATA["catalog_entries"]:
        order_idx += 1
        rows_data.append({
            "slug": c["slug"],
            "name": c["name"],
            "category": c["category"],
            "tier": c["tier_label"],
            "key_val": f"{c['odds_or_req']} · {c['sample_stat']}",
            "notes": c["notes"],
            "source": c["source_tier"],
            "icon": c["icon"],
            "order": order_idx,
        })

    tbody_parts = []
    for r in rows_data:
        icon_html = img_tag(r["icon"], "", loading="lazy", cls="eap-cell-icon")
        src_cls = "eap-pill eap-pill--green" if r["source"] in ("Official API", "In-Game Verified") else "eap-pill"
        tbody_parts.append(
            f'<tr id="row-{esc(r["slug"])}" data-slug="{esc(r["slug"])}" data-name="{esc(r["name"])}" '
            f'data-category="{esc(r["category"])}" data-source="{esc(r["source"])}" data-order="{r["order"]}">'
            f'<td><div class="eap-cell-item">{icon_html}<strong>{esc(r["name"])}</strong></div></td>'
            f'<td><span class="eap-pill">{esc(r["category"])}</span></td>'
            f'<td>{esc(r["tier"])}</td>'
            f'<td>{esc(r["key_val"])}</td>'
            f'<td><span class="{src_cls}">{esc(r["source"])}</span></td>'
            f'<td>{esc(r["notes"])}</td>'
            f'</tr>'
        )
    tbody_parts.append(
        '<tr id="catalog-empty-row" hidden><td colspan="6">No Evolve A Pet entries match your current search or filter. Click Reset to view all entries.</td></tr>'
    )

    gp_cards = []
    for gp in PAGES_DATA["game_passes"]:
        gp_icon = img_tag(gp["icon"], "", loading="lazy", cls="eap-card-icon")
        gp_cards.append(
            f'<article class="eap-card">'
            f'<div class="eap-card-head">{gp_icon}'
            f'<div><span class="eap-pill eap-pill--purple">{esc(gp["tier"])}</span>'
            f'<h3>{esc(gp["name"])} — {gp["price"]} Robux</h3></div></div>'
            f'<p><strong>Effect:</strong> {esc(gp["effect"])}</p>'
            f'<p><strong>Buy Order:</strong> {esc(gp["recommendation"])}</p>'
            f'<p><strong>Official Pass ID:</strong> <code>{esc(gp["id"])}</code></p>'
            f'</article>'
        )

    pig_img = img_tag(
        "/assets/evolve-a-pet/frames/guard-pink-pig-picnic.webp",
        "Grass zone Giant Pink Pig guard sleeping beside checkered picnic blanket stocked with starter strawberries",
        loading="lazy",
    )
    lion_img = img_tag(
        "/assets/evolve-a-pet/frames/guard-lion-high-xp.webp",
        "Higher biome Giant Lion guard watching over purple fruit worth +29,376 XP and +3,845 XP on a picnic blanket",
        loading="lazy",
    )
    run_img = img_tag(
        "/assets/evolve-a-pet/frames/run-escape-alert.webp",
        "Overhead red RUN!! alert triggered after stealing fruit while sprinting back across the zone boundary",
        loading="lazy",
    )

    # Default calculator snapshot (verified in self-test)
    d_calc = compute_planner(45, 5, False, 100000, 508, 500, False)
    d_mins, d_secs = divmod(d_calc["sec_to_goal"], 60)

    faq_items = [
        {
            "q": "How many zones are in Evolve A Pet and what Speed do they need?",
            "a": "Eight biomes appear across live captures and community guides: Grass (verified Any Speed), Desert (1K reported), Jungle (10K reported), Ice (100K reported), Heaven, Volcano, Ocean (1M reported), and Galaxy. Speed signs for Heaven, Volcano, and Galaxy remain unverified.",
        },
        {
            "q": "How many official Game Passes does Evolve A Pet sell?",
            "a": "Progression Addicts lists exactly 2 official Game Passes via the Roblox store API: x2 Cash (249 Robux, ID 2094429017) and x10 XP/s (349 Robux, ID 2093450986), totaling 598 Robux.",
        },
        {
            "q": "How do Golden, Diamond, Frozen, and Bloodlit fruit mutations work?",
            "a": "Community samples log rare Golden (0.1%), Diamond (0.2% general / 0.4% Glacier Guava sample), Frozen (0.1% and Frost weather), and Bloodlit (Blood Moon cycle) fruit variants that grant higher feeding XP than standard fruit.",
        },
    ]

    web_app_ld = [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "Evolve A Pet Income & Upgrade Planner",
            "url": SITE + page["url"] + "#income-calculator",
            "applicationCategory": "GameApplication",
            "operatingSystem": "All",
            "isAccessibleForFree": True,
            "description": "Free client-side calculator for Evolve A Pet passive cash per second, upgrade wait times, and fruit counts for triple Evolution 6 fusing.",
        }
    ]

    total_entries = len(rows_data)
    main_html = f"""<main id="main-content" class="eap-main">
  <nav class="eap-breadcrumb" aria-label="Breadcrumb">
    <a href="/evolve-a-pet/">Evolve A Pet</a> <span>/</span> <span aria-current="page">Zones, Pets &amp; Calculator</span>
  </nav>

  <div class="eap-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="eap-byline">
      <span>Heartopia.Life · Updated {esc(page["updated"])} · {esc(PAGES_DATA["patch_label"])}</span>
      <span class="eap-pill eap-pill--purple">{total_entries} Entries · 4 Categories</span>
    </p>
    <p class="eap-lead">Search all 8 Evolve A Pet zones, 11 verified and reported pet samples, 4 fruit mutations, and 2 official Game Passes below. Every row tags whether its values come from the Official Roblox API, direct in-game captures, or community-reported samples.</p>

    <div class="eap-controls" role="region" aria-label="Catalog filters">
      <div class="eap-field">
        <label for="catalog-search">Search name, guard, or stat</label>
        <input id="catalog-search" type="search" placeholder="e.g. Hydra, Desert, x2 Cash, Diamond...">
      </div>
      <div class="eap-field">
        <label for="catalog-category">Category</label>
        <select id="catalog-category">
          <option value="all">All Categories ({total_entries})</option>
          <option value="Zone">Zones (8)</option>
          <option value="Pet">Pets (11)</option>
          <option value="Mutation">Fruit Mutations (4)</option>
          <option value="GamePass">Official Game Passes (2)</option>
        </select>
      </div>
      <div class="eap-field">
        <label for="catalog-source">Verification Tier</label>
        <select id="catalog-source">
          <option value="all">All Tiers</option>
          <option value="Official API">Official API</option>
          <option value="In-Game Verified">In-Game Verified</option>
          <option value="Community-Reported">Community-Reported</option>
        </select>
      </div>
      <div class="eap-field">
        <label for="catalog-sort">Sort By</label>
        <select id="catalog-sort">
          <option value="order">Progression Order</option>
          <option value="name-asc">Name (A-Z)</option>
          <option value="name-desc">Name (Z-A)</option>
          <option value="category">Category</option>
        </select>
      </div>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;">
      <p class="eap-status-line" id="catalog-status" aria-live="polite">Showing {total_entries} of {total_entries} Evolve A Pet entries.</p>
      <button type="button" class="eap-btn eap-btn--light" id="catalog-reset">Reset Filters</button>
    </div>

    <p class="eap-scroll-hint">Swipe table sideways to view verification tier and notes.</p>
    <div class="eap-table-wrap">
      <table class="eap-table" id="catalog-table">
        <thead>
          <tr><th>Entry</th><th>Category</th><th>Speed / Rarity</th><th>Guard / Odds / Stat Sample</th><th>Source Tier</th><th>Notes</th></tr>
        </thead>
        <tbody>{"".join(tbody_parts)}</tbody>
      </table>
    </div>
  </div>

  <nav class="eap-toc" aria-label="On this page">
    <a href="#income-calculator">Income &amp; Upgrade Calculator</a>
    <a href="#official-gamepasses">Official Game Passes (2)</a>
    <a href="#zone-guards">Zone Guards &amp; Escape</a>
    <a href="#faq">FAQ</a>
  </nav>

  {ad_slot("heartopia_in_content")}

  <section class="eap-section" id="income-calculator">
    <h2>Evolve A Pet Income &amp; Upgrade Time Calculator</h2>
    <p>Enter your average $/s per active pet, active plot slots (5 default, +1 at $100K), and upgrade target to see exact wait time using integer arithmetic. Formula: <code>Total $/s = Avg Pet $/s × Active Slots × (2 if x2 Cash else 1)</code>; <code>Seconds to Goal = ceil(Target Cash ÷ Total $/s)</code>.</p>
    <form id="income-calculator-form" onsubmit="return false;">
      <div class="eap-calc-grid">
        <div class="eap-field">
          <label for="calc-pet-cash">Avg Cash/s per Active Pet ($)</label>
          <input id="calc-pet-cash" type="number" min="1" max="10000000" step="1" value="45">
        </div>
        <div class="eap-field">
          <label for="calc-slots">Active Pet Slots (1-20)</label>
          <input id="calc-slots" type="number" min="1" max="20" step="1" value="5">
        </div>
        <div class="eap-field">
          <label for="calc-goal">Target Upgrade Cost ($)</label>
          <select id="calc-goal">
            <option value="1000">Treadmill Lv.2 ($1,000)</option>
            <option value="50000">Treadmill Lv.3 ($50,000)</option>
            <option value="100000" selected>+1 Equip Slot ($100,000)</option>
            <option value="25000000">Treadmill Lv.5 ($25,000,000)</option>
          </select>
        </div>
        <div class="eap-field">
          <label for="calc-fruit-xp">Fruit XP per Steal Run</label>
          <input id="calc-fruit-xp" type="number" min="10" max="500000" step="1" value="508">
        </div>
        <div class="eap-field">
          <label for="calc-evo-xp">Target Stage XP Bar</label>
          <input id="calc-evo-xp" type="number" min="100" max="50000000" step="100" value="500">
        </div>
        <div class="eap-field">
          <label>Official Game Pass Toggles</label>
          <div style="display:flex;flex-direction:column;gap:8px;padding-top:4px;">
            <label style="display:flex;align-items:center;gap:8px;font-weight:700;cursor:pointer;">
              <input id="calc-x2-cash" type="checkbox" style="width:20px;height:20px;min-height:20px;"> x2 Cash Pass (249 R$)
            </label>
            <label style="display:flex;align-items:center;gap:8px;font-weight:700;cursor:pointer;">
              <input id="calc-x10-xp" type="checkbox" style="width:20px;height:20px;min-height:20px;"> x10 XP/s Pass (349 R$)
            </label>
          </div>
        </div>
      </div>
    </form>
    <div class="eap-calc-results" aria-live="polite">
      <div class="eap-stat-box">
        <span class="eap-stat-label">Total Passive Income</span>
        <strong class="eap-stat-val" id="out-cash-sec">${d_calc["cash_per_sec"]:,}/s</strong>
        <span class="eap-stat-sub">Across active plot slots</span>
      </div>
      <div class="eap-stat-box">
        <span class="eap-stat-label">Cash Per Minute</span>
        <strong class="eap-stat-val" id="out-cash-min">${d_calc["cash_per_min"]:,}/min</strong>
        <span class="eap-stat-sub">60x exact per-second rate</span>
      </div>
      <div class="eap-stat-box">
        <span class="eap-stat-label">Time to Target Upgrade</span>
        <strong class="eap-stat-val" id="out-goal-time">{d_mins}m {d_secs}s</strong>
        <span class="eap-stat-sub">Exact integer ceiling</span>
      </div>
      <div class="eap-stat-box">
        <span class="eap-stat-label">Fruit Runs &amp; Fuse Prep</span>
        <strong class="eap-stat-val" id="out-fuse-xp">{d_calc["fruits_one"]} {"fruit" if d_calc["fruits_one"] == 1 else "fruits"}/pet ({d_calc["fruits_three"]} for 3 pets; 1x passive XP/s)</strong>
        <span class="eap-stat-sub">3 identical Evo 6 pets for Fuse</span>
      </div>
    </div>
  </section>

  {ad_slot("heartopia_in_content_2")}

  <section class="eap-section" id="official-gamepasses">
    <h2>Official Evolve A Pet Game Passes (598 Robux Total)</h2>
    <p>Verified directly from Roblox's live Game Passes API for Universe <code>{esc(PAGES_DATA["universe_id"])}</code>. Only two permanent passes are on sale:</p>
    <div class="eap-grid-2">{"".join(gp_cards)}</div>
    <p>View both passes directly on the <a href="{esc(PAGES_DATA["roblox_url"])}" rel="noopener noreferrer" target="_blank">official Evolve A Pet store page</a>. Pair your pass plan with the <a href="/evolve-a-pet/how-to-fuse-and-evolve/">Fuse Machine guide</a> to avoid wasting XP on pets you will not triple-stack.</p>
  </section>

  <section class="eap-section" id="zone-guards">
    <h2>Zone Guards, High-XP Picnic Piles &amp; Escape Timing</h2>
    <p>Stealing from higher biomes scales fruit XP dramatically — from roughly <code>+508 XP</code> strawberries in Grass to <code>+3,845 XP</code> and <code>+29,376 XP</code> purple fruit captures in upper zones — at the cost of faster sleeping guards.</p>
    <div class="eap-grid-3">
      <figure class="eap-figure">
        {pig_img}
        <figcaption>Grass zone: Giant Pink Pig guard beside starter strawberries (Any Speed).</figcaption>
      </figure>
      <figure class="eap-figure">
        {lion_img}
        <figcaption>Upper biome: Giant Lion guarding high-XP purple picnic fruit (+29,376 XP sample).</figcaption>
      </figure>
      <figure class="eap-figure">
        {run_img}
        <figcaption>Escape phase: RUN!! flashes overhead until you cross back over the safe line.</figcaption>
      </figure>
    </div>
  </section>

  {ad_slot("heartopia_in_content_3")}

  {render_faq_section(faq_items)}
  {render_related_section(page["related"], codes_state)}
</main>"""
    return main_html, faq_items, web_app_ld


def render_about_page(page: dict) -> str:
    return f"""<main id="main-content" class="eap-main">
  <div class="eap-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="eap-byline"><span>Heartopia.Life · Evolve A Pet Section · Updated {esc(page["updated"])}</span></p>
    <p class="eap-lead">This dedicated Evolve A Pet guide section on Heartopia.Life provides verified Roblox gameplay walkthroughs, Fuse Machine rules, zone Speed tables, codes tracking, and an offline income calculator.</p>
  </div>

  <section class="eap-section">
    <h2>Unofficial Fan Status</h2>
    <p>Heartopia.Life is an independent gaming guide website. This section is not affiliated with, sponsored by, or endorsed by <strong>Progression Addicts</strong> or <strong>Roblox Corporation</strong>. All game names, icons, and store artwork belong to their respective owners and are used strictly for identification and player reference.</p>
  </section>

  <section class="eap-section">
    <h2>How Evolve A Pet Data Is Verified</h2>
    <ul class="eap-list">
      <li><strong>Official Roblox API checks:</strong> Experience identity (Place <code>{esc(PAGES_DATA["place_id"])}</code>, Universe <code>{esc(PAGES_DATA["universe_id"])}</code>), update timestamps, server size, Game Passes (<code>x2 Cash</code> 249 R$ and <code>x10 XP/s</code> 349 R$), and group status (Progression Addicts, ID <code>{esc(PAGES_DATA["group_id"])}</code>) are checked directly against live Roblox endpoints.</li>
      <li><strong>In-game HUD &amp; UI captures:</strong> Core mechanics such as the <code>Fuse Machine</code> rule (<em>Place 3 Same Evolution 6 Pets</em>), starter <code>$2</code> Baby Chicken prompt, <code>+1 EQUIP ($100K)</code> drawer, and absence of a Codes HUD button are confirmed from multi-creator gameplay captures.</li>
      <li><strong>Transparent community separation:</strong> Unofficial Speed sign reports, pet drop odds, and fruit mutation percentages are explicitly tagged <strong>Community-Reported</strong> in our database rather than presented as official patch tables.</li>
    </ul>
  </section>

  <section class="eap-section">
    <h2>Section Coverage &amp; Corrections</h2>
    <p>This section covers the <a href="/evolve-a-pet/">Evolve A Pet Hub</a>, <a href="/evolve-a-pet/codes/">Codes Tracker</a>, <a href="/evolve-a-pet/how-to-fuse-and-evolve/">Fuse &amp; Evolution 7 Guide</a>, <a href="/evolve-a-pet/beginner-guide/">Beginner &amp; Treadmill Guide</a>, and <a href="/evolve-a-pet/zones-pets-calculator/">Zones, Pets &amp; Income Calculator</a>. If a new Progression Addicts patch changes Speed thresholds, adds promo codes, or introduces new passes, reach out via our <a href="/evolve-a-pet/contact/">Contact page</a>.</p>
  </section>
</main>"""


def render_contact_page(page: dict) -> str:
    email = PAGES_DATA["contact_email"]
    return f"""<main id="main-content" class="eap-main">
  <div class="eap-page-head">
    <h1>{esc(page["h1"])}</h1>
    <p class="eap-byline"><span>Heartopia.Life · Evolve A Pet Section · Updated {esc(page["updated"])}</span></p>
    <p class="eap-lead">Send Evolve A Pet code drops, new biome Speed signs, Fuse Machine changes, or factual corrections directly to the Heartopia.Life editorial inbox.</p>
  </div>

  <section class="eap-section">
    <h2>Direct Editorial Email</h2>
    <div class="eap-answer-box">
      <strong>Email:</strong> <a href="mailto:{esc(email)}">{esc(email)}</a>
    </div>
    <p>Please include the exact page URL under <code>/evolve-a-pet/</code> and a short note on what changed in the live Roblox build.</p>
  </section>

  <section class="eap-section">
    <h2>What You Can Report</h2>
    <ul class="eap-list">
      <li><strong>New official codes or redemption menu launches:</strong> Share the exact code string and where Progression Addicts posted it.</li>
      <li><strong>Zone Speed signs and guards:</strong> Share screenshots of verified Speed boards for Heaven, Volcano, or Galaxy biomes.</li>
      <li><strong>Pet stats, Fuse updates, or Game Pass changes:</strong> Report new Evolution stages, pass price changes, or newly added badges.</li>
      <li><strong>Broken filters or calculator issues:</strong> Let us know your device width and browser so we can reproduce and fix layout bugs quickly.</li>
    </ul>
    <p>Return to the <a href="/evolve-a-pet/">Evolve A Pet Guide Hub</a> or read our <a href="/privacy/#evolve-a-pet">Privacy Policy</a>.</p>
  </section>
</main>"""


def build_all(as_of: datetime) -> list[str]:
    codes_state = resolve_codes_state(CODES_DATA, as_of)
    written: list[str] = []

    for page in PAGES_DATA["pages"]:
        slug = page["slug"]
        eff_page = dict(page)
        if slug == "codes":
            eff_page["description"] = codes_state["meta_desc"]

        extra_ld: list[dict] | None = None
        faq_items: list[dict] | None = None

        if slug == "":
            main_html, faq_items = render_hub_page(eff_page, codes_state)
        elif slug == "codes":
            main_html, faq_items = render_codes_page(eff_page, codes_state)
        elif slug == "how-to-fuse-and-evolve":
            main_html, faq_items = render_fuse_page(eff_page, codes_state)
        elif slug == "beginner-guide":
            main_html, faq_items = render_beginner_page(eff_page, codes_state)
        elif slug == "zones-pets-calculator":
            main_html, faq_items, extra_ld = render_database_calc_page(eff_page, codes_state)
        elif slug == "about":
            main_html = render_about_page(eff_page)
        elif slug == "contact":
            main_html = render_contact_page(eff_page)
        else:
            raise ValueError(f"Unknown Evolve A Pet page slug: {slug}")

        full_html = render_shell(eff_page, main_html, faq_items, extra_ld)
        rel = f"evolve-a-pet/{slug}/index.html" if slug else "evolve-a-pet/index.html"
        out_path = ROOT / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(full_html.encode("utf-8"))
        written.append(rel)

    return written


def run_self_test() -> None:
    # 1. Three-state codes logic (unlaunched, active+UI, active+no-UI, expired+UI, expired+no-UI, stale review_by)
    base_as_of = parse_iso_utc(CODES_DATA["updated_utc"])
    st0 = resolve_codes_state(CODES_DATA, base_as_of)
    assert st0["live"] is False and st0["active_count"] == 0

    sim = copy.deepcopy(CODES_DATA)
    sim["live"] = True
    sim["redeem_ui_present"] = True
    sim["codes"] = [
        {
            "code": "EVO7FREE",
            "reward": "2x Cash Boost (15m)",
            "added": "2027-01-01T00:00:00Z",
            "review_by": "2027-01-05T00:00:00Z",
            "expires_at": "2027-01-10T00:00:00Z",
        }
    ]
    st_pre = resolve_codes_state(sim, parse_iso_utc("2026-12-31T23:59:59Z"))
    assert st_pre["active_count"] == 0

    st_active = resolve_codes_state(sim, parse_iso_utc("2027-01-02T12:00:00Z"))
    assert st_active["active_count"] == 1 and st_active["needs_review"] == 0

    st_stale = resolve_codes_state(sim, parse_iso_utc("2027-01-06T00:00:00Z"))
    assert st_stale["active_count"] == 1 and st_stale["needs_review"] == 1

    st_expired = resolve_codes_state(sim, parse_iso_utc("2027-01-11T00:00:00Z"))
    assert st_expired["active_count"] == 0 and len(st_expired["expired"]) == 1

    # 2. Full-HTML 3-state conflict scan across Hub, Codes, and related guides
    hub_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "")
    codes_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "codes")
    fuse_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "how-to-fuse-and-evolve")
    beg_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "beginner-guide")
    db_page = next(p for p in PAGES_DATA["pages"] if p["slug"] == "zones-pets-calculator")

    # State 1: unlaunched
    h0_m, h0_f = render_hub_page(hub_page, st0)
    h0_html = render_shell(hub_page, h0_m, h0_f)
    c0_m, c0_f = render_codes_page({**codes_page, "description": st0["meta_desc"]}, st0)
    c0_html = render_shell({**codes_page, "description": st0["meta_desc"]}, c0_m, c0_f)
    assert "Codes (0 Active)" in h0_html and "list no promo codes" in h0_html
    assert "No active promo codes are listed" in c0_html and "no Codes icon" in c0_html

    # State 2a: live + active + expired=[] + redeem_ui_present=True
    h1_m, h1_f = render_hub_page(hub_page, st_active)
    h1_html = render_shell(hub_page, h1_m, h1_f)
    c1_m, c1_f = render_codes_page({**codes_page, "description": st_active["meta_desc"]}, st_active)
    c1_html = render_shell({**codes_page, "description": st_active["meta_desc"]}, c1_m, c1_f)
    f1_m, _ = render_fuse_page(fuse_page, st_active)
    b1_m, _ = render_beginner_page(beg_page, st_active)
    d1_m, _, _ = render_database_calc_page(db_page, st_active)
    for bad in (
        "Codes (0 Active)",
        "list no promo codes",
        "no official promo code drop has been listed",
        "has not run a promo code drop",
        "no Codes icon",
        "No active promo codes are listed",
        "no codes listed",
    ):
        assert bad not in h1_html, f"Active hub HTML conflict: {bad}"
        assert bad not in c1_html, f"Active codes HTML conflict: {bad}"
        assert bad not in f1_m and bad not in b1_m and bad not in d1_m, f"Active related guide conflict: {bad}"
    assert "EVO7FREE" in h1_html and "EVO7FREE" in c1_html and 'data-copy-code="EVO7FREE"' in c1_html
    assert "No expired codes recorded yet." in c1_html
    assert esc(st_active["meta_desc"]) in f1_m and esc(st_active["meta_desc"]) in b1_m and esc(st_active["meta_desc"]) in d1_m

    # State 2b: live + active + expired=[] + redeem_ui_present=False
    sim_no_ui = copy.deepcopy(sim)
    sim_no_ui["redeem_ui_present"] = False
    st_no_ui = resolve_codes_state(sim_no_ui, parse_iso_utc("2027-01-02T12:00:00Z"))
    h_nu_m, h_nu_f = render_hub_page(hub_page, st_no_ui)
    h_nu_html = render_shell(hub_page, h_nu_m, h_nu_f)
    c_nu_m, c_nu_f = render_codes_page({**codes_page, "description": st_no_ui["meta_desc"]}, st_no_ui)
    c_nu_html = render_shell({**codes_page, "description": st_no_ui["meta_desc"]}, c_nu_m, c_nu_f)
    for bad_ui in (
        "Open the in-game Codes menu",
        "redeem them in the in-game Codes menu",
        "no official promo code drop has been listed",
        "has not run a promo code drop",
    ):
        assert bad_ui not in h_nu_html and bad_ui not in c_nu_html, f"No-UI active conflict: {bad_ui}"
    assert "Watch for the in-game Codes box rollout" in h_nu_html
    assert "watch for the in-game Codes menu rollout" in c_nu_html
    assert "No expired codes recorded yet." in c_nu_html

    # State 2c: live + 0 active + 0 expired (scheduled future added date; must NOT claim all previous codes expired)
    h_pre_m, h_pre_f = render_hub_page(hub_page, st_pre)
    h_pre_html = render_shell(hub_page, h_pre_m, h_pre_f)
    c_pre_m, c_pre_f = render_codes_page({**codes_page, "description": st_pre["meta_desc"]}, st_pre)
    c_pre_html = render_shell({**codes_page, "description": st_pre["meta_desc"]}, c_pre_m, c_pre_f)
    for bad_pre in ("all previous", "All previously", "have expired", "no official promo code drop"):
        assert bad_pre not in h_pre_html and bad_pre not in c_pre_html, f"Pre-scheduled conflict: {bad_pre}"
    assert "No expired codes recorded yet." in c_pre_html

    # State 3: live + expired
    h2_m, h2_f = render_hub_page(hub_page, st_expired)
    h2_html = render_shell(hub_page, h2_m, h2_f)
    c2_m, c2_f = render_codes_page({**codes_page, "description": st_expired["meta_desc"]}, st_expired)
    c2_html = render_shell({**codes_page, "description": st_expired["meta_desc"]}, c2_m, c2_f)
    for bad in ("No active promo codes are listed", "list no promo codes", "no Codes icon", "no codes listed"):
        assert bad not in h2_html and bad not in c2_html, f"Expired HTML conflict: {bad}"
    assert "EVO7FREE" in c2_html and "No active promo codes right now" in c2_html

    # 3. Exact integer calculator assertions (including B04 multi-hour exact seconds)
    m1 = compute_planner(45, 5, False, 100000, 508, 500, False)
    assert m1["cash_per_sec"] == 225 and m1["cash_per_min"] == 13500 and m1["sec_to_goal"] == 445 and m1["fruits_one"] == 1 and m1["fruits_three"] == 3, m1
    m2 = compute_planner(45, 5, True, 100000, 508, 1500, True)
    assert m2["cash_per_sec"] == 450 and m2["sec_to_goal"] == 223 and m2["fruits_one"] == 3 and m2["fruits_three"] == 9 and m2["passive_xp_mult"] == 10, m2
    m3 = compute_planner(100, 5, True, 1000, 250, 500, False)
    assert m3["cash_per_sec"] == 1000 and m3["sec_to_goal"] == 1 and m3["fruits_one"] == 2, m3
    m4 = compute_planner(12, 1, False, 100000, 508, 500, False)
    assert m4["sec_to_goal"] == 8334, m4  # 2h 18m 54s exact

    # 4. Data integrity checks
    assert len(PAGES_DATA["pages"]) == 7
    assert len(PAGES_DATA["zones"]) == 8
    assert len(PAGES_DATA["game_passes"]) == 2
    assert sum(p["price"] for p in PAGES_DATA["game_passes"]) == 598
    print("build_evolve_a_pet.py --self-test PASS")


def main() -> None:
    args = sys.argv[1:]
    if "--self-test" in args:
        run_self_test()
        return
    if "--as-of-updated" in args:
        as_of = parse_iso_utc(CODES_DATA["updated_utc"])
    else:
        as_of = datetime.now(timezone.utc)
    written = build_all(as_of)
    print(f"Built {len(written)} Evolve A Pet pages (as_of={as_of.isoformat()})")


if __name__ == "__main__":
    main()
