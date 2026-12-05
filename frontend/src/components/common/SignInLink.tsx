import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { carriedState, safeReturnPath } from '../../utils/returnTo';

/**
 * A link to /login that remembers the current page, so signing in returns the person to where
 * they were (SignInPage reads `state.from`).
 */
export const SignInLink: React.FC<{ className?: string; children: React.ReactNode }> = ({ className, children }) => {
  const location = useLocation();
  // M1-10: from an account page (the "session expired" banner on /login, say) hand on the page the
  // person originally came from, never the account page itself.
  const here = `${location.pathname}${location.search}`;
  const from = safeReturnPath(here) ?? carriedState(location.state)?.from;
  return (
    <Link to="/login" state={from ? { from } : undefined} className={className}>
      {children}
    </Link>
  );
};
