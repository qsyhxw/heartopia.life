#!/usr/bin/env python3
"""Build Spanish Heartopia hub (/es/) and download/platforms guide (/es/download/) (stdlib only)."""
import argparse
import html as html_lib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ES_HOME_OUT = ROOT / "es" / "index.html"
ES_DOWNLOAD_OUT = ROOT / "es" / "download" / "index.html"
UPDATED_DATE = "2026-12-26"

DECOR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")

UMAMI_TAG = '<script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>'
GA4_TAGS = (
    '<script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script>\n'
    '    <script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag(\'js\',new Date());gtag(\'config\',\'G-FRJ91G3VRR\');</script>'
)
NITRO_HEAD = (
    '<script data-cfasync="false">window.nitroAds=window.nitroAds||{createAd:function(){return new Promise(e=>{window.nitroAds.queue.push(["createAd",arguments,e])})},addUserToken:function(){window.nitroAds.queue.push(["addUserToken",arguments])},queue:[]};</script>\n'
    '    <script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script>'
)
TAILWIND_HEAD = (
    '<script src="https://cdn.tailwindcss.com"></script>\n'
    '    <script>tailwind.config={theme:{extend:{colors:{cozy:{cream:\'#FFF8F0\',peach:\'#FFE5D9\',coral:\'#FF9B85\',sage:\'#A8C686\',mint:\'#B8E0D2\',sky:\'#95C8D8\',wood:\'#6A563E\',bark:\'#5D4E37\'}},fontFamily:{display:[\'Georgia\',\'serif\'],body:[\'system-ui\',\'-apple-system\',\'sans-serif\']}}}}</script>'
)
NITRO_BODY = (
    '<script>if(window.nitroAds){'
    'window.nitroAds.createAd(\'heartopia_anchor\',{"format":"anchor-v2","anchor":"bottom","anchorClose":true,"mediaQuery":"(max-width: 1024px)"});'
    'window.nitroAds.createAd(\'heartopia_floating_video\',{"format":"floating","floating":{"position":"left"},"mediaQuery":"(min-width: 1025px)"});'
    'window.nitroAds.createAd(\'heartopia_side_rail\',{"format":"rail","rail":"right","railStickyTop":70,"mediaQuery":"(min-width: 1025px)"});'
    '[\'heartopia_in_content\',\'heartopia_in_content_2\'].forEach(function(id){window.nitroAds.createAd(id,{"format":"display","sizes":[[970,90],[728,90],[300,250],[320,100]],"collapseEmpty":true,"renderVisibleOnly":true})})'
    '}</script>'
)


def esc(val: object) -> str:
    return html_lib.escape(str(val), quote=True)


