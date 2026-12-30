import fs from 'node:fs';
import {manifest, groups} from './loftia-home.mjs';

const pages = JSON.parse(fs.readFileSync('data/loftia/pages.json', 'utf8'));
const catalog = JSON.parse(fs.readFileSync('data/loftia/catalog.json', 'utf8'));
const mediaSources = JSON.parse(fs.readFileSync('data/loftia/media-sources.json', 'utf8'));
const grouped = groups.flatMap(group => group.cards.map(card => card.slug));
const guidePages = pages.filter(page => !page.plain);
const trustPages = pages.filter(page => page.plain);

// 1. Verify data/loftia-pages.json covers hub + all inner pages 1:1
const manifestSlugs = manifest.pages.map(p => p.slug);
const expectedSlugs = ['', ...pages.map(p => p.slug)];
if (
  new Set(manifestSlugs).size !== manifestSlugs.length ||
  manifestSlugs.length !== expectedSlugs.length ||
  expectedSlugs.some(s => !manifestSlugs.includes(s))
) {
  throw new Error('data/loftia-pages.json must match hub + data/loftia/pages.json 1:1');
}

if (
  new Set(grouped).size !== grouped.length ||
  guidePages.some(page => !grouped.includes(page.slug)) ||
  grouped.some(slug => !guidePages.some(page => page.slug === slug))
) {
  throw new Error('Home task groups must cover each published Loftia guide exactly once');
}
if (groups.some(group => group.cards.some(card => !card.title?.trim() || !card.summary?.trim() || !card.icon?.trim()))) {
  throw new Error('Missing home task title, summary, or icon');
}

