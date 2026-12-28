import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const base = 'https://www.heartodex.com';
const today = () => new Date().toISOString().slice(0, 10);
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const write = (file, value) => { const target = path.join(root, file); fs.mkdirSync(path.dirname(target), { recursive: true }); fs.writeFileSync(target, value); };
const esc = (value) => String(value || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const clean = (value) => String(value || '').replace(/<[^>]*>/g, ' ').replace(/&amp;/g, '&').replace(/&#38;/g, '&').replace(/&#39;/g, "'").replace(/\s+/g, ' ').trim();

const knownCrops = [
  ['Avocado', 'avocado', 'Fruit'], ['Cacao Bean', 'cacao-bean', 'Specialty'], ['Carrot', 'carrot', 'Vegetable'], ['Cherry', 'cherry', 'Fruit'], ['Corn', 'corn', 'Grain'], ['Cucumber', 'cucumber', 'Vegetable'], ['Eggplant', 'eggplant', 'Vegetable'], ['Grape', 'grape', 'Fruit'], ['Lemon', 'lemon', 'Fruit'], ['Lemon Verbena', 'lemon-verbena', 'Herb'], ['Lettuce', 'lettuce', 'Vegetable'], ['Onion', 'onion', 'Vegetable'], ['Paddy', 'paddy', 'Grain'], ['Pineapple', 'pineapple', 'Fruit'], ['Potatoes', 'potatoes', 'Vegetable'], ['Romaine Lettuce', 'romaine-lettuce', 'Vegetable'], ['Strawberry', 'strawberry', 'Fruit'], ['Tea Leaf', 'tea-leaf', 'Herb'], ['Tomato', 'tomato', 'Vegetable'], ['Wheat', 'wheat', 'Grain'], ['White Radish', 'white-radish', 'Vegetable']
].map(([name, id, type]) => ({ name, id, type }));
const priorCropData = JSON.parse(read('data/heartopia-crops.json'));
const priorCropsById = new Map(priorCropData.crops.map((crop) => [crop.id, crop]));

async function request(url) {
  let error;
  for (let attempt = 1; attempt <= 3; attempt += 1) {
    try {
      const response = await fetch(url, { headers: { 'user-agent': 'HeartopiaLifeCropSync/1.0 (+https://heartopia.life/)' } });
      if (!response.ok) throw new Error(`Remote request failed with status ${response.status}`);
      return response;
    } catch (caught) { error = caught; await new Promise((done) => setTimeout(done, attempt * 750)); }
  }
  throw error;
}

const imageFile = (name) => name.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') + '.webp';
const titleCase = (value) => value.replace(/\b[a-z]/g, (letter) => letter.toUpperCase());
function listingCrops(html) {
  const known = new Map(knownCrops.map((crop) => [crop.id, crop]));
  const entries = new Map();
  for (const match of html.matchAll(/<a href="\/en\/crops\/([^"?#]+)"([^>]*)>([\s\S]*?)<\/a>/gi)) {
    const id = match[1];
    const attributes = match[2];
    const block = match[3];
    const heading = block.match(/<h[1-6][^>]*>([\s\S]*?)<\/h[1-6]>/i)?.[1];
    const alt = block.match(/<img[^>]+alt="([^"]+)"/i)?.[1];
    const dataName = attributes.match(/data-name="([^"]+)"/i)?.[1];
    const category = clean(attributes.match(/data-categories="([^"]+)"/i)?.[1] || 'Other');
    const name = clean(heading || alt || titleCase(dataName || id.replace(/-/g, ' ')));
    if (!id || !name) continue;
    entries.set(id, known.get(id) || { name, id, type: category });
  }
  return [...entries.values()];
}
const windowFor = (minutes) => minutes <= 60 ? 'Quick: up to 1 hour' : minutes <= 360 ? 'Medium: 2 to 6 hours' : 'Long: 8 hours or more';
const hoursLabel = (text) => {
  const match = text.match(/(\d{2}):(\d{2}):(\d{2})h/);
  if (!match) throw new Error(`Unrecognised growth time: ${text}`);
  const minutes = Number(match[1]) * 60 + Number(match[2]);
  return { minutes, label: Number(match[1]) ? `${Number(match[1])}h${match[2] === '00' ? '' : ` ${Number(match[2])}m`}` : `${Number(match[2])}m` };
};

async function detail(crop) {
  const html = await (await request(`${base}/en/crops/${crop.id}`)).text();
  const price = html.match(/BUY PRICE[\s\S]{0,1500}?<\/svg>\s*(\d[\d,.]*)\s*<\/span>/i)?.[1]?.replace(/,/g, '');
  const time = html.match(/GROWTH TIME[\s\S]{0,1800}?<\/svg>\s*(\d{2}:\d{2}:\d{2}h)\s*<\/span>/i)?.[1];
  const imageUrl = html.match(new RegExp(`<img[^>]+src=\\"([^\\"]+)\\"[^>]+alt=\\"${crop.name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\"`, 'i'))?.[1];
  if (!price || !time || !imageUrl) throw new Error(`Missing verified detail fields for ${crop.name}`);
  const recipeStart = html.indexOf('Module: Recipes');
  const recipeBlock = recipeStart < 0 ? '' : html.slice(recipeStart, recipeStart + 65000);
  const recipes = [...recipeBlock.matchAll(/href="\/en\/recipes\/[^"]+"[\s\S]{0,1000}?alt="([^"]+)"/gi)].map((match) => clean(match[1]));
  const parsedRecipes = [...new Set(recipes)].filter(Boolean);
  const priorRecipes = priorCropsById.get(crop.id)?.recipes || [];
  const linked = JSON.parse(read('data/heartopia-recipes.json')).recipes
    .filter(recipe => recipe.ingredients.some(item => item.name === crop.name))
    .map(recipe => recipe.name);
  const uniqueRecipes = [...new Set([...(parsedRecipes.length ? parsedRecipes : priorRecipes), ...linked])];
  const growth = hoursLabel(time);
  const file = `img/crops/${imageFile(crop.name)}`;
  const local = path.join(root, file);
  if (!fs.existsSync(local) || fs.statSync(local).size < 100) {
    const response = await request(new URL(imageUrl, base).href);
    const body = Buffer.from(await response.arrayBuffer());
    if (body.subarray(0, 4).toString() !== 'RIFF' || body.subarray(8, 12).toString() !== 'WEBP') throw new Error(`Image validation failed for ${crop.name}`);
    write(file, body);
  }
  return { ...crop, seedPrice: Number(price), growthTime: growth.label, growthMinutes: growth.minutes, plantingWindow: windowFor(growth.minutes), recipeCount: uniqueRecipes.length, recipes: uniqueRecipes, image: `/${file}` };
}

function head(title, description, canonical, date) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><script defer src="https://stats.megabonk.org/script.js" data-website-id="c26db431-b7f2-41af-8453-25f9017d12ff"></script><meta name="viewport" content="width=device-width,initial-scale=1"><script async src="https://www.googletagmanager.com/gtag/js?id=G-FRJ91G3VRR"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','G-FRJ91G3VRR');</script><script data-cfasync="false">window.nitroAds=window.nitroAds||{createAd:function(){return new Promise(e=>{window.nitroAds.queue.push([\"createAd\",arguments,e])})},addUserToken:function(){window.nitroAds.queue.push([\"addUserToken\",arguments])},queue:[]};</script><script data-cfasync="false" async src="https://s.nitropay.com/ads-2368.js"></script><script src="https://cdn.tailwindcss.com"></script><script>tailwind.config={theme:{extend:{colors:{cozy:{cream:'#FFF8F0',peach:'#FFE5D9',coral:'#FF9B85',sage:'#A8C686',mint:'#B8E0D2',sky:'#95C8D8',wood:'#8B7355',bark:'#5D4E37'}},fontFamily:{display:['Georgia','serif'],body:['system-ui','sans-serif']}}}}</script><title>${esc(title)}</title><meta name="description" content="${esc(description)}"><link rel="canonical" href="${canonical}"><meta name="robots" content="index,follow"><script type="application/ld+json">${JSON.stringify({ '@context': 'https://schema.org', '@type': 'CollectionPage', name: title, description, url: canonical, dateModified: date })}</script><style>.crop-card:hover{transform:translateY(-2px)}.crop-card{transition:transform .2s}</style></head><body class="bg-cozy-cream text-cozy-bark font-body"><header class="sticky top-0 z-50 bg-white/90 backdrop-blur border-b border-cozy-peach/50"><nav class="max-w-6xl mx-auto px-4 py-3 flex justify-between items-center"><a href="/" class="font-display text-xl font-bold">Heartopia<span class="text-cozy-sage">.Life</span></a><div class="hidden md:flex gap-6 text-sm"><a href="/guides/map/">Map</a><a href="/guides/">Guides</a><a class="text-cozy-coral font-bold" href="/database/">Database</a><a href="/tools/">Tools</a></div></nav></header>`;
}
function ads() { return `<script>if(window.nitroAds){window.nitroAds.createAd('heartopia_anchor',{format:'anchor-v2',anchor:'bottom',mediaQuery:'(max-width:1024px)'});window.nitroAds.createAd('heartopia_side_rail',{format:'rail',rail:'right',railStickyTop:70,mediaQuery:'(min-width:1025px)'});window.nitroAds.createAd('heartopia_floating_video',{format:'floating',mediaQuery:'(min-width:1025px)'});['heartopia_in_content','heartopia_in_content_2'].filter(id=>document.getElementById(id)).forEach(id=>window.nitroAds.createAd(id,{format:'display',sizes:[[970,90],[970,250],[728,90],[300,250],[320,100],[320,50]],collapseEmpty:true,renderVisibleOnly:true,visibleMargin:800}))}</script></body></html>`; }
function footer() { return `<footer class="bg-cozy-bark text-white py-8 mt-12"><div class="max-w-6xl mx-auto px-4 text-sm"><strong>Heartopia.Life</strong><p class="text-white/70 mt-2">Unofficial fan guide. Game details can change with updates.</p></div></footer>`; }
function cropName(crop) { const links = { wheat: '/database/crops/wheat/', grape: '/database/crops/grape/', corn: '/database/crops/corn/' }; return links[crop.id] ? `<a class="font-bold text-cozy-coral hover:underline" href="${links[crop.id]}">${esc(crop.name)}</a>` : `<strong>${esc(crop.name)}</strong>`; }
function recipeText(crop) { return crop.recipeCount ? `${crop.recipeCount} linked recipe${crop.recipeCount === 1 ? '' : 's'}${crop.recipes.length ? `: ${esc(crop.recipes.slice(0, 3).join(', '))}${crop.recipeCount > 3 ? ', ...' : ''}` : ''}` : 'No linked recipe listed'; }
function cropRows(entries) { return entries.map((crop) => `<tr class="crop-row border-t border-cozy-peach/30" data-q="${esc(`${crop.name} ${crop.type} ${crop.plantingWindow} ${crop.recipes.join(' ')}`.toLowerCase())}" data-type="${esc(crop.type)}" data-window="${esc(crop.plantingWindow)}"><td class="p-3 min-w-[210px]"><span class="inline-flex items-center gap-3"><img class="w-12 h-12 object-contain rounded-lg bg-cozy-mint/20 p-1" src="${crop.image}" alt="${esc(crop.name)} crop image" loading="lazy">${cropName(crop)}</span></td><td class="p-3">${esc(crop.type)}</td><td class="p-3 whitespace-nowrap">${crop.seedPrice} G</td><td class="p-3 whitespace-nowrap font-bold text-cozy-sage">${crop.growthTime}</td><td class="p-3 min-w-[250px] text-xs text-cozy-wood">${recipeText(crop)}</td></tr>`).join(''); }
function database(entries, date) {
  const rows = cropRows(entries), types = [...new Set(entries.map((x) => x.type))].map((x) => `<option>${esc(x)}</option>`).join('');
  return head(`Heartopia Crops Database: ${entries.length} Seeds, Growth Times & Uses`, `Compare ${entries.length} Heartopia crops with verified seed prices, growth times, recipe uses, local images, filters, and collection progress.`, 'https://heartopia.life/database/crops/', date) + `<main class="max-w-6xl mx-auto px-4 py-8"><nav class="text-sm text-cozy-wood mb-6"><a href="/">Home</a> / <a href="/database/">Database</a> / Crops</nav><section class="bg-gradient-to-br from-green-100 to-cozy-sage/30 rounded-2xl p-7 mb-8"><p class="text-sm font-bold text-cozy-sage">Updated: ${date}</p><h1 class="font-display text-3xl md:text-4xl font-bold mt-2">Heartopia Crops Database</h1><p class="text-lg text-cozy-wood mt-3">Compare all <strong>${entries.length} crop entries</strong> by seed price, growth time, and the recipes currently linked to each crop.</p></section><section class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8"><div class="bg-white rounded-xl p-4"><b class="text-2xl text-cozy-sage">${entries.length}</b><p class="text-xs text-cozy-wood">Crop entries</p></div><div class="bg-white rounded-xl p-4"><b class="text-2xl text-cozy-coral">${Math.min(...entries.map((x)=>x.seedPrice))} G</b><p class="text-xs text-cozy-wood">Lowest seed price</p></div><div class="bg-white rounded-xl p-4"><b class="text-2xl text-cozy-sky">${entries.reduce((sum,x)=>sum+x.recipeCount,0)}</b><p class="text-xs text-cozy-wood">Linked recipe uses</p></div><div class="bg-white rounded-xl p-4"><b class="text-2xl text-amber-600">${Math.max(...entries.map((x)=>x.growthMinutes))/60}h</b><p class="text-xs text-cozy-wood">Longest growth</p></div></section><section class="bg-white rounded-2xl p-6 border border-cozy-peach/30 mb-8"><h2 class="font-display text-2xl font-bold">Find a Crop</h2><div class="grid md:grid-cols-3 gap-3 mt-4"><input id="q" type="search" placeholder="Crop or recipe..." class="p-3 border border-cozy-peach rounded-lg bg-cozy-cream"><select id="type" class="p-3 border border-cozy-peach rounded-lg"><option value="">All types</option>${types}</select><select id="window" class="p-3 border border-cozy-peach rounded-lg"><option value="">All planting windows</option><option>Quick: up to 1 hour</option><option>Medium: 2 to 6 hours</option><option>Long: 8 hours or more</option></select></div><p class="text-sm text-cozy-wood mt-4"><strong id="shown">${entries.length}</strong> crops shown.</p></section><div id="heartopia_in_content" class="my-6"></div><section data-collection-progress data-collection-key="crops" data-collection-label="crops" data-table-selector="table.crop-table" class="bg-white rounded-2xl p-5 mb-8 border border-cozy-peach/30"><div class="flex justify-between gap-4"><div><h2 class="font-display text-xl font-bold">My Crop Collection</h2><p class="text-sm text-cozy-wood">Mark crops you have harvested. Saved only in this browser.</p></div><div><strong data-collection-count>0</strong> / <span data-collection-total>0</span><p data-collection-percent>0%</p></div></div><div class="h-2 bg-cozy-peach/50 rounded-full overflow-hidden mt-4"><div data-collection-bar class="h-full bg-cozy-coral" style="width:0%"></div></div><button data-collection-clear class="mt-3 text-xs">Clear saved progress</button></section><section class="bg-white rounded-2xl overflow-hidden border border-cozy-peach/30"><div class="p-6 border-b border-cozy-peach/30"><h2 class="font-display text-2xl font-bold">All ${entries.length} Crops</h2><p class="text-sm text-cozy-wood mt-1">Seed spending and wait time are verified fields. Recipe uses help plan cooking ingredients without guessing profit.</p></div><div class="overflow-x-auto"><table class="w-full text-sm crop-table"><thead class="bg-cozy-mint/30"><tr><th class="p-3 text-left">Crop</th><th class="p-3 text-left">Type</th><th class="p-3 text-left">Seed price</th><th class="p-3 text-left">Growth time</th><th class="p-3 text-left">Recipe uses</th></tr></thead><tbody>${rows}</tbody></table></div></section><div id="heartopia_in_content_2" class="my-6"></div><section class="grid md:grid-cols-3 gap-4 mt-8"><a class="bg-white border border-cozy-peach/30 rounded-xl p-5" href="/tools/crop-planner/"><strong>Crop planner</strong><p class="text-sm text-cozy-wood mt-1">Calculate seed spending and your harvest window.</p></a><a class="bg-white border border-cozy-peach/30 rounded-xl p-5" href="/guides/best-crops/"><strong>Best crops by schedule</strong><p class="text-sm text-cozy-wood mt-1">Pick crops for active sessions or long breaks.</p></a><a class="bg-white border border-cozy-peach/30 rounded-xl p-5" href="/hobbies/gardening/"><strong>Gardening guide</strong><p class="text-sm text-cozy-wood mt-1">Seed buying, watering, and harvest basics.</p></a></section></main>${footer()}<script src="/assets/js/collection-progress.js"></script><script>const rows=[...document.querySelectorAll('.crop-row')];function filter(){const q=document.getElementById('q').value.toLowerCase(),t=document.getElementById('type').value,w=document.getElementById('window').value;let n=0;rows.forEach(r=>{const ok=(!q||r.dataset.q.includes(q))&&(!t||r.dataset.type===t)&&(!w||r.dataset.window===w);r.style.display=ok?'':'none';if(ok)n++});document.getElementById('shown').textContent=n}['q','type','window'].forEach(id=>document.getElementById(id).addEventListener(id==='q'?'input':'change',filter));</script>${ads()}`;
}
function cards(entries) { return entries.map((crop) => `<article class="crop-card bg-white border border-cozy-peach/30 rounded-xl p-4 flex gap-3"><img class="w-14 h-14 object-contain bg-cozy-mint/20 rounded-lg p-1" src="${crop.image}" alt="${esc(crop.name)} crop image" loading="lazy"><div><h3>${cropName(crop)}</h3><p class="text-sm text-cozy-wood">${crop.seedPrice} G seed · ${crop.growthTime}</p><p class="text-xs text-cozy-wood mt-1">${recipeText(crop)}</p></div></article>`).join(''); }
function best(entries, date) { const quick=entries.filter(x=>x.growthMinutes<=60), medium=entries.filter(x=>x.growthMinutes>60&&x.growthMinutes<=360), long=entries.filter(x=>x.growthMinutes>360); return head('Best Heartopia Crops: Seed Prices, Growth Times & Recipe Uses', 'Choose Heartopia crops by your next play session using verified seed prices, growth times and recipe uses.', 'https://heartopia.life/guides/best-crops/', date)+`<main class="max-w-6xl mx-auto px-4 py-8"><nav class="text-sm text-cozy-wood mb-6"><a href="/">Home</a> / <a href="/guides/">Guides</a> / Best Crops</nav><section class="bg-gradient-to-br from-amber-100 to-green-100 rounded-2xl p-7 mb-8"><p class="text-sm font-bold text-cozy-sage">Updated: ${date}</p><h1 class="font-display text-3xl md:text-4xl font-bold mt-2">Best Heartopia Crops for Your Schedule</h1><p class="text-lg text-cozy-wood mt-3">There is no permanent universal “best” crop: choose by the time before you return, seed budget, and recipes you want to cook.</p></section><div id="heartopia_in_content" class="my-6"></div><section class="grid lg:grid-cols-3 gap-6"><section><h2 class="font-display text-2xl font-bold mb-3">Quick sessions</h2><p class="text-sm text-cozy-wood mb-4">Harvest within an hour while you are actively playing.</p><div class="space-y-3">${cards(quick)}</div></section><section><h2 class="font-display text-2xl font-bold mb-3">Same-day return</h2><p class="text-sm text-cozy-wood mb-4">For a later break or the next part of your day.</p><div class="space-y-3">${cards(medium)}</div></section><section><h2 class="font-display text-2xl font-bold mb-3">Long break</h2><p class="text-sm text-cozy-wood mb-4">Plant before work, school, or an overnight break.</p><div class="space-y-3">${cards(long)}</div></section></section><section class="bg-white rounded-2xl border border-cozy-peach/30 p-6 mt-8"><h2 class="font-display text-2xl font-bold">How to choose</h2><ol class="list-decimal list-inside mt-3 space-y-2 text-cozy-wood"><li>Use the growth time as your main schedule constraint.</li><li>Multiply seed price by the number of planters before buying a batch.</li><li>Search the recipe-use column when preparing a cooking ingredient.</li><li>Do not rely on old raw-crop profit charts: sell values and recipes can change.</li></ol></section><div id="heartopia_in_content_2" class="my-6"></div></main>${footer()}${ads()}`; }
function planner(entries,date) { const options=entries.map(x=>`<option value="${x.id}">${esc(x.name)} - ${x.seedPrice} G - ${x.growthTime}</option>`).join(''); const data=JSON.stringify(entries.map(x=>({id:x.id,name:x.name,price:x.seedPrice,time:x.growthTime,minutes:x.growthMinutes,uses:x.recipeCount}))); return head('Heartopia Crop Planner: Seed Budget & Harvest Time', 'Plan Heartopia crop planting with verified seed prices, growth times and linked recipe uses.', 'https://heartopia.life/tools/crop-planner/', date)+`<main class="max-w-5xl mx-auto px-4 py-8"><nav class="text-sm text-cozy-wood mb-6"><a href="/">Home</a> / <a href="/tools/">Tools</a> / Crop Planner</nav><section class="bg-gradient-to-br from-green-100 to-cozy-mint/40 rounded-2xl p-7 mb-8"><p class="text-sm font-bold text-cozy-sage">Updated: ${date}</p><h1 class="font-display text-3xl md:text-4xl font-bold mt-2">Heartopia Crop Planner</h1><p class="text-lg text-cozy-wood mt-3">Calculate seed spending and the harvest wait for every current crop. This planner intentionally does not estimate sell profit.</p></section><section class="bg-white rounded-2xl p-6 border border-cozy-peach/30"><div class="grid md:grid-cols-2 gap-5"><label class="font-bold">Crop<select id="crop" class="mt-2 w-full p-3 border border-cozy-peach rounded-lg">${options}</select></label><label class="font-bold">Seeds to buy<input id="count" type="number" min="1" value="1" class="mt-2 w-full p-3 border border-cozy-peach rounded-lg"></label></div><div class="grid sm:grid-cols-3 gap-4 mt-6"><div class="bg-amber-50 rounded-xl p-4"><p class="text-xs text-cozy-wood">Seed budget</p><b id="cost" class="text-2xl">95 G</b></div><div class="bg-blue-50 rounded-xl p-4"><p class="text-xs text-cozy-wood">Harvest after</p><b id="time" class="text-2xl">4h</b></div><div class="bg-green-50 rounded-xl p-4"><p class="text-xs text-cozy-wood">Linked recipe uses</p><b id="uses" class="text-2xl">0</b></div></div><p class="text-sm text-cozy-wood mt-5">Tip: plant quick crops while active, medium crops for a later return, and long crops before a long break.</p></section><div id="heartopia_in_content" class="my-6"></div><section class="bg-white rounded-2xl p-6 border border-cozy-peach/30"><h2 class="font-display text-2xl font-bold">Garden planning basics</h2><div class="grid md:grid-cols-3 gap-4 mt-4 text-sm text-cozy-wood"><div><strong class="text-cozy-bark">Seed source</strong><p>Check Blanc's gardening shop and your available seed list.</p></div><div><strong class="text-cozy-bark">Watering</strong><p>Plant, then follow the normal in-game watering and care flow.</p></div><div><strong class="text-cozy-bark">Cooking prep</strong><p>Use the crops database to find which recipes reference a crop.</p></div></div></section></main>${footer()}<script>const crops=${data};const crop=document.getElementById('crop'),count=document.getElementById('count');function update(){const x=crops.find(v=>v.id===crop.value),n=Math.max(1,Number(count.value)||1);document.getElementById('cost').textContent=(x.price*n)+' G';document.getElementById('time').textContent=x.time;document.getElementById('uses').textContent=x.uses}crop.addEventListener('change',update);count.addEventListener('input',update);update()</script>${ads()}`; }
function improvedPlanner(entries, date) { const first = entries[0]; return planner(entries, date).replace('type="number" min="1" value="1"', 'type="number" min="1" step="1" value="1"').replace('<b id="cost" class="text-2xl">95 G</b>', `<b id="cost" class="text-2xl">${first.seedPrice} G</b>`).replace('<b id="time" class="text-2xl">4h</b>', `<b id="time" class="text-2xl">${first.growthTime}</b>`).replace('n=Math.max(1,Number(count.value)||1)', 'n=Math.max(1,Math.floor(Number(count.value)||1));count.value=String(n)').replace('Tip: plant quick crops while active, medium crops for a later return, and long crops before a long break.', 'Harvest time assumes the seeds are planted in parallel. Plant quick crops while active and long crops before a long break.'); }
function gardening(entries,date) { return head('Heartopia Gardening Guide: Seeds, Watering & Crop Times', 'Heartopia gardening guide with all crop seed prices, growth times, local images and recipe-use planning.', 'https://heartopia.life/hobbies/gardening/',date)+`<main class="max-w-6xl mx-auto px-4 py-8"><nav class="text-sm text-cozy-wood mb-6"><a href="/">Home</a> / Hobbies / Gardening</nav><section class="bg-gradient-to-br from-green-100 to-cozy-mint/40 rounded-2xl p-7 mb-8"><p class="text-sm font-bold text-cozy-sage">Updated: ${date}</p><h1 class="font-display text-3xl md:text-4xl font-bold mt-2">Heartopia Gardening Guide</h1><p class="text-lg text-cozy-wood mt-3">Buy seeds, plant on a schedule you can return to, water through the in-game care flow, and harvest ingredients for cooking.</p></section><section class="grid md:grid-cols-3 gap-5 mb-8"><article class="bg-white border border-cozy-peach/30 rounded-xl p-5"><h2 class="font-display text-xl font-bold">1. Choose seeds</h2><p class="text-sm text-cozy-wood mt-2">Use Blanc's gardening shop and compare the seed budget before buying several planters' worth.</p></article><article class="bg-white border border-cozy-peach/30 rounded-xl p-5"><h2 class="font-display text-xl font-bold">2. Match your return</h2><p class="text-sm text-cozy-wood mt-2">Quick crops fit active play; long crops are better before work, school, or sleep.</p></article><article class="bg-white border border-cozy-peach/30 rounded-xl p-5"><h2 class="font-display text-xl font-bold">3. Water and harvest</h2><p class="text-sm text-cozy-wood mt-2">Use the standard gardening tools, clear weeds from plots, and replant after harvesting.</p></article></section><div id="heartopia_in_content" class="my-6"></div><section><div class="flex flex-wrap justify-between gap-4 mb-4"><div><h2 class="font-display text-2xl font-bold">Crop reference</h2><p class="text-sm text-cozy-wood">${entries.length} crops with their seed cost, wait time, and recipe connections.</p></div><a class="font-bold text-cozy-coral" href="/tools/crop-planner/">Open crop planner</a></div><div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">${cards(entries)}</div></section><div id="heartopia_in_content_2" class="my-6"></div><section class="bg-white rounded-2xl p-6 border border-cozy-peach/30"><h2 class="font-display text-2xl font-bold">Gardening FAQ</h2><div class="space-y-4 mt-4 text-cozy-wood"><p><strong>Where do I buy seeds?</strong><br>Check Blanc's gardening shop and the seed list currently available to your character.</p><p><strong>Which crop should I plant first?</strong><br>Pick a growth time that matches your next return, then consider the recipes you want to prepare.</p><p><strong>How can I plan a seed budget?</strong><br>Use the crop planner to multiply each verified seed price by the number of seeds you want to buy.</p></div></section></main>${footer()}${ads()}`; }

const renderPlannerOnly = process.argv.includes('--render-planner');
const entries = renderPlannerOnly ? JSON.parse(read('data/heartopia-crops.json')).crops : [];
if (!renderPlannerOnly) {
  const source = listingCrops(await (await request(`${base}/en/crops/`)).text());
  const priorCount = JSON.parse(read('data/heartopia-crops.json')).crops.length;
  if (source.length < Math.floor(priorCount * 0.9) || source.length > priorCount + 30) {
    throw new Error(`Crop listing safety check failed: local ${priorCount}, source ${source.length}`);
  }
  for (const crop of source) entries.push(await detail(crop));
}
const recipeData = JSON.parse(read('data/heartopia-recipes.json'));
const recipesByIngredient = new Map();
for (const recipe of recipeData.recipes || []) {
  for (const ingredient of recipe.ingredients || []) {
    const key = clean(ingredient.name).toLowerCase();
    if (!key) continue;
    if (!recipesByIngredient.has(key)) recipesByIngredient.set(key, []);
    recipesByIngredient.get(key).push(recipe.name);
  }
}
for (const crop of entries) {
  const linked = recipesByIngredient.get(clean(crop.name).toLowerCase()) || [];
  crop.recipes = [...new Set([...(crop.recipes || []), ...linked])].sort();
  crop.recipeCount = crop.recipes.length;
}
entries.sort((a, b) => a.name.localeCompare(b.name));
if (!entries.length) throw new Error('Crop safety check failed: no entries were produced');
if (renderPlannerOnly) {
  const local = JSON.parse(read('data/heartopia-crops.json'));
  write('tools/crop-planner/index.html', improvedPlanner(entries, local.generatedAt));
  console.log(`Rendered Crop Planner from ${entries.length} local crop records.`);
  process.exit(0);
}
const prior = fs.existsSync(path.join(root, 'data/heartopia-crops.json')) ? JSON.parse(read('data/heartopia-crops.json')) : null;
const generatedAt = prior && JSON.stringify(prior.crops) === JSON.stringify(entries) ? prior.generatedAt : today();
write('data/heartopia-crops.json', JSON.stringify({ generatedAt, count: entries.length, crops: entries }, null, 2) + '\n');
write('database/crops/index.html', database(entries, generatedAt));
write('guides/best-crops/index.html', best(entries, generatedAt));
write('tools/crop-planner/index.html', improvedPlanner(entries, generatedAt));
write('hobbies/gardening/index.html', gardening(entries, generatedAt));
let progress = read('assets/js/my-progress-dashboard.js');
write('assets/js/my-progress-dashboard.js', progress.replace(/(id: 'crops'[\s\S]*?total: )\d+/, '$1' + entries.length));
let myProgress = read('tools/my-progress/index.html');
write('tools/my-progress/index.html', myProgress.replace(/Track all \d+ crops by seed price and growth time\./, `Track all ${entries.length} crops by seed price, growth time, and recipe uses.`));
const { buildRelationalDatabases } = await import('./build-relational-databases.mjs');
buildRelationalDatabases({ only: ['crops'] });
console.log(`Synced ${entries.length} crops and refreshed crop pages.`);
