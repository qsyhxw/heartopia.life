import fs from 'node:fs';
import path from 'node:path';
import { assertNoBlockedFields, buildAllDailyHunts } from './build-daily-hunts.mjs';

const root = path.resolve(import.meta.dirname, '..');
const huntsDir = path.join(root, 'data', 'daily-hunts');
const sourcesPath = path.join(root, 'scripts', 'config', 'daily-hunt-sources.json');
const eventsPath = path.join(root, 'data', 'heartopia-events.json');
const STEAM_APPID = 4025700;

const MONTHS = {
  january: 1, jan: 1, february: 2, feb: 2, march: 3, mar: 3, april: 4, apr: 4,
  may: 5, june: 6, jun: 6, july: 7, jul: 7, august: 8, aug: 8,
  september: 9, sep: 9, sept: 9, october: 10, oct: 10, november: 11, nov: 11, december: 12, dec: 12,
};

export function slugify(text) {
  return String(text || '')
    .toLowerCase()
    .replace(/['’]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function cleanBbcode(raw) {
  return String(raw || '')
    .replace(/\\\[/g, '[')
    .replace(/\\\]/g, ']')
    .replace(/\[\/?(?:p|b|i|u|h[1-6]|list|\*|url[^\]]*|img[^\]]*)\]/gi, '\n')
    .replace(/\n{2,}/g, '\n')
    .trim();
}

function parseMonthDay(text, fallbackYear) {
  const m = String(text || '').match(/\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{1,2})(?:,?\s*(20\d{2}))?/i);
  if (!m) return '';
  const month = MONTHS[m[1].toLowerCase()];
  const day = Number(m[2]);
  const year = m[3] ? Number(m[3]) : fallbackYear;
  if (!month || !day || !year) return '';
  return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

function addDaysIso(isoDate, offset) {
  const dt = new Date(`${isoDate}T00:00:00Z`);
  dt.setUTCDate(dt.getUTCDate() + offset);
  return dt.toISOString().slice(0, 10);
}

function shortDateLabel(isoDate) {
  const dt = new Date(`${isoDate}T00:00:00Z`);
  const mon = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][dt.getUTCMonth()];
  return `${mon} ${dt.getUTCDate()}`;
}

