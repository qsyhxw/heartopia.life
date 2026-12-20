import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { assertNoBlockedFields, effectiveStatus, renderHuntPage } from '../scripts/build-daily-hunts.mjs';
import { advanceHuntStatuses } from '../scripts/sync-daily-hunts.mjs';

const root = path.resolve(import.meta.dirname, '..');
const samplePath = path.join(root, 'data', 'daily-hunts', 'whimsy-business-wave.json');
const sample = JSON.parse(fs.readFileSync(samplePath, 'utf8'));

test('daily hunt data omits blocked public source fields', () => {
  assert.doesNotThrow(() => assertNoBlockedFields(sample, 'whimsy-business-wave.json'));
  assert.throws(() => assertNoBlockedFields({ routes: [{ sourceUrl: 'https://example.com' }] }), /Blocked public field/);
});

test('effectiveStatus respects verified locations and daily unlock dates', () => {
  assert.equal(effectiveStatus({ status: 'verified', location: 'Old Sea Bus Stop', unlockDate: '2026-12-19' }, '2026-12-19'), 'verified');
  assert.equal(effectiveStatus({ status: 'scheduled', location: '', unlockDate: '2026-12-20' }, '2026-12-20'), 'unlocked_pending');
  assert.equal(effectiveStatus({ status: 'scheduled', location: '', unlockDate: '2026-12-21' }, '2026-12-20'), 'scheduled');
});

test('advanceHuntStatuses flips due days without overwriting verified entries', () => {
  const { hunt, newlyUnlocked, pendingDays } = advanceHuntStatuses(sample, '2026-12-22');
  assert.equal(hunt.routes[0].status, 'verified');
  assert.equal(hunt.routes[0].location, sample.routes[0].location);
  assert.deepEqual(newlyUnlocked, [3, 4]);
  assert.equal(pendingDays.length, 3); // Days 2, 3, 4
  assert.equal(hunt.routes[4].status, 'scheduled');
});

test('renderHuntPage outputs bidirectional hreflang, interactive checklist, and data-format', () => {
  const html = renderHuntPage(sample, 'en', '2026-12-20');
  assert.match(html, /<body data-format="other"/);
  assert.match(html, /hreflang="zh-Hant"/);
  assert.match(html, /hreflang="ja"/);
  assert.match(html, /hreflang="id"/);
  assert.match(html, /hreflang="pt-BR"/);
  assert.match(html, /Classic Roly-Poly Acorn/);
  assert.match(html, /data-hunt-check="day-1-classic-roly-poly-acorn"/);
  assert.match(html, /1\/16 Confirmed/);
});
