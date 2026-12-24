const OFFICIAL_HOSTS = new Set(['x.com', 'twitter.com']);
const OFFICIAL_MIRRORS = new Set(['w.twstalker.com']);

export function normalizeCode(value) {
  return String(value || '').trim().toLowerCase();
}

export function sourceIdentity(url) {
  try {
    return new URL(url).hostname.toLowerCase().replace(/^www\./, '');
  } catch {
    return String(url || '').toLowerCase();
  }
}

export function sourceRole(url) {
  const host = sourceIdentity(url);
  const path = (() => {
    try { return new URL(url).pathname.toLowerCase(); } catch { return ''; }
  })();
  if (OFFICIAL_HOSTS.has(host) && /myheartopia/.test(path)) return 'official';
  if (OFFICIAL_MIRRORS.has(host) && /myheartopia/.test(path)) return 'official-mirror';
  return 'tracker';
}

function decodeHtml(text) {
  return text
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/gi, "'")
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>');
}

function htmlToLines(html) {
  return decodeHtml(html)
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/<(script|style|noscript|svg|header|nav|footer|aside)\b[\s\S]*?<\/\1>/gi, ' ')
    .replace(/<h[1-6][^>]*>/gi, '\n[[HEADING]] ')
    .replace(/<\/(?:h[1-6]|p|li|tr|div|section|article|br)>/gi, '\n')
    .replace(/<(?:br|hr)\s*\/?>/gi, '\n')
    .replace(/<[^>]+>/g, ' ')
    .split(/\n+/)
    .map((line) => line.replace(/\s+/g, ' ').trim())
    .filter(Boolean);
}

function sectionFromLine(line) {
  const heading = line.startsWith('[[HEADING]]');
  const text = line.replace(/^\[\[HEADING\]\]\s*/, '');
  if (!heading && text.length > 90) return null;
  if (/(why|troubleshoot|aren't|isn't|codes?\s+not\s+working|not\s+working\?)/i.test(text)) return heading ? 'other' : null;
  if (/(expired|inactive|no longer (?:work|valid)|not working|invalid|history|past|過去|配布期間外|만료된|사용 불가|已失效|過期|期限切れ)/i.test(text)) return 'expired';
  if (/(active|current|latest|new|working|配布中|使用可能|使用可|사용 가능|可使用).{0,35}(?:redeem|gift|heartopia|codes?|ギフトコード|선물 코드|兌換碼)?/i.test(text)) return 'active';
  if (heading && /(?:\b(?:how to|redeem(?:ing)?|faq|frequently asked|related|more (?:games|guides|articles|codes)|top games|popular|latest news|reviews?|deals?|explore|featured|exhibitions|comments?|about|contact|privacy|subscribe|newsletter|buying guides?|tips|guide)\b|使い方|入力方法|引き換え方法|交換方法|よくある質問|関連|교환 방법|사용 방법|如何兌換|兌換教學|常見問題|相關)/i.test(text)) {
    return 'other';
  }
  return null;
}

function signalFromContext(line, section, role) {
  const expired = /\b(expired|inactive|invalid|no longer (?:works?|valid)|not working)\b|使用不(?:可|能)|使用不可|사용 불가|已失效|過期|期限切れ/i.test(line);
  const active = /\b(active|working|current|new|latest|redeem|claim)\b|使用可(?:能)?|사용 가능|可使用|配布中/i.test(line);
  if (expired && !active) return 'expired';
  if (active && !expired) return 'active';
  // 段落标题推断出的「过期」只作为未定证据：有些页面把当前码放在「过去」标题之后，
  // 不能单凭段落否决已有两个独立活动来源的码。过期需要行内明确写出。
  if (section === 'expired') return 'ambiguous';
  if (section) return section;
  if (role === 'official' && /\b(code|redeem|gift|reward)\b/i.test(line)) return 'active';
  return 'ambiguous';
}

const MONTHS = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
const EXPIRY_WORDS = /expir|deadline|until|valid|\bends?\b|end date|through|有効期限|期限|만료|截止|到期/i;
const NON_EXPIRY_DATE_WORDS = /\b(?:updated|published|posted|added|checked|written|modified|created|edited)\b/i;

