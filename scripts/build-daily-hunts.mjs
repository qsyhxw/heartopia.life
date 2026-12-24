import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const huntsDir = path.join(root, 'data', 'daily-hunts');
const BLOCKED_KEYS = new Set(['source', 'sourceUrl', 'imageUrl']);

const LOCALE_META = {
  en: { lang: 'en', og: 'en_US', prefix: '', hreflang: 'en', nav: [['Events', '/events/'], ['Codes', '/codes/'], ['Guides', '/guides/'], ['Database', '/database/'], ['Tools', '/tools/']], footer: 'Unofficial fan guide. Confirm daily unlocks and server reset times in the live in-game event panel.' },
  id: { lang: 'id', og: 'id_ID', prefix: '/id', hreflang: 'id', nav: [['Event', '/id/events/'], ['Kode', '/id/codes/'], ['Gacha', '/id/guides/gacha/'], ['Top Up', '/id/guides/top-up/'], ['Download', '/id/download/']], footer: 'Situs penggemar tidak resmi. Konfirmasikan pembukaan harian dan waktu server di dalam game.' },
  'pt-br': { lang: 'pt-BR', og: 'pt_BR', prefix: '/pt-br', hreflang: 'pt-BR', nav: [['Eventos', '/pt-br/events/'], ['Códigos', '/pt-br/codes/'], ['Gacha', '/pt-br/guides/gacha/'], ['Recarga', '/pt-br/guides/top-up/'], ['Download', '/pt-br/download/']], footer: 'Site de fãs não oficial. Confirme liberações diárias e horário do servidor no painel do jogo.' },
  ja: { lang: 'ja', og: 'ja_JP', prefix: '/ja', hreflang: 'ja', nav: [['イベント', '/ja/events/'], ['コード', '/ja/codes/'], ['ガチャ', '/ja/guides/gacha/'], ['課金', '/ja/guides/top-up/']], footer: '非公式ファンサイトです。毎日の解放状況とサーバー時間はゲーム内でご確認ください。' },
  'zh-tw': { lang: 'zh-Hant', og: 'zh_TW', prefix: '/zh-tw', hreflang: 'zh-Hant', nav: [['活動', '/zh-tw/events/'], ['兌換碼', '/zh-tw/codes/'], ['轉蛋', '/guides/gacha/'], ['儲值', '/zh-tw/guides/top-up/']], footer: '非官方粉絲網站。每日解鎖進度與伺服器時間請以遊戲內為準。' },
};

const esc = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

export function assertNoBlockedFields(obj, loc = 'hunt') {
  if (Array.isArray(obj)) {
    obj.forEach((item, i) => assertNoBlockedFields(item, `${loc}[${i}]`));
    return;
  }
  if (!obj || typeof obj !== 'object') return;
  for (const [k, v] of Object.entries(obj)) {
    if (BLOCKED_KEYS.has(k)) throw new Error(`Blocked public field "${k}" at ${loc}.${k}`);
    assertNoBlockedFields(v, `${loc}.${k}`);
  }
}

export function effectiveStatus(route, todayIso) {
  if (route.status === 'verified' && route.location) return 'verified';
  if (route.unlockDate && todayIso && route.unlockDate <= todayIso) return 'unlocked_pending';
  return route.status === 'unlocked_pending' ? 'unlocked_pending' : 'scheduled';
}

function buildAlternates(hunt) {
  const rel = `events/${hunt.eventSlug}/${hunt.slug}/`;
  const localeKeys = Object.keys(hunt.locales || {}).filter((k) => LOCALE_META[k]);
  const tags = localeKeys.map((k) => {
    const meta = LOCALE_META[k];
    return `<link rel="alternate" hreflang="${meta.hreflang}" href="https://heartopia.life${meta.prefix}/${rel}">`;
  });
  tags.push(`<link rel="alternate" hreflang="x-default" href="https://heartopia.life/${rel}">`);
  return tags.join('');
}

