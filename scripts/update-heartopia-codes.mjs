import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  checkPublication,
  earliestExpiry,
  extractCandidateSignals,
  isPastExpiry,
  mergeSignal,
  normalizeCode,
  preferredReward,
  promotionDecision,
  shouldRetire,
  sourceIdentity,
  sourceRole
} from './lib/heartopia-code-quality.mjs';

const root = process.cwd();
const dataPath = path.join(root, 'data', 'heartopia-codes.json');
const pagePath = path.join(root, 'codes', 'index.html');
const sitemapPath = path.join(root, 'sitemap.xml');
const args = new Set(process.argv.slice(2));
const renderOnly = args.has('--render-only');
const dryRun = args.has('--dry-run');

const USER_AGENT = 'HeartopiaLifeCodeBot/1.0 (+https://heartopia.life/codes/)';
const STOPWORDS = new Set([
  'heartopia', 'codes', 'code', 'redeem', 'reward', 'rewards', 'active', 'expired', 'expires',
  'updated', 'update', 'guide', 'guides', 'gaming', 'android', 'iphone', 'mobile', 'steam',
  'polygon', 'eurogamer', 'pockettactics', 'features', 'official', 'discord', 'facebook',
  'twitter', 'youtube', 'google', 'privacy', 'contact', 'newsletter', 'comments', 'article',
  'january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september',
  'october', 'november', 'december', 'heartopia0108',
  'explore', 'reviews', 'review', 'international', 'account', 'hardware', 'magazine',
  'featured', 'discoveries', 'exhibitions', 'hatopedia', 'moonton', 'krafton',
  'battlegrounds', 'download', 'support', 'business', 'subscribe'
]);