// 解析一行里「截止日期」类的日期（需要附近有 expires / deadline / until 等关键词，
// 或是表格/代码行中带明确时刻与时区的日期）。无时区按 UTC（日文斜杠时间按 JST）；只有日期时取当天 23:59 UTC。
export function extractExpiryHints(line) {
  const hints = [];
  const iso = /\b(20\d{2})([-/])(\d{1,2})\2(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?/g;
  const named = /\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})(?:,?\s+(?:at\s+)?(\d{1,2}):(\d{2})\s*(am|pm)?)?/gi;
  const found = [];
  for (const m of line.matchAll(iso)) {
    found.push({ index: m.index, end: m.index + m[0].length, sep: m[2], y: +m[1], mo: +m[3], d: +m[4], h: m[5] ? +m[5] : null, mi: m[6] });
  }
  for (const m of line.matchAll(named)) {
    let h = m[4] ? +m[4] : null;
    if (h !== null && m[6]) h = (h % 12) + (/pm/i.test(m[6]) ? 12 : 0);
    found.push({ index: m.index, end: m.index + m[0].length, sep: '', y: +m[3], mo: MONTHS[m[1].slice(0, 3).toLowerCase()], d: +m[2], h, mi: m[5] });
  }
  for (const f of found) {
    if (!f.mo || f.mo > 12 || f.d < 1 || f.d > 31) continue;
    const before = line.slice(Math.max(0, f.index - 60), f.index);
    const after = line.slice(f.end, f.end + 30);
    const hasExplicitTz = /\b(?:UTC|GMT|JST)\b/i.test(after);
    const hasTime = f.h !== null && f.h !== undefined;
    const isJapaneseSlashDate = f.sep === '/' && hasTime && /[\u3040-\u30ff\u4e00-\u9faf]/.test(line);
    const hasKeyword = EXPIRY_WORDS.test(before) || /deadline|expir|until|\bends?\b|有効期限|만료/i.test(after);
    const nearPublishWord = NON_EXPIRY_DATE_WORDS.test(line.slice(Math.max(0, f.index - 35), f.index));
    if (!hasKeyword && !(hasTime && (hasExplicitTz || isJapaneseSlashDate) && !nearPublishWord)) continue;
    const tz = after.match(/(?:UTC|GMT)\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?/i);
    let offset = 0;
    if (tz) {
      offset = (tz[1] === '-' ? -1 : 1) * ((+tz[2]) * 60 + (+(tz[3] || 0)));
    } else if (/\bJST\b/i.test(after) || (isJapaneseSlashDate && !/\b(?:UTC|GMT)\b/i.test(after))) {
      offset = 9 * 60;
    }
    const hour = f.h ?? 23;
    const minute = f.mi ? +f.mi : 59;
    const ms = Date.UTC(f.y, f.mo - 1, f.d, hour, minute) - offset * 60000;
    if (Number.isNaN(ms)) continue;
    hints.push({ index: f.index, iso: new Date(ms).toISOString() });
  }
  return hints;
}

export function earliestExpiry(hit) {
  const values = [...(hit?.expiryHints || [])].filter(Boolean).sort();
  return values[0] || null;
}

const UPPER_UI_STOPWORDS = new Set([
  'HEADING', 'HEARTOPIA', 'REWARDS', 'EXPIRED', 'WORKING', 'GENERAL', 'MAILBOX', 'SETTINGS',
  'UPDATED', 'CURRENT', 'ACTIVE', 'REDEEM', 'CLAIMED', 'OFFICIAL', 'DISCORD',
  'TWITTER', 'YOUTUBE', 'FACEBOOK', 'PRIVACY', 'CONTACT', 'JANUARY', 'FEBRUARY',
  'SEPTEMBER', 'OCTOBER', 'NOVEMBER', 'DECEMBER', 'MOONLIGHT', 'CRYSTALS',
  'WISHING', 'MERMAID', 'PERFUME', 'FERTILIZER', 'TROUBLESHOOT', 'FREQUENTLY',
  'QUESTIONS', 'NAVIGATION', 'SUMMARY', 'ARCHIVE', 'HISTORY', 'WINDOWS', 'ANDROID',
  'EXPLORE', 'REVIEWS', 'REVIEW', 'INTERNATIONAL', 'ACCOUNT', 'HARDWARE', 'MAGAZINE',
  'FEATURED', 'DISCOVERIES', 'EXHIBITIONS', 'HATOPEDIA', 'MOONTON', 'KRAFTON',
  'BATTLEGROUNDS', 'SUBSCRIBE', 'SIGNUP', 'SEARCH', 'PROFILE', 'DOWNLOAD', 'SUPPORT',
  'BUSINESS', 'COPYRIGHT', 'COOKIES', 'CATEGORY', 'CATEGORIES', 'COLLECTION', 'COLLECTIONS',
  'RESOURCES', 'COMMENTS', 'TRENDING', 'POPULAR', 'RELATED', 'ARTICLE', 'ARTICLES',
  'GUIDES', 'NEWSLETTER', 'DEVELOPER', 'PUBLISHER', 'ENTERTAINMENT', 'PCGAMER', 'MEMUPLAY'
]);

