import fs from 'node:fs';
import path from 'node:path';
import { assertNoBlockedFields, buildAllDailyHunts, effectiveStatus } from './build-daily-hunts.mjs';

const root = path.resolve(import.meta.dirname, '..');
const huntsDir = path.join(root, 'data', 'daily-hunts');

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

async function fetchRedditLeads(keywords) {
  const leads = [];
  try {
    const res = await fetch('https://www.reddit.com/r/heartopia/new.json?limit=50', {
      headers: { 'user-agent': 'HeartopiaLifeDailyHuntSync/1.0 (+https://heartopia.life/)' },
      signal: AbortSignal.timeout(15000),
    });
    if (!res.ok) return leads;
    const json = await res.json();
    const lowerKw = (keywords || []).map((k) => k.toLowerCase());
    for (const child of json?.data?.children || []) {
      const p = child?.data || {};
      const title = String(p.title || '');
      const low = title.toLowerCase();
      if (lowerKw.some((kw) => low.includes(kw))) {
        leads.push({
          title,
          url: `https://www.reddit.com${p.permalink || ''}`,
          score: Number(p.score || 0),
          comments: Number(p.num_comments || 0),
        });
      }
    }
  } catch {
    // Non-fatal: Reddit may rate-limit CI runners.
  }
  return leads.slice(0, 10);
}

async function main() {
  const checkOnly = process.argv.includes('--check');
  const asOfIdx = process.argv.indexOf('--as-of');
  const todayIso = asOfIdx >= 0 && process.argv[asOfIdx + 1]
    ? process.argv[asOfIdx + 1]
    : new Date().toISOString().slice(0, 10);

  if (!fs.existsSync(huntsDir)) {
    console.log('No daily hunts configured.');
    return;
  }

  const report = { checkedAt: todayIso, hunts: [] };
  let totalNewlyUnlocked = 0;
  let totalPending = 0;

  for (const file of fs.readdirSync(huntsDir).filter((f) => f.endsWith('.json')).sort()) {
    const abs = path.join(huntsDir, file);
    const original = JSON.parse(fs.readFileSync(abs, 'utf8'));
    assertNoBlockedFields(original, `data/daily-hunts/${file}`);

    const activeWindow = (!original.startDate || todayIso >= original.startDate)
      && (!original.endDate || todayIso <= original.endDate);
    if (!activeWindow) continue;

    const { hunt, newlyUnlocked, pendingDays } = advanceHuntStatuses(original, todayIso);
    totalNewlyUnlocked += newlyUnlocked.length;
    totalPending += pendingDays.length;

    const changed = JSON.stringify(original) !== JSON.stringify(hunt);
    if (changed && !checkOnly) {
      fs.writeFileSync(abs, `${JSON.stringify(hunt, null, 2)}\n`, 'utf8');
    }

    const communityLeads = pendingDays.length && !process.argv.includes('--offline')
      ? await fetchRedditLeads(hunt.redditKeywords)
      : [];

    report.hunts.push({
      id: hunt.id,
      eventSlug: hunt.eventSlug,
      slug: hunt.slug,
      targetEntity: hunt.targetEntity,
      newlyUnlocked,
      pendingDays,
      communityLeads,
      dataUpdated: changed && !checkOnly,
    });
  }

  const rendered = buildAllDailyHunts({ todayIso, dryRun: checkOnly });
  report.renderedPages = rendered.length;

  const syncDir = process.env.HEARTOPIA_SYNC_DIR || '';
  if (syncDir) {
    fs.mkdirSync(syncDir, { recursive: true });
    const outPath = path.join(syncDir, 'daily-hunts-report.json');
    fs.writeFileSync(outPath, `${JSON.stringify(report, null, 2)}\n`, 'utf8');
    if (process.env.GITHUB_OUTPUT) {
      fs.appendFileSync(
        process.env.GITHUB_OUTPUT,
        `report_file=${outPath}\nnewly_unlocked=${totalNewlyUnlocked}\npending_count=${totalPending}\n`,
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
