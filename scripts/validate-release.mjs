import {execFileSync} from 'node:child_process';
execFileSync('python',['scripts/build-query-guides.py'],{stdio:'inherit'});
execFileSync('python',['scripts/update-query-five.py'],{stdio:'inherit'});
execFileSync('python',['scripts/update-query-eight.py'],{stdio:'inherit'});
for(const file of ['scripts/build-recipes-page.mjs','scripts/build-loftia.mjs','scripts/check-loftia.mjs','scripts/build-petit-planet.mjs','scripts/check-petit-planet.mjs']) execFileSync(process.execPath,[file],{stdio:'inherit'});

execFileSync('python',['scripts/build_dreadmoor.py'],{stdio:'inherit'});
execFileSync('python',['scripts/check_dreadmoor.py'],{stdio:'inherit'});
execFileSync('python',['scripts/build_witchbrook.py'],{stdio:'inherit'});
execFileSync('python',['scripts/check_witchbrook.py'],{stdio:'inherit'});
execFileSync('python',['scripts/build_cozy_game_restoration.py'],{stdio:'inherit'});
execFileSync('python',['scripts/check_cozy_game_restoration.py'],{stdio:'inherit'});
execFileSync('python',['scripts/build_cozy_farm_life_simulator.py','--self-test'],{stdio:'inherit'});
execFileSync('python',['scripts/build_cozy_farm_life_simulator.py'],{stdio:'inherit'});
execFileSync('python',['scripts/check_cozy_farm_life_simulator.py'],{stdio:'inherit'});
execFileSync(process.execPath,['--input-type=module','-e',"import w from './_worker.js';const env={ASSETS:{async fetch(){return new Response('OK',{status:200});}}};for(const p of ['/_private/x.json','/scripts/x.py','/config/integrations.json']){const r=await w.fetch(new Request('https://heartopia.life'+p),env);if(r.status!==404)throw new Error('Worker isolation failed for '+p);}"],{stdio:'inherit'});
execFileSync('python',['scripts/check_guide_layout.py'],{stdio:'inherit'});
execFileSync(process.execPath,['scripts/audit-monthly-integrations.mjs'],{stdio:'inherit'});