export function renderHuntPage(hunt, localeKey, todayIso) {
  const meta = LOCALE_META[localeKey];
  const t = hunt.locales[localeKey];
  const rel = `events/${hunt.eventSlug}/${hunt.slug}/`;
  const canonical = `https://heartopia.life${meta.prefix}/${rel}`;
  const eventHref = `${meta.prefix}/events/${hunt.eventSlug}/`;
  const hubHref = `${meta.prefix}/events/`;
  const routes = (hunt.routes || []).slice().sort((a, b) => a.day - b.day);
  const verifiedCount = routes.filter((r) => effectiveStatus(r, todayIso) === 'verified').length;
  const unlockedCount = routes.filter((r) => effectiveStatus(r, todayIso) !== 'scheduled').length;

  const faqSchema = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: (t.faqs || []).map(([q, a]) => ({
      '@type': 'Question',
      name: q,
      acceptedAnswer: { '@type': 'Answer', text: a },
    })),
  };

  const dayTitle = (r) => (t.daySuffix ? `${t.dayLabel} ${r.day} ${t.daySuffix}` : `${t.dayLabel} ${r.day}`);

  const cards = routes.map((r) => {
    const st = effectiveStatus(r, todayIso);
    const badgeClass = st === 'verified'
      ? 'bg-emerald-100 text-emerald-900'
      : st === 'unlocked_pending'
        ? 'bg-amber-100 text-amber-900'
        : 'bg-stone-100 text-stone-700';
    const badgeText = st === 'verified'
      ? t.statusVerified
      : st === 'unlocked_pending'
        ? t.statusUnlocked
        : t.statusScheduled;
    const locText = st === 'verified'
      ? r.location
      : st === 'unlocked_pending'
        ? (r.location || t.pendingLocation)
        : t.scheduledLocation;
    const bubbleText = st === 'verified'
      ? r.rewardBubble
      : st === 'unlocked_pending'
        ? (r.rewardBubble || t.pendingBubble)
        : t.scheduledBubble;
    const searchBlob = `${r.day} ${r.name} ${r.color} ${locText} ${bubbleText}`.toLowerCase();

    return `<article id="${esc(r.id)}" data-hunt-card data-status="${st}" data-search="${esc(searchBlob)}" class="card scroll-mt-24 flex flex-col justify-between p-5">
      <div>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="rounded-full bg-cozy-peach px-2.5 py-1 text-xs font-bold text-cozy-bark">${esc(dayTitle(r))}</span>
          <span class="rounded-full px-2.5 py-1 text-xs font-bold ${badgeClass}">${esc(badgeText)}</span>
        </div>
        <h3 class="mt-3 text-lg font-bold text-cozy-bark">${esc(r.name)}</h3>
        <p class="mt-1 text-xs font-semibold text-[#8b7355]">${esc(t.unlockLabel)}: ${esc(r.unlockDate)} · ${esc(r.color)}</p>
        <dl class="mt-4 space-y-2.5 text-sm">
          <div>
            <dt class="text-xs font-black uppercase text-[#bd506b]">${esc(t.locationLabel)}</dt>
            <dd class="mt-1 leading-6 text-[#6b5847]">${esc(locText)}</dd>
          </div>
          <div>
            <dt class="text-xs font-black uppercase text-[#8b7355]">${esc(t.bubbleLabel)}</dt>
            <dd class="mt-1 leading-6 text-[#6b5847]">${esc(bubbleText)}</dd>
          </div>
        </dl>
      </div>
      <button type="button" data-hunt-check="${esc(r.id)}" class="hunt-btn mt-5 w-full rounded-lg border border-[#d9c8bb] bg-[#fffaf6] px-3 py-2 text-xs font-bold text-cozy-bark transition hover:border-cozy-coral">${esc(t.markDone)}</button>
    </article>`;
  }).join('\n');

  const navLinks = meta.nav.map(([label, href]) => `<a href="${href}" class="${href === hubHref ? 'text-cozy-coral' : 'hover:text-cozy-coral'} transition-colors">${esc(label)}</a>`).join('');
  const prereqList = (hunt.prerequisites || []).map((item) => `<li>&bull; ${esc(item)}</li>`).join('');
  const stepList = (hunt.howItWorks || []).map((item, idx) => `<li><strong>${idx + 1}.</strong> ${esc(item)}</li>`).join('');
  const faqList = (t.faqs || []).map(([q, a], idx) => `<details class="card p-5"${idx === 0 ? ' open' : ''}><summary class="cursor-pointer font-bold text-cozy-bark">${esc(q)}</summary><p class="mt-3 text-sm leading-7 text-[#6b5847]">${esc(a)}</p></details>`).join('');

  return `<!doctype html>
<html lang="${meta.lang}">
<head>
<meta charset="UTF-8"><script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(t.title)}</title>
<meta name="description" content="${esc(t.description)}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="${canonical}">${buildAlternates(hunt)}
<meta property="og:type" content="article">
<meta property="og:locale" content="${meta.og}">
<meta property="og:title" content="${esc(t.title)}">
<meta property="og:description" content="${esc(t.description)}">
<meta property="og:url" content="${canonical}">
<meta property="og:site_name" content="Heartopia.Life">
<meta property="og:image" content="https://heartopia.life${esc(hunt.artwork)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${esc(t.title)}">
<meta name="twitter:description" content="${esc(t.description)}">
<meta name="twitter:image" content="https://heartopia.life${esc(hunt.artwork)}">
<link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<script src="https://cdn.tailwindcss.com"></script>
<script>tailwind.config={theme:{extend:{colors:{cozy:{cream:'#FFF8F0',peach:'#FFE5D9',coral:'#FF9B85',sage:'#A8C686',wood:'#8B7355',bark:'#5D4E37'}},fontFamily:{display:['Georgia','serif'],body:['system-ui','-apple-system','sans-serif']}}}}</script>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','G-FRJ91G3VRR');</script>
<script data-cfasync="false">window.nitroAds=window.nitroAds||{createAd:function(){return new Promise(e=>{window.nitroAds.queue.push(["createAd",arguments,e])})},addUserToken:function(){window.nitroAds.queue.push(["addUserToken",arguments])},queue:[]};</script>
<script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script>
<script type="application/ld+json">${JSON.stringify(faqSchema)}</script>
<style>html{scroll-behavior:smooth}.card{background:#fff;border:1px solid #e7d5c8;border-radius:.75rem}.hunt-btn.is-done{background:#d1fae5;border-color:#059669;color:#065f46}.filter-pill.is-active{background:#5D4E37;color:#fff;border-color:#5D4E37}</style>
</head>
<body data-format="other" class="bg-cozy-cream text-cozy-bark font-body">
<header class="sticky top-0 z-50 border-b border-cozy-peach bg-white/95 backdrop-blur">
<nav class="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
<a href="/" class="flex items-center gap-2"><img src="/favicon-96x96.png" alt="Heartopia.Life" class="h-7 w-7"><strong class="font-display text-xl">Heartopia<span class="text-cozy-sage">.Life</span></strong></a>
<div class="flex flex-wrap justify-end gap-4 text-sm font-bold">${navLinks}</div>
</nav>
</header>
<main data-daily-hunt="${esc(hunt.id)}">
<section class="border-b border-cozy-peach bg-white">
<div class="mx-auto grid max-w-6xl gap-8 px-5 py-10 md:grid-cols-[1.15fr_.85fr] md:items-center">
<div>
<nav aria-label="Breadcrumb" class="mb-3 text-xs font-semibold text-[#8b7355]">
<a href="${hubHref}" class="hover:text-cozy-coral">${esc(t.allEvents)}</a><span class="mx-1.5">/</span><a href="${eventHref}" class="hover:text-cozy-coral">${esc(hunt.eventName)}</a><span class="mx-1.5">/</span><span>${esc(hunt.targetEntity)}</span>
</nav>
<div class="flex flex-wrap gap-2">
<span class="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-900">${esc(t.eyebrow)}</span>
<span class="rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-900">${verifiedCount}/${hunt.total} ${esc(t.statusVerified)} · ${unlockedCount}/${hunt.total} Unlocked</span>
<span class="rounded-full bg-stone-100 px-3 py-1 text-xs font-bold text-stone-700">Updated ${esc(hunt.updatedAt)}</span>
</div>
<h1 class="mt-4 font-display text-3xl font-bold leading-tight md:text-4xl">${esc(t.h1)}</h1>
<p class="mt-4 text-base leading-7 text-[#6b5847]">${esc(t.intro)}</p>
<div class="mt-6 flex flex-wrap gap-3 text-sm font-bold">
<a href="#checklist" class="rounded-lg bg-cozy-bark px-4 py-2.5 text-white hover:bg-cozy-coral">${esc(t.checklistTitle)}</a>
<a href="${eventHref}" class="rounded-lg border border-[#d9c8bb] bg-[#fffaf6] px-4 py-2.5 hover:border-cozy-coral">${esc(t.backEvent)}</a>
</div>
</div>
<img src="${esc(hunt.artwork)}" alt="${esc(hunt.artworkAlt)}" class="aspect-[16/9] w-full rounded-xl border border-cozy-peach object-cover">
</div>
</section>

<section class="mx-auto max-w-6xl px-5 py-10">
<div class="grid gap-6 md:grid-cols-2">
<article class="card p-6 bg-[#fffaf6]">
<h2 class="font-display text-xl font-bold">${esc(t.prereqTitle)}</h2>
<ul class="mt-3 space-y-2 text-sm leading-6 text-[#6b5847]">${prereqList}</ul>
<p class="mt-4 rounded-lg bg-amber-50 p-3 text-xs leading-5 text-amber-950">${esc(hunt.unlockRule)}</p>
</article>
<article class="card p-6 bg-[#fffaf6]">
<h2 class="font-display text-xl font-bold">${esc(t.stepsTitle)}</h2>
<ol class="mt-3 space-y-2 text-sm leading-6 text-[#6b5847]">${stepList}</ol>
</article>
</div>
</section>

<section id="checklist" class="border-y border-[#eaded2] bg-white scroll-mt-16">
<div class="mx-auto max-w-6xl px-5 py-12">
<div class="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
<div>
<p class="text-xs font-black uppercase text-[#bd506b]">${esc(hunt.startDate)} – ${esc(hunt.endDate)}</p>
<h2 class="mt-1 font-display text-3xl font-bold">${esc(t.checklistTitle)}</h2>
<p class="mt-2 text-sm font-bold text-cozy-bark"><span id="hunt-progress-count">0</span> / ${hunt.total} ${esc(t.markedDone.replace(' ✓', ''))}</p>
</div>
<div class="flex flex-wrap items-center gap-2">
<input id="hunt-search" type="search" placeholder="${esc(t.searchPlaceholder)}" class="rounded-lg border border-[#d9c8bb] bg-[#fffaf6] px-3 py-2 text-sm focus:border-cozy-coral focus:outline-none">
<button type="button" data-filter="all" class="filter-pill is-active rounded-lg border border-[#d9c8bb] px-3 py-2 text-xs font-bold">${esc(t.filterAll)}</button>
<button type="button" data-filter="verified" class="filter-pill rounded-lg border border-[#d9c8bb] bg-white px-3 py-2 text-xs font-bold">${esc(t.filterVerified)}</button>
<button type="button" data-filter="remaining" class="filter-pill rounded-lg border border-[#d9c8bb] bg-white px-3 py-2 text-xs font-bold">${esc(t.filterRemaining)}</button>
</div>
</div>
<div class="mt-7 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
${cards}
</div>
</div>
</section>

<section id="faq" class="mx-auto max-w-6xl px-5 py-12">
<h2 class="font-display text-2xl font-bold">${esc(t.faqTitle)}</h2>
<div class="mt-5 space-y-4">${faqList}</div>
<div class="mt-8 flex flex-wrap gap-3 text-sm font-bold">
<a class="rounded-lg bg-cozy-bark px-4 py-2.5 text-white hover:bg-cozy-coral" href="${eventHref}">${esc(t.backEvent)}</a>
<a class="rounded-lg border border-[#d9c8bb] bg-white px-4 py-2.5 hover:border-cozy-coral" href="${hubHref}">${esc(t.allEvents)}</a>
<a class="rounded-lg border border-[#d9c8bb] bg-white px-4 py-2.5 hover:border-cozy-coral" href="/tools/my-progress/">My Progress</a>
</div>
</section>

<script>(function(){const key=${JSON.stringify(`heartopia-hunt-${hunt.id}-${localeKey}`)};const cards=[...document.querySelectorAll('[data-hunt-card]')];const btns=[...document.querySelectorAll('[data-hunt-check]')];const pills=[...document.querySelectorAll('[data-filter]')];const search=document.getElementById('hunt-search');const countEl=document.getElementById('hunt-progress-count');const labelDone=${JSON.stringify(t.markedDone)};const labelTodo=${JSON.stringify(t.markDone)};let saved=[];let mode='all';try{saved=JSON.parse(localStorage.getItem(key)||'[]')}catch{}function render(){btns.forEach(b=>{const ok=saved.includes(b.dataset.huntCheck);b.classList.toggle('is-done',ok);b.textContent=ok?labelDone:labelTodo});countEl.textContent=saved.length;const q=(search.value||'').trim().toLowerCase();cards.forEach(c=>{const id=c.id;const ok=saved.includes(id);const st=c.dataset.status;const hitQ=!q||c.dataset.search.includes(q);const hitM=mode==='all'||(mode==='verified'&&st==='verified')||(mode==='remaining'&&!ok);c.style.display=(hitQ&&hitM)?'':'none'})}btns.forEach(b=>b.addEventListener('click',()=>{const id=b.dataset.huntCheck;saved=saved.includes(id)?saved.filter(x=>x!==id):[...saved,id];try{localStorage.setItem(key,JSON.stringify(saved))}catch{}render()}));pills.forEach(p=>p.addEventListener('click',()=>{mode=p.dataset.filter;pills.forEach(x=>x.classList.toggle('is-active',x===p));render()}));search.addEventListener('input',render);render()})();</script>
<div id="heartopia_in_content" class="mx-auto my-8 max-w-6xl px-5"></div>
</main>
<footer class="mt-12 bg-cozy-bark py-8 text-white">
<div class="mx-auto max-w-6xl px-4 text-sm">
<strong class="font-display text-lg">Heartopia<span class="text-cozy-sage">.Life</span></strong>
<p class="mt-2 text-white/70">${esc(meta.footer)}</p>
</div>
</footer>
<script>(function(){function a(){if(window.__heartopiaEventAds||!window.nitroAds)return;window.__heartopiaEventAds=true;window.nitroAds.createAd('heartopia_anchor',{format:'anchor-v2',anchor:'bottom',anchorBgColor:'rgb(0 0 0 / 80%)',anchorClose:true,mediaQuery:'(max-width: 1024px)'});window.nitroAds.createAd('heartopia_side_rail',{format:'rail',rail:'right',railStickyTop:70,mediaQuery:'(min-width: 1025px)'});window.nitroAds.createAd('heartopia_floating_video',{format:'floating',floating:{position:'left'},mediaQuery:'(min-width: 1025px)'});for(const id of ['heartopia_in_content','heartopia_in_content_2'])if(document.getElementById(id))window.nitroAds.createAd(id,{format:'display',sizes:[[300,250],[336,280],[728,90]],collapseEmpty:true})}if(window.nitroAds&&window.nitroAds.loaded)a();else document.addEventListener('nitroAds.loaded',a,{once:true})})();</script>
</body>
</html>
`;
}

