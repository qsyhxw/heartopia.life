import fs from 'node:fs';
import path from 'node:path';
import { statusForDatedEvent } from './event-date-status.mjs';

const root = path.resolve(import.meta.dirname, '..');
const aliases = {
  'call-of-whales': 'call-of-whales',
  'my-little-pony': 'my-little-pony-collaboration',
  'winter-frost-season': 'winter-2026',
  'sanrio-characters': 'sanrio-characters-collaboration',
};

const profiles = {
  "wintertide-wishes": {
    "type": "Holiday festival",
    "period": "Dec 24, 6:00 AM – Jan 18, 2027, 5:59 AM (Server Time)",
    "summary": "Christmas and New Year celebration featuring Santa's Trail daily photo hunt, Xmas Warm Gift (200 Moonlight Crystals from the Xmas Gift Bag + Spirit's Xmas Bells exchange), Christmas Promise store items, Sparkling New Year's Eve fireworks and live showtimes, Town Moments Scrapbook, and Winter Stickers (+90 Moonlight Crystals).",
    "officialUrl": "https://store.steampowered.com/news/app/4025700/view/370021728263342243",
    "imageAlt": "Official Heartopia snowy winter landscape artwork for the Wintertide Wishes holiday festival"
  },
  "harvest-of-gratitude": {
    "hubOnly": true,
    "type": "Stage quest event",
    "period": "Dec 24, 6:00 AM – Jan 18, 2027, 5:59 AM (Server Time)",
    "summary": "Complete staged quests (any unlocked stage can be finished in any order) to earn up to 60 Time-Limited Exhibition Passes valid until January 25, 2027 at 5:59 AM (Server Time).",
    "internalHref": "/events/wintertide-wishes/#harvest-of-gratitude",
    "officialUrl": "https://store.steampowered.com/news/app/4025700/view/370021728263342243",
    "artwork": "wintertide-wishes",
    "imageAlt": "Heartopia winter artwork for the Harvest of Gratitude stage quest event"
  },
  "rosa-time": {
    "hubOnly": true,
    "type": "Gilded Acorn Exhibition",
    "period": "Jan 2, 6:00 AM – Jan 18, 2027, 5:59 AM (Server Time)",
    "summary": "Upcoming rose-themed Gilded Acorn Exhibition featuring Rosa Time (Romance), Rosa Time (Grace), and Rosa Time (Yard) furniture & building materials, plus variant exchanges and new Full Collection Rewards.",
    "internalHref": "/events/wintertide-wishes/#rosa-time",
    "officialUrl": "https://store.steampowered.com/news/app/4025700/view/370021728263342243",
    "artwork": "wintertide-wishes",
    "imageAlt": "Heartopia winter artwork for the upcoming Gilded Acorn Exhibition: Rosa Time"
  },
  "whimsy-business-wave": {
    "type": "Fashionwave",
    "period": "Start: Dec 19, 6:00 AM – Jan 30, 2027, 5:59 AM (Server Time) · Prep ended Dec 19",
    "summary": "Live Fashionwave season introducing permanent Whimsy Resort management (Old Sea Resort Area), Fashionwave Catalog & Azure Store rewards, Massimo's Holiday Treats recipes, Broccoli & Water Hyacinth crops, 3 Special Collector Events (Longhorn Cowfish, Venezuelan Poodle Moth, Sulphur-Crested Cockatoo), 16-day Roly-Poly Acorn Treasure Hunt, Penguin Visit, and Exclusive Concerts.",
    "officialUrl": "https://store.steampowered.com/news/app/4025700/view/370021728263340564",
    "imageAlt": "Official Heartopia Whimsy Business Wave Fashionwave key art featuring two characters welcoming guests at Whimsy Resort"
  },
  "winter-picking": {
    "hubOnly": true,
    "type": "Gilded Acorn Exhibition",
    "period": "December 3, 7:00 AM – January 14, 2027, 5:59 AM (Server Time)",
    "summary": "Use Exhibition Passes to draw the Winter Picking (Bell Bearer) and Winter Picking (Bell Guardian) outfit sets in 3 color variations each. No duplicates; all items in a single exhibition are guaranteed within 10 draws.",
    "internalHref": "/events/whimsy-business-wave/winter-picking/",
    "officialUrl": "https://store.steampowered.com/news/app/4025700/view/667257940512604217",
    "artwork": "winter-2026",
    "imageAlt": "Heartopia winter exhibition artwork for Winter Picking"
  },
  "lost-city": {
    "hubOnly": true,
    "type": "Moonlight Treasure Box",
    "period": "December 3, 7:00 AM – January 14, 2027, 5:59 AM (Server Time)",
    "summary": "Spend Moonlight Crystals to draw the Lost City (Off-Road) and Lost City (Trek) outfit sets in 3 color variations each. No duplicates per box; all items are guaranteed within 12 draws.",
    "internalHref": "/events/whimsy-business-wave/lost-city/",
    "officialUrl": "https://store.steampowered.com/news/app/4025700/view/667257940512604217",
    "imageAlt": "Official Heartopia event banner artwork for Moonlight Treasure Box: Lost City"
  },
  "heartfelt-reunion": {
    "hubOnly": true,
    "type": "Return event",
    "period": "14-day return event (Added December 2, 2026)",
    "summary": "For D.G. Members Lv.7+ who completed 'The Answer Lies Within' and have been away for 42+ consecutive days. Includes 5-day login rewards (Moonlight Crystals, Wishing Stars) and Back to Routine daily quests for Gold, Order Tickets, and Vibrant Bouquet.",
    "internalHref": "/events/whimsy-business-wave/#return-event",
    "officialUrl": "https://store.steampowered.com/news/app/4025700/view/667257940512604217",
    "imageAlt": "Official Heartopia town artwork for Heartfelt Reunion return event"
  },
  "my-little-pony-phase-2": {
    "hubOnly": true,
    "type": "Collaboration",
    "period": "November 21 – December 28, 5:59 AM (Exchange until Jan 4, 2027)",
    "summary": "The second My Little Pony collaboration is live with returning and phase-2 themed content. Confirm exact reward availability and exchange deadlines in the live event panel.",
    "officialUrl": "https://steamcommunity.com/app/4025700/allnews/",
    "imageAlt": "Official Heartopia x My Little Pony Phase 2 collaboration artwork"
  },
  "cream-waltz": {
    "hubOnly": true,
    "type": "Gilded Acorn Exhibition",
    "period": "October 31, 7:00 AM – January 2, 2027, 5:59 AM (Server Time)",
    "summary": "Use Exhibition Passes for draws. Check the exhibition collection and souvenir exchange before choosing a reward.",
    "officialUrl": "https://steamcommunity.com/app/4025700/allnews/",
    "imageAlt": "Official Gilded Acorn Exhibition Cream Waltz artwork"
  },

  'party-festival-september-2026': {
    type: 'Limited festival',
    period: 'September 19, 6:00 AM - October 9, 5:59 AM (Server Time)',
    summary: 'Runs September 19 through October 9. The new round adds Party Club maps and Party Blueprints created by other D.G. Members.',
    officialUrl: 'https://store.steampowered.com/news/app/4025700/view/706656188498968594',
    imageAlt: 'Official flash update artwork accompanying the Party Festival announcement',
    guideSections: [
      {
        eyebrow: 'What changed',
        title: 'What is available during Party Festival',
        items: [
          'A new Party Festival round opens at 6:00 AM server time on September 19.',
          'The Party Map will feature new maps released by the Party Club.',
          'Player-created Party Blueprints can also appear for D.G. Members to try.',
        ],
      },
      {
        eyebrow: 'Before joining',
        title: 'What the announcement does not specify',
        items: [
          'The official flash-update post does not list a separate level or story requirement for this Party Festival round.',
          'Check the live Party interface for available maps, participant limits, and any map-specific rules before joining.',
          'The event closes at 5:59 AM server time on October 9, so finish time-limited participation before that reset.',
        ],
      },
    ],
  },
  'burger-bliss': {
    type: 'Limited event',
    period: 'September 19, 6:00 AM - October 12, 5:59 AM (Server Time)',
    summary: 'Runs September 19 through October 12. Event tasks award the Burger Time emote, while the pop-up store exchanges event currency for recipes and outfits.',
    officialUrl: 'https://x.com/myheartopia/status/2098698174743605572',
    imageAlt: 'Official Burger Bliss event poster with the pop-up store and event dates',
    guideSections: [
      {
        eyebrow: 'Where to start',
        title: 'Find the Burger Bliss pop-up store',
        items: [
          'Go to the fountain near the Art Street entrance during the event window.',
          'Open the event task list and complete the designated tasks shown in game.',
          'Use the pop-up store to check the currently available exchange items before spending event currency.',
        ],
      },
      {
        eyebrow: 'Confirmed rewards',
        title: 'What you can earn',
        items: [
          'Completing the designated event tasks awards the limited-time Burger Time emote.',
          'The pop-up store offers exclusive outfits, recipes, and additional event items.',
          'The official announcement does not publish the full task thresholds or complete exchange costs, so confirm those values in game.',
        ],
      },
    ],
  },
  'september-23-update-preview': {
    type: 'Official update preview',
    summary: 'Announced for the September 23 update: a Legend of Madame White Snake collaboration, Starlight Express Cat Witch and Owl Messenger, Mid-Autumn activities, and building-tool changes. Full mechanics are not published yet.',
    officialUrl: 'https://x.com/myheartopia/status/2101597244990382260',
    imageAlt: 'Official Heartopia News Flash artwork for the September 23 update preview',
    imagePosition: 'center top',
    guideSections: [
      {
        eyebrow: 'Confirmed preview',
        title: 'What the September 23 preview names',
        items: [
          'A Legend of Madame White Snake collaboration is announced as part of the update.',
          'Starlight Express Cat Witch and Owl Messenger content is shown in the preview.',
          'Mid-Autumn activities and building-tool changes are also announced.',
        ],
      },
      {
        eyebrow: 'Still unconfirmed',
        title: 'Details to check after the update goes live',
        items: [
          'The preview does not give complete task steps, unlock requirements, reward quantities, or exchange costs.',
          'Use the live event panel after the update to confirm server times and claim deadlines.',
          'This page will remain a preview until the monitor receives publishable official details.',
        ],
      },
    ],
  },
  'night-of-divination': {
    type: 'Seasonal festival',
    period: 'October 10, 6:00 AM – November 21, 5:59 AM (Server Time)',
    summary: 'Autumn night festival introducing the permanent Pumpkin Carving hobby, Night of Divination Catalog and Azure Festival Store, Hollow Trees in Forest Island, Inspiration Card Tables, Trick or Treat Troop, and limited Spider Lily, Cape Gooseberry, fish, insects, and nocturnal birds.',
    officialUrl: 'https://store.steampowered.com/news/app/4025700/view/1846018067932623',
    imageAlt: 'Night of Divination autumn festival artwork featuring spooky forest lighting and event outfits',
    guideSections: [
      {
        eyebrow: 'Permanent unlock & entry',
        title: 'Key features & permanent Pumpkin Carving hobby',
        items: [
          'Entry required D.G. Member Level 7 and completion of Main Story "The Answer Lies Within".',
          'Pumpkin Carving launched October 10 and remains permanently available after the festival ends: unlock with Azure, plant Pumpkin Seeds from Blanc in the Grow Box for Grimkin Pumpkins, and carve at a Carving Bench.',
          'Three Inspiration Card Tables debuted across the Festival Pack (Relief), Festival Store (Nature), and Self-Service Lab research.',
          'Unused Festival Tokens automatically converted to Gold at a 1:1 ratio via mailbox after November 21.',
        ],
      },
      {
        eyebrow: 'Limited collections & mini-events',
        title: 'Seasonal wildlife, crops, and co-op activities',
        items: [
          'Limited crops & flowers: Spider Lily and Cape Gooseberry at Blanc, plus festival recipes and ingredients at Massimo and Honey Mushrooms in Fishing Village Square.',
          'Limited wildlife: Cuttlefish, Sea Angel, Dung Beetle, Bats, Ravens, and Owls; Hollow Trees on Forest Island spawned nocturnal bats at night and owls during the day starting October 17.',
          'Co-op events: Trick or Treat Troop (7-day friend check-in for the 2-person action), Town Special Report (hidden Bubble emote clues), and Collector\'s Challenge (Oct 24 – Nov 21).',
        ],
      },
    ],
  },
  'echo-of-ancients': {
    type: 'Content',
    imageAlt: 'Official Echo of Ancients festival artwork',
  },
  'qixi-fair': {
    type: 'Content',
    imageAlt: 'Qixi Fair event characters in festival outfits',
  },
  'dave-the-diver': {
    type: 'Collaboration',
    imageAlt: 'Official Heartopia x Dave the Diver collaboration artwork',
  },
  'sanrio-characters-collaboration': {
    type: 'Collaboration',
    summary: 'A limited character collaboration centered on themed recipes, furniture, accessories, pet outfits, and event rewards.',
    categories: ['SANRIO CHARACTERS'],
  },
  'call-of-whales': {
    type: 'Fashionwave',
    summary: 'An ocean-focused season with Whalefall Canyon, whale encounters, Ocean Cleanup, underwater housing, event cooking, and new collections.',
  },
  'midsummer-rhyme': {
    type: 'Seasonal festival',
    summary: 'A summer festival built around the Dryland Dragonboat Challenge, event currency, themed recipes, outfits, and furniture rewards.',
  },
  'rainbow-verse': {
    type: 'Seasonal event',
    summary: 'A color-themed limited event with event recipes, collection goals, and time-limited rewards.',
  },
  'modular-streets': {
    type: 'Fashionwave',
    summary: 'A brick-city season with themed fish, insects, birds, recipes, furniture, and limited collection activities.',
  },
  maltese: {
    type: 'Wildlife event',
    summary: 'A limited animal event featuring the Maltese visitor, interaction progress, themed recipes, and related rewards.',
  },
  'pleasant-goat-and-big-big-wolf': {
    type: 'Collaboration',
    summary: 'A crossover event with themed activities, cosmetics, furniture, and collaboration rewards.',
  },
  'dreamlight-cinematics': {
    type: 'Fashionwave',
    summary: 'A cinema-themed season with actor-styled fish, insects, birds, recipes, and limited collection rewards.',
  },
  'my-little-pony-collaboration': {
    type: 'Collaboration',
    summary: 'A limited collaboration with themed quests, collection rewards, outfits, furniture, and event activities.',
    categories: ['My Little Pony'],
  },
  'winter-2026': {
    type: 'Fashionwave',
    summary: 'A winter season with Frostspore wildlife, seasonal collections, recipes, and limited rewards.',
    categories: ['Winter Frost Season'],
  },
  'frostspore-butterflies': {
    type: 'Event collection',
    summary: 'A focused archive for the Frostspore butterfly collection introduced during Winter Frost Season.',
    artwork: 'winter-2026',
    categories: ['Winter Frost Season'],
  },
};

