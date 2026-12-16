import {execFileSync} from 'node:child_process';

execFileSync('python', ['scripts/build_petit_planet.py', ...process.argv.slice(2)], {stdio: 'inherit'});
