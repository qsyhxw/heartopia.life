import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { assertNoBlockedFields, effectiveStatus, renderHuntPage } from '../scripts/build-daily-hunts.mjs';
import { buildHuntConfigObject, detectDailyHuntFromAnnouncement } from '../scripts/bootstrap-daily-hunts.mjs';
import {
  advanceHuntStatuses,
  parseEnDailyHuntEntries,
  parseZhDailyHuntEntries,
  reconcileDayCandidates,
  syncAllDailyHunts,
} from '../scripts/sync-daily-hunts.mjs';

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
  const fixture = structuredClone(sample);
  fixture.routes[1] = { ...fixture.routes[1], status: 'unlocked_pending', color: 'Pending verification', location: '', rewardBubble: '' };
  fixture.routes[2] = { ...fixture.routes[2], status: 'scheduled', color: 'Unlocks Dec 21', location: '', rewardBubble: '' };
  fixture.routes[3] = { ...fixture.routes[3], status: 'scheduled', color: 'Unlocks Dec 22', location: '', rewardBubble: '' };
  fixture.routes[4] = { ...fixture.routes[4], status: 'scheduled', color: 'Unlocks Dec 23', location: '', rewardBubble: '' };

  const { hunt, newlyUnlocked, pendingDays } = advanceHuntStatuses(fixture, '2026-12-22');
  assert.equal(hunt.routes[0].status, 'verified');
  assert.equal(hunt.routes[0].location, fixture.routes[0].location);
  assert.deepEqual(newlyUnlocked, [3, 4]);
  assert.equal(pendingDays.length, 3);
  assert.equal(hunt.routes[4].status, 'scheduled');
});

test('renderHuntPage outputs bidirectional hreflang, interactive checklist, and data-format', () => {
  const html = renderHuntPage(sample, 'en', '2026-12-21');
  const verifiedCount = sample.routes.filter((r) => effectiveStatus(r, '2026-12-21') === 'verified').length;
  assert.match(html, /<body data-format="other"/);
  assert.match(html, /hreflang="zh-Hant"/);
  assert.match(html, /hreflang="ja"/);
  assert.match(html, /hreflang="id"/);
  assert.match(html, /hreflang="pt-BR"/);
  assert.match(html, /Classic Roly-Poly Acorn/);
  assert.match(html, /data-hunt-check="day-1-classic-roly-poly-acorn"/);
  assert.match(html, new RegExp(`${verifiedCount}\\/16 Confirmed`));
});

test('Plan 1: Chinese structured parser translates known terms with zero unknown tokens and auto-publishes from trusted primary', () => {
  const zhHtml = `
    <p>第二天 浅绿不倒翁橡果</p>
    <p>位置：旧海度假区灯塔旁边</p>
    <p>家具泡泡：旧海海滩入口附近</p>
  `;
  const parsed = parseZhDailyHuntEntries(zhHtml, { zhEntityKeywords: ['不倒翁橡果'] });
  assert.equal(parsed.length, 1);
  assert.equal(parsed[0].day, 2);
  assert.equal(parsed[0].color, 'Light Green');
  assert.deepEqual(parsed[0].unknownTokens, []);
  assert.match(parsed[0].location, /Old Sea Resort Area/);
  assert.match(parsed[0].location, /lighthouse/);

  const dec = reconcileDayCandidates(
    2,
    [{ ...parsed[0], sourceId: 'baha-primary', trustedPrimary: true }],
    { status: 'unlocked_pending', location: '' },
    'Roly-Poly Acorn',
  );
  assert.equal(dec.action, 'auto_publish');
  assert.equal(dec.chosen.name, 'Light Green Roly-Poly Acorn');
});

test('Plan 2: multi-source consensus auto-publishes while single source or new terms route to open_pr', () => {
  const enHtmlA = `<h3>Day 2 — Light Green Roly-Poly Acorn</h3><p>Location: Beside the lighthouse in Old Sea Resort Area.</p><p>Reward Bubble: Near the beach entrance.</p>`;
  const enHtmlB = `<h3>Day 2 (Light Green Acorn)</h3><p>Spot: Right beside the Old Sea lighthouse.</p>`;
  const a = parseEnDailyHuntEntries(enHtmlA, { enEntityKeywords: ['roly-poly acorn', 'acorn'] })[0];
  const b = parseEnDailyHuntEntries(enHtmlB, { enEntityKeywords: ['roly-poly acorn', 'acorn'] })[0];

  const consensus = reconcileDayCandidates(
    2,
    [
      { ...a, sourceId: 'competitor:site-a', trustedPrimary: false },
      { ...b, sourceId: 'competitor:site-b', trustedPrimary: false },
    ],
    { status: 'unlocked_pending', location: '' },
    'Roly-Poly Acorn',
  );
  assert.equal(consensus.action, 'auto_publish');

  const single = reconcileDayCandidates(
    2,
    [{ ...a, sourceId: 'competitor:site-a', trustedPrimary: false }],
    { status: 'unlocked_pending', location: '' },
    'Roly-Poly Acorn',
  );
  assert.equal(single.action, 'open_pr');

  const keepExisting = reconcileDayCandidates(
    1,
    [{ ...a, sourceId: 'competitor:site-a', trustedPrimary: true }],
    { status: 'verified', location: 'Old Sea Bus Stop' },
    'Roly-Poly Acorn',
  );
  assert.equal(keepExisting.action, 'keep_verified');
});

