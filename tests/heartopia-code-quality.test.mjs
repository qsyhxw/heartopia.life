import test from 'node:test';
import assert from 'node:assert/strict';
import {
  checkPublication,
  earliestExpiry,
  extractCandidateSignals,
  extractExpiryHints,
  extractRewardSummary,
  mergeSignal,
  preferredReward,
  promotionDecision,
  shouldRetire,
  sourceIdentity
} from '../scripts/lib/heartopia-code-quality.mjs';
import { replaceJsonLdDates } from '../scripts/update-heartopia-codes.mjs';

const stopwords = new Set(['heartopia', 'codes', 'code', 'active', 'expired']);
const known = new Set();

test('counts independent domains instead of URLs', () => {
  assert.equal(sourceIdentity('https://www.example.com/a'), 'example.com');
  assert.equal(sourceIdentity('https://example.com/b'), 'example.com');
});

test('publishes a new code only when two independent active lists agree', () => {
  const one = extractCandidateSignals('<h2>Active codes</h2><p>fresh123 - rewards</p>', 'https://one.example/codes', known, stopwords);
  const two = extractCandidateSignals('<h2>Current Heartopia codes</h2><p>fresh123 - claim rewards</p>', 'https://two.example/codes', known, stopwords);
  const hit = mergeSignal(mergeSignal(null, one.get('fresh123')), two.get('fresh123'));
  assert.deepEqual(promotionDecision(hit), { publish: true, reason: 'two_independent_current_sources' });
});

test('does not publish single-source or active/expired conflicts', () => {
  const active = extractCandidateSignals('<h2>Active codes</h2><p>mixed123 - rewards</p>', 'https://one.example/codes', known, stopwords);
  const expired = extractCandidateSignals('<h2>Expired codes</h2><p>mixed123 - old reward</p>', 'https://two.example/codes', known, stopwords);
  const single = active.get('mixed123');
  const conflict = mergeSignal(mergeSignal(null, single), expired.get('mixed123'));
  assert.equal(promotionDecision(single).publish, false);
  assert.equal(promotionDecision(conflict).publish, false);
});

test('retires only on two-source expired consensus with no active signal', () => {
  const one = extractCandidateSignals('<h2>Expired codes</h2><p>oldcode123 - expired reward</p>', 'https://one.example/codes', known, stopwords);
  const two = extractCandidateSignals('<h2>Expired codes</h2><p>oldcode123 - expired reward</p>', 'https://two.example/codes', known, stopwords);
  const hit = mergeSignal(mergeSignal(null, one.get('oldcode123')), two.get('oldcode123'));
  assert.equal(shouldRetire(hit), true);
});

test('an official post can publish a code without a second tracker', () => {
  const official = extractCandidateSignals('<p>New Heartopia redeem code official123 — claim rewards now</p>', 'https://x.com/myheartopia/status/123', known, stopwords);
  assert.deepEqual(promotionDecision(official.get('official123')), { publish: true, reason: 'official_announcement' });
});

test('understands Japanese and Korean active/history sections', () => {
  const japanese = extractCandidateSignals('<h2>配布中のギフトコード</h2><p>fresh789</p><h2>過去のギフトコード</h2><p>oldcode789</p>', 'https://jp.example/codes', known, stopwords);
  const korean = extractCandidateSignals('<h3>사용 가능 (Active)</h3><p>fresh789</p><h3>만료된 코드 (Expired)</h3><p>oldcode789 Expired</p>', 'https://kr.example/codes', known, stopwords);
  assert.equal(japanese.get('fresh789').activeSources.size, 1);
  assert.equal(korean.get('fresh789').activeSources.size, 1);
  assert.equal(korean.get('oldcode789').expiredSources.size, 1);
  // 段落标题推断出的过期只是未定证据，不能单独否决；行内写明的过期才算数。
  assert.equal(japanese.get('oldcode789').expiredSources.size, 0);
  assert.equal(japanese.get('oldcode789').ambiguousSources.size, 1);
});

test('rejects reward fragments that resemble codes', () => {
  const hits = extractCandidateSignals('<h2>Active codes</h2><p>Eggsx10 2-Star valid123</p>', 'https://one.example/codes', known, stopwords);
  assert.equal(hits.has('eggsx10'), false);
  assert.equal(hits.has('2-star'), false);
  assert.equal(hits.has('valid123'), true);
});

