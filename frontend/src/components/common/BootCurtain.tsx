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
 * - the fonts are ready.
 * At most 2.5 seconds after the page started, whatever is still loading. Runs once per page load.
 *
 * It no longer waits for the sign-in check itself (#293, owner 24 Dec 2026): a public page such as the planner is
 * usable as soon as its own data is ready. What depends on the session says so instead: a members-only page shows its
 * loading view (`aria-busy`) until the check answers, as do the front page's guest-or-member choice and the review
 * form, so the screen still waits for those; the header's account parts show a neutral placeholder of the same size
 * meanwhile (no "Sign in", no member links), so it never shows the wrong person.
 */

let released = false;
let markGone!: () => void;
/**
 * Resolves once the boot screen is gone and the page is on screen (at once when there is none). The web fonts wait
 * for it (main.tsx, #262): started earlier, their 190 KB share a slow link with the page's own first paint.
 */
export const curtainGone = new Promise<void>((resolve) => {
  markGone = resolve;
});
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
  if (!curtain) {
    markGone();
    return;
  }
  curtain.classList.add('boot-done');
  curtain.setAttribute('aria-hidden', 'true');
  window.setTimeout(() => {
    curtain.remove();
    markGone();
  }, FADE_MS + 50);
}

if (typeof window === 'undefined' || !document.getElementById('boot-curtain')) markGone();
else {
  const timer = window.setInterval(() => {
    const late = performance.now() >= MAX_WAIT_MS;
    if (released || late || (fontsReady && pageLooksReady())) {
      window.clearInterval(timer);
      // One more frame so the page behind is painted before it is revealed.
      requestAnimationFrame(() => requestAnimationFrame(lift));
    }
  }, CHECK_EVERY_MS);
}

/** Renders nothing; importing this module starts the boot screen's watch above. */
export function BootCurtain(): null {
  return null;
}
