"""Build the reviewed DREADMOOR task pages and their shared discovery entry (stdlib-only)."""
from pathlib import Path
import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from dreadmoor_home import render_home

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'config/dreadmoor-content.json').read_text(encoding='utf-8'))
reference = (ROOT / 'loftia/rail-boots/index.html').read_text(encoding='utf-8')
blocks = re.findall(r'<script\b[^>]*>[\s\S]*?</script>', reference, re.I)
HEAD_SCRIPTS = '\n'.join(block for block in blocks if 'application/ld+json' not in block and "createAd('heartopia_anchor'" not in block)
AD_UNITS = next(block for block in blocks if "createAd('heartopia_anchor'" in block)


def add_table_data_labels(fragment: str) -> str:
    """Annotate every <tbody> <td> with data-label from its corresponding <thead> <th>."""
    def repl_table(match: re.Match) -> str:
        tbl = match.group(0)
        thead_m = re.search(r'<thead\b[^>]*>([\s\S]*?)</thead>', tbl, re.I)
        if not thead_m:
            return tbl
        headings = [
            html_lib.unescape(re.sub(r'<[^>]+>', '', th))
            for th in re.findall(r'<th\b[^>]*>([\s\S]*?)</th>', thead_m.group(1), re.I)
        ]
        if not headings:
            return tbl

        def repl_tbody(tb_m: re.Match) -> str:
            def repl_tr(tr_m: re.Match) -> str:
                idx = 0
                def repl_td(td_m: re.Match) -> str:
                    nonlocal idx
                    attrs = td_m.group(1)
                    if idx < len(headings) and 'data-label=' not in attrs:
                        label = html_lib.escape(headings[idx], quote=True)
                        attrs = f'{attrs} data-label="{label}"'
                    idx += 1
                    return f'<td{attrs}>'
                return re.sub(r'<td([^>]*)>', repl_td, tr_m.group(0), flags=re.I)
            return re.sub(r'<tr\b[^>]*>[\s\S]*?</tr>', repl_tr, tb_m.group(0), flags=re.I)

        return re.sub(r'<tbody\b[^>]*>[\s\S]*?</tbody>', repl_tbody, tbl, flags=re.I)

    return re.sub(r'<table\b[^>]*>[\s\S]*?</table>', repl_table, fragment, flags=re.I)


def build():
    nav_raw = ''.join(f'<a href="../{p["slug"]}/">{p["label"]}</a>' for p in DATA['pages'])
    nav = ''.join(f'<a href="../{p["slug"]}/">{html_lib.escape(p["label"], quote=False)}</a>' for p in DATA['pages'])
    checked_iso = DATA.get('checked', '2026-11-12')
    checked_label = DATA.get('checkedLabel', '12 November 2026')
    labels = {'bloodgill': 'Fishing &amp; quests', 'map': 'Map &amp; navigation', 'platforms': 'Platforms &amp; controllers'}
    home_source = ''
    for page in DATA['pages']:
        slug = page['slug']
        canonical = f'https://heartopia.life/dreadmoor/{slug}/'
        image = f'../../assets/dreadmoor/{page["image"]}.webp'
        related = ''.join(f'<li><a href="../{p["slug"]}/">{html_lib.escape(p["title"], quote=False)}</a></li>' for p in DATA['pages'] if p != page)
        toc = ''.join(f'<a href="#{s["id"]}">{html_lib.escape(s["title"], quote=False)}</a>' for s in page['sections'])
        sections_raw = [
            f'<section id="{s["id"]}"><h2>{html_lib.escape(s["title"], quote=False)}</h2>{add_table_data_labels(s["html"])}</section>'
            for s in page['sections']
        ]
        ad_slot_1 = '<div class="heartopia-ad-slot" id="heartopia_in_content"></div>'
        schema = json.dumps({'@context': 'https://schema.org', '@type': 'Article', 'headline': page['title'], 'dateModified': checked_iso, 'author': {'@type': 'Organization', 'name': 'Heartopia.Life'}, 'mainEntityOfPage': canonical, 'image': f'https://heartopia.life/assets/dreadmoor/{page["image"]}.webp'})
        base_head = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{page['title']}</title><meta name="description" content="{page['description']}"><link rel="canonical" href="{canonical}">
