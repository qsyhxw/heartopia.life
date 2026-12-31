import { decemberMailbox } from '../scripts/render-heartopia-events.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { statusForDatedEvent } from '../scripts/event-date-status.mjs';
import { fallbackEventsFromCatalog, findLocalEventArtwork, selectPublishableEvents } from '../scripts/event-publication-policy.mjs';

const root = path.resolve(import.meta.dirname, '..');
const detector = path.join(root, 'scripts', 'detect-heartopia-event-changes.mjs');
const discovery = path.join(root, 'scripts', 'discover-heartopia-event-sources.mjs');

test('missing new artwork defers only the new event and retries publication when ready', () => {
  const previous = [{ slug: 'known', localSlug: 'known', status: 'active' }];
  const events = [{ slug: 'known', status: 'archive' }, { slug: 'night-of-divination', status: 'upcoming' }];
  const deferred = selectPublishableEvents(events, previous, event => event.slug === 'known');
  assert.deepEqual(deferred.published, [events[0]]);
  assert.deepEqual(deferred.pending, [events[1]]);
  const ready = selectPublishableEvents(events, previous, () => true);
  assert.deepEqual(ready.published, events);
  assert.deepEqual(ready.pending, []);
});

test('existing missing artwork remains a publication error, including renamed slugs', () => {
  assert.throws(() => selectPublishableEvents(
    [{ slug: 'renamed', local: 'known' }], [{ slug: 'original', localSlug: 'known' }], () => false,
  ), /Published event lost local artwork/);
});

test('dated event status follows the verified event window', () => {
  const event = { status: 'upcoming', startDate: 'September 19, 2026', endDate: 'October 9, 2026' };
  assert.equal(statusForDatedEvent(event, new Date('2026-09-18T12:00:00Z')), 'upcoming');
  assert.equal(statusForDatedEvent(event, new Date('2026-09-29T12:00:00Z')), 'active');
  assert.equal(statusForDatedEvent(event, new Date('2026-10-10T12:00:00Z')), 'archive');
});

test('events without a complete date window keep their reviewed status', () => {
  const preview = { status: 'upcoming', startDate: 'September 23, 2026', endDate: '' };
  assert.equal(statusForDatedEvent(preview, new Date('2026-09-29T12:00:00Z')), 'upcoming');
});

test('every published event guide has local artwork', () => {
  const events = JSON.parse(fs.readFileSync(path.join(root, 'data', 'heartopia-events.json'), 'utf8')).events;
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'data', 'heartopia-event-images.json'), 'utf8'));
  const aliases = {
    'my-little-pony': 'my-little-pony-collaboration',
    'winter-frost-season': 'winter-2026',
    'sanrio-characters': 'sanrio-characters-collaboration',
    'frostspore-butterflies': 'winter-2026',
  };
  const missing = events.filter((event) => {
    const slug = aliases[event.slug] || event.localSlug || event.slug;
    return !findLocalEventArtwork(root, { ...event, localSlug: slug }, manifest);
  }).map((event) => event.slug);
  assert.deepEqual(missing, []);
});

test('public event image manifest omits blocked source-page fields', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'data', 'heartopia-event-images.json'), 'utf8'));
  for (const [slug, image] of Object.entries(manifest.images || {})) {
    assert.equal(Object.hasOwn(image, 'sourceUrl'), false, `${slug} exposes sourceUrl`);
    assert.equal(Object.hasOwn(image, 'source'), false, `${slug} exposes source`);
    assert.equal(Object.hasOwn(image, 'imageUrl'), false, `${slug} exposes imageUrl`);
  }
});

test('public event catalog omits blocked crawler-source fields', () => {
  const catalog = JSON.parse(fs.readFileSync(path.join(root, 'data', 'heartopia-events.json'), 'utf8'));
  for (const event of catalog.events || []) {
    assert.equal(Object.hasOwn(event, 'sourceUrl'), false, `${event.slug} exposes sourceUrl`);
    assert.equal(Object.hasOwn(event, 'source'), false, `${event.slug} exposes source`);
    assert.equal(Object.hasOwn(event, 'imageUrl'), false, `${event.slug} exposes imageUrl`);
  }
});

