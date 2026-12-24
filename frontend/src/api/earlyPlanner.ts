/**
 * The cost planner opened directly starts its destination list early (#262).
 *
 * `/planner` shows its form only once the list of destinations with prices has arrived, and the page asked for it
 * only after the app's code had downloaded and run: on a slow phone the last wait before the planner could be used.
 * On `/planner`, `public/boot.js` now starts the same public GET (same URL, same headers, the site's own cookies)
 * while the code downloads, and leaves the pending answer on `window.__abjEarlyPlanner`.
 *
 * The planner takes it once, through `listPlannerDestinations`, and `apiRequest` treats it like its own request (the
 * same error contract, deadline and abort). It is left unused, and the page asks again, when it is older than
 * EARLY_PLANNER_MAX_AGE_MS or the app does not call the API on its own address (VITE_API_DIRECT). Taken at most once,
 * so Try again and a later visit ask the server again.
 */
import { API_BASE_URL } from './client';

export interface EarlyPlanner {
  /** Date.now() when boot.js sent the request. */
  at: number;
  response: Promise<Response>;
}

declare global {
  interface Window {
    __abjEarlyPlanner?: EarlyPlanner;
  }
}

export const EARLY_PLANNER_MAX_AGE_MS = 30_000;

/** The early destination list, once; undefined if there is none that fits. */
export function takeEarlyPlanner(now: number = Date.now(), apiBase: string = API_BASE_URL): Promise<Response> | undefined {
  if (typeof window === 'undefined') return undefined;
  const early = window.__abjEarlyPlanner;
  if (!early) return undefined;
  window.__abjEarlyPlanner = undefined;
  if (apiBase !== '' || now - early.at > EARLY_PLANNER_MAX_AGE_MS) return undefined;
  return early.response;
}
