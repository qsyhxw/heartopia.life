import fs from 'node:fs';
import path from 'node:path';
import { assertNoBlockedFields, buildAllDailyHunts, effectiveStatus } from './build-daily-hunts.mjs';

const root = path.resolve(import.meta.dirname, '..');
const huntsDir = path.join(root, 'data', 'daily-hunts');
const termsPath = path.join(root, 'scripts', 'config', 'daily-hunt-terms.json');
const sourcesPath = path.join(root, 'scripts', 'config', 'daily-hunt-sources.json');

const TERMS = JSON.parse(fs.readFileSync(termsPath, 'utf8'));
const SOURCES_CFG = fs.existsSync(sourcesPath)
  ? JSON.parse(fs.readFileSync(sourcesPath, 'utf8'))
  : { competitorWatchConfig: 'config/competitor-watch.json', hunts: {} };

const decodeHtml = (value) => String(value || '')
  .replace(/&nbsp;/gi, ' ')
  .replace(/&amp;/gi, '&')
  .replace(/&quot;/gi, '"')
  .replace(/&#39;|&apos;/gi, "'")
  .replace(/&#x([0-9a-f]+);/gi, (_, hex) => String.fromCodePoint(Number.parseInt(hex, 16)))
  .replace(/&#(\d+);/g, (_, num) => String.fromCodePoint(Number(num)));

export function htmlToLines(html) {
  return decodeHtml(html)
    .replace(/<script\b[\s\S]*?<\/script>/gi, '\n')
    .replace(/<style\b[\s\S]*?<\/style>/gi, '\n')
    .replace(/<br\s*\/?\s*>/gi, '\n')
    .replace(/<\/(?:p|div|li|h[1-6]|tr|article|section)>/gi, '\n')
    .replace(/<[^>]+>/g, ' ')
    .replace(/[ \t]+/g, ' ')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
}

export function resolveColor(raw) {
  const text = String(raw || '').trim();
  if (!text) return '';
  for (const en of TERMS.enColors || []) {
    if (new RegExp(`\\b${en.replace('-', '[- ]')}\\b`, 'i').test(text)) {
      return en === 'Gold' ? 'Golden' : en === 'Grey' ? 'Gray' : en;
    }
  }
  const compact = text.replace(/\s+/g, '');
  const sortedZh = Object.entries(TERMS.colors || {}).sort((a, b) => b[0].length - a[0].length);
  for (const [zh, en] of sortedZh) {
    if (compact.includes(zh)) return en;
  }
  return '';
}

export function translateZhFact(raw) {
  let text = String(raw || '').trim();
  if (!text) return { text: '', unknownTokens: [] };

  const picked = { area: [], landmark: [], position: [] };
  const consumeGroup = (items, bucket) => {
    const sorted = [...(items || [])].sort(
      (a, b) => Math.max(...b.patterns.map((p) => p.length)) - Math.max(...a.patterns.map((p) => p.length)),
    );
    for (const item of sorted) {
      for (const pat of item.patterns) {
        if (text.includes(pat)) {
          if (!picked[bucket].includes(item.value)) picked[bucket].push(item.value);
          text = text.split(pat).join(' ');
        }
      }
    }
  };

  consumeGroup(TERMS.areas, 'area');
  consumeGroup(TERMS.landmarks, 'landmark');
  consumeGroup(TERMS.positions, 'position');

  for (const ig of TERMS.ignored || []) {
    text = text.split(ig).join(' ');
  }
  const unknownTokens = (text.match(/[\u3400-\u9fff]{1,12}/g) || []).filter(Boolean);

  const parts = [];
  if (picked.area.length) parts.push(`Area: ${picked.area.join(', ')}`);
  if (picked.landmark.length) parts.push(`Landmark: ${picked.landmark.join(', ')}`);
  if (picked.position.length) parts.push(`Position: ${picked.position.join(', ')}`);

  return {
    text: parts.length ? `${parts.join('; ')}.` : '',
    unknownTokens,
  };
}

function normalizeEnFact(raw) {
  const cleaned = String(raw || '')
    .replace(/\s+/g, ' ')
    .replace(/^(?:location|where|spot|bubble|reward bubble)\s*[:\-–]\s*/i, '')
    .trim();
  if (!cleaned || cleaned.length < 4) return '';
  // Keep only concise factual landmark clause (max 140 chars), never long narrative paragraphs.
  const firstSentence = cleaned.split(/(?<=[.!?])\s+/)[0].slice(0, 140).trim();
  return /[.!?]$/.test(firstSentence) ? firstSentence : `${firstSentence}.`;
}

export function parseZhDailyHuntEntries(html, huntCfg = {}) {
  const lines = htmlToLines(html);
  const entities = huntCfg.zhEntityKeywords || ['不倒翁橡果'];
  const entityRe = new RegExp(`(${entities.map((e) => e.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`);
  const entries = [];
  const seenDays = new Set();

  const cnNumMap = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };
  const parseCnDay = (rawNum) => {
    if (/^\d+$/.test(rawNum)) return Number(rawNum);
    if (rawNum === '十') return 10;
    if (rawNum.startsWith('十')) return 10 + (cnNumMap[rawNum[1]] || 0);
    return cnNumMap[rawNum] || 0;
  };

  for (let i = 0; i < lines.length; i += 1) {
    const dayHit = lines[i].match(/(?:第\s*([一二三四五六七八九十\d]{1,2})\s*天|Day\s*(\d{1,2}))/i);
    if (!dayHit) continue;
    const day = parseCnDay(dayHit[1] || dayHit[2]);
    if (!day || day < 1 || day > 30 || seenDays.has(day)) continue;

    const block = lines.slice(i, Math.min(lines.length, i + 7));
    const joined = block.join(' ');
    if (!entityRe.test(joined) && !/位置|泡泡/.test(joined)) continue;

    let color = resolveColor(lines[i]);
    let rawLoc = '';
    let rawBubble = '';

    for (let j = 0; j < block.length; j += 1) {
      if (j > 0 && /(?:第\s*[一二三四五六七八九十\d]{1,2}\s*天|Day\s*\d{1,2})/i.test(block[j])) break;
      if (!color) color = resolveColor(block[j]);
      const locM = block[j].match(/(?:位置|地點|地点|座標|坐标)[：:]\s*(.+)$/);
      if (locM && !rawLoc) rawLoc = locM[1].trim();
      const bubM = block[j].match(/(?:家具泡泡|獎勵泡泡|奖励泡泡|泡泡)[：:]\s*(.+)$/);
      if (bubM && !rawBubble) rawBubble = bubM[1].trim();
    }

    if (!rawLoc) continue;
    const locT = translateZhFact(rawLoc);
    const bubT = translateZhFact(rawBubble);
    if (!locT.text) continue;

    seenDays.add(day);
    entries.push({
      day,
      color: color || '',
      location: locT.text,
      rewardBubble: bubT.text || 'Spawns near the target landmark after snapping a valid camera photo.',
      unknownTokens: [...new Set([...locT.unknownTokens, ...bubT.unknownTokens])],
      hasExplicitBubble: Boolean(bubT.text),
    });
  }
  return entries.sort((a, b) => a.day - b.day);
}

export function parseEnDailyHuntEntries(html, huntCfg = {}) {
  const lines = htmlToLines(html);
  const enKw = (huntCfg.enEntityKeywords || ['acorn']).map((k) => k.toLowerCase());
  const entries = [];
  const seenDays = new Set();

  for (let i = 0; i < lines.length; i += 1) {
    const dayHit = lines[i].match(/\bDay\s+(\d{1,2})\b/i);
    if (!dayHit) continue;
    const day = Number(dayHit[1]);
    if (!day || day < 1 || day > 30 || seenDays.has(day)) continue;

    const block = [];
    for (let j = i; j < Math.min(lines.length, i + 7); j += 1) {
      if (j > i && /\bDay\s+\d{1,2}\b/i.test(lines[j])) break;
      block.push(lines[j]);
    }
    const joinedLow = block.join(' ').toLowerCase();
    if (!enKw.some((k) => joinedLow.includes(k)) && !/location|bubble|landmark/.test(joinedLow)) continue;

    let color = '';
    let location = '';
    let rewardBubble = '';

    for (const ln of block) {
      if (!color) color = resolveColor(ln);
      const locM = ln.match(/(?:Acorn\s+Location|Location|Spot|Where)\s*[:\-–]\s*(.+)$/i);
      if (locM && !location) location = normalizeEnFact(locM[1]);
      const bubM = ln.match(/(?:Reward\s+Bubble|Furniture\s+Bubble|Bubble)\s*[:\-–]\s*(.+)$/i);
      if (bubM && !rewardBubble) rewardBubble = normalizeEnFact(bubM[1]);
    }

    if (!location) continue;
    seenDays.add(day);
    entries.push({
      day,
      color: color || '',
      location,
      rewardBubble: rewardBubble || 'Spawns near the target landmark after snapping a valid camera photo.',
      unknownTokens: [],
      hasExplicitBubble: Boolean(rewardBubble),
    });
  }
  return entries.sort((a, b) => a.day - b.day);
}

function factTokens(text) {
  const stop = new Set(['the', 'and', 'near', 'area', 'landmark', 'position', 'from', 'with', 'after', 'that', 'this', 'side', 'spawns', 'photo', 'valid', 'camera', 'target']);
  return new Set(
    String(text || '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, ' ')
      .split(' ')
      .filter((t) => t.length >= 3 && !stop.has(t)),
  );
}

export function reconcileDayCandidates(day, candidates, existingRoute, targetEntity) {
  if (existingRoute?.status === 'verified' && existingRoute?.location) {
    return { action: 'keep_verified', reason: 'already verified locally', chosen: null };
  }
  if (!candidates.length) {
    return { action: 'pending', reason: 'no structured candidate found yet', chosen: null };
  }

  // Case 1: Trusted primary source with strict zero-unknown-token dictionary match (Plan 1)
  const strictTrusted = candidates.find(
    (c) => c.trustedPrimary && c.color && c.location && c.hasExplicitBubble && (c.unknownTokens || []).length === 0,
  );
  if (strictTrusted) {
    return {
      action: 'auto_publish',
      reason: `trusted primary source (${strictTrusted.sourceId}) passed strict term check`,
      chosen: {
        name: `${strictTrusted.color} ${targetEntity}`,
        color: strictTrusted.color,
        location: strictTrusted.location,
        rewardBubble: strictTrusted.rewardBubble,
      },
    };
  }

  // Case 2: Multi-source cross-verification (Plan 2): >= 2 independent sources agree on color + landmark tokens
  const uniqueSources = [...new Map(candidates.map((c) => [c.sourceId, c])).values()];
  if (uniqueSources.length >= 2) {
    for (let i = 0; i < uniqueSources.length; i += 1) {
      for (let j = i + 1; j < uniqueSources.length; j += 1) {
        const a = uniqueSources[i];
        const b = uniqueSources[j];
        const colorsMatch = a.color && b.color && a.color.toLowerCase() === b.color.toLowerCase();
        const overlap = [...factTokens(a.location)].filter((t) => factTokens(b.location).has(t));
        const cleanTerms = (a.unknownTokens || []).length === 0 && (b.unknownTokens || []).length === 0;
        if (colorsMatch && overlap.length >= 1 && cleanTerms) {
          const preferred = a.hasExplicitBubble ? a : b;
          return {
            action: 'auto_publish',
            reason: `multi-source consensus (${a.sourceId} + ${b.sourceId}; shared landmarks: ${overlap.join(', ')})`,
            chosen: {
              name: `${preferred.color} ${targetEntity}`,
              color: preferred.color,
              location: preferred.location,
              rewardBubble: preferred.rewardBubble,
            },
          };
        }
      }
    }
  }

  // Case 3: Single source or partial mismatch / new terms -> open review PR for 1-click merge
  const best = [...uniqueSources].sort(
    (a, b) => Number(Boolean(b.color)) - Number(Boolean(a.color))
      || Number(b.hasExplicitBubble) - Number(a.hasExplicitBubble)
      || (a.unknownTokens?.length || 0) - (b.unknownTokens?.length || 0),
  )[0];

  const colorLabel = best.color || 'Unconfirmed Color';
  const reasonParts = [];
  if (uniqueSources.length < 2) reasonParts.push(`single source (${best.sourceId})`);
  else reasonParts.push('multi-source discrepancy requires review');
  if ((best.unknownTokens || []).length) reasonParts.push(`new terms: ${best.unknownTokens.join(', ')}`);

  return {
    action: 'open_pr',
    reason: reasonParts.join('; '),
    chosen: {
      name: best.color ? `${best.color} ${targetEntity}` : `Day ${day} ${targetEntity}`,
      color: colorLabel,
      location: best.location,
      rewardBubble: best.rewardBubble,
    },
    candidates: uniqueSources.map((c) => ({
      sourceId: c.sourceId,
      color: c.color,
      location: c.location,
      rewardBubble: c.rewardBubble,
      unknownTokens: c.unknownTokens || [],
    })),
  };
}

export function advanceHuntStatuses(hunt, todayIso) {
  const updated = structuredClone(hunt);
  const newlyUnlocked = [];
  const pendingDays = [];
  for (const route of updated.routes || []) {
    const next = effectiveStatus(route, todayIso);
    if (route.status === 'scheduled' && next === 'unlocked_pending') {
      route.status = 'unlocked_pending';
      if (/^Unlocks /i.test(route.color || '')) route.color = 'Pending verification';
      newlyUnlocked.push(route.day);
    }
    if (next === 'unlocked_pending') pendingDays.push({ day: route.day, unlockDate: route.unlockDate, name: route.name });
  }
  if (newlyUnlocked.length) updated.updatedAt = todayIso;
  return { hunt: updated, newlyUnlocked, pendingDays };
}

async function fetchText(url, timeoutMs = 15000) {
  const res = await fetch(url, {
    headers: { 'user-agent': 'HeartopiaLifeDailyHuntSync/1.0 (+https://heartopia.life/)', accept: 'text/html,application/xml,text/xml,*/*' },
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.text();
}

async function discoverCompetitorPages(huntSourceCfg) {
  const discovered = [];
  const kw = (huntSourceCfg.competitorUrlKeywords || []).map((k) => k.toLowerCase());
  if (!kw.length) return discovered;

  const compPath = path.join(root, SOURCES_CFG.competitorWatchConfig || 'config/competitor-watch.json');
  if (!fs.existsSync(compPath)) return discovered;
  const compCfg = JSON.parse(fs.readFileSync(compPath, 'utf8'));

  for (const comp of compCfg.competitors || []) {
    try {
      const xml = await fetchText(comp.sitemap, 12000);
      const locs = [...xml.matchAll(/<loc>([^<]+)<\/loc>/gi)].map((m) => m[1].trim());
      const hits = locs.filter((u) => {
        const low = u.toLowerCase();
        return kw.some((k) => low.includes(k));
      });
      for (const u of hits.slice(0, 3)) {
        discovered.push({ id: `competitor:${comp.name}`, url: u, type: 'en-guide', trustedPrimary: false });
      }
    } catch {
      // Non-fatal: single competitor failure does not block sync.
    }
  }
  return discovered;
}

async function collectCandidatesForHunt(hunt, huntSourceCfg, offline, fixtureData) {
  const byDay = new Map();
  const push = (entry, sourceMeta) => {
    if (!byDay.has(entry.day)) byDay.set(entry.day, []);
    byDay.get(entry.day).push({ ...entry, sourceId: sourceMeta.id, trustedPrimary: Boolean(sourceMeta.trustedPrimary) });
  };

  if (fixtureData) {
    for (const src of fixtureData.sources || []) {
      const parsed = src.type === 'zh-guide'
        ? parseZhDailyHuntEntries(src.html, huntSourceCfg)
        : parseEnDailyHuntEntries(src.html, huntSourceCfg);
      for (const entry of parsed) push(entry, src);
    }
    return byDay;
  }

  if (offline) return byDay;

  const sources = [
    ...(huntSourceCfg.trustedSources || []),
    ...(await discoverCompetitorPages(huntSourceCfg)),
  ];

  for (const src of sources) {
    try {
      const html = await fetchText(src.url, 15000);
      const parsed = src.type === 'zh-guide'
        ? parseZhDailyHuntEntries(html, huntSourceCfg)
        : parseEnDailyHuntEntries(html, huntSourceCfg);
      for (const entry of parsed) push(entry, src);
    } catch {
      // Non-fatal: continue with remaining sources.
    }
  }
  return byDay;
}

export async function syncAllDailyHunts({
  todayIso = new Date().toISOString().slice(0, 10),
  checkOnly = false,
  applyPrDrafts = false,
  offline = false,
  fixtureData = null,
  huntsDir: customHuntsDir = huntsDir,
} = {}) {
  const report = {
    checkedAt: todayIso,
    autoPublishedTotal: 0,
    prCandidatesTotal: 0,
    newlyUnlockedTotal: 0,
    pendingTotal: 0,
    hunts: [],
  };
  if (!fs.existsSync(customHuntsDir)) return report;

  for (const file of fs.readdirSync(customHuntsDir).filter((f) => f.endsWith('.json')).sort()) {
    const abs = path.join(customHuntsDir, file);
    const original = JSON.parse(fs.readFileSync(abs, 'utf8'));
    assertNoBlockedFields(original, `data/daily-hunts/${file}`);

    const activeWindow = (!original.startDate || todayIso >= original.startDate)
      && (!original.endDate || todayIso <= original.endDate);
    if (!activeWindow && !fixtureData) continue;

    const { hunt, newlyUnlocked } = advanceHuntStatuses(original, todayIso);
    const huntSourceCfg = SOURCES_CFG.hunts?.[hunt.id] || {};
    const candidatesByDay = await collectCandidatesForHunt(hunt, huntSourceCfg, offline, fixtureData);

    const autoPublishedDays = [];
    const prCandidates = [];
    const pendingDays = [];

    for (const route of hunt.routes || []) {
      const st = effectiveStatus(route, todayIso);
      if (st === 'scheduled') continue;
      if (st === 'verified') continue;

      const decision = reconcileDayCandidates(route.day, candidatesByDay.get(route.day) || [], route, hunt.targetEntity);
      if (decision.action === 'auto_publish') {
        route.name = decision.chosen.name;
        route.color = decision.chosen.color;
        route.location = decision.chosen.location;
        route.rewardBubble = decision.chosen.rewardBubble;
        route.status = 'verified';
        hunt.updatedAt = todayIso;
        autoPublishedDays.push({ day: route.day, ...decision.chosen, reason: decision.reason });
      } else if (decision.action === 'open_pr') {
        if (applyPrDrafts) {
          route.name = decision.chosen.name;
          route.color = decision.chosen.color;
          route.location = decision.chosen.location;
          route.rewardBubble = decision.chosen.rewardBubble;
          route.status = 'verified';
          hunt.updatedAt = todayIso;
        } else {
          pendingDays.push({ day: route.day, unlockDate: route.unlockDate, name: route.name });
        }
        prCandidates.push({ day: route.day, ...decision.chosen, reason: decision.reason, candidates: decision.candidates });
      } else {
        pendingDays.push({ day: route.day, unlockDate: route.unlockDate, name: route.name });
      }
    }

    const changed = JSON.stringify(original) !== JSON.stringify(hunt);
    if (changed && !checkOnly) {
      fs.writeFileSync(abs, `${JSON.stringify(hunt, null, 2)}\n`, 'utf8');
    }

    report.autoPublishedTotal += autoPublishedDays.length;
    report.prCandidatesTotal += prCandidates.length;
    report.newlyUnlockedTotal += newlyUnlocked.length;
    report.pendingTotal += pendingDays.length;

    report.hunts.push({
      id: hunt.id,
      eventSlug: hunt.eventSlug,
      slug: hunt.slug,
      targetEntity: hunt.targetEntity,
      newlyUnlocked,
      autoPublishedDays,
      prCandidates,
      pendingDays,
      dataUpdated: changed && !checkOnly,
    });
  }

  const rendered = buildAllDailyHunts({ todayIso, dryRun: checkOnly, huntsDir: customHuntsDir });
  report.renderedPages = rendered.length;
  return report;
}

async function main() {
  const checkOnly = process.argv.includes('--check');
  const applyPrDrafts = process.argv.includes('--apply-pr-drafts');
  const offline = process.argv.includes('--offline');
  const asOfIdx = process.argv.indexOf('--as-of');
  const todayIso = asOfIdx >= 0 && process.argv[asOfIdx + 1]
    ? process.argv[asOfIdx + 1]
    : new Date().toISOString().slice(0, 10);
  const fixIdx = process.argv.indexOf('--fixture');
  const fixtureData = fixIdx >= 0 && process.argv[fixIdx + 1]
    ? JSON.parse(fs.readFileSync(path.resolve(process.argv[fixIdx + 1]), 'utf8'))
    : null;

  const report = await syncAllDailyHunts({ todayIso, checkOnly, applyPrDrafts, offline, fixtureData });

  const syncDir = process.env.HEARTOPIA_SYNC_DIR || '';
  if (syncDir) {
    fs.mkdirSync(syncDir, { recursive: true });
    const outPath = path.join(syncDir, 'daily-hunts-report.json');
    fs.writeFileSync(outPath, `${JSON.stringify(report, null, 2)}\n`, 'utf8');
    if (process.env.GITHUB_OUTPUT) {
      fs.appendFileSync(
        process.env.GITHUB_OUTPUT,
        `report_file=${outPath}\nnewly_unlocked=${report.newlyUnlockedTotal}\nauto_published=${report.autoPublishedTotal}\npr_candidates=${report.prCandidatesTotal}\npending_count=${report.pendingTotal}\n`,
      );
    }
  }

  console.log(JSON.stringify(report, null, 2));
}

if (process.argv[1] && path.resolve(process.argv[1]) === import.meta.filename) {
  main().catch((err) => {
    console.error(err);
    process.exitCode = 1;
  });
}
