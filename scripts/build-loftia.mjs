import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {manifest, esc, safeJsonLd, assertSafeSlug, renderHeader, renderFooter, renderHome} from './loftia-home.mjs';

const pages = JSON.parse(fs.readFileSync('data/loftia/pages.json', 'utf8'));
const catalog = JSON.parse(fs.readFileSync('data/loftia/catalog.json', 'utf8'));
const reference = fs.readFileSync('beginner-guide/index.html', 'utf8').replaceAll('\r\n', '\n');

// Explicit allowlist extraction (00 §0.2 rule 7), normalized to LF (M-05)
const allScripts = [...reference.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)].map(m => m[0].replaceAll('\r\n', '\n'));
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

function assertFiniteNum(val, label) {
  const n = Number(val);
  if (!Number.isFinite(n)) throw new Error(`Invalid finite number for ${label}: ${val}`);
  return n;
}

function iconHtml(slug, label) {
  assertSafeSlug(slug, 'icon slug');
  return `<span class="lf-item-cell"><img class="lf-icon" src="/assets/loftia/icons/${slug}.webp" alt="" width="28" height="28" loading="lazy"><span>${esc(label)}</span></span>`;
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
    <span class="lf-filter-count" data-count aria-live="polite">${catalog.fish.length} of ${catalog.fish.length} entries</span>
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
    <span class="lf-filter-count" data-count aria-live="polite">${catalog.materials.length} of ${catalog.materials.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-mat-table"><thead><tr><th>Material</th><th>District</th><th>Tool / Station Gate</th><th>Where to Gather or Refine</th><th>Key Uses</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderRecipesTable() {
  const rows = catalog.recipes.map((r, idx) => {
    const net = assertFiniteNum(r.netProfit, `${r.name}.netProfit`);
    const sell = assertFiniteNum(r.sellPrice, `${r.name}.sellPrice`);
    const raw = assertFiniteNum(r.rawValue, `${r.name}.rawValue`);
    const seed = assertFiniteNum(r.seedCost, `${r.name}.seedCost`);
    if (sell - raw !== net) {
      throw new Error(`Recipe profit math mismatch for ${r.name}: ${sell} - ${raw} !== ${net}`);
    }
    return `<tr data-idx="${idx}" data-num="${net}" data-cat="${esc(r.cat)}"><td>${iconHtml(r.icon, r.name)}</td><td><strong>+${net} Dew</strong></td><td>${sell} Dew</td><td>${raw} (${seed} seed)</td><td>${esc(r.station)}</td><td>${esc(r.ingredients)} — ${esc(r.notes)}</td></tr>`;
  }).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-recipes-table">
    <input type="search" placeholder="Search ${catalog.recipes.length} top-profit dishes (e.g., Kimchi, Gyoza, Tomato)..." aria-label="Search Loftia dishes">
    <select data-sort aria-label="Sort dishes"><option value="num-desc">Sort: Highest cooking bonus</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${catalog.recipes.length})</button>
      <button type="button" data-filter="late" aria-pressed="false">Late / Lv.3</button>
      <button type="button" data-filter="mid" aria-pressed="false">Mid-Game</button>
      <button type="button" data-filter="early" aria-pressed="false">Early / Budget</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${catalog.recipes.length} of ${catalog.recipes.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-recipes-table"><thead><tr><th>Dish</th><th>Bonus</th><th>Sell</th><th>Raw (Seed)</th><th>Station</th><th>Ingredients &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderCropsTable() {
  const rows = catalog.crops.map((c, idx) => {
    const rate = assertFiniteNum(c.dewPerHour, `${c.name}.dewPerHour`);
    return `<tr data-idx="${idx}" data-num="${rate}" data-cat="${esc(c.cat)}"><td>${iconHtml(c.icon, c.name)}</td><td><strong>${rate} Dew/hr</strong></td><td>${tierBadge(c.tier)}</td><td>${esc(c.notes)}</td></tr>`;
  }).join('');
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
    <span class="lf-filter-count" data-count aria-live="polite">${catalog.crops.length} of ${catalog.crops.length} entries</span>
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
    <span class="lf-filter-count" data-count aria-live="polite">${catalog.tools.length} of ${catalog.tools.length} entries</span>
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
  const rows = catalog.mainQuests.map(([num, name, npcs, unlock]) => `<tr><td><strong>#${assertFiniteNum(num, 'quest num')}</strong></td><td>${esc(name)}</td><td>${esc(npcs)}</td><td>${esc(unlock)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>#</th><th>Main Quest</th><th>Key NPCs</th><th>Unlocks &amp; Milestones</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPlatformsTable() {
  const rows = catalog.platforms.map(p => `<tr><td><strong>${esc(p.platform)}</strong></td><td>${esc(p.available)}</td><td>${esc(p.price)}</td><td>${esc(p.onlineSub)}</td><td>${esc(p.crossplay)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Platform</th><th>Availability</th><th>Price</th><th>Online Subscription</th><th>Crossplay / Server Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderMapTable() {
  const rows = catalog.mapZones.map((z, idx) => `<tr data-idx="${idx}" data-cat="${esc(z.cat)}"><td>${iconHtml(z.icon, z.name)}</td><td>${esc(z.district)}</td><td>${esc(z.unlock)}</td><td>${esc(z.tools)}</td><td>${esc(z.highlights)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-map-table">
    <input type="search" placeholder="Search ${catalog.mapZones.length} Loftia zones (e.g., Bamboo, Secret Lake, Concrete Jungle, Wishing Well)..." aria-label="Search Loftia map zones">
    <select data-sort aria-label="Sort map zones"><option value="default">Sort: Story unlock order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${catalog.mapZones.length})</button>
      <button type="button" data-filter="city" aria-pressed="false">Loftia City</button>
      <button type="button" data-filter="gardens" aria-pressed="false">Hanging Gardens</button>
      <button type="button" data-filter="gridfall" aria-pressed="false">Gridfall</button>
      <button type="button" data-filter="special" aria-pressed="false">Transit</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${catalog.mapZones.length} of ${catalog.mapZones.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-map-table"><thead><tr><th>Zone / Landmark</th><th>District</th><th>Access Gate</th><th>Useful Tools</th><th>Key Highlights</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderReferralStatusTable() {
  const rows = (catalog.referralStatus || []).map(item => {
    const cls = item.badge && item.badge !== 'default' ? ` ${esc(item.badge)}` : '';
    return `<tr><td><strong>${esc(item.channel)}</strong></td><td><span class="lf-badge${cls}">${esc(item.status)}</span></td><td>${esc(item.rewards)}</td><td>${esc(item.action)}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Code / Reward Channel</th><th>Status (Dec 2026)</th><th>What It Covers</th><th>What to Do</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderReferralRewardsTable() {
  const rows = (catalog.referralRewards || []).map(item => `<tr><td><strong>${esc(item.item)}</strong></td><td>${esc(item.campaign)}</td><td>${esc(item.sourceType)}</td><td>${esc(item.requirement)}</td><td>${esc(item.availability)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Reward Item</th><th>Campaign Window</th><th>Source Level</th><th>Original Requirement</th><th>Dec 2026 Status</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderDatapadsTable() {
  const dps = catalog.datapads || [];
  const cityCount = dps.filter(d => d.cat === 'city').length;
  const gardensCount = dps.filter(d => d.cat === 'gardens').length;
  const gridfallCount = dps.filter(d => d.cat === 'gridfall').length;
  const rows = dps.map((d, idx) => `<tr data-idx="${idx}" data-cat="${esc(d.cat)}"><td>${iconHtml(d.icon, d.name)}</td><td>${esc(d.district)}</td><td>${esc(d.landmark)}</td><td>${esc(d.gate)}</td><td>${esc(d.route)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-datapads-table">
    <input type="search" placeholder="Search all ${dps.length} datapads (e.g., Chanzui, Overgrowth, Museum, Urbex)..." aria-label="Search Loftia datapads">
    <select data-sort aria-label="Sort datapads"><option value="default">Sort: District route order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${dps.length})</button>
      <button type="button" data-filter="city" aria-pressed="false">Loftia City (${cityCount})</button>
      <button type="button" data-filter="gardens" aria-pressed="false">Hanging Gardens (${gardensCount})</button>
      <button type="button" data-filter="gridfall" aria-pressed="false">Gridfall (${gridfallCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${dps.length} of ${dps.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-datapads-table"><thead><tr><th>Datapad Title</th><th>District</th><th>Landmark</th><th>Access / Tool Gate</th><th>How to Reach It</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderEstellaShopTable() {
  const items = catalog.estellaHolidayShop || [];
  const totalDew = items.reduce((sum, item) => sum + assertFiniteNum(item.priceDew, `${item.name}.priceDew`), 0);
  const rows = items.map((item, idx) => {
    const price = assertFiniteNum(item.priceDew, `${item.name}.priceDew`);
    return `<tr data-idx="${idx}" data-num="${price}" data-cat="${esc(item.cat)}"><td>${iconHtml(item.icon, item.name)}</td><td><strong>${price.toLocaleString('en-US')} Dew</strong></td><td>${esc(item.cat === 'indoor' ? 'Indoor & Seating' : item.cat === 'lighting' ? 'Lighting & Fire' : item.cat === 'trees' ? 'Snowy Trees & Bushes' : 'Snow & Rocks')}</td><td>${esc(item.notes)}</td></tr>`;
  }).join('');
  return `
  <p class="lf-notice"><strong>Full shop total:</strong> Buying one of every <strong>${items.length} seasonal items</strong> in Estella's Holiday Shop costs <strong>${totalDew.toLocaleString('en-US')} Dew</strong> (unlocks after completing <em>A Call From the Gardens</em> and <em>Home D&eacute;cor Crisis</em>).</p>
  <div class="lf-filter-bar filter-bar" data-table="lf-estella-table">
    <input type="search" placeholder="Search all ${items.length} Estella holiday items (e.g., Fireplace, Couch, Snow Pile)..." aria-label="Search Estella Holiday Shop items">
    <select data-sort aria-label="Sort Estella shop items"><option value="num-desc">Sort: Highest Dew price</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="indoor" aria-pressed="false">Indoor &amp; Seating</button>
      <button type="button" data-filter="lighting" aria-pressed="false">Lighting &amp; Fire</button>
      <button type="button" data-filter="trees" aria-pressed="false">Snowy Trees &amp; Bushes</button>
      <button type="button" data-filter="snow" aria-pressed="false">Snow &amp; Rocks</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-estella-table"><thead><tr><th>Item</th><th>Price</th><th>Category</th><th>Decor &amp; Budget Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderSecretLoftianTable() {
  const steps = catalog.secretLoftianSteps || [];
  const rows = steps.map(s => `<tr><td><strong>Step ${assertFiniteNum(s.step, 'secretLoftian.step')}</strong></td><td><strong>${esc(s.giver)}</strong></td><td>${esc(s.clue)}</td><td><strong>${esc(s.recipient)}</strong></td><td>${esc(s.district)} — ${esc(s.routeTip)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Step</th><th>Quest Giver</th><th>Gift &amp; Dialogue Clue</th><th>Secret Loftian</th><th>Fastest Route Location</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderRoadmapTable() {
  const items = catalog.futureRoadmap || [];
  const rows = items.map(item => {
    const cls = item.badge && item.badge !== 'default' ? ` ${esc(item.badge)}` : '';
    return `<tr><td><strong>${esc(item.feature)}</strong></td><td><span class="lf-badge${cls}">${esc(item.status)}</span></td><td>${esc(item.details)}</td><td>${esc(item.takeaway)}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Upcoming Update / Topic</th><th>Status (Dec 2026)</th><th>Official Scope</th><th>Player Takeaway</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderRoadmapMilestonesTable() {
  const items = catalog.roadmapMilestones || [];
  const nextCount = items.filter(x => x.cat === 'next').length;
  const confirmedCount = items.filter(x => x.cat === 'confirmed').length;
  const liveCount = items.filter(x => x.cat === 'live').length;
  const evalCount = items.filter(x => x.cat === 'evaluating').length;
  const rows = items.map((item, idx) => {
    const cls = item.badge && item.badge !== 'default' ? ` ${esc(item.badge)}` : '';
    return `<tr data-idx="${idx}" data-cat="${esc(item.cat)}"><td>${iconHtml(item.icon, item.milestone)}</td><td><strong>${esc(item.window)}</strong></td><td><span class="lf-badge${cls}">${esc(item.status)}</span></td><td>${esc(item.details)}</td></tr>`;
  }).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-roadmap-table">
    <input type="search" placeholder="Search all ${items.length} roadmap milestones (e.g., Patch #6, Study Cafe, Switch, 1.0, Clubs)..." aria-label="Search Loftia roadmap milestones">
    <select data-sort aria-label="Sort roadmap milestones"><option value="default">Sort: Roadmap priority</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="next" aria-pressed="false">Next Up (${nextCount})</button>
      <button type="button" data-filter="confirmed" aria-pressed="false">Confirmed 2027 &amp; 1.0 (${confirmedCount})</button>
      <button type="button" data-filter="live" aria-pressed="false">Live in EA (${liveCount})</button>
      <button type="button" data-filter="evaluating" aria-pressed="false">Unannounced / Evaluating (${evalCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-roadmap-table"><thead><tr><th>Milestone / Feature</th><th>Window / Date</th><th>Status</th><th>Official Scope &amp; Player Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPatchHistoryTable() {
  const items = catalog.patchHistory || [];
  const rows = items.map(item => `<tr><td><strong>${esc(item.date)}</strong></td><td><strong>${esc(item.release)}</strong></td><td>${esc(item.highlights)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Release Date</th><th>Update / Patch</th><th>Key Additions &amp; Fixes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPatchChangesTable() {
  const items = catalog.patchChanges || [];
  const patch6Count = items.filter(x => x.cat === 'patch6').length;
  const frostedCount = items.filter(x => x.cat === 'frosted').length;
  const patch5Count = items.filter(x => x.cat === 'patch5').length;
  const midCount = items.filter(x => x.cat === 'patch4-3').length;
  const earlyCount = items.filter(x => x.cat === 'patch2-1').length;
  const rows = items.map((item, idx) => {
    const typeCls = item.type === 'Content' ? '' : item.type === 'Fix' ? 'rare' : 'uncommon';
    return `<tr data-idx="${idx}" data-cat="${esc(item.cat)}"><td>${iconHtml(item.icon, item.change)}</td><td><strong>${esc(item.patch)}</strong><br><small>${esc(item.date)}</small></td><td><span class="lf-badge ${typeCls}">${esc(item.type)}</span></td><td>${esc(item.impact)}</td></tr>`;
  }).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-updates-table">
    <input type="search" placeholder="Search ${items.length} key patch changes (e.g., Patch #6, Compass, Hydrofarm, Trading, Balloon)..." aria-label="Search Loftia patch notes">
    <select data-sort aria-label="Sort patch changes"><option value="default">Sort: Newest patch first</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="patch6" aria-pressed="false">Patch #6 (${patch6Count})</button>
      <button type="button" data-filter="frosted" aria-pressed="false">Frosted Skies (${frostedCount})</button>
      <button type="button" data-filter="patch5" aria-pressed="false">Patch #5 (${patch5Count})</button>
      <button type="button" data-filter="patch4-3" aria-pressed="false">Patches #3–#4 (${midCount})</button>
      <button type="button" data-filter="patch2-1" aria-pressed="false">Patches #1–#2 (${earlyCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-updates-table"><thead><tr><th>Change / Feature</th><th>Patch &amp; Date</th><th>Category</th><th>Gameplay Impact &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderMoneyMethodsTable() {
  const items = catalog.moneyMethods || [];
  const rows = items.map(item => `<tr><td><strong>${esc(item.stage)}</strong></td><td>${iconHtml(item.icon, item.method)}</td><td><strong>${esc(item.rate)}</strong></td><td>${esc(item.setup)}</td><td>${esc(item.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Stage</th><th>Best Dew Method</th><th>Expected Return</th><th>Setup &amp; Unlock</th><th>Key Strategy Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderSellingChannelsTable() {
  const items = catalog.sellingChannels || [];
  const rows = items.map(item => `<tr><td>${iconHtml(item.icon, item.channel)}</td><td>${esc(item.accepts)}</td><td><strong>${esc(item.payout)}</strong></td><td>${esc(item.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Channel</th><th>What You Can Sell / Trade</th><th>Payout &amp; Limits</th><th>Rules &amp; Tips</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderMoneyStationsTable() {
  const items = catalog.moneyStations || [];
  const rows = items.map(item => `<tr><td>${iconHtml(item.icon, item.station)}</td><td>${esc(item.unlock)}</td><td>${esc(item.materials)}</td><td>${esc(item.impact)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Station / Permit</th><th>Unlock Path</th><th>Required Materials / Cost</th><th>Dew-Making Impact</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderMaintenanceTable() {
  const items = catalog.maintenanceWindows || [];
  const rows = items.map(item => `<tr><td><strong>${esc(item.date)}</strong></td><td><strong>${esc(item.release)}</strong></td><td>${esc(item.window)}</td><td>${esc(item.downtime)}</td><td>${esc(item.status)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Date</th><th>Release</th><th>Official Window (EST / UTC)</th><th>Downtime</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderCarbonSourcesTable() {
  const items = catalog.carbonFiberSources || [];
  const rows = items.map(item => `<tr><td>${iconHtml(item.icon, item.source)}</td><td><strong>${esc(item.yield)}</strong></td><td>${esc(item.gate)}</td><td>${esc(item.respawn)}</td><td>${esc(item.location)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Source</th><th>Drop / Yield</th><th>Tool / Quest Gate</th><th>Respawn / Repeat</th><th>Where &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderCarbonUsesTable() {
  const items = catalog.carbonFiberUses || [];
  const totalItems = items.reduce((sum, item) => sum + assertFiniteNum(item.itemCount, `${item.item}.itemCount`), 0);
  const coreCost = items.filter(item => item.cat === 'core').reduce((sum, item) => sum + assertFiniteNum(item.carbonCost, `${item.item}.carbonCost`), 0);
  const rows = items.map((item, idx) => {
    const costLabel = item.carbonLabel || `${assertFiniteNum(item.carbonCost, `${item.item}.carbonCost`)}x Carbon Fiber`;
    return `<tr data-idx="${idx}" data-cat="${esc(item.cat)}"><td>${iconHtml(item.icon, item.item)}</td><td><strong>${esc(costLabel)}</strong></td><td>${esc(item.station)}</td><td>${esc(item.recipe)}</td><td>${esc(item.priority)}</td></tr>`;
  }).join('');
  return `
  <p class="lf-notice"><strong>Budget summary:</strong> Carbon Fiber is used across <strong>${totalItems} crafting recipes</strong> in Early Access. Reserve your first <strong>${coreCost} Carbon Fiber</strong> for progression tools and farming stations (Locator 2 + Rail Boots 3 + Hydrofarm 3 + Collector Rod Lv.2 5) before spending on cosmetics or furniture.</p>
  <div class="lf-filter-bar filter-bar" data-table="lf-carbon-uses-table">
    <input type="search" placeholder="Filter all ${totalItems} Carbon Fiber recipes (e.g., Locator, Rail Boots, Hydrofarm, Gamer, Emo)..." aria-label="Search Carbon Fiber uses">
    <select data-sort aria-label="Sort Carbon Fiber uses"><option value="default">Sort: Upgrade priority</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length} groups / ${totalItems} items)</button>
      <button type="button" data-filter="core" aria-pressed="false">Core Progression (4)</button>
      <button type="button" data-filter="decor" aria-pressed="false">Furniture &amp; Decor</button>
      <button type="button" data-filter="apparel" aria-pressed="false">Outfits &amp; Gear</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-carbon-uses-table"><thead><tr><th>Item / Set</th><th>Carbon Fiber Cost</th><th>Station</th><th>Full Recipe / Unlock</th><th>Priority &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderSalvageNodesTable() {
  const items = catalog.salvageNodes || [];
  const rows = items.map(item => `<tr><td>${iconHtml(item.icon, item.node)}</td><td><strong>${esc(item.tool)}</strong></td><td>${esc(item.respawn)}</td><td>${esc(item.drops)}</td><td>${esc(item.locations)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Salvaging Node</th><th>Tool Required</th><th>Respawn</th><th>Primary Material Drops</th><th>Districts &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderRefiningLv3Table() {
  const items = catalog.refiningLv3 || [];
  const rows = items.map(item => `<tr><td>${iconHtml(item.icon, item.output)}</td><td><strong>${esc(item.input)}</strong></td><td>${esc(item.timeEnergy)}</td><td>${esc(item.uses)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Refined Material</th><th>Input (Refining Lv.3)</th><th>Time &amp; Energy</th><th>Primary Progression Uses</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderQuestlineTable() {
  const items = catalog.questlineEntries || [];
  const act1Count = items.filter(q => q.cat === 'act1').length;
  const act2Count = items.filter(q => q.cat === 'act2').length;
  const act3Count = items.filter(q => q.cat === 'act3').length;
  const act4Count = items.filter(q => q.cat === 'act4').length;
  const sideCount = items.filter(q => q.cat === 'side').length;
  const rows = items.map((q, idx) => {
    const typeCls = q.cat === 'side' ? 'uncommon' : '';
    return `<tr data-idx="${idx}" data-cat="${esc(q.cat)}"><td>${iconHtml(q.icon, `${q.code} · ${q.name}`)}</td><td><span class="lf-badge ${typeCls}">${esc(q.stage)}</span></td><td>${esc(q.district)}</td><td>${esc(q.npc)}</td><td>${esc(q.prereq)}</td><td>${esc(q.unlocks)}</td></tr>`;
  }).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-questline-table">
    <input type="search" placeholder="Search all ${items.length} quests (e.g., Rooting for Survival, Fur Real, Rail Boots, Pebble)..." aria-label="Search Loftia quests">
    <select data-sort aria-label="Sort Loftia quests"><option value="default">Sort: Questline order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="act1" aria-pressed="false">Act 1: City (${act1Count})</button>
      <button type="button" data-filter="act2" aria-pressed="false">Act 2: Gardens (${act2Count})</button>
      <button type="button" data-filter="act3" aria-pressed="false">Act 3: Gridfall (${act3Count})</button>
      <button type="button" data-filter="act4" aria-pressed="false">Act 4: Finale (${act4Count})</button>
      <button type="button" data-filter="side" aria-pressed="false">Side Quests (${sideCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-questline-table"><thead><tr><th>Quest</th><th>Act / Type</th><th>District</th><th>Key NPCs</th><th>Prerequisite</th><th>Key Unlocks &amp; Objective</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderReviewSnapshotTable() {
  const s = catalog.reviewSnapshot || {};
  const enPct = assertFiniteNum(s.englishPct, 'reviewSnapshot.englishPct');
  const enCount = assertFiniteNum(s.englishCount, 'reviewSnapshot.englishCount');
  const recPct = assertFiniteNum(s.recentPct, 'reviewSnapshot.recentPct');
  const recCount = assertFiniteNum(s.recentCount, 'reviewSnapshot.recentCount');
  const allCount = assertFiniteNum(s.allLangCount, 'reviewSnapshot.allLangCount');
  return `<div class="table-wrap"><table><thead><tr><th>Review Metric</th><th>Verified Value (${esc(s.checkedDate)})</th><th>What It Signals</th></tr></thead><tbody>` +
    `<tr><td><strong>Steam English Reviews (All-Time)</strong></td><td><span class="lf-badge">${esc(s.englishLabel)}</span> <strong>${enPct}% of ${enCount.toLocaleString('en-US')}</strong></td><td>Strong core approval among English-speaking PC, Mac, and Steam Deck buyers since launch.</td></tr>` +
    `<tr><td><strong>Steam Recent Reviews (Last 30 Days)</strong></td><td><span class="lf-badge">${esc(s.recentLabel)}</span> <strong>${recPct}% of ${recCount.toLocaleString('en-US')}</strong></td><td>Sentiment stayed steady through Patch #5 and the December 17 Frosted Skies content update.</td></tr>` +
    `<tr><td><strong>Steam All-Language Total</strong></td><td><strong>${allCount.toLocaleString('en-US')} reviews (${esc(s.allLangLabel)})</strong></td><td>Consistent reception across global storefronts; 16 interface languages live in Frosted Skies.</td></tr>` +
    `<tr><td><strong>Critic Aggregators (Metacritic / OpenCritic)</strong></td><td><span class="lf-badge uncommon">No Aggregate Score Yet</span></td><td>Early Access build has limited scored press reviews so far; niche cozy press praises art and housing while noting EA pacing limits.</td></tr>` +
    `<tr><td><strong>Current Price &amp; Build</strong></td><td><strong>${esc(catalog.priceUsd)} USD</strong> (${esc(catalog.saleStatusLabel)})</td><td>Buy-to-play with zero gacha and free content updates; next maintenance (Patch #6) set for Dec 29, 2026.</td></tr>` +
    `</tbody></table></div>`;
}

function renderReviewDimensionsTable() {
  const items = catalog.reviewDimensions || [];
  const rows = items.map(d => {
    const cls = d.badge && d.badge !== 'default' ? ` ${esc(d.badge)}` : '';
    return `<tr><td>${iconHtml(d.icon, d.area)}</td><td><span class="lf-badge${cls}">${esc(d.verdict)}</span></td><td>${esc(d.strengths)}</td><td>${esc(d.tradeoffs)}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Review Pillar</th><th>Early Access Standing</th><th>Where Loftia Delivers</th><th>Where Early Access Shows Limits</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderReviewProsConsTable() {
  const items = catalog.reviewProsCons || [];
  const rows = items.map(p => `<tr><td><strong>${esc(p.topic)}</strong></td><td>${esc(p.pro)}</td><td>${esc(p.con)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Area</th><th>Pros (Strengths)</th><th>Cons (Trade-Offs)</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderUrbexDoorsTable() {
  const items = catalog.urbexThemes || [];
  const rows = items.map(t => `<tr><td>${iconHtml(t.icon, t.theme)}</td><td><strong>${assertFiniteNum(t.doors, `${t.theme}.doors`)} doors</strong></td><td>${esc(t.locations)}</td><td>${esc(t.materials)}</td><td>${esc(t.highlights)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Urbex Theme</th><th>Doors</th><th>Gridfall Locations</th><th>Key Salvage Materials</th><th>Special Drops &amp; Quest Role</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderUrbexArtifactsTable() {
  const items = catalog.urbexArtifacts || [];
  const offCount = items.filter(a => a.cat === 'office').length;
  const resCount = items.filter(a => a.cat === 'residential').length;
  const undCount = items.filter(a => a.cat === 'underground').length;
  const rows = items.map((a, idx) => `<tr data-idx="${idx}" data-cat="${esc(a.cat)}"><td>${iconHtml(a.icon, a.name)}</td><td><span class="lf-badge${a.cat === 'office' ? '' : a.cat === 'residential' ? ' uncommon' : ' rare'}">${esc(a.theme)}</span></td><td>${esc(a.doors)}</td><td>${esc(a.materials)}</td><td>${esc(a.notes)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-urbex-table">
    <input type="search" placeholder="Search all ${items.length} Urbex artifacts (e.g., Floppy Disk, Rubber Duck, Fidget Spinner, Computer for Dummies)..." aria-label="Search Loftia Urbex artifacts">
    <select data-sort aria-label="Sort Urbex artifacts"><option value="default">Sort: By theme</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="office" aria-pressed="false">Office (${offCount})</button>
      <button type="button" data-filter="residential" aria-pressed="false">Residential (${resCount})</button>
      <button type="button" data-filter="underground" aria-pressed="false">Underground (${undCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-urbex-table"><thead><tr><th>Artifact / Drop</th><th>Urbex Theme</th><th>Best Entrance Areas</th><th>Paired Materials</th><th>Museum &amp; Quest Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderGauntletsTable() {
  const items = catalog.gauntlets || [];
  const soloCount = items.filter(g => g.cat === 'solo').length;
  const coopCount = items.filter(g => g.cat === 'coop').length;
  const frostedCount = items.filter(g => g.cat === 'frosted').length;
  const rows = items.map((g, idx) => {
    const pBadge = g.players === '2' ? '<span class="lf-badge rare">2 Players</span>' : g.cat === 'frosted' ? '<span class="lf-badge uncommon">Frosted Skies</span>' : '<span class="lf-badge">Solo / Any</span>';
    return `<tr data-idx="${idx}" data-cat="${esc(g.cat)}"><td>${iconHtml(g.icon, g.name)}</td><td>${pBadge}</td><td><strong>${esc(g.glider)}</strong></td><td>${esc(g.propeller)}</td><td>${esc(g.mechanic)}</td></tr>`;
  }).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-gauntlets-table">
    <input type="search" placeholder="Search all ${items.length} Adventure Gauntlets (e.g., Drop It, Fly High, Echo, Bonk, Split Paths)..." aria-label="Search Loftia Adventure Gauntlets">
    <select data-sort aria-label="Sort Adventure Gauntlets"><option value="default">Sort: Release order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="solo" aria-pressed="false">Solo-Friendly (${soloCount})</button>
      <button type="button" data-filter="coop" aria-pressed="false">2-Player Required (${coopCount})</button>
      <button type="button" data-filter="frosted" aria-pressed="false">Frosted Skies (${frostedCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-gauntlets-table"><thead><tr><th>Gauntlet</th><th>Group / Release</th><th>Glider</th><th>Propeller</th><th>Mechanic &amp; Clear Strategy</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderFragmentOutfitsTable() {
  const items = catalog.fragmentOutfits || [];
  const uncCount = items.filter(f => f.cat === 'uncommon').length;
  const rareCount = items.filter(f => f.cat === 'rare').length;
  const vrCount = items.filter(f => f.cat === 'very-rare').length;
  const evCount = items.filter(f => f.cat === 'event').length;
  const rows = items.map((f, idx) => {
    const cls = f.cat === 'very-rare' ? 'rare' : f.cat === 'rare' || f.cat === 'event' ? 'uncommon' : '';
    return `<tr data-idx="${idx}" data-num="${assertFiniteNum(f.fragments, `${f.outfit}.fragments`)}" data-cat="${esc(f.cat)}"><td>${iconHtml(f.icon, f.outfit)}</td><td><span class="lf-badge ${cls}">${esc(f.rarity)}</span></td><td><strong>${esc(String(f.fragments))} / piece</strong></td><td>${esc(f.district)}</td><td>${esc(f.notes)}</td></tr>`;
  }).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-fragments-table">
    <input type="search" placeholder="Search all ${items.length} outfit sets (e.g., Cozy, Snow Angel, Frog Princess, Dark Academia, Hanfu)..." aria-label="Search Loftia outfit fragment sets">
    <select data-sort aria-label="Sort outfit fragment sets"><option value="default">Sort: Rarity tier</option><option value="num-desc">Sort: Most fragments first</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="uncommon" aria-pressed="false">15 Frags (${uncCount})</button>
      <button type="button" data-filter="rare" aria-pressed="false">30 Frags (${rareCount})</button>
      <button type="button" data-filter="very-rare" aria-pressed="false">50 Frags (${vrCount})</button>
      <button type="button" data-filter="event" aria-pressed="false">Winter &amp; Special (${evCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-fragments-table"><thead><tr><th>Outfit Set</th><th>Tier</th><th>Fragments Needed</th><th>Drop District / Source</th><th>Farming &amp; Rotation Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPetFragmentsTable() {
  const items = catalog.petFragments || [];
  const rows = items.map(p => `<tr><td><strong>${esc(p.pet)}</strong></td><td><strong>${esc(p.requirement)}</strong></td><td>${esc(p.source)}</td><td>${esc(p.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Pet</th><th>Fragments / Cost</th><th>Primary Source</th><th>Unlock Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderChestTypesTable() {
  const items = catalog.chestTypes || [];
  const rows = items.map(c => `<tr><td>${iconHtml(c.icon, c.chest)}</td><td><strong>${esc(c.key)}</strong></td><td>${esc(c.fragments)}</td><td>${esc(c.respawn)}</td><td>${esc(c.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Chest Type</th><th>Key / Cost</th><th>Fragments Yield</th><th>Respawn / Window</th><th>Best Use &amp; Priority</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderChestDistrictsTable() {
  const items = catalog.chestDistricts || [];
  const rows = items.map((d, idx) => `<tr data-idx="${idx}" data-cat="${esc(d.cat)}"><td>${iconHtml(d.icon, d.district)}</td><td>${esc(d.areas)}</td><td><strong>${esc(d.goldenSpots)}</strong></td><td>${esc(d.outfits)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-chests-table">
    <input type="search" placeholder="Search district or outfit set (e.g., Frog Princess, Gridfall, Secret Lake, Hanfu)..." aria-label="Search Loftia treasure chest drops by district">
    <select data-sort aria-label="Sort chest districts"><option value="default">Sort: District order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="city" aria-pressed="false">Loftia City</button>
      <button type="button" data-filter="gardens" aria-pressed="false">Hanging Gardens</button>
      <button type="button" data-filter="gridfall" aria-pressed="false">Gridfall</button>
      <button type="button" data-filter="neighborhood" aria-pressed="false">Neighborhood</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-chests-table"><thead><tr><th>District / Zone</th><th>Chest Spawn Areas</th><th>Fixed Golden Spots</th><th>Exclusive Outfit Fragment Pool</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderTradingRulesTable() {
  const items = catalog.tradingRules || [];
  const rows = items.map(r => `<tr><td><strong>${esc(r.rule)}</strong></td><td><span class="lf-badge${r.badge ? ' ' + esc(r.badge) : ''}">${esc(r.limit)}</span></td><td>${esc(r.details)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Trading Rule</th><th>Official Limit</th><th>How It Works In-Game</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderTradingChannelsTable() {
  const items = catalog.tradingChannels || [];
  const rows = items.map(c => `<tr><td>${iconHtml(c.icon, c.channel)}</td><td>${esc(c.onlineReq)}</td><td>${esc(c.currency)}</td><td>${esc(c.bestFor)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Transfer Method</th><th>Online Requirement</th><th>Items / Currency Supported</th><th>When to Use It</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderTradingBenchmarksTable() {
  const items = catalog.tradingBenchmarks || [];
  const rows = items.map(b => `<tr><td>${iconHtml(b.icon, b.item)}</td><td><strong>${esc(b.baseline)}</strong></td><td>${esc(b.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Commonly Traded Item</th><th>NPC / Craft Baseline</th><th>Fair-Trade Check</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderDailyTasksTable() {
  const items = catalog.dailyTasks || [];
  const quickCount = items.filter(t => t.cat === 'quick').length;
  const fullCount = items.filter(t => t.cat === 'full').length;
  const hourlyCount = items.filter(t => t.cat === 'hourly').length;
  const rows = items.map((t, idx) => {
    const cls = t.cat === 'quick' ? '' : t.cat === 'hourly' ? 'uncommon' : 'rare';
    return `<tr data-idx="${idx}" data-cat="${esc(t.cat)}"><td>${iconHtml(t.icon, t.task)}</td><td><span class="lf-badge ${cls}">${esc(t.tier)}</span></td><td><strong>${esc(t.reward)}</strong></td><td>${esc(t.reset)}</td><td>${esc(t.action)}</td></tr>`;
  }).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-daily-table">
    <input type="search" placeholder="Search daily tasks (e.g., Contribution Bins, Sols, Wishing Well, Community Farm, Battery)..." aria-label="Search Loftia daily checklist tasks">
    <select data-sort aria-label="Sort daily tasks"><option value="default">Sort: Recommended order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="quick" aria-pressed="false">15-Min Core (${quickCount})</button>
      <button type="button" data-filter="full" aria-pressed="false">30-Min Full (${fullCount})</button>
      <button type="button" data-filter="hourly" aria-pressed="false">Hourly Events (${hourlyCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-daily-table"><thead><tr><th>Daily Activity</th><th>Priority</th><th>Key Rewards</th><th>Reset / Timing</th><th>Fastest Execution Tip</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderResetScheduleTable() {
  const items = catalog.resetSchedule || [];
  const rows = items.map(r => `<tr><td><strong>${esc(r.system)}</strong></td><td><strong>${esc(r.utc)}</strong></td><td>${esc(r.est)}</td><td>${esc(r.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Activity / Respawn</th><th>UTC Schedule</th><th>EST Equivalent</th><th>Practical Note</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderWishingWellTable() {
  const items = catalog.wishingWellTiers || [];
  const rows = items.map(w => `<tr><td>${iconHtml(w.icon, w.tier)}</td><td>${esc(w.fish)}</td><td><strong>${esc(w.reward)}</strong></td><td>${esc(w.verdict)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Request Tier</th><th>Requested Fish (10x)</th><th>Reward</th><th>Keep or Skip?</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPetStyleBundlesTable() {
  const items = catalog.petStyleBundles || [];
  const rows = items.map(b => `<tr><td>${iconHtml(b.icon, b.bundle)}</td><td><strong>${esc(b.materials)}</strong></td><td>${esc(b.colors)}</td><td>${esc(b.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Pet Style Bundle</th><th>Inspire Materials (Joanna)</th><th>Unlocked Colors</th><th>Farming Priority</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPenguinLevelsTable() {
  const items = catalog.penguinLevels || [];
  const rows = items.map(l => `<tr><td><strong>Lv. ${assertFiniteNum(l.level, 'penguinLevel')}</strong></td><td>${esc(l.xp)}</td><td><strong>${esc(l.reward)}</strong></td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Friendship Level</th><th>XP Needed</th><th>Penguin Unlock</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderPhotoModeTable() {
  const items = catalog.photoModeControls || [];
  const rows = items.map(p => `<tr><td><strong>${esc(p.setting)}</strong></td><td>${esc(p.what)}</td><td>${esc(p.tip)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Photo Mode Tool</th><th>What It Controls</th><th>Best Use</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}


function renderHousingPermitsTable() {
  const items = catalog.housingPermits || [];
  const decorCount = items.filter(p => p.cat === 'decor').length;
  const farmCount = items.filter(p => p.cat === 'farming').length;
  const utilCount = items.filter(p => p.cat === 'utility').length;
  const rows = items.map((p, idx) => `<tr data-idx="${idx}" data-num="${assertFiniteNum(p.maxCap, `${p.category}.maxCap`)}" data-cat="${esc(p.cat)}"><td>${iconHtml(p.icon, p.category)}</td><td>${esc(p.start)}</td><td><strong>${esc(p.maxLabel)}</strong></td><td>${esc(p.fullPath)}</td><td>${esc(p.priority)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-housing-permits-table">
    <input type="search" placeholder="Search all ${items.length} Island Permits (e.g., Other Placeables, Structural, Presets, Hydrofarms, Pet)..." aria-label="Search Loftia Island Permits">
    <select data-sort aria-label="Sort Island Permits"><option value="default">Sort: Housing priority</option><option value="num-desc">Sort: Highest cap first</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="decor" aria-pressed="false">Housing &amp; Decor (${decorCount})</button>
      <button type="button" data-filter="farming" aria-pressed="false">Farming (${farmCount})</button>
      <button type="button" data-filter="utility" aria-pressed="false">Utility &amp; Pets (${utilCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-housing-permits-table"><thead><tr><th>Permit Category</th><th>Start</th><th>Max Cap</th><th>Exact Tier Costs (Amani)</th><th>Housing &amp; Island Role</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderHousingOptionsTable() {
  const items = catalog.housingOptions || [];
  const rows = items.map(o => `<tr><td>${iconHtml(o.icon, o.option)}</td><td>${esc(o.source)}</td><td><strong>${esc(expandDynamicText(o.cost))}</strong></td><td>${esc(o.notes)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>House Style / Upgrade</th><th>Where to Unlock / Buy</th><th>Cost / Requirement</th><th>Key Benefits &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderFurnitureDisposalTable() {
  const items = catalog.furnitureDisposal || [];
  const rows = items.map(d => {
    const cls = d.works === 'No' ? 'rare' : d.works.startsWith('Yes') ? '' : 'uncommon';
    return `<tr><td>${iconHtml(d.icon, d.channel)}</td><td><span class="lf-badge ${cls}">${esc(d.works)}</span></td><td>${esc(d.notes)}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Method / Channel</th><th>Works for Furniture?</th><th>How It Works &amp; Best Use</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}


function renderEnergyStationsTable() {
  const items = catalog.energyStations || [];
  const windCount = items.filter(e => e.cat === 'wind').length;
  const solarCount = items.filter(e => e.cat === 'solar').length;
  const hydroCount = items.filter(e => e.cat === 'hydro').length;
  const bioCount = items.filter(e => e.cat === 'biofuel').length;
  const rows = items.map((e, idx) => `<tr data-idx="${idx}" data-num="${assertFiniteNum(e.capacity, `${e.name}.capacity`)}" data-cat="${esc(e.cat)}"><td>${iconHtml(e.icon, e.name)}</td><td><strong>${esc(e.capacityLabel)}</strong></td><td>${esc(e.unlock)}</td><td>${esc(e.station)} — ${esc(e.materials)}</td><td>${esc(e.weather)} — ${esc(e.notes)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-energy-table">
    <input type="search" placeholder="Search all ${items.length} energy stations (e.g., Wind Turbine, Solar Panel, Hydro, Biofuel, Algae)..." aria-label="Search Loftia energy stations">
    <select data-sort aria-label="Sort energy stations"><option value="default">Sort: Featured order</option><option value="num-desc">Sort: Highest capacity first</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="wind" aria-pressed="false">Wind (${windCount})</button>
      <button type="button" data-filter="solar" aria-pressed="false">Solar (${solarCount})</button>
      <button type="button" data-filter="hydro" aria-pressed="false">Hydro (${hydroCount})</button>
      <button type="button" data-filter="biofuel" aria-pressed="false">Biofuel (${bioCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-energy-table"><thead><tr><th>Energy Station</th><th>Capacity</th><th>Unlock Source</th><th>Station &amp; Recipe</th><th>Weather &amp; Usage Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderBatteryTiersTable() {
  const items = catalog.batteryTiers || [];
  const rows = items.map(b => `<tr><td>${iconHtml(b.icon, b.tier)}</td><td><strong>${esc(b.capacity)}</strong></td><td>${esc(b.unlock)}</td><td>${esc(b.station)} — ${esc(b.materials)}</td><td>${esc(b.role)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Battery Tier</th><th>Max Cap</th><th>Unlock Source</th><th>Craft Cost &amp; Materials</th><th>Why It Matters</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderWindTurbineStagesTable() {
  const items = catalog.windTurbineStages || [];
  const rows = items.map(w => `<tr><td>${iconHtml(w.icon, w.stage)}</td><td><strong>${esc(w.goal)}</strong></td><td>${esc(w.donations)}</td><td>${esc(w.unlocks)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Build Turbine Phase</th><th>Target</th><th>Contribution Focus</th><th>Unlocks &amp; Rewards</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderIrrigationTrellisesTable() {
  const items = catalog.irrigationTrellises || [];
  const rows = items.map(r => `<tr><td>${iconHtml(r.icon, r.item)}</td><td>${esc(r.unlock)}</td><td>${esc(r.station)} — ${esc(r.materials)}</td><td>${esc(r.effect)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Farming Item</th><th>Research Unlock</th><th>Craft Cost &amp; Materials</th><th>Actual Effect</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}


function renderDownloadChannelsTable() {
  const items = catalog.downloadChannels || [];
  const rows = items.map(item => {
    const cls = item.badge && item.badge !== 'default' ? ` ${esc(item.badge)}` : '';
    return `<tr><td>${iconHtml(item.icon, item.platform)}</td><td><span class="lf-badge${cls}">${esc(item.status)}</span></td><td>${esc(item.pricing)}</td><td>${esc(item.notes)}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Platform / Channel</th><th>Download Status (Dec 2026)</th><th>Price</th><th>Official Requirements &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderRegionalPricesTable() {
  const items = catalog.regionalPrices || [];
  const amCount = items.filter(r => r.cat === 'americas').length;
  const euCount = items.filter(r => r.cat === 'europe').length;
  const apCount = items.filter(r => r.cat === 'apac').length;
  const rows = items.map((r, idx) => `<tr data-idx="${idx}" data-num="${assertFiniteNum(r.usdSort, `${r.region}.usdSort`)}" data-cat="${esc(r.cat)}"><td>${iconHtml(r.icon, r.region)}</td><td><strong>${esc(r.currency)}</strong></td><td>${esc(r.regular)}</td><td><strong>${esc(r.sale)}</strong></td><td>${esc(r.notes)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-prices-table">
    <input type="search" placeholder="Filter ${items.length} Steam regions (e.g., Brazil, BRL, UK, Canada, Philippines, Japan)..." aria-label="Search Loftia regional prices">
    <select data-sort aria-label="Sort regional prices"><option value="default">Sort: Featured order</option><option value="num-desc">Sort: Highest USD equivalent</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="americas" aria-pressed="false">Americas (${amCount})</button>
      <button type="button" data-filter="europe" aria-pressed="false">Europe (${euCount})</button>
      <button type="button" data-filter="apac" aria-pressed="false">Asia-Pacific (${apCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-prices-table"><thead><tr><th>Region</th><th>Currency</th><th>Regular Steam Price</th><th>Winter Sale (20% Off)</th><th>Store &amp; Language Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderSystemSpecsTable() {
  const items = catalog.systemSpecs || [];
  const rows = items.map(s => `<tr><td><strong>${esc(s.tier)}</strong></td><td>${esc(s.os)}</td><td>${esc(s.cpu)}</td><td>${esc(s.ram)}</td><td>${esc(s.gpu)}</td><td>${esc(s.storage)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Spec Tier</th><th>OS</th><th>Processor</th><th>RAM</th><th>Graphics</th><th>Storage &amp; Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderResearchStationsSummaryTable() {
  const items = catalog.researchStationsSummary || [];
  const rows = items.map(s => `<tr><td>${iconHtml(s.icon, s.station)}</td><td>${esc(s.district)}</td><td>${esc(s.unlock)}</td><td><strong>${esc(s.scope)}</strong></td><td>${esc(s.keyUnlocks)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Research Station</th><th>District &amp; Landmark</th><th>Unlock Gate</th><th>Pages / Bundles</th><th>Headline Unlocks</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderResearchBundlesTable() {
  const items = catalog.researchBundles || [];
  const clCount = items.filter(b => b.cat === 'central-lake').length;
  const cfCount = items.filter(b => b.cat === 'community-farms').length;
  const ogCount = items.filter(b => b.cat === 'overgrowth').length;
  const muCount = items.filter(b => b.cat === 'museum').length;
  const rows = items.map((b, idx) => `<tr data-idx="${idx}" data-num="${assertFiniteNum(b.order, `${b.bundle}.order`)}" data-cat="${esc(b.cat)}"><td>${iconHtml(b.icon, b.bundle)}</td><td>${esc(b.station)} · ${esc(b.page)}</td><td>${esc(b.donations)}</td><td><strong>${esc(b.unlock)}</strong></td><td>${esc(b.notes)}</td></tr>`).join('');
  return `
  <div class="lf-filter-bar filter-bar" data-table="lf-research-table">
    <input type="search" placeholder="Search all ${items.length} bundles, fish, crops, relics or unlocks (e.g., Hammer, Rail Boots, Battery, Drip)..." aria-label="Search Loftia Research Station bundles">
    <select data-sort aria-label="Sort research bundles"><option value="default">Sort: Station &amp; page order</option><option value="az">Sort: A to Z</option><option value="za">Sort: Z to A</option></select>
    <div class="lf-filter-btns">
      <button type="button" data-filter="all" class="is-active" aria-pressed="true">All (${items.length})</button>
      <button type="button" data-filter="central-lake" aria-pressed="false">Central Lake (${clCount})</button>
      <button type="button" data-filter="community-farms" aria-pressed="false">Community Farms (${cfCount})</button>
      <button type="button" data-filter="overgrowth" aria-pressed="false">Overgrowth (${ogCount})</button>
      <button type="button" data-filter="museum" aria-pressed="false">Museum (${muCount})</button>
    </div>
    <span class="lf-filter-count" data-count aria-live="polite">${items.length} of ${items.length} entries</span>
  </div>
  <div class="table-wrap"><table id="lf-research-table"><thead><tr><th>Bundle</th><th>Station &amp; Page</th><th>Required Donations</th><th>Reward Unlock</th><th>Progression Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderResearchPageRewardsTable() {
  const items = catalog.researchPageRewards || [];
  const rows = items.map(r => `<tr><td>${iconHtml(r.icon, r.reward)}</td><td><strong>${esc(r.station)}</strong></td><td>${esc(r.page)}</td><td>${esc(r.value)}</td></tr>`).join('');
  return `<div class="table-wrap"><table><thead><tr><th>Page Completion Reward</th><th>Station</th><th>Page Requirement</th><th>Why It Matters</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

const estellaItems = catalog.estellaHolidayShop || [];
const estellaCountStr = String(estellaItems.length);
const estellaTotalDewStr = `${estellaItems.reduce((sum, item) => sum + assertFiniteNum(item.priceDew, `${item.name}.priceDew`), 0).toLocaleString('en-US')} Dew`;
const patchChangesCountStr = String((catalog.patchChanges || []).length);
const eaPatchCountStr = String((catalog.maintenanceWindows || []).filter(m => !/launch/i.test(m.release) && !/scheduled/i.test(m.status)).length);
const roadmapMilestonesCountStr = String((catalog.roadmapMilestones || []).length);
const materialsCountStr = String((catalog.materials || []).length);
const toolsCountStr = String((catalog.tools || []).length);
const questlineItems = catalog.questlineEntries || [];
const questlineTotalCountStr = String(questlineItems.length);
const mainQuestsCountStr = String(questlineItems.filter(q => q.cat !== 'side').length);
const sideQuestsCountStr = String(questlineItems.filter(q => q.cat === 'side').length);
const revSnap = catalog.reviewSnapshot || {};
const revEnPctStr = String(revSnap.englishPct ?? '');
const revEnCountStr = Number.isFinite(Number(revSnap.englishCount)) ? Number(revSnap.englishCount).toLocaleString('en-US') : '';
const revRecPctStr = String(revSnap.recentPct ?? '');
const revRecCountStr = Number.isFinite(Number(revSnap.recentCount)) ? Number(revSnap.recentCount).toLocaleString('en-US') : '';
const revAllCountStr = Number.isFinite(Number(revSnap.allLangCount)) ? Number(revSnap.allLangCount).toLocaleString('en-US') : '';
const urbexDoorsCountStr = String((catalog.urbexThemes || []).reduce((s, t) => s + Number(t.doors || 0), 0));
const urbexArtifactsCountStr = String((catalog.urbexArtifacts || []).length);
const gauntletsCountStr = String((catalog.gauntlets || []).length);
const fragmentOutfitsCountStr = String((catalog.fragmentOutfits || []).length);
const dailyTasksCountStr = String((catalog.dailyTasks || []).length);
const petStyleBundlesCountStr = String((catalog.petStyleBundles || []).length);
const housingPermitsCountStr = String((catalog.housingPermits || []).length);
const energyStationsCountStr = String((catalog.energyStations || []).length);
const regionalPricesCountStr = String((catalog.regionalPrices || []).length);
const researchStationsCountStr = String((catalog.researchStationsSummary || []).length);
const researchBundlesCountStr = String((catalog.researchBundles || []).length);
const researchPagesCountStr = String((catalog.researchPageRewards || []).length);

function expandDynamicText(str) {
  return String(str ?? '')
    .replaceAll('{{ESTELLA_COUNT}}', estellaCountStr)
    .replaceAll('{{ESTELLA_TOTAL_DEW}}', estellaTotalDewStr)
    .replaceAll('{{PATCH_CHANGES_COUNT}}', patchChangesCountStr)
    .replaceAll('{{EA_PATCH_COUNT}}', eaPatchCountStr)
    .replaceAll('{{ROADMAP_MILESTONES_COUNT}}', roadmapMilestonesCountStr)
    .replaceAll('{{MATERIALS_COUNT}}', materialsCountStr)
    .replaceAll('{{TOOLS_COUNT}}', toolsCountStr)
    .replaceAll('{{QUESTLINE_TOTAL_COUNT}}', questlineTotalCountStr)
    .replaceAll('{{MAIN_QUESTS_COUNT}}', mainQuestsCountStr)
    .replaceAll('{{SIDE_QUESTS_COUNT}}', sideQuestsCountStr)
    .replaceAll('{{REVIEW_EN_PCT}}', revEnPctStr)
    .replaceAll('{{REVIEW_EN_COUNT}}', revEnCountStr)
    .replaceAll('{{REVIEW_RECENT_PCT}}', revRecPctStr)
    .replaceAll('{{REVIEW_RECENT_COUNT}}', revRecCountStr)
    .replaceAll('{{REVIEW_ALL_COUNT}}', revAllCountStr)
    .replaceAll('{{URBEX_DOORS_COUNT}}', urbexDoorsCountStr)
    .replaceAll('{{URBEX_ARTIFACTS_COUNT}}', urbexArtifactsCountStr)
    .replaceAll('{{GAUNTLETS_COUNT}}', gauntletsCountStr)
    .replaceAll('{{FRAGMENT_OUTFITS_COUNT}}', fragmentOutfitsCountStr)
    .replaceAll('{{DAILY_TASKS_COUNT}}', dailyTasksCountStr)
    .replaceAll('{{PET_STYLES_COUNT}}', petStyleBundlesCountStr)
    .replaceAll('{{HOUSING_PERMITS_COUNT}}', housingPermitsCountStr)
    .replaceAll('{{ENERGY_STATIONS_COUNT}}', energyStationsCountStr)
    .replaceAll('{{REGIONAL_PRICES_COUNT}}', regionalPricesCountStr)
    .replaceAll('{{RESEARCH_STATIONS_COUNT}}', researchStationsCountStr)
    .replaceAll('{{RESEARCH_BUNDLES_COUNT}}', researchBundlesCountStr)
    .replaceAll('{{RESEARCH_PAGES_COUNT}}', researchPagesCountStr);
}

function expandTokens(html) {
  return expandDynamicText(html)
    .replaceAll('{{FISH_TABLE}}', renderFishTable)
    .replaceAll('{{MATERIALS_TABLE}}', renderMaterialsTable)
    .replaceAll('{{RECIPES_TABLE}}', renderRecipesTable)
    .replaceAll('{{CROPS_TABLE}}', renderCropsTable)
    .replaceAll('{{TOOLS_TABLE}}', renderToolsTable)
    .replaceAll('{{PETS_TABLE}}', renderPetsTable)
    .replaceAll('{{PET_LEVELS_TABLE}}', renderPetLevelsTable)
    .replaceAll('{{PERMITS_TABLE}}', renderPermitsTable)
    .replaceAll('{{QUESTS_TABLE}}', renderQuestsTable)
    .replaceAll('{{PLATFORMS_TABLE}}', renderPlatformsTable)
    .replaceAll('{{MAP_TABLE}}', renderMapTable)
    .replaceAll('{{REFERRAL_STATUS_TABLE}}', renderReferralStatusTable)
    .replaceAll('{{REFERRAL_REWARDS_TABLE}}', renderReferralRewardsTable)
    .replaceAll('{{DATAPADS_TABLE}}', renderDatapadsTable)
    .replaceAll('{{ESTELLA_SHOP_TABLE}}', renderEstellaShopTable)
    .replaceAll('{{SECRET_LOFTIAN_TABLE}}', renderSecretLoftianTable)
    .replaceAll('{{ROADMAP_TABLE}}', renderRoadmapTable)
    .replaceAll('{{ROADMAP_MILESTONES_TABLE}}', renderRoadmapMilestonesTable)
    .replaceAll('{{PATCH_HISTORY_TABLE}}', renderPatchHistoryTable)
    .replaceAll('{{PATCH_CHANGES_TABLE}}', renderPatchChangesTable)
    .replaceAll('{{MAINTENANCE_TABLE}}', renderMaintenanceTable)
    .replaceAll('{{MONEY_METHODS_TABLE}}', renderMoneyMethodsTable)
    .replaceAll('{{SELLING_CHANNELS_TABLE}}', renderSellingChannelsTable)
    .replaceAll('{{MONEY_STATIONS_TABLE}}', renderMoneyStationsTable)
    .replaceAll('{{CARBON_SOURCES_TABLE}}', renderCarbonSourcesTable)
    .replaceAll('{{CARBON_USES_TABLE}}', renderCarbonUsesTable)
    .replaceAll('{{SALVAGE_NODES_TABLE}}', renderSalvageNodesTable)
    .replaceAll('{{REFINING_LV3_TABLE}}', renderRefiningLv3Table)
    .replaceAll('{{QUESTLINE_TABLE}}', renderQuestlineTable)
    .replaceAll('{{REVIEW_SNAPSHOT_TABLE}}', renderReviewSnapshotTable)
    .replaceAll('{{REVIEW_DIMENSIONS_TABLE}}', renderReviewDimensionsTable)
    .replaceAll('{{REVIEW_PROS_CONS_TABLE}}', renderReviewProsConsTable)
    .replaceAll('{{URBEX_DOORS_TABLE}}', renderUrbexDoorsTable)
    .replaceAll('{{URBEX_ARTIFACTS_TABLE}}', renderUrbexArtifactsTable)
    .replaceAll('{{GAUNTLETS_TABLE}}', renderGauntletsTable)
    .replaceAll('{{FRAGMENT_OUTFITS_TABLE}}', renderFragmentOutfitsTable)
    .replaceAll('{{PET_FRAGMENTS_TABLE}}', renderPetFragmentsTable)
    .replaceAll('{{CHEST_TYPES_TABLE}}', renderChestTypesTable)
    .replaceAll('{{CHEST_DISTRICTS_TABLE}}', renderChestDistrictsTable)
    .replaceAll('{{TRADING_RULES_TABLE}}', renderTradingRulesTable)
    .replaceAll('{{TRADING_CHANNELS_TABLE}}', renderTradingChannelsTable)
    .replaceAll('{{TRADING_BENCHMARKS_TABLE}}', renderTradingBenchmarksTable)
    .replaceAll('{{DAILY_TASKS_TABLE}}', renderDailyTasksTable)
    .replaceAll('{{RESET_SCHEDULE_TABLE}}', renderResetScheduleTable)
    .replaceAll('{{WISHING_WELL_TABLE}}', renderWishingWellTable)
    .replaceAll('{{PET_STYLE_BUNDLES_TABLE}}', renderPetStyleBundlesTable)
    .replaceAll('{{PENGUIN_LEVELS_TABLE}}', renderPenguinLevelsTable)
    .replaceAll('{{PHOTO_MODE_TABLE}}', renderPhotoModeTable)
    .replaceAll('{{HOUSING_PERMITS_TABLE}}', renderHousingPermitsTable)
    .replaceAll('{{HOUSING_OPTIONS_TABLE}}', renderHousingOptionsTable)
    .replaceAll('{{FURNITURE_DISPOSAL_TABLE}}', renderFurnitureDisposalTable)
    .replaceAll('{{ENERGY_STATIONS_TABLE}}', renderEnergyStationsTable)
    .replaceAll('{{BATTERY_TIERS_TABLE}}', renderBatteryTiersTable)
    .replaceAll('{{WIND_TURBINE_STAGES_TABLE}}', renderWindTurbineStagesTable)
    .replaceAll('{{IRRIGATION_TRELLISES_TABLE}}', renderIrrigationTrellisesTable)
    .replaceAll('{{DOWNLOAD_CHANNELS_TABLE}}', renderDownloadChannelsTable)
    .replaceAll('{{REGIONAL_PRICES_TABLE}}', renderRegionalPricesTable)
    .replaceAll('{{SYSTEM_SPECS_TABLE}}', renderSystemSpecsTable)
    .replaceAll('{{RESEARCH_STATIONS_SUMMARY_TABLE}}', renderResearchStationsSummaryTable)
    .replaceAll('{{RESEARCH_BUNDLES_TABLE}}', renderResearchBundlesTable)
    .replaceAll('{{RESEARCH_PAGE_REWARDS_TABLE}}', renderResearchPageRewardsTable);
}

const pageBySlug = new Map(pages.map(p => [p.slug, p]));
const manifestBySlug = new Map(manifest.pages.map(p => [p.slug, p]));

function renderFigure(fig, eager = false) {
  if (!/^[a-z0-9/._-]+$/i.test(String(fig.src)) || String(fig.src).includes('..')) {
    throw new Error(`Invalid figure src: ${fig.src}`);
  }
  const w = assertFiniteNum(fig.width || 960, `figure.width (${fig.src})`);
  const h = assertFiniteNum(fig.height || 540, `figure.height (${fig.src})`);
  const src = `/assets/loftia/${esc(fig.src)}`;
  const loadAttr = eager ? 'fetchpriority="high"' : 'loading="lazy"';
  const cap = fig.caption ? `<figcaption>${esc(fig.caption)}</figcaption>` : '';
  return `<figure><img src="${src}" alt="${esc(fig.alt)}" width="${w}" height="${h}" ${loadAttr}>${cap}</figure>`;
}

function renderPage(page) {
  assertSafeSlug(page.slug, 'page.slug');
  const route = `/loftia/${page.slug}/`;
  const isTrust = Boolean(page.plain);
  const mEntry = manifestBySlug.get(page.slug) || {};
  const fullTitle = expandDynamicText(page.fullTitle || `${page.title} | Heartopia.Life`);
  const metaDesc = expandDynamicText(page.description || page.answer);
  const ogImage = page.image ? `https://heartopia.life/assets/loftia/${esc(page.image)}` : 'https://heartopia.life/assets/loftia/world.jpg';
  const usesFilter = Boolean(page.filterJs);

  let breadcrumbHtml = '';
  let ldJsonTag = '';
  if (!isTrust) {
    const label = page.shortTitle || page.title;
    breadcrumbHtml = `<nav class="lf-breadcrumb" aria-label="Breadcrumb"><a href="/loftia/">Loftia Guides</a><span aria-hidden="true">›</span><span class="bc-current" aria-current="page">${esc(label)}</span></nav>`;
    const bcSchema = safeJsonLd({
      '@context': 'https://schema.org',
      '@type': 'BreadcrumbList',
      itemListElement: [
        {'@type': 'ListItem', position: 1, name: 'Loftia Guides', item: 'https://heartopia.life/loftia/'},
        {'@type': 'ListItem', position: 2, name: label, item: `https://heartopia.life${route}`}
      ]
    });
    ldJsonTag = `<script type="application/ld+json">${bcSchema}</script>`;
    if (Array.isArray(page.faq) && page.faq.length) {
      const faqSchema = safeJsonLd({
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        mainEntity: page.faq.map(([q, a]) => ({
          '@type': 'Question',
          name: expandDynamicText(q),
          acceptedAnswer: {'@type': 'Answer', text: expandDynamicText(a)}
        }))
      });
      ldJsonTag += `\n  <script type="application/ld+json">${faqSchema}</script>`;
    }
  }

  const pageLang = page.lang || 'en';
  const faqHeading = pageLang === 'ja' ? 'よくある質問（FAQ）' : 'Frequently asked questions';
  const hasFaq = !isTrust && Array.isArray(page.faq) && page.faq.length > 0;
  const tocItems = page.sections.map(([title, , id], index) => {
    const secId = assertSafeSlug(id || `step-${index}`, `section id in ${page.slug}`);
    return `<a href="#${secId}">${esc(title)}</a>`;
  });
  if (hasFaq) tocItems.push(`<a href="#faq">${esc(faqHeading)}</a>`);
  const tocHtml = !isTrust && page.sections.length >= 4
    ? `<div class="toc" aria-label="On this page">${tocItems.join('')}</div>`
    : '';

  const heroHtml = page.heroFigure ? renderFigure(page.heroFigure, true) : (page.image ? renderFigure({src: page.image, alt: page.alt, width: page.imageWidth || 960, height: page.imageHeight || 540, caption: page.caption}, true) : '');
  const deferHeroToFirstSection = !isTrust && (page.format === 'fix' || page.format === 'beginner');
  const firstScreenExtra = page.firstScreenHtml ? expandTokens(page.firstScreenHtml) : '';

  const sectionHtml = page.sections.map(([title, body, id], index) => {
    const secId = assertSafeSlug(id || `step-${index}`, `section id in ${page.slug}`);
    const adSlot = !isTrust && index === 0 ? '<div id="heartopia_in_content" class="heartopia-ad-slot"></div>' : '';
    const extraHero = deferHeroToFirstSection && index === 0 ? heroHtml : '';
    return `<section id="${secId}"><h2>${esc(title)}</h2>${extraHero}${expandTokens(body)}</section>${adSlot}`;
  }).join('') + (hasFaq
    ? `<section id="faq" class="lf-faq-inline"><h2>${esc(faqHeading)}</h2><div class="lf-faq-list">${page.faq.map(([q, a]) => `<details><summary>${esc(expandDynamicText(q))}</summary><p>${esc(expandDynamicText(a))}</p></details>`).join('')}</div></section>`
    : '');

  const relatedSlugs = mEntry.related || page.related || ['fishing', 'materials', 'tools-upgrades', 'beginner-guide'];
  const relatedCards = relatedSlugs
    .filter(s => s !== page.slug && pageBySlug.has(s))
    .slice(0, 4)
    .map(s => {
      assertSafeSlug(s, 'related slug');
      const target = pageBySlug.get(s);
      const targetManifest = manifestBySlug.get(s);
      const iconSlug = assertSafeSlug(targetManifest?.icon || 'propeller', 'related icon');
      return `<a href="/loftia/${s}/"><span class="lf-icon-slot" aria-hidden="true"><img src="/assets/loftia/icons/${iconSlug}.webp" alt="" width="24" height="24" loading="lazy"></span><span class="related-copy"><strong>${esc(target.shortTitle || target.title)}</strong><span>${esc(expandDynamicText(target.cardHint || target.answer.slice(0, 96)))}</span></span></a>`;
    }).join('');

  const relatedBlock = isTrust ? '' : `
    <div id="heartopia_in_content_2" class="heartopia-ad-slot"></div>
    <h2>More Loftia guides</h2>
    <div class="related">${relatedCards}</div>
    <div id="heartopia_in_content_3" class="heartopia-ad-slot"></div>
  `;

  const scriptsInHead = isTrust ? analyticsScripts : `${headScripts}${usesFilter ? `\n${filterScriptTag}` : ''}`;
  const bodyClass = isTrust ? 'loftia-theme loftia-plain' : 'loftia-theme loftia-guide';
  const bodyAttr = isTrust ? ` class="${bodyClass}"` : ` class="${bodyClass}" data-format="${esc(page.format || 'other')}"`;
  const updatedLine = isTrust
    ? `<p class="lf-meta">Loftia Section · Updated ${esc(page.updated || catalog.updatedLabel)}</p>`
    : `<p class="lf-meta">Updated ${esc(page.updated || `${catalog.updatedLabel} · ${catalog.patch}`)}</p>`;

  const hreflangTags = page.slug === 'ja'
    ? `\n  <link rel="alternate" hreflang="en" href="https://heartopia.life/loftia/">\n  <link rel="alternate" hreflang="ja" href="https://heartopia.life/loftia/ja/">\n  <link rel="alternate" hreflang="x-default" href="https://heartopia.life/loftia/">`
    : '';

  const html = `<!doctype html>
<html lang="${esc(pageLang)}">
<head>
  <meta charset="utf-8">
  <script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>${esc(fullTitle)}</title>
  <meta name="description" content="${esc(metaDesc)}">
  <link rel="canonical" href="https://heartopia.life${route}">${hreflangTags}
  <meta property="og:title" content="${esc(page.title)}">
  <meta property="og:description" content="${esc(metaDesc)}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="https://heartopia.life${route}">
  <meta property="og:image" content="${ogImage}">
  <link rel="icon" href="/favicon.svg">
  <link rel="stylesheet" href="${esc(manifest.theme_css)}">
  ${ldJsonTag}
  ${scriptsInHead}
</head>
<body${bodyAttr}>
  <a class="skip" href="#main">Skip to content</a>
  ${renderHeader(page.slug)}
  <main id="main">
    <article>
      ${breadcrumbHtml}
      ${updatedLine}
      <h1>${esc(page.title)}</h1>
      ${page.answer ? `<p class="answer">${esc(expandDynamicText(page.answer))}</p>` : ''}
      ${firstScreenExtra}
      ${deferHeroToFirstSection ? '' : heroHtml}
      ${tocHtml}
      ${sectionHtml}
      ${relatedBlock}
    </article>
  </main>
  ${renderFooter(catalog)}
  ${isTrust ? '' : adUnits}
</body>
</html>`;
  return html.replaceAll('\r\n', '\n').replace(/[ \t]+$/gm, '');
}

for (const page of pages) {
  const dir = path.join('loftia', page.slug);
  fs.mkdirSync(dir, {recursive: true});
  fs.writeFileSync(path.join(dir, 'index.html'), renderPage(page));
}
fs.writeFileSync('loftia/index.html', renderHome({headScripts, adUnits}));
console.log(`Built ${pages.length + 1} Loftia pages (filterJsHash=${filterJsHash})`);

// Render root #more-games and /games/ directory from shared data/more-games.json
execFileSync('python', ['scripts/build_more_games.py'], {stdio: 'inherit'});
