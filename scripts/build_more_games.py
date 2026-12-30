#!/usr/bin/env python3
"""Single-source renderer for root index.html#more-games and /games/index.html.

Rules enforced (SOP 02 §2.7 / v3.94):
- Source of truth: data/more-games.json
- Root homepage #more-games shows 6-8 cards (hard cap <= 10):
  home_featured winners (4-6) + newest non-featured incubation hubs (2-4, auto-rotated).
- Full directory at /games/index.html (noindex, follow; zero ads; pure LF) lists every game
  grouped by category and is linked from root #more-games ("View all N games ->").
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data/more-games.json"
HOME_PATH = ROOT / "index.html"
GAMES_INDEX_PATH = ROOT / "games/index.html"
GAMES_CSS_PATH = ROOT / "assets/games-index.css"

HOME_MARKER_RE = re.compile(
    r"<!-- LOFTIA RECOMMENDATION -->[\s\S]*?<!-- END LOFTIA RECOMMENDATION -->"
)
FALLBACK_ANCHOR = "<!-- ===================== -->\n        <!-- 10. DISCLAIMER / COMPLIANCE -->"


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def load_data(path: Path = DATA_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def select_home_games(data: dict) -> list[dict]:
    games = data["games"]
    max_cards = int(data.get("max_home_cards", 8))
    hard_cap = int(data.get("hard_max_home_cards", 10))
    if not (6 <= max_cards <= hard_cap <= 10):
        raise ValueError(f"Invalid home card limits: max={max_cards}, hard_cap={hard_cap}")

    featured = [g for g in games if g.get("home_featured")]
    if len(featured) > max_cards:
        raise ValueError(f"Too many home_featured games: {len(featured)} > {max_cards}")

    featured_ids = {g["id"] for g in featured}
    slots = max(0, max_cards - len(featured))
    others = [
        (idx, g) for idx, g in enumerate(games) if g["id"] not in featured_ids
    ]
    # Newest by `added` date, breaking ties by later manifest order; newest appears first.
    others.sort(key=lambda pair: (pair[1].get("added", ""), pair[0]), reverse=True)
    incubator = [g for _, g in others[:slots]]
    return (featured + incubator)[:max_cards]


def render_home_card(game: dict) -> str:
    return (
        f'<a href="{esc(game["url"])}" '
        'class="card-hover flex items-center gap-4 rounded-xl bg-white p-4 border border-cozy-peach/30">'
        f'<img src="{esc(game["image"])}" width="120" height="68" alt="{esc(game["alt"])}" '
        'loading="lazy" class="shrink-0" style="width:120px;height:68px;object-fit:cover;border-radius:8px">'
        f'<span class="min-w-0"><strong class="block text-cozy-bark">{esc(game["name"])}</strong>'
        f'<span class="block text-sm text-cozy-wood mt-1">{esc(game["summary"])}</span></span></a>'
    )


def render_home_section(data: dict) -> str:
    all_games = data["games"]
    selected = select_home_games(data)
    total = len(all_games)
    cards_html = "".join(render_home_card(g) for g in selected)
    return (
        '<!-- LOFTIA RECOMMENDATION -->'
        '<section id="more-games" class="py-12 md:py-16 bg-cozy-cream">'
        '<div class="max-w-6xl mx-auto px-4">'
        '<div class="flex flex-wrap items-end justify-between gap-4 mb-6">'
        '<div>'
        '<h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">More games</h2>'
        f'<p class="text-sm text-cozy-wood mt-1">Featured &amp; newly added guide hubs. Browse all {total} games in our full directory.</p>'
        '</div>'
        f'<a href="/games/" class="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-sm font-semibold text-cozy-bark border border-cozy-peach hover:border-cozy-coral hover:text-cozy-coral transition-colors">View all {total} games &rarr;</a>'
        '</div>'
        f'<div class="grid grid-cols-1 md:grid-cols-2 gap-4">{cards_html}</div>'
        '</div>'
        '</section>'
        '<!-- END LOFTIA RECOMMENDATION -->'
    )


def css_version_hash(css_path: Path = GAMES_CSS_PATH) -> str:
    content = css_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:10]


def render_directory_card(game: dict) -> str:
    return (
        f'<a class="gi-card" href="{esc(game["url"])}" data-game="{esc(game["id"])}">'
        f'<img src="{esc(game["image"])}" width="120" height="68" alt="{esc(game["alt"])}" loading="lazy">'
        '<span class="gi-card-body">'
        f'<strong class="gi-card-title">{esc(game["name"])}</strong>'
        f'<span class="gi-card-summary">{esc(game["summary"])}</span>'
        '</span></a>'
    )


def render_games_index_html(data: dict, css_hash: str) -> str:
    games = data["games"]
    groups = data["groups"]
    by_group: dict[str, list[dict]] = {grp["id"]: [] for grp in groups}
    for game in games:
        gid = game["group"]
        if gid not in by_group:
            raise ValueError(f"Unknown group '{gid}' for game '{game['id']}'")
        by_group[gid].append(game)

    total = len(games)
    title = f"All {total} Games Covered on Heartopia.Life"
    desc = (
        f"Browse all {total} cozy life sim, restoration, and Roblox game guide hubs "
        "covered on Heartopia.Life, grouped by genre."
    )

    jump_links = "".join(
        f'<a href="#{esc(grp["id"])}">{esc(grp["title"])}'
        f'<span class="gi-jump-count">{len(by_group[grp["id"]])}</span></a>'
        for grp in groups
    )

    sections_html = []
    for grp in groups:
        grp_games = by_group[grp["id"]]
        cards = "".join(render_directory_card(g) for g in grp_games)
        sections_html.append(
            f'<section id="{esc(grp["id"])}" class="gi-group" aria-labelledby="heading-{esc(grp["id"])}">'
            '<div class="gi-group-head">'
            f'<h2 id="heading-{esc(grp["id"])}">{esc(grp["title"])}</h2>'
            f'<p class="gi-group-intro">{esc(grp["intro"])}</p>'
            '</div>'
            f'<div class="gi-grid">{cards}</div>'
            '</section>'
        )

    nav_items = [
        ("Map", "/guides/map/"),
        ("Codes", "/codes/"),
        ("Events", "/events/"),
        ("Guides", "/guides/"),
        ("Hobbies", "/hobbies/"),
        ("Download", "/download/"),
        ("Community", "/community/"),
        ("Database", "/database/"),
        ("Tools", "/tools/"),
        ("More Games", "/games/"),
    ]
    desktop_nav = "".join(
        f'<a href="{href}"' + (' aria-current="page"' if href == "/games/" else "") + f">{label}</a>"
        for label, href in nav_items
    )
    mobile_nav = desktop_nav

    return (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '  <meta charset="UTF-8">'
        '<script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        '  <script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script>\n'
        '  <script>\n'
        '    window.dataLayer = window.dataLayer || [];\n'
        '    function gtag() { dataLayer.push(arguments); }\n'
        '    gtag(\'js\', new Date());\n'
        '    gtag(\'config\', \'G-FRJ91G3VRR\');\n'
        '  </script>\n'
        f'  <title>{esc(title)}</title>\n'
        f'  <meta name="description" content="{esc(desc)}">\n'
        '  <meta name="robots" content="noindex, follow">\n'
        '  <link rel="canonical" href="https://heartopia.life/games/">\n'
        '  <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">\n'
        '  <link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '  <link rel="shortcut icon" href="/favicon.ico">\n'
        '  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">\n'
        '  <link rel="manifest" href="/site.webmanifest">\n'
        f'  <link rel="stylesheet" href="/assets/games-index.css?v={css_hash}">\n'
        '</head>\n'
        '<body class="games-index">\n'
        '  <a class="skip-link" href="#main">Skip to content</a>\n'
        '  <header class="gi-header">\n'
        '    <div class="gi-header-in">\n'
        '      <a href="/" class="gi-brand" aria-label="Heartopia.Life Home">\n'
        '        <img src="/favicon-96x96.png" alt="" width="28" height="28">\n'
        '        <span>Heartopia<span class="dot">.Life</span></span>\n'
        '      </a>\n'
        f'      <nav class="gi-nav" aria-label="Primary">{desktop_nav}</nav>\n'
        '      <details class="gi-mobile-nav">\n'
        '        <summary>Menu</summary>\n'
        f'        <nav class="gi-mobile-menu" aria-label="Mobile">{mobile_nav}</nav>\n'
        '      </details>\n'
        '    </div>\n'
        '  </header>\n'
        '  <main id="main" class="gi-main">\n'
        '    <nav class="gi-crumb" aria-label="Breadcrumb"><a href="/">Home</a> / More Games</nav>\n'
        '    <header class="gi-hero">\n'
        '      <p class="gi-eyebrow">Heartopia.Life Guide Directory</p>\n'
        f'      <h1>All {total} Games Covered on Heartopia.Life</h1>\n'
        f'      <p class="gi-lead">Alongside our main Heartopia wiki and database, Heartopia.Life hosts dedicated guide hubs for {total} cozy life sims, repair simulators, and Roblox tycoon or farming games. Select any card below to open that game\'s start page.</p>\n'
        '    </header>\n'
        f'    <nav class="gi-jump" aria-label="Game categories">{jump_links}</nav>\n'
        f'    {"".join(sections_html)}\n'
        '  </main>\n'
        '  <section class="gi-disclaimer" aria-label="Site disclaimer">\n'
        '    <p><strong>Heartopia.Life</strong> is an independent player guide resource and is not affiliated with, endorsed, or sponsored by the developers or publishers of the games listed above.</p>\n'
        '  </section>\n'
        '  <footer class="gi-footer">\n'
        '    <div class="gi-footer-in">\n'
        '      <div class="gi-footer-grid">\n'
        '        <div>\n'
        '          <a href="/" class="gi-footer-brand"><img src="/favicon-96x96.png" alt="" width="26" height="26" loading="lazy"><span>Heartopia<span class="dot">.Life</span></span></a>\n'
        '          <p>Heartopia wiki hub for fish, insects, birds, recipes, codes, map, events, tools, and companion game guide hubs.</p>\n'
        '        </div>\n'
        '        <div>\n'
        '          <h2>Heartopia Core</h2>\n'
        '          <ul>\n'
        '            <li><a href="/codes/">All Codes</a></li>\n'
        '            <li><a href="/beginner-guide/">Beginner Guide</a></li>\n'
        '            <li><a href="/guides/map/">Interactive Map</a></li>\n'
        '            <li><a href="/events/">Events</a></li>\n'
        '          </ul>\n'
        '        </div>\n'
        '        <div>\n'
        '          <h2>Database</h2>\n'
        '          <ul>\n'
        '            <li><a href="/database/fish/">Fish Database</a></li>\n'
        '            <li><a href="/database/insects/">Insect Database</a></li>\n'
        '            <li><a href="/database/birds/">Bird Database</a></li>\n'
        '            <li><a href="/database/recipes/">Recipe Database</a></li>\n'
        '          </ul>\n'
        '        </div>\n'
        '        <div>\n'
        '          <h2>Site Info</h2>\n'
        '          <ul>\n'
        '            <li><a href="/about/">About Us</a></li>\n'
        '            <li><a href="/contact/">Contact</a></li>\n'
        '            <li><a href="/privacy/">Privacy Policy</a></li>\n'
        '            <li><a href="/tools/">Tools</a></li>\n'
        '          </ul>\n'
        '        </div>\n'
        '      </div>\n'
        '      <div class="gi-footer-bottom">&copy; 2026 Heartopia.Life. All rights reserved.</div>\n'
        '    </div>\n'
        '  </footer>\n'
        '</body>\n'
        '</html>\n'
    )


def sync_all(root: Path = ROOT) -> tuple[int, int]:
    data = load_data(root / "data/more-games.json")
    selected = select_home_games(data)
    home_section = render_home_section(data)

    home_path = root / "index.html"
    raw_home = home_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw_home else "\n"
    home_text = raw_home.decode("utf-8").replace("\r\n", "\n")

    if HOME_MARKER_RE.search(home_text):
        new_home, count = HOME_MARKER_RE.subn(lambda _: home_section, home_text, count=1)
        if count != 1:
            raise RuntimeError(f"Expected 1 #more-games replacement in index.html, got {count}")
    elif FALLBACK_ANCHOR in home_text:
        new_home = home_text.replace(FALLBACK_ANCHOR, f"{home_section}\n\n        {FALLBACK_ANCHOR}", 1)
    else:
        raise RuntimeError("Missing #more-games anchor in index.html")

    if new_home != home_text:
        home_path.write_bytes(new_home.replace("\n", eol).encode("utf-8"))

    css_hash = css_version_hash(root / "assets/games-index.css")
    games_html = render_games_index_html(data, css_hash).replace("\r\n", "\n")
    out_path = root / "games/index.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(games_html.encode("utf-8"))
    return len(selected), len(data["games"])


def run_self_test() -> None:
    sample = {
        "max_home_cards": 8,
        "hard_max_home_cards": 10,
        "groups": [{"id": "g1", "title": "Group 1", "intro": "Intro"}],
        "games": [
            {
                "id": f"feat-{i}",
                "name": f"Feat {i}",
                "url": f"/feat-{i}/",
                "image": "/img.webp",
                "alt": "alt",
                "summary": "sum",
                "group": "g1",
                "added": f"2026-11-0{i+1}",
                "home_featured": True,
            }
            for i in range(5)
        ]
        + [
            {
                "id": f"new-{i}",
                "name": f"New {i}",
                "url": f"/new-{i}/",
                "image": "/img.webp",
                "alt": "alt",
                "summary": "sum",
                "group": "g1",
                "added": f"2026-12-{10+i:02d}",
                "home_featured": False,
            }
            for i in range(6)
        ],
    }
    picked = select_home_games(sample)
    picked_ids = [g["id"] for g in picked]
    assert len(picked) == 8, f"Expected 8, got {len(picked)}"
    assert picked_ids[:5] == [f"feat-{i}" for i in range(5)], picked_ids
    assert picked_ids[5:] == ["new-5", "new-4", "new-3"], picked_ids

    sec = render_home_section(sample)
    assert 'href="/games/"' in sec and "View all 11 games" in sec
    page = render_games_index_html(sample, "deadbeef00")
    assert 'name="robots" content="noindex, follow"' in page
    assert "ads-2368.js" not in page and "createAd" not in page
    for i in range(6):
        assert f'href="/new-{i}/"' in page
    print("build_more_games.py --self-test PASS")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build root #more-games and /games/ directory.")
    parser.add_argument("--self-test", action="store_true", help="Run built-in unit tests.")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return
    home_count, total_count = sync_all(ROOT)
    print(f"Built index.html#more-games ({home_count} cards) and games/index.html ({total_count} cards).")


if __name__ == "__main__":
    main()
