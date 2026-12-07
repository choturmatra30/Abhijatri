import { useEffect, useState } from 'react';
import { useSession } from '../context/SessionContext';
import { lastBriefOwner } from '../offline/briefStore';

/**
 * Whose saved trip briefs this page may show, and whether the server can be asked.
 * - A signed-in member: their own briefs, from the server, with the device copies as a fallback.
 * - The app started offline (sign-in unknown): the copies of the member last signed in on this device.
 *   Sign-out deletes the copies, so any that remain belong to that member (E09).
 * - A guest: none.
 */
export function useBriefOwner(): { owner: string | null; online: boolean; loading: boolean } {
  const { session, status } = useSession();
  const memberId = session.kind === 'member' ? session.userId : null;
  const [offlineOwner, setOfflineOwner] = useState<string | null | undefined>(undefined);

  useEffect(() => {
    if (status !== 'unreachable' || memberId) return;
    let active = true;
    void lastBriefOwner().then((owner) => {
      if (active) setOfflineOwner(owner);
    });
    return () => {
      active = false;
    };
  }, [status, memberId]);

  if (memberId) return { owner: memberId, online: true, loading: false };
  if (status === 'loading') return { owner: null, online: false, loading: true };
  if (status === 'unreachable') return { owner: offlineOwner ?? null, online: false, loading: offlineOwner === undefined };
  return { owner: null, online: false, loading: false };
}
