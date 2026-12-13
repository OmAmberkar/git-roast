import React, { useEffect, useRef, useState } from 'react';

/**
 * Types text one character at a time. Click it to skip to the end.
 * Starts when `start` is true; use `InViewTypewriter` to start on scroll.
 * Screen readers get the full text at once.
 */
export const Typewriter = ({ text, start = true, cps = 70, className = '', as: Tag = 'p', onDone }) => {
  const [count, setCount] = useState(0);
  const doneRef = useRef(false);

  useEffect(() => {
    doneRef.current = false;
    setCount(0);
  }, [text]);

  useEffect(() => {
    if (!start || !text) return undefined;
    // The typing plays even when the OS asks for reduced motion, because the report is meant to
    // show it. Clicking the text skips to the end, and screen readers get the full text at once.
    let frame;
    const begun = performance.now();
    const tick = (now) => {
      const next = Math.min(text.length, Math.floor(((now - begun) / 1000) * cps));
      setCount(next);
      if (next < text.length) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [start, text, cps]);

  const finished = count >= (text || '').length;
  useEffect(() => {
    if (finished && start && text && !doneRef.current) {
      doneRef.current = true;
      onDone?.();
    }
  }, [finished, start, text, onDone]);

  return (
    <Tag
      className={`typewriter ${className}`.trim()}
      onClick={() => setCount((text || '').length)}
      title={finished ? undefined : 'Click to skip'}
    >
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">
        {(text || '').slice(0, count)}
        {!finished && start && <span className="type-cursor">▍</span>}
      </span>
    </Tag>
  );
};

/** Starts typing when at least a third of the element is on screen, once. */
export const InViewTypewriter = (props) => {
  const ref = useRef(null);
  const [seen, setSeen] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node || seen) return undefined;
    if (typeof IntersectionObserver === 'undefined') {
      setSeen(true);
      return undefined;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setSeen(true);
          observer.disconnect();
        }
      },
      { threshold: 0.3 }
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [seen]);

  return (
    <div ref={ref}>
      <Typewriter {...props} start={seen} />
    </div>
  );
};

export default Typewriter;