test('official Steam RSS extracts an internal event candidate and artwork', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'heartopia-steam-event-'));
  const fixture = path.join(temp, 'steam.xml');
  fs.writeFileSync(fixture, `<?xml version="1.0"?><rss><channel><item>
    <title>Flash Update on September 2 (UTC-5)</title>
    <description><![CDATA[<p>A new round of Party Festival will be available from September 19, 06:00 to October 9, 05:59 (Server Time).</p>]]></description>
    <link><![CDATA[https://store.steampowered.com/news/app/4025700/view/123]]></link>
    <pubDate>Wed, 02 Sep 2026 08:00:02 +0000</pubDate>
    <enclosure url="https://clan.fastly.steamstatic.com/images/1/party.jpg" type="image/jpeg" />
  </item></channel></rss>`);
  const result = spawnSync(process.execPath, [discovery, '--parse-steam-fixture', fixture], { cwd: root, encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  const parsed = JSON.parse(result.stdout);
  assert.equal(parsed.candidates[0].title, 'Party Festival');
  assert.equal(parsed.candidates[0].slug, 'party-festival-september-2026');
  assert.equal(parsed.candidates[0].endDate, 'October 9, 2026');
  assert.match(parsed.candidates[0].imageUrl, /party\.jpg$/);
  fs.rmSync(temp, { recursive: true, force: true });
});

test('official X mirror extracts Burger Bliss dates and original image', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'heartopia-x-event-'));
  const fixture = path.join(temp, 'tweet.json');
  fs.writeFileSync(fixture, JSON.stringify({ tweet: {
    url: 'https://x.com/MyHeartopia/status/123',
    text: '🍔 "Burger Bliss" Event Coming Soon!\n\nEvent Period\nSeptember 19, 6:00 AM - October 12, 5:59 AM (Server Time)',
    created_at: 'Sat Sep 12 09:00:11 +0000 2026',
    author: { screen_name: 'MyHeartopia' },
    media: { photos: [{ url: 'https://pbs.twimg.com/media/example.jpg?name=orig' }] },
  } }));
  const result = spawnSync(process.execPath, [discovery, '--parse-fx-fixture', fixture], { cwd: root, encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  const parsed = JSON.parse(result.stdout);
  assert.equal(parsed.candidates[0].title, 'Burger Bliss');
  assert.equal(parsed.candidates[0].startDate, 'September 19, 2026');
  assert.equal(parsed.candidates[0].imageUrl, 'https://pbs.twimg.com/media/example.jpg?name=orig');
  fs.rmSync(temp, { recursive: true, force: true });
});

test('event source parser accepts the reader markdown fallback', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'heartopia-event-source-'));
  const fixture = path.join(temp, 'events.md');
  fs.writeFileSync(fixture, [
    '[![Image 2: New Collaboration](https://example.com/new.webp) Active Now Collaboration Aug 1 → Aug 20, 2026 ## New Collaboration View Details](http://www.heartodex.com/en/events/new-collaboration)',
    '[![Image 3: Older Event](https://example.com/old.webp) 2026 Past Event ### Older Event Jul 1 – Jul 8](http://www.heartodex.com/en/events/older-event)',
  ].join('\n'));
  const syncScript = path.join(root, 'scripts', 'sync-heartodex-events.mjs');
  const result = spawnSync(process.execPath, [syncScript, '--parse-fixture', fixture], {
    cwd: root,
    encoding: 'utf8',
  });
  assert.equal(result.status, 0, result.stderr);
  const events = JSON.parse(result.stdout);
  assert.equal(events.length, 2);
  assert.equal(events[0].status, 'active');
  assert.equal(events[0].type, 'Collaboration');
  assert.equal(events[1].status, 'archive');
  fs.rmSync(temp, { recursive: true, force: true });
});

test('event detector alerts only for new active or upcoming events', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'heartopia-event-monitor-'));
  const before = path.join(temp, 'before.json');
  const after = path.join(temp, 'after.json');
  fs.writeFileSync(before, JSON.stringify({
    events: [{ slug: 'known', localSlug: 'known', name: 'Known', status: 'upcoming' }],
  }));
  fs.writeFileSync(after, JSON.stringify({
    events: [
      { slug: 'known', localSlug: 'known', name: 'Known', status: 'active' },
      { slug: 'new', localSlug: 'new', name: 'New Event', status: 'upcoming' },
      { slug: 'archive', localSlug: 'archive', name: 'Old Archive', status: 'archive' },
    ],
  }));

  const result = spawnSync(process.execPath, [detector, '--before', before, '--after', after], {
    cwd: root,
    env: { ...process.env, HEARTOPIA_SYNC_DIR: temp },
    encoding: 'utf8',
  });
  assert.equal(result.status, 0, result.stderr);
  const report = JSON.parse(fs.readFileSync(path.join(temp, 'event-alert.json'), 'utf8'));
  assert.deepEqual(report.newEvents.map((event) => event.name), ['New Event']);
  assert.equal(report.changedEvents.length, 2);
  assert.equal(report.changedEvents[0].changes[0].field, 'status');
  assert.equal(report.changedEvents[1].changes[0].field, 'catalog');
  fs.rmSync(temp, { recursive: true, force: true });
});

