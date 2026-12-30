import fs from 'node:fs';

export const manifest = JSON.parse(fs.readFileSync('data/loftia-pages.json', 'utf8'));
export const groups = manifest.hub_groups;

const manifestBySlug = new Map(manifest.pages.map(p => [p.slug, p]));
export const esc = value => String(value).replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
export const safeJsonLd = obj => JSON.stringify(obj).replaceAll('<', '\\u003c').replaceAll('>', '\\u003e').replaceAll('&', '\\u0026');
export const assertSafeSlug = (value, label) => {
  if (!/^[a-z0-9-]+$/.test(String(value))) {
    throw new Error(`Invalid ${label}: ${value}`);
  }
  return String(value);
};

export function renderHeader(activeSlug = '') {
  const navLinks = manifest.nav.map(item => {
    const current = item.slug === activeSlug ? ' aria-current="page"' : '';
    return `<a href="${esc(item.href)}"${current}>${esc(item.label)}</a>`;
  }).join('');

  const brandCurrent = activeSlug === '' ? ' aria-current="page"' : '';
  return `<header class="lf-header">
    <div class="lf-header-inner">
      <a class="lf-brand" href="${esc(manifest.hub_url)}"${brandCurrent}>
        <span class="lf-brand-mark" aria-hidden="true"><img src="${esc(manifest.brand_icon)}" alt="" width="28" height="28"></span>
        <span>${esc(manifest.name)}<span class="lf-brand-sub">${esc(manifest.subtitle)}</span></span>
      </a>
      <nav class="lf-nav" aria-label="Loftia">${navLinks}</nav>
      <details>
        <summary>Menu</summary>
        <div>${navLinks}</div>
      </details>
    </div>
  </header>`;
}

export function renderFooter(catalog) {
  const f = manifest.footer;
  const updatedLabel = catalog?.updatedLabel || manifest.updated_label;
  const patchLabel = catalog?.patch || manifest.version;

  const colHtml = f.columns.map(col => {
    const items = col.slugs.map(slug => {
      assertSafeSlug(slug, 'footer column slug');
      const entry = manifestBySlug.get(slug);
      if (!entry) throw new Error(`Unknown footer column slug in data/loftia-pages.json: ${slug}`);
      return `<li><a href="/loftia/${slug}/">${esc(entry.shortTitle || entry.title)}</a></li>`;
    }).join('');
    return `<div class="lf-footer-col"><h3>${esc(col.title)}</h3><ul>${items}</ul></div>`;
  }).join('');

  // Unified single source of truth shared with hub Latest Updates strip (L-01)
  const recentItems = manifest.latest_updates.map(u => {
    assertSafeSlug(u.slug, 'latest_updates slug');
    const entry = manifestBySlug.get(u.slug);
    if (!entry) throw new Error(`Unknown latest_updates slug in data/loftia-pages.json: ${u.slug}`);
    return `<li><a href="/loftia/${u.slug}/">${esc(entry.shortTitle || u.title)}</a></li>`;
  }).join('');

  const officialItems = f.official_links.map(link =>
    `<li><a href="${esc(link.url)}" rel="noopener noreferrer" target="_blank">${esc(link.label)} ↗</a></li>`
  ).join('');

  const infoLinks = f.info_links.map(link =>
    `<a href="${esc(link.href)}">${esc(link.label)}</a>`
  ).join('');

  return `<footer class="site-footer">
    <div class="lf-footer-inner">
      <div class="lf-footer-grid">
        <div class="lf-footer-about">
          <a class="lf-footer-brand" href="${esc(manifest.hub_url)}"><img src="${esc(manifest.brand_icon)}" alt="" width="26" height="26" loading="lazy"><span>${esc(manifest.brand)}</span></a>
          <p class="lf-footer-tagline">${esc(f.tagline)}</p>
          <p class="lf-footer-disclaimer">${esc(f.disclaimer)}</p>
        </div>
        ${colHtml}
        <div class="lf-footer-col">
          <h3>Recently Updated</h3>
          <ul>${recentItems}</ul>
          <p class="lf-footer-version">${esc(patchLabel)} · Updated ${esc(updatedLabel)}</p>
          <h3 class="lf-footer-subhead">Official Links</h3>
          <ul>${officialItems}</ul>
        </div>
      </div>
      <div class="lf-footer-bar">
        <p>${esc(manifest.brand)} · Independent wiki section on Heartopia.Life.</p>
        <div class="footer-links">${infoLinks}</div>
      </div>
    </div>
  </footer>`;
}

