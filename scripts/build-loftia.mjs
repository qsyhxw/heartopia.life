import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {renderHome} from './loftia-home.mjs';

const pages = JSON.parse(fs.readFileSync('data/loftia/pages.json', 'utf8'));
const catalog = JSON.parse(fs.readFileSync('data/loftia/catalog.json', 'utf8'));
const reference = fs.readFileSync('beginner-guide/index.html', 'utf8');

// Explicit allowlist extraction (00 §0.2 rule 7)
const allScripts = [...reference.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)].map(m => m[0]);
const gaLoader = allScripts.find(s => /googletagmanager\.com\/gtag\/js\?id=G-FRJ91G3VRR/.test(s));
const gaInit = allScripts.find(s => /gtag\('config',\s*'G-FRJ91G3VRR'\)/.test(s));
const nitroStub = allScripts.find(s => /window\.nitroAds/.test(s) && !/ads-2368\.js/.test(s));
const nitroLoader = allScripts.find(s => /s\.nitropay\.com\/ads-2368\.js/.test(s));
const adUnits = allScripts.find(s => /createAd\('heartopia_anchor'/.test(s));

if (!gaLoader || !gaInit || !nitroStub || !nitroLoader || !adUnits) {
  throw new Error('Missing required allowlisted analytics/NitroPay script blocks from reference page');
}
if ((adUnits.match(/createAd\('heartopia_/g) || []).length !== 6) {
  throw new Error('Expected exactly 6 createAd calls in inherited adUnits block');
}

const analyticsScripts = [gaLoader, gaInit].join('\n');
const headScripts = [gaLoader, gaInit, nitroStub, nitroLoader].join('\n');

const filterJsRaw = fs.readFileSync('assets/loftia/table-filter.js', 'utf8').replaceAll('\r\n', '\n');
const filterJsHash = crypto.createHash('sha256').update(filterJsRaw).digest('hex').slice(0, 10);
const filterScriptTag = `<script src="/assets/loftia/table-filter.js?v=${filterJsHash}" defer></script>`;

const esc = value => String(value).replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;');

function iconHtml(slug, label) {
  return `<span class="lf-item-cell"><img class="lf-icon" src="/assets/loftia/icons/${esc(slug)}.webp" alt="${esc(label)}" width="28" height="28" loading="lazy"><span>${esc(label)}</span></span>`;
}

function tierBadge(tier) {
  const cls = /rare/i.test(tier) ? 'rare' : /uncommon/i.test(tier) ? 'uncommon' : '';
  return `<span class="lf-badge ${cls}">${esc(tier)}</span>`;
}

function renderFishTable() {
  const rows = catalog.fish.map((f, idx) => `<tr data-idx="${idx}" data-cat="${esc(f.cat)}"><td>${iconHtml(f.icon, f.name)}</td><td>${tierBadge(f.tier)}</td><td>${esc(f.region)}</td><td>${esc(f.habitat)}</td><td>${esc(f.notes)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-fish-table">
    <input type="search" placeholder="Search all ${catalog.fish.length} fish (e.g., European Mudminnow, Grouper)..." aria-label="Search Loftia fish">
    <select data-sort aria-label="Sort fish list"><option value="default">Sort: Habitat order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${catalog.fish.length})</button>
      <button type="button" data-filter="bamboo" aria-pressed="false">Bamboo</button>
      <button type="button" data-filter="lake" aria-pressed="false">Lake</button>
      <button type="button" data-filter="overgrowth" aria-pressed="false">Overgrowth</button>
      <button type="button" data-filter="grove" aria-pressed="false">Grove</button>
      <button type="button" data-filter="city" aria-pressed="false">Hills</button>
      <button type="button" data-filter="cave" aria-pressed="false">Cave / Secret Lake</button>
    </div>
    <span class="lf-filter-count" data-count>${catalog.fish.length} of ${catalog.fish.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-fish-table"><thead><tr><th>Species</th><th>Rarity</th><th>District</th><th>Habitat</th><th>Catch &amp; Bundle Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderMaterialsTable() {
  const rows = catalog.materials.map((m, idx) => `<tr data-idx="${idx}" data-cat="${esc(m.cat)}"><td>${iconHtml(m.icon, m.name)}</td><td>${esc(m.region)}</td><td>${esc(m.gate)}</td><td>${esc(m.source)}</td><td>${esc(m.uses)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-mat-table">
    <input type="search" placeholder="Search all ${catalog.materials.length} materials (e.g., Lignin, Carbon Fiber, Magnet, Rattan)..." aria-label="Search Loftia materials">
    <select data-sort aria-label="Sort materials"><option value="default">Sort: Priority order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${catalog.materials.length})</button>
      <button type="button" data-filter="gardens" aria-pressed="false">Hanging Gardens</button>
      <button type="button" data-filter="gridfall" aria-pressed="false">Gridfall</button>
      <button type="button" data-filter="city" aria-pressed="false">Loftia City</button>
      <button type="button" data-filter="refined" aria-pressed="false">Refined</button>
    </div>
    <span class="lf-filter-count" data-count>${catalog.materials.length} of ${catalog.materials.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-mat-table"><thead><tr><th>Material</th><th>District</th><th>Tool / Station Gate</th><th>Where to Gather or Refine</th><th>Key Uses</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderRecipesTable() {
  const rows = catalog.recipes.map((r, idx) => `<tr data-idx="${idx}" data-num="${r.netProfit}" data-cat="${esc(r.cat)}"><td>${iconHtml(r.icon, r.name)}</td><td><strong>+${r.netProfit} Dew</strong></td><td>${esc(r.sellPrice)}</td><td>${esc(r.station)}</td><td>${esc(r.ingredients)}</td><td>${esc(r.notes)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-recipes-table">
    <input type="search" placeholder="Search ${catalog.recipes.length} top-profit dishes (e.g., Kimchi, Gyoza, Tomato)..." aria-label="Search Loftia dishes">
    <select data-sort aria-label="Sort dishes"><option value="num-desc">Sort: Highest Dew profit</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${catalog.recipes.length})</button>
      <button type="button" data-filter="late" aria-pressed="false">Late / Lv.3</button>
      <button type="button" data-filter="mid" aria-pressed="false">Mid-Game</button>
      <button type="button" data-filter="early" aria-pressed="false">Early / Budget</button>
    </div>
    <span class="lf-filter-count" data-count>${catalog.recipes.length} of ${catalog.recipes.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-recipes-table"><thead><tr><th>Dish</th><th>Net Profit</th><th>Sell Price</th><th>Station</th><th>Key Ingredients</th><th>Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderCropsTable() {
  const rows = catalog.crops.map((c, idx) => `<tr data-idx="${idx}" data-num="${c.dewPerHour}" data-cat="${esc(c.cat)}"><td>${iconHtml(c.icon, c.name)}</td><td><strong>${c.dewPerHour} Dew/hr</strong></td><td>${tierBadge(c.tier)}</td><td>${esc(c.notes)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-crops-table">
    <input type="search" placeholder="Search all ${catalog.crops.length} crops..." aria-label="Search Loftia crops">
    <select data-sort aria-label="Sort crops"><option value="num-desc">Sort: Highest Dew/hr</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${catalog.crops.length})</button>
      <button type="button" data-filter="top" aria-pressed="false">60+ Dew/hr</button>
      <button type="button" data-filter="high" aria-pressed="false">38-55 Dew/hr</button>
      <button type="button" data-filter="mid" aria-pressed="false">25-33 Dew/hr</button>
      <button type="button" data-filter="low" aria-pressed="false">Trees &amp; Specialty</button>
    </div>
    <span class="lf-filter-count" data-count>${catalog.crops.length} of ${catalog.crops.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-crops-table"><thead><tr><th>Crop</th><th>Dew / Hour</th><th>Tier</th><th>Farming &amp; Recipe Role</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderToolsTable() {
  const rows = catalog.tools.map((t, idx) => `<tr data-idx="${idx}" data-cat="${esc(t.category)}"><td>${iconHtml(t.icon, t.name)}</td><td>${esc(t.unlock)}</td><td>${esc(t.materials)}</td><td>${esc(t.purpose)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-tools-table">
    <input type="search" placeholder="Search ${catalog.tools.length} tools &amp; stations (Hammer, Bounce Shoes, Propeller, Locator)..." aria-label="Search Loftia tools">
    <select data-sort aria-label="Sort tools"><option value="default">Sort: Upgrade order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${catalog.tools.length})</button>
      <button type="button" data-filter="station" aria-pressed="false">Stations</button>
      <button type="button" data-filter="gather" aria-pressed="false">Gathering</button>
      <button type="button" data-filter="mobility" aria-pressed="false">Mobility</button>
      <button type="button" data-filter="utility" aria-pressed="false">Utility</button>
    </div>
    <span class="lf-filter-count" data-count>${catalog.tools.length} of ${catalog.tools.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-tools-table"><thead><tr><th>Tool / Station</th><th>Unlock Source</th><th>Required Materials</th><th>What It Unlocks</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPetsTable() {
  const rows = catalog.pets.map(p => `<tr><td><strong>${esc(p.name)}</strong></td><td>${tierBadge(p.status)}</td><td>${esc(p.method)}</td><td>${esc(p.requirements)}</td><td>${esc(p.maxLevel)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Pet</th><th>Status</th><th>Unlock Path</th><th>Clues / Items Needed</th><th>Max Friendship</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPetLevelsTable() {
  const rows = catalog.petLevels.map(l => `<tr><td><strong>${esc(l.level)}</strong></td><td>${esc(l.xp)}</td><td>${esc(l.unlocks)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Friendship Tier</th><th>XP Needed</th><th>Rewards &amp; Unlocks</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPermitsTable() {
  const rows = catalog.permits.map(p => `<tr><td><strong>${esc(p.category)}</strong></td><td>${esc(p.start)}</td><td>${esc(p.tier1)}</td><td>${esc(p.tier2)}</td><td>${esc(p.tier3)}</td><td>${esc(p.tier4)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Permit Category</th><th>Start</th><th>Tier 1</th><th>Tier 2</th><th>Tier 3</th><th>Tier 4</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderQuestsTable() {
  const rows = catalog.mainQuests.map(([num, name, npcs, unlock]) => `<tr><td><strong>#${num}</strong></td><td>${esc(name)}</td><td>${esc(npcs)}</td><td>${esc(unlock)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>#</th><th>Main Quest</th><th>Key NPCs</th><th>Unlocks &amp; Milestones</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPlatformsTable() {
  const rows = catalog.platforms.map(p => `<tr><td><strong>${esc(p.platform)}</strong></td><td>${esc(p.available)}</td><td>${esc(p.price)}</td><td>${esc(p.onlineSub)}</td><td>${esc(p.crossplay)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Platform</th><th>Availability</th><th>Price</th><th>Online Subscription</th><th>Crossplay / Server Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function expandTokens(html) {
  return html
    .replaceAll('{{FISH_TABLE}}', renderFishTable)
    .replaceAll('{{MATERIALS_TABLE}}', renderMaterialsTable)
    .replaceAll('{{RECIPES_TABLE}}', renderRecipesTable)
    .replaceAll('{{CROPS_TABLE}}', renderCropsTable)
    .replaceAll('{{TOOLS_TABLE}}', renderToolsTable)
    .replaceAll('{{PETS_TABLE}}', renderPetsTable)
    .replaceAll('{{PET_LEVELS_TABLE}}', renderPetLevelsTable)
    .replaceAll('{{PERMITS_TABLE}}', renderPermitsTable)
    .replaceAll('{{QUESTS_TABLE}}', renderQuestsTable)
    .replaceAll('{{PLATFORMS_TABLE}}', renderPlatformsTable);
}

const pageBySlug = new Map(pages.map(p => [p.slug, p]));
const navHtml = '<a href="/loftia/">All guides</a><a href="/loftia/fishing/">Fish</a><a href="/loftia/materials/">Materials</a><a href="/loftia/money-making/">Dew &amp; Food</a><a href="/loftia/tools-upgrades/">Tools</a><a href="/loftia/pets/">Pets</a>';

function renderFigure(fig, eager = false) {
  const src = `/assets/loftia/${fig.src}`;
  const loadAttr = eager ? 'fetchpriority="high"' : 'loading="lazy"';
  const cap = fig.caption ? `<figcaption>${esc(fig.caption)}</figcaption>` : '';
  return `<figure><img src="${src}" alt="${esc(fig.alt)}" width="${fig.width || 960}" height="${fig.height || 540}" ${loadAttr}>${cap}</figure>`;
}

function renderPage(page) {
  const route = `/loftia/${page.slug}/`;
  const isTrust = Boolean(page.plain);
  const fullTitle = page.fullTitle || `${page.title} | Heartopia.Life`;
  const metaDesc = page.description || page.answer;
  const ogImage = page.image ? `https://heartopia.life/assets/loftia/${page.image}` : 'https://heartopia.life/assets/loftia/world.jpg';
  const usesFilter = Boolean(page.filterJs);

  let breadcrumbHtml = '';
  let ldJsonTag = '';
  if (!isTrust) {
    const label = page.shortTitle || page.title;
    breadcrumbHtml = `<nav class="lf-breadcrumb" aria-label="Breadcrumb"><a href="/loftia/">Loftia Guides</a><span aria-hidden="true">›</span><span class="bc-current" aria-current="page">${esc(label)}</span></nav>`;
    const bcSchema = JSON.stringify({
      '@context': 'https://schema.org',
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Loftia Guides', item: 'https://heartopia.life/loftia/'},
        {'@type': 'ListItem', position: 2, name: label, item: `https://heartopia.life${route}`}
      ]
    });
    ldJsonTag = `<script type="application/ld+json">${bcSchema}</script>`;
  }

  const tocHtml = !isTrust && page.sections.length >= 4
    ? `<div class="toc" aria-label="On this page">${page.sections.map(([title, , id], index) => `<a href="#${id || 'step-' + index}">${esc(title)}</a>`).join('')}</div>`
    : '';

  const heroHtml = page.heroFigure ? renderFigure(page.heroFigure, true) : (page.image ? renderFigure({src: page.image, alt: page.alt, width: page.imageWidth || 960, height: page.imageHeight || 540, caption: page.caption}, true) : '');
  const deferHeroToFirstSection = !isTrust && (page.format === 'fix' || page.format === 'beginner');
  const firstScreenExtra = page.firstScreenHtml ? expandTokens(page.firstScreenHtml) : '';

  const sectionHtml = page.sections.map(([title, body, id], index) => {
    const secId = id || `step-${index}`;
    const adSlot = !isTrust && index === 0 ? '<div id="heartopia_in_content" class="heartopia-ad-slot"></div>' : '';
    const extraHero = deferHeroToFirstSection && index === 0 ? heroHtml : '';
    return `<section id="${secId}"><h2>${esc(title)}</h2>${extraHero}${expandTokens(body)}</section>${adSlot}`;
  }).join('');

  const relatedSlugs = page.related || ['fishing', 'materials', 'tools-upgrades', 'beginner-guide'];
  const relatedCards = relatedSlugs
    .filter(s => s !== page.slug && pageBySlug.has(s))
    .slice(0, 4)
    .map(s => {
      const target = pageBySlug.get(s);
      return `<a href="/loftia/${s}/">${esc(target.shortTitle || target.title)}<span>${esc(target.cardHint || target.answer.slice(0, 96))}</span></a>`;
    }).join('');

  const relatedBlock = isTrust ? '' : `
    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
    <h2>More Loftia guides</h2>
    <div class="related">${relatedCards}</div>
    <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
  `;

  const scriptsInHead = isTrust ? analyticsScripts : `${headScripts}${usesFilter ? `\n${filterScriptTag}` : ''}`;
  const bodyAttr = isTrust ? '' : ` data-format="${esc(page.format || 'other')}"`;
  const updatedLine = isTrust
    ? `<p class="lf-meta">Heartopia.Life · Loftia Section · Updated ${esc(page.updated || catalog.updatedLabel)}</p>`
    : `<p class="lf-meta">Heartopia.Life · Updated ${esc(page.updated || `${catalog.updatedLabel} · ${catalog.patch}`)}</p>`;

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>${esc(fullTitle)}</title>
  <meta name="description" content="${esc(metaDesc)}">
  <link rel="canonical" href="https://heartopia.life${route}">
  <meta property="og:title" content="${esc(page.title)}">
  <meta property="og:description" content="${esc(metaDesc)}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="https://heartopia.life${route}">
  <meta property="og:image" content="${ogImage}">
  <link rel="icon" href="/favicon.svg">
  <link rel="stylesheet" href="/assets/loftia/style.css">
  ${ldJsonTag}
  ${scriptsInHead}
</head>
<body${bodyAttr}>
  <header>
    <div>
      <a class="brand" href="/loftia/">Loftia<small style="display:block;font:10px/1.5 system-ui,sans-serif;letter-spacing:1px">EXPLORATION &amp; EVERYDAY GUIDES</small></a>
      <nav aria-label="Loftia">${navHtml}</nav>
      <details>
        <summary>Loftia menu</summary>
        <div>${navHtml}</div>
      </details>
    </div>
  </header>
  <main>
    <article>
      ${breadcrumbHtml}
      ${updatedLine}
      <h1>${esc(page.title)}</h1>
      ${page.answer ? `<p class="answer">${esc(page.answer)}</p>` : ''}
      ${firstScreenExtra}
      ${deferHeroToFirstSection ? '' : heroHtml}
      ${tocHtml}
      ${sectionHtml}
      ${relatedBlock}
    </article>
  </main>
  <footer class="site-footer">
    <div>
      <p>Heartopia.Life · Unofficial Loftia guides. Not affiliated with Qloud Games.</p>
      <div class="footer-links">
        <a href="/loftia/about/">About</a>
        <a href="/loftia/contact/">Contact</a>
        <a href="/privacy/#loftia">Privacy</a>
        <a href="/#more-games">More games</a>
      </div>
    </div>
  </footer>
  ${isTrust ? '' : adUnits}
</body>
</html>`;
}

for (const page of pages) {
  const dir = path.join('loftia', page.slug);
  fs.mkdirSync(dir, {recursive: true});
  fs.writeFileSync(path.join(dir, 'index.html'), renderPage(page));
}
fs.writeFileSync('loftia/index.html', renderHome({headScripts, adUnits}));
console.log(`Built ${pages.length + 1} Loftia pages (filterJsHash=${filterJsHash})`);

// Preserve all existing More games sibling cards safely
const homePath = 'index.html';
let home = fs.readFileSync(homePath, 'utf8');
const recommendation = '<section id="more-games" class="max-w-6xl mx-auto px-4 py-8"><h2 class="font-display text-2xl font-bold mb-4">More games</h2><a href="/loftia/" class="flex items-center gap-4 rounded-xl bg-white p-4" style="max-width:560px"><img src="/assets/loftia/world.jpg" width="120" height="68" alt="Loftia waterfall landscape" style="width:120px;height:68px;object-fit:cover;border-radius:8px"><span><strong>Loftia</strong><br>Fishing, materials, Dew recipes, tools, pets, and progression guides</span></a></section>';
const marker = /<!-- LOFTIA RECOMMENDATION -->[\s\S]*?<!-- END LOFTIA RECOMMENDATION -->/;
const existingBlock = home.match(marker)?.[0] || '';
const extraCards = (existingBlock.match(/<!-- ([A-Z0-9 -]+ CARD) -->[\s\S]*?<!-- END \1 -->/g) || []).join('');
const block = `<!-- LOFTIA RECOMMENDATION -->${recommendation.replace('</section>', `${extraCards}</section>`)}<!-- END LOFTIA RECOMMENDATION -->`;
if (marker.test(home)) home = home.replace(marker, () => block);
else home = home.replace('</main>', () => `${block}\n</main>`);
fs.writeFileSync(homePath, home);
