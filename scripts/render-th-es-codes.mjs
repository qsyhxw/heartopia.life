import fs from 'node:fs/promises';
import path from 'node:path';

const root = process.cwd();
const dataPath = path.join(root, 'data', 'heartopia-codes.json');
const sitemapPath = path.join(root, 'sitemap.xml');
const data = JSON.parse(await fs.readFile(dataPath, 'utf8'));
const featuredCode = data.active.find((item) => item.status === 'new')?.code || data.active[0]?.code || '';

const esc = (s = '') => String(s)
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;');

const HREFLANGS = [
  ['en', 'https://heartopia.life/codes/'],
  ['ja', 'https://heartopia.life/ja/codes/'],
  ['zh-Hant', 'https://heartopia.life/zh-tw/codes/'],
  ['id', 'https://heartopia.life/id/codes/'],
  ['pt-BR', 'https://heartopia.life/pt-br/codes/'],
  ['th', 'https://heartopia.life/th/codes/'],
  ['es', 'https://heartopia.life/es/codes/'],
  ['x-default', 'https://heartopia.life/codes/']
];

const hreflangHtml = HREFLANGS
  .map(([lang, href]) => `<link rel="alternate" hreflang="${lang}" href="${href}">`)
  .join('\n    ');

const LOCALES = {
  th: {
    lang: 'th',
    og: 'th_TH',
    url: 'https://heartopia.life/th/codes/',
    outFile: path.join(root, 'th', 'codes', 'index.html'),
    title: 'โค้ด Heartopia ล่าสุด: รวมโค้ดแลกของรางวัลฟรีและวิธีเติมโค้ด',
    desc: 'รวมโค้ด Heartopia ล่าสุดที่ยังใช้งานได้ พร้อมของรางวัล วันหมดอายุ ขั้นตอนการแลกโค้ดในเกม และวิธีแก้เมื่อโค้ดใช้ไม่ได้สำหรับผู้เล่นไทย',
    h1: 'โค้ด Heartopia ล่าสุด',
    kicker: 'อัปเดตล่าสุด',
    homeLabel: 'หน้าแรก',
    crumbLabel: 'โค้ด Heartopia',
    intro: 'คัดลอกโค้ด Heartopia ที่กำลังใช้งานได้ด้านล่างเพื่อรับ Moonlight Crystals, Wishing Stars, Gold และไอเทมใช้งานฟรีผ่านกล่องจดหมายในเกม',
    imgAlt: 'ภาพหน้าต่างแลกโค้ดของขวัญในเกม Heartopia',
    activeTitle: 'โค้ด Heartopia ที่ใช้งานได้ตอนนี้',
    activeSub: 'กดปุ่มคัดลอกเพื่อป้องกันการพิมพ์ผิด โค้ดแต่ละตัวใช้ได้หนึ่งครั้งต่อหนึ่งบัญชีและควรตรวจสอบเวลาหมดอายุแบบ UTC',
    colCode: 'โค้ด',
    colReward: 'ของรางวัล',
    colExpiry: 'วันหมดอายุ',
    colAction: 'คัดลอก',
    copyLabel: 'คัดลอก',
    copiedLabel: 'คัดลอกแล้ว',
    newBadge: 'ใหม่',
    freeFallback: 'ของรางวัลฟรี (ตรวจสอบในจดหมายในเกม)',
    noExpiry: 'ยังไม่ประกาศวันหมดอายุ',
    howTitle: 'วิธีใส่โค้ด Heartopia ในเกม',
    steps: [
      'เข้าเกม Heartopia แล้วเปิดเมนูนาฬิกา (Watch) มุมขวาบน หรือกด Tab บน PC',
      'แตะที่ไอคอนตั้งค่า (Settings) แล้วเลือกแท็บทั่วไป (General)',
      'กดปุ่ม Redeem Code และวางโค้ดที่คัดลอกมาโดยไม่มีช่องว่างหน้า-หลัง',
      'ยืนยันการแลก จากนั้นเดินไปเปิดตู้จดหมาย (Mailbox) หน้าบ้านเพื่อรับของรางวัล'
    ],
    troubleTitle: 'แก้ปัญหาเมื่อใส่โค้ดไม่ผ่าน',
    troubleRows: [
      ['ข้อความ Invalid หรือไม่พบโค้ด', 'ตรวจตัวพิมพ์ใหญ่-เล็กและลบช่องว่างที่ติดมาตอนคัดลอก'],
      ['ขึ้นว่า Expired', 'โค้ดหมดเขตตามเวลา UTC แล้ว ตรวจสอบรายชื่อโค้ดหมดอายุด้านล่าง'],
      ['ขึ้นว่า Already Redeemed', 'บัญชีนี้เคยใช้โค้ดไปแล้ว (จำกัด 1 ครั้งต่อบัญชี)'],
      ['ไม่เห็นของในกระเป๋า', 'ของรางวัลจะส่งเข้ากล่องจดหมายหน้าบ้าน ไม่ได้เข้ากระเป๋าทันที']
    ],
    expiredTitle: 'โค้ดที่หมดอายุแล้ว',
    expiredTag: 'หมดอายุ',
    expiredArchiveLabel: 'ค้นหาโค้ดหมดอายุทั้งหมด',
    faqTitle: 'คำถามที่พบบ่อยเกี่ยวกับโค้ด Heartopia',
    faqs: [
      ['โค้ด Heartopia ล่าสุดมีกี่โค้ด?', `ขณะนี้มีโค้ดที่ตรวจสอบแล้ว ${data.active.length} โค้ด${featuredCode ? ` โดยรายการล่าสุดรวมถึง ${featuredCode} และโค้ดแจก Moonlight Crystals ประจำช่วงกิจกรรม` : ''}`],
      ['โค้ดแลกของฟรีใช้ได้ทุกเซิร์ฟเวอร์ไหม?', 'โค้ดกิจกรรมหลักส่วนใหญ่มักใช้ได้บนเซิร์ฟเวอร์ Global แต่บางโค้ดอาจผูกกับช่วงเวลา UTC หรือภูมิภาคเฉพาะ หากใช้ไม่ได้ให้ตรวจวันหมดอายุในตารางด้านบน'],
      ['รับของรางวัลจากโค้ด Heartopia ได้ที่ไหน?', 'หลังกดยืนยันในหน้า Redeem Code ระบบจะส่งไอเทมไปยัง Mailbox หน้าบ้านของคุณในเกม']
    ],
    relatedTitle: 'คู่มือ Heartopia ภาษาไทยและเครื่องมือยอดนิยม',
    relatedLinks: [
      ['/th/guides/top-up/', 'เติมเงิน Heartopia (เทียบช่องทางทางการ)'],
      ['/th/guides/fishing-locations/', 'คู่มือจุดตกปลา Heartopia'],
      ['/th/database/food-prices/', 'ตารางราคาอาหารและกำไร'],
      ['/th/guides/rare-timber/', 'เส้นทางหา Rare Timber'],
      ['/guides/map/', 'แผนที่ Heartopia Interactive Map (EN)'],
      ['/tools/daily-tasks/', 'เช็กลิสต์ภารกิจรายวัน (EN)']
    ],
    navLinks: [
      ['/guides/map/', 'แผนที่'],
      ['/th/codes/', 'โค้ด'],
      ['/th/guides/top-up/', 'เติมเงิน'],
      ['/th/guides/fishing-locations/', 'ตกปลา'],
      ['/database/', 'ฐานข้อมูล']
    ],
    menuBtn: 'เมนู',
    footerText: 'Heartopia.Life เป็นเว็บไซต์แฟนคลับที่ไม่เป็นทางการ และไม่ได้เป็นพันธมิตรกับ XD Entertainment'
  },
  es: {
    lang: 'es',
    og: 'es_ES',
    url: 'https://heartopia.life/es/codes/',
    outFile: path.join(root, 'es', 'codes', 'index.html'),
    title: 'Códigos de Heartopia activos: recompensas gratis y cómo canjearlos',
    desc: 'Lista actualizada de códigos de canje de Heartopia activos con recompensas verificadas, fechas límite en UTC, pasos para canjear y soluciones si un código falla.',
    h1: 'Códigos de Heartopia activos',
    kicker: 'Última comprobación',
    homeLabel: 'Inicio',
    crumbLabel: 'Códigos de Heartopia',
    intro: 'Copia los códigos activos de Heartopia para reclamar Moonlight Crystals, Wishing Stars, Gold y objetos útiles directamente en tu buzón del juego.',
    imgAlt: 'Pantalla de canje de códigos de regalo en Heartopia',
    activeTitle: 'Códigos activos para canjear ahora',
    activeSub: 'Usa el botón Copiar para evitar espacios extra. Cada código solo funciona una vez por cuenta y vence según la hora UTC indicada.',
    colCode: 'Código',
    colReward: 'Recompensa',
    colExpiry: 'Vencimiento',
    colAction: 'Acción',
    copyLabel: 'Copiar',
    copiedLabel: 'Copiado',
    newBadge: 'NUEVO',
    freeFallback: 'Recompensas gratis (revisa tu buzón en el juego)',
    noExpiry: 'Sin fecha límite publicada',
    howTitle: 'Cómo canjear códigos en Heartopia',
    steps: [
      'Abre Heartopia y toca el icono del reloj (Watch) en la esquina superior derecha o pulsa Tab en PC.',
      'Entra en Ajustes (Settings) y abre la pestaña General.',
      'Pulsa Redeem Code y pega el código exacto sin espacios al inicio ni al final.',
      'Confirma el canje y revisa el buzón (Mailbox) fuera de tu casa para recoger las recompensas.'
    ],
    troubleTitle: 'Qué hacer si un código no funciona',
    troubleRows: [
      ['Error Invalid Code', 'Revisa mayúsculas, minúsculas y elimina espacios al pegar.'],
      ['Mensaje Expired', 'El plazo en UTC ya terminó; consulta el historial de códigos vencidos abajo.'],
      ['Already Redeemed', 'Cada código de canje se aplica una sola vez por cuenta.'],
      ['No ves los objetos en la mochila', 'Las recompensas llegan primero al buzón (Mailbox) de tu parcela.']
    ],
    expiredTitle: 'Códigos vencidos recientes',
    expiredTag: 'Vencido',
    expiredArchiveLabel: 'Buscar todos los códigos vencidos',
    faqTitle: 'Preguntas frecuentes sobre los códigos de Heartopia',
    faqs: [
      ['¿Cuántos códigos activos hay en Heartopia hoy?', `Actualmente hay ${data.active.length} códigos activos verificados${featuredCode ? `, incluido ${featuredCode} y varios códigos de Moonlight Crystals` : ''}.`],
      ['¿Los códigos distinguen mayúsculas o tienen límite de tiempo?', 'Algunas plataformas validan el formato exacto y casi todos los códigos vencen en una fecha UTC específica. Usa el botón Copiar y canjéalos cuanto antes.'],
      ['¿Dónde aparecen las recompensas después de canjear un código?', 'Todas las recompensas de códigos se entregan en el buzón (Mailbox) situado frente a tu casa dentro del juego.']
    ],
    relatedTitle: 'Herramientas y guías útiles de Heartopia',
    relatedLinks: [
      ['/es/', 'Guía completa de Heartopia en español (ES)'],
      ['/es/download/', 'Descargar Heartopia gratis: PC, Android e iOS (ES)'],
      ['/guides/map/', 'Mapa interactivo y ubicaciones de Heartopia (EN)'],
      ['/database/recipes/', 'Lista completa de 227 recetas de cocina (EN)'],
      ['/guides/flower-crossbreeding/', 'Guía y calculadora de cruce de flores (EN)'],
      ['/tools/fish-tracker/', 'Rastreador de 130 peces (EN)']
    ],
    navLinks: [
      ['/es/', 'Guía'],
      ['/es/download/', 'Descargar'],
      ['/es/codes/', 'Códigos'],
      ['/guides/map/', 'Mapa'],
      ['/database/recipes/', 'Recetas']
    ],
    menuBtn: 'Menú',
    footerText: 'Heartopia.Life es un sitio de fans no oficial, sin afiliación con XD Entertainment.'
  }
};

