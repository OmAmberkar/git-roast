import React, { useEffect, useRef, useState } from 'react';
import './styles/shared.css';
import './styles/ResultView.css';
import gsap from 'gsap';
import { getRankForScore } from '../utils/gamification';

const AI_NOTES = {
    AI_KEY_REJECTED: 'Your API key was rejected by Google. Showing checks only.',
    AI_UNAVAILABLE: 'The AI model is busy or out of free quota. Showing checks only.',
    AI_BAD_RESPONSE: 'The AI answer was unreadable. Showing checks only.',
};

const ResultView = ({
    roastData,
    roastSummary,
    setView,
    repoUrl,
}) => {
    const panelsRef = useRef(null);
    const fillRef = useRef(null);
    const scoreRef = useRef(null);
    const [faults, setFaults] = useState(0);

    const rank = roastSummary?.rank || getRankForScore(roastData?.score);
    const xpGained = roastSummary?.xpGained || 0;

    useEffect(() => {
        if (!roastData) return;

        const targetScore = parseInt(roastData.score, 10) || 0;
        const targetFaults = parseInt(roastData.fault_count, 10) || 0;
        const prefersReducedMotion =
            typeof window !== 'undefined' &&
            window.matchMedia('(prefers-reduced-motion: reduce)').matches;

        if (prefersReducedMotion) {
            if (fillRef.current) fillRef.current.style.width = `${targetScore}%`;
            if (scoreRef.current) scoreRef.current.textContent = String(targetScore);
            setFaults(targetFaults);
            return;
        }

        const ctx = gsap.context(() => {
            // Panel entrance
            gsap.from('.info-panel', {
                xPercent: -100,
                duration: 0.9,
                ease: 'power4.out',
            });
            gsap.from('.data-panel', {
                xPercent: 100,
                duration: 0.9,
                ease: 'power4.out',
            });

            // Content stagger
            gsap.from('.animate-content', {
                opacity: 0,
                y: 20,
                stagger: 0.08,
                duration: 0.7,
                delay: 0.35,
                ease: 'power2.out',
            });

            // Stats animation
            if (fillRef.current) {
                gsap.fromTo(
                    fillRef.current,
                    { width: '0%' },
                    { width: `${targetScore}%`, duration: 1.6, ease: 'power4.out', delay: 0.7 }
                );
            }

            if (scoreRef.current) {
                const obj = { value: 0 };
                gsap.to(obj, {
                    value: targetScore,
                    duration: 1.6,
                    ease: 'power4.out',
                    delay: 0.7,
                    onUpdate: () => {
                        if (scoreRef.current) scoreRef.current.textContent = String(Math.floor(obj.value));
                    },
                });
            }

            // Fault count blocks animation
            const faultObj = { value: 0 };
            gsap.to(faultObj, {
                value: targetFaults,
                duration: 1.3,
                delay: 0.9,
                ease: 'power2.out',
                onUpdate: () => {
                    setFaults(Math.floor(faultObj.value));
                },
            });

            // Mini-grid stagger
            gsap.from('.mini-box', {
                scale: 0,
                opacity: 0,
                stagger: {
                    each: 0.04,
                    from: 'random',
                },
                duration: 0.45,
                delay: 1.1,
            });
        }, panelsRef);

        return () => ctx.revert();
    }, [roastData]);

    if (!roastData) return null;

    const cleanUrl = (repoUrl || '').replace(/\/+$/, '');
    const parts = cleanUrl.split('/');
    const repoName = (parts.pop() || 'UNKNOWN_REPO').replace(/\.git$/i, '');
    const owner = parts.pop() || 'ANONYMOUS';

    // Dynamic Status based on score
    const getStatus = (score) => {
        if (score > 80) return { text: 'CRITICAL', class: 'danger' };
        if (score > 50) return { text: 'UNSTABLE', class: 'warn' };
        if (score > 20) return { text: 'VULNERABLE', class: 'info' };
        return { text: 'STABLE', class: 'success' };
    };

    const status = getStatus(roastData.score);

    return (
        <div className="split-view-container" ref={panelsRef}>
            <div className="info-panel">
                <div className="panel-inner animate-content">
                    <div className="tag">REPO_METADATA</div>
                    <h2 className="valo-header-sm">IDENTITY</h2>

                    <div className="metadata-grid">
                        <div className="meta-item">
                            <span className="label">TARGET:</span>
                            <span className="value">{repoName}</span>
                        </div>
                        <div className="meta-item">
                            <span className="label">OWNER:</span>
                            <span className="value">{owner}</span>
                        </div>
                        <div className="meta-item">
                            <span className="label">STATUS:</span>
                            <span className={`value status-badge ${status.class}`}>{status.text}</span>
                        </div>
                        <div className="meta-item">
                            <span className="label">RANK:</span>
                            <span className="value rank-plain-label">
                                {rank.title} ({rank.badge})
                            </span>
                        </div>
                        <div className="meta-item">
                            <span className="label">FAULTS_DETECTED:</span>
                            <span className="value highlight">{faults}</span>
                        </div>
                    </div>

                    <div className="url-breadcrumb">
                        <code>{repoUrl}</code>
                    </div>

                    <div className="status-mini-grid" aria-hidden="true">
                        {[...Array(12)].map((_, i) => (
                            <div key={i} className={`mini-box ${i < faults ? 'active' : ''}`}></div>
                        ))}
                    </div>

                    <button type="button" className="reboot-btn" onClick={() => setView('input')}>
                        [ REBOOT_SYSTEM ]
                    </button>
                </div>
            </div>

            <div className="data-panel">
                <div className="panel-inner results-content">
                    <div className="animate-content">
                        <div className="tag">DESTRUCTION_LOG</div>
                        <div className="roast-quote">
                            "{roastData.roast}"
                        </div>
                        {roastSummary && (
                            <div className="result-meta-strip">
                                <span>Rank: {rank.title} ({rank.badge})</span>
                                <span aria-hidden="true"> · </span>
                                <span>+{xpGained} XP</span>
                                {roastSummary.leveledUp && (
                                    <>
                                        <span aria-hidden="true"> · </span>
                                        <span>Level {roastSummary.newLevel} reached</span>
                                    </>
                                )}
                                {roastSummary.newlyUnlocked?.length > 0 && (
                                    <>
                                        <span aria-hidden="true"> · </span>
                                        <span>
                                            Unlocked: {roastSummary.newlyUnlocked.map((b) => b.name).join(', ')}
                                        </span>
                                    </>
                                )}
                            </div>
                        )}
                    </div>

                    <div className="results-grid">
                        <div className="suggestions-section animate-content">
                            <h3><span className="icon">◈</span> REDESIGN_PROTOCOLS</h3>
                            <ul className="glitch-list">
                                {roastData.suggestions?.map((s, i) => (
                                    <li key={i}>{s}</li>
                                ))}
                            </ul>
                        </div>

                        <div className="stats-section animate-content">
                            <div className="score-vignette">
                                <div className="label">LAMENESS_RATING</div>
                                <div className="score-wrapper">
                                    <span ref={scoreRef} className="big-score">0</span>
                                    <span className="unit">%</span>
                                </div>
                                <div className="score-bar-bg">
                                    <div ref={fillRef} className="score-bar-fill"></div>
                                </div>
                            </div>

                            <div className="standards-box">
                                <h3><span className="icon">⚠</span> VIOLATIONS</h3>
                                <div className="violations-tags">
                                    {roastData.standards?.map((s, i) => (
                                        <span key={i} className="v-tag">{s}</span>
                                    ))}
                                </div>
                            </div>
                        </div>
                    </div>

                    {roastData.ai_error && (
                        <div className="ai-note animate-content">
                            » {AI_NOTES[roastData.ai_error] || 'AI roast unavailable. Showing checks only.'}
                        </div>
                    )}
                    {roastData.source === 'checks' && !roastData.ai_error && (
                        <div className="ai-note animate-content">
                            » CHECKS ONLY. Add your own Gemini key on the start screen for an AI roast.
                        </div>
                    )}

                    {roastData.findings?.length > 0 && (
                        <div className="findings-section animate-content">
                            <h3><span className="icon">▣</span> FINDINGS ({roastData.findings.length})</h3>
                            <ul className="findings-list">
                                {roastData.findings.map((f, i) => (
                                    <li key={f.id ? `${f.id}-${i}` : i} className={`finding ${f.severity}`}>
                                        <span className="finding-sev">{f.severity.toUpperCase()}</span>
                                        <div className="finding-body">
                                            <strong>{f.title}</strong>
                                            <code>{f.evidence}</code>
                                            <p>{f.suggestion}</p>
                                        </div>
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}

                    <div className="mobile-reboot-wrap">
                        <button type="button" className="reboot-btn" onClick={() => setView('input')}>
                            [ REBOOT_SYSTEM ]
                        </button>
                    </div>

                    <div className="footer-scanner animate-content">
                        <div className="scan-text">SCANNING_COMPLETE // SYSTEM_TIME: {new Date().toLocaleTimeString()}</div>
                        <div className="pulse-dot"></div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default ResultView;