def image_dimensions(path: Path) -> tuple[int, int]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing image asset: {path}")
    b = path.read_bytes()
    # WebP
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        chunk = b[12:16]
        if chunk == b"VP8X":
            w = 1 + int.from_bytes(b[24:27], "little")
            h = 1 + int.from_bytes(b[27:30], "little")
            return w, h
        if chunk == b"VP8 ":
            w = struct.unpack("<H", b[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", b[28:30])[0] & 0x3FFF
            return w, h
        if chunk == b"VP8L":
            bits = struct.unpack("<I", b[21:25])[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return w, h
    # JPEG
    if b[:2] == b"\xff\xd8":
        i = 2
        while i < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            while i < len(b) and b[i] == 0xFF:
                i += 1
            if i >= len(b):
                break
            marker = b[i]
            i += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > len(b):
                break
            seg_len = struct.unpack(">H", b[i : i + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", b[i + 3 : i + 7])
                return w, h
            i += seg_len
    # PNG
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", b[16:24])
        return w, h
    raise ValueError(f"Unsupported image format: {path}")


def load_site_data(root: Path = ROOT) -> dict:
    totals_doc = json.loads((root / "data" / "heartopia-hub-totals.json").read_text(encoding="utf-8"))
    codes_doc = json.loads((root / "data" / "heartopia-codes.json").read_text(encoding="utf-8"))
    events_doc = json.loads((root / "data" / "heartopia-events.json").read_text(encoding="utf-8"))
    active_events = [
        e for e in events_doc.get("events", []) if e.get("status") in ("active", "upcoming")
    ]
    return {
        "totals": totals_doc["totals"],
        "totals_updated": totals_doc.get("updated", UPDATED_DATE),
        "codes_checked": codes_doc.get("lastChecked", UPDATED_DATE),
        "active_codes": codes_doc.get("active", []),
        "expired_codes_count": len(codes_doc.get("expired", [])),
        "active_events": active_events,
    }


def render_header(active_route: str, lang_links: list[tuple[str, str, bool]]) -> str:
    nav_items = [
        ("/es/", "Guía"),
        ("/es/download/", "Descargar"),
        ("/es/codes/", "Códigos"),
        ("/guides/map/", "Mapa"),
        ("/database/recipes/", "Recetas"),
    ]
    desktop_nav = "\n                    ".join(
        f'<a href="{href}" class="{"font-bold text-[#9C3524]" if href == active_route else "text-cozy-bark hover:text-[#9C3524]"}">{esc(label)}</a>'
        for href, label in nav_items
    )
    mobile_nav = "\n                    ".join(
        f'<a href="{href}" class="py-2 font-medium {"text-[#9C3524] font-bold" if href == active_route else "text-cozy-bark"}">{esc(label)}</a>'
        for href, label in nav_items
    )
    lang_html = " ".join(
        f'<strong class="text-[#9C3524]">{esc(label)}</strong>'
        if is_current
        else f'<a href="{href}" class="text-cozy-bark hover:text-[#9C3524]">{esc(label)}</a>'
        for label, href, is_current in lang_links
    )
    return f"""    <header class="sticky top-0 z-50 border-b border-cozy-peach bg-white/95 backdrop-blur">
        <nav class="mx-auto max-w-6xl px-4 py-3" aria-label="Navegación principal">
            <div class="flex items-center justify-between gap-4">
                <a href="/es/" class="flex items-center gap-2 text-cozy-bark">
                    <img src="/favicon-96x96.png" alt="" width="28" height="28" class="h-7 w-7">
                    <span class="font-display text-xl font-bold">Heartopia<span class="text-[#4B6B2E]">.Life</span></span>
                </a>
                <div class="hidden lg:flex items-center gap-5 text-sm font-medium">
                    {desktop_nav}
                    <span class="h-4 border-l border-cozy-peach" aria-hidden="true"></span>
                    <span class="flex items-center gap-2.5 text-xs font-bold">{lang_html}</span>
                </div>
                <button type="button" class="lg:hidden min-h-11 rounded-lg border border-cozy-bark/40 px-3.5 py-2 text-sm font-bold text-cozy-bark" aria-label="Menú" aria-controls="mobile-menu" aria-expanded="false" onclick="var m=document.getElementById('mobile-menu'),h=m.classList.toggle('hidden');this.setAttribute('aria-expanded',String(!h))">Menú</button>
            </div>
            <div id="mobile-menu" class="hidden lg:hidden mt-3 border-t border-cozy-peach pt-3 text-sm">
                <div class="grid grid-cols-2 gap-2">
                    {mobile_nav}
                </div>
                <div class="mt-3 flex flex-wrap gap-3 border-t border-cozy-peach/60 pt-3 text-xs font-bold">{lang_html}</div>
            </div>
        </nav>
    </header>"""


def render_footer() -> str:
    return """    <footer class="mt-12 bg-cozy-bark py-10 text-white">
        <div class="mx-auto max-w-6xl px-4 text-center">
            <a href="/es/" class="mb-3 inline-flex items-center gap-2 text-white">
                <img src="/favicon-96x96.png" alt="" width="28" height="28" class="h-7 w-7">
                <span class="font-display text-xl font-bold">Heartopia<span class="text-cozy-sage">.Life</span></span>
            </a>
            <div class="mb-3 flex flex-wrap justify-center gap-x-6 gap-y-2 text-sm text-white/90">
                <a href="/es/" class="hover:text-white">Guía ES</a>
                <a href="/es/download/" class="hover:text-white">Descargar</a>
                <a href="/es/codes/" class="hover:text-white">Códigos</a>
                <a href="/about/" class="hover:text-white">About</a>
                <a href="/contact/" class="hover:text-white">Contact</a>
                <a href="/privacy/" class="hover:text-white">Privacy</a>
            </div>
            <p class="text-sm text-white/80">Heartopia.Life es un sitio de fans no oficial, sin afiliación con XD Entertainment.</p>
        </div>
    </footer>"""


def render_es_home(site_data: dict, root: Path = ROOT) -> str:
    totals = site_data["totals"]
    active_codes = site_data["active_codes"]
    active_count = len(active_codes)
    codes_checked = site_data["codes_checked"]
    active_events = site_data["active_events"]

    hero_w, hero_h = image_dimensions(root / "img" / "screenshot_03.jpg")
    bug_w, bug_h = image_dimensions(root / "img" / "screenshot_01.jpg")
    coop_w, coop_h = image_dimensions(root / "img" / "home" / "daily-tasks.webp")
    decor_w, decor_h = image_dimensions(root / "img" / "screenshot_02.jpg")

    title = "Heartopia: Guía del juego en español, cómo jugar y códigos"
    desc = (
        f"Guía completa del juego Heartopia en español: qué es, gratis en PC y móvil, "
        f"multijugador, primeros pasos, {active_count} códigos activos y descarga oficial."
    )
    url = "https://heartopia.life/es/"

    faqs = [
        (
            "¿Qué tipo de juego es Heartopia y es gratis?",
            "Heartopia es un juego de simulación de vida relajante (cozy life sim) desarrollado por XD. Es Free to Play en Windows PC (Steam y TapTap), Android e iOS, con compras opcionales dentro de la aplicación centradas en cosméticos, mobiliario y pases de temporada.",
        ),
        (
            "¿Heartopia está disponible en español?",
            "Sí. La ficha oficial de Steam indica compatibilidad con Español de Hispanoamérica, la App Store incluye español entre sus idiomas soportados y XD mantiene el sitio oficial en español en heartopia.xd.com/es/.",
        ),
        (
            "¿Se puede jugar Heartopia con amigos o sin conexión?",
            "Heartopia es un juego online multijugador con soporte multiplataforma entre PC, Android e iOS. Puedes visitar parcelas, cocinar y participar en eventos con amigos si comparten región de servidor; requiere conexión a internet y no tiene modo sin conexión (offline).",
        ),
        (
            "¿Heartopia tiene soporte para mando en PC?",
            "Sí. La actualización del 23 de diciembre de 2026 incorporó soporte beta oficial para mando en PC en exploración, actividades diarias y modo construcción, con ajustes de sensibilidad de cámara, velocidad de cursor e inversión del eje Y.",
        ),
        (
            "¿Cuántos códigos activos y colecciones tiene Heartopia hoy?",
            f"A fecha {codes_checked} hay {active_count} códigos activos verificados en nuestra página de códigos en español. Además, nuestra base de datos reúne {totals['recipes']} recetas de cocina, {totals['fish']} peces, {totals['birds']} aves, {totals['insects']} insectos y {totals['map']} ubicaciones clave en el mapa.",
        ),
    ]

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebPage",
                    "@id": url,
                    "url": url,
                    "name": title,
                    "description": desc,
                    "inLanguage": "es",
                    "datePublished": UPDATED_DATE,
                    "dateModified": UPDATED_DATE,
                    "isPartOf": {
                        "@type": "WebSite",
                        "name": "Heartopia.Life",
                        "url": "https://heartopia.life/",
                    },
                },
                {
                    "@type": "Article",
                    "headline": title,
                    "description": desc,
                    "inLanguage": "es",
                    "datePublished": UPDATED_DATE,
                    "dateModified": UPDATED_DATE,
                    "mainEntityOfPage": url,
                    "image": "https://heartopia.life/img/screenshot_03.jpg",
                    "author": {"@type": "Organization", "name": "Heartopia.Life"},
                    "publisher": {"@type": "Organization", "name": "Heartopia.Life"},
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": "Heartopia.Life", "item": "https://heartopia.life/"},
                        {"@type": "ListItem", "position": 2, "name": "Guía en español", "item": url},
                    ],
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a},
                        }
                        for q, a in faqs
                    ],
                },
            ],
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")

    hreflangs = "\n    ".join(
        [
            '<link rel="alternate" hreflang="en" href="https://heartopia.life/">',
            '<link rel="alternate" hreflang="ko" href="https://heartopia.life/ko/">',
            '<link rel="alternate" hreflang="es" href="https://heartopia.life/es/">',
            '<link rel="alternate" hreflang="x-default" href="https://heartopia.life/">',
        ]
    )

    top_codes_rows = "\n".join(
        f'                        <tr class="border-t border-cozy-peach/40">'
        f'<td class="px-4 py-3"><code class="font-mono font-bold text-cozy-bark">{esc(item["code"])}</code></td>'
        f'<td class="px-4 py-3 text-sm text-cozy-wood">{esc(item.get("reward") or "Recompensas gratis")}</td>'
        f'<td class="px-4 py-3 text-sm text-cozy-wood">{esc(item.get("expires") or "Sin fecha publicada")}</td>'
        f"</tr>"
        for item in active_codes[:4]
    )

    events_cards = "\n".join(
        f'                <article class="rounded-xl border border-cozy-peach/60 bg-cozy-cream/60 p-4">'
        f'<p class="text-xs font-bold uppercase tracking-wide text-[#166534]">Evento activo</p>'
        f'<h3 class="mt-1 font-display text-lg font-bold text-cozy-bark">{esc(ev.get("name", ""))}</h3>'
        f'<p class="mt-1 text-sm text-cozy-wood">{esc(ev.get("dateLabel") or "")}</p>'
        f'<a href="/events/{esc(ev.get("localSlug") or ev.get("slug") or "")}/" class="mt-3 inline-flex min-h-11 items-center font-bold text-sm text-[#9C3524] hover:text-cozy-bark">Ver detalles del evento (EN)</a>'
        f"</article>"
        for ev in active_events[:2]
    )

    db_rows = [
        ("Recetas de cocina", str(totals["recipes"]), "Ingredientes, coste, energía y ganancia al vender", "/database/recipes/", "Base de datos (EN)"),
        ("Peces y pesca", str(totals["fish"]), "Ubicación, clima, horario y sombra de captura", "/database/fish/", "Base de datos (EN)"),
        ("Aves y observación", str(totals["birds"]), "Hábitats, condiciones de clima y niveles de afición", "/database/birds/", "Base de datos (EN)"),
        ("Insectos", str(totals["insects"]), "Rutas de captura, horarios y clima requerido", "/database/insects/", "Base de datos (EN)"),
        ("Cultivos y flores", f'{totals["crops"]} cultivos / {totals["flowers"]} flores', "Tiempos de crecimiento y cruces de flores híbridas", "/guides/flower-crossbreeding/", "Guía y calculadora (EN)"),
        ("Mapa y NPCs", f'{totals["map"]} ubicaciones / {totals["npcs"]} NPCs', "Tiendas, mentores de hobbies y recursos diarios", "/guides/map/", "Mapa interactivo (EN)"),
        ("Logros y coleccionables", f'{totals["achievements"]} logros / {totals["collectibles"]} objetos', "Seguimiento de progreso local en tu navegador", "/tools/my-progress/", "Herramienta (EN)"),
    ]
    db_rows_html = "\n".join(
        f'                        <tr class="border-t border-cozy-peach/40">'
        f'<th scope="row" class="px-4 py-3 font-bold text-cozy-bark">{esc(cat)}</th>'
        f'<td class="px-4 py-3 font-bold text-[#166534]">{esc(cnt)}</td>'
        f'<td class="px-4 py-3 text-sm text-cozy-wood">{esc(summary)}</td>'
        f'<td class="px-4 py-3 text-sm"><a href="{href}" class="font-bold text-[#9C3524] hover:text-cozy-bark">{esc(cta)}</a></td>'
        f"</tr>"
        for cat, cnt, summary, href, cta in db_rows
    )

    faq_html = "\n                ".join(
        f'<details class="rounded-xl border border-cozy-peach/60 bg-cozy-cream/60 p-4"{" open" if idx == 0 else ""}>'
        f'<summary class="cursor-pointer font-bold text-cozy-bark">{esc(q)}</summary>'
        f'<p class="mt-2.5 text-base leading-7 text-cozy-wood">{esc(a)}</p>'
        f"</details>"
        for idx, (q, a) in enumerate(faqs)
    )

    header = render_header(
        "/es/",
        [("EN", "/", False), ("ES", "/es/", True), ("JA", "/ja/", False), ("KO", "/ko/", False)],
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">{UMAMI_TAG}
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <meta name="robots" content="index, follow">
    <link rel="canonical" href="{url}">
    {hreflangs}
    <meta property="og:type" content="website">
    <meta property="og:locale" content="es_ES">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:url" content="{url}">
    <meta property="og:site_name" content="Heartopia.Life">
    <meta property="og:image" content="https://heartopia.life/img/screenshot_03.jpg">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(desc)}">
    <meta name="twitter:image" content="https://heartopia.life/img/screenshot_03.jpg">
    <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
    {GA4_TAGS}
    {NITRO_HEAD}
    {TAILWIND_HEAD}
    <style>html{{scroll-behavior:smooth;scroll-padding-top:96px}}.ad-slot{{min-height:90px;display:flex;align-items:center;justify-content:center;margin:28px auto}}.guide-img{{max-width:100%;height:auto;max-height:min(70vh,460px);object-fit:contain}}</style>
    <script type="application/ld+json">{json_ld}</script>
