import assert from 'node:assert/strict';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import test from 'node:test';

const root = path.resolve(import.meta.dirname, '..');

function runPy(code) {
  const py = process.platform === 'win32' ? 'python' : 'python3';
  const res = spawnSync(py, ['-c', code], { cwd: root, encoding: 'utf8' });
  assert.equal(res.status, 0, res.stderr || res.stdout);
  return JSON.parse(res.stdout);
}

test('subtopic_radar extracts official sections, detects local coverage, and ranks P0 gaps', () => {
  const out = runPy(`
import json
from pathlib import Path
import scripts.subtopic_radar as r

cfg = json.loads(Path("config/subtopic-radar.json").read_text(encoding="utf-8"))
news = [{
  "title": "New Fashionwave: Whimsy Business Wave",
  "url": "https://store.steampowered.com/news/app/4025700/view/370021728263340564",
  "contents": "[p]\\\\[Whimsy Resort][/p][p]Run your own resort and earn Whimsy Acorns.[/p][p]\\\\[Treasure Hunt][/p][p]16 treasure hunt photo targets unlock one per day. Find the Roly-Poly Acorn.[/p][p]\\\\[Bug Fixes][/p][p]Fixed minor issue.[/p]"
}]
cands = r.extract_official_candidates(news, cfg)
own_paths = {"/events/whimsy-business-wave/roly-poly-acorn-locations/"}
comp_urls = {
  "hatopedia.com": ["https://hatopedia.com/guides/whimsy-resort-guide/"],
  "heartopiaguide.com": ["https://heartopiaguide.com/heartopia-whimsy-resort/"]
}
reddit = [
  {"title": "How to unlock Whimsy Resort faster?", "score": 42},
  {"title": "Where is Day 2 Roly-Poly Acorn location?", "score": 30}
]
ranked = r.score_candidates(cands, own_paths, comp_urls, reddit, cfg)
print(json.dumps(ranked))
`);

  assert.equal(out.length, 2, 'Bug Fixes should be ignored');
  const resort = out.find((x) => x.key === 'whimsy-resort');
  const hunt = out.find((x) => x.key === 'treasure-hunt');
  assert.ok(resort && hunt);
  assert.equal(resort.covered, false);
  assert.equal(resort.tier, 'P0');
  assert.equal(resort.competitorCount, 2);
  assert.equal(hunt.covered, true);
  assert.equal(hunt.tier, 'COVERED');
  assert.equal(hunt.templateType, 'daily-hunt');
});
