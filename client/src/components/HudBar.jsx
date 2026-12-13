import React, { useEffect, useState } from 'react';
import { ACHIEVEMENTS, getLevelInfo } from '../utils/gamification';
import './styles/HudBar.css';

const ProfileIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="8" r="4" />
    <path d="M4 20c0-3.8 3.6-6 8-6s8 2.2 8 6" />
  </svg>
);

const SunIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
  </svg>
);

const MoonIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
  </svg>
);

const VolumeOnIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
    <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
    <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
  </svg>
);

const VolumeOffIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
    <line x1="22" y1="9" x2="16" y2="15" />
    <line x1="16" y1="9" x2="22" y2="15" />
  </svg>
);

export const StatusLine = ({ progress }) => {
  const levelInfo = getLevelInfo(progress?.xp || 0);
  const xpToNext = Math.max(0, levelInfo.nextLevelXp - levelInfo.currentLevelXp);
  const streakCount = progress?.streak?.count || 0;

  return (
    <div className="status-line-wrap" aria-label="Progress status">
      <p className="status-line-text">
        <span>Level {levelInfo.level}</span>
        <span aria-hidden="true"> · </span>
        <span>{xpToNext} XP to next</span>
        {streakCount > 0 && (
          <>
            <span aria-hidden="true"> · </span>
            <span>{streakCount}d streak</span>
          </>
        )}
      </p>
      <div
        className="status-progress-line"
        role="progressbar"
        aria-valuenow={levelInfo.progressPct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Level XP progress"
      >
        <div
          className="status-progress-fill"
          style={{ width: `${levelInfo.progressPct}%` }}
        />
      </div>
    </div>
  );
};

const HudBar = ({
  progress,
  muted,
  onToggleMute,
  canInstall,
  onInstallApp,
  onSelectRepo,
  toasts,
  onDismissToast,
}) => {
  const [profileOpen, setProfileOpen] = useState(false);
  const [tab, setTab] = useState('badges'); // 'badges' | 'leaderboard'
  const [theme, setTheme] = useState('dark');

  useEffect(() => {
    setTheme(document.documentElement.getAttribute('data-theme') === 'day' ? 'day' : 'dark');
  }, []);

  const toggleTheme = () => {
    const next = theme === 'day' ? 'dark' : 'day';
    document.documentElement.setAttribute('data-theme', next);
    try {
      localStorage.setItem('gr_theme', next);
    } catch {
      // storage may be blocked; the theme still applies for this visit
    }
    setTheme(next);
  };

  const levelInfo = getLevelInfo(progress?.xp || 0);
  const unlockedIds = new Set(progress?.achievements || []);
  const streakCount = progress?.streak?.count || 0;
  const leaderboard = progress?.leaderboard || [];
  const totalRoasts = progress?.totalRoasts || 0;

  return (
    <>
      <div className="corner-controls" role="toolbar" aria-label="App controls">
        <button
          type="button"
          className={`corner-icon-btn ${profileOpen ? 'active' : ''}`}
          onClick={() => setProfileOpen((prev) => !prev)}
          aria-expanded={profileOpen}
          aria-label="Open profile"
          title="Profile"
        >
          <ProfileIcon />
        </button>

        <button
          type="button"
          className="corner-icon-btn"
          onClick={toggleTheme}
          aria-label={theme === 'day' ? 'Switch to dark theme' : 'Switch to day theme'}
          title={theme === 'day' ? 'Dark theme' : 'Day theme'}
        >
          {theme === 'day' ? <MoonIcon /> : <SunIcon />}
        </button>

        <button
          type="button"
          className={`corner-icon-btn ${muted ? 'is-muted' : ''}`}
          onClick={onToggleMute}
          aria-pressed={muted}
          aria-label={muted ? 'Unmute sound effects' : 'Mute sound effects'}
          title={muted ? 'Unmute sound' : 'Mute sound'}
        >
          {muted ? <VolumeOffIcon /> : <VolumeOnIcon />}
        </button>
      </div>

      {profileOpen && (
        <div
          className="profile-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Profile"
          onClick={() => setProfileOpen(false)}
        >
          <div className="profile-panel" onClick={(e) => e.stopPropagation()}>
            <div className="profile-header">
              <div>
                <h2 className="profile-title">Profile</h2>
                <p className="profile-subtitle">
                  Level {levelInfo.level} · {levelInfo.totalXp} total XP
                </p>
              </div>
              <button
                type="button"
                className="profile-close-btn"
                onClick={() => setProfileOpen(false)}
                aria-label="Close profile"
              >
                ×
              </button>
            </div>

            <div className="profile-progress-wrap">
              <div className="profile-progress-labels">
                <span>Progress to Level {levelInfo.level + 1}</span>
                <span>{levelInfo.currentLevelXp} / {levelInfo.nextLevelXp} XP</span>
              </div>
              <div className="status-progress-line">
                <div
                  className="status-progress-fill"
                  style={{ width: `${levelInfo.progressPct}%` }}
                />
              </div>
            </div>

            <div className="profile-summary-grid">
              <div className="profile-stat-item">
                <span className="profile-stat-label">Streak</span>
                <span className="profile-stat-val">
                  {streakCount} {streakCount === 1 ? 'day' : 'days'}
                </span>
              </div>
              <div className="profile-stat-item">
                <span className="profile-stat-label">Repositories</span>
                <span className="profile-stat-val">{progress?.reposRoasted?.length || 0}</span>
              </div>
              <div className="profile-stat-item">
                <span className="profile-stat-label">Total scans</span>
                <span className="profile-stat-val">{totalRoasts}</span>
              </div>
            </div>

            <div className="profile-tabs" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'badges'}
                className={`profile-tab-btn ${tab === 'badges' ? 'active' : ''}`}
                onClick={() => setTab('badges')}
              >
                Badges ({unlockedIds.size}/{ACHIEVEMENTS.length})
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'leaderboard'}
                className={`profile-tab-btn ${tab === 'leaderboard' ? 'active' : ''}`}
                onClick={() => setTab('leaderboard')}
              >
                Leaderboard ({leaderboard.length})
              </button>
            </div>

            {tab === 'badges' ? (
              <ul className="badges-list">
                {ACHIEVEMENTS.map((ach) => {
                  const unlocked = unlockedIds.has(ach.id);
                  return (
                    <li
                      key={ach.id}
                      className={`badge-item ${unlocked ? 'unlocked' : 'locked'}`}
                    >
                      <span className="badge-status-mark" aria-hidden="true">
                        {unlocked ? '✓' : '—'}
                      </span>
                      <div className="badge-info">
                        <strong>{ach.name}</strong>
                        <p>{ach.desc}</p>
                      </div>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <div className="leaderboard-body">
                {leaderboard.length === 0 ? (
                  <p className="leaderboard-empty">
                    No repositories scanned yet.
                  </p>
                ) : (
                  <ul className="leaderboard-list">
                    {leaderboard.map((item, idx) => (
                      <li key={item.repo} className="leaderboard-row">
                        <span className="lb-rank">{idx + 1}.</span>
                        <button
                          type="button"
                          className="lb-repo-btn"
                          onClick={() => {
                            if (onSelectRepo) onSelectRepo(item.url);
                            setProfileOpen(false);
                          }}
                          title="Load repository URL"
                        >
                          <span className="lb-repo-name">{item.repo}</span>
                          <span className="lb-repo-meta">
                            {item.rankTitle} · {item.faultCount} {item.faultCount === 1 ? 'fault' : 'faults'}
                          </span>
                        </button>
                        <span className="lb-score">{item.score}%</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {canInstall && (
              <div className="profile-footer-actions">
                <button
                  type="button"
                  className="profile-install-btn"
                  onClick={onInstallApp}
                >
                  Install app
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {toasts?.length > 0 && (
        <div className="toast-stack" role="status" aria-live="polite">
          {toasts.map((toast) => (
            <div key={toast.toastId} className="achievement-toast">
              <div className="toast-body">
                <span className="toast-kicker">Badge unlocked</span>
                <strong>{toast.name}</strong>
                <span className="toast-desc">{toast.desc}</span>
              </div>
              <button
                type="button"
                className="toast-close"
                onClick={() => onDismissToast(toast.toastId)}
                aria-label="Dismiss notification"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}
    </>
  );
};

export default HudBar;