</head>
<body data-format="beginner" class="bg-cozy-cream text-cozy-bark font-body">
{header}

    <main class="mx-auto max-w-6xl px-4 py-7">
        <nav class="mb-4 text-sm text-cozy-wood" aria-label="Ruta de navegación">
            <a href="/" class="hover:text-[#9C3524]">Heartopia.Life</a> / <span>Guía en español</span>
        </nav>

        <section class="mb-7 rounded-2xl border border-cozy-peach/70 bg-white p-4 md:p-8">
            <div class="grid items-start gap-5 lg:grid-cols-[1.15fr_.85fr]">
                <div>
                    <p class="text-xs md:text-sm font-bold text-[#3D6022]">Heartopia.Life · Actualizado {UPDATED_DATE} · Español oficial</p>
                    <h1 class="font-display my-2 md:my-3 text-2xl md:text-5xl font-bold leading-tight text-cozy-bark">Heartopia: guía del juego en español y cómo empezar</h1>
                    <p class="text-sm md:text-lg leading-6 md:leading-7 text-cozy-wood"><strong>Heartopia</strong> es un simulador de vida multijugador gratuito de <strong>XD</strong> para Windows PC (Steam y TapTap), Android e iOS con idioma español y juego cruzado.</p>
                    <div class="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4 text-xs md:text-sm">
                        <div class="rounded-lg border border-cozy-peach/60 bg-cozy-cream/70 p-2.5">
                            <span class="block text-xs font-bold text-cozy-wood">Precio</span>
                            <strong class="text-cozy-bark">Gratis (F2P)</strong>
                        </div>
                        <div class="rounded-lg border border-cozy-peach/60 bg-cozy-cream/70 p-2.5">
                            <span class="block text-xs font-bold text-cozy-wood">Idioma</span>
                            <strong class="text-cozy-bark">Español oficial</strong>
                        </div>
                        <div class="rounded-lg border border-cozy-peach/60 bg-cozy-cream/70 p-2.5">
                            <span class="block text-xs font-bold text-cozy-wood">Plataformas</span>
                            <strong class="text-cozy-bark">PC · Android · iOS</strong>
                        </div>
                        <div class="rounded-lg border border-cozy-peach/60 bg-cozy-cream/70 p-2.5">
                            <span class="block text-xs font-bold text-cozy-wood">Códigos hoy</span>
                            <strong class="text-[#166534]">{active_count} activos</strong>
                        </div>
                    </div>
                    <div class="mt-4 flex flex-wrap gap-2.5">
                        <a href="/es/download/" class="inline-flex min-h-11 items-center rounded-xl bg-cozy-bark px-4 py-2 text-sm font-bold text-white hover:bg-[#3F3424]">Descargar gratis</a>
                        <a href="/es/codes/" class="inline-flex min-h-11 items-center rounded-xl border border-cozy-bark bg-white px-4 py-2 text-sm font-bold text-cozy-bark hover:bg-cozy-cream">Ver {active_count} códigos</a>
                    </div>
                </div>
                <figure class="order-3 lg:order-none overflow-hidden rounded-xl border border-cozy-peach/60 bg-cozy-cream">
                    <img src="/img/screenshot_03.jpg" width="{hero_w}" height="{hero_h}" alt="Puerto costero y cabañas de colores de Heartopia junto a una pasarela de madera" class="guide-img w-full" fetchpriority="high">
                </figure>
                <div id="primeros-pasos" class="order-2 lg:order-none lg:col-span-2 rounded-xl border border-cozy-peach/70 bg-cozy-cream/65 p-4 md:p-5">
                    <p class="text-xs md:text-sm font-bold uppercase tracking-wide text-[#9C3524]">Primeros 30 minutos · 6 pasos clave</p>
                    <ol class="mt-2.5 grid gap-2 list-decimal pl-5 text-sm md:text-base leading-6 text-cozy-wood md:grid-cols-2 md:gap-x-8">
                        <li>Descarga la versión oficial y anota con qué cuenta y región de servidor inicias sesión para no perder tu parcela al cambiar de dispositivo.</li>
                        <li>Completa las misiones iniciales de la D.G. hasta desbloquear el mapa, el reloj (Watch) y tu parcela de vivienda.</li>
                        <li>Canjea los <a href="/es/codes/" class="font-bold text-[#9C3524] underline">códigos activos ({active_count})</a> desde Ajustes &gt; General &gt; Redeem Code y recoge las recompensas en tu buzón.</li>
                        <li>Elige primero una o dos aficiones rentables (cocina, jardinería o pesca) para generar oro estable antes de gastar en decoración.</li>
                        <li>Recoge cada día los nodos de Fluorita y Roble Errante antes del reinicio diario del servidor (06:00 hora del servidor).</li>
                        <li>Cuando alcances el nivel 8, guarda tu casa como plano (Blueprint) antes de realizar remodelaciones grandes.</li>
                    </ol>
                </div>
            </div>
        </section>

        <nav aria-label="Contenido de esta guía" class="mb-7 flex flex-wrap gap-2 text-sm font-bold">
            <a href="#de-que-trata" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">De qué trata y hobbies</a>
            <a href="#multijugador-mando" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Multijugador, mando e idioma</a>
            <a href="#eventos-codigos" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Eventos y códigos</a>
            <a href="#recursos" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Herramientas y bases de datos</a>
            <a href="#faq" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Preguntas frecuentes</a>
        </nav>

        <section id="de-que-trata" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">De qué trata Heartopia y sus aficiones principales</h2>
            <p class="mt-3 text-base leading-7 text-cozy-wood">A diferencia de los juegos de granja con jornadas cronometradas, Heartopia te deja explorar una isla abierta a tu ritmo. Tu progreso principal gira en torno a subir tu nivel de miembro D.G., construir tu vivienda pieza por pieza y perfeccionar aficiones como pesca, jardinería, cocina, captura de insectos, observación de aves, cuidado de gatos y perros y limpieza oceánica.</p>

            <div class="mt-5 grid gap-5 md:grid-cols-2">
                <figure class="overflow-hidden rounded-xl border border-cozy-peach/60 bg-cozy-cream">
                    <img src="/img/screenshot_01.jpg" width="{bug_w}" height="{bug_h}" alt="Personaje usando la red de burbujas en un prado de flores azules para atrapar una mariposa en Heartopia" class="guide-img w-full" loading="lazy">
                </figure>
                <figure class="overflow-hidden rounded-xl border border-cozy-peach/60 bg-cozy-cream">
                    <img src="/img/screenshot_02.jpg" width="{decor_w}" height="{decor_h}" alt="Interior decorado en Heartopia con maniquíes de ropa y muebles exhibidos junto al personaje" class="guide-img w-full" loading="lazy">
                </figure>
            </div>

            <div class="mt-6 overflow-x-auto rounded-xl border border-cozy-peach/60">
                <table class="w-full min-w-[560px] text-left">
                    <thead class="bg-cozy-bark text-sm text-white">
                        <tr>
                            <th class="px-4 py-3">Categoría</th>
                            <th class="px-4 py-3">Registros</th>
                            <th class="px-4 py-3">Qué encontrarás</th>
                            <th class="px-4 py-3">Acceso</th>
                        </tr>
                    </thead>
                    <tbody>
{db_rows_html}
                    </tbody>
                </table>
            </div>
        </section>

        <div id="heartopia_in_content" class="ad-slot text-center"></div>

        <section id="multijugador-mando" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Multijugador, juego online, mando en PC e idioma español</h2>
            <div class="mt-4 grid gap-6 lg:grid-cols-[1.15fr_.85fr] lg:items-center">
                <div class="space-y-4 text-base leading-7 text-cozy-wood">
                    <p><strong>Online y multijugador multiplataforma:</strong> Heartopia requiere conexión a internet y no dispone de modo offline. El juego permite compartir ciudad, visitar casas, regar cultivos y asistir a conciertos con amigos entre Windows PC, Android e iOS siempre que jueguen en el mismo servidor regional.</p>
                    <p><strong>Idioma español oficial:</strong> Steam confirma soporte de interfaz para <strong>Español de Hispanoamérica</strong> entre sus 12 idiomas oficiales, al igual que la versión móvil en App Store y Google Play. Puedes verificar novedades oficiales directamente en la <a href="https://heartopia.xd.com/es/" target="_blank" rel="noopener noreferrer" class="font-bold text-[#9C3524] underline">web oficial de Heartopia en español</a> o en la <a href="https://store.steampowered.com/app/4025700/Heartopia/?l=spanish" target="_blank" rel="noopener noreferrer" class="font-bold text-[#9C3524] underline">página oficial de Heartopia en Steam</a>.</p>
                    <p><strong>Soporte de mando en PC (Beta):</strong> desde el parche del 23 de diciembre de 2026 es posible jugar con mando en PC para caminar, realizar aficiones diarias y construir. Si el mando se desconecta, puedes seguir inmediatamente con teclado y ratón sin reiniciar. Consulta los ajustes detallados en nuestra <a href="/events/wintertide-wishes/beta-controller-support-on-pc/" class="font-bold text-[#9C3524] underline">guía de mando beta en PC (EN)</a>.</p>
                </div>
                <figure class="overflow-hidden rounded-xl border border-cozy-peach/60 bg-cozy-cream">
                    <img src="/img/home/daily-tasks.webp" width="{coop_w}" height="{coop_h}" alt="Cuatro jugadores compartiendo mesa de picnic en un jardín decorado durante una sesión multijugador de Heartopia" class="guide-img w-full" loading="lazy">
                </figure>
            </div>
        </section>

        <section id="eventos-codigos" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Eventos activos y códigos de canje ({active_count} vigentes)</h2>
            <p class="mt-2 text-base leading-7 text-cozy-wood">Los eventos temporales y los códigos de regalo son la forma más rápida de obtener Moonlight Crystals, Wishing Stars, oro y ropa gratis sin gastar dinero real.</p>
            <div class="mt-4 grid gap-4 md:grid-cols-2">
{events_cards}
            </div>
            <div class="mt-6 overflow-x-auto rounded-xl border border-cozy-peach/60">
                <table class="w-full min-w-[540px] text-left">
                    <thead class="bg-cozy-bark text-sm text-white">
                        <tr>
                            <th class="px-4 py-3">Código reciente</th>
                            <th class="px-4 py-3">Recompensa</th>
                            <th class="px-4 py-3">Vencimiento</th>
                        </tr>
                    </thead>
                    <tbody>
{top_codes_rows}
                    </tbody>
                </table>
            </div>
            <div class="mt-4 flex flex-wrap gap-3">
                <a href="/es/codes/" class="inline-flex min-h-11 items-center rounded-xl bg-cozy-bark px-5 py-2.5 text-sm font-bold text-white hover:bg-[#3F3424]">Abrir lista completa de {active_count} códigos y botón Copiar</a>
                <a href="/es/download/" class="inline-flex min-h-11 items-center rounded-xl border border-cozy-bark bg-white px-5 py-2.5 text-sm font-bold text-cozy-bark hover:bg-cozy-cream">Ir a descarga y requisitos por plataforma</a>
            </div>
        </section>

        <div id="heartopia_in_content_2" class="ad-slot text-center"></div>

        <section id="recursos" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Accesos rápidos: guías, herramientas y juegos similares</h2>
            <p class="mt-2 text-sm text-cozy-wood">Nuestras guías principales de descarga y códigos están en español; las calculadoras y bases de datos interactivas se mantienen en inglés con filtros rápidos.</p>
            <div class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-sm">
                <a href="/es/download/" class="rounded-xl border border-cozy-peach/70 bg-cozy-cream/60 p-4 hover:border-[#9C3524]"><strong class="block text-base text-cozy-bark">Descargar Heartopia (ES)</strong><span class="mt-1 block text-cozy-wood">Rutas oficiales de PC, Android, iOS, requisitos y seguridad APK.</span></a>
                <a href="/es/codes/" class="rounded-xl border border-cozy-peach/70 bg-cozy-cream/60 p-4 hover:border-[#9C3524]"><strong class="block text-base text-cozy-bark">Códigos de Heartopia (ES)</strong><span class="mt-1 block text-cozy-wood">{active_count} códigos vigentes con copia rápida y pasos de canje.</span></a>
                <a href="/guides/map/" class="rounded-xl border border-cozy-peach/70 bg-cozy-cream/60 p-4 hover:border-[#9C3524]"><strong class="block text-base text-cozy-bark">Mapa interactivo (EN)</strong><span class="mt-1 block text-cozy-wood">{totals['map']} ubicaciones, NPCs y rutas diarias de recursos.</span></a>
                <a href="/database/recipes/" class="rounded-xl border border-cozy-peach/70 bg-cozy-cream/60 p-4 hover:border-[#9C3524]"><strong class="block text-base text-cozy-bark">Recetas de cocina (EN)</strong><span class="mt-1 block text-cozy-wood">Las {totals['recipes']} recetas con ingredientes y precio de venta.</span></a>
                <a href="/guides/flower-crossbreeding/" class="rounded-xl border border-cozy-peach/70 bg-cozy-cream/60 p-4 hover:border-[#9C3524]"><strong class="block text-base text-cozy-bark">Flores híbridas (EN)</strong><span class="mt-1 block text-cozy-wood">Calculadora interactiva de cruces y distribución 3x3.</span></a>
                <a href="/guides/games-like-heartopia/" class="rounded-xl border border-cozy-peach/70 bg-cozy-cream/60 p-4 hover:border-[#9C3524]"><strong class="block text-base text-cozy-bark">Juegos similares a Heartopia (EN)</strong><span class="mt-1 block text-cozy-wood">Alternativas relajantes para PC, Mac, Switch y móvil.</span></a>
            </div>
        </section>

        <section id="faq" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Preguntas frecuentes sobre Heartopia</h2>
            <div class="mt-4 space-y-3">
                {faq_html}
            </div>
        </section>
    </main>

