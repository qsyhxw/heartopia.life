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
  if (page.slug === 'updates') {
    const expectedMilestones = (data.countdown_milestones || []).length;
    if (!expectedMilestones) throw new Error('data/petit-planet-pages.json missing countdown_milestones');
    if (!html.includes('id="pp-countdown-app"')) throw new Error('Updates page missing #pp-countdown-app container');
    const serverBtnCount = (html.match(/data-server-btn="/g) || []).length;
    if (serverBtnCount !== (data.servers || []).length) {
      throw new Error(`Updates page server switcher count mismatch: got ${serverBtnCount}, expected ${(data.servers || []).length}`);
    }
    const rowCount = (html.match(/data-milestone-row="/g) || []).length;
    if (rowCount !== expectedMilestones) {
      throw new Error(`Updates page milestone row count mismatch: got ${rowCount}, expected ${expectedMilestones}`);
    }
    if (!/src="\/assets\/petit-planet\/updates-countdown\.js\?v=[a-f0-9]{10}"/.test(html)) {
      throw new Error('Updates page missing versioned updates-countdown.js script');
    }
  }
  if (page.slug === 'loomix-mart') {
    const picks = data.loomix_starry_picks || [];
    if (!picks.length) throw new Error('data/petit-planet-pages.json missing loomix_starry_picks');
    const hat = picks.find(i => i.slug === 'starlight-parade-hat');
    if (!hat) throw new Error('loomix_starry_picks missing starlight-parade-hat');
    const outfitTotal = picks.filter(i => i.category === 'outfit').reduce((s, i) => s + Number(i.footprints), 0);
    const coreTotal = picks.filter(i => i.category === 'outfit' && i.core_outfit).reduce((s, i) => s + Number(i.footprints), 0);
    const decorTotal = picks.filter(i => i.category === 'decor').reduce((s, i) => s + Number(i.footprints), 0);
    const grandTotal = picks.reduce((s, i) => s + Number(i.footprints), 0);
    if (outfitTotal + decorTotal !== grandTotal) {
      throw new Error(`Starry Surprise Picks arithmetic mismatch: ${outfitTotal}+${decorTotal} != ${grandTotal}`);
    }
    const fmtNum = n => Number(n).toLocaleString('en-US');
    const metaDesc = html.match(/<meta name="description" content="([^"]*)"/i)?.[1] || '';
    const answerBox = html.match(/<div class="answer-box">([\s\S]*?)<\/div>/i)?.[1] || '';
    const tableSec = html.match(/<section id="starlight-parade">([\s\S]*?)<\/section>/i)?.[1] || '';
    const faqSec = html.match(/<section id="faq">([\s\S]*?)<\/section>/i)?.[1] || '';
    for (const [label, block, tokens] of [
      ['meta description', metaDesc, [fmtNum(hat.footprints), String(picks.length), fmtNum(grandTotal)]],
      ['answer-box', answerBox, ['Starlight Parade Hat', fmtNum(hat.footprints), fmtNum(outfitTotal), fmtNum(grandTotal)]],
      ['starlight-parade section', tableSec, [fmtNum(coreTotal), fmtNum(outfitTotal), fmtNum(decorTotal), fmtNum(grandTotal)]],
      ['faq section', faqSec, [fmtNum(hat.footprints), fmtNum(outfitTotal), fmtNum(grandTotal)]],
    ]) {
      for (const tok of tokens) {
        if (!block.includes(tok)) {
          throw new Error(`loomix-mart ${label} missing expected dynamic value "${tok}"`);
        }
      }
    }
  }

  if (page.slug === 'map') {
    const ms = data.map_specs || {};
    if (!ms.width || !ms.height || !ms.chunk_load_limit) throw new Error('data/petit-planet-pages.json missing map_specs');
    const footprints = ms.footprints || [];
    const presets = ms.presets || [];
    if (!footprints.length || !presets.length) throw new Error('map_specs missing footprints or presets');
    const fmtNum = n => Number(n).toLocaleString('en-US');
    const dims = `${ms.width}x${ms.height}`;
    const dimsMul = `${ms.width}×${ms.height}`;
    const capStr = fmtNum(ms.chunk_load_limit);
    const metaDesc = html.match(/<meta name="description" content="([^"]*)"/i)?.[1] || '';
    const answerBox = html.match(/<div class="answer-box">([\s\S]*?)<\/div>/i)?.[1] || '';
    const plannerSec = html.match(/<section id="planner-tool"[\s\S]*?<\/section>/i)?.[0] || '';
    const decodeBasic = s => s.replaceAll('&amp;', '&').replaceAll('&quot;', '"').replaceAll('&#x27;', "'");
    const footprintsSec = decodeBasic(html.match(/<section id="footprints">([\s\S]*?)<\/section>/i)?.[1] || '');
    const ideasSec = decodeBasic(html.match(/<section id="layout-ideas">([\s\S]*?)<\/section>/i)?.[1] || '');
    const faqSec = decodeBasic(html.match(/<section id="faq">([\s\S]*?)<\/section>/i)?.[1] || '');
    for (const [label, block, tokens] of [
      ['meta description', metaDesc, [dims, capStr]],
      ['answer-box', answerBox, [dimsMul, capStr, `Layer ${ms.max_total_layer}`]],
      ['planner-tool section', plannerSec, ['id="pp-map-planner"', 'data-config="', capStr]],
      ['footprints section', footprintsSec, footprints.map(f => f.size)],
      ['layout-ideas section', ideasSec, presets.map(p => p.name)],
      ['faq section', faqSec, [dims, capStr, `Layer ${ms.max_total_layer}`]],
    ]) {
      for (const tok of tokens) {
        if (!block.includes(tok)) {
          throw new Error(`map ${label} missing expected dynamic value "${tok}"`);
        }
      }
    }
    const presetBtnCount = (plannerSec.match(/data-preset-btn="/g) || []).length;
    if (presetBtnCount !== presets.length) {
      throw new Error(`map preset button count mismatch: got ${presetBtnCount}, expected ${presets.length}`);
    }
    if (!/src="\/assets\/petit-planet\/map-planner\.js\?v=[a-f0-9]{10}"/.test(html)) {
      throw new Error('map page missing versioned map-planner.js script');
    }
  }

  if (page.slug === 'codes' || page.slug === 'ja/codes') {
    if (!/src="\/assets\/petit-planet\/codes-copy\.js\?v=[a-f0-9]{10}"/.test(html)) {
      throw new Error(`${file} missing versioned codes-copy.js script`);
    }
    if (!html.includes('hreflang="en" href="https://heartopia.life/petit-planet/codes/"') || !html.includes('hreflang="ja" href="https://heartopia.life/petit-planet/ja/codes/"')) {
      throw new Error(`${file} missing bidirectional en/ja hreflang pair for codes`);
    }
    if (page.slug === 'ja/codes' && !html.includes('data-copied-label="コピー済み"')) {
      throw new Error('ja/codes missing localized Japanese data-copied-label on copy buttons');
    }
  }

  if (page.slug === 'flower-breeding' || page.slug === 'zh-tw/flower-breeding') {
    const families = data.flower_families || [];
    if (families.length < 14) throw new Error(`data/petit-planet-pages.json flower_families expected >= 14, got ${families.length}`);
    if (!html.includes('hreflang="en" href="https://heartopia.life/petit-planet/flower-breeding/"') || !html.includes('hreflang="zh-Hant" href="https://heartopia.life/petit-planet/zh-tw/flower-breeding/"')) {
      throw new Error(`${file} missing bidirectional en/zh-Hant hreflang pair for flower-breeding`);
    }
    const recipesSec = html.match(/<section id="recipes">([\s\S]*?)<\/section>/i)?.[1] || '';
    for (const fam of families) {
      const expectedName = page.slug === 'zh-tw/flower-breeding' ? fam.zhtw_name : fam.en_name;
      if (!recipesSec.includes(expectedName)) {
        throw new Error(`${file} #recipes missing flower family "${expectedName}"`);
      }
    }
  }

  if (page.slug === 'questline') {
    const chapters = data.questline_chapters || [];
    const quests = data.questline_quests || [];
    const milestones = data.luca_milestones || [];
    if (chapters.length < 4 || quests.length < 15 || milestones.length < 10) {
      throw new Error(`data/petit-planet-pages.json questline data incomplete: chapters=${chapters.length}, quests=${quests.length}, milestones=${milestones.length}`);
    }
    const metaDesc = html.match(/<meta name="description" content="([^"]*)"/i)?.[1] || '';
    const answerBox = html.match(/<div class="answer-box">([\s\S]*?)<\/div>/i)?.[1] || '';
    const questSec = html.match(/<section id="quest-order">([\s\S]*?)<\/section>/i)?.[1] || '';
    const lucaSec = html.match(/<section id="luca-milestones">([\s\S]*?)<\/section>/i)?.[1] || '';
    const faqSec = html.match(/<section id="faq">([\s\S]*?)<\/section>/i)?.[1] || '';
    const rowCount = (questSec.match(/data-quest-row="1"/g) || []).length;
    if (rowCount !== quests.length) {
      throw new Error(`questline table row count mismatch: got ${rowCount}, expected ${quests.length}`);
    }
    for (const [label, block, tokens] of [
      ['meta description', metaDesc, [String(chapters.length), String(quests.length)]],
      ['answer-box', answerBox, ['When the Planet Was Born', 'When the Planet Flourishes', String(quests.length)]],
      ['quest-order section', questSec, ['id="quest-search"', 'A Prettier Home', 'All Sorts of Money-Making Tips', 'Planet Landscaping Galore']],
      ['luca-milestones section', lucaSec, ['Lv. 13', 'Lv. 23', 'Lv. 30', 'Lv. 40']],
      ['faq section', faqSec, ['350', 'Discord Quest']],
    ]) {
      for (const tok of tokens) {
        if (!block.includes(tok)) {
          throw new Error(`questline ${label} missing expected dynamic value "${tok}"`);
        }
      }
    }
    if (!/src="\/assets\/petit-planet\/questline-filter\.js\?v=[a-f0-9]{10}"/.test(html)) {
      throw new Error('questline page missing versioned questline-filter.js script');
    }
  }

  if (page.slug === 'build-ideas') {
    const ideas = data.build_ideas || [];
    const tiers = data.house_tiers || [];
    if (ideas.length < 6 || tiers.length < 5) {
      throw new Error(`data/petit-planet-pages.json build_ideas/house_tiers incomplete: ideas=${ideas.length}, tiers=${tiers.length}`);
    }
    const metaDesc = html.match(/<meta name="description" content="([^"]*)"/i)?.[1] || '';
    const answerBox = html.match(/<div class="answer-box">([\s\S]*?)<\/div>/i)?.[1] || '';
    const entSec = html.match(/<section id="entrance-design">([\s\S]*?)<\/section>/i)?.[1] || '';
    const houseSec = html.match(/<section id="house-upgrades">([\s\S]*?)<\/section>/i)?.[1] || '';
    const cardCount = (entSec.match(/data-build-card="1"/g) || []).length;
    if (cardCount !== ideas.length) {
      throw new Error(`build-ideas card count mismatch: got ${cardCount}, expected ${ideas.length}`);
    }
    for (const [label, block, tokens] of [
      ['meta description', metaDesc, [String(ideas.length), String(tiers.length)]],
      ['answer-box', answerBox, [String(ideas.length), String(tiers.length), 'Elsasani Pier']],
      ['entrance-design section', entSec, ['id="pp-build-hub"', 'Lantern Bridge', '?preset=']],
      ['house-upgrades section', houseSec, ['id="pp-house-calc"', 'Grasstop Grotto', 'Cozy Villa']],
    ]) {
      for (const tok of tokens) {
        if (!block.includes(tok)) {
          throw new Error(`build-ideas ${label} missing expected dynamic value "${tok}"`);
        }
      }
    }
    if (!/src="\/assets\/petit-planet\/build-ideas-filter\.js\?v=[a-f0-9]{10}"/.test(html)) {
      throw new Error('build-ideas page missing versioned build-ideas-filter.js script');
    }
  }

  if (page.slug === 'mods') {
    const mp = data.mods_policy || {};
    const matrix = mp.matrix || [];
    const totalBanned = Number(mp.banned_wave1_count || 0) + Number(mp.banned_wave2_count || 0) + Number(mp.banned_wave3_count || 0);
    if (matrix.length < 5 || totalBanned < 600) {
      throw new Error(`data/petit-planet-pages.json mods_policy incomplete: matrix=${matrix.length}, banned=${totalBanned}`);
    }
    const metaDesc = html.match(/<meta name="description" content="([^"]*)"/i)?.[1] || '';
    const answerBox = html.match(/<div class="answer-box">([\s\S]*?)<\/div>/i)?.[1] || '';
    const matrixSec = html.match(/<div class="table-wrap" id="risk-matrix">([\s\S]*?)<\/div>/i)?.[1] || '';
    for (const [label, block, tokens] of [
      ['meta description', metaDesc, [String(totalBanned)]],
      ['answer-box', answerBox, [String(totalBanned), String(mp.banned_wave1_cms), String(mp.banned_wave2_cms), String(mp.banned_wave3_cms)]],
      ['risk-matrix section', matrixSec, ['PetitMaker', 'GameBanana']],
    ]) {
      for (const tok of tokens) {
        if (!block.includes(tok)) {
          throw new Error(`mods ${label} missing expected dynamic value "${tok}"`);
        }
      }
    }
  }

  if (page.slug === 'review') {
    const rd = data.review_data || {};
    const cats = rd.categories || [];
    if (cats.length < 6 || !rd.app_store_rating || !rd.app_store_count) {
      throw new Error(`data/petit-planet-pages.json review_data incomplete: cats=${cats.length}`);
    }
    const fmtNum = n => Number(n).toLocaleString('en-US');
    const metaDesc = html.match(/<meta name="description" content="([^"]*)"/i)?.[1] || '';
    const answerBox = html.match(/<div class="answer-box">([\s\S]*?)<\/div>/i)?.[1] || '';
    const scoreSec = html.match(/<section id="scorecard">([\s\S]*?)<\/section>/i)?.[1] || '';
    const fitSec = html.match(/<section id="fit-checker"[\s\S]*?<\/section>/i)?.[0] || '';
    for (const [label, block, tokens] of [
      ['meta description', metaDesc, [String(rd.app_store_rating), fmtNum(rd.app_store_count)]],
      ['answer-box', answerBox, [String(rd.overall_score), String(rd.app_store_rating), fmtNum(rd.app_store_count)]],
      ['scorecard section', scoreSec, cats.map(c => c.label)],
      ['fit-checker section', fitSec, ['id="pp-review-fit"', 'data-fit-group="priority"']],
    ]) {
      for (const tok of tokens) {
        if (!block.includes(tok)) {
          throw new Error(`review ${label} missing expected dynamic value "${tok}"`);
        }
      }
    }
    if (!/src="\/assets\/petit-planet\/review-fit\.js\?v=[a-f0-9]{10}"/.test(html)) {
      throw new Error('review page missing versioned review-fit.js script');
    }
  }

  // Integration check: plain trust pages must have zero Nitro ads; regular pages match regularRef (plus optional reviewed local script)
  const inv = inventory(html);
  if (page.plain) {
    if (/ads-2368|createAd\(/.test(html)) throw new Error(`Ad script leaked into plain trust page: ${file}`);
    if (JSON.stringify(inv) !== JSON.stringify(plainRef)) throw new Error(`Plain integration mismatch: ${file}`);
  } else {
    const filteredInv = {
      ...inv,
      scripts: inv.scripts.filter(s => !/src="\/assets\/petit-planet\/(codes-copy|neighbors-filter|recipes-filter|updates-countdown|map-planner|questline-filter|build-ideas-filter|review-fit)\.js\?v=[a-f0-9]{10}"/.test(s.attributes)),
    };
    if (JSON.stringify(filteredInv) !== JSON.stringify(regularRef)) {
      throw new Error(`Inherited integrations mismatch: ${file}`);
    }
  }

  // Metadata length guards (04 advisory prevention: Title <= 60, Description <= 155)
  const decodeHtml = s => s.replaceAll('&amp;', '&').replaceAll('&quot;', '"').replaceAll('&#x27;', "'").replaceAll('&lt;', '<').replaceAll('&gt;', '>');
  const titleText = decodeHtml(html.match(/<title>([\s\S]*?)<\/title>/i)?.[1] || '');
  const descText = decodeHtml(html.match(/<meta name="description" content="([^"]*)"/i)?.[1] || '');
  if (!titleText || titleText.length > 60) throw new Error(`Title length out of bounds (${titleText.length} > 60) in ${file}: ${titleText}`);
  if (!descText || descText.length > 155) throw new Error(`Description length out of bounds (${descText.length} > 155) in ${file}: ${descText}`);

  // Verify strict 1:1 FAQPage schema parity against visible <section id="faq"> <details><summary>/<p> pairs
  const visibleHtml = html.replace(/<script\b[\s\S]*?<\/script>/gi, '');
  const faqSection = visibleHtml.match(/<section id="faq">([\s\S]*?)<\/section>/i)?.[1] || '';
  const totalFaqDetails = (faqSection.match(/<details\b/gi) || []).length;
  const visibleFaqPairs = [...faqSection.matchAll(/<details\b[^>]*>\s*<summary>([\s\S]*?)<\/summary>\s*<p>([\s\S]*?)<\/p>\s*<\/details>/gi)].map(
    ([, q, a]) => [decodeHtml(q.replace(/<[^>]+>/g, '').trim()), decodeHtml(a.replace(/<[^>]+>/g, '').trim())]
  );
  if (totalFaqDetails !== visibleFaqPairs.length) {
    throw new Error(`Non-standard <details> FAQ markup in ${file}: totalDetails=${totalFaqDetails} vs parsedPairs=${visibleFaqPairs.length}`);
  }
  const ldMatches = [...html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)];
  const faqSchemas = [];
  for (const [, raw] of ldMatches) {
    const parsed = JSON.parse(raw);
    if (parsed['@type'] === 'FAQPage') {
      faqSchemas.push(parsed);
    }
  }
  if (!page.plain) {
    if (faqSchemas.length !== 1) {
      throw new Error(`Expected exactly 1 FAQPage schema on content page ${file}, got ${faqSchemas.length}`);
    }
    const entities = faqSchemas[0].mainEntity || [];
    if (!entities.length) throw new Error(`Empty FAQPage schema: ${file}`);
    if (entities.length !== visibleFaqPairs.length) {
      throw new Error(`FAQ count mismatch in ${file}: schema=${entities.length} vs visible=${visibleFaqPairs.length}`);
    }
    for (let i = 0; i < entities.length; i++) {
      const schemaQ = (entities[i].name || '').trim();
      const schemaA = (entities[i].acceptedAnswer?.text || '').trim();
      const [visQ, visA] = visibleFaqPairs[i];
      if (!schemaQ || schemaQ !== visQ) {
        throw new Error(`FAQ question pair mismatch at #${i + 1} in ${file}: schema="${schemaQ}" vs visible="${visQ}"`);
      }
      if (!schemaA || schemaA !== visA) {
        throw new Error(`FAQ answer pair mismatch at #${i + 1} in ${file} (${schemaQ})`);
      }
    }
  } else if (faqSchemas.length > 0) {
    throw new Error(`Unexpected FAQPage schema on plain trust page: ${file}`);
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

  // Zero-image page regression guard (every Petit Planet page must include >= 1 verified asset image)
  const mainBody = html.match(/<main[^>]*>([\s\S]*?)<\/main>/i)?.[1] || '';
  if (!/<img\b[^>]+src="\/assets\/petit-planet\//.test(mainBody)) {
    throw new Error(`Zero-image page detected in ${file}: every Petit Planet page must include >= 1 verified asset image`);
  }

  // Verify internal section anchors
  for (const [, href, fragment] of html.matchAll(/href="(\/petit-planet\/[^"#]*)(#[^"]+)"/g)) {
    const cleanHref = href.split('?')[0];
    const target = fs.readFileSync(`${cleanHref.slice(1)}index.html`, 'utf8');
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
const cardLinks = card ? [...card.matchAll(/href="([^"]+)"/g)] : [];
if (!card || cardLinks.length < 1 || cardLinks.some(([, href]) => href !== '/petit-planet/')) {
  throw new Error('Root More games Petit Planet card missing, empty, or wrong target');
}

// Verify sitemap.xml contains exact unique set of all Petit Planet section URLs
const sitemapXml = fs.readFileSync('sitemap.xml', 'utf8');
const sitemapLocs = [...sitemapXml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
const ppSitemapLocs = sitemapLocs.filter(u => u.startsWith('https://heartopia.life/petit-planet/'));
const expectedLocs = data.pages.map(p => `https://heartopia.life${p.slug ? `/petit-planet/${p.slug}/` : '/petit-planet/'}`);
if (ppSitemapLocs.length !== expectedLocs.length || new Set(ppSitemapLocs).size !== expectedLocs.length) {
  throw new Error(`Sitemap Petit Planet URL count mismatch: got ${ppSitemapLocs.length}, expected ${expectedLocs.length}`);
}
for (const u of expectedLocs) {
  if (!ppSitemapLocs.includes(u)) throw new Error(`Missing Petit Planet URL in sitemap.xml: ${u}`);
}
console.log(`Petit Planet check PASS (${data.pages.length} pages + root card + sitemap verified).`);