// 2. Verify recipe math, mapZones & media-sources icon count (H-01, M-01)
for (const r of catalog.recipes) {
  if (!Number.isFinite(r.sellPrice) || !Number.isFinite(r.rawValue) || !Number.isFinite(r.seedCost) || !Number.isFinite(r.netProfit)) {
    throw new Error(`Non-numeric recipe economy field in catalog.json: ${r.name}`);
  }
  if (r.sellPrice - r.rawValue !== r.netProfit) {
    throw new Error(`Recipe profit math mismatch for ${r.name}: ${r.sellPrice} - ${r.rawValue} !== ${r.netProfit}`);
  }
}
if (!Array.isArray(catalog.mapZones) || catalog.mapZones.length !== 16) {
  throw new Error(`catalog.json expected exactly 16 mapZones entries, got ${catalog.mapZones?.length}`);
}
const seenZoneNames = new Set();
const seenZoneCats = new Set();
for (const z of catalog.mapZones) {
  if (!z.name || !z.district || !z.unlock || !z.tools || !z.icon || !z.cat) {
    throw new Error(`Incomplete mapZone entry in catalog.json: ${JSON.stringify(z)}`);
  }
  if (seenZoneNames.has(z.name)) throw new Error(`Duplicate mapZone name: ${z.name}`);
  if (!fs.existsSync(`assets/loftia/icons/${z.icon}.webp`)) {
    throw new Error(`Missing mapZone icon file: assets/loftia/icons/${z.icon}.webp`);
  }
  seenZoneNames.add(z.name);
  seenZoneCats.add(z.cat);
}
for (const reqCat of ['city', 'gardens', 'gridfall', 'special']) {
  if (!seenZoneCats.has(reqCat)) throw new Error(`Missing mapZones category: ${reqCat}`);
}
if (!Array.isArray(catalog.datapads) || catalog.datapads.length !== 30) {
  throw new Error(`catalog.json expected exactly 30 datapads entries, got ${catalog.datapads?.length}`);
}
for (const [catKey, expCount] of [['city', 10], ['gardens', 10], ['gridfall', 10]]) {
  const got = catalog.datapads.filter(d => d.cat === catKey).length;
  if (got !== expCount) throw new Error(`catalog.datapads category ${catKey} expected ${expCount}, got ${got}`);
}
const seenDatapadIds = new Set();
const seenDatapadNames = new Set();
for (const d of catalog.datapads) {
  if (!d.id || !d.name || !d.district || !d.landmark || !d.gate || !d.route || !d.icon) {
    throw new Error(`Incomplete datapad entry in catalog.json: ${JSON.stringify(d)}`);
  }
  if (seenDatapadIds.has(d.id)) throw new Error(`Duplicate datapad id: ${d.id}`);
  if (seenDatapadNames.has(d.name)) throw new Error(`Duplicate datapad name: ${d.name}`);
  seenDatapadIds.add(d.id);
  seenDatapadNames.add(d.name);
  if (!fs.existsSync(`assets/loftia/icons/${d.icon}.webp`)) {
    throw new Error(`Missing datapad icon file: assets/loftia/icons/${d.icon}.webp`);
  }
}
if (!Array.isArray(catalog.estellaHolidayShop) || catalog.estellaHolidayShop.length !== 23) {
  throw new Error(`catalog.json expected exactly 23 estellaHolidayShop entries, got ${catalog.estellaHolidayShop?.length}`);
}
const seenEstellaNames = new Set();
let estellaTotalDew = 0;
for (const item of catalog.estellaHolidayShop) {
  if (!item.name || !Number.isInteger(item.priceDew) || item.priceDew <= 0 || !item.icon) {
    throw new Error(`Invalid estellaHolidayShop entry: ${JSON.stringify(item)}`);
  }
  if (seenEstellaNames.has(item.name)) throw new Error(`Duplicate estellaHolidayShop item: ${item.name}`);
  seenEstellaNames.add(item.name);
  estellaTotalDew += item.priceDew;
  if (!fs.existsSync(`assets/loftia/icons/${item.icon}.webp`)) {
    throw new Error(`Missing estellaHolidayShop icon file: assets/loftia/icons/${item.icon}.webp`);
  }
}
const estellaTotalText = `${estellaTotalDew.toLocaleString('en-US')} Dew`;
if (!Array.isArray(catalog.secretLoftianSteps) || catalog.secretLoftianSteps.length !== 11) {
  throw new Error(`catalog.json expected exactly 11 secretLoftianSteps entries, got ${catalog.secretLoftianSteps?.length}`);
}
for (let i = 0; i < catalog.secretLoftianSteps.length; i++) {
  const step = catalog.secretLoftianSteps[i];
  if (step.step !== i + 1 || !step.giver || !step.recipient || !step.clue || !step.district) {
    throw new Error(`Invalid secretLoftianSteps[${i}]: ${JSON.stringify(step)}`);
  }
  if (i > 0 && step.giver !== catalog.secretLoftianSteps[i - 1].recipient) {
    throw new Error(`Broken Secret Loftian chain at step ${step.step}: expected giver ${catalog.secretLoftianSteps[i - 1].recipient}, got ${step.giver}`);
  }
}
if (catalog.secretLoftianSteps[0].giver !== 'Pebble' || catalog.secretLoftianSteps[10].recipient !== 'Pebble') {
  throw new Error('Secret Loftian chain must start and end with Pebble');
}
if (!Array.isArray(catalog.futureRoadmap) || catalog.futureRoadmap.length < 6) {
  throw new Error(`catalog.json expected >=6 futureRoadmap entries, got ${catalog.futureRoadmap?.length}`);
}
for (const item of catalog.futureRoadmap) {
  if (!item.feature || !item.status || !item.details || !item.takeaway) {
    throw new Error(`Incomplete futureRoadmap entry: ${JSON.stringify(item)}`);
  }
}
if (!Array.isArray(catalog.patchHistory) || catalog.patchHistory.length < 6) {
  throw new Error(`catalog.json expected >=6 patchHistory entries, got ${catalog.patchHistory?.length}`);
}
for (const item of catalog.patchHistory) {
  if (!item.date || !item.release || !item.highlights) {
    throw new Error(`Incomplete patchHistory entry: ${JSON.stringify(item)}`);
  }
}
if (!Array.isArray(catalog.patchChanges) || catalog.patchChanges.length < 20) {
  throw new Error(`catalog.json expected >=20 patchChanges entries, got ${catalog.patchChanges?.length}`);
}
const seenPatchChangeCats = new Set();
for (const item of catalog.patchChanges) {
  if (!item.change || !item.icon || !item.patch || !item.date || !item.type || !item.cat || !item.impact) {
    throw new Error(`Incomplete patchChanges entry: ${JSON.stringify(item)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${item.icon}.webp`)) {
    throw new Error(`Missing patchChanges icon file: assets/loftia/icons/${item.icon}.webp`);
  }
  seenPatchChangeCats.add(item.cat);
}
for (const reqCat of ['patch6', 'frosted', 'patch5', 'patch4-3', 'patch2-1']) {
  if (!seenPatchChangeCats.has(reqCat)) throw new Error(`Missing patchChanges category: ${reqCat}`);
}
if (!Array.isArray(catalog.maintenanceWindows) || catalog.maintenanceWindows.length < 6) {
  throw new Error(`catalog.json expected >=6 maintenanceWindows entries, got ${catalog.maintenanceWindows?.length}`);
}
for (const m of catalog.maintenanceWindows) {
  if (!m.date || !m.release || !m.window || !m.downtime || !m.status) {
    throw new Error(`Incomplete maintenanceWindows entry: ${JSON.stringify(m)}`);
  }
}
if (!Array.isArray(catalog.moneyMethods) || catalog.moneyMethods.length < 5) {
  throw new Error(`catalog.json expected >=5 moneyMethods entries, got ${catalog.moneyMethods?.length}`);
}
for (const m of catalog.moneyMethods) {
  if (!m.stage || !m.method || !m.icon || !m.rate || !m.setup || !m.notes) {
    throw new Error(`Incomplete moneyMethods entry: ${JSON.stringify(m)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${m.icon}.webp`)) {
    throw new Error(`Missing moneyMethods icon file: assets/loftia/icons/${m.icon}.webp`);
  }
}
if (!Array.isArray(catalog.sellingChannels) || catalog.sellingChannels.length < 4) {
  throw new Error(`catalog.json expected >=4 sellingChannels entries, got ${catalog.sellingChannels?.length}`);
}
for (const s of catalog.sellingChannels) {
  if (!s.channel || !s.icon || !s.accepts || !s.payout || !s.notes) {
    throw new Error(`Incomplete sellingChannels entry: ${JSON.stringify(s)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${s.icon}.webp`)) {
    throw new Error(`Missing sellingChannels icon file: assets/loftia/icons/${s.icon}.webp`);
  }
}
if (!Array.isArray(catalog.moneyStations) || catalog.moneyStations.length < 3) {
  throw new Error(`catalog.json expected >=3 moneyStations entries, got ${catalog.moneyStations?.length}`);
}
for (const st of catalog.moneyStations) {
  if (!st.station || !st.icon || !st.unlock || !st.materials || !st.impact) {
    throw new Error(`Incomplete moneyStations entry: ${JSON.stringify(st)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${st.icon}.webp`)) {
    throw new Error(`Missing moneyStations icon file: assets/loftia/icons/${st.icon}.webp`);
  }
}
if (!Array.isArray(catalog.carbonFiberSources) || catalog.carbonFiberSources.length < 5) {
  throw new Error(`catalog.json expected >=5 carbonFiberSources entries, got ${catalog.carbonFiberSources?.length}`);
}
for (const src of catalog.carbonFiberSources) {
  if (!src.source || !src.icon || !src.yield || !src.gate || !src.respawn || !src.location) {
    throw new Error(`Incomplete carbonFiberSources entry: ${JSON.stringify(src)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${src.icon}.webp`)) {
    throw new Error(`Missing carbonFiberSources icon file: assets/loftia/icons/${src.icon}.webp`);
  }
}
if (!Array.isArray(catalog.carbonFiberUses) || catalog.carbonFiberUses.length < 7) {
  throw new Error(`catalog.json expected >=7 carbonFiberUses entries, got ${catalog.carbonFiberUses?.length}`);
}
let carbonUseItemSum = 0;
let carbonCoreCostSum = 0;
for (const u of catalog.carbonFiberUses) {
  if (!u.item || !u.icon || !u.station || !u.recipe || !u.priority || !u.cat || !Number.isInteger(u.itemCount) || u.itemCount <= 0) {
    throw new Error(`Invalid carbonFiberUses entry: ${JSON.stringify(u)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${u.icon}.webp`)) {
    throw new Error(`Missing carbonFiberUses icon file: assets/loftia/icons/${u.icon}.webp`);
  }
  carbonUseItemSum += u.itemCount;
  if (u.cat === 'core') {
    if (!Number.isInteger(u.carbonCost) || u.carbonCost <= 0) {
      throw new Error(`Core carbonFiberUses entry missing positive integer carbonCost: ${JSON.stringify(u)}`);
    }
    carbonCoreCostSum += u.carbonCost;
  }
}
if (carbonUseItemSum !== 19) {
  throw new Error(`carbonFiberUses itemCount sum must equal 19 verified recipes, got ${carbonUseItemSum}`);
}
if (carbonCoreCostSum !== 13) {
  throw new Error(`carbonFiberUses core carbonCost sum must equal 13 (2+3+3+5), got ${carbonCoreCostSum}`);
}
if (!Array.isArray(catalog.salvageNodes) || catalog.salvageNodes.length < 5) {
  throw new Error(`catalog.json expected >=5 salvageNodes entries, got ${catalog.salvageNodes?.length}`);
}
for (const n of catalog.salvageNodes) {
  if (!n.node || !n.icon || !n.tool || !n.respawn || !n.drops || !n.locations) {
    throw new Error(`Incomplete salvageNodes entry: ${JSON.stringify(n)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${n.icon}.webp`)) {
    throw new Error(`Missing salvageNodes icon file: assets/loftia/icons/${n.icon}.webp`);
  }
}
if (!Array.isArray(catalog.refiningLv3) || catalog.refiningLv3.length < 3) {
  throw new Error(`catalog.json expected >=3 refiningLv3 entries, got ${catalog.refiningLv3?.length}`);
}
for (const r3 of catalog.refiningLv3) {
  if (!r3.output || !r3.icon || !r3.input || !r3.timeEnergy || !r3.uses) {
    throw new Error(`Incomplete refiningLv3 entry: ${JSON.stringify(r3)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${r3.icon}.webp`)) {
    throw new Error(`Missing refiningLv3 icon file: assets/loftia/icons/${r3.icon}.webp`);
  }
}
const patchChangesCountStr = String(catalog.patchChanges.length);
const eaPatchCountStr = String(catalog.maintenanceWindows.filter(m => !/launch/i.test(m.release) && !/scheduled/i.test(m.status)).length);
if (!Array.isArray(catalog.roadmapMilestones) || catalog.roadmapMilestones.length < 14) {
  throw new Error(`catalog.json expected >=14 roadmapMilestones entries, got ${catalog.roadmapMilestones?.length}`);
}
const seenRoadmapCats = new Set();
for (const rm of catalog.roadmapMilestones) {
  if (!rm.milestone || !rm.icon || !rm.window || !rm.status || !rm.cat || !rm.details) {
    throw new Error(`Incomplete roadmapMilestones entry: ${JSON.stringify(rm)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${rm.icon}.webp`)) {
    throw new Error(`Missing roadmapMilestones icon file: assets/loftia/icons/${rm.icon}.webp`);
  }
  seenRoadmapCats.add(rm.cat);
}
for (const reqCat of ['next', 'confirmed', 'live', 'evaluating']) {
  if (!seenRoadmapCats.has(reqCat)) throw new Error(`Missing roadmapMilestones category: ${reqCat}`);
}
const roadmapMilestonesCountStr = String(catalog.roadmapMilestones.length);
if (!Array.isArray(catalog.questlineEntries) || catalog.questlineEntries.length !== 61) {
  throw new Error(`catalog.json expected exactly 61 questlineEntries (33 main + 28 side), got ${catalog.questlineEntries?.length}`);
}
const seenQuestCodes = new Set();
const seenQuestNames = new Set();
const questCatCounts = {act1: 0, act2: 0, act3: 0, act4: 0, side: 0};
for (const q of catalog.questlineEntries) {
  if (!q.code || !q.name || !q.stage || !q.cat || !q.district || !q.npc || !q.prereq || !q.unlocks || !q.icon) {
    throw new Error(`Incomplete questlineEntries item: ${JSON.stringify(q)}`);
  }
  if (seenQuestCodes.has(q.code)) throw new Error(`Duplicate questline code: ${q.code}`);
  if (seenQuestNames.has(q.name)) throw new Error(`Duplicate questline name: ${q.name}`);
  seenQuestCodes.add(q.code);
  seenQuestNames.add(q.name);
  if (!(q.cat in questCatCounts)) throw new Error(`Invalid questline category: ${q.cat}`);
  questCatCounts[q.cat] += 1;
  if (!fs.existsSync(`assets/loftia/icons/${q.icon}.webp`)) {
    throw new Error(`Missing questline icon file: assets/loftia/icons/${q.icon}.webp`);
  }
}
const mainQuestCountNum = questCatCounts.act1 + questCatCounts.act2 + questCatCounts.act3 + questCatCounts.act4;
if (mainQuestCountNum !== 33 || questCatCounts.side !== 28) {
  throw new Error(`Expected 33 main + 28 side quests, got ${mainQuestCountNum} main + ${questCatCounts.side} side`);
}
const questlineTotalStr = String(catalog.questlineEntries.length);
const mainQuestsCountStr = String(mainQuestCountNum);
const sideQuestsCountStr = String(questCatCounts.side);