const NON_CODE_LINE_RE = /copyright|\(c\)\s*20\d{2}|©|all rights reserved|buying guides?|find out about|select a category|media group|preferred source|privacy policy|terms and conditions|\b(?:action|simulation|arcade|strategy|adventure|casual|puzzle|sports|racing)\s*[·•|]|\bmicrophone review\b|\bhardware deals?\b/i;
const CODE_CONTEXT_RE = /\b(?:crystal|crystals|star|stars|gold|coin|coins|reward|rewards|expir\w*|valid|until|deadline|copy|claim\w*|redeem\w*|active|working|new|gift|booster|fertilizer|repair|perfume|attractor|gacha|bouquet|timber|fluorite|dye|utc)\b|[×✕]\s*\d+|\bx\d+\b|20\d{2}[-/]\d{1,2}[-/]\d{1,2}|水晶|願い星|コイン|修理|肥料|栄養剤|香水|配布|有効期限|달빛|소원별|수리|성장제|만료|滿願星|兌換|禮包/i;

function isUppercaseAlphaCode(code, section, isHeadingLine = false, line = '') {
  if (isHeadingLine || section !== 'active' || !/^[A-Z]{7,20}$/.test(code) || UPPER_UI_STOPWORDS.has(code)) {
    return false;
  }
  if (!line) return true;
  if (NON_CODE_LINE_RE.test(line)) return false;
  const standalone = line.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9]+$/g, '') === code;
  return standalone || CODE_CONTEXT_RE.test(line);
}

function isIgnoredToken(code, key, stopwords, prevChar = '') {
  if (prevChar === '@') return true;
  if (code.length < 6 || code.length > 32) return true;
  if (stopwords.has(key) || /^\d+$/.test(code) || /^20\d{2}$/.test(code)) return true;
  if (/^\d+-[a-z]+$/i.test(code) || /^[a-z]{3,}x\d{1,3}$/i.test(code) || /^x\d{1,6}$/i.test(code)) return true;
  if (/^(?:update|patch|season|version|chapter)\d+$/i.test(code)) return true;
  // 过滤 CSS 类名（如 text-neutral-700、bg-neutral-100、border-0），它们常出现在攻略页的内联样式里。
  if (/^(text|bg|border|font|ring|shadow|flex|grid|gap|space|rounded|leading|tracking|min|max|inset|object|overflow|z|opacity|items|justify)-/i.test(code)) return true;
  return false;
}

export function extractCandidateSignals(html, url, knownCodes, stopwords) {
  const role = sourceRole(url);
  const source = sourceIdentity(url);
  // This tracker repeats expired codes in a history dialog below the working list.
  if (source === 'genzgamecode.com') {
    html = html.match(/<h2 id="all-codes-title">[\s\S]*?(?=<h2 id="redeem-title">)/i)?.[0] || '';
  }
  const candidates = new Map();
  let section = null;
  const tokenRe = /\b[A-Za-z0-9][A-Za-z0-9_-]{5,31}\b/g;

  for (const line of htmlToLines(html)) {
    const isHeadingLine = line.startsWith('[[HEADING]]');
    const nextSection = sectionFromLine(line);
    if (nextSection === 'other') section = null;
    else if (nextSection) section = nextSection;
    // 把每个日期分配给同一行里最近的码候选（含字母+数字，或 active 区块里的全大写词码），避免一行多码时串号。
    const spots = [...line.matchAll(/\b[A-Za-z0-9][A-Za-z0-9_-]{5,31}\b/g)]
      .filter((m) => {
        const key = normalizeCode(m[0]);
        const prevChar = m.index > 0 ? line[m.index - 1] : '';
        if (isIgnoredToken(m[0], key, stopwords, prevChar)) return false;
        return (/[a-z]/i.test(m[0]) && /\d/.test(m[0])) || isUppercaseAlphaCode(m[0], section, isHeadingLine, line);
      })
      .map((m) => ({ index: m.index, key: normalizeCode(m[0]) }));
    const hintsByKey = new Map();
    for (const date of extractExpiryHints(line)) {
      if (!spots.length) break;
      const nearest = spots.reduce((best, spot) => (
        Math.abs(spot.index - date.index) < Math.abs(best.index - date.index) ? spot : best
      ));
      if (!hintsByKey.has(nearest.key)) hintsByKey.set(nearest.key, new Set());
      hintsByKey.get(nearest.key).add(date.iso);
    }
    let match;
    tokenRe.lastIndex = 0;
    while ((match = tokenRe.exec(line))) {
      const code = match[0];
      const key = normalizeCode(code);
      const prevChar = match.index > 0 ? line[match.index - 1] : '';
      if (isIgnoredToken(code, key, stopwords, prevChar)) continue;
      if (!knownCodes.has(key)) {
        if (NON_CODE_LINE_RE.test(line)) continue;
        const hasAlphaNum = /^[a-z0-9_-]+$/i.test(code) && /\d/.test(code) && /[a-z]/i.test(code);
        if (!hasAlphaNum && !isUppercaseAlphaCode(code, section, isHeadingLine, line)) continue;
        if (!section && !/\b(codes?|redeem|gift|rewards?|active|expired|working|claim)\b|ギフトコード|선물 코드|兌換碼|禮包碼/i.test(line)) continue;
      }

      const signal = signalFromContext(line, section, role);
      const item = candidates.get(key) || {
        code,
        activeSources: new Set(),
        expiredSources: new Set(),
        ambiguousSources: new Set(),
        officialSources: new Set(),
        mirrorSources: new Set(),
        expiryHints: new Set(),
        contexts: []
      };
      item[`${signal}Sources`].add(source);
      if (role === 'official') item.officialSources.add(source);
      if (role === 'official-mirror') item.mirrorSources.add(source);
      for (const iso of hintsByKey.get(key) || []) item.expiryHints.add(iso);
      item.contexts.push(line.slice(0, 300));
      candidates.set(key, item);
    }
  }
  return candidates;
}