test('remote event listing failure falls back to existing catalog baseline', () => {
  const fallback = fallbackEventsFromCatalog([
    {
      slug: 'whimsy-business-wave',
      localSlug: 'whimsy-business-wave',
      name: 'Whimsy Business Wave',
      status: 'upcoming',
      type: 'Fashionwave',
      startDate: 'December 12, 2026',
      endDate: 'January 30, 2027',
      dateLabel: 'Prep: Dec 12–19 · Start: Dec 19, 2026 – Jan 30, 2027 (Server Time)',
      officialUrl: 'https://store.steampowered.com/news/app/4025700/view/667257940512604217',
      officialImageUrl: 'https://clan.fastly.steamstatic.com/images/45812445/a958ec3bd90e42b7f58e635ce26b8ee671c05860.jpg',
      officialVerified: true,
    },
  ], 'Reader fallback 401 Unauthorized');
  assert.equal(fallback.length, 1);
  assert.equal(fallback[0].local, 'whimsy-business-wave');
  assert.equal(fallback[0].date, 'Prep: Dec 12–19 · Start: Dec 19, 2026 – Jan 30, 2027 (Server Time)');
  assert.equal(fallback[0].officialVerified, true);
  assert.throws(
    () => fallbackEventsFromCatalog([], 'Reader fallback 401 Unauthorized'),
    /no local baseline/,
  );
});

test('December compensation messages expire independently at 17:00 UTC-5', () => {
  assert.match(decemberMailbox(Date.parse('2026-12-12T21:59:59Z')), /Camouflage Bushes/);
  const remaining = decemberMailbox(Date.parse('2026-12-12T22:00:00Z'));
  assert.doesNotMatch(remaining, /Camouflage Bushes/);
  assert.match(remaining, /10 Wishing Stars/);
  assert.equal(decemberMailbox(Date.parse('2026-12-13T22:00:00Z')), '');
  const dec16 = decemberMailbox(Date.parse('2026-12-17T00:00:00Z'));
  assert.match(dec16, /December 19, 2026 at 17:00/);
  assert.match(dec16, /5 Wishing Stars/);
  assert.equal(decemberMailbox(Date.parse('2026-12-19T22:00:00Z')), '');
  const dec30 = decemberMailbox(Date.parse('2026-12-31T00:00:00Z'));
  assert.match(dec30, /January 2, 2027 at 17:00 UTC−5/);
  assert.match(dec30, /8,000 Gold and 5 Wishing Stars/);
  assert.match(dec30, /Rolling Snowball/);
  assert.equal(decemberMailbox(Date.parse('2027-01-02T22:00:00Z')), '');
});

test('official website revision fingerprint ignores build timestamps but catches asset updates', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'heartopia-revision-'));
  const baseHtml = (buildDate, ogImage) => `<!doctype html><html><head>
    <!-- Build by Rocket V4.0.1, Date: ${buildDate} -->
    <title>Heartopia | A Relaxing Slow-life Simulation</title>
    <meta property="og:image" content="${ogImage}">
    <script src="https://poster.xd.com/_nuxt/4.0.1/entry.bL2sWrZ.js"></script>
  </head><body><script>window.__DATA__={updatedAt:${Date.now()}};</script></body></html>`;
  const runRevision = (name, html) => {
    const file = path.join(temp, name);
    fs.writeFileSync(file, html);
    const result = spawnSync(process.execPath, [discovery, '--parse-revision-fixture', file], { cwd: root, encoding: 'utf8' });
    assert.equal(result.status, 0, result.stderr);
    return JSON.parse(result.stdout);
  };
  const first = runRevision('a.html', baseHtml('12/19/2026, 09:00:00', 'https://website.xdcdn.net/poster/45213/image/Fh2X5Ny9.png'));
  const rebuilt = runRevision('b.html', baseHtml('12/20/2026, 09:59:03', 'https://website.xdcdn.net/poster/45213/image/Fh2X5Ny9.png'));
  const updated = runRevision('c.html', baseHtml('12/20/2026, 09:59:03', 'https://website.xdcdn.net/poster/45213/image/NewBanner2026.png'));
  assert.equal(first.id, rebuilt.id);
  assert.notEqual(first.id, updated.id);
  assert.equal(first.signalType, 'source-update');
  fs.rmSync(temp, { recursive: true, force: true });
});