export function buildAllDailyHunts({ todayIso = new Date().toISOString().slice(0, 10), dryRun = false, huntsDir: customHuntsDir = huntsDir } = {}) {
  if (!fs.existsSync(customHuntsDir)) return [];
  const files = fs.readdirSync(customHuntsDir).filter((f) => f.endsWith('.json')).sort();
  const written = [];
  for (const file of files) {
    const hunt = JSON.parse(fs.readFileSync(path.join(customHuntsDir, file), 'utf8'));
    assertNoBlockedFields(hunt, `data/daily-hunts/${file}`);
    for (const localeKey of Object.keys(hunt.locales || {})) {
      if (!LOCALE_META[localeKey]) continue;
      const prefix = LOCALE_META[localeKey].prefix.replace(/^\//, '');
      const relOut = path.join(prefix, 'events', hunt.eventSlug, hunt.slug, 'index.html');
      const absOut = path.join(root, relOut);
      const html = renderHuntPage(hunt, localeKey, todayIso);
      if (!dryRun) {
        fs.mkdirSync(path.dirname(absOut), { recursive: true });
        fs.writeFileSync(absOut, html, 'utf8');
      }
      written.push(relOut.replace(/\\/g, '/'));
    }
  }
  return written;
}

if (process.argv[1] && path.resolve(process.argv[1]) === import.meta.filename) {
  const dryRun = process.argv.includes('--dry-run');
  const asOfIdx = process.argv.indexOf('--as-of');
  const todayIso = asOfIdx >= 0 && process.argv[asOfIdx + 1]
    ? process.argv[asOfIdx + 1]
    : new Date().toISOString().slice(0, 10);
  const files = buildAllDailyHunts({ todayIso, dryRun });
  console.log(`${dryRun ? '[DRY-RUN] Would render' : 'Rendered'} ${files.length} daily hunt page(s) as of ${todayIso}.`);
}
