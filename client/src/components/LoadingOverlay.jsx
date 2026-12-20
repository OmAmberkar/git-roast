import React from 'react';
import './styles/LoadingOverlay.css';

// Loader only: the ring, the percentage and the bar. Stage names and step logs are not shown.
const LoadingOverlay = ({ percent = 0 }) => {
    const value = Math.max(0, Math.min(100, Math.round(percent)));

    return (
        <div className="loading-overlay" role="status" aria-live="polite">
            <div className="glitch-screen" aria-hidden="true" />
            <div className="loader-wrap">
                <div className="loader-dial">
                    <div className="loader-ring" aria-hidden="true" />
                    <span className="loader-percent">{value}%</span>
                </div>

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
