import React, { useMemo } from 'react';
import './styles/shared.css';
import './styles/ReportView.css';
import Icon from './Icons';
import { Typewriter, InViewTypewriter } from './Typewriter';
import { RiskGauge, SeverityDonut, RiskRadar, riskTone } from './Charts';
import { getRankForScore } from '../utils/gamification';

const AI_NOTES = {
  AI_KEY_REJECTED: 'Your API key was rejected by its provider. Showing the checks only.',
  AI_UNAVAILABLE: 'The AI model is busy, out of quota, or unavailable. Showing the checks only.',
  AI_BAD_RESPONSE: 'The AI answer was unreadable. Showing the checks only.',
};

const RISK_LABELS = [
  [80, 'CRITICAL RISK'],
  [50, 'HIGH RISK'],
  [20, 'MODERATE RISK'],
  [0, 'LOW RISK'],
];
const riskLabel = (score) => RISK_LABELS.find(([min]) => score > min || min === 0)[1];
const SEVERITY_ICON = { high: 'skull', medium: 'alert', low: 'eye' };

const nameFromRepoUrl = (url) => {
  const parts = (url || '').replace(/\/+$/, '').split('/');
  const repo = (parts.pop() || 'UNKNOWN').replace(/\.git$/i, '');
  const owner = parts.pop() || 'ANONYMOUS';
  return { name: repo, owner };
};

