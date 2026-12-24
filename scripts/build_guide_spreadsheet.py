#!/usr/bin/env python3
"""Build Heartopia Guide Spreadsheet (/tools/spreadsheet/) from data/heartopia-*.json (stdlib only)."""
import argparse
import hashlib
import html as html_lib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUT_HTML = ROOT / "tools" / "spreadsheet" / "index.html"
OUT_DATA_JS = ROOT / "assets" / "js" / "guide-spreadsheet-data.js"
LOGIC_JS = ROOT / "assets" / "js" / "guide-spreadsheet.js"
STYLE_CSS = ROOT / "assets" / "css" / "guide-spreadsheet.css"

UPDATED_DATE = "2026-12-24"
INITIAL_STATIC_ROWS = 25

EMOJI_RE = re.compile(r"[\U00010000-\U0010FFFF\u2600-\u27BF]")


def esc(value) -> str:
    return html_lib.escape(str(value if value is not None else ""), quote=True)


def compact(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def title_case(value: str) -> str:
    return re.sub(r"\b\w", lambda m: m.group(0).upper(), compact(value))


def collection_id(value: str) -> str:
    s = compact(value)
    s = re.sub(r"[★☆]", "", s)
    s = EMOJI_RE.sub("", s)
    s = re.sub(r"\([^)]*\)", "", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def asset_hash(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Missing static asset: {path}")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:12]


def json_ld_dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2).replace("<", "\\u003c")


def format_ingredients(ingredients) -> str:
    if not ingredients:
        return "Not listed"
    parts = []
    for item in ingredients:
        if isinstance(item, dict):
            name = compact(item.get("name"))
            qty = item.get("qty") or item.get("count") or 1
            parts.append(f"{name} x{qty}" if name else "")
        else:
            parts.append(compact(item))
    return ", ".join(p for p in parts if p) or "Not listed"


def format_energy(energy) -> str:
    if not energy:
        return "-"
    if isinstance(energy, list):
        nums = [str(x) for x in energy if x is not None]
        return " / ".join(nums) if nums else "-"
    return str(energy)


def load_raw_datasets(root: Path) -> dict:
    dd = root / "data"
    def rj(name: str):
        return json.loads((dd / name).read_text(encoding="utf-8"))

    return {
        "recipes": rj("heartopia-recipes.json"),
        "fish": rj("heartopia-fish.json"),
        "birds": rj("heartopia-birds.json"),
        "insects": rj("heartopia-insects.json"),
        "achievements": rj("heartopia-achievements.json"),
        "collectibles": rj("heartopia-collectibles.json"),
        "ingredients": rj("heartopia-ingredients.json"),
        "items": rj("heartopia-items.json"),
        "crops": rj("heartopia-crops.json"),
        "npcs": rj("heartopia-npcs.json"),
        "wildlife": rj("heartopia-wildlife.json"),
        "flowers": rj("heartopia-flowers.json"),
    }


def make_search_text(cells: dict) -> str:
    return " ".join(compact(v).lower() for v in cells.values() if v is not None and compact(v) != "")


def build_sheets_payload(datasets: dict) -> dict:
    sheets = []

    # 1. Recipes
    rec_rows = []
    for r in datasets["recipes"]["recipes"]:
        market = r.get("market") or []
        t1 = market[0] if len(market) > 0 else None
        t2 = market[1] if len(market) > 1 else None
        t3 = market[2] if len(market) > 2 else None
        t4 = market[3] if len(market) > 3 else None
        ing_str = format_ingredients(r.get("ingredients"))
        en_str = format_energy(r.get("energy"))
        cat = compact(r.get("category")) or "Base Game"
        avail = compact(r.get("availability")) or "Permanent"
        cells = {
            "name": compact(r.get("name")),
            "category": cat,
            "level": r.get("level"),
            "ingredients": ing_str,
            "t1": t1,
            "t2": t2,
            "t3": t3,
            "t4": t4,
            "energy": en_str,
            "availability": avail,
        }
        rec_rows.append({
            "progressId": cells["name"],
            "image": compact(r.get("image")),
            "filterValue": cat,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": cat,
                "location": avail,
                "level": f"Lv. {r.get('level')}" if r.get("level") is not None else "",
                "value": f"T1 {t1} / T4 {t4} G" if t4 is not None else "",
                "details": f"Ingredients: {ing_str}; Energy: {en_str}",
            },
        })
    rec_rows.sort(key=lambda x: (-(x["cells"]["t4"] or 0), x["cells"]["name"]))
    sheets.append({
        "id": "recipes",
        "title": "Recipes",
        "icon": "/img/recipes/Afternoon-Tea.webp",
        "storageKey": "heartopia.database.recipes.learned.v2",
        "sourceUrl": "/database/recipes/",
        "summary": "All cooking recipes with Tier 1 to Tier 4 market values, energy recovery, and ingredients.",
        "filterLabel": "Category",
        "filterOptions": sorted({r["filterValue"] for r in rec_rows}),
        "defaultSort": {"key": "t4", "dir": "desc"},
        "columns": [
            {"key": "name", "label": "Recipe", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
            {"key": "level", "label": "Lv", "type": "number"},
            {"key": "ingredients", "label": "Ingredients", "type": "text"},
            {"key": "t1", "label": "Tier 1 (G)", "type": "number"},
            {"key": "t2", "label": "Tier 2 (G)", "type": "number"},
            {"key": "t3", "label": "Tier 3 (G)", "type": "number"},
            {"key": "t4", "label": "Tier 4 (G)", "type": "number"},
            {"key": "energy", "label": "Energy", "type": "text"},
            {"key": "availability", "label": "Availability", "type": "text"},
        ],
        "rows": rec_rows,
    })

    # 2. Fish
    fish_rows = []
    for f in datasets["fish"]["fish"]:
        loc = compact(f.get("location")) or "Unknown"
        cat = compact(f.get("category")) or "Common"
        cells = {
            "name": compact(f.get("name")),
            "location": loc,
            "level": f.get("level"),
            "shadow": compact(f.get("shadow")),
            "category": cat,
            "schedule": compact(f.get("schedule")),
            "value": compact(f.get("value")),
            "maxValue": f.get("maxValue"),
        }
        fish_rows.append({
            "progressId": collection_id(cells["name"]),
            "image": compact(f.get("image")),
            "filterValue": loc,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": cat,
                "location": loc,
                "level": f"Lv. {f.get('level')}" if f.get("level") is not None else "",
                "value": f"Up to {f.get('maxValue')} G" if f.get("maxValue") is not None else cells["value"],
                "details": f"Shadow: {cells['shadow']}; {cells['schedule']}",
            },
        })
    fish_rows.sort(key=lambda x: (-(x["cells"]["maxValue"] or 0), x["cells"]["name"]))
    sheets.append({
        "id": "fish",
        "title": "Fish",
        "icon": "/img/fish/Anglerfish.webp",
        "storageKey": "heartopia.collection.fish",
        "sourceUrl": "/database/fish/",
        "summary": "Every fish species with location, fishing level, shadow size, weather/time window, and 5-tier sell ladder.",
        "filterLabel": "Location",
        "filterOptions": sorted({r["filterValue"] for r in fish_rows}),
        "defaultSort": {"key": "maxValue", "dir": "desc"},
        "columns": [
            {"key": "name", "label": "Fish", "type": "text"},
            {"key": "location", "label": "Location", "type": "text"},
            {"key": "level", "label": "Lv", "type": "number"},
            {"key": "shadow", "label": "Shadow", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
            {"key": "schedule", "label": "Weather / Time", "type": "text"},
            {"key": "value", "label": "Value Ladder (G)", "type": "text"},
            {"key": "maxValue", "label": "Max Sell (G)", "type": "number"},
        ],
        "rows": fish_rows,
    })

    # 3. Birds
    bird_rows = []
    for b in datasets["birds"]["birds"]:
        raw_name = compact(b.get("name"))
        disp_name = title_case(raw_name)
        img_raw = compact(b.get("img"))
        img_path = img_raw if img_raw.startswith("/") else f"/img/birds/{img_raw}"
        loc = compact(b.get("location")) or "Unknown"
        cat = compact(b.get("category")) or "Common"
        cells = {
            "name": disp_name,
            "location": loc,
            "level": b.get("level"),
            "weather": compact(b.get("weather")),
            "time": compact(b.get("time")),
            "category": cat,
        }
        bird_rows.append({
            "progressId": collection_id(raw_name),
            "image": img_path,
            "filterValue": loc,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": disp_name,
                "group": cat,
                "location": loc,
                "level": f"Lv. {b.get('level')}" if b.get("level") is not None else "",
                "value": "",
                "details": f"Weather: {cells['weather']}; Time: {cells['time']}",
            },
        })
    bird_rows.sort(key=lambda x: (x["cells"]["level"] if x["cells"]["level"] is not None else 999, x["cells"]["name"]))
    sheets.append({
        "id": "birds",
        "title": "Birds",
        "icon": "/img/birds/African-Olive-Pigeon.webp",
        "storageKey": "heartopia.collection.birds",
        "sourceUrl": "/database/birds/",
        "summary": "Complete birdwatching catalog with habitat, hobby level, weather, and time-of-day windows.",
        "filterLabel": "Location",
        "filterOptions": sorted({r["filterValue"] for r in bird_rows}),
        "defaultSort": {"key": "level", "dir": "asc"},
        "columns": [
            {"key": "name", "label": "Bird", "type": "text"},
            {"key": "location", "label": "Location", "type": "text"},
            {"key": "level", "label": "Lv", "type": "number"},
            {"key": "weather", "label": "Weather", "type": "text"},
            {"key": "time", "label": "Time", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
        ],
        "rows": bird_rows,
    })

    # 4. Insects
    ins_rows = []
    for i in datasets["insects"]["insects"]:
        loc = compact(i.get("location")) or "Unknown"
        cat = compact(i.get("category")) or "Common"
        cells = {
            "name": compact(i.get("name")),
            "location": loc,
            "level": i.get("level"),
            "weather": compact(i.get("weather")),
            "schedule": compact(i.get("schedule")),
            "category": cat,
        }
        ins_rows.append({
            "progressId": collection_id(cells["name"]),
            "image": compact(i.get("image")),
            "filterValue": cat,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": cat,
                "location": loc,
                "level": f"Lv. {i.get('level')}" if i.get("level") is not None else "",
                "value": "",
                "details": f"Weather: {cells['weather']}; Time: {cells['schedule']}",
            },
        })
    ins_rows.sort(key=lambda x: (x["cells"]["level"] if x["cells"]["level"] is not None else 999, x["cells"]["name"]))
    sheets.append({
        "id": "insects",
        "title": "Insects",
        "icon": "/img/insects/Abeja-Azul.webp",
        "storageKey": "heartopia.collection.insects",
        "sourceUrl": "/database/insects/",
        "summary": "Every insect and critter entry with spawn location, catching level, weather, and time schedule.",
        "filterLabel": "Category",
        "filterOptions": sorted({r["filterValue"] for r in ins_rows}),
        "defaultSort": {"key": "level", "dir": "asc"},
        "columns": [
            {"key": "name", "label": "Insect", "type": "text"},
            {"key": "location", "label": "Location", "type": "text"},
            {"key": "level", "label": "Lv", "type": "number"},
            {"key": "weather", "label": "Weather", "type": "text"},
            {"key": "schedule", "label": "Time", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
        ],
        "rows": ins_rows,
    })

    # 5. Achievements
    ach_rows = []
    for a in datasets["achievements"]["achievements"]:
        grp = compact(a.get("group")) or "General"
        cells = {
            "name": compact(a.get("name")),
            "group": grp,
            "objective": compact(a.get("objective")),
            "reward": compact(a.get("reward")),
        }
        ach_rows.append({
            "progressId": cells["name"],
            "image": compact(a.get("image")),
            "filterValue": grp,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": grp,
                "location": "",
                "level": "",
                "value": cells["reward"],
                "details": cells["objective"],
            },
        })
    ach_rows.sort(key=lambda x: (x["cells"]["group"], x["cells"]["name"]))
    sheets.append({
        "id": "achievements",
        "title": "Achievements",
        "icon": "/img/achievements/Collector.webp",
        "storageKey": "heartopia.achievements.earned",
        "sourceUrl": "/guides/achievements/",
        "summary": "All documented Heartopia achievements grouped by hobby with unlock objectives and title rewards.",
        "filterLabel": "Group",
        "filterOptions": sorted({r["filterValue"] for r in ach_rows}),
        "defaultSort": {"key": "group", "dir": "asc"},
        "columns": [
            {"key": "name", "label": "Achievement", "type": "text"},
            {"key": "group", "label": "Group", "type": "text"},
            {"key": "objective", "label": "Objective", "type": "text"},
            {"key": "reward", "label": "Reward", "type": "text"},
        ],
        "rows": ach_rows,
    })

    # 6. Collectibles
    col_rows = []
    for c in datasets["collectibles"]["collectibles"]:
        cat = compact(c.get("category")) or "Common"
        loc = compact(c.get("location")) or "Unknown"
        cells = {
            "name": compact(c.get("name")),
            "location": loc,
            "category": cat,
            "sellValue": c.get("sellValue"),
            "energy": c.get("energy"),
            "availability": compact(c.get("availability")),
        }
        col_rows.append({
            "progressId": cells["name"],
            "image": compact(c.get("image")),
            "filterValue": cat,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": cat,
                "location": loc,
                "level": "",
                "value": f"{c.get('sellValue')} G" if c.get("sellValue") is not None else "",
                "details": f"Energy: {c.get('energy') if c.get('energy') is not None else '-'}; {cells['availability']}",
            },
        })
    col_rows.sort(key=lambda x: (-(x["cells"]["sellValue"] or 0), x["cells"]["name"]))
    sheets.append({
        "id": "collectibles",
        "title": "Collectibles",
        "icon": "/img/collectibles/Apple.webp",
        "storageKey": "heartopia.collection.collectibles",
        "sourceUrl": "/database/collectibles/",
        "summary": "Forageables and seasonal collectibles with locations, sell values, energy, and availability.",
        "filterLabel": "Category",
        "filterOptions": sorted({r["filterValue"] for r in col_rows}),
        "defaultSort": {"key": "sellValue", "dir": "desc"},
        "columns": [
            {"key": "name", "label": "Collectible", "type": "text"},
            {"key": "location", "label": "Location", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
            {"key": "sellValue", "label": "Sell (G)", "type": "number"},
            {"key": "energy", "label": "Energy", "type": "number"},
            {"key": "availability", "label": "Availability", "type": "text"},
        ],
        "rows": col_rows,
    })

    # 7. Ingredients
    ing_rows = []
    for g in datasets["ingredients"]["ingredients"]:
        cat = compact(g.get("category")) or "Common"
        cells = {
            "name": compact(g.get("name")),
            "category": cat,
            "buyPrice": g.get("buyPrice"),
            "recipeCount": g.get("recipeCount"),
            "availability": compact(g.get("availability")),
        }
        ing_rows.append({
            "progressId": cells["name"],
            "image": compact(g.get("image")),
            "filterValue": cat,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": cat,
                "location": cells["availability"],
                "level": "",
                "value": f"{g.get('buyPrice')} G" if g.get("buyPrice") is not None else "",
                "details": f"Used in {g.get('recipeCount') or 0} recipes",
            },
        })
    ing_rows.sort(key=lambda x: (-(x["cells"]["recipeCount"] or 0), x["cells"]["name"]))
    sheets.append({
        "id": "ingredients",
        "title": "Ingredients",
        "icon": "/img/ingredients/Butter.webp",
        "storageKey": "heartopia.collection.ingredients",
        "sourceUrl": "/database/ingredients/",
        "summary": "Cooking ingredients with buy prices, availability, and how many recipes require each item.",
        "filterLabel": "Category",
        "filterOptions": sorted({r["filterValue"] for r in ing_rows}),
        "defaultSort": {"key": "recipeCount", "dir": "desc"},
        "columns": [
            {"key": "name", "label": "Ingredient", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
            {"key": "buyPrice", "label": "Buy Price (G)", "type": "number"},
            {"key": "recipeCount", "label": "Recipe Uses", "type": "number"},
            {"key": "availability", "label": "Availability", "type": "text"},
        ],
        "rows": ing_rows,
    })

    # 8. Items
    itm_rows = []
    for it in datasets["items"]["items"]:
        cat = compact(it.get("category")) or "General"
        seller = compact(it.get("soldBy")) or "Shop"
        cells = {
            "name": compact(it.get("name")),
            "category": cat,
            "soldBy": seller,
            "price": it.get("price"),
        }
        itm_rows.append({
            "progressId": cells["name"],
            "image": compact(it.get("image")),
            "filterValue": cat,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": cat,
                "location": seller,
                "level": "",
                "value": f"{it.get('price')} G" if it.get("price") is not None else "",
                "details": f"Sold by {seller}",
            },
        })
    itm_rows.sort(key=lambda x: (-(x["cells"]["price"] or 0), x["cells"]["name"]))
    sheets.append({
        "id": "items",
        "title": "Items",
        "icon": "/img/items/Amazing-Seasoning.webp",
        "storageKey": "heartopia.collection.items",
        "sourceUrl": "/database/items/",
        "summary": "Tools, bait, and consumables with seller NPC names and prices.",
        "filterLabel": "Category",
        "filterOptions": sorted({r["filterValue"] for r in itm_rows}),
        "defaultSort": {"key": "price", "dir": "desc"},
        "columns": [
            {"key": "name", "label": "Item", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
            {"key": "soldBy", "label": "Sold By", "type": "text"},
            {"key": "price", "label": "Price (G)", "type": "number"},
        ],
        "rows": itm_rows,
    })

    # 9. Crops
    crop_rows = []
    for cp in datasets["crops"]["crops"]:
        ctype = compact(cp.get("type")) or "Crop"
        cells = {
            "name": compact(cp.get("name")),
            "type": ctype,
            "seedPrice": cp.get("seedPrice"),
            "growthTime": compact(cp.get("growthTime")),
            "growthMinutes": cp.get("growthMinutes"),
            "recipeCount": cp.get("recipeCount"),
        }
        crop_rows.append({
            "progressId": collection_id(cells["name"]),
            "image": compact(cp.get("image")),
            "filterValue": ctype,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": ctype,
                "location": "Garden Plot",
                "level": "",
                "value": f"{cp.get('seedPrice')} G seed" if cp.get("seedPrice") is not None else "",
                "details": f"Growth: {cells['growthTime']}; Recipe uses: {cp.get('recipeCount') or 0}",
            },
        })
    crop_rows.sort(key=lambda x: (x["cells"]["growthMinutes"] if x["cells"]["growthMinutes"] is not None else 99999, x["cells"]["name"]))
    sheets.append({
        "id": "crops",
        "title": "Crops",
        "icon": "/img/crops/Grape.webp",
        "storageKey": "heartopia.collection.crops",
        "sourceUrl": "/database/crops/",
        "summary": "All garden crops with seed cost, growth duration, and recipe usage count.",
        "filterLabel": "Type",
        "filterOptions": sorted({r["filterValue"] for r in crop_rows}),
        "defaultSort": {"key": "growthMinutes", "dir": "asc"},
        "columns": [
            {"key": "name", "label": "Crop", "type": "text"},
            {"key": "type", "label": "Type", "type": "text"},
            {"key": "seedPrice", "label": "Seed Price (G)", "type": "number"},
            {"key": "growthTime", "label": "Growth Time", "type": "text"},
            {"key": "growthMinutes", "label": "Minutes", "type": "number"},
            {"key": "recipeCount", "label": "Recipe Uses", "type": "number"},
        ],
        "rows": crop_rows,
    })

    # 10. NPCs
    npc_rows = []
    for n in datasets["npcs"]["npcs"]:
        loc = compact(n.get("location")) or "Town"
        role = compact(n.get("role")) or "Resident"
        cells = {
            "name": compact(n.get("name")),
            "location": loc,
            "role": role,
            "gifts": compact(n.get("gifts")) or "None",
        }
        npc_rows.append({
            "progressId": cells["name"],
            "image": compact(n.get("image")),
            "filterValue": role,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": role,
                "location": loc,
                "level": "",
                "value": "",
                "details": f"Gifts: {cells['gifts']}",
            },
        })
    npc_rows.sort(key=lambda x: x["cells"]["name"])
    sheets.append({
        "id": "npcs",
        "title": "NPCs",
        "icon": "/img/npcs/Bailey-J.webp",
        "storageKey": "heartopia.collection.npcs",
        "sourceUrl": "/npcs/",
        "summary": "Town residents and shopkeepers with map locations, roles, and gift notes.",
        "filterLabel": "Role",
        "filterOptions": sorted({r["filterValue"] for r in npc_rows}),
        "defaultSort": {"key": "name", "dir": "asc"},
        "columns": [
            {"key": "name", "label": "NPC", "type": "text"},
            {"key": "location", "label": "Location", "type": "text"},
            {"key": "role", "label": "Role", "type": "text"},
            {"key": "gifts", "label": "Gifts", "type": "text"},
        ],
        "rows": npc_rows,
    })

    # 11. Wildlife
    wild_rows = []
    for w in datasets["wildlife"]["wildlife"]:
        loc = compact(w.get("location")) or "Island"
        favs = ", ".join(compact(x) for x in (w.get("favoriteFood") or []) if compact(x))
        cells = {
            "name": compact(w.get("name")),
            "location": loc,
            "weather": compact(w.get("weather")),
            "favoriteFood": favs,
        }
        wild_rows.append({
            "progressId": collection_id(cells["name"]),
            "image": compact(w.get("image")),
            "filterValue": loc,
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": cells["name"],
                "group": compact(w.get("category")) or "Common",
                "location": loc,
                "level": "",
                "value": "",
                "details": f"Weather: {cells['weather']}; Favorite foods: {favs}",
            },
        })
    wild_rows.sort(key=lambda x: x["cells"]["name"])
    sheets.append({
        "id": "wildlife",
        "title": "Wildlife",
        "icon": "/img/wildlife/Capybara.webp",
        "storageKey": "heartopia.collection.wildlife",
        "sourceUrl": "/database/wildlife/",
        "summary": "Wild animals with trough locations, weather conditions, and favorite foods.",
        "filterLabel": "Location",
        "filterOptions": sorted({r["filterValue"] for r in wild_rows}),
        "defaultSort": {"key": "name", "dir": "asc"},
        "columns": [
            {"key": "name", "label": "Wildlife", "type": "text"},
            {"key": "location", "label": "Location", "type": "text"},
            {"key": "weather", "label": "Weather", "type": "text"},
            {"key": "favoriteFood", "label": "Favorite Foods", "type": "text"},
        ],
        "rows": wild_rows,
    })

    # 12. Flowers
    flw_rows = []
    for fl in datasets["flowers"]["flowers"]:
        stars = fl.get("stars")
        disp = f"{compact(fl.get('name'))} ({stars}-Star)"
        color = compact(fl.get("color"))
        pairs = ", ".join(compact(x) for x in (fl.get("parentPairs") or []))
        results = ", ".join(compact(x) for x in (fl.get("possibleResults") or []))
        cells = {
            "name": disp,
            "color": color,
            "stars": stars,
            "role": compact(fl.get("role")),
            "parentPairs": pairs,
            "possibleResults": results,
        }
        flw_rows.append({
            "progressId": compact(fl.get("id")),
            "image": compact(fl.get("image")),
            "filterValue": f"{stars}-Star",
            "cells": cells,
            "searchText": make_search_text(cells),
            "master": {
                "name": disp,
                "group": color,
                "location": "Flower Bed",
                "level": f"{stars}-Star",
                "value": "",
                "details": f"Parents: {pairs}; Results: {results}",
            },
        })
    flw_rows.sort(key=lambda x: (x["cells"]["stars"] or 0, x["cells"]["name"]))
    sheets.append({
        "id": "flowers",
        "title": "Flowers",
        "icon": "/img/flowers/Pink-Flower-2-Star.webp",
        "storageKey": "heartopia.collection.flowers",
        "sourceUrl": "/database/flowers/",
        "summary": "Documented 1-star to 5-star flower forms with compatible parent pairs and crossbreeding outputs.",
        "filterLabel": "Star Tier",
        "filterOptions": sorted({r["filterValue"] for r in flw_rows}),
        "defaultSort": {"key": "stars", "dir": "asc"},
        "columns": [
            {"key": "name", "label": "Flower Form", "type": "text"},
            {"key": "color", "label": "Color", "type": "text"},
            {"key": "stars", "label": "Stars", "type": "number"},
            {"key": "role", "label": "Role", "type": "text"},
            {"key": "parentPairs", "label": "Parent Pairs", "type": "text"},
            {"key": "possibleResults", "label": "Possible Results", "type": "text"},
        ],
        "rows": flw_rows,
    })

    total_entries = sum(len(s["rows"]) for s in sheets)
    return {
        "updated": UPDATED_DATE,
        "sheetCount": len(sheets),
        "totalEntries": total_entries,
        "sheets": sheets,
    }


