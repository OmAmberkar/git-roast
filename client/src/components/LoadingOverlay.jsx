import React from 'react';
import './styles/LoadingOverlay.css';

// Loading state: a full-screen glitch with a small vibration, and a single loader
// that shows the real percentage reported by the server.
const LoadingOverlay = ({ percent = 0, stage = 'Starting' }) => {
    const value = Math.max(0, Math.min(100, Math.round(percent)));

    return (
        <div className="loading-overlay" role="status" aria-live="polite">
            <div className="glitch-screen" aria-hidden="true" />
            <div className="loader-wrap">
                <div className="loader-dial">
                    <div className="loader-ring" aria-hidden="true" />
                    <span className="loader-percent">{value}%</span>
                </div>
                <p className="loader-label">{stage.toUpperCase()}</p>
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
            </div>
        </div>
    );
};

export default LoadingOverlay;