test('a section heading alone cannot veto a code that another source lists as active', () => {
  const known = new Set(['fresh222']);
  const page = extractCandidateSignals('<h2>過去のギフトコード</h2><table><tr><td>fresh222</td></tr></table>', 'https://plus.example/codes', known, stopwords);
  const life = extractCandidateSignals('<h2>Active codes</h2><p>fresh222 - rewards</p>', 'https://life.example/codes', known, stopwords);
  const wiki = extractCandidateSignals('<h2>Current codes</h2><p>fresh222 - claim rewards</p>', 'https://wiki.example/codes', known, stopwords);
  const hit = mergeSignal(mergeSignal(mergeSignal(null, page.get('fresh222')), life.get('fresh222')), wiki.get('fresh222'));
  assert.equal(promotionDecision(hit).publish, true);
});

test('parses a stated deadline with a UTC offset into UTC', () => {
  const hints = extractExpiryHints('<tr><td>r2q7a4m9k3n6</td><td>Expires: 2026-12-03 10:59 (UTC-5)</td></tr>'.replace(/<[^>]+>/g, ' '));
  assert.deepEqual(hints.map((h) => h.iso), ['2026-12-03T15:59:00.000Z']);
});

test('parses a named-month deadline written after the code', () => {
  const hints = extractExpiryHints('Use the list below; r2q7a4m9k3n6 has a published December 3, 2026 deadline.');
  assert.deepEqual(hints.map((h) => h.iso), ['2026-12-03T23:59:00.000Z']);
});

test('ignores publish dates that have no deadline keyword', () => {
  assert.deepEqual(extractExpiryHints('Updated 2026-12-03 by the editors'), []);
});

test('assigns each date to the nearest code in a multi-code line', () => {
  const html = '<p>The Mid-Autumn code moonlike2609 expired on October 7, 2026 at 10:59 AM (UTC-5). r2q7a4m9k3n6 has a published December 3, 2026 deadline.</p>';
  const hits = extractCandidateSignals(html, 'https://plus.example/codes', new Set(), stopwords);
  assert.deepEqual([...hits.get('r2q7a4m9k3n6').expiryHints], ['2026-12-03T23:59:00.000Z']);
  assert.equal(hits.get('moonlike2609').expiryHints.size, 1);
});

test('earliest stated deadline wins across sources', () => {
  assert.equal(earliestExpiry({ expiryHints: new Set(['2026-12-31T23:59:00.000Z', '2026-12-03T15:59:00.000Z']) }), '2026-12-03T15:59:00.000Z');
});

const six = ['BESTWISH26', 'HATOWINTER', 'MANAGE1205', 'WHIMSY12', 'k4m7a2r9q6n3', 'letsgoall100'].map(code => ({ code }));

test('December incident: four of ten sources and all six codes withdrawn', () => {
  assert.throws(() => checkPublication(six, [], 4, 10, 7), /source coverage.*zero active codes.*bulk removal/);
});

test('source health uses both configured and last successful coverage', () => {
  assert.throws(() => checkPublication(six, six, 4, 10, 4), /source coverage/);
  assert.throws(() => checkPublication(six, six, 5, 10, 9), /source coverage/);
  checkPublication(six, six.slice(1), 6, 12, 9);
});

test('zero and bulk removals fail even when sources are healthy or new codes hide losses', () => {
  assert.throws(() => checkPublication(six.slice(0, 1), [], 10, 10, 10), /zero active/);
  assert.throws(() => checkPublication(six, [...six.slice(3), {code: 'new123'}], 10, 10, 10), /bulk removal/);
  assert.throws(() => checkPublication(six.slice(0, 4), six.slice(2), 10, 10, 10), /bulk removal/);
  checkPublication(six, six.map(x => ({code:x.code.toLowerCase()})), 10, 10, 10);
});

test('history dialog cannot confirm old codes as working', () => {
  const url = 'https://genzgamecode.com/games/heartopia/';
  const html = '<h2 id="all-codes-title">Working codes</h2><p>nova123</p><h2 id="redeem-title">Redeem</h2><p>old1234 Working</p>';
  assert.deepEqual([...extractCandidateSignals(html, url, known, stopwords).keys()], ['nova123']);
  assert.equal(extractCandidateSignals(html.replace('redeem-title', 'changed'), url, known, stopwords).size, 0);
});

test('partial outage blocks even one unsupported withdrawal but permits confirmed expiry', () => {
  const pending = [{ ...six[0], reason: 'insufficient_independent_evidence' }];
  assert.throws(() => checkPublication(six, six.slice(1), 9, 12, 9, pending), /partial outage/);
  checkPublication(six, six.slice(1), 9, 12, 9, []);
});

