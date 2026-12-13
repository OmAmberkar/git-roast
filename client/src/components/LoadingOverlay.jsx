import React, { useEffect, useState } from 'react';
import './styles/LoadingOverlay.css';

// The real steps the server reports, with the percentage each one starts at.
const STEPS_BY_MODE = {
    repo: [
        { label: 'Metadata', at: 5 },
        { label: 'File tree', at: 15 },
        { label: 'Sample files', at: 25 },
        { label: 'Security checks', at: 60 },
        { label: 'Roast', at: 70 },
    ],
    site: [
        { label: 'Target', at: 5 },
        { label: 'Connection', at: 15 },
        { label: 'Headers', at: 40 },
        { label: 'Cookies and CORS', at: 55 },
        { label: 'Exposed files', at: 70 },
        { label: 'Report', at: 90 },
    ],
};

// Types the stage name one character at a time, restarting when it changes.
const TypedStage = ({ text }) => {
    const [shown, setShown] = useState('');

    useEffect(() => {
        setShown('');
        let i = 0;
        const timer = setInterval(() => {
            i += 1;
            setShown(text.slice(0, i));
            if (i >= text.length) clearInterval(timer);
        }, 28);
        return () => clearInterval(timer);
    }, [text]);

    return (
        <p className="loader-label">
            {shown}
            <span className="type-caret" aria-hidden="true">_</span>
        </p>
    );
};

const LoadingOverlay = ({ percent = 0, stage = 'Starting', mode = 'repo' }) => {
    const STEPS = STEPS_BY_MODE[mode] || STEPS_BY_MODE.repo;
    const value = Math.max(0, Math.min(100, Math.round(percent)));
    const activeIndex = STEPS.reduce((acc, step, i) => (value >= step.at ? i : acc), -1);

    return (
        <div className="loading-overlay" role="status" aria-live="polite">
            <div className="glitch-screen" aria-hidden="true" />
            <div className="loader-wrap">
                <div className="loader-dial">
                    <div className="loader-ring" aria-hidden="true" />
                    <span className="loader-percent">{value}%</span>
                </div>

                <TypedStage text={stage.toUpperCase()} />

                <div
                    className="loader-bar"
                    role="progressbar"
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={value}
                    aria-label="Roast progress"
                >
                    <div className="loader-bar-fill" style={{ width: `${value}%` }} />
                </div>

                <ol className="loader-steps" aria-label="Steps">
                    {STEPS.map((step, i) => {
                        const state = i < activeIndex ? 'done' : i === activeIndex ? 'active' : 'pending';
                        return (
                            <li key={step.label} className={`loader-step ${state}`}>
                                <span className="step-mark" aria-hidden="true">
                                    {state === 'done' ? '✓' : state === 'active' ? '●' : '○'}
                                </span>
                                {step.label}
                            </li>
                        );
                    })}
                </ol>
            </div>
        </div>
    );
};

export default LoadingOverlay;
