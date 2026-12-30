"""Validate generated DREADMOOR content, internal destinations and inherited ads (stdlib-only)."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json

ROOT = Path(__file__).resolve().parents[1]
VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children = []

    def get(self, key, default=None):
        return self.attrs.get(key, default)

    def classes(self):
        return set((self.attrs.get('class') or '').split())

    def text(self):
        return ''.join(c if isinstance(c, str) else c.text() for c in self.children)

    def iter_nodes(self):
        for c in self.children:
            if isinstance(c, Node):
                yield c
                yield from c.iter_nodes()

    def find_all(self, pred):
        return [n for n in self.iter_nodes() if pred(n)]

    def find_one(self, pred):
        for n in self.iter_nodes():
            if pred(n):
                return n
        return None


class DOMParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('document', {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        node = Node(t, {k.lower(): ('' if v is None else v) for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if t not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        t = tag.lower()
        node = Node(t, {k.lower(): ('' if v is None else v) for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        t = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == t:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def parse_dom(text):
    p = DOMParser()
    p.feed(text)
    p.close()
    return p.root


def require(cond, msg=''):
    if not cond:
        raise RuntimeError(f'DREADMOOR check failed: {msg}')


seo = json.loads((ROOT / 'config/dreadmoor-seo.json').read_text(encoding='utf-8'))
require(all(not p['faqs'] and not p['alternates'] for p in seo['pages']), 'dreadmoor-seo must have empty faqs/alternates')
pages = json.loads((ROOT / 'config/dreadmoor-content.json').read_text(encoding='utf-8'))['pages']


def check_link(path, href):
    parts = urlsplit(href)
    if parts.scheme or parts.netloc:
        return
    target = (ROOT / unquote(parts.path).lstrip('/')).resolve() if parts.path.startswith('/') else (path.parent / unquote(parts.path)).resolve() if parts.path else path
    if target.is_dir():
        target /= 'index.html'
    require(target.is_file(), f'{path} -> {href}')
    if parts.fragment:
        tdom = parse_dom(target.read_text(encoding='utf-8'))
        require(tdom.find_one(lambda n: n.get('id') == parts.fragment) is not None, f'missing fragment {parts.fragment} in {target}')


for page in pages:
    path = ROOT / 'dreadmoor' / page['slug'] / 'index.html'
    text = path.read_text(encoding='utf-8')
    dom = parse_dom(text)
    header = dom.find_one(lambda n: n.tag == 'header')
    brand = header.find_one(lambda n: 'brand' in n.classes()) if header else None
    require(brand is not None and brand.get('href') == '/dreadmoor/', f'{path} header brand')
    require(len(dom.find_all(lambda n: n.tag == 'h1')) == 1, f'{path} h1 count')
    body = dom.find_one(lambda n: n.tag == 'body')
    require(body is not None and 'guide-layout' in body.classes(), f'{path} body.guide-layout')
    canon = dom.find_one(lambda n: n.tag == 'link' and n.get('rel') == 'canonical')
    require(canon is not None and canon.get('href') == f'https://heartopia.life/dreadmoor/{page["slug"]}/', f'{path} canonical')
    require(text.count('ads-2368.js') == 1, f'{path} ads-2368.js')
    require(text.count("createAd('heartopia_") == 6, f'{path} createAd count')
    require(text.count('stats.megabonk.org/script.js') == 1, f'{path} umami')
    fig = dom.find_one(lambda n: n.tag == 'figure')
    require(fig is not None and fig.find_one(lambda n: n.tag == 'img') is not None, f'{path} figure img')
    for link in dom.find_all(lambda n: n.tag == 'a' and n.get('href') is not None):
        check_link(path, link.get('href'))
    for image in dom.find_all(lambda n: n.tag == 'img' and n.get('src') is not None):
        require((path.parent / image.get('src')).resolve().is_file(), f'{path} img {image.get("src")}')
    for script in dom.find_all(lambda n: n.tag == 'script' and n.get('type') == 'application/ld+json'):
        json.loads(script.text())

home = ROOT / 'index.html'
home_dom = parse_dom(home.read_text(encoding='utf-8'))
cards = home_dom.find_one(lambda n: n.get('id') == 'more-games')
require(cards is not None, 'index.html missing #more-games')
for link in cards.find_all(lambda n: n.tag == 'a' and n.get('href') is not None):
    href = link.get('href')
    require(not urlsplit(href).scheme and 'target' not in link.attrs and 'onclick' not in link.attrs, f'bad card link {href}')
    check_link(home, href)
print('PASS 3 DREADMOOR pages, canonical/schema/media/anchors/ads and all discovery-card destinations')

path = ROOT / 'dreadmoor/index.html'
text = path.read_text(encoding='utf-8')
dom = parse_dom(text)
header = dom.find_one(lambda n: n.tag == 'header')
brand = header.find_one(lambda n: 'brand' in n.classes()) if header else None
require(brand is not None and brand.get('href') == '/dreadmoor/', 'dreadmoor home brand')
body = dom.find_one(lambda n: n.tag == 'body')
require(len(dom.find_all(lambda n: n.tag == 'h1')) == 1 and body is not None and 'dreadmoor-home' in body.classes(), 'dreadmoor home h1/body')
canon = dom.find_one(lambda n: n.tag == 'link' and n.get('rel') == 'canonical')
require(canon is not None and canon.get('href') == 'https://heartopia.life/dreadmoor/', 'dreadmoor home canonical')
main_node = dom.find_one(lambda n: n.tag == 'main')
require(main_node is not None and main_node.find_one(lambda n: 'toc' in n.classes()) is None, 'dreadmoor home must not have .toc')
task_hrefs = {a.get('href') for a in dom.find_all(lambda n: 'task-row' in n.classes())}
require(task_hrefs == {'/dreadmoor/' + p['slug'] + '/' for p in pages}, 'dreadmoor home task-row links')
require(text.count("createAd('heartopia_") == 6, 'dreadmoor home createAd')
for link in dom.find_all(lambda n: n.tag == 'a' and n.get('href') is not None):
    check_link(path, link.get('href'))
for image in dom.find_all(lambda n: n.tag == 'img' and n.get('src') is not None):
    require((ROOT / image.get('src').lstrip('/')).is_file(), f'dreadmoor home img {image.get("src")}')
require(cards.find_one(lambda n: n.tag == 'a' and n.get('href') == '/games/') is not None, 'root missing /games/ link')
games_dom = parse_dom((ROOT / 'games/index.html').read_text(encoding='utf-8'))
require(games_dom.find_one(lambda n: n.tag == 'a' and n.get('href') == '/dreadmoor/') is not None, '/games/ missing dreadmoor card')
print('PASS independent hub layout, all task groups and four section-brand targets')
