import type React from 'react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';

const delayStyle = (ms: number): React.CSSProperties => ({ animationDelay: `${ms}ms`, ['--tw-animation-delay' as string]: `${ms}ms` });

/** Opening: the box grows (200 ms), then one row every 60 ms. */
const OPEN_ROW = 'motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-top-1 fill-mode-both duration-200';
const OPEN_BOX = 'motion-safe:animate-in motion-safe:fade-in motion-safe:zoom-in-90 duration-200';
/** Closing reverses it: rows fade from the last one up, 45 ms apart (150 ms each), then the box shrinks (150 ms). */
const CLOSE_ROW = 'motion-safe:animate-out motion-safe:fade-out motion-safe:slide-out-to-top-1 fill-mode-forwards duration-150';
const CLOSE_BOX = 'motion-safe:animate-out motion-safe:fade-out motion-safe:zoom-out-90 fill-mode-forwards duration-150 pointer-events-none';
const closeBoxDelay = (rows: number) => (Math.max(rows, 1) - 1) * 45 + 150;

const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/**
 * A card that opens from a button (the header's user card, the overview's advisory cards; owner,
 * 30 Nov 2026): it grows out of the button, then its rows appear one after another; a click outside,
 * Escape (focus back on the button) or the button closes it backwards, rows first and then the box.
 * A page change closes it at once; reduced motion shows and hides it without animation.
 *
 * `rows` is how many rows carry `rowClass` / `rowStyle(i)`, numbered from 0 at the top.
 */
export function useRevealCard<W extends HTMLElement = HTMLDivElement>(rows: number) {
  const [phase, setPhase] = useState<'closed' | 'open' | 'closing'>('closed');
  const wrapper = useRef<W>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();
  const open = phase === 'open';
  const closing = phase === 'closing';

  const close = useCallback(() => setPhase((current) => (current === 'closed' || prefersReducedMotion() ? 'closed' : 'closing')), []);

  useEffect(() => setPhase('closed'), [pathname]);

  useEffect(() => {
    if (!open) return undefined;
    const outside = (event: MouseEvent) => {
      if (wrapper.current && !wrapper.current.contains(event.target as Node)) close();
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        close();
        trigger.current?.focus();
      }
    };
    document.addEventListener('mousedown', outside);
    document.addEventListener('keydown', escape);
    return () => {
      document.removeEventListener('mousedown', outside);
      document.removeEventListener('keydown', escape);
    };
  }, [open, close]);

  useEffect(() => {
    if (!closing) return undefined;
    const timer = window.setTimeout(() => setPhase('closed'), closeBoxDelay(rows) + 150);
    return () => window.clearTimeout(timer);
  }, [closing, rows]);

  return {
    /** Open and not closing: for `aria-expanded`. */
    open,
    /** Render the card while this is true (it stays mounted during the closing animation). */
    shown: phase !== 'closed',
    toggle: () => (open ? close() : setPhase('open')),
    /** Close without the animation (a link inside the card was followed). */
    closeNow: () => setPhase('closed'),
    wrapper,
    trigger,
    boxClass: closing ? CLOSE_BOX : OPEN_BOX,
    boxStyle: closing ? delayStyle(closeBoxDelay(rows)) : undefined,
    rowClass: closing ? CLOSE_ROW : OPEN_ROW,
    rowStyle: (index: number) => delayStyle(closing ? (rows - 1 - index) * 45 : 200 + index * 60),
  };
}
