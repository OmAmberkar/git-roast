export const STORAGE_KEY = 'git_roast_progress_v1';
export const SCHEMA_VERSION = 1;

export const ACHIEVEMENTS = [
  {
    id: 'first_blood',
    name: 'First Blood',
    desc: 'Complete your first repository roast.',
  },
  {
    id: 'secret_hunter',
    name: 'Secret Hunter',
    desc: 'Uncover a secret, .env, or private key finding.',
  },
  {
    id: 'clean_sheet',
    name: 'Clean Sheet',
    desc: 'Scan a repository with a 0% lameness score.',
  },
  {
    id: 'night_owl',
    name: 'Night Owl',
    desc: 'Execute a roast between midnight and 5:00 AM.',
  },
  {
    id: 'collector',
    name: 'Collector',
    desc: 'Roast 10 distinct GitHub repositories.',
  },
  {
    id: 'trash_compactor',
    name: 'Trash Compactor',
    desc: 'Find a Dumpster Fire or Trash Tier repo (76+ score).',
  },
  {
    id: 'streak_3',
    name: 'Streak Operator',
    desc: 'Maintain a 3-day consecutive roasting streak.',
  },
];

export const ACHIEVEMENT_MAP = Object.fromEntries(
  ACHIEVEMENTS.map((a) => [a.id, a])
);

export function getRankForScore(rawScore) {
  const score = Math.max(0, Math.min(100, Number(rawScore) || 0));
  if (score === 0) {
    return {
      id: 'immaculate',
      title: 'Immaculate',
      badge: 'S+',
      tierClass: 'rank-immaculate',
      subtitle: 'Zero findings detected',
    };
  }
  if (score <= 15) {
    return {
      id: 'clean_build',
      title: 'Clean Build',
      badge: 'A',
      tierClass: 'rank-clean',
      subtitle: 'Minimal issues found',
    };
  }
  if (score <= 35) {
    return {
      id: 'suspicious',
      title: 'Suspicious',
      badge: 'B',
      tierClass: 'rank-suspicious',
      subtitle: 'Minor code smells detected',
    };
  }
  if (score <= 55) {
    return {
      id: 'spaghetti',
      title: 'Spaghetti',
      badge: 'C',
      tierClass: 'rank-spaghetti',
      subtitle: 'Refactor recommended',
    };
  }
  if (score <= 75) {
    return {
      id: 'hazard_zone',
      title: 'Hazard Zone',
      badge: 'D',
      tierClass: 'rank-hazard',
      subtitle: 'Significant faults detected',
    };
  }
  if (score <= 90) {
    return {
      id: 'dumpster_fire',
      title: 'Dumpster Fire',
      badge: 'F',
      tierClass: 'rank-dumpster',
      subtitle: 'Critical issues across repo',
    };
  }
  return {
    id: 'trash_tier',
    title: 'Trash Tier',
    badge: 'F-',
    tierClass: 'rank-trash',
    subtitle: 'Severe maintainability issues',
  };
}

export function getLevelInfo(rawXp) {
  const totalXp = Math.max(0, Math.floor(Number(rawXp) || 0));
  let level = 1;
  let remaining = totalXp;
  let needed = 100;

  while (remaining >= needed) {
    remaining -= needed;
    level += 1;
    needed = 100 + (level - 1) * 50;
  }

  return {
    level,
    currentLevelXp: remaining,
    nextLevelXp: needed,
    progressPct: Math.min(100, Math.round((remaining / needed) * 100)),
    totalXp,
  };
}