function renderLocalePage(cfg) {
  const activeRows = data.active.map((item) => {
    const isNew = item.status === 'new';
    const rowCls = isNew ? 'bg-green-50/70' : 'bg-white';
    const badge = isNew
      ? `<span class="rounded bg-green-700 px-2 py-0.5 text-xs font-bold text-white">${esc(cfg.newBadge)}</span>`
      : '';
    const reward = item.reward && item.reward !== 'Free rewards' ? item.reward : cfg.freeFallback;
    const expires = item.expires && item.expires !== 'No posted expiry' ? item.expires : cfg.noExpiry;
    return `                        <tr class="${rowCls} border-t border-cozy-peach/40">
                            <td class="px-4 py-3.5"><div class="flex flex-wrap items-center gap-2"><code class="font-mono text-base font-bold text-cozy-bark">${esc(item.code)}</code>${badge}</div></td>
                            <td class="px-4 py-3.5 text-sm text-cozy-wood">${esc(reward)}</td>
                            <td class="px-4 py-3.5 text-sm text-cozy-wood whitespace-nowrap">${esc(expires)}</td>
                            <td class="px-4 py-3.5"><button type="button" class="copy-code-btn min-h-11 whitespace-nowrap rounded-lg border border-cozy-bark bg-white px-4 py-2 text-sm font-bold text-cozy-bark hover:bg-cozy-bark hover:text-white transition-colors" data-code="${esc(item.code)}">${esc(cfg.copyLabel)}</button></td>
                        </tr>`;
  }).join('\n');

  const expiredRows = data.expired.slice(-8).reverse().map((item) =>
    `                    <div class="flex items-center justify-between gap-3 rounded-lg border border-cozy-peach/40 bg-cozy-cream/60 px-3.5 py-2.5"><code class="font-mono text-sm font-bold text-cozy-bark">${esc(item.code)}</code><span class="text-xs font-medium text-cozy-wood">${esc(cfg.expiredTag)}</span></div>`
  ).join('\n');

  const faqSchema = cfg.faqs.map(([q, a]) => ({
    '@type': 'Question',
    name: q,
    acceptedAnswer: { '@type': 'Answer', text: a }
  }));

  const jsonLd = JSON.stringify({
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Article',
        headline: cfg.title,
        description: cfg.desc,
        inLanguage: cfg.lang,
        datePublished: '2026-12-21',
        dateModified: data.lastChecked,
        mainEntityOfPage: cfg.url,
        image: 'https://heartopia.life/img/home/redeem-code.webp',
        author: { '@type': 'Organization', name: 'Heartopia.Life' },
        publisher: { '@type': 'Organization', name: 'Heartopia.Life' }
      },
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: cfg.homeLabel, item: 'https://heartopia.life/' },
          { '@type': 'ListItem', position: 2, name: cfg.crumbLabel, item: cfg.url }
        ]
      },
      {
        '@type': 'FAQPage',
        mainEntity: faqSchema
      }
    ]
  }).replaceAll('<', '\\u003c');

  const langSwitcher = [
    ['en', '/codes/', 'EN'],
    ['th', '/th/codes/', 'ไทย'],
    ['es', '/es/codes/', 'ES'],
    ['ja', '/ja/codes/', '日本語'],
    ['zh-Hant', '/zh-tw/codes/', '繁中'],
    ['id', '/id/codes/', 'ID'],
    ['pt-BR', '/pt-br/codes/', 'PT']
  ].map(([code, href, label]) => (
    code === cfg.lang
      ? `<strong class="text-[#B84532]">${label}</strong>`
      : `<a href="${href}" class="hover:text-[#B84532]">${label}</a>`
  )).join(' ');

  return `<!DOCTYPE html>
<html lang="${cfg.lang}">
<head>
    <meta charset="UTF-8"><script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>${esc(cfg.title)}</title>
    <meta name="description" content="${esc(cfg.desc)}">
    <meta name="robots" content="index, follow">
    <link rel="canonical" href="${cfg.url}">
    ${hreflangHtml}
    <meta property="og:type" content="article">
    <meta property="og:locale" content="${cfg.og}">
    <meta property="og:title" content="${esc(cfg.title)}">
    <meta property="og:description" content="${esc(cfg.desc)}">
    <meta property="og:url" content="${cfg.url}">
    <meta property="og:site_name" content="Heartopia.Life">
    <meta property="og:image" content="https://heartopia.life/img/home/redeem-code.webp">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="${esc(cfg.title)}">
    <meta name="twitter:description" content="${esc(cfg.desc)}">
    <meta name="twitter:image" content="https://heartopia.life/img/home/redeem-code.webp">
    <link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script>
    <script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','G-FRJ91G3VRR');</script>
    <script data-cfasync="false">window.nitroAds=window.nitroAds||{createAd:function(){return new Promise(e=>{window.nitroAds.queue.push(["createAd",arguments,e])})},addUserToken:function(){window.nitroAds.queue.push(["addUserToken",arguments])},queue:[]};</script>
    <script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script>
    <script src="https://cdn.tailwindcss.com"></script>
    <script>tailwind.config={theme:{extend:{colors:{cozy:{cream:'#FFF8F0',peach:'#FFE5D9',coral:'#FF9B85',sage:'#A8C686',mint:'#B8E0D2',sky:'#95C8D8',wood:'#8B7355',bark:'#5D4E37'}},fontFamily:{display:['Georgia','serif'],body:['system-ui','-apple-system','sans-serif']}}}}</script>
    <style>html{scroll-behavior:smooth}.ad-slot{min-height:90px;display:flex;align-items:center;justify-content:center;margin:28px auto}</style>
    <script type="application/ld+json">${jsonLd}</script>
</head>
<body data-format="codes" class="bg-cozy-cream text-cozy-bark font-body">
    <header class="sticky top-0 z-50 border-b border-cozy-peach bg-white/95 backdrop-blur">
        <nav class="mx-auto max-w-6xl px-4 py-3">
            <div class="flex items-center justify-between gap-4">
                <a href="/" class="flex items-center gap-2"><img src="/favicon-96x96.png" alt="Heartopia.Life" width="28" height="28" class="h-7 w-7"><span class="font-display text-xl font-bold">Heartopia<span class="text-cozy-sage">.Life</span></span></a>
                <div class="hidden lg:flex items-center gap-5 text-sm font-medium">
                    ${cfg.navLinks.map(([href, label]) => `<a href="${href}" class="${href === `/${cfg.lang}/codes/` ? 'font-bold text-[#B84532]' : 'hover:text-[#B84532]'}">${esc(label)}</a>`).join('\n                    ')}
                    <span class="h-4 border-l border-cozy-peach"></span>
                    <span class="flex items-center gap-2.5 text-xs font-bold">${langSwitcher}</span>
                </div>
                <button type="button" class="lg:hidden min-h-11 rounded-lg border border-cozy-peach px-3.5 py-2 text-sm font-bold" aria-label="${esc(cfg.menuBtn)}" aria-controls="mobile-menu" aria-expanded="false" onclick="var m=document.getElementById('mobile-menu'),h=m.classList.toggle('hidden');this.setAttribute('aria-expanded',String(!h))">${esc(cfg.menuBtn)}</button>
            </div>
            <div id="mobile-menu" class="hidden lg:hidden mt-3 border-t border-cozy-peach pt-3 text-sm">
                <div class="grid grid-cols-2 gap-2">
                    ${cfg.navLinks.map(([href, label]) => `<a href="${href}" class="py-2 font-medium">${esc(label)}</a>`).join('\n                    ')}
                </div>
                <div class="mt-3 flex flex-wrap gap-3 border-t border-cozy-peach/60 pt-3 text-xs font-bold">${langSwitcher}</div>
            </div>
        </nav>
    </header>

    <main class="mx-auto max-w-6xl px-4 py-8">
        <nav class="mb-5 text-sm text-cozy-wood"><a href="${cfg.lang === 'es' ? '/es/' : '/'}" class="hover:text-cozy-coral">${esc(cfg.homeLabel)}</a> / <span>${esc(cfg.crumbLabel)}</span></nav>

        <section class="mb-8 rounded-2xl border border-cozy-peach/60 bg-white p-6 md:p-8">
            <div class="grid items-center gap-6 md:grid-cols-[1.2fr_.8fr]">
                <div>
                    <p class="text-sm font-bold text-cozy-sage">Heartopia.Life · ${esc(cfg.kicker)}: ${data.lastChecked} · ${data.active.length} Active</p>
                    <h1 class="font-display my-3 text-3xl md:text-5xl font-bold leading-tight">${esc(cfg.h1)}</h1>
                    <p class="text-base md:text-lg leading-7 text-cozy-wood">${esc(cfg.intro)}</p>
                </div>
                <figure class="overflow-hidden rounded-xl border border-cozy-peach/50 bg-cozy-cream">
                    <img src="/img/home/redeem-code.webp" width="720" height="405" alt="${esc(cfg.imgAlt)}" class="h-auto w-full object-contain" fetchpriority="high">
                </figure>
            </div>
        </section>

        <section id="active-codes" class="mb-8 rounded-2xl border border-cozy-peach/60 bg-white p-5 md:p-7">
            <h2 class="font-display text-2xl md:text-3xl font-bold">${esc(cfg.activeTitle)} (${data.active.length})</h2>
            <p class="mt-2 text-sm text-cozy-wood">${esc(cfg.activeSub)}</p>
            <div class="mt-5 overflow-x-auto rounded-xl border border-cozy-peach/50">
                <table class="w-full min-w-[640px] text-left">
                    <thead class="bg-cozy-bark text-sm text-white">
                        <tr>
                            <th class="px-4 py-3">${esc(cfg.colCode)}</th>
                            <th class="px-4 py-3">${esc(cfg.colReward)}</th>
                            <th class="px-4 py-3">${esc(cfg.colExpiry)}</th>
                            <th class="px-4 py-3">${esc(cfg.colAction)}</th>
                        </tr>
                    </thead>
                    <tbody>
${activeRows}
                    </tbody>
                </table>
            </div>
        </section>

        <div id="heartopia_in_content" class="ad-slot text-center"></div>

        <section class="mb-8 grid gap-6 md:grid-cols-2">
            <article class="rounded-2xl border border-cozy-peach/60 bg-white p-6">
                <h2 class="font-display text-2xl font-bold">${esc(cfg.howTitle)}</h2>
                <ol class="mt-4 list-decimal space-y-3 pl-5 text-base leading-7 text-cozy-wood">
                    ${cfg.steps.map((s) => `<li>${esc(s)}</li>`).join('\n                    ')}
                </ol>
            </article>
            <article class="rounded-2xl border border-cozy-peach/60 bg-white p-6">
                <h2 class="font-display text-2xl font-bold">${esc(cfg.troubleTitle)}</h2>
                <div class="mt-4 overflow-x-auto">
                    <table class="w-full text-left text-sm">
                        <tbody class="divide-y divide-cozy-peach/40">
                            ${cfg.troubleRows.map(([k, v]) => `<tr><th class="py-2.5 pr-3 align-top font-bold text-cozy-bark">${esc(k)}</th><td class="py-2.5 text-cozy-wood">${esc(v)}</td></tr>`).join('\n                            ')}
                        </tbody>
                    </table>
                </div>
            </article>
        </section>

        <section class="mb-8 rounded-2xl border border-cozy-peach/60 bg-white p-6">
            <h2 class="font-display text-2xl font-bold">${esc(cfg.expiredTitle)}</h2>
            <div class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
${expiredRows}
            </div>
            <p class="mt-4"><a href="/codes/expired/" class="inline-flex min-h-11 items-center font-bold text-cozy-coral underline">${esc(cfg.expiredArchiveLabel)} (${data.expired.length})</a></p>
        </section>

        <div id="heartopia_in_content_2" class="ad-slot text-center"></div>

        <section ${cfg.lang === 'es' ? 'id="faq" ' : ''}class="mb-8 rounded-2xl border border-cozy-peach/60 bg-white p-6">
            <h2 class="font-display text-2xl font-bold">${esc(cfg.faqTitle)}</h2>
            <div class="mt-4 space-y-3">
                ${cfg.faqs.map(([q, a], idx) => `<details class="rounded-xl border border-cozy-peach/50 bg-cozy-cream/60 p-4"${idx === 0 ? ' open' : ''}><summary class="cursor-pointer font-bold text-cozy-bark">${esc(q)}</summary><p class="mt-2.5 text-base leading-7 text-cozy-wood">${esc(a)}</p></details>`).join('\n                ')}
            </div>
        </section>

        <section class="rounded-2xl border border-cozy-peach/60 bg-white p-6">
            <h2 class="font-display text-xl font-bold">${esc(cfg.relatedTitle)}</h2>
            <div class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-sm font-bold">
                ${cfg.relatedLinks.map(([href, label]) => `<a href="${href}" class="flex min-h-11 items-center rounded-xl border border-cozy-peach/50 bg-cozy-cream/50 px-4 py-3 hover:border-cozy-coral">${esc(label)}</a>`).join('\n                ')}
            </div>
        </section>
    </main>

    <footer class="mt-12 bg-cozy-bark py-10 text-white">
        <div class="mx-auto max-w-6xl px-4 text-center">
            <a href="/" class="inline-flex items-center gap-2 mb-3"><img src="/favicon-96x96.png" alt="Heartopia.Life" width="28" height="28" class="h-7 w-7"><span class="font-display text-xl font-bold">Heartopia<span class="text-cozy-sage">.Life</span></span></a>
            <div class="mb-3 flex justify-center gap-6 text-sm text-white/75"><a href="/about/" class="hover:text-white">About</a><a href="/contact/" class="hover:text-white">Contact</a><a href="/privacy/" class="hover:text-white">Privacy</a></div>
            <p class="text-sm text-white/70">${esc(cfg.footerText)}</p>
        </div>
    </footer>

    <script>
        document.querySelectorAll('.copy-code-btn').forEach(function(btn){
            btn.addEventListener('click',function(){
                var code=btn.getAttribute('data-code')||'';
                var done=function(){btn.textContent=${JSON.stringify(cfg.copiedLabel)};setTimeout(function(){btn.textContent=${JSON.stringify(cfg.copyLabel)};},1500);};
                if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(code).then(done).catch(done);}else{done();}
            });
        });
    </script>
    <script>if(window.nitroAds){window.nitroAds.createAd('heartopia_anchor',{"format":"anchor-v2","anchor":"bottom","anchorClose":true,"mediaQuery":"(max-width: 1024px)"});window.nitroAds.createAd('heartopia_floating_video',{"format":"floating","floating":{"position":"left"},"mediaQuery":"(min-width: 1025px)"});window.nitroAds.createAd('heartopia_side_rail',{"format":"rail","rail":"right","railStickyTop":70,"mediaQuery":"(min-width: 1025px)"});['heartopia_in_content','heartopia_in_content_2'].forEach(function(id){window.nitroAds.createAd(id,{"format":"display","sizes":[[970,90],[728,90],[300,250],[320,100]],"collapseEmpty":true,"renderVisibleOnly":true})})}</script>
</body>
</html>
`;
}