function escapeHtml(value = '') {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function longDate(isoDate) {
  const date = new Date(`${isoDate}T12:00:00Z`);
  return new Intl.DateTimeFormat('en-US', {
    month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC'
  }).format(date);
}

function monthYear(isoDate) {
  const date = new Date(`${isoDate}T12:00:00Z`);
  return new Intl.DateTimeFormat('en-US', {
    month: 'long', year: 'numeric', timeZone: 'UTC'
  }).format(date);
}

function uniq(values) {
  return [...new Set(values.filter(Boolean))];
}

async function fetchSource(url) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const res = await fetch(url, {
      headers: { 'user-agent': USER_AGENT, 'accept': 'text/html,application/xhtml+xml' },
      signal: controller.signal
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.text();
  } finally {
    clearTimeout(timeout);
  }
}

function dedupeByCode(items) {
  const seen = new Set();
  const output = [];
  for (const item of items) {
    const key = normalizeCode(item.code);
    if (!key || seen.has(key)) continue;
    seen.add(key);
    output.push(item);
  }
  return output;
}

function evidenceUrls(data, identities) {
  return data.sources.filter((url) => identities.has(sourceIdentity(url)));
}

function archiveItem(item, now, note) {
  return {
    ...item,
    status: undefined,
    verification: undefined,
    needsCheck: undefined,
    lastSeen: now,
    note
  };
}

function mergeFindings(data, findings, nowDate = new Date()) {
  const activeByKey = new Map(data.active.map((item) => [normalizeCode(item.code), item]));
  const expiredByKey = new Map(data.expired.map((item) => [normalizeCode(item.code), item]));
  const pendingByKey = new Map((data.pending || []).map((item) => [normalizeCode(item.code), item]));
  const newlyAdded = [];
  const now = data.lastChecked;
  // 公开码必须每轮都有本轮的证据（官方公告或两个独立来源）；不满足就撤回到 pending，不再公开。
  const withdraw = (key, item, reason) => {
    activeByKey.delete(key);
    pendingByKey.set(key, {
      code: item.code,
      reward: 'Unknown',
      firstSeen: item.firstSeen || now,
      lastSeen: now,
      status: 'awaiting_cross_check',
      sourceCount: 0,
      sources: item.sources || [],
      contexts: [],
      reason,
      note: 'Withdrawn from the public list: current evidence no longer meets the two-source gate.'
    });
  };

  for (const [key, item] of activeByKey) {
    if (!isPastExpiry(item, nowDate)) continue;
    activeByKey.delete(key);
    expiredByKey.set(key, archiveItem(item, now, 'Expired at the published deadline.'));
  }

  for (const [key, hit] of findings) {
    const activeUrls = evidenceUrls(data, hit.activeSources);
    const expiredUrls = evidenceUrls(data, hit.expiredSources);
    const decision = promotionDecision(hit);
    // 来源给出的截止时间（多个来源取最早的，偏保守）。已过截止的码不发布。
    const deadline = earliestExpiry(hit);
    const pastDeadline = Boolean(deadline) && new Date(deadline) <= nowDate;
    const deadlineFields = deadline
      ? { expiresAt: deadline, expires: `${deadline.slice(0, 16).replace('T', ' ')} UTC` }
      : {};
    const extractedReward = preferredReward(hit);
    const verificationLabel = decision.reason === 'official_announcement'
      ? 'Official announcement'
      : `Confirmed by ${hit.activeSources.size} independent current sources`;

    if (activeByKey.has(key) && pastDeadline) {
      const item = activeByKey.get(key);
      activeByKey.delete(key);
      expiredByKey.set(key, archiveItem(item, now, 'Past the published deadline.'));
      continue;
    }

    if (activeByKey.has(key)) {
      const item = activeByKey.get(key);
      if (deadline && !item.expiresAt) Object.assign(item, deadlineFields);
      if (extractedReward && (!item.reward || item.reward === 'Free rewards')) {
        item.reward = extractedReward;
      }
      if (hit.activeSources.size > 0) {
        item.lastSeen = now;
        item.sourceCount = hit.activeSources.size;
        item.sources = uniq([...(item.sources || []), ...activeUrls]);
      }
      if (shouldRetire(hit)) {
        activeByKey.delete(key);
        expiredByKey.set(key, archiveItem(item, now, 'Listed as expired by two independent current sources.'));
      } else if (!decision.publish) {
        withdraw(key, item, decision.reason);
      } else {
        item.needsCheck = false;
      }
      continue;
    }

    if (expiredByKey.has(key)) {
      const item = expiredByKey.get(key);
      item.sources = uniq([...(item.sources || []), ...expiredUrls]);
      // 已有明确截止日期且已过期的码不得因为旧的追踪站仍列出而复活。
      if (decision.publish && !pastDeadline && !isPastExpiry(item, nowDate)) {
        expiredByKey.delete(key);
        const restored = {
          ...item,
          reward: item.reward && item.reward !== 'Free rewards' ? item.reward : (extractedReward || 'Free rewards'),
          status: 'new',
          firstSeen: item.firstSeen || now,
          lastSeen: now,
          expires: item.expiresAt ? item.expires : 'No posted expiry',
          ...(deadline ? deadlineFields : {}),
          sourceCount: hit.activeSources.size,
          sources: activeUrls,
          verification: verificationLabel,
          note: 'Automatically restored only after current-source consensus.'
        };
        activeByKey.set(key, restored);
        newlyAdded.push(restored);
      }
      continue;
    }

    if (decision.publish && !pastDeadline) {
      const promoted = {
        code: hit.code,
        reward: extractedReward || 'Free rewards',
        expires: 'No posted expiry',
        ...deadlineFields,
        status: 'new',
        firstSeen: now,
        lastSeen: now,
        sourceCount: hit.activeSources.size,
        sources: activeUrls,
        verification: verificationLabel,
        note: 'Automatically published after the code quality gate passed.'
      };
      activeByKey.set(key, promoted);
      newlyAdded.push(promoted);
      pendingByKey.delete(key);
      continue;
    }

    if (pastDeadline || shouldRetire(hit)) {
      expiredByKey.set(key, {
        code: hit.code,
        reward: 'Free rewards',
        expires: 'No posted expiry',
        ...deadlineFields,
        firstSeen: pendingByKey.get(key)?.firstSeen || now,
        lastSeen: now,
        sourceCount: Math.max(hit.expiredSources.size, hit.activeSources.size),
        sources: uniq([...(pendingByKey.get(key)?.sources || []), ...expiredUrls, ...activeUrls]),
        note: pastDeadline ? 'Expired at the published deadline.' : 'Listed as expired by two independent current sources.'
      });
      pendingByKey.delete(key);
      continue;
    }

    const pending = pendingByKey.get(key) || {
      code: hit.code,
      reward: 'Unknown',
      firstSeen: now,
      status: hit.expiredSources.size > 0 ? 'possibly_expired' : 'awaiting_cross_check',
      sources: [],
      contexts: []
    };
    pending.lastSeen = now;
    pending.sourceCount = Math.max(pending.sourceCount || 0, hit.activeSources.size);
    pending.sources = uniq([...(pending.sources || []), ...activeUrls, ...expiredUrls]);
    pending.contexts = uniq([...(pending.contexts || []), ...hit.contexts]).slice(0, 5);
    pending.reason = decision.reason;
    pendingByKey.set(key, pending);
  }

  // 本轮完全没有被任何来源看到的公开码，视为未复核，同样撤回。
  for (const [key, item] of [...activeByKey]) {
    if (findings.has(key) || item.verification === 'Official announcement') continue;
    withdraw(key, item, 'not_seen_in_current_sources');
  }

  // 超过 30 天未被任何来源复现的 pending 候选自动淘汰，防止历史误抓永久堆积。
  const pendingCutoffMs = nowDate.getTime() - 30 * 24 * 60 * 60 * 1000;
  for (const [key, item] of [...pendingByKey]) {
    const seenMs = Date.parse(`${item.lastSeen || item.firstSeen || ''}T00:00:00Z`);
    if (Number.isFinite(seenMs) && seenMs < pendingCutoffMs) pendingByKey.delete(key);
  }

  data.pending = [...pendingByKey.values()].sort((a, b) => String(b.lastSeen || '').localeCompare(String(a.lastSeen || '')));
  data.active = dedupeByCode([...newlyAdded, ...activeByKey.values()]);
  data.expired = dedupeByCode([...expiredByKey.values()]);
}

function validatePublicList(data, nowDate = new Date()) {
  if (!data.active.length) throw new Error('Publication blocked: zero active codes');
  const active = new Set();
  const expired = new Set(data.expired.map((item) => normalizeCode(item.code)));
  for (const item of data.active) {
    const key = normalizeCode(item.code);
    if (!key || active.has(key)) throw new Error(`Duplicate active code: ${item.code}`);
    if (expired.has(key)) throw new Error(`Code appears in active and expired lists: ${item.code}`);
    if (isPastExpiry(item, nowDate)) throw new Error(`Expired code remained public: ${item.code}`);
    const identities = new Set((item.sources || []).map(sourceIdentity).filter(Boolean));
    const official = (item.sources || []).some((url) => sourceRole(url) === 'official');
    if (!official && identities.size < 2) throw new Error(`Active code lacks independent evidence: ${item.code}`);
    active.add(key);
  }
}

function renderActiveRows(data) {
  return data.active.map((item) => {
    const isNew = item.status === 'new';
    const rowClass = isNew ? ' class="bg-green-50"' : item.status === 'active' ? ' class="bg-cozy-sky/20"' : '';
    const badgeClass = isNew ? 'bg-green-600' : item.status === 'active' ? 'bg-cozy-coral' : 'bg-cozy-bark';
    const newBadge = isNew ? ' <span class="ml-1 text-xs bg-green-500 text-white px-1 rounded">NEW</span>' : '';
    return `                            <tr${rowClass}>
                                <td class="px-4 py-3"><code class="code-badge ${badgeClass} text-white px-2 py-1 rounded text-xs font-bold">${escapeHtml(item.code)}</code>${newBadge}</td>
                                <td class="px-4 py-3">${escapeHtml(item.reward || 'Free rewards')}</td>
                                <td class="px-4 py-3 text-cozy-wood">${escapeHtml(item.expires || 'No posted expiry')}</td>
                                <td class="px-4 py-3"><button type="button" class="copy-code-btn rounded-lg border border-cozy-bark bg-white px-3 py-2 font-bold text-cozy-bark" data-copy-code="${escapeHtml(item.code)}">Copy</button></td>
                            </tr>`;
  }).join('\n');
}

function renderExpiredList(data) {
  const recent = data.expired.slice(-8).reverse().map((item) => `                    <div class="flex items-center justify-between gap-3">
                        <code class="code-badge bg-gray-500 text-white px-2 py-1 rounded text-xs">${escapeHtml(item.code)}</code>
                        <span class="text-cozy-wood/60 text-right">${escapeHtml(item.note || 'Expired')}</span>
                    </div>`).join('\n');
  return `${recent}
                    <div class="border-t border-cozy-peach/40 pt-4 text-center">
                        <a href="/codes/expired/" class="inline-flex min-h-11 items-center justify-center rounded-lg border-2 border-cozy-bark px-4 py-2 font-bold text-cozy-bark hover:bg-white">Search all ${data.expired.length} expired codes</a>
                    </div>`;
}

export function replaceJsonLdDates(html, isoDate, displayDate, newestCodes) {
  const safeCodes = JSON.stringify(String(newestCodes || '')).slice(1, -1);
  return html
    .replace(/"dateModified":\s*"\d{4}-\d{2}-\d{2}"/g, `"dateModified": "${isoDate}"`)
    .replace(/Are there any new Heartopia codes for [A-Z][a-z]+ \d{4}\?/g,
      `Are there any new Heartopia codes for ${monthYear(isoDate)}?`)
    .replace(/As of [A-Z][a-z]+ \d{1,2}, \d{4}, the newest codes to try first include [^"]*\./g,
      `As of ${displayDate}, the newest codes to try first include ${safeCodes}.`);
}

function renderPage(html, data) {
  const isoDate = data.lastChecked;
  const displayDate = longDate(isoDate);
  const compactDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(`${isoDate}T12:00:00Z`));
  const newestCodes = data.active.map((item) => item.code).join(', ');

  html = html
    .replace(/<!-- S[E]O Meta Tags -->/g, '<!-- Meta Tags -->')
    .replace(/Heartopia Codes \(Updated [^)]+\): Active Redeem Codes & Rewards/g, `Heartopia Codes (Updated ${displayDate}): Active Redeem Codes & Rewards`)
    .replace(/Updated [A-Z][a-z]+ \d{1,2}, \d{4}: active Heartopia redeem codes/g, `Updated ${displayDate}: active Heartopia redeem codes`)
    .replace(/Last Updated: [A-Z][a-z]+ \d{1,2}, \d{4}/g, `Last Updated: ${displayDate}`)
    .replace(/Heartopia Codes \(Updated [^)]+\)/g, `Heartopia Codes (Updated ${displayDate})`)
    .replace(/Last checked on [A-Z][a-z]+ \d{1,2}, \d{4}/g, `Last checked on ${displayDate}`)
    .replace(/checked on [A-Z][a-z]+ \d{1,2}, \d{4}/g, `checked on ${displayDate}`)
    .replace(/current list was checked on [A-Z][a-z]+ \d{1,2}, \d{4}/g, `current list was checked on ${displayDate}`)
    .replace(/<!-- Latest codes: checked [^-]+-->/, `<!-- Latest codes: checked ${displayDate} -->`);

  html = html
    .replace(/(<div data-code-active-count[^>]*>)[^<]+(<\/div>)/, `$1${data.active.length}$2`)
    .replace(/(<div data-code-last-checked[^>]*>)[^<]+(<\/div>)/, `$1${compactDate}$2`)
    .replace(/(<div data-code-expired-count[^>]*>)[^<]+(<\/div>)/, `$1${data.expired.length}$2`);

  html = replaceJsonLdDates(html, isoDate, displayDate, newestCodes);

  html = html.replace(
    /(<section id="active-codes"[\s\S]*?<tbody class="divide-y divide-cozy-peach\/30">)[\s\S]*?(<\/tbody>)/,
    `$1\n                            <!-- Latest codes: checked ${displayDate} -->\n${renderActiveRows(data)}\n                        $2`
  );

  html = html.replace(
    /(<section id="expired-codes"[\s\S]*?<div class="space-y-2 text-sm">)[\s\S]*?(<\/div>\s*<\/div>\s*<\/section>)/,
    `$1\n${renderExpiredList(data)}\n                $2`
  );

  return html;
}

