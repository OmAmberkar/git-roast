import React from 'react';
import { motion } from 'framer-motion';
import Icon from './Icons';
import './styles/InputView.css';
import './styles/shared.css';

const MODES = [
    { id: 'repo', label: 'REPOSITORY', icon: 'repo' },
    { id: 'site', label: 'LIVE SITE', icon: 'globe' },
];

const InputView = ({
    repoUrl,
    setRepoUrl,
    apiKey,
    setApiKey,
    mode,
    setMode,
    authorized,
    setAuthorized,
    handleRoast,
    loading,
    error,
    initAudio
}) => {
    const isSite = mode === 'site';
    const blocked = loading || !repoUrl || (isSite && !authorized);

    return (
        <div className="input-wrapper">
            <div className="terminal-box">
                <div className="terminal-header">
                    <span className="dot red"></span>
                    <span className="dot yellow"></span>
                    <span className="dot cyan"></span>
                    <span className="title">git-roast --bash</span>
                </div>

                <div className="mode-switch" role="tablist" aria-label="What to scan">
                    {MODES.map((m) => (
                        <button
                            key={m.id}
                            type="button"
                            role="tab"
                            aria-selected={mode === m.id}
                            className={`mode-tab ${mode === m.id ? 'active' : ''}`}
                            onClick={() => setMode(m.id)}
                            disabled={loading}
                        >
                            <Icon name={m.icon} size={16} />
                            {m.label}
                        </button>
                    ))}
                </div>

                <form onSubmit={handleRoast} className="terminal-form">
                    <div className="input-row">
                        <label htmlFor="repo-url" className="prompt">root@git-roast:~$</label>
                        <div className="input-field-wrap">
                            <input
                                id="repo-url"
                                name="repo-url"
                                type={isSite ? 'text' : 'url'}
                                inputMode="url"
                                autoCapitalize="off"
                                autoCorrect="off"
                                spellCheck="false"
                                value={repoUrl}
                                onChange={(e) => setRepoUrl(e.target.value)}
                                onFocus={initAudio}
                                onClick={initAudio}
                                placeholder={isSite ? 'https://your-site.com' : 'https://github.com/owner/repo'}
                                disabled={loading}
                                autoFocus
                            />
                            {!repoUrl && <span className="blink-cursor" aria-hidden="true">_</span>}
                        </div>
                    </div>

                    {isSite ? (
                        <>
                            <label className="consent-row">
                                <input
                                    type="checkbox"
                                    checked={authorized}
                                    onChange={(e) => setAuthorized(e.target.checked)}
                                    disabled={loading}
                                />
                                <span>I own this site, or I have permission to test it.</span>
                            </label>
                            <p className="key-hint">
                                Passive check only: headers, TLS, cookies and a few well-known paths. Nothing is exploited
                                or guessed. Local and private addresses are blocked.
                            </p>
                        </>
                    ) : (
                        <>
                            <div className="input-row">
                                <label htmlFor="api-key" className="prompt">api_key:~$</label>
                                <input
                                    id="api-key"
                                    name="api-key"
                                    type="password"
                                    value={apiKey}
                                    onChange={(e) => setApiKey(e.target.value)}
                                    placeholder="optional: your own Gemini key for an AI roast"
                                    autoComplete="off"
                                    spellCheck="false"
                                    disabled={loading}
                                />
                            </div>
                            <p className="key-hint">
                                Without a key you still get the full checks report. Your key lives in memory only and is cleared when you reload.
                            </p>
                        </>
                    )}

                    <motion.button
                        type="submit"
                        className="execute-btn"
                        disabled={blocked}
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                    >
                        {loading ? 'CALCULATING_DESTRUCTION...' : isSite ? 'SCAN_SITE.sh' : 'EXECUTE_ROAST.sh'}
                    </motion.button>
                </form>

                {error && (
                    <div className="error-box" role="alert">
                        <p>» ERROR: {error}</p>
                        <p>SYSTEM_STABILITY: CRITICAL</p>
                    </div>
                )}
            </div>
        </div>
    );
};

export default InputView;
