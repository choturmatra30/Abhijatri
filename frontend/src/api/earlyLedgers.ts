/**
 * A member's open ledgers, asked early (#295).
 *
 * `/ledgers` used to ask for the list only after the session check had answered, the app's code had arrived and the
 * page had mounted: about 0.9 s of waiting on a phone after the session was known. On `/ledgers`, `public/boot.js`
 * now asks for the open ledgers as soon as its early session answer (earlySession.ts) says a member is signed in, and
 * leaves the pending answer on `window.__abjEarlyLedgers`. Guests never send it.
 *
 * The list takes it once, and only for the member the app has signed in: the answer is used only if it was asked for
 * that same user id, the app calls the API on its own address, and it is younger than EARLY_LEDGERS_MAX_AGE_MS.
 * Otherwise (another member, a guest, a failed or late answer) the promise rejects and `apiRequest` asks again with
 * the current cookies, so no other account's ledgers can ever be shown. The server still checks every request.
 */
import { API_BASE_URL } from './client';

export interface EarlyLedgers {
  /** Date.now() when boot.js set it up. */
  at: number;
  /** The member it was asked for and the pending answer; null when the session was not a member's. */
  answer: Promise<{ userId: string; response: Promise<Response> } | null>;
}

declare global {
  interface Window {
    __abjEarlyLedgers?: EarlyLedgers;
  }
}

export const EARLY_LEDGERS_MAX_AGE_MS = 30_000;

/**
 * The early open-ledgers answer for this member, once; undefined if there is none that fits. The promise rejects when
 * it turns out to belong to nobody or someone else, so the caller's request is sent again (`prefetched`).
 */
export function takeEarlyLedgers(userId: string, now: number = Date.now(), apiBase: string = API_BASE_URL): Promise<Response> | undefined {
  if (typeof window === 'undefined') return undefined;
  const early = window.__abjEarlyLedgers;
  if (!early) return undefined;
  window.__abjEarlyLedgers = undefined;
  if (apiBase !== '' || now - early.at > EARLY_LEDGERS_MAX_AGE_MS) return undefined;
  return early.answer.then((answer) => {
    if (!answer || answer.userId !== userId) throw new Error('The early ledger list was not asked for this member.');
    return answer.response;
  });
}
