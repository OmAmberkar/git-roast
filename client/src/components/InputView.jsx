import React from 'react';
import { motion } from 'framer-motion';
import Icon from './Icons';
import './styles/InputView.css';
import './styles/shared.css';

const MODES = [
    { id: 'repo', label: 'REPOSITORY', icon: 'repo' },
    { id: 'site', label: 'LIVE SITE', icon: 'globe' },
];

// Keep in step with server/ai.py. "auto" reads the provider from the key's prefix.
const AI_PROVIDERS = [
    { id: 'auto', label: 'AUTO-DETECT' },
    { id: 'gemini', label: 'Google Gemini' },
    { id: 'openai', label: 'OpenAI (ChatGPT)' },
    { id: 'anthropic', label: 'Anthropic (Claude)' },
    { id: 'openrouter', label: 'OpenRouter' },
    { id: 'groq', label: 'Groq' },
    { id: 'deepseek', label: 'DeepSeek' },
    { id: 'mistral', label: 'Mistral' },
    { id: 'xai', label: 'xAI (Grok)' },
];

// Keep in step with the key_prefixes in server/ai.py. The longest matching prefix wins.
const KEY_PREFIXES = [
    ['gemini', 'AIza'],
    ['openai', 'sk-proj-'],
    ['openai', 'sk-'],
    ['anthropic', 'sk-ant-'],
    ['openrouter', 'sk-or-'],
    ['groq', 'gsk_'],
    ['xai', 'xai-'],
];

const detectProvider = (key) => {
    let best = null;
    let bestLen = 0;
    for (const [id, prefix] of KEY_PREFIXES) {
        if (key.startsWith(prefix) && prefix.length > bestLen) {
            best = id;
            bestLen = prefix.length;
        }
    }
    return best;
};

const InputView = ({
    repoUrl,
    setRepoUrl,
    apiKey,
    setApiKey,
    aiProvider,
    setAiProvider,
    mode,
    setMode,
    handleRoast,
    loading,
    error,
    initAudio
}) => {
    const isSite = mode === 'site';
    const blocked = loading || !repoUrl;
    const trimmedKey = apiKey.trim();
    const detected = trimmedKey ? detectProvider(trimmedKey) : null;
    const detectedLabel = AI_PROVIDERS.find((p) => p.id === detected)?.label;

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
                            <p className="key-hint disclaimer">
                                Disclaimer: only scan a site you own or have permission to test. This is a passive check of
                                headers, TLS, cookies and a few well-known paths. Nothing is exploited or guessed.
                                Local and private addresses are blocked.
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
                                    placeholder="optional: your AI API key for an AI roast"
                                    autoComplete="off"
                                    spellCheck="false"
                                    disabled={loading}
                                />
                                {trimmedKey && !detected && (
                                    <select
                                        id="ai-provider"
                                        name="ai-provider"
                                        className="provider-select"
                                        value={aiProvider}
                                        onChange={(e) => setAiProvider(e.target.value)}
                                        disabled={loading}
                                        aria-label="AI provider for this key"
                                    >
                                        {AI_PROVIDERS.map((p) => (
                                            <option key={p.id} value={p.id}>{p.label}</option>
                                        ))}
                                    </select>
                                )}
                            </div>
                            {detected && (
                                <p className="key-hint detected" aria-live="polite">
                                    Detected: {detectedLabel}
                                </p>
                            )}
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