export function mergeSignal(target, incoming) {
  const output = target || {
    code: incoming.code,
    activeSources: new Set(), expiredSources: new Set(), ambiguousSources: new Set(),
    officialSources: new Set(), mirrorSources: new Set(), expiryHints: new Set(), contexts: []
  };
  for (const field of ['activeSources', 'expiredSources', 'ambiguousSources', 'officialSources', 'mirrorSources', 'expiryHints']) {
    for (const value of incoming[field] || []) output[field].add(value);
  }
  output.contexts = [...new Set([...output.contexts, ...incoming.contexts])].slice(0, 6);
  return output;
}

export function promotionDecision(hit) {
  const active = hit.activeSources.size;
  const expired = hit.expiredSources.size;
  const official = hit.officialSources.size > 0 && active > 0;
  const mirroredOfficialPlusTracker = hit.mirrorSources.size > 0
    && [...hit.activeSources].some((source) => !hit.mirrorSources.has(source));

  if (expired > 0) return { publish: false, reason: 'conflicting_or_expired_evidence' };
  if (official) return { publish: true, reason: 'official_announcement' };
  if (active >= 2 && (mirroredOfficialPlusTracker || hit.mirrorSources.size === 0)) {
    return { publish: true, reason: 'two_independent_current_sources' };
  }
  return { publish: false, reason: 'insufficient_independent_evidence' };
}

export function shouldRetire(hit) {
  return hit && hit.expiredSources.size >= 2 && hit.activeSources.size === 0;
}

export function isPastExpiry(item, now = new Date()) {
  if (!item.expiresAt) return false;
  const expiry = new Date(item.expiresAt);
  return !Number.isNaN(expiry.valueOf()) && expiry <= now;
}

// Compare identities, not net counts. New arrivals must not mask a mass removal.
export function checkPublication(before, after, successful, configured, previous, pending = []) {
  const current = new Set(after.map(item => normalizeCode(item.code)));
  const removed = before.filter(item => !current.has(normalizeCode(item.code)));
  const minimum = Math.max(2, Math.ceil(configured / 2), Math.ceil(previous * 2 / 3));
  const reasons = [];
  if (successful < minimum) reasons.push('source coverage ' + successful + '/' + configured + ', minimum ' + minimum);
  if (successful < configured) {
    const uncertain = new Set(pending.filter(item => ['not_seen_in_current_sources', 'insufficient_independent_evidence'].includes(item.reason))
      .map(item => normalizeCode(item.code)));
    const lost = removed.filter(item => uncertain.has(normalizeCode(item.code)));
    if (lost.length) reasons.push('missing evidence during partial outage: ' + lost.map(item => item.code).join(', '));
  }
  if (!current.size) reasons.push('zero active codes');
  if (removed.length >= 3 || (removed.length >= 2 && removed.length * 2 >= before.length)) {
    reasons.push('bulk removal: ' + removed.map(item => item.code).join(', '));
  }
  if (reasons.length) throw new Error('Publication blocked before writing files: ' + reasons.join(' | '));
}
