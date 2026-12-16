import fs from 'node:fs';
import {groups} from './loftia-home.mjs';

const pages = JSON.parse(fs.readFileSync('data/loftia/pages.json', 'utf8'));
const catalog = JSON.parse(fs.readFileSync('data/loftia/catalog.json', 'utf8'));
const grouped = groups.flatMap(group => group.cards.map(card => card[0]));
const guidePages = pages.filter(page => !page.plain);
const trustPages = pages.filter(page => page.plain);

if (
  new Set(grouped).size !== grouped.length ||
  guidePages.some(page => !grouped.includes(page.slug)) ||
  grouped.some(slug => !guidePages.some(page => page.slug === slug))
) {
  throw new Error('Home task groups must cover each published Loftia guide exactly once');
}
if (groups.some(group => group.cards.some(card => !card[1]?.trim() || !card[2]?.trim()))) {
  throw new Error('Missing home task title or summary');
}

const allEntries = [
  {slug: '', file: 'loftia/index.html', plain: false},
  ...pages.map(page => ({slug: page.slug, file: `loftia/${page.slug}/index.html`, plain: Boolean(page.plain)}))
];

for (const entry of allEntries) {
  const {file, slug, plain} = entry;
  if (!fs.existsSync(file)) throw new Error(`Missing output file: ${file}`);
  const html = fs.readFileSync(file, 'utf8');
  const header = html.match(/<header[\s\S]*?<\/header>/)?.[0] || '';
  if (/heartopia\.life/i.test(header)) throw new Error(`Unexpected host branding in section header: ${file}`);
  const firstHref = header.match(/<a[^>]+href="([^"]+)"/)?.[1];
  if (firstHref !== '/loftia/') throw new Error(`Wrong section home link in ${file}: ${firstHref}`);
  if ((html.match(/<h1\b/g) || []).length !== 1) throw new Error(`Expected exactly 1 H1 in ${file}`);

  if (plain) {
    if (html.includes('ads-2368.js') || html.includes('createAd(') || html.includes('heartopia_in_content')) {
      throw new Error(`Trust page must not load ads: ${file}`);
    }
    if (html.includes('lf-breadcrumb')) {
      throw new Error(`Trust page must not render breadcrumbs: ${file}`);
    }
  } else {
    if (!html.includes('ads-2368.js') || (html.match(/createAd\('heartopia_/g) || []).length !== 6) {
      throw new Error(`Nitro integration mismatch: ${file}`);
    }
    for (const slot of ['heartopia_in_content', 'heartopia_in_content_2', 'heartopia_in_content_3']) {
      if (!html.includes(`id="${slot}"`)) throw new Error(`Missing ad slot ${slot} in ${file}`);
    }
    if (!/<body[^>]+data-format=/.test(html)) throw new Error(`Missing data-format on body: ${file}`);
  }

  for (const [, href] of html.matchAll(/href=["'](\/[^"'#]*)(?:#[^"']*)?["']/g)) {
    const clean = href.split('?')[0];
    const target = clean === '/' ? 'index.html' : clean.endsWith('/') ? clean.slice(1) + 'index.html' : clean.slice(1);
    if (!fs.existsSync(target)) throw new Error(`Broken internal link ${href} in ${file}`);
  }
  for (const [, src] of html.matchAll(/<img[^>]+src=["']([^"']+)/g)) {
    const clean = src.split('?')[0];
    if (!fs.existsSync(clean.slice(1))) throw new Error(`Missing media ${src} in ${file}`);
  }

  const nav = html.match(/<nav\b[^>]*aria-label="Loftia"[\s\S]*?<\/nav>/)?.[0] || '';
  if (!nav || [...nav.matchAll(/href="([^"]+)"/g)].some(match => !match[1].startsWith('/loftia/'))) {
    throw new Error(`Wrong game navigation in ${file}`);
  }

  const footer = html.match(/<footer[\s\S]*?<\/footer>/)?.[0] || '';
  for (const reqHref of ['/loftia/about/', '/loftia/contact/', '/privacy/#loftia', '/#more-games']) {
    if (!footer.includes(`href="${reqHref}"`)) throw new Error(`Footer missing ${reqHref} in ${file}`);
  }

  if (slug === '') {
    if (!html.includes(`All ${catalog.fish.length} fish locations`)) throw new Error('Hub fish count mismatch');
    if (!html.includes('"@type":"FAQPage"')) throw new Error('Hub missing FAQPage JSON-LD');
  }
  if (slug && !plain) {
    if (!html.includes('"@type":"BreadcrumbList"')) throw new Error(`Inner page missing BreadcrumbList: ${file}`);
  }
}

const privacyHtml = fs.readFileSync('privacy/index.html', 'utf8');
if (!privacyHtml.includes('id="loftia"')) throw new Error('privacy/index.html missing id="loftia" anchor');

const home = fs.readFileSync('index.html', 'utf8')
  .match(/<!-- LOFTIA RECOMMENDATION -->([\s\S]*?)<!-- END LOFTIA RECOMMENDATION -->/)?.[1]
  ?.replace(/<!-- ([A-Z0-9 -]+ CARD) -->[\s\S]*?<!-- END \1 -->/g, '');
if (!home || [...home.matchAll(/href="([^"]+)"/g)].some(match => !match[1].startsWith('/loftia/'))) {
  throw new Error('Invalid root More games Loftia recommendation');
}

console.log(`Loftia structural checks PASS: ${allEntries.length} pages (${guidePages.length} guides + hub + ${trustPages.length} trust pages)`);
