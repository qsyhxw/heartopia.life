import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dataDir = path.join(root, 'data', 'wintertide-subtopics');
const SITE_ORIGIN = 'https://heartopia.life';
const PUBLISHED_DATE = '2026-12-24';

const LOCALES = [
  {
    code: 'en',
    htmlLang: 'en',
    hreflang: 'en',
    ogLocale: 'en_US',
    prefix: '',
    hubPath: '/events/wintertide-wishes/',
    eventsPath: '/events/',
    santasPath: '/events/wintertide-wishes/santas-trail/',
    homeLabel: 'Home',
    eventsLabel: 'Events',
    hubLabel: 'Wintertide Wishes',
    updatedPrefix: 'Updated 2026-12-24 · Dec 23 Patch',
    mobileHubLabel: 'Event Hub',
    quickNavTitle: 'On this page',
    relatedTitle: 'More Wintertide Wishes & Dec 23 Patch Guides',
    backHubLabel: 'Wintertide Wishes Hub',
    santasLabel: "Santa's Trail Checklist",
    allEventsLabel: 'All Events',
    enGuideLabel: '',
    faqTitlePrefix: 'Frequently Asked Questions',
    footerNote: 'Unofficial fan guide for Heartopia. Confirm live event dates, server reset windows, and in-game unlock conditions in the live event menu.',
    navItems: [
      { href: '/guides/map/', label: 'Map' },
      { href: '/codes/', label: 'Codes' },
      { href: '/guides/', label: 'Guides' },
      { href: '/hobbies/', label: 'Hobbies' },
      { href: '/events/', label: 'Events', active: true },
      { href: '/database/', label: 'Database' },
      { href: '/npcs/', label: 'NPCs' }
    ]
  },
  {
    code: 'id',
    htmlLang: 'id',
    hreflang: 'id',
    ogLocale: 'id_ID',
    prefix: '/id',
    hubPath: '/id/events/wintertide-wishes/',
    eventsPath: '/id/events/',
    santasPath: '/id/events/wintertide-wishes/santas-trail/',
    homeLabel: 'Beranda',
    eventsLabel: 'Event',
    hubLabel: 'Wintertide Wishes',
    updatedPrefix: 'Diperbarui 2026-12-24 · Update 23 Des',
    mobileHubLabel: 'Hub Event',
    quickNavTitle: 'Daftar Isi',
    relatedTitle: 'Panduan Wintertide Wishes & Update 23 Des Lainnya',
    backHubLabel: 'Panduan Wintertide Wishes',
    santasLabel: "Checklist Santa's Trail",
    allEventsLabel: 'Semua Event',
    enGuideLabel: 'English Full Guide',
    faqTitlePrefix: 'Pertanyaan Umum (FAQ)',
    footerNote: 'Situs penggemar tidak resmi Heartopia. Konfirmasikan jadwal waktu server dan syarat buka fitur langsung di menu dalam game.',
    navItems: [
      { href: '/id/events/', label: 'Event', active: true },
      { href: '/id/codes/', label: 'Kode' },
      { href: '/id/guides/gacha/', label: 'Gacha' },
      { href: '/id/guides/top-up/', label: 'Top Up' },
      { href: '/id/download/', label: 'Download' }
    ]
  },
  {
    code: 'pt-br',
    htmlLang: 'pt-BR',
    hreflang: 'pt-BR',
    ogLocale: 'pt_BR',
    prefix: '/pt-br',
    hubPath: '/pt-br/events/wintertide-wishes/',
    eventsPath: '/pt-br/events/',
    santasPath: '/pt-br/events/wintertide-wishes/santas-trail/',
    homeLabel: 'Início',
    eventsLabel: 'Eventos',
    hubLabel: 'Wintertide Wishes',
    updatedPrefix: 'Atualizado 2026-12-24 · Patch 23/12',
    mobileHubLabel: 'Hub Evento',
    quickNavTitle: 'Nesta página',
    relatedTitle: 'Mais Guias de Wintertide Wishes e Patch 23/12',
    backHubLabel: 'Guia Wintertide Wishes',
    santasLabel: "Checklist Santa's Trail",
    allEventsLabel: 'Todos os Eventos',
    enGuideLabel: 'English Full Guide',
    faqTitlePrefix: 'Perguntas Frequentes (FAQ)',
    footerNote: 'Site de fãs não oficial de Heartopia. Confirme horários do servidor e requisitos de desbloqueio no menu de eventos dentro do jogo.',
    navItems: [
      { href: '/pt-br/events/', label: 'Eventos', active: true },
      { href: '/pt-br/codes/', label: 'Códigos' },
      { href: '/pt-br/guides/gacha/', label: 'Gacha' },
      { href: '/pt-br/guides/top-up/', label: 'Recarga' },
      { href: '/pt-br/download/', label: 'Download' }
    ]
  },
  {
    code: 'ja',
    htmlLang: 'ja',
    hreflang: 'ja',
    ogLocale: 'ja_JP',
    prefix: '/ja',
    hubPath: '/ja/events/wintertide-wishes/',
    eventsPath: '/ja/events/',
    santasPath: '/ja/events/wintertide-wishes/santas-trail/',
    homeLabel: 'ホーム',
    eventsLabel: 'イベント',
    hubLabel: '冬の願いカーニバル',
    updatedPrefix: '更新日 2026-12-24 ・ 12/23 アプデ対応',
    mobileHubLabel: 'イベント一覧',
    quickNavTitle: '目次',
    relatedTitle: '冬の願いカーニバル＆12/23 アプデ関連ガイド',
    backHubLabel: '冬の願いカーニバル総合攻略',
    santasLabel: 'クリスマスの足跡リスト',
    allEventsLabel: 'イベント一覧',
    enGuideLabel: 'English Full Guide',
    faqTitlePrefix: 'よくある質問（FAQ）',
    footerNote: 'ハートピアスローライフ（Heartopia）の非公式ファンガイドです。開催日程や解放条件はゲーム内お知らせとサーバー時間をご確認ください。',
    navItems: [
      { href: '/ja/events/', label: 'イベント', active: true },
      { href: '/ja/codes/', label: 'コード' },
      { href: '/ja/guides/gacha/', label: 'ガチャ' },
      { href: '/ja/guides/top-up/', label: '課金' }
    ]
  },
  {
    code: 'zh-tw',
    htmlLang: 'zh-Hant',
    hreflang: 'zh-Hant',
    ogLocale: 'zh_TW',
    prefix: '/zh-tw',
    hubPath: '/zh-tw/events/wintertide-wishes/',
    eventsPath: '/zh-tw/events/',
    santasPath: '/zh-tw/events/wintertide-wishes/santas-trail/',
    homeLabel: '首頁',
    eventsLabel: '活動',
    hubLabel: '冬願嘉年華',
    updatedPrefix: '更新日期 2026-12-24 · 12/23 改版',
    mobileHubLabel: '活動總覽',
    quickNavTitle: '本頁目錄',
    relatedTitle: '更多冬願嘉年華與 12/23 改版專題',
    backHubLabel: '冬願嘉年華總攻略',
    santasLabel: '聖誕尋蹤打卡清單',
    allEventsLabel: '所有活動',
    enGuideLabel: 'English Full Guide',
    faqTitlePrefix: '常見問題（FAQ）',
    footerNote: '心動小鎮（Heartopia）非官方粉絲攻略站。實際活動時間、解鎖門檻與獎勵請以遊戲內公告與伺服器時間為準。',
    navItems: [
      { href: '/zh-tw/events/', label: '活動', active: true },
      { href: '/zh-tw/codes/', label: '兌換碼' },
      { href: '/guides/gacha/', label: '轉蛋' },
      { href: '/zh-tw/guides/top-up/', label: '儲值' }
    ]
  }
];