export function renderHome({headScripts, adUnits}) {
  const catalog = JSON.parse(fs.readFileSync('data/loftia/catalog.json', 'utf8'));
  const mapCount = catalog.mapZones.length;
  const fishCount = catalog.fish.length;
  const matCount = catalog.materials.length;
  const cropCount = catalog.crops.length;
  const dishCount = catalog.recipes.length;
  const questCount = catalog.mainQuests.length;
  const permitCount = catalog.permits.length;
  const activePetCount = catalog.pets.filter(p => p.cat !== 'upcoming').length;

  const estellaItems = catalog.estellaHolidayShop || [];
  const estellaCount = String(estellaItems.length);
  const estellaTotalDew = `${estellaItems.reduce((sum, item) => sum + Number(item.priceDew || 0), 0).toLocaleString('en-US')} Dew`;
  const patchChangesCount = String((catalog.patchChanges || []).length);
  const eaPatchCount = String((catalog.maintenanceWindows || []).filter(m => !/launch/i.test(m.release) && !/scheduled/i.test(m.status)).length);
  const roadmapMilestonesCount = String((catalog.roadmapMilestones || []).length);
  const questlineItems = catalog.questlineEntries || [];
  const questlineTotalCount = String(questlineItems.length);
  const mainQuestsCount = String(questlineItems.filter(q => q.cat !== 'side').length);
  const sideQuestsCount = String(questlineItems.filter(q => q.cat === 'side').length);
  const revSnap = catalog.reviewSnapshot || {};
  const revEnPct = String(revSnap.englishPct ?? '');
  const revEnCount = Number.isFinite(Number(revSnap.englishCount)) ? Number(revSnap.englishCount).toLocaleString('en-US') : '';
  const revAllCount = Number.isFinite(Number(revSnap.allLangCount)) ? Number(revSnap.allLangCount).toLocaleString('en-US') : '';
  const urbexDoorsCount = String((catalog.urbexThemes || []).reduce((s, t) => s + Number(t.doors || 0), 0));
  const urbexArtifactsCount = String((catalog.urbexArtifacts || []).length);
  const gauntletsCount = String((catalog.gauntlets || []).length);
  const fragmentOutfitsCount = String((catalog.fragmentOutfits || []).length);
  const dailyTasksCount = String((catalog.dailyTasks || []).length);
  const petStyleBundlesCount = String((catalog.petStyleBundles || []).length);
  const housingPermitsCount = String((catalog.housingPermits || []).length);
  const energyStationsCount = String((catalog.energyStations || []).length);
  const regionalPricesCount = String((catalog.regionalPrices || []).length);
  const researchStationsCount = String((catalog.researchStationsSummary || []).length);
  const researchBundlesCount = String((catalog.researchBundles || []).length);
  const researchPagesCount = String((catalog.researchPageRewards || []).length);
  const expandMetricText = s => String(s ?? '')
    .replaceAll('{{ESTELLA_COUNT}}', estellaCount)
    .replaceAll('{{ESTELLA_TOTAL_DEW}}', estellaTotalDew)
    .replaceAll('{{PATCH_CHANGES_COUNT}}', patchChangesCount)
    .replaceAll('{{EA_PATCH_COUNT}}', eaPatchCount)
    .replaceAll('{{ROADMAP_MILESTONES_COUNT}}', roadmapMilestonesCount)
    .replaceAll('{{MATERIALS_COUNT}}', String(matCount))
    .replaceAll('{{TOOLS_COUNT}}', String(catalog.tools.length))
    .replaceAll('{{QUESTLINE_TOTAL_COUNT}}', questlineTotalCount)
    .replaceAll('{{MAIN_QUESTS_COUNT}}', mainQuestsCount)
    .replaceAll('{{SIDE_QUESTS_COUNT}}', sideQuestsCount)
    .replaceAll('{{REVIEW_EN_PCT}}', revEnPct)
    .replaceAll('{{REVIEW_EN_COUNT}}', revEnCount)
    .replaceAll('{{REVIEW_ALL_COUNT}}', revAllCount)
    .replaceAll('{{URBEX_DOORS_COUNT}}', urbexDoorsCount)
    .replaceAll('{{URBEX_ARTIFACTS_COUNT}}', urbexArtifactsCount)
    .replaceAll('{{GAUNTLETS_COUNT}}', gauntletsCount)
    .replaceAll('{{FRAGMENT_OUTFITS_COUNT}}', fragmentOutfitsCount)
    .replaceAll('{{DAILY_TASKS_COUNT}}', dailyTasksCount)
    .replaceAll('{{PET_STYLES_COUNT}}', petStyleBundlesCount)
    .replaceAll('{{HOUSING_PERMITS_COUNT}}', housingPermitsCount)
    .replaceAll('{{ENERGY_STATIONS_COUNT}}', energyStationsCount)
    .replaceAll('{{REGIONAL_PRICES_COUNT}}', regionalPricesCount)
    .replaceAll('{{RESEARCH_STATIONS_COUNT}}', researchStationsCount)
    .replaceAll('{{RESEARCH_BUNDLES_COUNT}}', researchBundlesCount)
    .replaceAll('{{RESEARCH_PAGES_COUNT}}', researchPagesCount);

  // Compute economy highlights dynamically from catalog.json (M-02)
  const topCrop = [...catalog.crops].sort((a, b) => b.dewPerHour - a.dewPerHour)[0];
  const topRecipes = [...catalog.recipes].sort((a, b) => b.netProfit - a.netProfit);
  const topBonus = topRecipes[0].netProfit;
  const topDishHeading = `${topRecipes[0].name} & Gyoza (+${topBonus} Dew)`;
  const milestone = catalog.upcomingMilestone;

  const updatesHtml = manifest.latest_updates.map(u => {
    assertSafeSlug(u.slug, 'latest_updates slug');
    assertSafeSlug(u.icon, 'latest_updates icon');
    return `
    <a class="lf-update-item" href="/loftia/${u.slug}/">
      <span class="lf-icon-slot" aria-hidden="true"><img src="/assets/loftia/icons/${u.icon}.webp" alt="" width="24" height="24" loading="lazy"></span>
      <div>
        <time datetime="${esc(u.date)}">${esc(u.date)}</time>
        <strong>${esc(expandMetricText(u.title))}</strong>
        <span>${esc(expandMetricText(u.note))}</span>
      </div>
    </a>
  `;
  }).join('');

  const sections = groups.map((g, i) => {
    assertSafeSlug(g.id, 'hub group id');
    return `
    <section id="${g.id}" class="task-group">
      <div class="section-heading">
        <p class="eyebrow">${esc(g.label)}</p>
        <h2>${esc(g.title)}</h2>
        <p>${esc(g.intro)}</p>
      </div>
      <div class="${g.image ? 'explore-layout' : ''}">
        ${g.image ? `<img class="explore-image" src="/assets/loftia/${esc(g.image)}" alt="${esc(g.alt)}" width="1920" height="1080" loading="lazy">` : ''}
        <div class="task-grid ${g.id}">
          ${g.cards.map(card => {
            assertSafeSlug(card.slug, 'card slug');
            assertSafeSlug(card.icon, 'card icon');
            return `<a class="task-card" href="/loftia/${card.slug}/"><div class="task-card-head"><span class="lf-icon-slot" aria-hidden="true"><img src="/assets/loftia/icons/${card.icon}.webp" alt="" width="24" height="24" loading="lazy"></span><h3>${esc(expandMetricText(card.title))}<span aria-hidden="true">↗</span></h3></div><p>${esc(expandMetricText(card.summary))}</p><span class="read-link">Open guide <span aria-hidden="true">→</span></span></a>`;
          }).join('')}
        </div>
      </div>
    </section>
    <div id="heartopia_in_content${i ? '_' + (i + 1) : ''}" class="heartopia-ad-slot"></div>
  `;
  }).join('');

  const faqHtml = catalog.homeFaq.map(([q, a]) => `<details><summary>${esc(q)}</summary><p>${esc(a)}</p></details>`).join('');
  const faqSchema = safeJsonLd({
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: catalog.homeFaq.map(([q, a]) => ({
      '@type': 'Question',
      name: q,
      acceptedAnswer: {'@type': 'Answer', text: a}
    }))
  });

  const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Loftia Guides &amp; Wiki: Fish, Materials, Dew &amp; Quests</title>
  <meta name="description" content="Complete Loftia Early Access guides: ${fishCount} fish locations, ${matCount} materials, top Dew recipes, tool upgrades, all ${activePetCount} pets, ${questCount} main quests, and platform status.">
  <link rel="canonical" href="https://heartopia.life/loftia/">
  <link rel="alternate" hreflang="en" href="https://heartopia.life/loftia/">
  <link rel="alternate" hreflang="ja" href="https://heartopia.life/loftia/ja/">
  <link rel="alternate" hreflang="x-default" href="https://heartopia.life/loftia/">
  <meta property="og:title" content="Loftia Guides &amp; Wiki: Fish, Materials, Dew &amp; Quests">
  <meta property="og:description" content="Searchable Loftia fishing, materials, money-making, tool upgrades, pets, and progression guides updated for ${esc(catalog.patch)}.">
  <meta property="og:type" content="website">
  <meta property="og:url" content="https://heartopia.life/loftia/">
  <meta property="og:image" content="https://heartopia.life/assets/loftia/world.jpg">
  <link rel="icon" href="/favicon.svg">
  <link rel="stylesheet" href="${esc(manifest.theme_css)}">
  <link rel="stylesheet" href="${esc(manifest.hub_css)}">
  <script type="application/ld+json">${faqSchema}</script>
  ${headScripts}
</head>
<body class="loftia-theme loftia-hub" data-format="hub">
  <a class="skip" href="#main">Skip to content</a>
  ${renderHeader('')}
  <main id="main">
    <section class="lf-sky-hero hero" aria-label="Loftia Early Access overview">
      <img class="lf-sky-bg" src="/assets/loftia/world.jpg" alt="" width="1920" height="1080" aria-hidden="true" fetchpriority="high">
      <div class="lf-sky-hero-in">
        <div class="hero-copy">
          <p class="eyebrow">UPDATED ${esc(catalog.updatedLabel.toUpperCase())} · ${esc(catalog.patch.toUpperCase())}</p>
          <h1>Loftia Guides &amp; Wiki</h1>
          <p class="hero-description">Direct answers for Loftia’s solarpunk sky-island MMO—covering all ${fishCount} aquatic catches, ${matCount} materials, top Dew recipes, tool upgrades, pets, and every main quest unlock.</p>
          <p class="status"><span aria-hidden="true"></span> Early Access · PC/Mac/Deck · ${esc(catalog.saleStatusLabel || `${catalog.priceUsd} USD`)} · Online MMO</p>
          <div class="hero-actions">
            <a class="button" href="/loftia/fishing/">All ${fishCount} fish locations <span aria-hidden="true">→</span></a>
            <a class="text-action" href="/loftia/beginner-guide/">New player &amp; quest order →</a>
          </div>
        </div>
        <div class="hero-visual">
          <img src="/assets/loftia/hanging-gardens.webp" alt="Loftia solarpunk Hanging Gardens floating sky islands with waterfalls and green terraces" width="1280" height="720" fetchpriority="high">
          <div class="visual-caption">
            <span>${esc(milestone.badge)}</span>
            <strong>${esc(milestone.headline)}</strong>
          </div>
          <div class="lf-island-stats" aria-label="Loftia Early Access coverage">
            <div><strong>${mapCount}</strong><span>Sky Zones</span></div>
            <div><strong>${fishCount}</strong><span>Fish</span></div>
            <div><strong>${matCount}</strong><span>Materials</span></div>
            <div><strong>${activePetCount}</strong><span>Pets</span></div>
          </div>
        </div>
      </div>
    </section>

    <div class="lf-dock-wrap">
      <nav class="jump-bar lf-cards" data-hub-entries aria-label="Core Loftia databases">
        <a href="/loftia/map/"><span class="lf-dock-ic"><img class="lf-icon-sm" src="/assets/loftia/icons/propeller.webp" alt="" width="28" height="28"></span><span class="lf-dock-txt"><strong>Map (${mapCount})</strong><small>${mapCount} zones</small></span></a>
        <a href="/loftia/fishing/"><span class="lf-dock-ic"><img class="lf-icon-sm" src="/assets/loftia/icons/european-mudminnow.webp" alt="" width="28" height="28"></span><span class="lf-dock-txt"><strong>Fishing</strong><small>${fishCount} catches</small></span></a>
        <a href="/loftia/materials/"><span class="lf-dock-ic"><img class="lf-icon-sm" src="/assets/loftia/icons/carbon-fiber.webp" alt="" width="28" height="28"></span><span class="lf-dock-txt"><strong>Materials</strong><small>${matCount} items</small></span></a>
        <a href="/loftia/money-making/"><span class="lf-dock-ic"><img class="lf-icon-sm" src="/assets/loftia/icons/radish-kimchi.webp" alt="" width="28" height="28"></span><span class="lf-dock-txt"><strong>Dew &amp; Food</strong><small>Top profits</small></span></a>
        <a href="/loftia/tools-upgrades/"><span class="lf-dock-ic"><img class="lf-icon-sm" src="/assets/loftia/icons/hammer-lv-2.webp" alt="" width="28" height="28"></span><span class="lf-dock-txt"><strong>Tools</strong><small>Upgrades</small></span></a>
        <a href="/loftia/pets/"><span class="lf-dock-ic"><img class="lf-icon-sm" src="/assets/loftia/icons/carrot.webp" alt="" width="28" height="28"></span><span class="lf-dock-txt"><strong>Pets</strong><small>${activePetCount} companions</small></span></a>
      </nav>
    </div>

    <div class="lf-body-wrap">
    <section class="lf-glance-wrap" aria-labelledby="snap-title">
      <div class="lf-glance-head">
        <h2 id="snap-title">Early Access at a glance</h2>
        <span class="lf-glance-meta">${mapCount} zones · ${fishCount} fish · ${matCount} materials · ${questCount} quests</span>
      </div>
      <div class="lf-glance-cards">
        <div class="lf-glance-card is-leaf">
          <p class="eyebrow">TOP DEW EARNERS</p>
          <h3>${esc(topDishHeading)}</h3>
          <p>Compare all ${cropCount} crops by Dew/hour (${esc(topCrop.name)} tops at ${topCrop.dewPerHour} Dew/hr) and ${dishCount} cooked dishes.</p>
          <a href="/loftia/money-making/">Open money-making tables →</a>
        </div>
        <div class="lf-glance-card">
          <p class="eyebrow">PROGRESSION &amp; PERMITS</p>
          <h3>${questCount} Main Quests &amp; ${permitCount} Permits</h3>
          <p>Progression tab locked? Speak to Amani in Loftia City, then check exact Dew and Bloom costs for island slots.</p>
          <a href="/loftia/beginner-guide/">Open quest &amp; permit guide →</a>
        </div>
        <div class="lf-glance-card is-sun">
          <p class="eyebrow">${esc(milestone.eyebrow)}</p>
          <h3>${esc(milestone.title)}</h3>
          <p>${esc(expandMetricText(milestone.summary))}</p>
          <a href="${esc(milestone.href)}">${esc(milestone.linkText)}</a>
        </div>
      </div>
    </section>

    <section class="lf-updates-strip" aria-labelledby="updates-title">
      <div class="lf-updates-head">
        <h2 id="updates-title">Latest guide updates</h2>
        <span>${esc(catalog.patch)}</span>
      </div>
      <div class="lf-updates-list">${updatesHtml}</div>
    </section>

    ${sections}

    <section id="faq" class="lf-faq" aria-labelledby="faq-title">
      <div class="section-heading">
        <p class="eyebrow">QUICK ANSWERS</p>
        <h2 id="faq-title">Frequently asked Loftia questions</h2>
      </div>
      <div class="lf-faq-list">${faqHtml}</div>
    </section>

    <section class="field-notes" aria-labelledby="notes-title">
      <div>
        <p class="eyebrow">OFFICIAL EARLY ACCESS FACTS</p>
        <h2 id="notes-title">Platforms &amp; online essentials</h2>
        <p>Loftia launched into Early Access on ${esc(catalog.launchDate)} for Windows PC and macOS via Steam and the Epic Games Store at ${esc(catalog.priceUsd)} USD${catalog.saleDetail ? ` (${esc(catalog.saleDetail)})` : ''}, with full controller and Steam Deck support.</p>
        <p>An internet connection is required even when playing solo. Nintendo Switch is planned for 2027 (Nintendo Switch Online required); Switch 2, PS5, Xbox, and mobile have no announced dates.</p>
        <p class="small">Verified ${esc(catalog.updatedLabel)} against official Steam and Qloud Games listings.</p>
      </div>
      <aside>
        <h3>Official links</h3>
        <a href="https://store.steampowered.com/app/2320980/Loftia/" rel="noopener noreferrer" target="_blank">Loftia on Steam ↗</a>
        <a href="https://loftia.gg/early-access" rel="noopener noreferrer" target="_blank">Official Early Access FAQ (loftia.gg) ↗</a>
      </aside>
    </section>
    </div>
  </main>
  ${renderFooter(catalog)}
  ${adUnits}
</body>
</html>`;
  return html.replaceAll('\r\n', '\n').replace(/[ \t]+$/gm, '');
}
