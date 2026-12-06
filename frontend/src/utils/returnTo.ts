/**
 * Where to go after signing in (M1-10). The page the person came from (`state.from`, set by
 * SignInLink) wins, then a `?next=` path, then the dashboard. Only a path on this site is accepted
 * (no other site, no `//host`), and never a sign-in or account page: going "back" to /login after
 * signing in kept the sign-in page on screen on "Please wait…".
 */
const ACCOUNT_PAGES = ['/', '/login', '/register', '/guest', '/verify-email', '/forgot-password', '/reset-password'];

export const DEFAULT_RETURN = '/overview';

/** A same-site path worth returning to, or null. */
export function safeReturnPath(candidate: unknown): string | null {
  if (typeof candidate !== 'string') return null;
  const path = candidate.trim();
  if (!path.startsWith('/') || path.startsWith('//') || path.includes('\\')) return null;
  const pathname = path.split(/[?#]/)[0].replace(/\/+$/, '') || '/';
  return ACCOUNT_PAGES.includes(pathname) ? null : path;
}

/** The return path from router state (`{ from }`) or a `?next=` query string. */
export function returnTarget(state: unknown, search: string): string {
  const from = state && typeof state === 'object' ? (state as { from?: unknown }).from : undefined;
  return safeReturnPath(from) ?? safeReturnPath(new URLSearchParams(search).get('next')) ?? DEFAULT_RETURN;
}

/** Router state to hand on to the next account page, so the return path survives the detour. */
export function carriedState(state: unknown): { from: string } | undefined {
  const from = state && typeof state === 'object' ? (state as { from?: unknown }).from : undefined;
  const safe = safeReturnPath(from);
  return safe ? { from: safe } : undefined;
}