function cleanOutput(text) {
  return `${text.replace(/[ \t]+$/gm, '').trimEnd()}\n`;
}
function renderSitemap(xml, isoDate) {
  return xml.replace(
    /(<loc>https:\/\/heartopia\.life\/codes\/<\/loc>\s*<lastmod>)[^<]+(<\/lastmod>)/,
    `$1${isoDate}$2`
  );
}
async function main() {
  const data = JSON.parse(await fs.readFile(dataPath, 'utf8'));
  data.sources ||= [];
  data.pending ||= [];

  if (!renderOnly) {
    // 仅将已确认的 active/expired 码加入 knownCodes；pending 候选不得跳过格式与上下文门禁，
    // 防止单站误抓的普通英文词在后续抓取中借小写正文凑够双源晋升。
    const knownCodes = new Set([
      ...data.active.map((item) => normalizeCode(item.code)),
      ...data.expired.map((item) => normalizeCode(item.code))
    ]);
    const mergedFindings = new Map();
    const successfulSources = new Set();

    const sourceResults = await Promise.all(data.sources.map(async (url) => {
      try {
        const html = await fetchSource(url);
        return { url, hits: extractCandidateSignals(html, url, knownCodes, STOPWORDS) };
      } catch (error) {
        return { url, error };
      }
    }));

    for (const result of sourceResults) {
      if (result.error) {
        console.warn(`Could not fetch ${result.url}: ${result.error.message}`);
        continue;
      }
      const { url, hits } = result;
      const containsKnownCode = [...hits.keys()].some((key) => knownCodes.has(key));
      const meaningfulResponse = sourceRole(url) === 'official' || containsKnownCode || hits.size >= 2;
      if (!meaningfulResponse) {
        console.warn(`Ignored ${url}: response did not contain a recognizable code list.`);
        continue;
      }
      successfulSources.add(sourceIdentity(url));
      for (const [key, hit] of hits) {
        mergedFindings.set(key, mergeSignal(mergedFindings.get(key), hit));
      }
      console.log(`Fetched ${url}: ${hits.size} candidates`);
    }

    if (successfulSources.size < 2) {
      throw new Error(`Quality gate stopped publication: only ${successfulSources.size} independent source(s) were reachable.`);
    }
    const before = data.active.slice();
    const nowDate = new Date();
    data.lastChecked = nowDate.toISOString().slice(0, 10);
    mergeFindings(data, mergedFindings, nowDate);
    checkPublication(before, data.active, successfulSources.size,
      new Set(data.sources.map(sourceIdentity)).size, data.automation?.successfulIndependentSources ?? 0, data.pending);
    validatePublicList(data, nowDate);
    data.automation = {
      lastRun: nowDate.toISOString(),
      successfulIndependentSources: successfulSources.size,
      policy: 'Official announcement, or two independent current-source confirmations; conflicting candidates are withheld.'
    };
  } else {
    validatePublicList(data);
  }

  const html = await fs.readFile(pagePath, 'utf8');
  const rendered = renderPage(html, data);
  const sitemap = await fs.readFile(sitemapPath, 'utf8');
  const renderedSitemap = renderSitemap(sitemap, data.lastChecked);

  if (dryRun) {
    console.log(JSON.stringify({
      lastChecked: data.lastChecked,
      active: data.active.length,
      expired: data.expired.length,
      pending: data.pending.length,
      pendingCodes: data.pending.map((item) => ({ code: item.code, reason: item.reason || item.status }))
    }, null, 2));
    return;
  }

  await fs.writeFile(dataPath, `${JSON.stringify(data, null, 2)}\n`);
  await fs.writeFile(pagePath, cleanOutput(rendered));
  await fs.writeFile(sitemapPath, cleanOutput(renderedSitemap));
  console.log(`Updated codes page: ${data.active.length} active, ${data.expired.length} expired, ${data.pending.length} pending`);
}

const isDirectExecution = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isDirectExecution) {
  main().catch((error) => {
    console.error(error);
    process.exit(1);
  });
}
