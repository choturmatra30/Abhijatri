import { useSession } from '../context/SessionContext';
import type { DraftViewer } from '../offline/draftStore';

/**
 * Who the drafts belong to right now; null while the sign-in is still being checked. A file of its own so the
 * drafts banner on every page does not bring the review form's draft hook into the app's first file (#262).
 */
export function useDraftViewer(): DraftViewer | null {
  const { session, status } = useSession();
  if (status === 'loading') return null;
  if (status === 'unreachable') return { kind: 'unknown' };
  return session.kind === 'member' ? { kind: 'member', userId: session.userId } : { kind: 'guest' };
}

export const viewerKeyOf = (viewer: DraftViewer | null) =>
  viewer ? (viewer.kind === 'member' ? `member:${viewer.userId}` : viewer.kind) : 'none';
