"""Validate shared guide layout on DREADMOOR article pages (stdlib-only)."""
from html.parser import HTMLParser
from pathlib import Path


class LayoutParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.body_classes = set()
        self.stylesheets = []
        self.has_toc = False
        self.in_figure = 0
        self.has_figure_img = False

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        amap = {k.lower(): (v or '') for k, v in attrs}
        cls = set(amap.get('class', '').split())
        if t == 'body':
            self.body_classes |= cls
        elif t == 'link':
            self.stylesheets.append(amap.get('href', ''))
        elif 'toc' in cls:
            self.has_toc = True
        if t == 'figure':
            self.in_figure += 1
        elif t == 'img' and self.in_figure > 0:
            self.has_figure_img = True

    def handle_endtag(self, tag):
        if tag.lower() == 'figure' and self.in_figure > 0:
            self.in_figure -= 1


for path in sorted(Path('dreadmoor').glob('*/index.html')):
    p = LayoutParser()
    p.feed(path.read_text(encoding='utf-8'))
    p.close()
    if 'guide-layout' not in p.body_classes:
        raise RuntimeError(f'{path}: missing body.guide-layout')
    if not any('assets/guide-article-layout.css' in href for href in p.stylesheets):
        raise RuntimeError(f'{path}: missing guide-article-layout.css')
    if not (p.has_toc and p.has_figure_img):
        raise RuntimeError(f'{path}: missing .toc or figure img')
print('PASS DREADMOOR shared guide layout')
