// Saved reports live in the browser (localStorage). No server or database is involved.
import { normalizeRepoSlug } from './gamification';

export const REPORTS_KEY = 'git_roast_reports_v1';
export const MAX_SAVED_REPORTS = 20;

export function loadReports() {
  if (typeof window === 'undefined') return [];
  try {
    const parsed = JSON.parse(window.localStorage.getItem(REPORTS_KEY) || '[]');
    return Array.isArray(parsed) ? parsed.filter((r) => r && r.slug && r.data) : [];
  } catch {
    return [];
  }
}

// Keeps the newest report per target, capped at MAX_SAVED_REPORTS.
// If the browser's storage is full, the oldest reports are dropped until it fits.
export function saveReport(repoUrl, data) {
  if (typeof window === 'undefined' || !data) return loadReports();
  const url = String(repoUrl || '').trim();
  const slug = normalizeRepoSlug(url);
  const entry = { slug, url, savedAt: new Date().toISOString(), score: data.score, data };
  let list = [entry, ...loadReports().filter((r) => r.slug !== slug)].slice(0, MAX_SAVED_REPORTS);
  while (list.length > 0) {
    try {
      window.localStorage.setItem(REPORTS_KEY, JSON.stringify(list));
      break;
    } catch {
      list = list.slice(0, -1);
    }
  }
  return list;
}
