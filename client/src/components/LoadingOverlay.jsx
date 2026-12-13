import React from 'react';
import './styles/LoadingOverlay.css';

// Loading state: a full-screen glitch with a small vibration, and a single loader.
// No logs and no fake progress, because the real request time is unknown.
const LoadingOverlay = () => {
    return (
        <div className="loading-overlay" role="status" aria-live="polite">
            <div className="glitch-screen" aria-hidden="true" />
            <div className="loader-wrap">
                <div className="loader-ring" aria-hidden="true" />
                <p className="loader-label">SCANNING</p>
                <span className="sr-only">Scanning repository</span>
            </div>
        </div>
    );
};

export default LoadingOverlay;