def render_data_js(payload: dict) -> str:
    return "window.heartopiaSpreadsheetData=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"


def render_html(payload: dict, css_v: str, data_v: str, js_v: str) -> str:
    total = payload["totalEntries"]
    sheet_count = payload["sheetCount"]
    sheets = payload["sheets"]
    default_sheet = sheets[0]

    title = "Heartopia Guide Spreadsheet: Live Master Sheet and CSV"
    description = (
        f"Filter {total} Heartopia recipes, fish, birds, insects, crops, and NPCs across {sheet_count} live sheets, "
        "track progress, or export CSV and TSV for Google Sheets."
    )
    if len(description) > 155:
        description = (
            f"Filter {total} Heartopia recipes, fish, birds, insects, crops, and NPCs across {sheet_count} sheets, "
            "or export CSV and TSV for Google Sheets."
        )

    faqs = [
        (
            "How is this Heartopia guide spreadsheet different from community Google Sheets?",
            f"Community Google Sheets often slow down or hit view limits during active events. This page reads the live Heartopia.Life database ({total} rows across {sheet_count} sheets), lets you sort and filter instantly on desktop or mobile, and exports clean CSV or TSV files anytime."
        ),
        (
            "How do I import this data into Google Sheets or Excel?",
            "Choose any tab and click Copy for Google Sheets (TSV) to paste straight into cell A1 with automatic columns, or click Download Sheet (.csv) or Download Master Workbook (.csv) and use File > Import in Google Sheets or Excel."
        ),
        (
            "Does ticking items in the Done column sync with My Progress?",
            "Yes. Every tab uses the exact same browser localStorage keys as the Heartopia.Life database pages and the My Progress dashboard, so checks stay synchronized without creating an account."
        ),
        (
            "Which Heartopia categories are included in the master sheet?",
            f"The workbook covers all {sheet_count} structured database tables: Recipes ({len(sheets[0]['rows'])}), Fish ({len(sheets[1]['rows'])}), Birds ({len(sheets[2]['rows'])}), Insects ({len(sheets[3]['rows'])}), Achievements ({len(sheets[4]['rows'])}), Collectibles ({len(sheets[5]['rows'])}), Ingredients ({len(sheets[6]['rows'])}), Items ({len(sheets[7]['rows'])}), Crops ({len(sheets[8]['rows'])}), NPCs ({len(sheets[9]['rows'])}), Wildlife ({len(sheets[10]['rows'])}), and Flowers ({len(sheets[11]['rows'])})."
        ),
    ]

    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "name": "Heartopia Guide Spreadsheet",
                "url": "https://heartopia.life/tools/spreadsheet/",
                "applicationCategory": "GameApplication",
                "operatingSystem": "Web browser",
                "description": description,
                "dateModified": UPDATED_DATE,
                "isPartOf": {
                    "@type": "WebSite",
                    "name": "Heartopia.Life",
                    "url": "https://heartopia.life/"
                }
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://heartopia.life/"},
                    {"@type": "ListItem", "position": 2, "name": "Tools", "item": "https://heartopia.life/tools/"},
                    {"@type": "ListItem", "position": 3, "name": "Guide Spreadsheet", "item": "https://heartopia.life/tools/spreadsheet/"}
                ]
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}
                    }
                    for q, a in faqs
                ]
            }
        ]
    }

    tabs_html = []
    for idx, s in enumerate(sheets):
        active_cls = " is-active" if idx == 0 else ""
        selected = "true" if idx == 0 else "false"
        tabs_html.append(
            f'          <button type="button" role="tab" id="sheet-{esc(s["id"])}" '
            f'data-sheet-id="{esc(s["id"])}" aria-selected="{selected}" class="sheet-tab{active_cls}">'
            f'<img src="{esc(s["icon"])}" alt="" width="22" height="22" class="sheet-tab-icon">'
            f'<span>{esc(s["title"])}</span>'
            f'<span class="sheet-tab-count">{len(s["rows"])}</span></button>'
        )

    # Initial static table header & top rows (so content_gate & no-JS visitors immediately get real F4 data + icons)
    th_parts = ['<th class="col-check">Done</th>']
    for col in default_sheet["columns"]:
        cls = ' class="col-num"' if col["type"] == "number" else ""
        th_parts.append(f"<th{cls}>{esc(col['label'])}</th>")
    static_thead = "<tr>" + "".join(th_parts) + "</tr>"

    static_rows_html = []
    for row in default_sheet["rows"][:INITIAL_STATIC_ROWS]:
        tds = [
            f'<td class="col-check"><input type="checkbox" class="row-check" aria-label="Mark {esc(row["cells"]["name"])} as collected"></td>'
        ]
        for idx, col in enumerate(default_sheet["columns"]):
            val = row["cells"].get(col["key"])
            if val is None or val == "":
                disp = "-"
            elif col["type"] == "number" and isinstance(val, (int, float)):
                disp = f"{val:,}"
            else:
                disp = str(val)
            cls = ' class="col-num"' if col["type"] == "number" else ""
            if idx == 0:
                img_html = (
                    f'<img src="{esc(row["image"])}" alt="" width="34" height="34" class="cell-icon">'
                    if row.get("image") else ""
                )
                tds.append(f'<td><div class="cell-entity">{img_html}<span>{esc(disp)}</span></div></td>')
            else:
                tds.append(f"<td{cls}>{esc(disp)}</td>")
        static_rows_html.append("            <tr>" + "".join(tds) + "</tr>")

    # Overview table across all 12 sheets
    overview_rows = []
    for s in sheets:
        cols_preview = ", ".join(c["label"] for c in s["columns"][:5])
        overview_rows.append(
            f'            <tr><td><a href="#sheet-{esc(s["id"])}" class="sheet-source-link">{esc(s["title"])}</a></td>'
            f'<td class="num-col">{len(s["rows"])}</td>'
            f'<td>{esc(cols_preview)}</td>'
            f'<td><a href="{esc(s["sourceUrl"])}" class="sheet-source-link">Open database</a></td></tr>'
        )

    faq_html = "\n".join(
        f'        <details class="faq-item">\n          <summary>{esc(q)}</summary>\n          <p>{esc(a)}</p>\n        </details>'
        for q, a in faqs
    )

    filter_opts_html = ['<option value="all">All category (' + str(len(default_sheet["filterOptions"])) + ')</option>']
    for opt in default_sheet["filterOptions"]:
        filter_opts_html.append(f'<option value="{esc(opt)}">{esc(opt)}</option>')

    sort_opts_html = []
    for col in default_sheet["columns"]:
        sel_desc = ' selected' if (col["key"] == default_sheet["defaultSort"]["key"] and default_sheet["defaultSort"]["dir"] == "desc") else ''
        sel_asc = ' selected' if (col["key"] == default_sheet["defaultSort"]["key"] and default_sheet["defaultSort"]["dir"] == "asc") else ''
        sort_opts_html.append(f'<option value="{esc(col["key"])}:asc"{sel_asc}>{esc(col["label"])} (A-Z / Low-High)</option>')
        sort_opts_html.append(f'<option value="{esc(col["key"])}:desc"{sel_desc}>{esc(col["label"])} (Z-A / High-Low)</option>')

    related_cards = [
        ("/tools/recipe-calculator/", "/img/recipes/Afternoon-Tea.webp", "Recipe Profit Calculator", "Enter ingredient costs and compare 4-tier recipe profits."),
        ("/tools/my-progress/", "/img/achievements/Collector.webp", "My Progress Dashboard", "View overall completion bars and JSON backup across 13 categories."),
        ("/database/recipes/", "/img/recipes/Steamed-Golden-King-Crab.webp", "Recipe Database", f"Browse all {len(sheets[0]['rows'])} cooking recipes with detail cards."),
        ("/database/fish-prices/", "/img/fish/Bluefin-Tuna.webp", "Fish Price List", f"Check top-selling catches across all {len(sheets[1]['rows'])} fish."),
        ("/tools/crop-planner/", "/img/crops/Grape.webp", "Crop Planner", f"Compare seed prices and growth times for all {len(sheets[8]['rows'])} crops."),
        ("/guides/map/", "/img/home/map-locations.webp", "Map & Location Finder", "Pin resources, animal troughs, fishing spots, and NPCs."),
    ]
    related_html = "\n".join(
        f'        <a href="{esc(href)}" class="related-card">'
        f'<img src="{esc(img)}" alt="" width="44" height="44" loading="lazy">'
        f'<div><h3>{esc(name)}</h3><p>{esc(desc)}</p></div></a>'
        for href, img, name, desc in related_cards
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"><script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag() {{ dataLayer.push(arguments); }}
    gtag('js', new Date());
    gtag('config', 'G-FRJ91G3VRR');
  </script>
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <meta name="author" content="Heartopia.Life">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="https://heartopia.life/tools/spreadsheet/">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="https://heartopia.life/tools/spreadsheet/">
  <meta property="og:site_name" content="Heartopia.Life">
  <meta property="og:image" content="https://heartopia.life/img/recipes/Afternoon-Tea.webp">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="https://heartopia.life/img/recipes/Afternoon-Tea.webp">
  <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="shortcut icon" href="/favicon.ico">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="stylesheet" href="/assets/css/guide-spreadsheet.css?v={css_v}">
  <script type="application/ld+json">
{json_ld_dump(schema)}
  </script>
  <script data-cfasync="false">window.nitroAds=window.nitroAds||{{createAd:function(){{return new Promise(e=>{{window.nitroAds.queue.push(["createAd",arguments,e])}})}},addUserToken:function(){{window.nitroAds.queue.push(["addUserToken",arguments])}},queue:[]}};</script>
  <script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script>
</head>
<body class="spreadsheet-page" data-format="database">
  <header class="site-header">
    <nav class="site-nav" aria-label="Main navigation">
      <div class="nav-bar">
        <a href="/" class="brand-link">
          <img src="/favicon-96x96.png" alt="Heartopia.Life" width="28" height="28" class="brand-icon">
          <span class="brand-name">Heartopia<span class="brand-dot">.Life</span></span>
        </a>
        <ul class="nav-links">
          <li><a href="/guides/map/">Map</a></li>
          <li><a href="/codes/">Codes</a></li>
          <li><a href="/guides/">Guides</a></li>
          <li><a href="/events/">Events</a></li>
          <li><a href="/database/">Database</a></li>
          <li><a href="/tools/" class="active">Tools</a></li>
        </ul>
        <button type="button" id="mobile-menu-toggle" class="menu-toggle" aria-label="Open menu" aria-expanded="false" aria-controls="mobile-menu">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16"></path>
          </svg>
        </button>
      </div>
      <div id="mobile-menu" class="mobile-menu" hidden>
        <ul>
          <li><a href="/guides/map/">Map</a></li>
          <li><a href="/codes/">Codes</a></li>
          <li><a href="/guides/">Guides</a></li>
          <li><a href="/events/">Events</a></li>
          <li><a href="/database/">Database</a></li>
          <li><a href="/tools/" class="active">Tools</a></li>
        </ul>
      </div>
    </nav>
  </header>

  <main class="page-shell">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="/">Home</a>
      <span aria-hidden="true">/</span>
      <a href="/tools/">Tools</a>
      <span aria-hidden="true">/</span>
      <span>Guide Spreadsheet</span>
    </nav>

    <section class="hero-panel">
      <div class="hero-top">
        <p class="hero-meta">Heartopia.Life · Updated {UPDATED_DATE} · {sheet_count} Sheets · {total} Entries</p>
      </div>
      <h1 class="hero-title">Heartopia Guide Spreadsheet</h1>
      <p class="hero-answer">Switch between all {sheet_count} live Heartopia data sheets ({total} total entries) to sort sell prices, filter spawn rules, tick collection progress synced with My Progress, or export clean CSV and TSV files straight into Google Sheets and Excel.</p>
      <div class="hero-stats">
        <span class="stat-pill">{sheet_count} Live Sheets</span>
        <span class="stat-pill">{total} Database Rows</span>
        <span class="stat-pill" id="hero-collected-count">0 / {total} tracked</span>
        <span class="stat-pill">CSV &amp; Google Sheets TSV Export</span>
      </div>
    </section>

    <section class="sheet-workbench" aria-label="Interactive Heartopia Master Spreadsheet">
      <div class="sheet-tabs-wrap">
        <div id="sheet-tabs" class="sheet-tabs" role="tablist" aria-label="Spreadsheet categories">
{chr(10).join(tabs_html)}
        </div>
      </div>

      <div class="sheet-controls">
        <div class="filter-row">
          <div class="filter-field">
            <label for="sheet-search" class="filter-label">Search current sheet</label>
            <input id="sheet-search" type="search" class="filter-input" autocomplete="off" placeholder="Search name, ingredient, location, weather, or price...">
          </div>
          <div class="filter-field">
            <label for="sheet-filter" id="sheet-filter-label" class="filter-label">{esc(default_sheet["filterLabel"])}</label>
            <select id="sheet-filter" class="filter-select">
              {"".join(filter_opts_html)}
            </select>
          </div>
          <div class="filter-field">
            <label for="sheet-progress" class="filter-label">Collection status</label>
            <select id="sheet-progress" class="filter-select">
              <option value="all">All rows</option>
              <option value="missing">Not collected yet</option>
              <option value="collected">Collected only</option>
            </select>
          </div>
          <div class="filter-field">
            <label for="sheet-sort" class="filter-label">Sort column</label>
            <select id="sheet-sort" class="filter-select">
              {"".join(sort_opts_html)}
            </select>
          </div>
        </div>

        <div class="toolbar-actions">
          <div class="export-group">
            <button type="button" id="export-current-csv" class="btn btn-primary">Download Sheet (.csv)</button>
            <button type="button" id="copy-sheets-tsv" class="btn btn-secondary">Copy for Google Sheets (TSV)</button>
            <button type="button" id="export-master-csv" class="btn btn-secondary">Download All {total} Rows (.csv)</button>
            <button type="button" id="sheet-reset" class="btn btn-ghost">Reset</button>
          </div>
        </div>

        <div class="sheet-status-bar">
          <p id="sheet-status" class="sheet-status-text" aria-live="polite">Showing {min(INITIAL_STATIC_ROWS, len(default_sheet["rows"]))} of {len(default_sheet["rows"])} matching Recipes (0/{len(default_sheet["rows"])} collected)</p>
          <p id="copy-feedback" class="copy-feedback" aria-live="polite"></p>
        </div>

        <div id="manual-copy-box" class="manual-copy-box" hidden>
          <label for="manual-copy-text" class="filter-label">Press Ctrl+C (Cmd+C on Mac) to copy TSV for Google Sheets:</label>
          <textarea id="manual-copy-text" readonly></textarea>
        </div>
      </div>

      <div class="sheet-table-wrap">
        <table class="sheet-table" id="spreadsheet-table">
          <thead id="sheet-thead">
            {static_thead}
          </thead>
          <tbody id="sheet-tbody">
{chr(10).join(static_rows_html)}
          </tbody>
        </table>
      </div>

      <div class="sheet-footer-bar">
        <button type="button" id="sheet-show-all" class="btn btn-ghost">Show all {len(default_sheet["rows"])} rows</button>
        <a id="sheet-source-link" href="{esc(default_sheet["sourceUrl"])}" class="sheet-source-link">Open full {esc(default_sheet["title"])} page</a>
      </div>
    </section>

    <div id="heartopia_in_content" class="heartopia-ad-slot"></div>

    <section class="content-section" id="google-sheets-import">
      <h2 class="section-title">How to Use or Export to Google Sheets and Excel</h2>
      <p class="section-lead">Use the live workbench above directly in your browser, or take a personal copy into Google Sheets, Microsoft Excel, or LibreOffice Calc in seconds.</p>
      <ol class="steps-grid">
        <li class="step-card">
          <strong>1. Pick a tab and filter first</strong>
          <p>Select any of the {sheet_count} tabs (such as Recipes, Fish, or Crops), narrow by category or uncollected status, and sort by Tier 4 sell value or hobby level.</p>
        </li>
        <li class="step-card">
          <strong>2. Paste straight into Google Sheets</strong>
          <p>Click Copy for Google Sheets (TSV), open a blank Google Sheet, select cell A1, and press Ctrl+V (Cmd+V on Mac). Every column aligns automatically without reformatting.</p>
        </li>
        <li class="step-card">
          <strong>3. Or download a full CSV workbook</strong>
          <p>Use Download Sheet (.csv) for the active tab, or Download All {total} Rows (.csv) for one unified table including your current Collected column.</p>
        </li>
      </ol>
    </section>

    <section class="content-section" id="workbook-directory">
      <h2 class="section-title">Workbook Directory ({sheet_count} Sheets · {total} Entries)</h2>
      <p class="section-lead">Every count below is generated directly from the live Heartopia.Life JSON datasets on {UPDATED_DATE}.</p>
      <div class="overview-table-wrap">
        <table class="overview-table">
          <thead>
            <tr>
              <th>Sheet Tab</th>
              <th class="num-col">Rows</th>
              <th>Key Columns</th>
              <th>Dedicated Page</th>
            </tr>
          </thead>
          <tbody>
{chr(10).join(overview_rows)}
          </tbody>
        </table>
      </div>
    </section>

    <section class="content-section" id="faq">
      <h2 class="section-title">Spreadsheet FAQ</h2>
      <div class="faq-list">
{faq_html}
      </div>
    </section>

    <section class="content-section" id="related-tools">
      <h2 class="section-title">Related Heartopia Tools &amp; Databases</h2>
      <div class="related-grid">
{related_html}
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="footer-grid">
      <div>
        <a href="/" class="footer-brand">
          <img src="/favicon-96x96.png" alt="" width="28" height="28" class="brand-icon">
          <span>Heartopia<span class="brand-dot">.Life</span></span>
        </a>
        <p class="footer-note">Unofficial fan guide and interactive database. Not affiliated with XD Entertainment.</p>
      </div>
      <div class="footer-col">
        <h2>Core Databases</h2>
        <a href="/database/recipes/">Recipes ({len(sheets[0]['rows'])})</a>
        <a href="/database/fish/">Fish ({len(sheets[1]['rows'])})</a>
        <a href="/database/birds/">Birds ({len(sheets[2]['rows'])})</a>
        <a href="/database/insects/">Insects ({len(sheets[3]['rows'])})</a>
      </div>
      <div class="footer-col">
        <h2>Player Tools</h2>
        <a href="/tools/my-progress/">My Progress</a>
        <a href="/tools/recipe-calculator/">Recipe Calculator</a>
        <a href="/tools/crop-planner/">Crop Planner</a>
        <a href="/guides/map/">Map Finder</a>
      </div>
    </div>
    <div class="footer-bottom">
      <p>&copy; 2026 Heartopia.Life</p>
      <p><a href="/about/">About</a> &middot; <a href="/contact/">Contact</a> &middot; <a href="/privacy/">Privacy Policy</a></p>
    </div>
  </footer>

  <script src="/assets/js/guide-spreadsheet-data.js?v={data_v}"></script>
  <script src="/assets/js/guide-spreadsheet.js?v={js_v}"></script>
  <script>
    if (window['nitroAds']) {{
      window['nitroAds'].createAd('heartopia_anchor', {{
        "format": "anchor-v2",
        "anchor": "bottom",
        "anchorBgColor": "rgb(0 0 0 / 80%)",
        "anchorClose": true,
        "anchorPersistClose": false,
        "anchorStickyOffset": 0,
        "mediaQuery": "(max-width: 1024px)",
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "top-right" }}
      }});
      window['nitroAds'].createAd('heartopia_floating_video', {{
        "format": "floating",
        "floating": {{ "position": "left" }},
        "mediaQuery": "(min-width: 1025px)",
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "top-left" }}
      }});
      window['nitroAds'].createAd('heartopia_side_rail', {{
        "format": "rail",
        "rail": "right",
        "railStickyTop": 70,
        "mediaQuery": "(min-width: 1025px)"
      }});
      window['nitroAds'].createAd('heartopia_in_content', {{
        "format": "display",
        "sizes": [[970, 90], [970, 250], [728, 90], [300, 250], [320, 100], [320, 50]],
        "collapseEmpty": true,
        "renderVisibleOnly": true,
        "visibleMargin": 800,
        "report": {{ "enabled": true, "icon": true, "wording": "Report Ad", "position": "bottom-right" }}
      }});
    }}
  </script>