{render_footer()}
    {NITRO_BODY}
</body>
</html>
"""


def render_es_download(site_data: dict, root: Path = ROOT) -> str:
    active_count = len(site_data["active_codes"])
    hero_w, hero_h = image_dimensions(root / "img" / "screenshot_03.jpg")
    steam_w, steam_h = image_dimensions(root / "assets" / "es" / "steam-heartopia-es.webp")

    title = "Descargar Heartopia gratis: PC, Android, iOS y requisitos"
    desc = (
        "Cómo descargar Heartopia gratis y seguro en PC (Steam), Android (Google Play) e iOS. "
        "Requisitos oficiales, seguridad APK y estado en Mac, Switch y PS5."
    )
    url = "https://heartopia.life/es/download/"

    faqs = [
        (
            "¿Dónde descargar Heartopia gratis y de forma segura en PC?",
            "Las vías oficiales para Windows PC son Steam (publicado por XD, lanzado el 16 de enero de 2026) y el cliente de PC distribuido desde la web oficial de Heartopia o TapTap. Evita instaladores resubidos de terceros.",
        ),
        (
            "¿Es seguro descargar el APK o MOD APK de Heartopia en Android?",
            "La opción recomendada es instalar siempre desde Google Play verificando el desarrollador XD Entertainment y el paquete com.xd.xdtglobal.gp. Los MOD APK de dinero o cristales infinitos no son oficiales y ponen en riesgo tu cuenta y tu dispositivo.",
        ),
        (
            "¿Cuánto pesa Heartopia y qué requisitos pide en PC, Android e iOS?",
            "En Windows PC Steam indica 10 GB de espacio libre, Windows 10 de 64 bits y 8 GB de RAM mínimo (16 GB recomendados). En Android requiere Android 8.0 o superior, 6 GB de RAM y 14 GB libres. En iOS requiere iOS 13.0 o posterior y la descarga de la App Store ocupa unos 3,87 GB más datos adicionales.",
        ),
        (
            "¿Se puede jugar Heartopia en Mac, Nintendo Switch, PS5 o sin descargar?",
            "No. Hasta el 26 de diciembre de 2026 no existe cliente nativo para macOS ni versiones oficiales anunciadas para Nintendo Switch, Switch 2, PS5 o Xbox. Tampoco hay versión oficial de navegador para jugar sin descargar.",
        ),
        (
            "¿Por qué Google Play dice que Heartopia no es compatible con mi dispositivo?",
            "Las causas más frecuentes son tener menos de 6 GB de RAM, una versión anterior a Android 8.0, menos de 14 GB libres, servicios de Google Play desactualizados o restricciones regionales de la tienda. Comprueba estos puntos antes de buscar archivos externos.",
        ),
    ]

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebPage",
                    "@id": url,
                    "url": url,
                    "name": title,
                    "description": desc,
                    "inLanguage": "es",
                    "datePublished": UPDATED_DATE,
                    "dateModified": UPDATED_DATE,
                    "isPartOf": {
                        "@type": "WebSite",
                        "name": "Heartopia.Life",
                        "url": "https://heartopia.life/",
                    },
                },
                {
                    "@type": "SoftwareApplication",
                    "name": "Heartopia",
                    "applicationCategory": "GameApplication",
                    "operatingSystem": ["Windows 10/11 (64-bit)", "Android 8.0+", "iOS 13.0+"],
                    "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": "Guía ES", "item": "https://heartopia.life/es/"},
                        {"@type": "ListItem", "position": 2, "name": "Descargar Heartopia", "item": url},
                    ],
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a},
                        }
                        for q, a in faqs
                    ],
                },
            ],
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")

    hreflangs = "\n    ".join(
        [
            '<link rel="alternate" hreflang="en" href="https://heartopia.life/download/">',
            '<link rel="alternate" hreflang="id" href="https://heartopia.life/id/download/">',
            '<link rel="alternate" hreflang="pt-BR" href="https://heartopia.life/pt-br/download/">',
            '<link rel="alternate" hreflang="es" href="https://heartopia.life/es/download/">',
            '<link rel="alternate" hreflang="x-default" href="https://heartopia.life/download/">',
        ]
    )

    platform_rows = [
        ("Windows PC (Steam / TapTap)", "Disponible", "Gratis · 16 ene 2026 (Steam)", "Sí (Español de Hispanoamérica)", "Multijugador multiplataforma con móvil"),
        ("Android (Google Play)", "Disponible", "Gratis · 7 ene 2026", "Sí (Español incluido)", "Paquete oficial com.xd.xdtglobal.gp"),
        ("iOS / iPadOS (App Store)", "Disponible", "Gratis · 7 ene 2026", "Sí (ES confirmado en App Store)", "Requiere iOS 13.0+ · ~3,87 GB"),
        ("macOS / MacBook", "Sin cliente nativo", "—", "—", "Sin soporte nativo en Steam ni Mac App Store"),
        ("Nintendo Switch / Switch 2", "No disponible", "—", "—", "Sin versión oficial anunciada"),
        ("PS5 / Xbox", "No disponible", "—", "—", "No confundir con el soporte beta de mando en PC"),
        ("Navegador (sin descargar)", "No disponible", "—", "—", "Requiere instalar cliente oficial en PC o móvil"),
    ]
    platform_rows_html = "\n".join(
        f'                        <tr class="border-t border-cozy-peach/40">'
        f'<th scope="row" class="px-4 py-3 font-bold text-cozy-bark">{esc(plat)}</th>'
        f'<td class="px-4 py-3 font-bold {"text-[#166534]" if status == "Disponible" else "text-[#9C3524]"}">{esc(status)}</td>'
        f'<td class="px-4 py-3 text-sm text-cozy-wood">{esc(price)}</td>'
        f'<td class="px-4 py-3 text-sm text-cozy-wood">{esc(es_lang)}</td>'
        f'<td class="px-4 py-3 text-sm text-cozy-wood">{esc(note)}</td>'
        f"</tr>"
        for plat, status, price, es_lang, note in platform_rows
    )

    apk_rows = [
        ("Google Play Store", "Recomendado", "text-[#166534]", "Confirma el editor XD Entertainment y el ID de paquete com.xd.xdtglobal.gp."),
        ("Web oficial de XD (heartopia.xd.com/es/)", "Oficial", "text-[#166534]", "Enlaza a las tiendas verificadas y al cliente de PC para tu región."),
        ("Espejos APK de terceros", "Evitar si Play funciona", "text-[#854D0E]", "Pueden quedar desactualizados, fallar al parchear o alterar la firma oficial."),
        ("MOD APK / monedas infinitas", "No instalar", "text-[#9C3524]", "Clientes alterados con riesgo de suspensión de cuenta, robo de sesión o malware."),
    ]
    apk_rows_html = "\n".join(
        f'                        <tr class="border-t border-cozy-peach/40">'
        f'<th scope="row" class="px-4 py-3 font-bold text-cozy-bark">{esc(src)}</th>'
        f'<td class="px-4 py-3 font-bold {cls}">{esc(verdict)}</td>'
        f'<td class="px-4 py-3 text-sm text-cozy-wood">{esc(detail)}</td>'
        f"</tr>"
        for src, verdict, cls, detail in apk_rows
    )

    faq_html = "\n                ".join(
        f'<details class="rounded-xl border border-cozy-peach/60 bg-cozy-cream/60 p-4"{" open" if idx == 0 else ""}>'
        f'<summary class="cursor-pointer font-bold text-cozy-bark">{esc(q)}</summary>'
        f'<p class="mt-2.5 text-base leading-7 text-cozy-wood">{esc(a)}</p>'
        f"</details>"
        for idx, (q, a) in enumerate(faqs)
    )

    header = render_header(
        "/es/download/",
        [
            ("EN", "/download/", False),
            ("ES", "/es/download/", True),
            ("PT", "/pt-br/download/", False),
            ("ID", "/id/download/", False),
        ],
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">{UMAMI_TAG}
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <meta name="robots" content="index, follow">
    <link rel="canonical" href="{url}">
    {hreflangs}
    <meta property="og:type" content="article">
    <meta property="og:locale" content="es_ES">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:url" content="{url}">
    <meta property="og:site_name" content="Heartopia.Life">
    <meta property="og:image" content="https://heartopia.life/assets/es/steam-heartopia-es.webp">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(desc)}">
    <meta name="twitter:image" content="https://heartopia.life/assets/es/steam-heartopia-es.webp">
    <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
    {GA4_TAGS}
    {NITRO_HEAD}
    {TAILWIND_HEAD}
    <style>html{{scroll-behavior:smooth;scroll-padding-top:96px}}.ad-slot{{min-height:90px;display:flex;align-items:center;justify-content:center;margin:28px auto}}.guide-img{{max-width:100%;height:auto;max-height:min(70vh,460px);object-fit:contain}}</style>
    <script type="application/ld+json">{json_ld}</script>
</head>
<body data-format="platform" class="bg-cozy-cream text-cozy-bark font-body">
{header}

    <main class="mx-auto max-w-6xl px-4 py-7">
        <nav class="mb-4 text-sm text-cozy-wood" aria-label="Ruta de navegación">
            <a href="/es/" class="hover:text-[#9C3524]">Guía ES</a> / <span>Descargar Heartopia</span>
        </nav>

        <section class="mb-7 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-8">
            <div class="grid items-center gap-6 lg:grid-cols-[1.2fr_.8fr]">
                <div>
                    <p class="text-sm font-bold text-[#3D6022]">Heartopia.Life · Verificado {UPDATED_DATE} · Tiendas oficiales</p>
                    <h1 class="font-display my-3 text-3xl md:text-5xl font-bold leading-tight text-cozy-bark">Descargar Heartopia gratis: PC, Android, iOS y requisitos</h1>
                    <p class="text-base md:text-lg leading-7 text-cozy-wood">Descarga <strong>Heartopia</strong> gratis y en español desde <strong>Steam</strong> (Windows PC), <strong>Google Play</strong> (Android) o <strong>App Store</strong> (iPhone y iPad). No existe versión oficial de navegador sin descargar ni lanzamientos confirmados para Mac, Nintendo Switch, PS5 o Xbox.</p>
                </div>
                <figure class="overflow-hidden rounded-xl border border-cozy-peach/60 bg-cozy-cream">
                    <img src="/img/screenshot_03.jpg" width="{hero_w}" height="{hero_h}" alt="Vista costera del pueblo de Heartopia en Windows PC y móvil" class="guide-img w-full" fetchpriority="high">
                </figure>
            </div>

            <div class="mt-6 overflow-x-auto rounded-xl border border-cozy-peach/60">
                <table class="w-full min-w-[620px] text-left">
                    <thead class="bg-cozy-bark text-sm text-white">
                        <tr>
                            <th class="px-4 py-3">Plataforma</th>
                            <th class="px-4 py-3">Estado</th>
                            <th class="px-4 py-3">Precio y fecha</th>
                            <th class="px-4 py-3">Español</th>
                            <th class="px-4 py-3">Detalles clave</th>
                        </tr>
                    </thead>
                    <tbody>
{platform_rows_html}
                    </tbody>
                </table>
            </div>
        </section>

        <nav aria-label="Secciones de descarga" class="mb-7 flex flex-wrap gap-2 text-sm font-bold">
            <a href="#enlaces-oficiales" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Enlaces oficiales</a>
            <a href="#requisitos" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Requisitos PC y móvil</a>
            <a href="#apk-seguridad" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Seguridad APK</a>
            <a href="#compatibilidad" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Solución de errores</a>
            <a href="#mac-switch" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">Mac, Switch y PS5</a>
            <a href="#faq" class="inline-flex min-h-11 items-center rounded-lg border border-cozy-peach bg-white px-3.5 py-2 text-cozy-bark hover:border-[#9C3524]">FAQ</a>
        </nav>

        <section id="enlaces-oficiales" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Cómo descargar Heartopia en PC, Android e iOS paso a paso</h2>
            <p class="mt-2 text-base leading-7 text-cozy-wood">Antes de instalar, comprueba siempre el nombre del desarrollador oficial (<strong>XD</strong> / <strong>XD Entertainment</strong> / <strong>XD (HK) Limited</strong>) o accede desde la web oficial <code>heartopia.xd.com/es/</code>. Heartopia.Life no aloja instaladores ni archivos APK propios.</p>

            <div class="mt-5 grid gap-5 md:grid-cols-3">
                <article class="flex flex-col rounded-xl border border-cozy-peach/70 bg-cozy-cream/55 p-5">
                    <p class="text-xs font-bold uppercase tracking-wide text-[#166534]">Windows PC / Laptop</p>
                    <h3 class="mt-1 font-display text-xl font-bold text-cozy-bark">Steam (y TapTap PC)</h3>
                    <p class="mt-2 flex-1 text-sm leading-6 text-cozy-wood">Abre Steam en Windows 10 u 11 de 64 bits, entra en la ficha oficial de XD y pulsa <strong>Jugar</strong> para descargar gratis con actualizaciones automáticas. También existe cliente oficial en TapTap para PC.</p>
                    <a href="https://store.steampowered.com/app/4025700/Heartopia/?l=spanish" target="_blank" rel="noopener noreferrer" class="mt-4 inline-flex min-h-11 items-center justify-center rounded-xl bg-cozy-bark px-4 py-2.5 text-sm font-bold text-white hover:bg-[#3F3424]">Abrir Heartopia en Steam</a>
                </article>

                <article class="flex flex-col rounded-xl border border-cozy-peach/70 bg-cozy-cream/55 p-5">
                    <p class="text-xs font-bold uppercase tracking-wide text-[#166534]">Android</p>
                    <h3 class="mt-1 font-display text-xl font-bold text-cozy-bark">Google Play Store</h3>
                    <p class="mt-2 flex-1 text-sm leading-6 text-cozy-wood">Verifica que el identificador del paquete sea <code>com.xd.xdtglobal.gp</code> y el desarrollador sea <strong>XD Entertainment</strong>. Google Play comprobará automáticamente si tu teléfono cumple los requisitos.</p>
                    <a href="https://play.google.com/store/apps/details?id=com.xd.xdtglobal.gp&amp;hl=es" target="_blank" rel="noopener noreferrer" class="mt-4 inline-flex min-h-11 items-center justify-center rounded-xl bg-cozy-bark px-4 py-2.5 text-sm font-bold text-white hover:bg-[#3F3424]">Abrir en Google Play</a>
                </article>

                <article class="flex flex-col rounded-xl border border-cozy-peach/70 bg-cozy-cream/55 p-5">
                    <p class="text-xs font-bold uppercase tracking-wide text-[#166534]">iPhone y iPad</p>
                    <h3 class="mt-1 font-display text-xl font-bold text-cozy-bark">Apple App Store</h3>
                    <p class="mt-2 flex-1 text-sm leading-6 text-cozy-wood">Descarga la app gratuita publicada por <strong>XD (HK) Limited</strong> (versión 0.6.1). Requiere iOS/iPadOS 13.0 o posterior y reserva al menos 4 a 6 GB libres para la descarga inicial (~3,87 GB) y parches.</p>
                    <a href="https://apps.apple.com/es/app/heartopia/id6746151928" target="_blank" rel="noopener noreferrer" class="mt-4 inline-flex min-h-11 items-center justify-center rounded-xl bg-cozy-bark px-4 py-2.5 text-sm font-bold text-white hover:bg-[#3F3424]">Abrir en App Store</a>
                </article>
            </div>
        </section>

        <div id="heartopia_in_content" class="ad-slot text-center"></div>

        <section id="requisitos" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Requisitos oficiales de Heartopia (PC, Android e iOS)</h2>
            <p class="mt-2 text-base leading-7 text-cozy-wood">Datos verificados directamente en la ficha española de Steam, Google Play y Apple App Store a fecha {UPDATED_DATE}. Deja espacio adicional libre para descomprimir actualizaciones posteriores.</p>

            <div class="mt-5 grid gap-5 md:grid-cols-2">
                <div class="overflow-x-auto rounded-xl border border-cozy-peach/60">
                    <table class="w-full text-left text-sm">
                        <thead class="bg-cozy-bark text-white">
                            <tr><th class="px-4 py-3" colspan="2">PC Windows — Requisitos mínimos y recomendados</th></tr>
                        </thead>
                        <tbody class="divide-y divide-cozy-peach/40">
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Sistema</th><td class="px-4 py-2.5 text-cozy-wood">Mín: Windows 10 (64 bits) · Rec: Windows 10 / 11 (64 bits)</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Procesador</th><td class="px-4 py-2.5 text-cozy-wood">Mín: Intel Core i5-2500 / AMD FX-4350 · Rec: i5-6500 / AMD R3 1200</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Memoria RAM</th><td class="px-4 py-2.5 text-cozy-wood">Mín: 8 GB RAM · Rec: 16 GB RAM</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Gráficos</th><td class="px-4 py-2.5 text-cozy-wood">Mín: Nvidia GTX 660Ti / AMD R9 270 · Rec: GTX 1060 / AMD RX 480</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Almacenamiento</th><td class="px-4 py-2.5 text-cozy-wood">10 GB de espacio disponible (DirectX 11 y banda ancha)</td></tr>
                        </tbody>
                    </table>
                </div>

                <div class="overflow-x-auto rounded-xl border border-cozy-peach/60">
                    <table class="w-full text-left text-sm">
                        <thead class="bg-cozy-bark text-white">
                            <tr><th class="px-4 py-3" colspan="2">Móvil — Android e iOS / iPadOS</th></tr>
                        </thead>
                        <tbody class="divide-y divide-cozy-peach/40">
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Android OS</th><td class="px-4 py-2.5 text-cozy-wood">Android 8.0 o superior</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Android RAM</th><td class="px-4 py-2.5 text-cozy-wood">6 GB de RAM o más</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Android espacio</th><td class="px-4 py-2.5 text-cozy-wood">14 GB o más de espacio disponible</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">iOS / iPadOS</th><td class="px-4 py-2.5 text-cozy-wood">iOS 13.0 o posterior (iPhone y iPad)</td></tr>
                            <tr><th class="px-4 py-2.5 font-bold text-cozy-bark">Tamaño iOS</th><td class="px-4 py-2.5 text-cozy-wood">~3,87 GB (3.873 MB en App Store + recursos en juego)</td></tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <figure class="mt-6 overflow-hidden rounded-xl border border-cozy-peach/60 bg-[#1b2838] p-3">
                <img src="/assets/es/steam-heartopia-es.webp" width="{steam_w}" height="{steam_h}" alt="Captura oficial de los requisitos mínimos y recomendados de Heartopia en español en Steam" class="guide-img mx-auto" loading="lazy">
                <figcaption class="mt-2 text-center text-xs text-white/85">Captura de la ficha oficial de Steam en español (verificada el {UPDATED_DATE}).</figcaption>
            </figure>
        </section>

        <section id="apk-seguridad" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Heartopia APK: cómo descargar sin poner en riesgo tu cuenta</h2>
            <p class="mt-2 text-base leading-7 text-cozy-wood">Buscar "Heartopia APK" es habitual cuando un teléfono no muestra el juego en la tienda, pero instalar paquetes modificados o de fuentes sin firma verificada impide actualizar correctamente y puede comprometer tu cuenta.</p>
            <div class="mt-4 overflow-x-auto rounded-xl border border-cozy-peach/60">
                <table class="w-full min-w-[540px] text-left">
                    <thead class="bg-cozy-bark text-sm text-white">
                        <tr>
                            <th class="px-4 py-3">Fuente</th>
                            <th class="px-4 py-3">Recomendación</th>
                            <th class="px-4 py-3">Qué verificar</th>
                        </tr>
                    </thead>
                    <tbody>
{apk_rows_html}
                    </tbody>
                </table>
            </div>
        </section>

        <section id="compatibilidad" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Solución si tu dispositivo no es compatible o la descarga se detiene</h2>
            <ol class="mt-4 grid gap-3 list-decimal pl-5 text-sm md:text-base leading-6 text-cozy-wood md:grid-cols-2 md:gap-x-8">
                <li><strong>Verifica la memoria RAM real:</strong> en Android el juego exige 6 GB de RAM; equipos con 3 o 4 GB suelen marcarse como incompatibles en Google Play.</li>
                <li><strong>Libera espacio extra:</strong> mantén al menos 16 GB libres en Android y 12 GB en PC para descargar y descomprimir los paquetes sin corte.</li>
                <li><strong>Actualiza Google Play y el sistema:</strong> instala las últimas versiones de Android / iOS y de Servicios de Google Play, y reinicia el equipo.</li>
                <li><strong>Borra la caché de la tienda:</strong> en Android entra en Ajustes &gt; Aplicaciones &gt; Google Play Store &gt; Almacenamiento &gt; Borrar caché y reintenta.</li>
                <li><strong>Revisa la región de tu cuenta:</strong> la disponibilidad puede variar por país en la tienda; comprueba las opciones oficiales en <code>heartopia.xd.com/es/</code>.</li>
                <li><strong>No reinstales sin vincular cuenta:</strong> antes de borrar datos locales, confirma que tu progreso esté vinculado a tu cuenta oficial.</li>
            </ol>
        </section>

        <div id="heartopia_in_content_2" class="ad-slot text-center"></div>

        <section id="mac-switch" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Estado en Mac, Nintendo Switch, PS5, Xbox y jugar sin descargar</h2>
            <div class="mt-4 grid gap-4 md:grid-cols-3 text-sm leading-6 text-cozy-wood">
                <article class="rounded-xl border border-cozy-peach/60 bg-cozy-cream/55 p-4">
                    <h3 class="font-display text-lg font-bold text-cozy-bark">Mac y MacBook (macOS)</h3>
                    <p class="mt-2">Heartopia no cuenta con cliente nativo para macOS en Steam ni en la Mac App Store. Si usas MacBook, consulta las opciones actuales y limitaciones en la <a href="/download/mac/" class="font-bold text-[#9C3524] underline">guía de estado en Mac (EN)</a>.</p>
                </article>
                <article class="rounded-xl border border-cozy-peach/60 bg-cozy-cream/55 p-4">
                    <h3 class="font-display text-lg font-bold text-cozy-bark">Nintendo Switch, PS5 y Xbox</h3>
                    <p class="mt-2">No existe fecha oficial ni ficha de tienda para Switch, Switch 2, PS5 o Xbox. Si ves menciones a mando de PS5 o Xbox, se refieren al <a href="/events/wintertide-wishes/beta-controller-support-on-pc/" class="font-bold text-[#9C3524] underline">soporte beta de mando en PC (EN)</a>.</p>
                </article>
                <article class="rounded-xl border border-cozy-peach/60 bg-cozy-cream/55 p-4">
                    <h3 class="font-display text-lg font-bold text-cozy-bark">Heartopia sin descargar</h3>
                    <p class="mt-2">No hay versión web oficial para jugar desde el navegador sin instalar. Para jugar gratis necesitas descargar la aplicación oficial en Windows PC, Android o iOS.</p>
                </article>
            </div>
        </section>

        <section id="faq" class="mb-8 rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold text-cozy-bark">Preguntas frecuentes sobre la descarga de Heartopia</h2>
            <div class="mt-4 space-y-3">
                {faq_html}
            </div>
        </section>

        <section class="rounded-2xl border border-cozy-peach/70 bg-white p-5 md:p-7">
            <h2 class="font-display text-xl font-bold text-cozy-bark">Siguientes pasos después de instalar</h2>
            <div class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-sm font-bold">
                <a href="/es/" class="flex min-h-11 items-center rounded-xl border border-cozy-peach/60 bg-cozy-cream/60 px-4 py-3 text-cozy-bark hover:border-[#9C3524]">Guía del juego en español</a>
                <a href="/es/codes/" class="flex min-h-11 items-center rounded-xl border border-cozy-peach/60 bg-cozy-cream/60 px-4 py-3 text-cozy-bark hover:border-[#9C3524]">Códigos activos ({active_count})</a>
                <a href="/faq/platforms/" class="flex min-h-11 items-center rounded-xl border border-cozy-peach/60 bg-cozy-cream/60 px-4 py-3 text-cozy-bark hover:border-[#9C3524]">Platforms FAQ (EN)</a>
                <a href="/guides/map/" class="flex min-h-11 items-center rounded-xl border border-cozy-peach/60 bg-cozy-cream/60 px-4 py-3 text-cozy-bark hover:border-[#9C3524]">Mapa interactivo (EN)</a>
            </div>
        </section>
    </main>

{render_footer()}
    {NITRO_BODY}
</body>
</html>
"""