test('captures all-uppercase alphabetic event codes in active sections while blocking UI words', () => {
  const one = extractCandidateSignals('<h2>Active codes</h2><p>HAPPYHOUR — Expires 2027-01-31 15:59 UTC | SETTINGS MAILBOX</p>', 'https://one.example/codes', known, stopwords);
  const two = extractCandidateSignals('<h2>配布中のギフトコード</h2><tr><td>HAPPYHOUR</td><td>月の水晶×50</td></tr>', 'https://two.example/codes', known, stopwords);
  assert.equal(one.has('settings'), false);
  assert.equal(one.has('mailbox'), false);
  assert.equal(one.has('happyhour'), true);
  assert.deepEqual([...one.get('happyhour').expiryHints], ['2027-01-31T15:59:00.000Z']);
  const hit = mergeSignal(mergeSignal(null, one.get('happyhour')), two.get('happyhour'));
  assert.deepEqual(promotionDecision(hit), { publish: true, reason: 'two_independent_current_sources' });
});

test('strips page chrome, resets active section on unrelated headings, and blocks non-code noise', () => {
  const html = `
    <header><nav>EXPLORE REVIEWS ACCOUNT</nav></header>
    <main>
      <h2>Active codes</h2>
      <table>
        <tr><td>FULLHOUSE</td><td>Moonlight Crystal x10</td><td>January 31, 2027, 3:59 PM (UTC)</td></tr>
        <tr><td>q2r6k9n4a8m5</td><td>Gold x50000</td><td>February 5, 2027, at 10:59 AM (UTC-5)</td></tr>
      </table>
      <h2>How to redeem Heartopia codes</h2>
      <p>Open MY ACCOUNT and EXPLORE the menu.</p>
      <p>Action · GARENA INTERNATIONAL I</p>
      <p>Action · MOONTON</p>
      <p>Maono PD200W microphone review</p>
      <p>Anime Capture Codes [Update6]</p>
      <p>Copyright © 2026 Example | LINE @stone1126</p>
    </main>
    <footer><p>(C) 2026 HATOPEDIA</p></footer>
  `;
  const hits = extractCandidateSignals(html, 'https://tracker.example/codes', known, stopwords);
  assert.equal(hits.has('fullhouse'), true);
  assert.deepEqual([...hits.get('fullhouse').expiryHints], ['2027-01-31T15:59:00.000Z']);
  assert.equal(hits.has('q2r6k9n4a8m5'), true);
  assert.deepEqual([...hits.get('q2r6k9n4a8m5').expiryHints], ['2027-02-05T15:59:00.000Z']);
  for (const noise of ['explore', 'reviews', 'international', 'account', 'moonton', 'pd200w', 'update6', 'x50000', 'stone1126', 'hatopedia']) {
    assert.equal(hits.has(noise), false, `Expected ${noise} to be filtered out`);
  }
});

test('parses Japanese JST slash deadlines in table rows to UTC', () => {
  const html = '<h2>配布中のギフトコード</h2><table><tr><td>2027/02/01 00:59</td><td>FULLHOUSE</td><td>月の水晶×10</td></tr></table>';
  const hits = extractCandidateSignals(html, 'https://jp.example/giftcode/', known, stopwords);
  assert.equal(hits.has('fullhouse'), true);
  assert.deepEqual([...hits.get('fullhouse').expiryHints], ['2027-01-31T15:59:00.000Z']);
});

test('extracts normalized rewards from English and Japanese rows and prefers cross-source consensus', () => {
  const jp = extractCandidateSignals(
    '<h2>配布中のギフトコード</h2><table><tr><td>2027/02/01 00:59</td><td>BIGDEALS</td><td>月の水晶×20</td></tr></table>',
    'https://jp.example/giftcode/',
    known,
    stopwords
  );
  const en = extractCandidateSignals(
    '<h2>Active codes</h2><table><tr><td>BIGDEALS</td><td>Moonlight Crystal x20</td><td>January 31, 2027, 10:59 AM (UTC-5)</td></tr></table>',
    'https://en.example/codes/',
    known,
    stopwords
  );
  const merged = mergeSignal(mergeSignal(null, jp.get('bigdeals')), en.get('bigdeals'));
  assert.equal(preferredReward(merged), '20 Moonlight Crystals');
});