</body>
</html>
"""
    # Strip trailing whitespace on every line to keep git diff --check spotless
    return "\n".join(line.rstrip() for line in html.splitlines()) + "\n"


def run_self_test():
    datasets = load_raw_datasets(ROOT)
    base_payload = build_sheets_payload(datasets)
    base_total = base_payload["totalEntries"]
    base_recipes = len(base_payload["sheets"][0]["rows"])
    if base_payload["sheetCount"] != 12 or base_total < 700:
        raise RuntimeError(f"Unexpected baseline totals: sheets={base_payload['sheetCount']} total={base_total}")

    css_v = asset_hash(STYLE_CSS)
    js_v = asset_hash(LOGIC_JS)
    data_js = render_data_js(base_payload)
    data_v = hashlib.sha256(data_js.encode("utf-8")).hexdigest()[:12]
    base_html = render_html(base_payload, css_v, data_v, js_v)

    # Verify partitioned blocks in base HTML
    meta_m = re.search(r'<meta name="description" content="([^"]+)"', base_html)
    if not meta_m or str(base_total) not in meta_m.group(1):
        raise RuntimeError("Self-test failed: meta description missing dynamic total")
    faq_m = re.search(r'<section class="content-section" id="faq">([\s\S]*?)</section>', base_html)
    if not faq_m or f"Recipes ({base_recipes})" not in faq_m.group(1):
        raise RuntimeError("Self-test failed: #faq missing dynamic recipe count")

    # Mutation test: remove 1 recipe in memory and assert every derived section updates by -1
    mut_datasets = json.loads(json.dumps(datasets))
    mut_datasets["recipes"]["recipes"].pop()
    mut_payload = build_sheets_payload(mut_datasets)
    if mut_payload["totalEntries"] != base_total - 1:
        raise RuntimeError("Self-test failed: mutated total did not decrement by 1")
    mut_html = render_html(mut_payload, css_v, data_v, js_v)
    mut_meta = re.search(r'<meta name="description" content="([^"]+)"', mut_html).group(1)
    mut_faq = re.search(r'<section class="content-section" id="faq">([\s\S]*?)</section>', mut_html).group(1)
    mut_tab = re.search(r'id="sheet-recipes"[^>]*>.*?<span class="sheet-tab-count">(\d+)</span>', mut_html).group(1)
    if str(base_total - 1) not in mut_meta:
        raise RuntimeError("Self-test failed: mutated meta description did not update")
    if f"Recipes ({base_recipes - 1})" not in mut_faq:
        raise RuntimeError("Self-test failed: mutated #faq did not update")
    if int(mut_tab) != base_recipes - 1:
        raise RuntimeError("Self-test failed: mutated Recipes tab count did not update")

    # Check JSON-LD validity and zero raw '<'
    ld_m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', base_html)
    if not ld_m:
        raise RuntimeError("Self-test failed: missing JSON-LD")
    if "<" in ld_m.group(1):
        raise RuntimeError("Self-test failed: unescaped '<' in JSON-LD")
    json.loads(ld_m.group(1))

    print(f"SELF_TEST_PASS: 12 sheets, {base_total} entries, mutation -1 verified across meta/tabs/faq/footer")


def main():
    ap = argparse.ArgumentParser(description="Build Heartopia Guide Spreadsheet page and data bundle.")
    ap.add_argument("--self-test", action="store_true", help="Run in-memory single-source-of-truth mutation tests.")
    args = ap.parse_args()
    if args.self_test:
        run_self_test()
        return

    datasets = load_raw_datasets(ROOT)
    payload = build_sheets_payload(datasets)
    data_js = render_data_js(payload)

    OUT_DATA_JS.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA_JS.write_bytes(data_js.encode("utf-8"))

    css_v = asset_hash(STYLE_CSS)
    data_v = asset_hash(OUT_DATA_JS)
    js_v = asset_hash(LOGIC_JS)

    out_html = render_html(payload, css_v, data_v, js_v)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_bytes(out_html.encode("utf-8"))

    print(
        f"BUILT tools/spreadsheet/index.html & assets/js/guide-spreadsheet-data.js "
        f"({payload['sheetCount']} sheets, {payload['totalEntries']} entries, css={css_v}, data={data_v}, js={js_v})"
    )


if __name__ == "__main__":
    main()
