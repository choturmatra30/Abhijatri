import type React from 'react';

/**
 * The destination card hand-over (owner, 1 Dec 2026). "View" on the Destinations list glides the
 * clicked card to the top of the destination page while the rest of the page cross-fades; "Back to all
 * destinations" plays it in reverse and returns to where the list was scrolled. It uses the browser's
 * view transitions: the card gets a `view-transition-name` only for the length of the transition (a
 * permanent name would pull the cards out of the theme switch's circular reveal). Browsers without
 * view transitions, and reduced motion, just change page.
 */

const cardSelector = (id: string) => `[data-dest-card="${CSS.escape(id)}"]`;
let listScrollY = 0;

const supported = () =>
  typeof document.startViewTransition === 'function' && !(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false);

/**
 * Resolves with the card on the new page: an element matching `selector` other than `old` (React
 * Router applies a page change as a deferred update, so the old page can still be in place for a few
 * frames). After `timeout` ms it gives up and the page simply cross-fades.
 */
function whenNewCard(selector: string, old: Element | null, timeout = 1500): Promise<HTMLElement | null> {
  return new Promise((resolve) => {
    const start = performance.now();
    const look = () => {
      const found = [...document.querySelectorAll<HTMLElement>(selector)].find((element) => element !== old) ?? null;
      if (found || performance.now() - start > timeout) resolve(found);
      // A timer, not requestAnimationFrame: the browser pauses frames while it waits for this callback.
      else window.setTimeout(look, 16);
    };
    look();
  });
}

function morph(id: string, go: () => void, scrollTo: () => void): void {
  if (!supported()) {
    go();
    scrollTo();
    return;
  }
  const name = `dest-card-${id.replace(/[^a-zA-Z0-9-]/g, '')}`;
  const from = document.querySelector<HTMLElement>(cardSelector(id));
  if (from) from.style.viewTransitionName = name;
  let to: HTMLElement | null = null;
  document.documentElement.classList.add('page-morph');
  const transition = document.startViewTransition(async () => {
    if (from) from.style.viewTransitionName = '';
    go();
    to = await whenNewCard(cardSelector(id), from);
    scrollTo();
    if (to) to.style.viewTransitionName = name;
  });
  void transition.finished.finally(() => {
    document.documentElement.classList.remove('page-morph');
    if (to) to.style.viewTransitionName = '';
  });
}

/** From the list to a destination: remember the list's scroll position, open the page at the top. */
export function openDestination(id: string, navigate: () => void): void {
  listScrollY = window.scrollY;
  morph(id, navigate, () => window.scrollTo(0, 0));
}

/** From a destination back to the list, where it was scrolled. */
export function backToDestinations(id: string, navigate: () => void): void {
  const y = listScrollY;
  morph(id, navigate, () => window.scrollTo(0, y));
}

/** A plain left click without modifier keys: the only click the hand-over takes over (new tabs still work). */
export const isPlainClick = (event: React.MouseEvent) =>
  event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
