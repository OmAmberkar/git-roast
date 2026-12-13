import React, { useEffect, useState } from 'react';

/** Eases a number from 0 to `target` so charts fill in when they appear.
 *  Plays even under reduced motion, like the typewriter: the charts are meant to animate in. */
export function useCountUp(target, ms = 1200, delay = 250) {
  const [value, setValue] = useState(0);
  useEffect(() => {
    let frame;
    let begun;
    const timer = setTimeout(() => {
      const tick = (now) => {
        if (begun === undefined) begun = now;
        const t = Math.min(1, (now - begun) / ms);
        setValue(target * (1 - Math.pow(1 - t, 4)));
        if (t < 1) frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    }, delay);
    return () => {
      clearTimeout(timer);
      cancelAnimationFrame(frame);
    };
  }, [target, ms, delay]);
  return value;
}

export const riskTone = (score) => (score >= 50 ? 'high' : score >= 20 ? 'medium' : 'low');

/** Half-circle gauge for the overall risk score (0 to 100). */
export const RiskGauge = ({ score }) => {
  const shown = useCountUp(score);
  const tone = riskTone(score);
  return (
    <svg className={`chart gauge tone-${tone}`} viewBox="0 0 200 124" role="img" aria-label={`Risk score ${score} out of 100`}>
      <path className="gauge-track" d="M 20 100 A 80 80 0 0 1 180 100" pathLength="100" />
      <path
        className="gauge-fill"
        d="M 20 100 A 80 80 0 0 1 180 100"
        pathLength="100"
        strokeDasharray={`${Math.min(100, shown)} 100`}
      />
      <text className="gauge-value" x="100" y="92" textAnchor="middle">{Math.round(shown)}</text>
      <text className="gauge-caption" x="100" y="118" textAnchor="middle">RISK / 100</text>
      <text className="gauge-end" x="20" y="116" textAnchor="middle">0</text>
      <text className="gauge-end" x="180" y="116" textAnchor="middle">100</text>
    </svg>
  );
};

/** Ring showing how many findings are high, medium and low. */
export const SeverityDonut = ({ counts }) => {
  const order = ['high', 'medium', 'low'];
  const total = order.reduce((sum, k) => sum + (counts?.[k] || 0), 0);
  const grow = useCountUp(1, 1000, 350);
  let offset = 0;
  return (
    <svg className="chart donut" viewBox="0 0 120 120" role="img"
      aria-label={`${counts?.high || 0} high, ${counts?.medium || 0} medium, ${counts?.low || 0} low findings`}>
      <circle className="donut-track" cx="60" cy="60" r="42" pathLength="100" />
      {total > 0 &&
        order.map((key) => {
          const share = ((counts[key] || 0) / total) * 100 * grow;
          const el = (
            <circle
              key={key}
              className={`donut-seg seg-${key}`}
              cx="60"
              cy="60"
              r="42"
              pathLength="100"
              strokeDasharray={`${Math.max(0, share - (share > 1 ? 0.8 : 0))} 100`}
              strokeDashoffset={-offset}
              transform="rotate(-90 60 60)"
            />
          );
          offset += ((counts[key] || 0) / total) * 100 * grow;
          return el;
        })}
      <text className="donut-total" x="60" y="62" textAnchor="middle">{total}</text>
      <text className="donut-caption" x="60" y="78" textAnchor="middle">FINDINGS</text>
    </svg>
  );
};

/** Radar of risk per category. Each axis runs 0 to 100. */
export const RiskRadar = ({ categories }) => {
  const grow = useCountUp(1, 1000, 400);
  const n = categories.length;
  const cx = 150;
  const cy = 112;
  const radius = 64;
  const point = (i, value) => {
    const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n;
    return [cx + radius * value * Math.cos(angle), cy + radius * value * Math.sin(angle)];
  };
  const ring = (value) => categories.map((_, i) => point(i, value).join(',')).join(' ');
  const shape = categories.map((c, i) => point(i, (c.score / 100) * grow).join(',')).join(' ');
  return (
    <svg className="chart radar" viewBox="0 0 300 230" role="img"
      aria-label={categories.map((c) => `${c.label} risk ${c.score}`).join(', ')}>
      {[0.25, 0.5, 0.75, 1].map((v) => (
        <polygon key={v} className="radar-ring" points={ring(v)} />
      ))}
      {categories.map((c, i) => {
        const [x, y] = point(i, 1);
        return <line key={c.key} className="radar-axis" x1={cx} y1={cy} x2={x} y2={y} />;
      })}
      <polygon className="radar-shape" points={shape} />
      {categories.map((c, i) => {
        const [x, y] = point(i, (c.score / 100) * grow);
        return <circle key={c.key} className="radar-dot" cx={x} cy={y} r="3.5" />;
      })}
      {categories.map((c, i) => {
        const [x, y] = point(i, 1.2);
        const anchor = Math.abs(x - cx) < 4 ? 'middle' : x > cx ? 'start' : 'end';
        return (
          <text key={c.key} className="radar-label" x={x} y={y + 3} textAnchor={anchor}>
            {c.label.split(' ')[0]} {c.score}
          </text>
        );
      })}
    </svg>
  );
};
