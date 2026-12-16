import fs from 'node:fs';

export const groups = [
  {
    id: 'start',
    label: '01 / START & PLATFORMS',
    title: 'Start your Loftia life',
    intro: 'Check platforms, first-hour progression, and how Loftia compares before settling into the clouds.',
    cards: [
      ['beginner-guide', 'Beginner & Progression Guide', 'First 30 minutes, all 33 main quests in order, Amani progression unlock, and all 11 Permit tiers.', 'scrambled-coordinates'],
      ['platforms', 'Platforms, Price & Co-op', 'Windows, Mac, Steam Deck, Switch 2027, $29.99 pricing, multiplayer rules, and codes/Twitch Drops.', 'propeller'],
      ['buying-checklist', 'Before You Buy Checklist', 'Evaluate Loftia’s Early Access loop, $29.99 buy-to-play model, and solo vs. social pacing.', 'tomato-soup'],
      ['steam-deck', 'Steam Deck Settings & Fixes', 'Recommended 30 FPS cap, launch options, Patch #5 controller shortcuts, and adventure checks.', 'hammer'],
      ['vs-heartopia-palia', 'Loftia vs Heartopia vs Palia', 'Side-by-side comparison of monetization, platforms, co-op, and cozy gameplay loops.', 'blue-cap-mushroom']
    ]
  },
  {
    id: 'explore',
    label: '02 / EXPLORE & UNLOCK',
    title: 'Tools, quests & hidden routes',
    intro: 'Clear blocked tool upgrades, locate missing NPCs, and reach Hanging Gardens and Gridfall shortcuts.',
    image: 'rails.jpg',
    alt: 'A Loftia character grinding an elevated air rail across Gridfall canyon',
    cards: [
      ['tools-upgrades', 'Tools & Stations Upgrade Path', 'Unlock recipes and materials for Hammer Lv.2-3, Pruners Lv.2, Bounce Shoes, Propeller, and Locator.', 'hammer-lv-2'],
      ['rail-boots', 'Unlock Rail Boots', 'Claim the Electric Dreams recipe, farm 5 Magnets and 3 Carbon Fiber, and craft at Project Station Lv.3.', 'rail-boots'],
      ['quests', 'Stuck Quest Walkthroughs', 'Step-by-step checks for Slip, Zip, Hooray (Striker & Lighter), Keeping the Lights On, and Following The Crumbs.', 'locator'],
      ['secret-lake', 'Find the Secret Lake', 'Compare the Glider Propeller story route with the Bounce Shoes climb, plus Secret Lake cave catches.', 'blind-cave-eel'],
      ['scrambled-coordinates', 'Scrambled Coordinates & Adventures', 'Gather your first 3 coordinates for Ryder, unlock the Daily Goodies Chest, and farm Blooms.', 'scrambled-coordinates']
    ]
  },
  {
    id: 'collect',
    label: '03 / DATABASES & DAILY LIFE',
    title: 'Fish, materials, Dew & pets',
    intro: 'Filterable tables for every habitat, refining gate, top-profit recipe, and adoptable companion.',
    cards: [
      ['fishing', 'All Fish Locations', 'Searchable 28-species habitat database (incl. European Mudminnow & Nassau Grouper) plus fish uses.', 'european-mudminnow'],
      ['materials', 'Materials & Refining Database', '18 key gathering and refined resources from Bioluminescent Ivy and Lignin to Magnets and Power Cables.', 'bioluminescent-ivy'],
      ['money-making', 'Money-Making & Best Food', '23 crops ranked by Dew/hour and 16 top-profit dishes like Radish Kimchi and Oyster Mushroom Gyoza.', 'radish-kimchi'],
      ['pets', 'All Pets & Max Level Guide', 'Unlock all 6 current pets (Dog, Cat, Capybara, Duck, Alpaca, Tortoise), Friendship Lv.5 XP, and outfits.', 'carrot'],
      ['pineapple', 'Growing Pineapple & Recipes', 'Hazel’s Seed Shop unlock, 120-minute Garden Bed cycle, Dew profit math, and 4 pineapple dishes.', 'pineapple']
    ]
  }
];

const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;');