def run_self_test() -> None:
    site_data = load_site_data(ROOT)
    home_html = render_es_home(site_data, ROOT)
    dl_html = render_es_download(site_data, ROOT)

    for label, html in [("es/index.html", home_html), ("es/download/index.html", dl_html)]:
        if DECOR_EMOJI_RE.search(html):
            raise RuntimeError(f"self-test failed: decorative emoji found in {label}")
        if '<section id="faq"' not in html:
            raise RuntimeError(f"self-test failed: missing #faq section in {label}")

    # Mutation test: remove 1 active code and decrement fish/recipes by 1
    mutated = json.loads(json.dumps(site_data))
    orig_codes = len(mutated["active_codes"])
    if orig_codes < 1:
        raise RuntimeError("self-test failed: expected >= 1 active code")
    mutated["active_codes"] = mutated["active_codes"][:-1]
    mutated["totals"]["recipes"] -= 1
    mutated["totals"]["fish"] -= 1

    mut_home = render_es_home(mutated, ROOT)
    mut_dl = render_es_download(mutated, ROOT)
    if f"{orig_codes - 1} activos" not in mut_home:
        raise RuntimeError("self-test failed: mutated active code count missing from /es/")
    if f"Códigos activos ({orig_codes - 1})" not in mut_dl:
        raise RuntimeError("self-test failed: mutated active code count missing from /es/download/")
    if f">{mutated['totals']['recipes']}<" not in mut_home:
        raise RuntimeError("self-test failed: mutated recipe count missing from /es/")
    if f">{mutated['totals']['fish']}<" not in mut_home:
        raise RuntimeError("self-test failed: mutated fish count missing from /es/")
    print("PASS build_es_pages.py --self-test (dynamic totals & active code mutation verified)")


def write_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cleaned = "\n".join(line.rstrip() for line in content.replace("\r\n", "\n").splitlines()) + "\n"
    path.write_bytes(cleaned.encode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return 0
    site_data = load_site_data(ROOT)
    write_lf(ES_HOME_OUT, render_es_home(site_data, ROOT))
    write_lf(ES_DOWNLOAD_OUT, render_es_download(site_data, ROOT))
    print(f"Built {ES_HOME_OUT.relative_to(ROOT)} and {ES_DOWNLOAD_OUT.relative_to(ROOT)} ({len(site_data['active_codes'])} active codes).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
