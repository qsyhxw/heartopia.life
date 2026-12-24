import fs from 'node:fs';import path from 'node:path';import {inventory} from './integration-signature.mjs';
const expected=JSON.parse(fs.readFileSync('config/integrations.json'));const baseline=JSON.parse(fs.readFileSync('config/integrations.baseline.json'));const errors=[];const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);const walk=d=>fs.readdirSync(d,{withFileTypes:true}).flatMap(e=>e.name.startsWith('.')||['_private','outputs','tests'].includes(e.name)?[]:e.isDirectory()?walk(path.join(d,e.name)):[path.join(d,e.name).replaceAll('\\','/')]);let files=walk('.').filter(f=>/\.html?$/i.test(f));if(!expected.reviewed)errors.push('Unreviewed configuration');
import {createHash} from 'node:crypto';

// Reviewed executable tails from a04f34f6 and the December 12 starling alias migration. Only the leading JSON changes.
const catalogTails = {
  "database/birds/index.html": "3326cf36cde8f107a0984c6354edb4dc8f7e6d42a8aefee59ef1fb9babe3e8ed",
  "database/recipes/index.html": "d41daa9e5e05d39d5ba21aa4fbe2647832f1b284bd9b4a811f9b4cba393d6f38",
  "guides/achievements/index.html": "7b97b2c9d42fcfbde937306adf04c9f59a172c5d4af92b1f0dd3163541f09f84",
  "tools/crop-planner/index.html": "b68f7477c30dcbad109cb534cd95e3e4bf0648109ba2ee4db5641a64bc0a8d6a",
  "tools/recipe-calculator/index.html": "c6621a6e60eba148023f3d731c08734dac1f0327ec32a9a0f94c2b0269d9ea3a"
};
function catalogPrefix(file) {
  const load = key => JSON.parse(fs.readFileSync('data/heartopia-' + key + '.json', 'utf8'))[key];
  const encode = JSON.stringify;
  if (file === 'database/birds/index.html') return 'const birdData=' + JSON.stringify(load('birds'), null, 2);
  if (file === 'guides/achievements/index.html') return 'const achievements=' + encode(load('achievements'));
  if (file === 'tools/crop-planner/index.html') {
    return 'const crops=' + encode(load('crops').map(x => ({
      id:x.id, name:x.name, price:x.seedPrice, time:x.growthTime, minutes:x.growthMinutes, uses:x.recipeCount
    })));
  }
  const recipes = load('recipes');
  if (file === 'tools/recipe-calculator/index.html') {
    return 'const recipes=' + encode(recipes.filter(r => r.market.length === 4 && r.ingredients.length)
      .map(({name, ingredients, market}) => ({name, ingredients, market})));
  }
  const list = recipes.map(({ingredients, market, energy, eventTokens, slug, ...item}) => item);
  const details = Object.fromEntries(recipes.map(({name, slug, ingredients, market, energy, eventTokens}) =>
    [name, {name, slug, ingredients, market, energy, eventTokens}]));
  const groups = [...new Set(list.map(item => item.category))].sort();
  return 'const recipes=' + encode(list) + ';const detailMap=' + encode(details) + ';const order=' + encode(groups);
}

