/**
 * A guide opened directly starts its data request early (#233).
 *
 * `public/boot.js` runs in the page head, before the app's code has downloaded. On a `/destinations/<id>`
 * address it starts the same public GET the guide page would send later (same URL, same headers, the site's
 * own cookies), and leaves the pending answer on `window.__abjEarlyGuide`. On Slow 3G that saves the wait
 * between the code arriving and the request going out.
 *
 * The guide page takes the answer once, through `getDestination`, and `apiRequest` treats it like its own
 * request: the same error contract, the same saved-copy rules, the same deadline and abort. Nothing is stored:
 * the answer is in memory only, and the service worker caches it by its usual rules (public reads only).
 *
 * It is left unused, and the page asks again, when:
 * - it is for another guide, or older than EARLY_GUIDE_MAX_AGE_MS (a stale answer is never shown);
 * - the app does not call the API on its own address (VITE_API_DIRECT), so the request would differ.
 * Whatever happens it is taken at most once, so a later visit to the same guide asks the server again.
 */
import { API_BASE_URL } from './client';

export interface EarlyGuide {
  id: string;
  /** Date.now() when boot.js sent the request. */
  at: number;
  response: Promise<Response>;
}

declare global {
  interface Window {
    __abjEarlyGuide?: EarlyGuide;
  }
}

export const EARLY_GUIDE_MAX_AGE_MS = 30_000;

/** The early answer for guide `id`, once; undefined if there is none that fits. */
export function takeEarlyGuide(id: string, now: number = Date.now(), apiBase: string = API_BASE_URL): Promise<Response> | undefined {
  if (typeof window === 'undefined') return undefined;
  const early = window.__abjEarlyGuide;
  if (!early) return undefined;
  window.__abjEarlyGuide = undefined;
  if (early.id !== id || apiBase !== '' || now - early.at > EARLY_GUIDE_MAX_AGE_MS) return undefined;
  return early.response;
}