for (const cfg of Object.values(LOCALES)) {
  await fs.mkdir(path.dirname(cfg.outFile), { recursive: true });
  await fs.writeFile(cfg.outFile, renderLocalePage(cfg), 'utf8');
}

// Ensure bidirectional hreflang="th" and hreflang="es" on existing codes pages
for (const rel of ['codes/index.html', 'ja/codes/index.html', 'zh-tw/codes/index.html', 'id/codes/index.html', 'pt-br/codes/index.html']) {
  const fp = path.join(root, rel);
  let html = await fs.readFile(fp, 'utf8');
  const additions = [];
  if (!html.includes('hreflang="th"')) additions.push('<link rel="alternate" hreflang="th" href="https://heartopia.life/th/codes/">');
  if (!html.includes('hreflang="es"')) additions.push('<link rel="alternate" hreflang="es" href="https://heartopia.life/es/codes/">');
  if (additions.length && html.includes('hreflang="x-default"')) {
    html = html.replace(/(<link rel="alternate" hreflang="x-default")/, `${additions.join('')}$1`);
    await fs.writeFile(fp, html, 'utf8');
  }
}

// Update sitemap.xml for /th/codes/ and /es/codes/ preserving original line endings
const smBuf = await fs.readFile(sitemapPath);
const nl = smBuf.includes('\r\n') ? '\r\n' : '\n';
let sm = smBuf.toString('utf8');
for (const url of ['https://heartopia.life/th/codes/', 'https://heartopia.life/es/codes/']) {
  const re = new RegExp(`(<loc>${url.replaceAll('/', '\\/')}<\\/loc>\\s*<lastmod>)[^<]+(<\\/lastmod>)`);
  if (re.test(sm)) {
    sm = sm.replace(re, `$1${data.lastChecked}$2`);
  } else {
    const entry = `    <url>${nl}        <loc>${url}</loc>${nl}        <lastmod>${data.lastChecked}</lastmod>${nl}        <changefreq>weekly</changefreq>${nl}        <priority>0.7</priority>${nl}    </url>${nl}</urlset>`;
    sm = sm.replace('</urlset>', entry);
  }
}
await fs.writeFile(sitemapPath, sm, 'utf8');
console.log(`Rendered Thai and Spanish codes pages (${data.active.length} active, ${data.expired.length} expired).`);