// Keep the reviewed manifest immutable. Only resolve data that scheduled syncs regenerate.
function expectedInventory(file, html) {
  const page = expected.pages[file];
  if (!page) return;
  if (file === 'codes/expired/index.html') {
    // The reviewed archive script had 88 entries. Only its generated count may vary.
    const {expired} = JSON.parse(fs.readFileSync('data/heartopia-codes.json', 'utf8'));
    if (!Array.isArray(expired)) throw new Error('Missing expired code list');
    const label = " : 'Showing all " + expired.length + " expired codes.';";
    if (!html.includes(label)) throw new Error('Archive count differs from code data');
    const reviewed = html.replace(label, " : 'Showing all 88 expired codes.';");
    if (!eq(inventory(reviewed), page)) throw new Error('Unreviewed archive integration');
    return inventory(html);
  }
  if (Object.hasOwn(catalogTails, file)) {
    const scripts = page.scripts.slice();
    const slot = 7;
    const block = [...html.replaceAll('\r\n', '\n').matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
      .filter(m => !/application\/ld\+json/i.test(m[1]))[slot];
    const prefix = catalogPrefix(file);
    if (!block || block[1].trim() || !block[2].startsWith(prefix) || /<\/script/i.test(prefix))
      throw new Error('Catalog mismatch: ' + file);
    const tail = block[2].slice(prefix.length);
    if (createHash('sha256').update(tail).digest('hex') !== catalogTails[file])
      throw new Error('Unreviewed inline code: ' + file);
    scripts[slot] = {...scripts[slot], sha256: inventory('<script>' + prefix + tail + '</script>').scripts[0].sha256};
    return {...page, scripts};
  }
  if (file === 'tools/spreadsheet/index.html') {
    const scripts = page.scripts.map(script => {
      const match = /^src="\/assets\/js\/(guide-spreadsheet-data|guide-spreadsheet)\.js\?v=[a-f0-9]{12}"$/.exec(script.attributes);
      if (!match) return script;
      const asset = 'assets/js/' + match[1] + '.js';
      const source = fs.readFileSync(asset, 'utf8').replaceAll('\r\n', '\n');
      const version = createHash('sha256').update(source).digest('hex').slice(0, 12);
      return {...script, attributes: 'src="/' + asset + '?v=' + version + '"'};
    });
    return {...page, scripts};
  }
  if (file === 'guides/auto-paint/index.html') {
    const scripts = page.scripts.map(script => {
      const match = /^src="\/assets\/js\/(auto-paint-planner)\.js\?v=[a-f0-9]{12}"$/.exec(script.attributes);
      if (!match) return script;
      const asset = 'assets/js/' + match[1] + '.js';
      const source = fs.readFileSync(asset, 'utf8').replaceAll('\r\n', '\n');
      const version = createHash('sha256').update(source).digest('hex').slice(0, 12);
      return {...script, attributes: 'src="/' + asset + '?v=' + version + '"'};
    });
    return {...page, scripts};
  }
  if (file === 'tools/my-progress/index.html') {
    const scripts = page.scripts.map(script => {
      const match = /^src="\/assets\/js\/(progress-catalog|my-progress-assistant)\.js\?v=[a-f0-9]{12}"$/.exec(script.attributes);
      if (!match) return script;
      const asset = 'assets/js/' + match[1] + '.js';
      const source = fs.readFileSync(asset, 'utf8').replaceAll('\r\n', '\n');
      const version = createHash('sha256').update(source).digest('hex').slice(0, 12);
      return {...script, attributes: 'src="/' + asset + '?v=' + version + '"'};
    });
    return {...page, scripts};
  }
  if (file !== 'tools/fish-tracker/index.html') return page;

  // Only accept the generator's exact assignment with a JSON array, never arbitrary JS.
  const match = /<script>window\.heartopiaFishData = (\[.*?\]);<\/script>/.exec(html);
  if (!match) throw new Error('Missing Fish Tracker data assignment');
  const rows = JSON.parse(match[1]);
  const catalog = JSON.parse(fs.readFileSync('data/heartopia-fish.json', 'utf8')).fish;
  const names = list => list.map(row => row.name).sort();
  if (!eq(names(rows), names(catalog))) throw new Error('Fish Tracker differs from catalog');
  const assignment = 'window.heartopiaFishData = ' + JSON.stringify(rows) + ';';
  const scripts = page.scripts.slice();
  const slot = scripts.findIndex(script => script.sha256 === '1502d87cf17ec47a33da82ee7266721d93035869231d0f1fa97188f5735d00e7');
  if (slot < 0) throw new Error('Review Fish Tracker data slot in integration manifest');
  scripts[slot] = {...scripts[slot], sha256: createHash('sha256').update(assignment).digest('hex')};
  return {...page, scripts};
}

for(let file of files){let html=fs.readFileSync(file,'utf8');if(!eq(inventory(html),expectedInventory(file, html)))errors.push('Integration mismatch '+file);if(!eq(expected.pages[file],baseline.pages[file])&&!expected.allowedChanges.includes(file))errors.push('Unauthorized baseline change '+file);if(/(^|\/)(about|contact|privacy)\//.test(file)&&/ads-2368|\.createAd\(/.test(html))errors.push('Excluded page ad '+file);if((html.match(/googletagmanager\.com\/gtag\/js\?id=G-FRJ91G3VRR/g)||[]).length!==1)errors.push('Missing or duplicate GA4 '+file);if(!/(^|\/)(about|contact|privacy|terms)(\/|$)|^404\.html$/.test(file)&&!/noindex/i.test(html)&&(html.match(/s\.nitropay\.com\/ads-2368\.js/g)||[]).length!==1)errors.push('Missing or duplicate NitroPay 2368 '+file)}
for(let file of Object.keys(expected.pages))if(!files.includes(file))errors.push('Missing page '+file);
if(!fs.readFileSync('_worker.js','utf8').includes('scripts|tests|config|src|outputs|_private'))errors.push('Missing internal deployment protection');console.log(JSON.stringify({scanned:files.length,baseline:Object.keys(baseline.pages).length,errors},null,2));if(errors.length)process.exitCode=1;
