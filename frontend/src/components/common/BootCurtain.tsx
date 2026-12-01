import { useEffect } from 'react';
import { useSession } from '../../context/SessionContext';

/** The boot screen never stays longer than this after the page started, even with a slow server. */
const MAX_WAIT_MS = 2500;
/** How often the page behind is checked. */
const CHECK_EVERY_MS = 50;
const FADE_MS = 350;

/**
 * Lifts the boot screen from `index.html` (owner, 1 Dec 2026): every full page load or refresh starts
 * behind "Loading… Hang tight", so half-built frames never show, and it lifts the moment the page
 * behind is ready. The checks run side by side from the first moment, not one after another (owner:
 * a reload must not wait longer than the page itself needs):
 * - the page has drawn its heading and shows no skeleton or spinner (`aria-busy`), checked every 50 ms;
 * - the fonts are ready;
 * - the sign-in check has answered, so the header does not change after the screen lifts.
 * At most 2.5 seconds after the page started, whatever is still loading. Runs once per page load.
 */

let released = false;
let sessionSettled = false;
let fontsReady = false;
void (typeof document !== 'undefined' && document.fonts ? document.fonts.ready : Promise.resolve()).then(() => {
  fontsReady = true;
});

function pageLooksReady(): boolean {
  const root = document.getElementById('root');
  if (!root || !root.querySelector('h1')) return false; // nothing meaningful drawn yet
  return !root.querySelector('[aria-busy="true"]'); // a skeleton or spinner is still showing
}

function lift(): void {
  if (released) return;
  released = true;
  const curtain = document.getElementById('boot-curtain');
  if (!curtain) return;
  curtain.classList.add('boot-done');
  curtain.setAttribute('aria-hidden', 'true');
  window.setTimeout(() => curtain.remove(), FADE_MS + 50);
}

if (typeof window !== 'undefined' && document.getElementById('boot-curtain')) {
  const timer = window.setInterval(() => {
    const late = performance.now() >= MAX_WAIT_MS;
    if (released || late || (sessionSettled && fontsReady && pageLooksReady())) {
      window.clearInterval(timer);
      // One more frame so the page behind is painted before it is revealed.
      requestAnimationFrame(() => requestAnimationFrame(lift));
    }
  }, CHECK_EVERY_MS);
}

/** Tells the boot screen when the sign-in check has answered. Renders nothing. */
export function BootCurtain(): null {
  const { status } = useSession();
  useEffect(() => {
    if (status !== 'loading') sessionSettled = true;
  }, [status]);
  return null;
}