<meta property="og:image" content="https://heartopia.life/assets/dreadmoor/{page['image']}.webp"><meta property="og:title" content="{page['title']}"><meta property="og:type" content="article"><meta property="og:url" content="{canonical}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="../../assets/guide-article-layout.css"><link rel="stylesheet" href="../../assets/dreadmoor/guide.css">
{HEAD_SCRIPTS}<script type="application/ld+json">{schema}</script>'''
        header_raw = f'<a class="skip" href="#main">Skip to guide</a><header><a class="brand" href="/dreadmoor/">DREADMOOR <small>Fishing &amp; navigation guides</small></a><nav class="desktop" aria-label="DREADMOOR guides">{nav_raw}</nav><details class="mobile"><summary>Menu</summary><nav aria-label="Mobile DREADMOOR guides">{nav_raw}</nav></details></header>'
        header_html = f'<a class="skip" href="#main">Skip to guide</a><header><a class="brand" href="/dreadmoor/">DREADMOOR <small>Fishing &amp; navigation guides</small></a><nav aria-label="DREADMOOR guides" class="desktop">{nav}</nav><details class="mobile"><summary>Menu</summary><nav aria-label="Mobile DREADMOOR guides">{nav}</nav></details></header>'
        footer_html = f'<footer><p>Published by <a href="../../">Heartopia.Life</a>. Independent fan resource, unaffiliated with Dream Dock or Digital Vortex Entertainment.</p><nav aria-label="Site information"><a href="../../about/">About</a><a href="../../contact/">Contact</a><a href="../../privacy/">Privacy</a><a href="/#more-games">More games</a></nav></footer>'
        if slug == 'bloodgill':
            home_source = (
                f'{base_head}</head>\n'
                f'<body class="dreadmoor-guide guide-layout">{header_raw}\n'
                f'<main id="main"><p class="eyebrow">EARLY ACCESS · CHECKED {checked_label.upper()}</p><h1>{page["h1"]}</h1><p class="answer">{page["answer"]}</p><nav class="toc" aria-label="On this page">{toc}</nav>\n\n'
                f'<figure><img src="{image}" width="1280" height="720" alt="{page["alt"]}"><figcaption>{page["caption"]} Official Steam promotional gameplay image, Dream Dock / Digital Vortex Entertainment. Build unspecified.</figcaption></figure>\n'
                f'{sections_raw[0]}{ad_slot_1}{"".join(sections_raw[1:])}<div id="heartopia_in_content_2" class="heartopia-ad-slot"></div><section><h2>Related DREADMOOR guides</h2><ul>{related}</ul></section><p class="method">Updated {checked_label} for DREADMOOR Early Access. Patch details and mechanics may change with future updates.</p><div id="heartopia_in_content_3" class="heartopia-ad-slot"></div></main>\n'
                f'{footer_html}{AD_UNITS}</body></html>'
            )

        fig_eager = f'<figure><img alt="{page["alt"]}" height="720" loading="eager" src="{image}" width="1280"/><figcaption>{page["caption"]} Official Steam promotional gameplay image, Dream Dock / Digital Vortex Entertainment. Build unspecified.</figcaption></figure>'
        intro_copy = f'<div class="intro-copy"><a class="back-link" href="/dreadmoor/">All DREADMOOR guides</a><p class="eyebrow">{labels[slug]} / Checked {checked_label}</p><h1>{page["h1"]}</h1><p class="answer">{page["answer"]}</p></div>'
        if slug in ['map', 'platforms']:
            intro_div = f'<div class="article-intro">{intro_copy}</div>'
            sections_body = sections_raw[0] + fig_eager + ad_slot_1 + ''.join(sections_raw[1:])
        else:
            intro_div = f'<div class="article-intro">{intro_copy}{fig_eager}</div>'
            sections_body = sections_raw[0] + ad_slot_1 + ''.join(sections_raw[1:])

        html = (
            f'{base_head}<link rel="stylesheet" href="/assets/dreadmoor/article.css"></head>\n'
            f'<body class="dreadmoor-guide guide-layout dreadmoor-article task-{slug}">{header_html}\n'
            f'<main id="main">{intro_div}<nav aria-label="On this page" class="toc">{toc}</nav>\n\n'
            f'{sections_body}<div class="heartopia-ad-slot" id="heartopia_in_content_2"></div><section><h2>Related DREADMOOR guides</h2><ul>{related}</ul></section><p class="method">Updated {checked_label} for DREADMOOR Early Access. Patch details and mechanics may change with future updates.</p><div class="heartopia-ad-slot" id="heartopia_in_content_3"></div></main>\n'
            f'{footer_html}{AD_UNITS}</body></html>'
        )
        target = ROOT / 'dreadmoor' / slug / 'index.html'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding='utf-8', newline='\n')
    (ROOT / 'dreadmoor/index.html').write_text(render_home(home_source), encoding='utf-8', newline='\n')
    card = '<!-- DREADMOOR CARD --><a href="/dreadmoor/" class="card-hover flex items-center gap-4 rounded-xl bg-white p-4 border border-cozy-peach/30"><img src="/assets/dreadmoor/fishing.webp" alt="DREADMOOR first-person fishing" width="120" height="68" loading="lazy" class="shrink-0" style="width:120px;height:68px;object-fit:cover;border-radius:8px"><span class="min-w-0"><strong class="block text-cozy-bark">DREADMOOR</strong><span class="block text-sm text-cozy-wood mt-1">Bloodgill fishing, map help and PC controller choices</span></span></a><!-- END DREADMOOR CARD -->'
    path = ROOT / 'index.html'
    raw_home = path.read_bytes()
    home_nl = '\r\n' if b'\r\n' in raw_home else '\n'
    home = raw_home.decode('utf-8').replace('\r\n', '\n')
    if 'id="more-games"' not in home:
        raise RuntimeError('Missing #more-games in index.html')
    card_re = re.compile(r'<!-- DREADMOOR CARD -->.*?<!-- END DREADMOOR CARD -->', flags=re.S)
    if card_re.search(home):
        home = card_re.sub(lambda _: card, home, count=1)
    else:
        home = re.sub(r'(<section id="more-games"[\s\S]*?)(</div></div></section>|</section>)', lambda m: m[1] + card + m[2], home, count=1)
    path.write_bytes(home.replace('\n', home_nl).encode('utf-8'))
    path = ROOT / 'sitemap.xml'
    raw_sitemap = path.read_bytes()
    nl = '\r\n' if b'\r\n' in raw_sitemap else '\n'
    sitemap = raw_sitemap.decode('utf-8').replace('\r\n', '\n')
    for page in [{'slug': ''}] + DATA['pages']:
        url = 'https://heartopia.life/dreadmoor/' + (page['slug'] + '/' if page['slug'] else '')
        pat = re.compile(rf'(<url>\s*<loc>{re.escape(url)}</loc>\s*<lastmod>)[^<]*(</lastmod>)')
        if pat.search(sitemap):
            sitemap = pat.sub(rf'\g<1>{checked_iso}\g<2>', sitemap, count=1)
        else:
            sitemap = sitemap.replace('</urlset>', f'<url><loc>{url}</loc><lastmod>{checked_iso}</lastmod></url></urlset>')
    ET.fromstring(sitemap)
    path.write_bytes(sitemap.replace('\n', nl).encode('utf-8'))


if __name__ == '__main__':
    build()
    import subprocess, sys
    subprocess.run([sys.executable, str(Path(__file__).resolve().parent / 'v320_present.py'), str(Path(__file__).resolve().parents[1])] + [f'dreadmoor/{p}' for p in ('index.html', 'bloodgill/index.html', 'map/index.html', 'platforms/index.html')], check=True)