test('end-to-end fixture sync splits high-confidence auto_publish and single-source open_pr cleanly', async () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'heartopia-hunt-test-'));
  try {
    const fixtureHunt = structuredClone(sample);
    fixtureHunt.routes[1] = { ...fixtureHunt.routes[1], status: 'unlocked_pending', color: 'Pending verification', location: '', rewardBubble: '' };
    fixtureHunt.routes[2] = { ...fixtureHunt.routes[2], status: 'scheduled', color: 'Unlocks Dec 21', location: '', rewardBubble: '' };
    fs.writeFileSync(path.join(tmpDir, 'whimsy-business-wave.json'), JSON.stringify(fixtureHunt, null, 2), 'utf8');

    const report = await syncAllDailyHunts({
      todayIso: '2026-12-21',
      checkOnly: true,
      huntsDir: tmpDir,
      fixtureData: {
        sources: [
          {
            id: 'zh-trusted',
            type: 'zh-guide',
            trustedPrimary: true,
            html: '<p>第二天 金色不倒翁橡果</p><p>位置：旧海码头旁边</p><p>家具泡泡：旧海入口附近</p>',
          },
          {
            id: 'competitor:single',
            type: 'en-guide',
            trustedPrimary: false,
            html: '<p>Day 3 Sky Blue Roly-Poly Acorn</p><p>Location: Near the Flower Field windmill.</p>',
          },
        ],
      },
    });
    assert.equal(report.autoPublishedTotal, 1);
    assert.equal(report.prCandidatesTotal, 1);
    assert.equal(report.hunts[0].autoPublishedDays[0].day, 2);
    assert.equal(report.hunts[0].autoPublishedDays[0].color, 'Golden');
    assert.equal(report.hunts[0].prCandidates[0].day, 3);
    assert.equal(report.hunts[0].prCandidates[0].color, 'Sky Blue');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});

test('auto-bootstrap detects a brand-new seasonal daily hunt announcement and builds valid 5-locale config', () => {
  const futureNews = {
    title: 'New Fashionwave: Starlight Carnival',
    date: Math.floor(Date.parse('2027-02-10T09:00:00Z') / 1000),
    contents: [
      '[p]Start Phase: February 14, 6:00 AM - March 28, 2027, 5:59 AM (Server Time)[/p]',
      '[p]How to Join: Reach D.G. Member Level 7 and complete "The Answer Lies Within".[/p]',
      '[p]\\[Treasure Hunt][/p]',
      '[p]During Starlight Carnival, 14 treasure hunt photo targets will unlock, one per day. Each day, find the Starry Lantern in that day\'s color and take a photo of it to spawn a reward bubble.[/p]',
    ].join(''),
  };
  const detected = detectDailyHuntFromAnnouncement(futureNews, []);
  assert.ok(detected);
  assert.equal(detected.eventSlug, 'starlight-carnival');
  assert.equal(detected.targetEntity, 'Starry Lantern');
  assert.equal(detected.slug, 'starry-lantern-locations');
  assert.equal(detected.total, 14);
  assert.equal(detected.startDate, '2027-02-14');
  assert.equal(detected.endDate, '2027-03-28');

  const cfg = buildHuntConfigObject(detected, '2027-02-15');
  assert.doesNotThrow(() => assertNoBlockedFields(cfg, 'starlight-carnival.json'));
  assert.equal(cfg.routes.length, 14);
  assert.equal(cfg.routes[0].status, 'unlocked_pending');
  assert.equal(cfg.routes[1].status, 'unlocked_pending');
  assert.equal(cfg.routes[2].status, 'scheduled');
  assert.deepEqual(Object.keys(cfg.locales).sort(), ['en', 'id', 'ja', 'pt-br', 'zh-tw']);

  const html = renderHuntPage(cfg, 'en', '2027-02-15');
  assert.match(html, /Starry Lantern Locations \(Days 1–14\)/);
  assert.match(html, /0\/14 Confirmed · 2\/14 Unlocked/);
});

