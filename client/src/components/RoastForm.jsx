import React, { useState, useRef, useEffect, useCallback } from 'react';
import { motion, AnimatePresence, MotionConfig } from 'framer-motion';
import './styles/RoastForm.css';
import './styles/shared.css';
import InputView from './InputView';
import ReportView from './ReportView';
import LoadingOverlay from './LoadingOverlay';
import HudBar, { StatusLine } from './HudBar';
import { loadReports, saveReport } from '../utils/reportStore';
import {
  createDefaultProgress,
  loadProgress,
  saveProgress,
  resolveInitialMuted,
  recordRoastProgress,
} from '../utils/gamification';

const RoastForm = () => {
  // State
  const [repoUrl, setRepoUrl] = useState('');
  // Kept in memory only: never stored, never logged, cleared on reload.
  const [apiKey, setApiKey] = useState('');
  // 'auto' detects the provider from the key; otherwise the user picked one.
  const [aiProvider, setAiProvider] = useState('auto');
  const [loading, setLoading] = useState(false);
  // Live progress reported by the server while a roast is running
  const [scan, setScan] = useState({ percent: 0, stage: 'Starting' });
  const [roastData, setRoastData] = useState(null);
  const [roastSummary, setRoastSummary] = useState(null);
  const [error, setError] = useState(null);
  const [view, setView] = useState('input');
  // 'repo' roasts a GitHub repository; 'site' runs a passive check of a deployed site.
  const [mode, setMode] = useState('repo');

  // Gamification & audio preference state (persisted in a single localStorage key; never includes apiKey)
  const [progress, setProgress] = useState(createDefaultProgress);
  const [reports, setReports] = useState([]);
  const [muted, setMuted] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [installPrompt, setInstallPrompt] = useState(null);

  const mutedRef = useRef(muted);
  const loadingRef = useRef(loading);
  const entryPlayedRef = useRef(false);
  const bgAudioRef = useRef(null);
  const thinkingAudioRef = useRef(null);

  useEffect(() => {
    mutedRef.current = muted;
  }, [muted]);

  useEffect(() => {
    loadingRef.current = loading;
  }, [loading]);

  // Hydrate persisted progress, mute preference, and PWA install prompt on mount
  useEffect(() => {
    const loaded = loadProgress();
    setProgress(loaded);
    setReports(loadReports());
    const initialMuted = resolveInitialMuted(loaded);
    setMuted(initialMuted);
    mutedRef.current = initialMuted;

    if (typeof window !== 'undefined') {
      if (window.__deferredInstallPrompt) {
        setInstallPrompt(window.__deferredInstallPrompt);
      }
      const onPromptReady = () => {
        if (window.__deferredInstallPrompt) {
          setInstallPrompt(window.__deferredInstallPrompt);
        }
      };
      const onInstalled = () => {
        window.__deferredInstallPrompt = null;
        setInstallPrompt(null);
      };
      window.addEventListener('pwa-install-available', onPromptReady);
      window.addEventListener('appinstalled', onInstalled);
      return () => {
        window.removeEventListener('pwa-install-available', onPromptReady);
        window.removeEventListener('appinstalled', onInstalled);
      };
    }
  }, []);

  // Wake up backend on mount
  useEffect(() => {
    const wakeupBackend = async () => {
      try {
        const apiUrl = import.meta.env.PROD ? '' : 'http://127.0.0.1:8001';
        await fetch(`${apiUrl}/api/health`);
      } catch {
        // Silent wakeup failure; actual roast handles offline/server errors
      }
    };
    wakeupBackend();
  }, []);

  // Cleanup audio on unmount
  useEffect(() => {
    return () => {
      if (bgAudioRef.current) bgAudioRef.current.pause();
      if (thinkingAudioRef.current) thinkingAudioRef.current.pause();
    };
  }, []);

  const ensureAudioRefs = () => {
    if (!bgAudioRef.current) {
      bgAudioRef.current = new Audio('/audio/background sound.mp3');
      bgAudioRef.current.volume = 0.25;
      bgAudioRef.current.loop = true;
    }
    if (!thinkingAudioRef.current) {
      thinkingAudioRef.current = new Audio('/audio/cyber-10071.mp3');
      thinkingAudioRef.current.volume = 0.35;
      thinkingAudioRef.current.loop = true;
    }
  };

  // Audio functions
  const initAudio = () => {
    ensureAudioRefs();
    if (mutedRef.current) return;

    if (!entryPlayedRef.current) {
      entryPlayedRef.current = true;
      const entrySound = new Audio('/audio/on entry.mpeg');
      entrySound.volume = 0.35;
      entrySound.play().catch(() => {});
    }

    if (bgAudioRef.current.paused && !loadingRef.current) {
      bgAudioRef.current.play().catch(() => {});
    }
  };

  const playSound = (soundFile, volume = 0.5) => {
    if (mutedRef.current) return;
    const audio = new Audio(soundFile);
    audio.volume = volume;
    audio.play().catch(() => {});
  };

  const switchToThinkingMode = () => {
    if (bgAudioRef.current) bgAudioRef.current.pause();
    if (mutedRef.current) return;
    if (thinkingAudioRef.current) {
      thinkingAudioRef.current.currentTime = 0;
      thinkingAudioRef.current.play().catch(() => {});
    }
  };

  const switchToNormalMode = () => {
    if (thinkingAudioRef.current) {
      thinkingAudioRef.current.pause();
      thinkingAudioRef.current.currentTime = 0;
    }
    if (!mutedRef.current && bgAudioRef.current) {
      bgAudioRef.current.play().catch(() => {});
    }
  };

  const handleToggleMute = () => {
    ensureAudioRefs();
    // Compute the next value outside the state updater so side effects run once.
    const nextMuted = !mutedRef.current;
    mutedRef.current = nextMuted;
    setMuted(nextMuted);

    if (nextMuted) {
      if (bgAudioRef.current) bgAudioRef.current.pause();
      if (thinkingAudioRef.current) thinkingAudioRef.current.pause();
    } else if (loadingRef.current) {
      thinkingAudioRef.current?.play().catch(() => {});
    } else {
      bgAudioRef.current?.play().catch(() => {});
    }

    setProgress((prevProgress) => {
      const updated = { ...prevProgress, muted: nextMuted };
      saveProgress(updated);
      return updated;
    });
  };

  const handleInstallApp = async () => {
    const promptEvent = installPrompt || (typeof window !== 'undefined' ? window.__deferredInstallPrompt : null);
    if (!promptEvent) return;
    try {
      await promptEvent.prompt();
      const choice = await promptEvent.userChoice;
      if (choice?.outcome === 'accepted') {
        window.__deferredInstallPrompt = null;
        setInstallPrompt(null);
      }
    } catch {
      // Ignore user cancel or browser prompt error
    }
  };

  const dismissToast = useCallback((toastId) => {
    setToasts((prev) => prev.filter((t) => t.toastId !== toastId));
  }, []);

  const pushAchievementToasts = useCallback((achievements) => {
    if (!achievements || achievements.length === 0) return;
    const created = achievements.map((ach, idx) => ({
      ...ach,
      toastId: `${ach.id}-${Date.now()}-${idx}`,
    }));
    setToasts((prev) => [...prev, ...created]);
    created.forEach((item) => {
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.toastId !== item.toastId));
      }, 4800);
    });
  }, []);

  // Main API call
  const handleRoast = async (e) => {
    e.preventDefault();
    if (!repoUrl) return;

    playSound('/audio/button click 1.mp3');
    setLoading(true);
    setScan({ percent: 0, stage: 'Starting' });
    switchToThinkingMode();

    // Each roast gets an id; the server stores its progress under that id.
    const requestId =
      typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    const apiUrl = import.meta.env.PROD ? '' : 'http://127.0.0.1:8001';
    const pollTimer = setInterval(async () => {
      try {
        const res = await fetch(`${apiUrl}/api/progress/${requestId}`);
        if (res.ok) setScan(await res.json());
      } catch {
        // A missed poll is harmless; the next tick tries again.
      }
    }, 400);

    setError(null);
    setRoastData(null);
    setRoastSummary(null);

    window.dispatchEvent(
      new CustomEvent('toggle-glitch', { detail: { active: true } })
    );

    try {
      if (typeof navigator !== 'undefined' && navigator.onLine === false) {
        throw new Error('SCANNER_OFFLINE: Internet connection required to scan repositories.');
      }

      const headers = { 'Content-Type': 'application/json', 'X-Request-Id': requestId };
      if (apiKey.trim()) {
        headers['X-AI-Key'] = apiKey.trim();
        if (aiProvider !== 'auto') headers['X-AI-Provider'] = aiProvider;
      }

      const response = await fetch(`${apiUrl}/api/${mode === 'site' ? 'scan-site' : 'roast'}`, {
        method: 'POST',
        headers,
        body: JSON.stringify(
          mode === 'site' ? { url: repoUrl, authorized: true } : { repo_url: repoUrl }
        ),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const detail = errorData.detail || 'UNKNOWN_DESTRUCTION_ERROR';

        const detailMessages = {
          INVALID_GITHUB_URL: "That's not a GitHub repo URL. For any other website, pick LIVE SITE.",
          INVALID_API_KEY_FORMAT: "That API key doesn't look valid.",
          UNKNOWN_AI_PROVIDER: "Couldn't tell which AI this key belongs to. Pick its provider under the key.",
          RATE_LIMITED: 'Too many roasts in one minute. Give it a moment.',
          GEMINI_NOT_CONFIGURED: 'No AI key is set. Add your own key below for an AI roast.',
          INVALID_SITE_URL: "That doesn't look like a website address.",
          TARGET_NOT_PUBLIC: 'Only public websites can be scanned. Local and private addresses are blocked.',
          PORT_NOT_ALLOWED: 'Only ports 80, 443, 8080 and 8443 can be scanned.',
          HOST_NOT_FOUND: "That domain doesn't resolve. Check the spelling.",
          AUTHORIZATION_REQUIRED: 'Confirm you own the site, or have permission to test it.',
          CONNECTION_FAILED: "Couldn't connect to that site. Is it online?",
          REQUEST_FAILED: 'The site closed the connection or answered with something unreadable.',
          TLS_HANDSHAKE_FAILED: "The secure connection couldn't be set up. The TLS configuration is broken.",
          TOO_MANY_REDIRECTS: 'That site redirects in a loop.',
        };

        const statusMessages = {
          404: "I can't roast what I can't see. Is this repo private?",
          403: 'GitHub is tired of my insults. Rate limit hit.',
          502: "GitHub's servers are cringing too hard at your repo.",
        };

        throw new Error(detailMessages[detail] || statusMessages[response.status] || detail);
      }

      const data = await response.json();

      if (!data || !data.roast) {
        throw new Error('Received empty roast from server.');
      }

      const { nextProgress, summary } = recordRoastProgress(progress, {
        repoUrl,
        roastData: data,
      });
      setProgress(nextProgress);
      setRoastSummary(summary);
      pushAchievementToasts(summary.newlyUnlocked);

      setRoastData(data);
      setReports(saveReport(repoUrl, data));
      setView('result');
      switchToNormalMode();
      playSound('/audio/aggressive-tech-cyber-logo-452884.mp3', 0.6);
    } catch (err) {
      const msg =
        typeof navigator !== 'undefined' && navigator.onLine === false
          ? 'SCANNER_OFFLINE: Internet connection required to scan repositories.'
          : err.message;
      setError(msg);
      switchToNormalMode();
      playSound('/audio/button click 2.mp3');
    } finally {
      clearInterval(pollTimer);
      setLoading(false);
      window.dispatchEvent(
        new CustomEvent('toggle-glitch', { detail: { active: false } })
      );
    }
  };

  return (
    <MotionConfig reducedMotion="user">
      {/* Top-right corner icon controls, Profile panel, and plain toast notifications */}
      <HudBar
        progress={progress}
        muted={muted}
        onToggleMute={handleToggleMute}
        canInstall={Boolean(installPrompt)}
        onInstallApp={handleInstallApp}
        onSelectRepo={(url) => {
          setMode(/github\.com\//i.test(url) ? 'repo' : 'site');
          setRepoUrl(url);
          setView('input');
        }}
        reports={reports}
        onOpenReport={(entry) => {
          setMode(entry.slug.startsWith('site:') ? 'site' : 'repo');
          setRepoUrl(entry.url);
          setError(null);
          setRoastSummary(null);
          setRoastData(entry.data);
          setView('result');
        }}
        toasts={toasts}
        onDismissToast={dismissToast}
      />

      {loading && <LoadingOverlay percent={scan.percent} stage={scan.stage} mode={mode} />}

      <div className={`roast-container ${loading ? 'loading' : ''} ${view === 'result' ? 'full-screen-result' : ''}`}>

        {/* Big Header and quiet status line on Input Screen */}
        {view === 'input' && !loading && (
          <div className="header-container animate-header">
            <h1 className="valo-header" data-text="GIT_ROAST">GIT_ROAST</h1>
            <p className="sub-header">TERMINATE_CLEAN_CODE.exe</p>
            <StatusLine progress={progress} />
          </div>
        )}

        <AnimatePresence mode="wait">
          {!loading && (
            <motion.div
              key={view}
              className={`main-content ${view}`}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.25 }}
            >
              {view === 'input' ? (
                <InputView
                  repoUrl={repoUrl}
                  setRepoUrl={setRepoUrl}
                  apiKey={apiKey}
                  setApiKey={setApiKey}
                  aiProvider={aiProvider}
                  setAiProvider={setAiProvider}
                  mode={mode}
                  setMode={(next) => {
                    setMode(next);
                    setError(null);
                  }}
                  handleRoast={handleRoast}
                  loading={loading}
                  error={error}
                  initAudio={initAudio}
                />
              ) : (
                <ReportView
                  roastData={roastData}
                  roastSummary={roastSummary}
                  setView={setView}
                  repoUrl={repoUrl}
                />
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
};

export default RoastForm;