const relationSources = [
  { key: 'fish', label: 'Fish', file: 'data/heartopia-fish.json', fields: ['fish', 'items'], href: '/database/fish/' },
  { key: 'insects', label: 'Insects', file: 'data/heartopia-insects.json', fields: ['insects', 'items'], href: '/database/insects/' },
  { key: 'birds', label: 'Birds', file: 'data/heartopia-birds.json', fields: ['birds', 'items'], href: '/database/birds/' },
  { key: 'recipes', label: 'Recipes', file: 'data/heartopia-recipes.json', fields: ['recipes', 'items'], href: '/database/recipes/' },
  { key: 'wildlife', label: 'Wildlife', file: 'data/heartopia-wildlife.json', fields: ['wildlife', 'items'], href: '/database/wildlife/' },
];

const clean = (value) => String(value || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const esc = (value) => String(value || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const route = (event) => event.local || aliases[event.slug] || event.slug;
const eventFile = (event) => path.join(root, 'events', route(event), 'index.html');
const profileFor = (event) => profiles[route(event)] || {};
const label = (status) => status === 'active' ? 'Active now' : status === 'upcoming' ? 'Upcoming' : 'Past event';
const classes = (status) => status === 'active' ? 'bg-emerald-100 text-emerald-800' : status === 'upcoming' ? 'bg-sky-100 text-sky-800' : 'bg-stone-100 text-stone-700';
const period = (event) => profileFor(event).period || (event.startDate && event.endDate
  ? `${event.startDate} - ${event.endDate}`
  : event.startDate || event.endDate || event.date || 'Check the in-game event panel');

const recordsBySource = relationSources.map((source) => {
  const data = JSON.parse(fs.readFileSync(path.join(root, source.file), 'utf8'));
  const records = source.fields.map((field) => data[field]).find(Array.isArray) || [];
  return { ...source, records };
});
const imageManifestFile = path.join(root, 'data', 'heartopia-event-images.json');
const imageManifest = fs.existsSync(imageManifestFile)
  ? JSON.parse(fs.readFileSync(imageManifestFile, 'utf8'))
  : { images: {} };

function relationsFor(event) {
  const profile = profileFor(event);
  const categories = new Set([event.name, ...(profile.categories || [])].map((item) => clean(item).toLowerCase()));
  return recordsBySource.map((source) => ({
    ...source,
    count: source.records.filter((item) => categories.has(clean(item.category).toLowerCase())).length,
  })).filter((source) => source.count > 0);
}

function artworkFor(event) {
  const profile = profileFor(event);
  const names = [route(event), event.slug, profile.artwork].filter(Boolean);
  for (const name of names) {
    const mapped = imageManifest.images?.[name]?.path;
    if (mapped && fs.existsSync(path.join(root, mapped.replace(/^\//, '')))) return mapped;
  }
  for (const name of names) {
    for (const extension of ['webp', 'jpg', 'jpeg', 'png']) {
      const relative = `img/events/${name}.${extension}`;
      if (fs.existsSync(path.join(root, relative))) return `/${relative}`;
    }
  }
  return '';
}

function summaryFor(event) {
  const profile = profileFor(event);
  if (profile.summary) return profile.summary;
  const relations = relationsFor(event);
  if (relations.length) {
    const contents = relations.map((item) => `${item.count} ${item.label.toLowerCase()}`).join(', ');
    return `A limited Heartopia event connected to ${contents} in the current database.`;
  }
  return 'A limited Heartopia event with a recorded schedule, status, and links to related guides and database entries.';
}

function typeFor(event) {
  return clean(event.type) || profileFor(event).type || 'Limited-time event';
}

function head(title, description, url, schema, body) {
  return `<!doctype html><html lang="en"><head><meta charset="UTF-8"><script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(title)}</title><meta name="description" content="${esc(description)}"><link rel="canonical" href="${url}"><meta name="robots" content="index,follow"><link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96"><link rel="icon" type="image/svg+xml" href="/favicon.svg"><link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest"><script src="https://cdn.tailwindcss.com"></script><script>tailwind.config={theme:{extend:{colors:{cozy:{cream:'#FFF8F0',peach:'#FFE5D9',coral:'#FF9B85',rose:'#D4A5A5',sage:'#A8C686',mint:'#B8E0D2',sky:'#95C8D8',wood:'#8B7355',bark:'#5D4E37'}},fontFamily:{display:['Georgia','serif'],body:['system-ui','-apple-system','sans-serif']}}}}</script><script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','G-FRJ91G3VRR');</script><script data-cfasync="false">window.nitroAds=window.nitroAds||{createAd:function(){return new Promise(e=>{window.nitroAds.queue.push(["createAd",arguments,e])})},addUserToken:function(){window.nitroAds.queue.push(["addUserToken",arguments])},queue:[]};</script><script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script><script type="application/ld+json">${JSON.stringify(schema)}</script><style>html{scroll-behavior:smooth}.card{background:#fff;border:1px solid #e7d5c8;border-radius:.5rem}.event-card{box-shadow:0 5px 16px rgb(93 78 55 / .08);transition:transform .2s ease,box-shadow .2s ease,border-color .2s ease}.event-card:hover{transform:translateY(-3px);border-color:#FF9B85;box-shadow:0 14px 28px rgb(93 78 55 / .14)}.event-card:focus-visible{outline:3px solid #95C8D8;outline-offset:3px}.link{color:#8B7355;font-weight:700}.link:hover{color:#FF9B85}</style></head><body class="bg-cozy-cream text-cozy-bark font-body">${body}<script>(function(){function a(){if(window.__heartopiaEventAds||!window.nitroAds)return;window.__heartopiaEventAds=true;window.nitroAds.createAd('heartopia_anchor',{format:'anchor-v2',anchor:'bottom',anchorBgColor:'rgb(0 0 0 / 80%)',anchorClose:true,mediaQuery:'(max-width: 1024px)'});window.nitroAds.createAd('heartopia_side_rail',{format:'rail',rail:'right',railStickyTop:70,mediaQuery:'(min-width: 1025px)'});window.nitroAds.createAd('heartopia_floating_video',{format:'floating',floating:{position:'left'},mediaQuery:'(min-width: 1025px)'});for(const id of ['heartopia_in_content','heartopia_in_content_2'])window.nitroAds.createAd(id,{format:'display',sizes:[[300,250],[336,280],[728,90]],collapseEmpty:true})}if(window.nitroAds&&window.nitroAds.loaded)a();else document.addEventListener('nitroAds.loaded',a,{once:true})})();</script></body></html>`;
}

const nav = () => `<header class="sticky top-0 z-50 border-b border-cozy-peach/50 bg-white/90 backdrop-blur-md"><nav class="mx-auto max-w-6xl px-4 py-3"><div class="flex items-center justify-between gap-4"><a href="/" class="flex shrink-0 items-center gap-2 group"><img src="/favicon-96x96.png" alt="Heartopia.Life" class="h-7 w-7"><span class="font-display text-xl font-bold text-cozy-bark">Heartopia<span class="text-cozy-sage">.Life</span></span></a><ul class="hidden items-center gap-5 text-sm font-medium md:flex"><li><a href="/guides/map/" class="transition-colors hover:text-cozy-coral">Map</a></li><li><a href="/codes/" class="transition-colors hover:text-cozy-coral">Codes</a></li><li><a href="/guides/" class="transition-colors hover:text-cozy-coral">Guides</a></li><li><a href="/hobbies/" class="transition-colors hover:text-cozy-coral">Hobbies</a></li><li><a href="/events/" class="font-bold text-cozy-coral">Events</a></li><li><a href="/database/" class="transition-colors hover:text-cozy-coral">Database</a></li><li><a href="/npcs/" class="transition-colors hover:text-cozy-coral">NPCs</a></li><li class="relative group"><a href="/tools/" class="transition-colors hover:text-cozy-coral">More</a><div class="invisible absolute right-0 top-full z-50 mt-2 w-52 translate-y-1 rounded-lg border border-cozy-peach bg-white p-2 opacity-0 shadow-lg transition-all group-hover:visible group-hover:translate-y-0 group-hover:opacity-100 group-focus-within:visible group-focus-within:translate-y-0 group-focus-within:opacity-100"><a href="/tools/" class="block rounded-lg px-3 py-2 hover:bg-cozy-cream">Tools</a><a href="/guides/top-up/" class="block rounded-lg px-3 py-2 hover:bg-amber-50">Top-Up Options</a></div></li></ul><a href="/tools/daily-tasks/" class="rounded-lg bg-cozy-peach px-3 py-2 text-xs font-bold text-cozy-bark transition-colors hover:bg-cozy-coral md:hidden">Tasks</a></div></nav></header>`;
const footer = () => `<footer class="mt-12 bg-cozy-bark py-8 text-white"><div class="mx-auto grid max-w-6xl gap-8 px-4 text-sm md:grid-cols-3"><div><a href="/" class="inline-flex items-center gap-2"><img src="/favicon-96x96.png" alt="Heartopia.Life" class="h-7 w-7"><span class="font-display text-lg font-bold">Heartopia<span class="text-cozy-sage">.Life</span></span></a><p class="mt-3 leading-6 text-white/65">Unofficial fan guide. Event availability can differ by server, so confirm the live in-game event panel.</p></div><div><h2 class="font-display text-base font-bold">Explore</h2><div class="mt-3 grid gap-2 text-white/70"><a class="hover:text-cozy-sage" href="/events/">Events</a><a class="hover:text-cozy-sage" href="/guides/">Guides</a><a class="hover:text-cozy-sage" href="/database/">Database</a></div></div><div><h2 class="font-display text-base font-bold">Tools</h2><div class="mt-3 grid gap-2 text-white/70"><a class="hover:text-cozy-sage" href="/tools/daily-tasks/">Daily Tasks</a><a class="hover:text-cozy-sage" href="/tools/my-progress/">My Progress</a><a class="hover:text-cozy-sage" href="/guides/map/">Map &amp; Locations</a></div></div></div><div class="mx-auto mt-7 flex max-w-6xl flex-wrap justify-between gap-3 border-t border-white/10 px-4 pt-5 text-xs text-white/45"><p>&copy; 2026 Heartopia.Life</p><nav aria-label="Site information" class="flex flex-wrap gap-x-3 gap-y-2"><a class="hover:text-white" href="/about/">About</a><span aria-hidden="true">&middot;</span><a class="hover:text-white" href="/privacy/">Privacy</a><span aria-hidden="true">&middot;</span><a class="hover:text-white" href="/contact/">Contact</a></nav></div></footer>`;

function card(event, compact = false) {
  const profile = profileFor(event);
  const image = artworkFor(event);
  const summary = summaryFor(event);
  const type = typeFor(event);
  const media = image
    ? `<div class="aspect-[16/9] overflow-hidden bg-[#edf4f4]"><img src="${image}" alt="${esc(profile.imageAlt || `${event.name} event artwork`)}" class="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.025]" style="object-position:${esc(profile.imagePosition || 'center')}" loading="lazy"></div>`
    : `<div class="flex aspect-[16/9] items-end bg-[#edf4f4] p-5"><span class="text-xs font-black uppercase text-[#735f4d]">Artwork not available</span></div>`;
  const leadingMedia = profile.hubOnly && !image ? '' : media;
  const content = `${leadingMedia}<div class="flex flex-1 flex-col ${compact ? 'p-4' : 'p-5'}"><div class="flex flex-wrap items-center gap-2"><span class="inline-flex rounded-full px-2.5 py-1 text-xs font-bold ${classes(event.status)}">${label(event.status)}</span><span class="text-xs font-bold uppercase text-[#8b7355]">${esc(type)}</span></div><h3 class="mt-3 ${compact ? 'text-lg' : 'text-xl'} font-bold leading-snug">${esc(event.name)}</h3><p class="mt-2 text-sm font-semibold text-[#735f4d]">${esc(period(event))}</p><p class="mt-3 flex-1 text-sm leading-6 text-[#735f4d]">${esc(summary)}</p>`;
  if (profile.hubOnly) {
    if (profile.internalHref) {
      return `<article class="card flex h-full flex-col overflow-hidden">${content}<a class="mt-5 inline-flex w-fit items-center gap-2 rounded-lg bg-cozy-bark px-3.5 py-2 text-sm font-bold text-white transition-colors hover:bg-cozy-coral" href="${esc(profile.internalHref)}">Read guide <span aria-hidden="true">&rarr;</span></a></div></article>`;
    }
    const source = profile.officialUrl ? `<a class="mt-5 inline-flex w-fit items-center gap-1 font-bold text-cozy-bark underline hover:text-cozy-coral" href="${esc(profile.officialUrl)}" target="_blank" rel="noopener noreferrer nofollow">Official announcement <span aria-hidden="true">↗</span><span class="sr-only"> (external link)</span></a>` : '';
    return `<article class="card flex h-full flex-col overflow-hidden">${content}${source}</div></article>`;
  }
  return `<a class="card event-card group flex h-full flex-col overflow-hidden" href="/events/${route(event)}/" aria-label="View ${esc(event.name)} event guide">${content}<span class="mt-5 inline-flex w-fit items-center gap-2 rounded-lg bg-cozy-bark px-3.5 py-2 text-sm font-bold text-white transition-colors group-hover:bg-cozy-coral">View guide <span aria-hidden="true">&rarr;</span></span></div></a>`;
}

export function decemberMailbox(now = Date.now()) {
  if (now >= Date.parse('2026-12-30T17:00:00Z') && now < Date.parse('2027-01-02T22:00:00Z')) {
    return `<section id="december-mail" class="mx-auto max-w-6xl px-5 py-8"><h2 class="text-2xl font-bold">December 30 flash update gift &amp; fixes</h2><p class="mt-3">All D.G. Members can claim the December 30 flash update gift from the in-game mailbox. No quest or redemption code is required.</p><ul class="mt-4 space-y-3"><li><strong>Before January 2, 2027 at 17:00 UTC−5</strong> (22:00 UTC) — claim <strong>8,000 Gold and 5 Wishing Stars</strong>. Affected players who could not place the <strong>Rolling Snowball</strong> at Home will also receive its <strong>parking spot lock</strong> gradually via in-game mail.</li><li><strong>Key gameplay changes:</strong> Azure added two Whimsy Resort Daily Requests (<em>Add a Facility</em> and <em>Repair a Facility</em> for Resort Star 2 or below), the build queue now supports direct completion and cancellation, and fixes resolved <em>Serve Visitor Annie</em>, Public Area 7 guest entry, PC Mode A build camera rotation, and TV playback.</li></ul><p class="mt-3">Read the full <a class="underline" href="/guides/updates/#patch-history">December 30 flash update patch notes</a> or check the updated <a class="underline" href="/events/whimsy-business-wave/#whimsy-resort">Whimsy Resort guide</a>.</p></section>`;
  }
  if (now >= Date.parse('2026-12-23T18:00:00Z') && now < Date.parse('2026-12-26T22:00:00Z')) {
    return `<section id="december-mail" class="mx-auto max-w-6xl px-5 py-8"><h2 class="text-2xl font-bold">December 23 maintenance compensation</h2><p class="mt-3">All D.G. Members can claim the December 23 maintenance gift from the in-game mailbox. No quest or redemption code is required.</p><ul class="mt-4 space-y-3"><li><strong>Before December 26, 2026 at 17:00 UTC−5</strong> (22:00 UTC) — claim <strong>8,000 Gold, 10 Wishing Stars, and 4 Rainbow Bouquets</strong> (including compensation for the Whimsy Resort Rainbow Day refresh fix).</li></ul><p class="mt-3">Explore the full <a class="underline" href="/events/wintertide-wishes/">Wintertide Wishes &amp; December 23 update guide</a> for holiday rewards, 60 free passes, and new features.</p></section>`;
  }
  if (now >= Date.parse('2026-12-16T09:30:00Z') && now < Date.parse('2026-12-19T22:00:00Z')) {
    return `<section id="december-mail" class="mx-auto max-w-6xl px-5 py-8"><h2 class="text-2xl font-bold">December 16 flash update rewards</h2><p class="mt-3">All D.G. Members can collect the December 16 flash update gift from the in-game mailbox. No event quest or redemption code is required.</p><ul class="mt-4 space-y-3"><li><strong>Before December 19, 2026 at 17:00</strong> (22:00 UTC) — the December 16 flash update grants 8,000 Gold and 5 Wishing Stars. The update window ran 12:00–14:00 UTC−5 and fixed an issue where the quest guide stayed visible after stopping quest tracking.</li></ul><p class="mt-3">Times use UTC−5. <a class="underline" href="/guides/updates/#december">Check the flash update schedule and mailbox details</a>.</p></section>`;
  }
  if (now >= Date.parse('2026-12-13T22:00:00Z')) return '';
  const flash = now < Date.parse('2026-12-12T22:00:00Z') ? `<li><strong>Before December 12, 2026 at 17:00</strong> (22:00 UTC) — the December 9 flash update includes 8,000 Gold, 5 Wishing Stars, 5 Camouflage Bushes and 5 Auto Bird Whistles. The extra items cover the unexpected teleport after using a bush.</li>` : '';
  return `<section id="december-mail" class="mx-auto max-w-6xl px-5 py-8"><h2 class="text-2xl font-bold">December maintenance rewards</h2><p class="mt-3">All D.G. Members can collect the December 10 compensation from the in-game mailbox. No event quest or redemption code is required. The December 9 gift came in a separate message.</p><ul class="mt-4 space-y-3">${flash}<li><strong>Before December 13, 2026 at 17:00</strong> (22:00 UTC) — the December 10 maintenance grants 8,000 Gold and 10 Wishing Stars. The scheduled downtime was 11:00–12:00 UTC−5. The patch addressed server stability and fixed a bug that prevented avatar deletion.</li></ul><p class="mt-3">Times use UTC−5. <a class="underline" href="/guides/updates/#december">Check the maintenance schedule and both mail deadlines</a>.</p></section>`;
}

function rootPage(events, updatedAt) {
  const group = (status) => events.filter((event) => event.status === status);
  const list = (status, empty, compact = false) => group(status).length
    ? group(status).map((event) => card(event, compact)).join('')
    : `<p class="rounded-lg border border-dashed border-[#d9c8bb] bg-white/60 p-5 text-sm text-[#735f4d]">${empty}</p>`;
  updatedAt = updatedAt < '2026-12-20' ? '2026-12-20' : updatedAt;
  const decemberMail = decemberMailbox();
  const body = `${nav()}<main><section class="border-b border-[#eaded2] bg-[#fff4f3]"><div class="mx-auto max-w-6xl px-5 py-14"><p class="text-xs font-black uppercase text-[#bd506b]">Heartopia event calendar</p><h1 class="mt-3 text-4xl font-bold md:text-5xl">Heartopia Events</h1><p class="mt-4 max-w-3xl text-lg leading-8 text-[#735f4d]">Track active events, preview announced updates, and open archived event guides with their related collections and database entries.</p><div class="mt-6 flex flex-wrap gap-3 text-sm font-bold"><a href="#active-events" class="rounded-lg bg-cozy-bark px-4 py-2 text-white">Active now</a><a href="#past-events" class="rounded-lg border border-[#d9c8bb] bg-white px-4 py-2">Past events</a><span class="self-center text-[#735f4d]">Updated ${esc(updatedAt)}</span></div></div></section>${decemberMail}<section id="active-events" class="mx-auto max-w-6xl px-5 py-12"><p class="text-xs font-black uppercase text-emerald-700">Active now</p><h2 class="mt-2 text-3xl font-bold">Current events</h2><p class="mt-3 max-w-3xl text-[#735f4d]">Check the confirmed schedule and task summary here. Open the linked guide when a full walkthrough is available; otherwise use the clearly marked official announcement.</p><div class="mt-6 grid items-stretch gap-6 md:grid-cols-2">${list('active', 'No active event is listed right now.')}</div><div id="heartopia_in_content" class="my-8"></div></section><section class="border-y border-[#e0eaf2] bg-[#f5f9ff]"><div class="mx-auto max-w-6xl px-5 py-12"><p class="text-xs font-black uppercase text-sky-700">Upcoming</p><h2 class="mt-2 text-3xl font-bold">Next on the calendar</h2><div class="mt-6 grid gap-6 md:grid-cols-2">${list('upcoming', 'No upcoming event is currently listed.')}</div></div></section><section class="mx-auto max-w-6xl px-5 py-12"><p class="text-xs font-black uppercase text-amber-700">Recurring activities</p><h2 class="mt-2 text-3xl font-bold">Permanent event-style activities</h2><div class="mt-5 grid gap-4 md:grid-cols-3"><a class="card event-card p-5 font-bold" href="/events/sea-fishing/">Sea Fishing <span aria-hidden="true">&rarr;</span></a><a class="card event-card p-5 font-bold" href="/events/bait-insects/">Bait the Insects <span aria-hidden="true">&rarr;</span></a><a class="card event-card p-5 font-bold" href="/events/nest-of-hundreds/">Nest of Hundreds <span aria-hidden="true">&rarr;</span></a></div></section><section id="past-events" class="border-t border-[#eaded2] bg-[#fff6ef]"><div class="mx-auto max-w-6xl px-5 py-12"><p class="text-xs font-black uppercase text-stone-600">Archive</p><h2 class="mt-2 text-3xl font-bold">Past event guides</h2><p class="mt-3 max-w-3xl text-[#735f4d]">Use these archives to identify limited collections, recipes, wildlife, and rewards that may return in a future rerun.</p><div class="mt-6 grid items-stretch gap-5 md:grid-cols-2 lg:grid-cols-3">${list('archive', 'No archived events recorded yet.', true)}</div><div id="heartopia_in_content_2" class="my-8"></div></div></section></main>${footer()}`;
  return head('Heartopia Events: Active, Upcoming & Past Event Guides', 'Browse current and past Heartopia events with schedules, artwork, guide links, and related database collections.', 'https://heartopia.life/events/', { '@context': 'https://schema.org', '@type': 'CollectionPage', name: 'Heartopia Events', dateModified: updatedAt }, body);
}

function relationCards(event) {
  const relations = relationsFor(event);
  if (!relations.length) return `<p class="mt-4 text-[#735f4d]">No event-tagged database entries are currently recorded for this event.</p>`;
  return `<div class="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">${relations.map((item) => `<a class="card event-card p-5" href="${item.href}?search=${encodeURIComponent(event.name)}"><span class="text-xs font-black uppercase text-[#bd506b]">Related database</span><h3 class="mt-2 text-xl font-bold">${item.count} ${esc(item.label)}</h3><p class="mt-2 text-sm text-[#735f4d]">Open the filtered ${item.label.toLowerCase()} list.</p><span class="mt-4 inline-block text-sm font-bold">Browse entries &rarr;</span></a>`).join('')}</div>`;
}

function detailPage(event) {
  const image = artworkFor(event);
  const summary = summaryFor(event);
  const type = typeFor(event);
  const archived = event.status === 'archive';
  const heroMedia = image
    ? `<img src="${image}" alt="${esc(profileFor(event).imageAlt || `${event.name} event artwork`)}" class="absolute inset-0 h-full w-full object-cover" style="object-position:${esc(profileFor(event).imagePosition || 'center')}">`
    : '<div class="absolute inset-0 bg-[#8ab9c2]"></div>';
  const statusPanel = archived
    ? `<section class="border-y border-[#eaded2] bg-[#fff4ed]"><div class="mx-auto max-w-6xl px-5 py-8"><p class="text-sm font-bold text-[#8a4b35]">This event has ended.</p><p class="mt-2 max-w-3xl leading-7 text-[#735f4d]">The archive remains useful for identifying limited entries and preparing for a possible rerun. Availability can differ by server.</p></div></section>`
    : `<section class="border-y border-[#d9e8df] bg-[#eff9f3]"><div class="mx-auto max-w-6xl px-5 py-8"><p class="text-sm font-bold text-emerald-800">Check before you play</p><p class="mt-2 max-w-3xl leading-7 text-[#466554]">Confirm the live server-time window, unlock requirements, task list, and claim deadlines in the in-game event panel.</p></div></section>`;
  const action = archived
    ? `<h2 class="text-2xl font-bold">Using this archive</h2><ul class="mt-4 space-y-3 leading-7 text-[#735f4d]"><li>Check which collections and recipes were tied to the event.</li><li>Use the linked database filters to identify missing entries.</li><li>Confirm rerun availability in the current in-game event panel.</li></ul>`
    : `<h2 class="text-2xl font-bold">Start here</h2><ol class="mt-4 space-y-3 leading-7 text-[#735f4d]"><li>1. Confirm the event window in server time.</li><li>2. Check story, hobby, or level requirements.</li><li>3. Prioritize limited tasks and claim rewards before reset.</li></ol>`;
  const officialUrl = event.officialUrl || profileFor(event).officialUrl || '';
  const officialLink = officialUrl ? `<a class="link" href="${esc(officialUrl)}" target="_blank" rel="noopener noreferrer nofollow">Official announcement <span aria-hidden="true">&nearr;</span><span class="sr-only"> (external link)</span></a>` : '';
  const guideSections = (profileFor(event).guideSections || []).map((section) => `<section class="card p-6"><p class="text-xs font-black uppercase text-[#bd506b]">${esc(section.eyebrow)}</p><h2 class="mt-2 text-2xl font-bold">${esc(section.title)}</h2><ul class="mt-4 space-y-3 leading-7 text-[#735f4d]">${section.items.map((item) => `<li class="flex gap-3"><span aria-hidden="true" class="font-bold text-cozy-coral">&bull;</span><span>${esc(item)}</span></li>`).join('')}</ul></section>`).join('');
  const detailedGuide = guideSections ? `<div class="mt-10 grid gap-6 md:grid-cols-2">${guideSections}</div>` : '';
  const body = `${nav()}<main data-event-sync="managed"><section class="relative min-h-[430px] overflow-hidden bg-cozy-bark">${heroMedia}<div class="absolute inset-0 bg-black/55"></div><div class="relative mx-auto flex min-h-[430px] max-w-6xl flex-col justify-end px-5 py-12 text-white"><div class="flex flex-wrap items-center gap-2"><span class="rounded-full bg-white/90 px-3 py-1 text-xs font-bold text-cozy-bark">${label(event.status)}</span><span class="rounded-full border border-white/40 bg-black/25 px-3 py-1 text-xs font-bold">${esc(type)}</span></div><h1 class="mt-4 max-w-4xl text-4xl font-bold md:text-5xl">Heartopia ${esc(event.name)}</h1><p class="mt-4 text-lg font-semibold">${esc(period(event))}</p><p class="mt-4 max-w-3xl text-base leading-7 text-white/90">${esc(summary)}</p></div></section>${statusPanel}<section class="mx-auto max-w-6xl px-5 py-12"><div class="grid gap-8 lg:grid-cols-[1.15fr_.85fr]"><div><p class="text-xs font-black uppercase text-[#bd506b]">Event overview</p><h2 class="mt-2 text-3xl font-bold">What this event includes</h2><p class="mt-4 max-w-3xl text-lg leading-8 text-[#735f4d]">${esc(summary)}</p>${officialLink ? `<p class="mt-5">${officialLink}</p>` : ''}</div><aside class="border-l-4 border-cozy-coral bg-white p-6"><dl class="grid gap-4 text-sm"><div><dt class="font-bold">Status</dt><dd class="mt-1 text-[#735f4d]">${label(event.status)}</dd></div><div><dt class="font-bold">Schedule</dt><dd class="mt-1 text-[#735f4d]">${esc(period(event))}</dd></div><div><dt class="font-bold">Event type</dt><dd class="mt-1 text-[#735f4d]">${esc(type)}</dd></div></dl></aside></div>${detailedGuide}<div class="mt-10 border-t border-[#eaded2] pt-10">${action}</div><div id="heartopia_in_content" class="my-8"></div><section class="mt-10"><p class="text-xs font-black uppercase text-[#bd506b]">Connected content</p><h2 class="mt-2 text-3xl font-bold">Related collections and recipes</h2><p class="mt-3 max-w-3xl text-[#735f4d]">These counts come from Heartopia.Life database entries tagged to this event.</p>${relationCards(event)}</section><div class="mt-10 flex flex-wrap gap-3 border-t border-[#eaded2] pt-8"><a class="rounded-lg bg-cozy-bark px-4 py-2 text-sm font-bold text-white" href="/events/">All events</a><a class="rounded-lg border border-[#d9c8bb] bg-white px-4 py-2 text-sm font-bold" href="/tools/my-progress/">My Progress</a><a class="rounded-lg border border-[#d9c8bb] bg-white px-4 py-2 text-sm font-bold" href="/tools/daily-tasks/">Daily Tasks</a></div><div id="heartopia_in_content_2" class="my-8"></div></section></main>${footer()}`;
  const url = `https://heartopia.life/events/${route(event)}/`;
  const description = `${event.name} event guide with schedule, status, artwork, overview, and related Heartopia database collections.`;
  return head(`Heartopia ${event.name}: Event Guide, Dates & Collections`, description, url, { '@context': 'https://schema.org', '@type': 'Event', name: event.name, startDate: event.startDate || undefined, endDate: event.endDate || undefined, eventStatus: archived ? 'https://schema.org/EventCompleted' : 'https://schema.org/EventScheduled', url }, body);
}

export function renderHeartopiaEvents(events, updatedAt) {
  for (const event of events) {
    if (profileFor(event).hubOnly) continue;
    const target = eventFile(event);
    const existing = fs.existsSync(target) ? fs.readFileSync(target, 'utf8') : '';
    if (!existing || existing.includes('data-event-sync="managed"')) {
      fs.mkdirSync(path.dirname(target), { recursive: true });
      fs.writeFileSync(target, detailPage(event));
    }
  }
  const notices = JSON.parse(fs.readFileSync(path.join(root, 'data', 'heartopia-event-notices.json'), 'utf8'));
  const additions = notices.events.filter(notice => {
    const previewEnded = !notice.endDate && new Date(notice.startDate).valueOf() <= Date.now();
    return !previewEnded && !events.some(event => route(event) === notice.localSlug);
  });
  const hubEvents = [...events, ...additions.map(notice => ({ ...notice, local: notice.localSlug, status: statusForDatedEvent(notice) }))];
  fs.writeFileSync(path.join(root, 'events', 'index.html'), rootPage(hubEvents, updatedAt));
}

if (process.argv[1] && path.resolve(process.argv[1]) === import.meta.filename) {
  const data = JSON.parse(fs.readFileSync(path.join(root, 'data', 'heartopia-events.json'), 'utf8'));
  const events = (data.events || []).map((event) => ({
    ...event,
    local: event.localSlug || event.slug,
    date: event.dateLabel || '',
  }));
  renderHeartopiaEvents(events, data.generatedAt || new Date().toISOString().slice(0, 10));
  console.log(`Rendered ${events.length} Heartopia event pages from local facts.`);
}