export function detectDailyHuntFromAnnouncement(item, knownEvents = []) {
  const title = String(item?.title || '').trim();
  const raw = String(item?.contents || '');
  const text = cleanBbcode(raw);
  const pubYear = item?.date
    ? new Date(Number(item.date) * 1000).getUTCFullYear()
    : new Date().getUTCFullYear();

  // Extract event name from announcement title or heading
  let eventName = title
    .replace(/^New\s+Fashionwave\s*[:：\-]\s*/i, '')
    .replace(/^New\s+Event\s*[:：\-]\s*/i, '')
    .replace(/^◆|◆$/g, '')
    .trim();
  if (!eventName || /maintenance|flash update|awards/i.test(eventName)) return null;

  const eventSlug = slugify(eventName);
  const matchedEvent = (knownEvents || []).find(
    (e) => slugify(e.localSlug || e.slug) === eventSlug || slugify(e.name) === eventSlug,
  );
  if (matchedEvent?.name) eventName = matchedEvent.name;
  const resolvedSlug = matchedEvent?.localSlug || matchedEvent?.slug || eventSlug;

  // Parse Start Phase / Event Period dates
  let startDate = '';
  let endDate = '';
  const periodLine = text.match(/(?:Start Phase|Event Period)\s*[:：]\s*([^\n]+)/i);
  if (periodLine) {
    const parts = periodLine[1].split(/\s*[-–—]\s*/);
    const endParsed = parts[1] ? parseMonthDay(parts[1], pubYear) : '';
    const endYear = endParsed ? Number(endParsed.slice(0, 4)) : pubYear;
    const startParsed = parseMonthDay(parts[0], pubYear);
    startDate = startParsed;
    endDate = endParsed;
    if (startDate && endDate && startDate > endDate) {
      // Cross-year wrap (e.g. Dec 2026 -> Jan 2027)
      startDate = parseMonthDay(parts[0], endYear - 1);
    }
  }
  if (!startDate && matchedEvent?.startDate) startDate = parseMonthDay(matchedEvent.startDate, pubYear);
  if (!endDate && matchedEvent?.endDate) endDate = parseMonthDay(matchedEvent.endDate, pubYear);
  if (!startDate) return null;
  if (!endDate) endDate = addDaysIso(startDate, 42);

  // Locate a bracketed section describing a daily hunt / photo target rollout
  const secMatches = [...text.matchAll(/(?:^|\n)\[([A-Za-z0-9 '&:,\-]{3,60})\]\s*(?:\n|$)/g)];
  for (let i = 0; i < secMatches.length; i += 1) {
    const secName = secMatches[i][1].trim();
    const bodyStart = secMatches[i].index + secMatches[i][0].length;
    const bodyEnd = i + 1 < secMatches.length ? secMatches[i + 1].index : text.length;
    const body = text.slice(bodyStart, bodyEnd).replace(/\s+/g, ' ').trim();

    const hasDailyCadence = /\b(?:one per day|unlock(?:s|ed)?\s+daily|each day|every day)\b/i.test(body);
    const hasHuntAction = /\b(?:treasure hunt|photo targets?|take a photo|photograph|reward bubble)\b/i.test(`${secName} ${body}`);
    const countMatch = body.match(/\b(\d{1,2})\s+(?:treasure hunt\s+)?(?:photo\s+)?(?:targets?|days?|locations?|creatures?|acorns?|dolls?|ornaments?|figures?|spots?)\b/i);
    const total = countMatch ? Number(countMatch[1]) : 0;

    if (!hasDailyCadence || !hasHuntAction || total < 5 || total > 30) continue;

    // Extract target entity name (e.g., "find the Roly-Poly Acorn", "photograph the Starry Lantern")
    let targetEntity = '';
    const entPatterns = [
      /\bfind\s+the\s+([A-Z][A-Za-z0-9'\-]+(?:\s+[A-Z][A-Za-z0-9'\-]+){0,3})/,
      /\bphotograph\s+the\s+([A-Z][A-Za-z0-9'\-]+(?:\s+[A-Z][A-Za-z0-9'\-]+){0,3})/,
      /\bspot\s+the\s+([A-Z][A-Za-z0-9'\-]+(?:\s+[A-Z][A-Za-z0-9'\-]+){0,3})/,
      /\bcollect\s+the\s+([A-Z][A-Za-z0-9'\-]+(?:\s+[A-Z][A-Za-z0-9'\-]+){0,3})/,
    ];
    for (const pat of entPatterns) {
      const hit = body.match(pat);
      if (hit) {
        targetEntity = hit[1].trim();
        break;
      }
    }
    if (!targetEntity) targetEntity = `${eventName} ${secName}`;

    // Extract requirements if mentioned
    const reqMatch = text.match(/How to Join\s*[:：]\s*([^\n]+)/i);
    const joinReq = reqMatch ? reqMatch[1].trim() : 'Reach D.G. Member Level 7 and complete the required Main Story quest.';

    return {
      eventSlug: resolvedSlug,
      eventName,
      sectionName: secName,
      targetEntity,
      slug: `${slugify(targetEntity)}-locations`,
      startDate,
      endDate,
      total,
      joinReq,
      snippet: body.slice(0, 320),
    };
  }
  return null;
}

function findEventArtwork(eventSlug) {
  for (const ext of ['jpg', 'webp', 'png', 'jpeg']) {
    const rel = `img/events/${eventSlug}.${ext}`;
    if (fs.existsSync(path.join(root, rel))) return `/${rel}`;
  }
  return '/img/header.jpg';
}

export function buildHuntConfigObject(detected, todayIso) {
  const { eventSlug, eventName, targetEntity, slug, startDate, endDate, total, joinReq } = detected;
  const id = `${eventSlug}-${slugify(targetEntity)}`;
  const lastUnlock = addDaysIso(startDate, total - 1);
  const artwork = findEventArtwork(eventSlug);

  const routes = [];
  for (let day = 1; day <= total; day += 1) {
    const unlockDate = addDaysIso(startDate, day - 1);
    const unlocked = unlockDate <= todayIso;
    routes.push({
      day,
      id: `day-${day}-${slugify(targetEntity)}`,
      unlockDate,
      name: `Day ${day} ${targetEntity}`,
      color: unlocked ? 'Pending verification' : `Unlocks ${shortDateLabel(unlockDate)}`,
      status: unlocked ? 'unlocked_pending' : 'scheduled',
      location: '',
      rewardBubble: '',
    });
  }

  return {
    schemaVersion: 1,
    id,
    eventSlug,
    slug,
    eventName,
    targetEntity,
    startDate,
    endDate,
    updatedAt: todayIso,
    total,
    artwork,
    artworkAlt: `Heartopia ${eventName} official artwork for the ${total}-day ${targetEntity} daily hunt tracker`,
    unlockRule: `One ${targetEntity} target unlocks each day at 6:00 AM Server Time from ${startDate} through ${lastUnlock}. Unlocked targets remain collectible until ${endDate} (5:59 AM Server Time).`,
    prerequisites: [
      joinReq,
      `Unlock the ${eventName} event and check the in-game daily hunt prompt before searching.`,
    ],
    howItWorks: [
      `Check today's active ${targetEntity} target in the ${eventName} event panel.`,
      `Travel to the target area and open your in-game Camera until the ${targetEntity} registers on screen.`,
      'Snap a photo of the target so the matching reward bubble spawns nearby.',
      'Pop or touch the reward bubble to claim that day\'s seasonal decoration.',
    ],
    redditKeywords: [
      targetEntity.toLowerCase(),
      `${slugify(targetEntity).replace(/-/g, ' ')} location`,
      `${eventName.toLowerCase()} treasure hunt`,
    ],
    locales: {
      en: {
        title: `Heartopia ${targetEntity} Locations (Days 1–${total}): ${eventName} Daily Hunt`,
        description: `Track all ${total} daily ${targetEntity} photo targets and reward bubbles in Heartopia ${eventName} (${startDate} – ${endDate}) with an interactive checklist.`,
        eyebrow: `${total}-Day Daily Hunt Tracker`,
        h1: `Heartopia ${targetEntity} Locations (Days 1–${total})`,
        intro: `During ${eventName}, ${total} daily ${targetEntity} targets unlock one per day starting ${startDate}. Photograph each target and pop the spawned reward bubble before ${endDate}.`,
        backEvent: `${eventName} Guide`,
        allEvents: 'All Events',
        checklistTitle: `${total}-Day Target Checklist`,
        searchPlaceholder: 'Filter by day, color, or landmark...',
        filterAll: `All ${total}`,
        filterVerified: 'Confirmed',
        filterRemaining: 'Unchecked',
        markDone: 'Mark collected',
        markedDone: 'Collected ✓',
        dayLabel: 'Day',
        unlockLabel: 'Unlocks',
        locationLabel: `${targetEntity} Location`,
        bubbleLabel: 'Reward Bubble',
        statusVerified: 'Confirmed',
        statusUnlocked: 'Unlocked · Verifying',
        statusScheduled: 'Scheduled',
        pendingLocation: 'Unlocked in game — exact landmark is being verified before publishing.',
        pendingBubble: 'Spawns near the target right after snapping a valid camera photo.',
        scheduledLocation: 'Unlocks at 6:00 AM Server Time on the listed date.',
        scheduledBubble: 'Spawns after photographing that day\'s target.',
        stepsTitle: 'How to Complete Each Day',
        prereqTitle: 'Before You Search',
        faqTitle: `${targetEntity} Daily Hunt FAQ`,
        faqs: [
          [
            `Can I catch up on missed ${targetEntity} days later?`,
            `Yes. Targets unlock one per day from ${startDate} through ${lastUnlock}, and unlocked targets remain collectible until ${endDate} at 5:59 AM (Server Time).`,
          ],
          [
            'Do I receive the decoration right after taking the photo?',
            'Taking the photo spawns a separate reward bubble nearby. Walk up and collect that bubble to receive the seasonal decoration.',
          ],
        ],
      },
      'zh-tw': {
        title: `心動小鎮 ${targetEntity} 位置總覽（第 1–${total} 天）：${eventName} 每日尋寶`,
        description: `整理心動小鎮（Heartopia）${eventName} 共 ${total} 天 ${targetEntity} 每日拍照位置、獎勵泡泡與互動打卡清單。`,
        eyebrow: `${total} 天每日尋寶清單`,
        h1: `心動小鎮 ${targetEntity} 位置（第 1–${total} 天）`,
        intro: `${eventName} 自 ${startDate} 起每日解鎖 1 個 ${targetEntity} 拍照目標（共 ${total} 天）。拍下當日目標並拾取生成的獎勵泡泡即可於 ${endDate} 前集齊獎勵。`,
        backEvent: `返回 ${eventName} 總攻略`,
        allEvents: '所有活動',
        checklistTitle: `${total} 天每日打卡清單`,
        searchPlaceholder: '搜尋天數、顏色或地標...',
        filterAll: `全部 ${total} 天`,
        filterVerified: '已核實',
        filterRemaining: '尚未打卡',
        markDone: '標記已收集',
        markedDone: '已收集 ✓',
        dayLabel: '第',
        daySuffix: '天',
        unlockLabel: '解鎖日期',
        locationLabel: '目標位置',
        bubbleLabel: '獎勵泡泡',
        statusVerified: '已核實',
        statusUnlocked: '已解鎖 · 核實中',
        statusScheduled: '待解鎖',
        pendingLocation: '遊戲內已解鎖，正進行多源座標核實後自動同步。',
        pendingBubble: '對準當日目標拍照後於附近生成獎勵泡泡。',
        scheduledLocation: '將於表列日期伺服器時間 06:00 解鎖。',
        scheduledBubble: '拍下當日目標後於附近出現。',
        stepsTitle: '每日尋寶步驟',
        prereqTitle: '參加前準備',
        faqTitle: `${targetEntity} 尋寶常見問題`,
        faqs: [
          ['錯過當天可以補拍嗎？', `可以，自 ${startDate} 至 ${lastUnlock} 逐日解鎖，已解鎖目標可補收集至 ${endDate} 05:59（伺服器時間）。`],
          ['拍完照就能直接拿獎勵嗎？', '拍照會觸發附近的獎勵泡泡，記得上前拾取泡泡才算領取成功。'],
        ],
      },
      ja: {
        title: `ハートピア ${targetEntity} 場所一覧（1〜${total}日目）：${eventName} 宝探し`,
        description: `ハートピア（Heartopia）${eventName} の${total}日間 ${targetEntity} 場所・報酬バブル・進捗チェックリスト。`,
        eyebrow: `${total}日間 宝探しトラッカー`,
        h1: `ハートピア ${targetEntity} 場所一覧（1〜${total}日目）`,
        intro: `${eventName} では ${startDate} から毎日1つずつ計${total}種の ${targetEntity} が解放されます。撮影して出現する報酬バブルを ${endDate} までに回収しましょう。`,
        backEvent: `${eventName} 攻略へ`,
        allEvents: 'イベント一覧',
        checklistTitle: `${total}日間チェックリスト`,
        searchPlaceholder: '日数・色・目印で検索...',
        filterAll: `全${total}日`,
        filterVerified: '確認済み',
        filterRemaining: '未回収',
        markDone: '回収済みにする',
        markedDone: '回収済み ✓',
        dayLabel: 'Day',
        unlockLabel: '解放日',
        locationLabel: '出現場所',
        bubbleLabel: '報酬バブル',
        statusVerified: '確認済み',
        statusUnlocked: '解放済み・確認中',
        statusScheduled: '解放待ち',
        pendingLocation: 'ゲーム内で解放済み。確認でき次第自動で反映されます。',
        pendingBubble: '撮影成功後に付近へ報酬バブルが出現します。',
        scheduledLocation: '記載日のサーバー時間 6:00 に解放されます。',
        scheduledBubble: '撮影成功後に付近へ出現します。',
        stepsTitle: '手順とポイント',
        prereqTitle: '参加条件',
        faqTitle: 'よくある質問',
        faqs: [
          ['当日逃しても後から回収できますか？', `はい。${startDate}〜${lastUnlock}に毎日解放され、${endDate} 5:59まで回収可能です。`],
        ],
      },
      id: {
        title: `Lokasi ${targetEntity} Heartopia (Hari 1–${total}): ${eventName}`,
        description: `Daftar lokasi ${total} target foto harian ${targetEntity} dan gelembung hadiah untuk event Heartopia ${eventName}.`,
        eyebrow: `Checklist ${total} Hari`,
        h1: `Lokasi ${targetEntity} (Hari 1–${total})`,
        intro: `Selama ${eventName}, ${total} target ${targetEntity} terbuka satu per hari mulai ${startDate}. Foto setiap target dan ambil gelembung hadiahnya sebelum ${endDate}.`,
        backEvent: `Panduan ${eventName}`,
        allEvents: 'Semua Event',
        checklistTitle: `Checklist ${total} Hari`,
        searchPlaceholder: 'Cari hari, warna, atau lokasi...',
        filterAll: `Semua ${total}`,
        filterVerified: 'Terverifikasi',
        filterRemaining: 'Belum diambil',
        markDone: 'Tandai selesai',
        markedDone: 'Terkumpul ✓',
        dayLabel: 'Hari',
        unlockLabel: 'Terbuka',
        locationLabel: 'Lokasi Target',
        bubbleLabel: 'Gelembung Hadiah',
        statusVerified: 'Terverifikasi',
        statusUnlocked: 'Terbuka · Diverifikasi',
        statusScheduled: 'Terjadwal',
        pendingLocation: 'Sudah terbuka di game — lokasi pasti sedang diverifikasi otomatis.',
        pendingBubble: 'Muncul di dekat target setelah berhasil difoto.',
        scheduledLocation: 'Terbuka pukul 06.00 Waktu Server pada tanggal tertera.',
        scheduledBubble: 'Muncul setelah memotret target hari tersebut.',
        stepsTitle: 'Cara Menyelesaikan',
        prereqTitle: 'Syarat Masuk',
        faqTitle: 'FAQ',
        faqs: [
          ['Apakah hari yang terlewat bisa dikejar nanti?', `Ya, seluruh target terbuka dapat dikumpulkan hingga ${endDate} pukul 05.59 Waktu Server.`],
        ],
      },
      'pt-br': {
        title: `Locais de ${targetEntity} em Heartopia (Dias 1–${total}): ${eventName}`,
        description: `Acompanhe todos os ${total} alvos fotográficos diários de ${targetEntity} e bolhas de recompensa em Heartopia ${eventName}.`,
        eyebrow: `Checklist (${total} Dias)`,
        h1: `Locais de ${targetEntity} (Dias 1–${total})`,
        intro: `Durante ${eventName}, ${total} alvos diários de ${targetEntity} liberam um por dia a partir de ${startDate}. Fotografe cada alvo e abra a bolha de recompensa antes de ${endDate}.`,
        backEvent: `Guia ${eventName}`,
        allEvents: 'Todos os Eventos',
        checklistTitle: `Checklist de ${total} Dias`,
        searchPlaceholder: 'Filtrar por dia, cor ou ponto...',
        filterAll: `Todos os ${total}`,
        filterVerified: 'Confirmados',
        filterRemaining: 'Pendentes',
        markDone: 'Marcar coletado',
        markedDone: 'Coletado ✓',
        dayLabel: 'Dia',
        unlockLabel: 'Libera em',
        locationLabel: 'Local do Alvo',
        bubbleLabel: 'Bolha de Recompensa',
        statusVerified: 'Confirmado',
        statusUnlocked: 'Liberado · Em verificação',
        statusScheduled: 'Agendado',
        pendingLocation: 'Liberado no jogo — ponto exato em verificação automática.',
        pendingBubble: 'Surge perto do alvo logo após tirar a foto.',
        scheduledLocation: 'Libera às 06:00 (horário do servidor) na data indicada.',
        scheduledBubble: 'Surge após fotografar o alvo do dia.',
        stepsTitle: 'Como Concluir',
        prereqTitle: 'Requisitos',
        faqTitle: 'FAQ',
        faqs: [
          ['Posso recuperar dias perdidos depois?', `Sim, todos os alvos liberados ficam disponíveis até ${endDate} às 05:59 (horário do servidor).`],
        ],
      },
    },
    routes,
  };
}

function registerHuntSource(huntObj) {
  const cfg = fs.existsSync(sourcesPath)
    ? JSON.parse(fs.readFileSync(sourcesPath, 'utf8'))
    : { schemaVersion: 1, competitorWatchConfig: 'config/competitor-watch.json', hunts: {} };
  if (cfg.hunts[huntObj.id]) return false;

  const entitySlug = slugify(huntObj.targetEntity);
  cfg.hunts[huntObj.id] = {
    zhEntityKeywords: [],
    enEntityKeywords: [huntObj.targetEntity.toLowerCase(), entitySlug.replace(/-/g, ' ')],
    competitorUrlKeywords: [
      entitySlug,
      `${entitySlug}-location`,
      `${entitySlug}-locations`,
      huntObj.eventSlug,
      'treasure-hunt',
    ],
    trustedSources: [],
  };
  fs.writeFileSync(sourcesPath, `${JSON.stringify(cfg, null, 2)}\n`, 'utf8');
  return true;
}

function injectParentEventLink(huntObj) {
  const parentPath = path.join(root, 'events', huntObj.eventSlug, 'index.html');
  if (!fs.existsSync(parentPath)) return false;
  let html = fs.readFileSync(parentPath, 'utf8');
  const href = `/events/${huntObj.eventSlug}/${huntObj.slug}/`;
  if (html.includes(href)) return false;

  const linkHtml = `<a class="rounded-lg bg-cozy-coral px-4 py-2.5 text-cozy-bark hover:bg-cozy-peach" href="${href}">${huntObj.total}-Day ${huntObj.targetEntity} Tracker &rarr;</a>\n                `;
  if (html.includes('href="/events/">All Events</a>')) {
    html = html.replace(
      /(<a[^>]+href="\/events\/">All Events<\/a>)/,
      `${linkHtml}$1`,
    );
    fs.writeFileSync(parentPath, html, 'utf8');
    return true;
  }
  return false;
}

async function fetchSteamNews(count = 6) {
  const url = `https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=${STEAM_APPID}&count=${count}&maxlength=0`;
  const res = await fetch(url, {
    headers: { 'user-agent': 'HeartopiaLifeEventBootstrapper/1.0 (+https://heartopia.life/)' },
    signal: AbortSignal.timeout(15000),
  });
  if (!res.ok) throw new Error(`Steam News API HTTP ${res.status}`);
  const data = await res.json();
  return data?.appnews?.newsitems || [];
}

export async function bootstrapDailyHunts({
  todayIso = new Date().toISOString().slice(0, 10),
  dryRun = false,
  newsItems = null,
} = {}) {
  const knownEvents = fs.existsSync(eventsPath)
    ? (JSON.parse(fs.readFileSync(eventsPath, 'utf8')).events || [])
    : [];
  const items = newsItems || await fetchSteamNews(6);
  const bootstrapped = [];

  fs.mkdirSync(huntsDir, { recursive: true });
  for (const item of items) {
    const detected = detectDailyHuntFromAnnouncement(item, knownEvents);
    if (!detected) continue;
    // Ignore already-ended past events
    if (detected.endDate && detected.endDate < todayIso) continue;

    const targetJson = path.join(huntsDir, `${detected.eventSlug}.json`);
    if (fs.existsSync(targetJson)) continue;

    const huntObj = buildHuntConfigObject(detected, todayIso);
    assertNoBlockedFields(huntObj, `data/daily-hunts/${detected.eventSlug}.json`);

    if (!dryRun) {
      fs.writeFileSync(targetJson, `${JSON.stringify(huntObj, null, 2)}\n`, 'utf8');
      registerHuntSource(huntObj);
      injectParentEventLink(huntObj);
    }
    bootstrapped.push({
      id: huntObj.id,
      eventSlug: huntObj.eventSlug,
      slug: huntObj.slug,
      targetEntity: huntObj.targetEntity,
      total: huntObj.total,
      startDate: huntObj.startDate,
      endDate: huntObj.endDate,
    });
  }

  if (bootstrapped.length && !dryRun) {
    buildAllDailyHunts({ todayIso, dryRun: false });
  }
  return { checkedAt: todayIso, bootstrapped };
}

async function main() {
  const dryRun = process.argv.includes('--dry-run');
  const asOfIdx = process.argv.indexOf('--as-of');
  const todayIso = asOfIdx >= 0 && process.argv[asOfIdx + 1]
    ? process.argv[asOfIdx + 1]
    : new Date().toISOString().slice(0, 10);

  const result = await bootstrapDailyHunts({ todayIso, dryRun });
  if (process.env.GITHUB_OUTPUT) {
    fs.appendFileSync(process.env.GITHUB_OUTPUT, `bootstrapped_count=${result.bootstrapped.length}\n`);
  }
  console.log(JSON.stringify(result, null, 2));
}

if (process.argv[1] && path.resolve(process.argv[1]) === import.meta.filename) {
  main().catch((err) => {
    console.error(err);
    process.exitCode = 1;
  });
}
