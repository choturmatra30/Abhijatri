/**
 * #322: one reminder per sign-in on the page the member lands on. Sign-in marks it; the first app page takes it.
 * Kept in memory, so a reload or a later visit does not bring it back.
 */
let justSignedIn = false;

export const markSignedIn = (): void => { justSignedIn = true; };

/** The path to show the reminder on, once: not on Overview, which has its own card, nor on the form itself. */
export function takeLanding(pathname: string): string | null {
  if (!justSignedIn) return null;
  justSignedIn = false;
  const path = pathname.replace(/\/+$/, '');
  return ['/overview', '/verify'].includes(path) ? null : pathname;
}