const ReportView = ({ roastData, roastSummary, setView, repoUrl }) => {
  const report = roastData;

  const view = useMemo(() => {
    if (!report) return null;
    const score = Math.max(0, Math.min(100, parseInt(report.score, 10) || 0));
    const kind = report.kind === 'site' ? 'site' : 'repo';
    const titleById = {};
    (report.findings || []).forEach((f) => {
      if (!titleById[f.id]) titleById[f.id] = f.title;
    });
    const fixes = [];
    (report.findings || []).forEach((f) => {
      if (f.suggestion && !fixes.includes(f.suggestion)) fixes.push(f.suggestion);
    });
    (report.suggestions || []).forEach((s) => {
      if (s && !fixes.includes(s)) fixes.push(s);
    });
    const repo = nameFromRepoUrl(repoUrl);
    return {
      score,
      kind,
      titleById,
      fixes: fixes.slice(0, 6),
      name: kind === 'site' ? report.target?.name || repoUrl : repo.name,
      subtitle: kind === 'site' ? report.target?.url || repoUrl : `by ${repo.owner}`,
      tone: riskTone(score),
    };
  }, [report, repoUrl]);

  if (!report || !view) return null;

  const rank = roastSummary?.rank || getRankForScore(report.score);
  const attacks = report.attacks || [];
  const findings = report.findings || [];
  const categories = report.categories || [];
  const severity = report.severity || { high: 0, medium: 0, low: 0 };
  const meta = report.meta || {};

  const reboot = () => setView('input');

  return (
    <div className="report" data-kind={view.kind}>
      {/* ---------- Header ---------- */}
      <header className="rp-card rp-header rp-reveal" style={{ '--d': '0s' }}>
        <div className="rp-header-main">
          <span className="rp-kind">
            <Icon name={view.kind === 'site' ? 'globe' : 'repo'} size={16} />
            {view.kind === 'site' ? 'LIVE SITE REPORT' : 'REPOSITORY REPORT'}
          </span>
          <h1 className="rp-title">{view.name}</h1>
          <p className="rp-subtitle">{view.subtitle}</p>
          <div className={`rp-badge tone-${view.tone}`}>
            <Icon name={view.tone === 'low' ? 'shield' : 'alert'} size={16} />
            {riskLabel(view.score)}
          </div>
        </div>
        <button type="button" className="rp-button" onClick={reboot}>
          <Icon name="refresh" size={16} />
          NEW SCAN
        </button>
      </header>

      {/* ---------- Charts ---------- */}
      <section className="rp-charts rp-reveal" style={{ '--d': '0.1s' }} aria-label="Risk charts">
        <div className="rp-card rp-chart-card">
          <h2 className="rp-card-title">OVERALL RISK</h2>
          <RiskGauge score={view.score} />
        </div>

        <div className="rp-card rp-chart-card">
          <h2 className="rp-card-title">SEVERITY MIX</h2>
          <SeverityDonut counts={severity} />
          <ul className="rp-legend">
            {['high', 'medium', 'low'].map((key) => (
              <li key={key}>
                <span className={`rp-dot seg-${key}`} />
                {key.toUpperCase()} <strong>{severity[key] || 0}</strong>
              </li>
            ))}
          </ul>
        </div>

        <div className="rp-card rp-chart-card rp-chart-wide">
          <h2 className="rp-card-title">RISK BY AREA</h2>
          {categories.length > 0 && <RiskRadar categories={categories} />}
          <ul className="rp-legend rp-legend-grid">
            {categories.map((c) => (
              <li key={c.key}>
                <span className={`rp-dot tone-${riskTone(c.score)}`} />
                {c.label} <strong>{c.score}</strong>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* ---------- Verdict ---------- */}
      <section className="rp-card rp-verdict rp-reveal" style={{ '--d': '0.2s' }}>
        <div className={`rp-icon-badge tone-${view.tone}`}><Icon name="skull" size={26} /></div>
        <div className="rp-verdict-body">
          <h2 className="rp-card-title">THE VERDICT</h2>
          <Typewriter className="rp-verdict-text" text={report.roast} cps={55} />
          <p className="rp-meta-strip">
            {rank.title} ({rank.badge})
            {roastSummary && <> · +{roastSummary.xpGained || 0} XP</>}
            {roastSummary?.leveledUp && <> · Level {roastSummary.newLevel} reached</>}
            {roastSummary?.newlyUnlocked?.length > 0 && (
              <> · Unlocked: {roastSummary.newlyUnlocked.map((b) => b.name).join(', ')}</>
            )}
          </p>
        </div>
      </section>

      {report.ai_error && (
        <p className="rp-note rp-reveal" style={{ '--d': '0.25s' }}>
          » {AI_NOTES[report.ai_error] || 'AI roast unavailable. Showing the checks only.'}
        </p>
      )}
      {report.source === 'checks' && !report.ai_error && view.kind === 'repo' && (
        <p className="rp-note rp-reveal" style={{ '--d': '0.25s' }}>
          » CHECKS ONLY. Add your own AI API key on the start screen for an AI-written verdict.
        </p>
      )}

      {/* ---------- Attacks ---------- */}
      <section className="rp-section" aria-label="Attacks">
        <h2 className="rp-section-title">
          <Icon name="target" size={20} />
          ATTACKS YOU CAN EXPECT <span className="rp-count">{attacks.length}</span>
        </h2>

        {attacks.length === 0 ? (
          <div className="rp-card rp-empty">
            <div className="rp-icon-badge tone-low"><Icon name="shield" size={24} /></div>
            <p>
              No known attack path in what was checked. That is not a clean bill of health: this report covers
              {view.kind === 'site'
                ? ' headers, TLS, cookies and common exposed files, not your application logic.'
                : ' the text files that were scanned, not your running system.'}
            </p>
          </div>
        ) : (
          <ul className="rp-attacks">
            {attacks.map((attack, i) => (
              <li key={attack.id} className={`rp-card rp-attack sev-${attack.severity}`}>
                <div className="rp-attack-head">
                  <div className={`rp-icon-badge sev-${attack.severity}`}><Icon name={attack.icon} size={22} /></div>
                  <div className="rp-attack-title">
                    <h3>{attack.name}</h3>
                    <div className="rp-tags">
                      <span className={`rp-pill sev-${attack.severity}`}>{attack.severity.toUpperCase()}</span>
                      <span className="rp-tag">{attack.cwe}</span>
                      <span className="rp-tag">{attack.owasp}</span>
                    </div>
                  </div>
                  <span className="rp-index" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
                </div>
                <InViewTypewriter text={attack.how} className="rp-attack-how" cps={90} />
                <p className="rp-impact"><strong>IMPACT</strong> {attack.impact}</p>
                <p className="rp-via">
                  <strong>CAUSED BY</strong>{' '}
                  {[...new Set(attack.via)].map((id) => view.titleById[id] || id).join(' · ')}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* ---------- Findings ---------- */}
      {findings.length > 0 && (
        <section className="rp-section" aria-label="Findings">
          <h2 className="rp-section-title">
            <Icon name="file" size={20} />
            EVIDENCE <span className="rp-count">{findings.length}</span>
          </h2>
          <ul className="rp-findings">
            {findings.map((f, i) => (
              <li key={`${f.id}-${i}`} className={`rp-card rp-finding sev-${f.severity}`}>
                <div className={`rp-icon-badge small sev-${f.severity}`}>
                  <Icon name={SEVERITY_ICON[f.severity] || 'alert'} size={18} />
                </div>
                <div className="rp-finding-body">
                  <div className="rp-finding-top">
                    <strong>{f.title}</strong>
                    <span className={`rp-pill sev-${f.severity}`}>{f.severity.toUpperCase()}</span>
                  </div>
                  <code>{f.evidence}</code>
                  <p>{f.suggestion}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* ---------- Fix plan ---------- */}
      {view.fixes.length > 0 && (
        <section className="rp-section" aria-label="Fix plan">
          <h2 className="rp-section-title">
            <Icon name="check" size={20} />
            FIX PLAN
          </h2>
          <ol className="rp-card rp-fixes">
            {view.fixes.map((fix, i) => (
              <li key={i}>
                <span className="rp-fix-mark"><Icon name="check" size={14} /></span>
                {fix}
              </li>
            ))}
          </ol>
        </section>
      )}

      {/* ---------- Scope ---------- */}
      <section className="rp-card rp-scope" aria-label="What was checked">
        <h2 className="rp-card-title">WHAT WAS CHECKED</h2>
        {view.kind === 'site' ? (
          <>
            <p>
              Passive checks only: the home page, security headers, cookies, TLS, CORS behaviour and a short list of
              well-known sensitive paths. Nothing was exploited, guessed or crawled.
            </p>
            <ul className="rp-facts">
              {meta.status && <li>HTTP status <strong>{meta.status}</strong></li>}
              {meta.tls_version && <li>TLS <strong>{meta.tls_version}</strong></li>}
              {meta.tls_issuer && <li>Issuer <strong>{meta.tls_issuer}</strong></li>}
              {typeof meta.cert_days_left === 'number' && <li>Certificate expires in <strong>{meta.cert_days_left} days</strong></li>}
              {meta.server && <li>Server <strong>{meta.server}</strong></li>}
              {meta.response_ms && <li>Response <strong>{meta.response_ms} ms</strong></li>}
            </ul>
          </>
        ) : (
          <>
            <p>
              Static checks on the repository: file names, and the text of{' '}
              <strong>
                {typeof report.files_scanned === 'number'
                  ? `${report.files_scanned} of ${report.files_total} text files`
                  : 'a sample of text files'}
              </strong>
              . Binary and very large files are skipped. Your running system was not tested.
            </p>
            {typeof report.files_scanned === 'number' && report.files_scanned < report.files_total && (
              <p className="rp-warning">
                <Icon name="alert" size={14} /> Coverage is partial. A clean result here does not mean the files that
                were not read are safe.
              </p>
            )}
            {report.truncated && <p>The repository is very large, so GitHub returned only part of its file list.</p>}
          </>
        )}
      </section>

      <div className="rp-footer rp-reveal" style={{ '--d': '0.3s' }}>
        <button type="button" className="rp-button" onClick={reboot}>
          <Icon name="refresh" size={16} />
          NEW SCAN
        </button>
        <span className="rp-time">REPORT GENERATED {new Date().toLocaleTimeString()}</span>
      </div>
    </div>
  );
};

export default ReportView;