const revSnap = catalog.reviewSnapshot;
if (!revSnap || !revSnap.checkedDate || !Number.isFinite(revSnap.englishPct) || !Number.isFinite(revSnap.englishCount) || !Number.isFinite(revSnap.recentPct) || !Number.isFinite(revSnap.recentCount) || !Number.isFinite(revSnap.allLangCount)) {
  throw new Error('catalog.json missing valid reviewSnapshot metrics');
}
if (!Array.isArray(catalog.reviewDimensions) || catalog.reviewDimensions.length < 6) {
  throw new Error(`catalog.json expected >=6 reviewDimensions entries, got ${catalog.reviewDimensions?.length}`);
}
for (const d of catalog.reviewDimensions) {
  if (!d.area || !d.icon || !d.verdict || !d.strengths || !d.tradeoffs) {
    throw new Error(`Incomplete reviewDimensions entry: ${JSON.stringify(d)}`);
  }
  if (!fs.existsSync(`assets/loftia/icons/${d.icon}.webp`)) {
    throw new Error(`Missing reviewDimensions icon file: assets/loftia/icons/${d.icon}.webp`);
  }
}
if (!Array.isArray(catalog.reviewProsCons) || catalog.reviewProsCons.length < 5) {
  throw new Error(`catalog.json expected >=5 reviewProsCons entries, got ${catalog.reviewProsCons?.length}`);
}
for (const pc of catalog.reviewProsCons) {
  if (!pc.topic || !pc.pro || !pc.con) {
    throw new Error(`Incomplete reviewProsCons entry: ${JSON.stringify(pc)}`);
  }
}
const actualIcons = fs.readdirSync('assets/loftia/icons').filter(f => f.endsWith('.webp')).length;
if (!Array.isArray(catalog.urbexThemes) || catalog.urbexThemes.length !== 3) {
  throw new Error(`catalog.json expected 3 urbexThemes entries, got ${catalog.urbexThemes?.length}`);
}
if (!Array.isArray(catalog.urbexArtifacts) || catalog.urbexArtifacts.length < 20) {
  throw new Error(`catalog.json expected >=20 urbexArtifacts entries, got ${catalog.urbexArtifacts?.length}`);
}
if (!Array.isArray(catalog.gauntlets) || catalog.gauntlets.length !== 19) {
  throw new Error(`catalog.json expected 19 gauntlets entries, got ${catalog.gauntlets?.length}`);
}
if (!Array.isArray(catalog.fragmentOutfits) || catalog.fragmentOutfits.length < 40) {
  throw new Error(`catalog.json expected >=40 fragmentOutfits entries, got ${catalog.fragmentOutfits?.length}`);
}
if (!Array.isArray(catalog.chestDistricts) || catalog.chestDistricts.length !== 4) {
  throw new Error(`catalog.json expected 4 chestDistricts entries, got ${catalog.chestDistricts?.length}`);
}
if (!Array.isArray(catalog.dailyTasks) || catalog.dailyTasks.length < 7) {
  throw new Error(`catalog.json expected >=7 dailyTasks entries, got ${catalog.dailyTasks?.length}`);
}
if (!Array.isArray(catalog.downloadChannels) || catalog.downloadChannels.length !== 7) {
  throw new Error(`catalog.json expected 7 downloadChannels entries, got ${catalog.downloadChannels?.length}`);
}
if (!Array.isArray(catalog.regionalPrices) || catalog.regionalPrices.length !== 9) {
  throw new Error(`catalog.json expected 9 regionalPrices entries, got ${catalog.regionalPrices?.length}`);
}
if (!Array.isArray(catalog.systemSpecs) || catalog.systemSpecs.length !== 5) {
  throw new Error(`catalog.json expected 5 systemSpecs entries, got ${catalog.systemSpecs?.length}`);
}
if (!Array.isArray(catalog.researchStationsSummary) || catalog.researchStationsSummary.length !== 4) {
  throw new Error(`catalog.json expected 4 researchStationsSummary entries, got ${catalog.researchStationsSummary?.length}`);
}
if (!Array.isArray(catalog.researchBundles) || catalog.researchBundles.length !== 26) {
  throw new Error(`catalog.json expected 26 researchBundles entries, got ${catalog.researchBundles?.length}`);
}
if (!Array.isArray(catalog.researchPageRewards) || catalog.researchPageRewards.length !== 9) {
  throw new Error(`catalog.json expected 9 researchPageRewards entries, got ${catalog.researchPageRewards?.length}`);
}
if (!Array.isArray(catalog.energyStations) || catalog.energyStations.length !== 8) {
  throw new Error(`catalog.json expected 8 energyStations entries, got ${catalog.energyStations?.length}`);
}
if (!Array.isArray(catalog.batteryTiers) || catalog.batteryTiers.length !== 4) {
  throw new Error(`catalog.json expected 4 batteryTiers entries, got ${catalog.batteryTiers?.length}`);
}
if (!Array.isArray(catalog.windTurbineStages) || catalog.windTurbineStages.length !== 4) {
  throw new Error(`catalog.json expected 4 windTurbineStages entries, got ${catalog.windTurbineStages?.length}`);
}
if (!Array.isArray(catalog.irrigationTrellises) || catalog.irrigationTrellises.length !== 3) {
  throw new Error(`catalog.json expected 3 irrigationTrellises entries, got ${catalog.irrigationTrellises?.length}`);
}
if (!Array.isArray(catalog.housingPermits) || catalog.housingPermits.length !== 11) {
  throw new Error(`catalog.json expected 11 housingPermits entries, got ${catalog.housingPermits?.length}`);
}
if (!Array.isArray(catalog.housingOptions) || catalog.housingOptions.length < 6) {
  throw new Error(`catalog.json expected >=6 housingOptions entries, got ${catalog.housingOptions?.length}`);
}
if (!Array.isArray(catalog.furnitureDisposal) || catalog.furnitureDisposal.length < 5) {
  throw new Error(`catalog.json expected >=5 furnitureDisposal entries, got ${catalog.furnitureDisposal?.length}`);
}
if (!Array.isArray(catalog.petStyleBundles) || catalog.petStyleBundles.length !== 7) {
  throw new Error(`catalog.json expected 7 petStyleBundles entries, got ${catalog.petStyleBundles?.length}`);
}
for (const arr of [catalog.urbexThemes, catalog.urbexArtifacts, catalog.gauntlets, catalog.fragmentOutfits, catalog.chestTypes, catalog.chestDistricts, catalog.tradingChannels, catalog.tradingBenchmarks, catalog.dailyTasks, catalog.wishingWellTiers, catalog.petStyleBundles, catalog.housingPermits, catalog.housingOptions, catalog.furnitureDisposal, catalog.energyStations, catalog.batteryTiers, catalog.windTurbineStages, catalog.irrigationTrellises, catalog.downloadChannels, catalog.regionalPrices, catalog.researchStationsSummary, catalog.researchBundles, catalog.researchPageRewards]) {
  for (const row of arr || []) {
    if (row.icon && !fs.existsSync(`assets/loftia/icons/${row.icon}.webp`)) {
      throw new Error(`Missing catalog icon file: assets/loftia/icons/${row.icon}.webp`);
    }
  }
}
const iconSource = mediaSources.assets.find(a => a.file === 'assets/loftia/icons/*.webp');
if (!iconSource || iconSource.count !== actualIcons) {
  throw new Error(`media-sources.json icon count (${iconSource?.count}) !== actual icons directory (${actualIcons})`);
}