export function normalizeRepoSlug(repoUrl) {
  if (!repoUrl || typeof repoUrl !== 'string') return 'unknown/repo';
  const match = repoUrl.trim().match(/github\.com\/([^/\s]+)\/([^/\s?#]+)/i);
  if (!match) {
    // A deployed site: key it by hostname so https://x.com and https://x.com/a count once.
    try {
      const withScheme = /^[a-z]+:\/\//i.test(repoUrl.trim()) ? repoUrl.trim() : `https://${repoUrl.trim()}`;
      return `site:${new URL(withScheme).hostname.toLowerCase()}`;
    } catch {
      return repoUrl.trim().toLowerCase();
    }
  }
  const owner = match[1].toLowerCase();
  const repo = match[2].replace(/\.git$/i, '').toLowerCase();
  return `${owner}/${repo}`;
}

export function toLocalDateKey(date = new Date()) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function diffDaysLocal(prevKey, nextKey) {
  if (!prevKey || !nextKey) return null;
  const [py, pm, pd] = prevKey.split('-').map(Number);
  const [ny, nm, nd] = nextKey.split('-').map(Number);
  if (!py || !pm || !pd || !ny || !nm || !nd) return null;
  const prevMs = new Date(py, pm - 1, pd).getTime();
  const nextMs = new Date(ny, nm - 1, nd).getTime();
  return Math.round((nextMs - prevMs) / 86400000);
}

export function createDefaultProgress() {
  return {
    schemaVersion: SCHEMA_VERSION,
    xp: 0,
    totalRoasts: 0,
    reposRoasted: [],
    achievements: [],
    streak: {
      count: 0,
      lastDate: null,
    },
    leaderboard: [],
    muted: null,
  };
}

export function loadProgress() {
  if (typeof window === 'undefined') return createDefaultProgress();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return createDefaultProgress();
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || parsed.schemaVersion !== SCHEMA_VERSION) {
      return createDefaultProgress();
    }
    const defaults = createDefaultProgress();
    return {
      ...defaults,
      ...parsed,
      schemaVersion: SCHEMA_VERSION,
      xp: Math.max(0, Number(parsed.xp) || 0),
      totalRoasts: Math.max(0, Number(parsed.totalRoasts) || 0),
      reposRoasted: Array.isArray(parsed.reposRoasted) ? parsed.reposRoasted : [],
      achievements: Array.isArray(parsed.achievements) ? parsed.achievements : [],
      streak: {
        count: Math.max(0, Number(parsed.streak?.count) || 0),
        lastDate: typeof parsed.streak?.lastDate === 'string' ? parsed.streak.lastDate : null,
      },
      leaderboard: Array.isArray(parsed.leaderboard) ? parsed.leaderboard : [],
      muted: typeof parsed.muted === 'boolean' ? parsed.muted : null,
    };
  } catch {
    return createDefaultProgress();
  }
}

export function saveProgress(progress) {
  if (typeof window === 'undefined') return;
  try {
    const payload = {
      ...progress,
      schemaVersion: SCHEMA_VERSION,
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
  } catch {
    // Ignore storage quota or private-mode errors gracefully
  }
}

export function resolveInitialMuted(progress) {
  if (typeof progress?.muted === 'boolean') return progress.muted;
  if (typeof window === 'undefined') return false;
  return window.matchMedia('(max-width: 768px), (pointer: coarse)').matches;
}

export function recordRoastProgress(prevProgress, { repoUrl, roastData, now = new Date() }) {
  const prev = prevProgress || createDefaultProgress();
  const slug = normalizeRepoSlug(repoUrl);
  const isNewRepo = !prev.reposRoasted.includes(slug);
  const score = Math.max(0, Math.min(100, Number(roastData?.score) || 0));
  const faultCount = Math.max(0, Number(roastData?.fault_count) || 0);
  const findings = Array.isArray(roastData?.findings) ? roastData.findings : [];

  // XP calculation: base + new repo bonus + fault discovery + AI bonus
  const baseXp = 25;
  const newRepoBonus = isNewRepo ? 50 : 0;
  const faultBonus = Math.min(150, faultCount * 10);
  const aiBonus = roastData?.source === 'ai+checks' ? 15 : 0;
  const xpGained = baseXp + newRepoBonus + faultBonus + aiBonus;

  const prevLevel = getLevelInfo(prev.xp).level;
  const nextXp = prev.xp + xpGained;
  const nextLevel = getLevelInfo(nextXp).level;
  const leveledUp = nextLevel > prevLevel;

  // Daily streak
  const todayKey = toLocalDateKey(now);
  const dayDiff = diffDaysLocal(prev.streak?.lastDate, todayKey);
  let nextStreakCount = 1;
  if (dayDiff === 0) {
    nextStreakCount = Math.max(1, prev.streak?.count || 1);
  } else if (dayDiff === 1) {
    nextStreakCount = (prev.streak?.count || 0) + 1;
  }

  const nextRepos = isNewRepo ? [...prev.reposRoasted, slug] : prev.reposRoasted;
  const nextTotalRoasts = prev.totalRoasts + 1;

  // Achievement checks
  const unlockedSet = new Set(prev.achievements);
  const newlyUnlocked = [];
  const unlock = (id) => {
    if (!unlockedSet.has(id) && ACHIEVEMENT_MAP[id]) {
      unlockedSet.add(id);
      newlyUnlocked.push(ACHIEVEMENT_MAP[id]);
    }
  };

  if (nextTotalRoasts >= 1) unlock('first_blood');
  if (
    findings.some((f) =>
      ['secret', 'committed_env', 'committed_keys', 'exposed_env', 'exposed_git'].includes(f.id)
    )
  ) {
    unlock('secret_hunter');
  }
  if (score === 0) unlock('clean_sheet');
  const hour = now.getHours();
  if (hour >= 0 && hour < 5) unlock('night_owl');
  if (nextRepos.length >= 10) unlock('collector');
  if (score >= 76) unlock('trash_compactor');
  if (nextStreakCount >= 3) unlock('streak_3');

  // Local leaderboard (top 8 distinct repos by score desc)
  const rank = getRankForScore(score);
  const existingRest = (prev.leaderboard || []).filter((item) => item.repo !== slug);
  const entry = {
    repo: slug,
    url: repoUrl,
    score,
    rankTitle: rank.title,
    rankBadge: rank.badge,
    faultCount,
    roastedAt: now.toISOString(),
  };
  const nextLeaderboard = [...existingRest, entry]
    .sort((a, b) => b.score - a.score || b.faultCount - a.faultCount)
    .slice(0, 8);

  const nextProgress = {
    ...prev,
    schemaVersion: SCHEMA_VERSION,
    xp: nextXp,
    totalRoasts: nextTotalRoasts,
    reposRoasted: nextRepos,
    achievements: Array.from(unlockedSet),
    streak: {
      count: nextStreakCount,
      lastDate: todayKey,
    },
    leaderboard: nextLeaderboard,
  };

  saveProgress(nextProgress);

  return {
    nextProgress,
    summary: {
      xpGained,
      isNewRepo,
      leveledUp,
      prevLevel,
      newLevel: nextLevel,
      rank,
      newlyUnlocked,
      streakCount: nextStreakCount,
      breakdown: {
        baseXp,
        newRepoBonus,
        faultBonus,
        aiBonus,
      },
    },
  };
}