test('extracts compound rewards without duplicating overlapping item names and ignores multi-code lines', () => {
  assert.equal(
    extractRewardSummary('2027/02/01 00:59 HAPPYHOUR 月の水晶×50 コイン×50000 マーメイドの香水×3 マーメイドの魚寄せ装置×3 便利な修理箱×5 良質肥料×10'),
    '50 Moonlight Crystals, 50,000 Gold, 3 Mermaid Perfume, 3 Mermaid Fish Attractor, 5 Crafty Repair Kits, 10 Premium Fertilizer'
  );
  assert.equal(
    extractRewardSummary('q2r6k9n4a8m5 New Rewards:Wishing star 3, Repair Kit 3, Growth Booster 10 · until Feb 5, 2027'),
    '3 Wishing Stars, 3 Repair Kits, 10 Growth Boosters'
  );
  const multi = extractCandidateSignals(
    '<h2>Active codes</h2><p>BIGDEALS FULLHOUSE Moonlight Crystal x20</p>',
    'https://en.example/codes/',
    known,
    stopwords
  );
  assert.equal(preferredReward(multi.get('bigdeals')), null);
  assert.equal(preferredReward(multi.get('fullhouse')), null);
});

test('preserves multi-line rewards and deadlines split by <br> inside table cells', () => {
  const jp = extractCandidateSignals(
    '<h2>配布中のギフトコード</h2><table><tr><td>2027/01/31 11:00</td><td>LUCKY27RP9T</td><td>月の水晶 ×68<br>願い星 ×10<br>コイン ×6000</td></tr><tr><td>2027/01/31 11:00</td><td>ny2027happy</td><td>願い星 ×50<br>マーメイドの魚寄せ装置 ×3<br>肥料 ×3<br>鳥のエサ ×3<br>修理箱 ×3</td></tr></table>',
    'https://jp.example/giftcode/',
    known,
    stopwords
  );
  const en = extractCandidateSignals(
    '<h2>Active codes</h2><table><tr><td>LUCKY27RP9T</td><td>Moonlight Crystal x68<br>Wishing Star x10<br>Gold x6,000</td><td>January 31, 2027, 4:59 PM (UTC+1)</td></tr><tr><td>ny2027happy</td><td>Wishing Star x50<br>Mermaid Fish Attractor x3<br>Fertilizer x3<br>Bird Food x3<br>Repair Kit x3</td><td>January 31, 2027, 10:00 (UTC+8)</td></tr><tr><td>pumpkin2026</td><td>Pumpkin Seeds x10<br>Quality Fertilizer x10</td><td>Valid Until: November 30, 2026, 10:59 AM (UTC-5)</td></tr></table>',
    'https://en.example/codes/',
    known,
    stopwords
  );
  const lucky = mergeSignal(mergeSignal(null, jp.get('lucky27rp9t')), en.get('lucky27rp9t'));
  const ny = mergeSignal(mergeSignal(null, jp.get('ny2027happy')), en.get('ny2027happy'));
  assert.equal(preferredReward(lucky), '68 Moonlight Crystals, 10 Wishing Stars, 6,000 Gold');
  assert.equal(earliestExpiry(lucky), '2027-01-31T02:00:00.000Z');
  assert.equal(preferredReward(ny), '50 Wishing Stars, 3 Mermaid Fish Attractor, 3 Fertilizer, 3 Bird Food, 3 Repair Kits');
  assert.equal(earliestExpiry(ny), '2027-01-31T02:00:00.000Z');
  assert.deepEqual([...en.get('pumpkin2026').expiryHints], ['2026-11-30T15:59:00.000Z']);
});

test('refreshes FAQPage JSON-LD month heading and recovers from an empty code list', () => {
  const broken = JSON.stringify({
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: [{
      '@type': 'Question',
      name: 'Are there any new Heartopia codes for July 2026?',
      acceptedAnswer: {
        '@type': 'Answer',
        text: 'As of December 13, 2026, the newest codes to try first include .'
      }
    }]
  });
  const fixed = replaceJsonLdDates(broken, '2027-01-01', 'January 1, 2027', 'HOPE27RA9G, CHEER27PM4W');
  const parsed = JSON.parse(fixed);
  assert.equal(parsed.mainEntity[0].name, 'Are there any new Heartopia codes for January 2027?');
  assert.equal(
    parsed.mainEntity[0].acceptedAnswer.text,
    'As of January 1, 2027, the newest codes to try first include HOPE27RA9G, CHEER27PM4W.'
  );

  const updatedAgain = replaceJsonLdDates(fixed, '2027-02-02', 'February 2, 2027', 'FRESH2027');
  const reparsed = JSON.parse(updatedAgain);
  assert.equal(reparsed.mainEntity[0].name, 'Are there any new Heartopia codes for February 2027?');
  assert.equal(
    reparsed.mainEntity[0].acceptedAnswer.text,
    'As of February 2, 2027, the newest codes to try first include FRESH2027.'
  );
});