export function renderHome({headScripts, adUnits}) {
  const catalog = JSON.parse(fs.readFileSync('data/loftia/catalog.json', 'utf8'));
  const fishCount = catalog.fish.length;
  const matCount = catalog.materials.length;
  const cropCount = catalog.crops.length;
  const dishCount = catalog.recipes.length;
  const questCount = catalog.mainQuests.length;
  const permitCount = catalog.permits.length;
  const activePetCount = catalog.pets.filter(p => p.cat !== 'upcoming').length;

  const nav = '<a href="/loftia/#start">Start &amp; platforms</a><a href="/loftia/#explore">Tools &amp; quests</a><a href="/loftia/#collect">Databases</a><a href="/loftia/#faq">FAQ</a>';

  const sections = groups.map((g, i) => `
    <section id="${g.id}" class="task-group">
      <div class="section-heading">
        <p class="eyebrow">${g.label}</p>
        <h2>${g.title}</h2>
        <p>${g.intro}</p>
      </div>
      <div class="${g.image ? 'explore-layout' : ''}">
        ${g.image ? `<img class="explore-image" src="/assets/loftia/${g.image}" alt="${escape(g.alt)}" width="1920" height="1080" loading="lazy">` : ''}
        <div class="task-grid ${g.id}">
          ${g.cards.map(([slug, title, summary, icon]) => `<a class="task-card" href="/loftia/${slug}/"><div class="task-card-head"><img class="lf-icon-sm" src="/assets/loftia/icons/${icon}.webp" alt="" width="24" height="24" loading="lazy"><h3>${escape(title)}<span aria-hidden="true">↗</span></h3></div><p>${escape(summary)}</p><span class="read-link">Open guide <span aria-hidden="true">→</span></span></a>`).join('')}
        </div>
      </div>
    </section>
    <div id="heartopia_in_content${i ? '_' + (i + 1) : ''}" class="heartopia-ad-slot"></div>
  `).join('');

  const faqHtml = catalog.homeFaq.map(([q, a]) => `<details><summary>${escape(q)}</summary><p>${escape(a)}</p></details>`).join('');
  const faqSchema = JSON.stringify({
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: catalog.homeFaq.map(([q, a]) => ({
      '@type': 'Question',
      name: q,
      acceptedAnswer: { '@type': 'Answer', text: a }
    }))
  });

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Loftia Guides &amp; Wiki: Fish, Materials, Dew &amp; Quests</title>
  <meta name="description" content="Complete Loftia Early Access guides: ${fishCount} fish locations, ${matCount} materials, top Dew recipes, tool upgrades, all ${activePetCount} pets, ${questCount} main quests, and platform status.">
  <link rel="canonical" href="https://heartopia.life/loftia/">
  <meta property="og:title" content="Loftia Guides &amp; Wiki: Fish, Materials, Dew &amp; Quests">
  <meta property="og:description" content="Searchable Loftia fishing, materials, money-making, tool upgrades, pets, and progression guides updated for ${escape(catalog.patch)}.">
  <meta property="og:type" content="website">
  <meta property="og:url" content="https://heartopia.life/loftia/">
  <meta property="og:image" content="https://heartopia.life/assets/loftia/world.jpg">
  <link rel="icon" href="/favicon.svg">
  <link rel="stylesheet" href="/assets/loftia/home.css">
  <script type="application/ld+json">${faqSchema}</script>
  ${headScripts}
</head>
<body class="loftia-home" data-format="hub">
  <a class="skip" href="#main">Skip to content</a>
  <header>
    <div class="header-inner">
      <a class="identity" href="/loftia/" aria-current="page">
        <span class="identity-mark" aria-hidden="true">L</span>
        <span>Loftia<span class="identity-sub">EXPLORATION &amp; EVERYDAY GUIDES</span></span>
      </a>
      <nav aria-label="Loftia">${nav}</nav>
      <details>
        <summary>Menu</summary>
        <div>${nav}</div>
      </details>
    </div>
  </header>
  <main id="main">
    <section class="hero">
      <div class="hero-copy">
        <p class="eyebrow">UPDATED ${escape(catalog.updatedLabel.toUpperCase())} · ${escape(catalog.patch.toUpperCase())}</p>
        <h1>Loftia Guides &amp; Wiki</h1>
        <p class="hero-description">Direct answers for Loftia’s solarpunk MMO—from all ${fishCount} aquatic catches and ${matCount} crafting materials to top Dew recipes, tool upgrades, and every main story unlock.</p>
        <p class="status"><span aria-hidden="true"></span> Early Access · PC, Mac &amp; Steam Deck · ${escape(catalog.priceUsd)} USD · Online MMO</p>
        <div class="hero-actions">
          <a class="button" href="/loftia/fishing/">All ${fishCount} fish locations <span aria-hidden="true">→</span></a>
          <a class="text-action" href="/loftia/beginner-guide/">New player &amp; quest order →</a>
        </div>
      </div>
      <div class="hero-visual">
        <img src="/assets/loftia/world.jpg" alt="Loftia players gathered beside waterfalls in a green Hanging Gardens valley" width="1920" height="1080" fetchpriority="high">
        <div class="visual-caption">
          <span>NEXT MILESTONE: DEC 17 MAINTENANCE</span>
          <strong>Frosted Skies winter update incoming.</strong>
        </div>
      </div>
    </section>

    <div class="jump-bar">
      <span>Quick jump:</span>
      <a href="/loftia/fishing/"><img class="lf-icon-sm" src="/assets/loftia/icons/european-mudminnow.webp" alt="" width="24" height="24">Fishing (${fishCount})</a>
      <a href="/loftia/materials/"><img class="lf-icon-sm" src="/assets/loftia/icons/carbon-fiber.webp" alt="" width="24" height="24">Materials (${matCount})</a>
      <a href="/loftia/money-making/"><img class="lf-icon-sm" src="/assets/loftia/icons/radish-kimchi.webp" alt="" width="24" height="24">Best Dew food</a>
      <a href="/loftia/rail-boots/"><img class="lf-icon-sm" src="/assets/loftia/icons/rail-boots.webp" alt="" width="24" height="24">Rail Boots</a>
      <a href="/loftia/tools-upgrades/"><img class="lf-icon-sm" src="/assets/loftia/icons/hammer-lv-2.webp" alt="" width="24" height="24">Tools</a>
      <a href="/loftia/pets/"><img class="lf-icon-sm" src="/assets/loftia/icons/carrot.webp" alt="" width="24" height="24">Pets (${activePetCount})</a>
    </div>

    <section class="lf-snapshot-wrap" aria-labelledby="snap-title">
      <h2 id="snap-title" style="font-size:24px;margin:22px 0 12px">Early Access at a glance</h2>
      <div class="lf-snapshot">
        <div class="lf-snap-card">
          <p class="eyebrow">TOP DEW EARNERS</p>
          <h3>Radish Kimchi &amp; Gyoza (+45 Dew)</h3>
          <p>Compare all ${cropCount} crops by Dew/hour (Blue Cap Mushroom tops at 66 Dew/hr) and ${dishCount} cooked dishes.</p>
          <a href="/loftia/money-making/">Open money-making tables →</a>
        </div>
        <div class="lf-snap-card">
          <p class="eyebrow">PROGRESSION &amp; PERMITS</p>
          <h3>${questCount} Main Quests &amp; ${permitCount} Permits</h3>
          <p>Progression tab locked? Speak to Amani in Loftia City, then check exact Dew and Bloom costs for island slots.</p>
          <a href="/loftia/beginner-guide/">Open quest &amp; permit guide →</a>
        </div>
        <div class="lf-snap-card">
          <p class="eyebrow">WINTER UPDATE NOTICE</p>
          <h3>Frosted Skies (Dec 17, 16:00 UTC)</h3>
          <p>Maintenance runs up to 1 hour. Official teaser lists a new World Project, island, Photo Mode, Trading, and Pet Penguin.</p>
          <a href="/loftia/platforms/#roadmap">See patch &amp; roadmap status →</a>
        </div>
      </div>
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
        <p>Loftia launched into Early Access on ${escape(catalog.launchDate)} for Windows PC and macOS via Steam and the Epic Games Store at ${escape(catalog.priceUsd)} USD, with full controller and Steam Deck support.</p>
        <p>An internet connection is required even when playing solo. Nintendo Switch is planned for 2027 (Nintendo Switch Online required); Switch 2, PS5, Xbox, and mobile have no announced dates.</p>
        <p class="small">Verified ${escape(catalog.updatedLabel)} against official Steam and Qloud Games listings.</p>
      </div>
      <aside>
        <h3>Official links</h3>
        <a href="https://store.steampowered.com/app/2320980/Loftia/" rel="noopener noreferrer" target="_blank">Loftia on Steam ↗</a>
        <a href="https://loftia.gg/early-access" rel="noopener noreferrer" target="_blank">Official Early Access FAQ (loftia.gg) ↗</a>
      </aside>
    </section>
  </main>
  <footer class="site-footer">
    <div>
      <a class="footer-brand" href="/loftia/">Loftia Guides</a>
      <p>Independent fan guides hosted on Heartopia.Life. Not affiliated with Qloud Games.</p>
      <div class="footer-links">
        <a href="/loftia/about/">About</a>
        <a href="/loftia/contact/">Contact</a>
        <a href="/privacy/#loftia">Privacy</a>
        <a href="/#more-games">More games</a>
      </div>
    </div>
  </footer>
  ${adUnits}
</body>
</html>`;
}
