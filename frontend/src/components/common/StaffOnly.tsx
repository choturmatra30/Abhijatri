import React from 'react';
import { Navigate } from 'react-router-dom';
import { useSession, type Session } from '../../context/SessionContext';
import { LoadingState } from './StatusViews';

/** What a staff-only page does for this visitor: wait for the session check, show, or send away. */
export function staffPageAccess(session: Session, status: 'loading' | 'ready' | 'unreachable'): 'wait' | 'show' | 'leave' {
  if (status === 'loading') return 'wait';
  return session.kind === 'member' && session.role ? 'show' : 'leave';
}

/**
 * Shows its page only to a signed-in staff member (moderator or superadmin); guests and other
 * members are sent to the overview (owner, 30 Nov 2026: the server check page must not be open to
 * everyone). While the session is still being checked nothing is shown, so the page never flashes.
 * The server still decides every staff action; this only keeps the page out of reach.
 */
export const StaffOnly: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { session, status } = useSession();
  const access = staffPageAccess(session, status);
  if (access === 'wait') return <LoadingState />;
  if (access === 'show') return <>{children}</>;
  return <Navigate to="/overview" replace />;
};
