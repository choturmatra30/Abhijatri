/**
 * Who is signed in, asked early (#292).
 *
 * Every page load asks `GET /auth/session` once the app has started (SessionContext). On Slow 3G that request used to
 * leave only after the app's main code had arrived, then shared the link with the page's own code and the fonts, so a
 * guest on Tours waited about 8 s to learn they had to sign in. `public/boot.js` now sends the same request from the
 * page head and leaves the pending answer on `window.__abjEarlySession`; the first session check takes it once.
 *
 * Same request (address, cookies, headers); `apiRequest` treats the answer as its own, with the same error contract and
 * deadline, and asks again if the early one failed to arrive. Left unused, and asked again, when the app calls the API
 * on another address (VITE_API_DIRECT) or the answer is older than EARLY_SESSION_MAX_AGE_MS.
 */
import { API_BASE_URL } from './client';

export interface EarlySession {
  /** Date.now() when boot.js sent the request. */
  at: number;
  response: Promise<Response>;
}

declare global {
  interface Window {
    __abjEarlySession?: EarlySession;
  }
}

export const EARLY_SESSION_MAX_AGE_MS = 30_000;

/** The early session answer, once; undefined if there is none that fits. */
export function takeEarlySession(now: number = Date.now(), apiBase: string = API_BASE_URL): Promise<Response> | undefined {
  if (typeof window === 'undefined') return undefined;
  const early = window.__abjEarlySession;
  if (!early) return undefined;
  window.__abjEarlySession = undefined;
  if (apiBase !== '' || now - early.at > EARLY_SESSION_MAX_AGE_MS) return undefined;
  return early.response;
}