const MEDIA = {
  'rosa-time': { src: '/img/events/rosa-time-pv-hero.webp', width: 1280, height: 720, fit: 'contain' },
  'town-moments-scrapbook': { src: '/img/events/wintertide-wishes.jpg', width: 1280, height: 720 },
  'terrain-building': { src: '/img/screenshot_05.jpg', width: 1920, height: 1080 },
  'hobby-levels-and-collectibles': { src: '/img/screenshot_01.jpg', width: 1920, height: 1080 },
  'beta-controller-support-on-pc': { src: '/img/screenshot_03.jpg', width: 1920, height: 1080 },
  'curation-guide': { src: '/img/screenshot_02.jpg', width: 1920, height: 1080 }
};

function esc(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function safeJsonLd(obj) {
  return JSON.stringify(obj, null, 2).replaceAll('<', '\\u003c');
}

function buildHreflangs(slug) {
  const links = LOCALES.map(
    (loc) => `<link rel="alternate" hreflang="${loc.hreflang}" href="${SITE_ORIGIN}${loc.prefix}/events/wintertide-wishes/${slug}/">`
  );
  links.push(`<link rel="alternate" hreflang="x-default" href="${SITE_ORIGIN}/events/wintertide-wishes/${slug}/">`);
  return links.join('');
}

function renderSection(sec) {
  const parts = [];
  parts.push(`<section id="${esc(sec.id)}" class="surface scroll-mt-24 p-6 md:p-7">`);
  parts.push(`<h2 class="font-display text-2xl font-bold text-cozy-bark">${esc(sec.heading)}</h2>`);
  if (sec.intro) {
    parts.push(`<p class="mt-3 text-sm leading-7 text-cozy-wood">${esc(sec.intro)}</p>`);
  }
  if (Array.isArray(sec.paragraphs)) {
    for (const p of sec.paragraphs) {
      parts.push(`<p class="mt-3 text-sm leading-7 text-cozy-wood">${esc(p)}</p>`);
    }
  }
  if (sec.callout) {
    const tone = sec.callout.tone === 'warn' ? 'warn bg-amber-50' : 'safe bg-emerald-50/70';
    parts.push(`<div class="${tone} mt-4 rounded-md p-4 text-sm leading-7 text-cozy-bark"><strong>${esc(sec.callout.title)}:</strong> ${esc(sec.callout.body)}</div>`);
  }
  if (sec.table) {
    parts.push('<div class="mt-5 overflow-x-auto rounded-lg border border-[#eaded2]">');
    parts.push('<table class="w-full min-w-[560px] text-left text-sm">');
    parts.push('<thead class="bg-cozy-cream text-xs uppercase tracking-wide text-cozy-wood"><tr>');
    for (const col of sec.table.headers) {
      parts.push(`<th class="px-4 py-3 font-bold">${esc(col)}</th>`);
    }
    parts.push('</tr></thead><tbody class="divide-y divide-[#f0e5da] bg-white">');
    for (const row of sec.table.rows) {
      parts.push('<tr>');
      row.forEach((cell, idx) => {
        const cls = idx === 0 ? 'px-4 py-3 font-bold text-cozy-bark' : 'px-4 py-3 text-cozy-wood';
        parts.push(`<td class="${cls}">${esc(cell)}</td>`);
      });
      parts.push('</tr>');
    }
    parts.push('</tbody></table></div>');
  }
  if (Array.isArray(sec.cards) && sec.cards.length) {
    parts.push('<div class="mt-5 grid gap-4 md:grid-cols-2">');
    for (const card of sec.cards) {
      parts.push('<div class="rounded-lg border border-[#eaded2] bg-cozy-cream/70 p-4">');
      parts.push(`<h3 class="font-bold text-cozy-bark">${esc(card.title)}</h3>`);
      parts.push(`<p class="mt-2 text-sm leading-6 text-cozy-wood">${esc(card.body)}</p>`);
      parts.push('</div>');
    }
    parts.push('</div>');
  }
  if (Array.isArray(sec.steps) && sec.steps.length) {
    parts.push('<ol class="mt-4 list-decimal space-y-2.5 pl-5 text-sm leading-7 text-cozy-wood">');
    for (const step of sec.steps) {
      parts.push(`<li><strong class="text-cozy-bark">${esc(step.title)}:</strong> ${esc(step.body)}</li>`);
    }
    parts.push('</ol>');
  }
  if (Array.isArray(sec.bullets) && sec.bullets.length) {
    parts.push('<ul class="mt-4 space-y-2.5 text-sm leading-7 text-cozy-wood">');
    for (const b of sec.bullets) {
      if (typeof b === 'string') {
        parts.push(`<li>&bull; ${esc(b)}</li>`);
      } else {
        parts.push(`<li>&bull; <strong class="text-cozy-bark">${esc(b.label)}:</strong> ${esc(b.text)}</li>`);
      }
    }
    parts.push('</ul>');
  }
  if (Array.isArray(sec.gallery) && sec.gallery.length) {
    parts.push('<div class="mt-5 grid gap-4 md:grid-cols-2">');
    for (const img of sec.gallery) {
      parts.push('<figure class="overflow-hidden rounded-lg border border-[#eaded2] bg-cozy-cream/50">');
      parts.push(`<img src="${img.src}" alt="${esc(img.alt)}" width="${img.width}" height="${img.height}" loading="lazy" class="block h-auto w-full object-contain" style="max-height:min(70vh,420px)">`);
      if (img.caption) {
        parts.push(`<figcaption class="px-3.5 py-2.5 text-xs leading-5 text-cozy-wood">${esc(img.caption)}</figcaption>`);
      }
      parts.push('</figure>');
    }
    parts.push('</div>');
  }
  if (Array.isArray(sec.links) && sec.links.length) {
    parts.push('<div class="mt-4 flex flex-wrap gap-3 text-sm font-bold">');
    for (const lnk of sec.links) {
      const extAttrs = lnk.external ? ' target="_blank" rel="noopener noreferrer"' : '';
      parts.push(`<a class="rounded border border-cozy-bark bg-white px-3.5 py-2 text-cozy-bark hover:border-cozy-coral" href="${lnk.href}"${extAttrs}>${esc(lnk.label)}</a>`);
    }
    parts.push('</div>');
  }
  parts.push('</section>');
  return parts.join('\n');
}

function renderPage(locale, page, allPages) {
  const media = MEDIA[page.slug];
  if (!media) throw new Error(`Missing media config for slug: ${page.slug}`);
  const canonicalPath = `${locale.prefix}/events/wintertide-wishes/${page.slug}/`;
  const canonicalUrl = `${SITE_ORIGIN}${canonicalPath}`;
  const ogImage = `${SITE_ORIGIN}${media.src}`;

  const modifiedDate = page.dateModified || PUBLISHED_DATE;
  const updatedLabel = page.updatedBadge || locale.updatedPrefix;
  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Article',
        headline: page.title,
        description: page.description,
        datePublished: PUBLISHED_DATE,
        dateModified: modifiedDate,
        image: ogImage,
        author: { '@type': 'Organization', name: 'Heartopia.Life' },
        mainEntityOfPage: canonicalUrl
      },
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: locale.homeLabel, item: `${SITE_ORIGIN}${locale.prefix || ''}/` },
          { '@type': 'ListItem', position: 2, name: locale.eventsLabel, item: `${SITE_ORIGIN}${locale.eventsPath}` },
          { '@type': 'ListItem', position: 3, name: locale.hubLabel, item: `${SITE_ORIGIN}${locale.hubPath}` },
          { '@type': 'ListItem', position: 4, name: page.shortTitle, item: canonicalUrl }
        ]
      },
      {
        '@type': 'FAQPage',
        mainEntity: page.faq.map((item) => ({
          '@type': 'Question',
          name: item.q,
          acceptedAnswer: {
            '@type': 'Answer',
            text: item.a
          }
        }))
      }
    ]
  };

  const navHtml = locale.navItems
    .map((item) => {
      const cls = item.active ? 'font-bold text-cozy-coral' : 'transition-colors hover:text-cozy-coral';
      return `<a href="${item.href}" class="${cls}">${esc(item.label)}</a>`;
    })
    .join('');

  const quickNavHtml = page.sections
    .map((s) => `<a href="#${esc(s.id)}" class="rounded-full border border-[#e3d2c3] bg-cozy-cream px-3 py-1.5 text-xs font-bold text-cozy-bark transition hover:border-cozy-coral">${esc(s.navLabel || s.heading)}</a>`)
    .join('');

  const statsHtml = page.stats
    .map(
      (st) => `<div class="surface p-4">
<strong class="text-xs uppercase tracking-wide text-cozy-coral">${esc(st.label)}</strong>
<p class="mt-1.5 text-base font-bold text-cozy-bark">${esc(st.value)}</p>
<p class="mt-1 text-xs leading-5 text-cozy-wood">${esc(st.sub)}</p>
</div>`
    )
    .join('\n');

  const sectionsHtml = page.sections.map(renderSection).join('\n\n');

  const faqHtml = page.faq
    .map(
      (item, idx) => `<details class="surface p-5"${idx === 0 ? ' open' : ''}>
<summary class="cursor-pointer font-bold text-cozy-bark">${esc(item.q)}</summary>
<p class="mt-3 text-sm leading-7 text-cozy-wood">${esc(item.a)}</p>
</details>`
    )
    .join('\n');

  const relatedPages = allPages.filter((p) => p.slug !== page.slug);
  const relatedCardsHtml = relatedPages
    .map((rel) => {
      const relUrl = `${locale.prefix}/events/wintertide-wishes/${rel.slug}/`;
      return `<a href="${relUrl}" class="surface card-hover block p-4">
<span class="text-xs font-bold uppercase tracking-wide text-cozy-coral">${esc(rel.badge)}</span>
<h3 class="mt-1.5 font-bold text-cozy-bark">${esc(rel.shortTitle)}</h3>
<p class="mt-1 text-xs leading-6 text-cozy-wood">${esc(rel.cardSummary)}</p>
</a>`;
    })
    .join('\n');

  const extraLinksHtml = (page.extraLinks || [])
    .map((lnk) => `<a class="rounded border border-cozy-bark bg-white px-4 py-2.5 hover:border-cozy-coral" href="${lnk.href}">${esc(lnk.label)}</a>`)
    .join('\n');

  const enFallbackLink = locale.code === 'en'
    ? ''
    : `\n<a class="rounded border border-cozy-bark bg-white px-4 py-2.5 hover:border-cozy-coral" href="/events/wintertide-wishes/${page.slug}/">${esc(locale.enGuideLabel)}</a>`;

  const html = `<!doctype html>
<html lang="${locale.htmlLang}">
<head>
<meta charset="UTF-8"><script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(page.title)}</title>
<meta name="description" content="${esc(page.description)}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="${canonicalUrl}">${buildHreflangs(page.slug)}
<meta property="og:type" content="article">
<meta property="og:locale" content="${locale.ogLocale}">
<meta property="og:title" content="${esc(page.title)}">
<meta property="og:description" content="${esc(page.description)}">
<meta property="og:url" content="${canonicalUrl}">
<meta property="og:site_name" content="Heartopia.Life">
<meta property="og:image" content="${ogImage}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${esc(page.title)}">
<meta name="twitter:description" content="${esc(page.description)}">
<meta name="twitter:image" content="${ogImage}">
<link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="shortcut icon" href="/favicon.ico">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<script src="https://cdn.tailwindcss.com"></script>
<script>tailwind.config={theme:{extend:{colors:{cozy:{cream:'#FFF8F0',peach:'#FFE5D9',coral:'#FF9B85',sage:'#A8C686',wood:'#8B7355',bark:'#5D4E37'}},fontFamily:{display:['Georgia','serif'],body:['system-ui','sans-serif']}}}}</script>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','G-FRJ91G3VRR');</script>
<style>html{scroll-behavior:smooth}.surface{background:#fff;border:1px solid #eaded2;border-radius:.75rem}.card-hover{transition:transform .2s ease,box-shadow .2s ease}.card-hover:hover{transform:translateY(-2px);box-shadow:0 8px 16px rgba(139,115,85,.12)}.safe{border-left:4px solid #78a85a}.warn{border-left:4px solid #d59b2d}</style>
<script data-cfasync="false">window.nitroAds=window.nitroAds||{createAd:function(){return new Promise(e=>{window.nitroAds.queue.push(["createAd",arguments,e])})},addUserToken:function(){window.nitroAds.queue.push(["addUserToken",arguments])},queue:[]};</script><script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script>
<script type="application/ld+json">
${safeJsonLd(jsonLd)}
</script>
</head>
<body data-format="other" class="bg-cozy-cream text-cozy-bark font-body">
<header class="sticky top-0 z-50 border-b border-cozy-peach bg-white/95 backdrop-blur-md">
<nav class="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
<a href="${locale.prefix || ''}/" class="flex shrink-0 items-center gap-2"><img src="/favicon-96x96.png" alt="Heartopia.Life" width="28" height="28" class="h-7 w-7"><strong class="font-display text-xl">Heartopia<span class="text-cozy-sage">.Life</span></strong></a>
<div class="hidden flex-wrap justify-end gap-4 text-sm font-bold md:flex">${navHtml}</div>
<a href="${locale.hubPath}" class="rounded-lg bg-cozy-peach px-3 py-2 text-xs font-bold text-cozy-bark md:hidden">${esc(locale.mobileHubLabel)}</a>
</nav>
</header>

<main>
<section class="border-b border-cozy-peach bg-white">
<div class="mx-auto grid max-w-6xl gap-8 px-4 py-9 md:grid-cols-[1.15fr_.85fr] md:items-center">
<div>
<nav aria-label="Breadcrumb" class="mb-3 text-xs font-semibold text-cozy-wood">
<a href="${locale.prefix || ''}/" class="hover:text-cozy-coral">${esc(locale.homeLabel)}</a>
<span class="mx-1.5">/</span>
<a href="${locale.eventsPath}" class="hover:text-cozy-coral">${esc(locale.eventsLabel)}</a>
<span class="mx-1.5">/</span>
<a href="${locale.hubPath}" class="hover:text-cozy-coral">${esc(locale.hubLabel)}</a>
<span class="mx-1.5">/</span>
<span class="text-cozy-bark">${esc(page.shortTitle)}</span>
</nav>
<div class="flex flex-wrap gap-2">
<span class="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-900">${esc(page.badge)}</span>
<span class="rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-900">${esc(updatedLabel)}</span>
</div>
<h1 class="font-display mt-3 text-3xl font-bold leading-snug md:text-4xl">${esc(page.h1)}</h1>
<p class="mt-3 text-base leading-7 text-cozy-wood">${esc(page.lead)}</p>
<div class="safe mt-4 rounded-md bg-emerald-50/70 p-4 text-sm leading-6 text-cozy-bark">
<strong>${esc(page.answerLabel)}:</strong> ${esc(page.answerBox)}
</div>
<div class="mt-4 flex flex-wrap gap-2" aria-label="${esc(locale.quickNavTitle)}">
${quickNavHtml}
</div>
</div>
<figure>
<img src="${media.src}" alt="${esc(page.imageAlt)}" width="${media.width}" height="${media.height}" class="w-full rounded-xl border border-cozy-peach ${media.fit === 'contain' ? 'h-auto object-contain bg-cozy-cream' : 'object-cover'}" style="max-height:min(70vh,520px)">
</figure>
</div>
</section>

<div class="mx-auto max-w-6xl space-y-8 px-4 py-10">
<div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
${statsHtml}
</div>

${sectionsHtml}

<section id="faq" class="scroll-mt-24 space-y-4">
<h2 class="font-display text-2xl font-bold text-cozy-bark">${esc(page.faqHeading || locale.faqTitlePrefix)}</h2>
${faqHtml}
</section>

<section class="space-y-4">
<h2 class="font-display text-2xl font-bold text-cozy-bark">${esc(locale.relatedTitle)}</h2>
<div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
${relatedCardsHtml}
</div>
<div class="flex flex-wrap gap-3 pt-2 text-sm font-bold">
<a class="rounded bg-cozy-bark px-4 py-2.5 text-white hover:bg-cozy-coral" href="${locale.hubPath}">${esc(locale.backHubLabel)}</a>
<a class="rounded border border-cozy-bark bg-white px-4 py-2.5 hover:border-cozy-coral" href="${locale.santasPath}">${esc(locale.santasLabel)}</a>
<a class="rounded border border-cozy-bark bg-white px-4 py-2.5 hover:border-cozy-coral" href="${locale.eventsPath}">${esc(locale.allEventsLabel)}</a>
${extraLinksHtml}${enFallbackLink}
</div>
</section>
</div>
</main>

<div id="heartopia_in_content" class="mx-auto my-8 max-w-6xl px-4"></div>
<footer class="mt-12 bg-cozy-bark py-10 text-white">
<div class="mx-auto max-w-6xl px-4 text-sm">
<strong class="font-display text-xl">Heartopia<span class="text-cozy-sage">.Life</span></strong>
<p class="mt-3 text-white/75">${esc(locale.footerNote)}</p>
<div class="mt-4 flex flex-wrap gap-4 text-xs text-white/70">
<a href="/about/" class="hover:text-white">About</a>
<a href="/contact/" class="hover:text-white">Contact</a>
<a href="/privacy/" class="hover:text-white">Privacy</a>
</div>
</div>
</footer>
<script>(function(){function a(){if(window.__heartopiaEventAds||!window.nitroAds)return;window.__heartopiaEventAds=true;window.nitroAds.createAd('heartopia_anchor',{format:'anchor-v2',anchor:'bottom',anchorBgColor:'rgb(0 0 0 / 80%)',anchorClose:true,mediaQuery:'(max-width: 1024px)'});window.nitroAds.createAd('heartopia_side_rail',{format:'rail',rail:'right',railStickyTop:70,mediaQuery:'(min-width: 1025px)'});window.nitroAds.createAd('heartopia_floating_video',{format:'floating',floating:{position:'left'},mediaQuery:'(min-width: 1025px)'});for(const id of ['heartopia_in_content','heartopia_in_content_2'])if(document.getElementById(id))window.nitroAds.createAd(id,{format:'display',sizes:[[300,250],[336,280],[728,90]],collapseEmpty:true})}if(window.nitroAds&&window.nitroAds.loaded)a();else document.addEventListener('nitroAds.loaded',a,{once:true})})();</script>
</body>
</html>
`;

  return html
    .split('\n')
    .map((line) => line.replace(/[ \t]+$/g, ''))
    .join('\n');
}

const generated = [];
for (const locale of LOCALES) {
  const dataPath = path.join(dataDir, `${locale.code}.json`);
  if (!fs.existsSync(dataPath)) {
    throw new Error(`Missing locale dataset: ${dataPath}`);
  }
  const pages = JSON.parse(fs.readFileSync(dataPath, 'utf8'));
  for (const page of pages) {
    const relDir = locale.prefix
      ? path.join(locale.prefix.slice(1), 'events', 'wintertide-wishes', page.slug)
      : path.join('events', 'wintertide-wishes', page.slug);
    const outDir = path.join(root, relDir);
    fs.mkdirSync(outDir, { recursive: true });
    const outFile = path.join(outDir, 'index.html');
    const eol = fs.existsSync(outFile) && fs.readFileSync(outFile).includes('\r\n') ? '\r\n' : '\n';
    let rendered = renderPage(locale, page, pages);
    if (eol === '\r\n') rendered = rendered.replaceAll('\n', '\r\n');
    fs.writeFileSync(outFile, rendered, 'utf8');
    generated.push(path.join(relDir, 'index.html').replaceAll('\\', '/'));
  }
}

console.log(JSON.stringify({ generatedCount: generated.length, files: generated }, null, 2));