const allEntries = [
  {slug: '', file: 'loftia/index.html', plain: false},
  ...pages.map(page => ({slug: page.slug, file: `loftia/${page.slug}/index.html`, plain: Boolean(page.plain)}))
];

const emojiRe = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}]/u;
const seenTitles = new Set();
const seenDescs = new Set();
const htmlCache = new Map();

function readCached(filePath) {
  if (!htmlCache.has(filePath)) {
    htmlCache.set(filePath, fs.readFileSync(filePath, 'utf8'));
  }
  return htmlCache.get(filePath);
}

for (const entry of allEntries) {
  const {file, slug, plain} = entry;
  if (!fs.existsSync(file)) throw new Error(`Missing output file: ${file}`);
  const html = readCached(file);

  // Pure LF output check (M-05)
  if (html.includes('\r')) {
    throw new Error(`Mixed/CRLF line endings detected in ${file}`);
  }

  // Unique title, meta description & exact canonical check (M-07)
  const title = html.match(/<title>([\s\S]*?)<\/title>/i)?.[1]?.trim();
  const desc = html.match(/<meta\s+name="description"\s+content="([^"]*)"/i)?.[1]?.trim();
  const canonical = html.match(/<link\s+rel="canonical"\s+href="([^"]*)"/i)?.[1]?.trim();
  const expectedCanonical = slug ? `https://heartopia.life/loftia/${slug}/` : 'https://heartopia.life/loftia/';
  if (!title || seenTitles.has(title)) throw new Error(`Missing or duplicate <title> in ${file}: ${title}`);
  if (!desc || seenDescs.has(desc)) throw new Error(`Missing or duplicate meta description in ${file}`);
  if (canonical !== expectedCanonical) throw new Error(`Canonical mismatch in ${file}: ${canonical} !== ${expectedCanonical}`);
  seenTitles.add(title);
  seenDescs.add(desc);

  // Full-page zero decorative emoji check (M-07)
  if (emojiRe.test(html)) throw new Error(`Decorative emoji found in ${file}`);

  // Parse all JSON-LD blocks (M-07)
  for (const [, rawJson] of html.matchAll(/<script\s+type="application\/ld\+json">([\s\S]*?)<\/script>/gi)) {
    try {
      JSON.parse(rawJson);
    } catch (err) {
      throw new Error(`Invalid JSON-LD in ${file}: ${err.message}`);
    }
  }

  // Theme & CSS checks (02 §2.1)
  const cssHrefs = [...html.matchAll(/<link[^>]+rel=["']stylesheet["'][^>]+href=["']([^"']+)["']/gi)].map(m => m[1]);
  if (!cssHrefs.includes('/assets/loftia/theme.css')) {
    throw new Error(`Missing /assets/loftia/theme.css in ${file}`);
  }
  if (slug === '' && !cssHrefs.includes('/assets/loftia/hub.css')) {
    throw new Error(`Hub missing /assets/loftia/hub.css in ${file}`);
  }
  if (slug !== '' && cssHrefs.includes('/assets/loftia/hub.css')) {
    throw new Error(`Inner page must not load hub.css: ${file}`);
  }
  if (cssHrefs.some(h => /assets\/(?!loftia\/)/.test(h) || /style\.css|home\.css/.test(h))) {
    throw new Error(`Unexpected legacy or foreign stylesheet in ${file}: ${cssHrefs.join(', ')}`);
  }
  if (!/<body[^>]+class="[^"]*\bloftia-theme\b/.test(html)) {
    throw new Error(`Body missing loftia-theme class in ${file}`);
  }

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

  // Verify internal links + #fragment targets exist (M-07)
  for (const [, rawHref] of html.matchAll(/href=["']([^"']+)["']/g)) {
    if (/^(https?:|mailto:)/i.test(rawHref)) continue;
    const [pathPart, hashPart] = rawHref.split('#');
    const clean = pathPart.split('?')[0];
    const target = clean === ''
      ? file
      : clean === '/'
        ? 'index.html'
        : clean.endsWith('/')
          ? clean.slice(1) + 'index.html'
          : clean.slice(1);
    if (!fs.existsSync(target)) throw new Error(`Broken internal link ${rawHref} in ${file}`);
    if (hashPart && target.endsWith('.html')) {
      const targetHtml = readCached(target);
      const idPat = new RegExp(`id=["']${hashPart.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}["']`);
      if (!idPat.test(targetHtml)) {
        throw new Error(`Broken fragment anchor #${hashPart} in ${rawHref} (referenced from ${file})`);
      }
    }
  }
  for (const [, src] of html.matchAll(/<img[^>]+src=["']([^"']+)/g)) {
    const clean = src.split('?')[0];
    if (!fs.existsSync(clean.slice(1))) throw new Error(`Missing media ${src} in ${file}`);
  }

  const nav = html.match(/<nav\b[^>]*aria-label="Loftia"[\s\S]*?<\/nav>/)?.[0] || '';
  if (!nav || [...nav.matchAll(/href="([^"]+)"/g)].some(match => !match[1].startsWith('/loftia/'))) {
    throw new Error(`Wrong game navigation in ${file}`);
  }

  // 5-block unified footer checks (02 §5.2)
  const footer = html.match(/<footer[\s\S]*?<\/footer>/)?.[0] || '';
  for (const reqHref of ['/loftia/about/', '/loftia/contact/', '/privacy/#loftia', '/#more-games', 'https://store.steampowered.com/app/2320980/Loftia/']) {
    if (!footer.includes(`href="${reqHref}"`)) throw new Error(`Footer missing ${reqHref} in ${file}`);
  }
  for (const reqText of ['Not affiliated with Qloud Games', 'Databases &amp; Daily Life', 'Tools, Quests &amp; Start', 'Recently Updated', 'Official Links']) {
    if (!footer.includes(reqText)) throw new Error(`Footer missing 5-block section "${reqText}" in ${file}`);
  }
  const footerLinkCount = (footer.match(/<a\b/g) || []).length;
  if (footerLinkCount < 15 || footerLinkCount > 25) {
    throw new Error(`Footer link count ${footerLinkCount} outside 15-25 range in ${file}`);
  }

  if (slug === '') {
    if (!html.includes(`All ${catalog.fish.length} fish locations`)) throw new Error('Hub fish count mismatch');
    if (!html.includes(`Map (${catalog.mapZones.length})`) || !html.includes(`${catalog.mapZones.length} zones`)) {
      throw new Error('Hub mapZones count mismatch');
    }
    if (!html.includes(estellaTotalText)) throw new Error(`Hub missing dynamic Estella total (${estellaTotalText})`);
    if (!html.includes('"@type":"FAQPage"')) throw new Error('Hub missing FAQPage JSON-LD');
    if (!html.includes('lf-updates-strip')) throw new Error('Hub missing Latest Updates strip');
    if (!html.includes('hreflang="ja" href="https://heartopia.life/loftia/ja/"')) throw new Error('Hub missing ja hreflang');
    if (!html.includes('hreflang="en" href="https://heartopia.life/loftia/"')) throw new Error('Hub missing en hreflang');
  }
  if (slug === 'frosted-skies') {
    const answerBlock = html.match(/<p class="answer">([\s\S]*?)<\/p>/i)?.[1] || '';
    const noticeBlock = html.match(/<p class="lf-notice">([\s\S]*?)<\/p>/i)?.[1] || '';
    const faqBlock = html.match(/<section id="faq"[\s\S]*?<\/section>/i)?.[0] || '';
    if (!desc.includes(estellaTotalText)) throw new Error(`${file} meta description missing dynamic Estella total (${estellaTotalText})`);
    if (!answerBlock.includes(estellaTotalText)) throw new Error(`${file} first-screen answer missing dynamic Estella total (${estellaTotalText})`);
    if (!noticeBlock.includes(estellaTotalText)) throw new Error(`${file} table notice missing dynamic Estella total (${estellaTotalText})`);
    if (!faqBlock.includes(estellaTotalText)) throw new Error(`${file} FAQ missing dynamic Estella total (${estellaTotalText})`);
  }
  if (slug === 'map') {
    if (!html.includes(estellaTotalText)) throw new Error(`${file} missing dynamic Estella total (${estellaTotalText})`);
  }
  if (html.includes('{{ESTELLA_') || html.includes('{{ROADMAP_TABLE}}') || html.includes('{{ROADMAP_MILESTONES_') || html.includes('{{PATCH_HISTORY_TABLE}}') || html.includes('{{PATCH_CHANGES_') || html.includes('{{MAINTENANCE_TABLE}}') || html.includes('{{EA_PATCH_COUNT}}') || html.includes('{{MONEY_METHODS_TABLE}}') || html.includes('{{SELLING_CHANNELS_TABLE}}') || html.includes('{{MONEY_STATIONS_TABLE}}') || html.includes('{{CARBON_') || html.includes('{{SALVAGE_NODES_TABLE}}') || html.includes('{{REFINING_LV3_TABLE}}') || html.includes('{{MATERIALS_COUNT}}') || html.includes('{{TOOLS_COUNT}}') || html.includes('{{QUESTLINE_') || html.includes('{{MAIN_QUESTS_COUNT}}') || html.includes('{{SIDE_QUESTS_COUNT}}') || html.includes('{{REVIEW_') || html.includes('{{URBEX_') || html.includes('{{GAUNTLETS_') || html.includes('{{FRAGMENT_') || html.includes('{{PET_FRAGMENTS') || html.includes('{{CHEST_') || html.includes('{{TRADING_') || html.includes('{{DAILY_') || html.includes('{{RESET_SCHEDULE') || html.includes('{{WISHING_WELL') || html.includes('{{PET_STYLE') || html.includes('{{PENGUIN_LEVELS') || html.includes('{{PHOTO_MODE') || html.includes('{{HOUSING_') || html.includes('{{FURNITURE_DISPOSAL') || html.includes('{{ENERGY_STATIONS') || html.includes('{{BATTERY_TIERS') || html.includes('{{WIND_TURBINE_STAGES') || html.includes('{{IRRIGATION_TRELLISES') || html.includes('{{DOWNLOAD_CHANNELS') || html.includes('{{REGIONAL_PRICES') || html.includes('{{SYSTEM_SPECS') || html.includes('{{RESEARCH_STATIONS') || html.includes('{{RESEARCH_BUNDLES') || html.includes('{{RESEARCH_PAGE_REWARDS')) {
    throw new Error(`Unexpanded dynamic token in ${file}`);
  }
  if (slug === 'urbex') {
    for (const secId of ['unlock-keycard', 'all-11-doors', 'computer-for-dummies', 'lockboxes-chests', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('Urbex Keycard') || !html.includes('Computer for Dummies')) {
      throw new Error(`${file} missing FAQPage or core Urbex facts`);
    }
  }
  if (slug === 'gauntlets') {
    for (const secId of ['frosted-skies-gauntlets', 'coop-and-glider-rules', 'solo-and-clear-tips', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('Bonk, Bonk, Bonk') || !html.includes('Pretty Fly')) {
      throw new Error(`${file} missing FAQPage or Frosted Skies gauntlets`);
    }
  }
  if (slug === 'item-fragments') {
    for (const secId of ['fragment-thresholds', 'best-farming-sources', 'particle-accelerator', 'pet-fragments', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('Particle Accelerator') || !html.includes('Rust Resistant Alloy')) {
      throw new Error(`${file} missing FAQPage or Particle Accelerator facts`);
    }
  }
  if (slug === 'treasure-chests') {
    for (const secId of ['chest-types-keys', 'district-routes', 'fast-keys-trap', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('250 Dew') || !html.includes('5,000 Dew')) {
      throw new Error(`${file} missing FAQPage or Cella key pricing facts`);
    }
  }
  if (slug === 'trading') {
    for (const secId of ['how-to-trade', 'rules-and-limits', 'trade-vs-vending', 'fair-trade-benchmarks', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('/trade') || !html.includes('100 meters')) {
      throw new Error(`${file} missing FAQPage or official trading rules`);
    }
  }
  if (slug === 'download') {
    for (const secId of ['official-download', 'android-mobile', 'regional-pricing', 'system-requirements', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('R$ 88,99') || !html.includes('R$ 71,19') || !html.includes('Intel-based Macs are not supported') || !html.includes('steam-mac-sysreq-en.webp')) {
      throw new Error(`${file} missing FAQPage or verified download / BRL pricing / Apple Silicon Mac facts`);
    }
  }
  if (slug === 'research-stations') {
    for (const secId of ['station-locations', 'priority-order', 'page-rewards', 'bundle-bottlenecks', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('All (26)') || !html.includes('Anadromous Odyssey') || !html.includes('Sightless Seekers') || !html.includes('Refining Station Lvl.3')) {
      throw new Error(`${file} missing FAQPage or verified 26-bundle Research Stations facts`);
    }
  }
  if (slug === 'wind-turbine') {
    for (const secId of ['build-turbine-project', 'battery-upgrades', 'weather-energy-permits', 'drip-irrigator-trellises', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('Build Turbine') || !html.includes('Sightless Seekers') || !html.includes('150%')) {
      throw new Error(`${file} missing FAQPage or verified wind turbine / battery / drip irrigator facts`);
    }
  }
  if (slug === 'housing') {
    for (const secId of ['second-island', 'walls-architect', 'dome-house-shops', 'sell-furniture', 'house-showcase', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('20,000 Dew + 50 Bloom') || !html.includes('200 Sols') || !html.includes('75 Bloom')) {
      throw new Error(`${file} missing FAQPage or verified housing facts`);
    }
  }
  if (slug === 'daily-checklist') {
    for (const secId of ['reset-times', 'contribution-bins-sols', 'wishing-well', 'faq']) {
      if (!html.includes(`id="${secId}"`)) throw new Error(`${file} missing required section #${secId}`);
    }
    if (!html.includes('"@type":"FAQPage"') || !html.includes('03:00 UTC') || !html.includes('Wishing Well')) {
      throw new Error(`${file} missing FAQPage or daily reset facts`);
    }
  }
  if (slug === 'questline') {
    for (const secId of ['act-breakdown', 'key-side-chains', 'stuck-checkpoints', 'endgame-and-counts', 'faq']) {
      if (!html.includes(`id="${secId}"`)) {
        throw new Error(`${file} missing required section #${secId}`);
      }
    }
    const answerBlock = html.match(/<p class="answer">([\s\S]*?)<\/p>/i)?.[1] || '';
    const filterBlock = html.match(/<div class="lf-filter-bar[\s\S]*?<\/div>\s*<span[^>]*data-count[\s\S]*?<\/span>/i)?.[0] || '';
    const faqBlock = html.match(/<section id="faq"[\s\S]*?<\/section>/i)?.[0] || '';
    if (!desc.includes(`${mainQuestsCountStr} main quests`) || !desc.includes(`${sideQuestsCountStr} side quests`)) {
      throw new Error(`${file} meta description missing dynamic quest counts (${mainQuestsCountStr} / ${sideQuestsCountStr})`);
    }
    if (!answerBlock.includes('Rooting for Survival') || !answerBlock.includes(`${questlineTotalStr} active quests`)) {
      throw new Error(`${file} first-screen answer missing finale quest or dynamic questline total`);
    }
    if (!filterBlock.includes(`All (${questlineTotalStr})`) || !filterBlock.includes(`${questlineTotalStr} of ${questlineTotalStr} entries`)) {
      throw new Error(`${file} filter bar missing dynamic questline count (${questlineTotalStr})`);
    }
    if (!html.includes('"@type":"FAQPage"') || !faqBlock.includes('Rooting for Survival')) {
      throw new Error(`${file} missing FAQPage JSON-LD or finale quest FAQ entry`);
    }
  }
  if (slug === 'review') {
    for (const secId of ['verdict-breakdown', 'pros-cons', 'playtime-depth', 'buy-or-wait', 'faq']) {
      if (!html.includes(`id="${secId}"`)) {
        throw new Error(`${file} missing required section #${secId}`);
      }
    }
    const answerBlock = html.match(/<p class="answer">([\s\S]*?)<\/p>/i)?.[1] || '';
    const faqBlock = html.match(/<section id="faq"[\s\S]*?<\/section>/i)?.[0] || '';
    const enCountFmt = revSnap.englishCount.toLocaleString('en-US');
    const allCountFmt = revSnap.allLangCount.toLocaleString('en-US');
    if (!desc.includes(`${revSnap.englishPct}% Very Positive`) || !desc.includes(enCountFmt)) {
      throw new Error(`${file} meta description missing dynamic Steam review score (${revSnap.englishPct}% / ${enCountFmt})`);
    }
    if (!answerBlock.includes(`${revSnap.englishPct}%`) || !answerBlock.includes(enCountFmt)) {
      throw new Error(`${file} first-screen answer missing dynamic Steam review figures`);
    }
    if (!html.includes(allCountFmt) || !html.includes('/loftia/buying-checklist/') || !html.includes('/loftia/questline/')) {
      throw new Error(`${file} missing all-language review total or key cross-links`);
    }
    if (!html.includes('"@type":"FAQPage"') || !faqBlock.includes(`${revSnap.englishPct}%`)) {
      throw new Error(`${file} missing FAQPage JSON-LD or Steam score FAQ entry`);
    }
  }
  if (slug === 'roadmap') {
    for (const secId of ['patch-6-deadlines', 'confirmed-2027', 'platforms-10-window', 'shape-roadmap', 'faq']) {
      if (!html.includes(`id="${secId}"`)) {
        throw new Error(`${file} missing required section #${secId}`);
      }
    }
    const answerBlock = html.match(/<p class="answer">([\s\S]*?)<\/p>/i)?.[1] || '';
    const filterBlock = html.match(/<div class="lf-filter-bar[\s\S]*?<\/div>\s*<span[^>]*data-count[\s\S]*?<\/span>/i)?.[0] || '';
    const faqBlock = html.match(/<section id="faq"[\s\S]*?<\/section>/i)?.[0] || '';
    if (!desc.includes(`${roadmapMilestonesCountStr} tracked Early Access milestones`)) {
      throw new Error(`${file} meta description missing dynamic roadmapMilestones count (${roadmapMilestonesCountStr})`);
    }
    if (!answerBlock.includes('December 29, 2026') || !answerBlock.includes('Study Cafe')) {
      throw new Error(`${file} first-screen answer missing Patch #6 date or confirmed 2027 features`);
    }
    if (!filterBlock.includes(`All (${roadmapMilestonesCountStr})`) || !filterBlock.includes(`${roadmapMilestonesCountStr} of ${roadmapMilestonesCountStr} entries`)) {
      throw new Error(`${file} filter bar missing dynamic roadmapMilestones count (${roadmapMilestonesCountStr})`);
    }
    if (!html.includes('/loftia/map/') || !html.includes('/loftia/updates/')) {
      throw new Error(`${file} missing world-map disambiguation link or updates cross-link`);
    }
    if (!html.includes('"@type":"FAQPage"') || !faqBlock.includes('Patch #6')) {
      throw new Error(`${file} missing FAQPage JSON-LD or Patch #6 FAQ entry`);
    }
  }
  if (slug === 'carbon-fiber') {
    for (const secId of ['hammer-lv3-path', 'farming-route', 'all-uses-budget', 'faq']) {
      if (!html.includes(`id="${secId}"`)) {
        throw new Error(`${file} missing required section #${secId}`);
      }
    }
    const answerBlock = html.match(/<p class="answer">([\s\S]*?)<\/p>/i)?.[1] || '';
    const noticeBlock = html.match(/<p class="lf-notice">([\s\S]*?)<\/p>/i)?.[1] || '';
    if (!answerBlock.includes('Carbon Fibre') || !answerBlock.includes('The Art of Letting Go')) {
      throw new Error(`${file} first-screen answer missing Carbon Fibre alias or quest reward`);
    }
    if (!noticeBlock.includes('19 crafting recipes') || !noticeBlock.includes('13 Carbon Fiber')) {
      throw new Error(`${file} dynamic budget notice mismatch`);
    }
    if (!html.includes('"@type":"FAQPage"')) throw new Error(`${file} missing FAQPage JSON-LD`);
  }
  if (slug === 'materials') {
    for (const secId of ['ivy-lignin', 'gridfall-materials', 'drill-machine-gears', 'early-materials', 'faq']) {
      if (!html.includes(`id="${secId}"`)) {
        throw new Error(`${file} missing required section #${secId}`);
      }
    }
    if (!html.includes(`All (${catalog.materials.length})`) || !html.includes('Drill Machine') || !html.includes('Rusty Tools') || !html.includes('/loftia/carbon-fiber/')) {
      throw new Error(`${file} missing upgraded materials count, Drill Machine node table, or Carbon Fiber cross-link`);
    }
    if (!html.includes('"@type":"FAQPage"')) throw new Error(`${file} missing FAQPage JSON-LD`);
  }
  if (slug === 'tools-upgrades') {
    if (!html.includes(`All (${catalog.tools.length})`) || !html.includes('Refining Station Lv.3') || !html.includes('Advanced Mechanics') || !html.includes('3 Rust Resistant Alloy')) {
      throw new Error(`${file} missing Refining Station Lv.3 or verified Hammer Lv.3 recipe`);
    }
    if (!html.includes('"@type":"FAQPage"')) throw new Error(`${file} missing FAQPage JSON-LD`);
  }
  if (slug === 'updates') {
    const answerBlock = html.match(/<p class="answer">([\s\S]*?)<\/p>/i)?.[1] || '';
    const filterBlock = html.match(/<div class="lf-filter-bar[\s\S]*?<\/div>\s*<span[^>]*data-count[\s\S]*?<\/span>/i)?.[0] || '';
    const faqBlock = html.match(/<section id="faq"[\s\S]*?<\/section>/i)?.[0] || '';
    if (!desc.includes(`${eaPatchCountStr} Early Access patches`) || !desc.includes(`${patchChangesCountStr} key changes`)) {
      throw new Error(`${file} meta description missing dynamic patch counts (${eaPatchCountStr} / ${patchChangesCountStr})`);
    }
    if (!answerBlock.includes(`${patchChangesCountStr} key changes`) || !answerBlock.includes(`${eaPatchCountStr} official patches`)) {
      throw new Error(`${file} first-screen answer missing dynamic patch counts`);
    }
    if (!filterBlock.includes(`All (${patchChangesCountStr})`) || !filterBlock.includes(`${patchChangesCountStr} of ${patchChangesCountStr} entries`)) {
      throw new Error(`${file} filter bar missing dynamic patchChanges count (${patchChangesCountStr})`);
    }
    if (!html.includes('"@type":"FAQPage"') || !faqBlock.includes(`${eaPatchCountStr} official Early Access updates`)) {
      throw new Error(`${file} missing FAQPage JSON-LD or dynamic FAQ patch count`);
    }
    if (html.includes('support@loftia.gg')) {
      throw new Error(`${file} must not expose raw support@loftia.gg email (triggers CF email obfuscation)`);
    }
  }
  if (slug === 'money-making') {
    for (const secId of ['best-money-loops', 'crops-dew-hour', 'selling-and-dew-cap', 'kun-shop', 'hydrofarms', 'faq']) {
      if (!html.includes(`id="${secId}"`)) {
        throw new Error(`${file} missing required section #${secId}`);
      }
    }
    if (!html.includes('"@type":"FAQPage"')) throw new Error(`${file} missing FAQPage JSON-LD`);
    if (!html.includes(`All (${catalog.recipes.length})`) || !html.includes(`All (${catalog.crops.length})`)) {
      throw new Error(`${file} missing dynamic recipes/crops filter counts`);
    }
    if (!html.includes('Shipping Bin') || !html.includes('30,000 Dew') || !html.includes('3 Carbon Fiber, 3 Circuit Boards, 2 Glass')) {
      throw new Error(`${file} missing verified money-making / Shipping Bin / Hydrofarm facts`);
    }
  }
  if (slug === 'platforms') {
    if (!html.includes('Study Cafe, Clubs &amp; NPC Friendships') || !html.includes('Frosted Skies (Content Update #1)')) {
      throw new Error(`${file} missing expanded futureRoadmap or patchHistory content`);
    }
  }
  if (slug === 'ja') {
    if (!html.includes('<html lang="ja">')) throw new Error('JA page missing lang="ja"');
    if (!html.includes('hreflang="en" href="https://heartopia.life/loftia/"')) throw new Error('JA page missing en hreflang');
    if (!html.includes('hreflang="ja" href="https://heartopia.life/loftia/ja/"')) throw new Error('JA page missing ja hreflang');
    if (!html.includes(estellaTotalText)) throw new Error(`JA page missing dynamic Estella total (${estellaTotalText})`);
    if (!html.includes('"@type":"FAQPage"')) throw new Error('JA page missing FAQPage JSON-LD');
    if (!html.includes('<section id="faq"')) throw new Error('JA page missing visible #faq section');
    if (!html.includes('id="ja-wind-energy"') || !html.includes('/loftia/wind-turbine/')) throw new Error('JA page missing #ja-wind-energy section or wind-turbine cross-link');
  }
  if (slug && !plain) {
    if (!html.includes('"@type":"BreadcrumbList"')) throw new Error(`Inner page missing BreadcrumbList: ${file}`);
  }
}

// 3. Verify sitemap.xml includes all 18 Loftia URLs without duplicates (M-07)
const sitemapXml = fs.readFileSync('sitemap.xml', 'utf8');
const sitemapLocs = [...sitemapXml.matchAll(/<loc>(https:\/\/heartopia\.life\/loftia\/[^<]*)<\/loc>/g)].map(m => m[1]);
const expectedUrls = allEntries.map(e => (e.slug ? `https://heartopia.life/loftia/${e.slug}/` : 'https://heartopia.life/loftia/'));
if (new Set(sitemapLocs).size !== sitemapLocs.length || sitemapLocs.length !== expectedUrls.length) {
  throw new Error(`sitemap.xml Loftia URL count mismatch: got ${sitemapLocs.length}, expected ${expectedUrls.length}`);
}
for (const u of expectedUrls) {
  if (!sitemapLocs.includes(u)) throw new Error(`sitemap.xml missing Loftia URL: ${u}`);
}

const privacyHtml = fs.readFileSync('privacy/index.html', 'utf8');
if (!privacyHtml.includes('id="loftia"')) throw new Error('privacy/index.html missing id="loftia" anchor');

const homeSection = fs.readFileSync('index.html', 'utf8')
  .match(/<section id="more-games"[\s\S]*?<\/section>/)?.[0] || '';
const gamesDir = fs.readFileSync('games/index.html', 'utf8');
if (!homeSection.includes('href="/games/"') || !gamesDir.includes('href="/loftia/"')) {
  throw new Error('Invalid root More games or /games/ Loftia recommendation');
}

console.log(`Loftia strict checks PASS: ${allEntries.length} pages, ${actualIcons} icons, ${catalog.recipes.length} verified recipes, sitemap & fragments verified`);
