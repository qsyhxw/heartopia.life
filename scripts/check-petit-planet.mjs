import fs from 'node:fs';
import {inventory} from './integration-signature.mjs';

const data = JSON.parse(fs.readFileSync('data/petit-planet-pages.json', 'utf8'));
const regularRef = inventory(fs.readFileSync('witchbrook/co-op-multiplayer/index.html', 'utf8'));
const plainRef = inventory(fs.readFileSync('witchbrook/about/index.html', 'utf8'));
if (!fs.existsSync('assets/fonts/mplus-rounded-800-latin.woff2') || !fs.existsSync('assets/fonts/MPlusRounded-OFL.txt')) {
  throw new Error('Missing hosted OFL display font or license under assets/fonts/');
}
const themeCssText = fs.readFileSync('assets/petit-planet/theme.css', 'utf8');
if (!themeCssText.includes('/assets/fonts/mplus-rounded-800-latin.woff2')) {
  throw new Error('theme.css missing hosted @font-face declaration');
}

for (const page of data.pages) {
  const route = page.slug ? `/petit-planet/${page.slug}/` : '/petit-planet/';
  const file = `${route.slice(1)}index.html`;
  if (!fs.existsSync(file)) throw new Error(`Missing generated page: ${file}`);
  const html = fs.readFileSync(file, 'utf8');

  const header = html.match(/<header[\s\S]*?<\/header>/)?.[0] || '';
  if (/heartopia\.life/i.test(header)) throw new Error(`Unexpected host branding in section header: ${file}`);
  const firstLink = header.match(/<a[^>]+href="([^"]+)"/)?.[1];
  if (firstLink !== '/petit-planet/') throw new Error(`Wrong section home link in header: ${file} -> ${firstLink}`);

  if ((html.match(/<h1\b/g) || []).length !== 1) throw new Error(`Expected exactly 1 H1 in ${file}`);
  if (/noindex|LOCAL EDITORIAL|Production notes/i.test(html)) throw new Error(`Invalid draft marker in ${file}`);
  if (!html.includes(`rel="canonical" href="https://heartopia.life${route}"`)) throw new Error(`Canonical mismatch: ${file}`);

  // Theme consistency check
  if (!html.includes('/assets/petit-planet/theme.css')) throw new Error(`Missing theme.css: ${file}`);
  if (!html.includes('petit-planet-theme')) throw new Error(`Missing petit-planet-theme body class: ${file}`);
  if (/\/assets\/petit-planet\/(home|style)\.css/.test(html)) throw new Error(`Legacy Petit Planet CSS leaked into ${file}`);
  if (/\/assets\/(loftia|dreadmoor|witchbrook)\//.test(html)) throw new Error(`Foreign game CSS/asset leaked into ${file}`);
  if (/[\u{1F300}-\u{1FAFF}\u2600-\u27BF]/u.test(html)) throw new Error(`Disallowed emoji/symbol icon found in ${file}`);
  if (page.slug === '') {
    if (!html.includes('hub-live-preview')) throw new Error('Hub missing first-screen live data preview');
    if ((html.match(/class="task-card"/g) || []).length < 6) throw new Error('Hub missing >=6 task cards');
  }

  // Integration check: plain trust pages must have zero Nitro ads; regular pages match regularRef (plus optional reviewed local script)
  const inv = inventory(html);
  if (page.plain) {
    if (/ads-2368|createAd\(/.test(html)) throw new Error(`Ad script leaked into plain trust page: ${file}`);
    if (JSON.stringify(inv) !== JSON.stringify(plainRef)) throw new Error(`Plain integration mismatch: ${file}`);
  } else {
    const filteredInv = {
      ...inv,
      scripts: inv.scripts.filter(s => !/src="\/assets\/petit-planet\/(codes-copy|neighbors-filter)\.js\?v=[a-f0-9]{10}"/.test(s.attributes)),
    };
    if (JSON.stringify(filteredInv) !== JSON.stringify(regularRef)) {
      throw new Error(`Inherited integrations mismatch: ${file}`);
    }
  }

  // Verify FAQPage schema parity if present
  const ldMatches = [...html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)];
  for (const [, raw] of ldMatches) {
    const parsed = JSON.parse(raw);
    if (parsed['@type'] === 'FAQPage') {
      if (!parsed.mainEntity || !parsed.mainEntity.length) throw new Error(`Empty FAQPage schema: ${file}`);
      for (const item of parsed.mainEntity) {
        if (!html.includes(item.name.replaceAll('&', '&amp;')) && !html.includes(item.name)) {
          throw new Error(`FAQ question missing in visible HTML (${file}): ${item.name}`);
        }
      }
    }
  }

  // Verify all internal links and images exist
  for (const [, href] of html.matchAll(/href="(\/[^"#]*)(#[^"]*)?"/g)) {
    const clean = href.split('?')[0];
    const target = clean === '/' ? 'index.html' : clean.endsWith('/') ? clean.slice(1) + 'index.html' : clean.slice(1);
    if (!fs.existsSync(target)) throw new Error(`Broken internal link in ${file}: ${href} -> ${target}`);
  }
  for (const [, src] of html.matchAll(/<img[^>]+src="([^"]+)"/g)) {
    const clean = src.split('?')[0];
    if (!fs.existsSync(clean.slice(1))) throw new Error(`Missing image in ${file}: ${src}`);
  }

  // Verify nav stays within /petit-planet/
  const nav = html.match(/<nav class="pp-nav" aria-label="Petit Planet">([\s\S]*?)<\/nav>/)?.[1] || '';
  if (!nav) throw new Error(`Missing nav in ${file}`);
  if ([...nav.matchAll(/href="([^"]+)"/g)].some(([, href]) => !href.startsWith('/petit-planet/'))) {
    throw new Error(`Non-Petit-Planet link in section nav: ${file}`);
  }

  // Verify internal section anchors
  for (const [, href, fragment] of html.matchAll(/href="(\/petit-planet\/[^"#]*)(#[^"]+)"/g)) {
    const target = fs.readFileSync(`${href.slice(1)}index.html`, 'utf8');
    if (!target.includes(`id="${fragment.slice(1)}"`)) throw new Error(`Missing anchor ${href}${fragment} referenced from ${file}`);
  }
  for (const [, fragment] of html.matchAll(/href="#([^"]+)"/g)) {
    if (!html.includes(`id="${fragment}"`)) throw new Error(`Missing local anchor #${fragment} in ${file}`);
  }

  // Verify privacy anchor exists
  if (html.includes('href="/privacy/#petit-planet"')) {
    const priv = fs.readFileSync('privacy/index.html', 'utf8');
    if (!priv.includes('id="petit-planet"')) throw new Error('Missing #petit-planet anchor in privacy/index.html');
  }

  console.log(`${route} PASS (format=${page.format}, plain=${!!page.plain})`);
}

const home = fs.readFileSync('index.html', 'utf8');
const card = home.match(/<!-- PETIT PLANET CARD -->([\s\S]*?)<!-- END PETIT PLANET CARD -->/)?.[1];
if (!card || [...card.matchAll(/href="([^"]+)"/g)].some(([, href]) => href !== '/petit-planet/')) {
  throw new Error('Root More games Petit Planet card missing or wrong target');
}
console.log(`Petit Planet check PASS (${data.pages.length} pages + root card verified).`);
