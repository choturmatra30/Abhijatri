import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { sharedDestinationList } from '../../hooks/useDestinationCatalog';
import { isPlainClick } from '../../utils/pageMorph';

/**
 * The step between the account screens and the app (owner, 30 Nov 2026): after a successful sign-in
 * (or a guest's Continue), and on signing out or a guest's Exit, the screen fades to the page colour, "Loading… hang tight" fades in while the
 * app switches page and loads what the dashboard needs, then the dashboard fades in. It lasts only as
 * long as that loading: at least 0.6 s so the words never flicker, at most about 3 s. With reduced
 * motion there is no curtain at all.
 */

type Phase = 'idle' | 'covering' | 'waiting' | 'revealing';

const COVER_MS = 250;
const MIN_TEXT_MS = 600;
const MAX_WAIT_MS = 3000;
const REVEAL_MS = 350;

/** Bangla and English text shown on the curtain. */
export type HandoffLabel = [bn: string, en: string];
const LOADING: HandoffLabel = ['লোড হচ্ছে… একটু অপেক্ষা করুন', 'Loading… Hang tight'];

let show: ((phase: Phase, label?: HandoffLabel) => void) | null = null;
let running = false;

const sleep = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));
const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/**
 * Covers the screen, runs `go` (the navigation) under the cover, waits for `ready` (bounded), then
 * reveals the new page. Without a mounted curtain or with reduced motion it just runs `go`.
 */
export async function playHandoff(go: () => void, ready: Promise<unknown> = Promise.resolve(), label: HandoffLabel = LOADING): Promise<void> {
  if (!show || running || prefersReducedMotion()) {
    go();
    return;
  }
  running = true;
  try {
    show('covering', label);
    await sleep(COVER_MS);
    go();
    show('waiting');
    await Promise.all([sleep(MIN_TEXT_MS), Promise.race([ready.catch(() => undefined), sleep(MAX_WAIT_MS)])]);
    show('revealing');
    await sleep(REVEAL_MS);
  } finally {
    show?.('idle');
    running = false;
  }
}

/**
 * A click handler for links that take someone already signed in (or a guest with a name) into the app:
 * the same fade and "Loading… hang tight" as signing in (owner, 1 Dec 2026). Opening in a new tab or
 * window still works as a normal link.
 */
export function useEnterApp(): (to?: string) => (event: React.MouseEvent) => void {
  const navigate = useNavigate();
  return (to = '/overview') => (event) => {
    if (!isPlainClick(event)) return;
    event.preventDefault();
    void playHandoff(() => navigate(to), sharedDestinationList());
  };
}

export const HandoffCurtain: React.FC = () => {
  const { t } = useLanguage();
  const [phase, setPhase] = useState<Phase>('idle');
  const [label, setLabel] = useState<HandoffLabel>(LOADING);
  // Mounted once, so the first frame of "covering" starts transparent and then fades in.
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    show = (next, text) => {
      if (text) setLabel(text);
      setPhase(next);
    };
    return () => {
      show = null;
    };
  }, []);

  useEffect(() => {
    if (phase === 'covering') {
      const frame = requestAnimationFrame(() => setVisible(true));
      return () => cancelAnimationFrame(frame);
    }
    if (phase === 'revealing' || phase === 'idle') setVisible(false);
    return undefined;
  }, [phase]);

  if (phase === 'idle') return null;
  const textShown = phase === 'waiting';

  return (
    <div
      data-handoff=""
      aria-hidden={!textShown}
      className="fixed inset-0 z-[100] flex items-center justify-center bg-background transition-opacity ease-out"
      style={{ opacity: visible ? 1 : 0, transitionDuration: `${phase === 'revealing' ? REVEAL_MS : COVER_MS}ms` }}
    >
      <p
        role="status"
        className="text-lg sm:text-xl font-semibold font-title text-foreground transition-opacity duration-200"
        style={{ opacity: textShown ? 1 : 0 }}
      >
        {t(...label)}
      </p>
    </div>
  );
};
