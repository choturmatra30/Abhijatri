import React, { Suspense, useEffect, useRef, useState } from 'react';
import { LoadingState } from '../common/StatusViews';
import { RouteErrorBoundary } from '../common/RouteErrorBoundary';
import { useLocation, useOutlet } from 'react-router-dom';
import { Navbar } from './Navbar';
import { Sidebar } from './Sidebar';
import { NetworkBanner, SessionExpiredBanner } from '../common/StatusBanners';
import { PackNotices } from '../offline/PackNotices';
import { PendingDraftsBanner } from '../offline/PendingDraftsBanner';
import { useDrafts } from '../../hooks/useDrafts';

/** How long the old page takes to fade out before the new one fades in (owner, 1 Dec 2026). */
const FADE_OUT_MS = 150;

export const AppLayout: React.FC = () => {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const outlet = useOutlet();
  const { pathname } = useLocation();
  // Moving to another page fades the old one out, then the new one in, so the page never swaps in one
  // frame. Only a new path fades (not a filter in the query). Skipped with reduced motion, and while a
  // destination card glides between pages (utils/pageMorph runs its own transition, html.page-morph).
  const [shownPath, setShownPath] = useState(pathname);
  const fadingOut = shownPath !== pathname;
  const held = useRef(outlet);
  if (!fadingOut) held.current = outlet;
  // During a card glide the new page must not fade in either: the gliding card would start see-through.
  const morphing = typeof document !== 'undefined' && document.documentElement.classList.contains('page-morph');
  useEffect(() => {
    if (shownPath === pathname) return undefined;
    const morphing = document.documentElement.classList.contains('page-morph');
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
    if (morphing || reduced) {
      setShownPath(pathname);
      return undefined;
    }
    const timer = window.setTimeout(() => setShownPath(pathname), FADE_OUT_MS);
    return () => window.clearTimeout(timer);
  }, [pathname, shownPath]);
  // Unsent review drafts on this device (R15): the sidebar count and the reconnect banner.
  const { unsent } = useDrafts();

  // Cards inside the app use a tighter corner than the account pages (owner's UI checks, 30 Nov 2026).
  return (
    <div className="min-h-screen text-on-surface dark:text-on-dark flex [--card-radius:0.375rem]">
      {/* Sidebar Navigation */}
      {/* Hidden in print: an exported trip brief prints only the page (E13). */}
      <div className="contents print:hidden">
        <Sidebar
          isOpen={isSidebarOpen}
          onClose={() => setIsSidebarOpen(false)}
          unsentDrafts={unsent.length}
        />
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col lg:pl-[263px] print:pl-0 min-w-0">
        <div className="contents print:hidden">
          <Navbar
            onToggleSidebar={() => setIsSidebarOpen((prev) => !prev)}
            isSidebarOpen={isSidebarOpen}
          />
          <NetworkBanner />
          <SessionExpiredBanner />
          <PackNotices />
          <PendingDraftsBanner count={unsent.length} />
        </div>
        <main className="flex-1 p-4 sm:p-6 lg:p-8 print:p-0 max-w-7xl w-full mx-auto">
          <div
            key={shownPath}
            className={fadingOut ? 'opacity-0 transition-opacity duration-150' : morphing ? '' : 'motion-safe:animate-in motion-safe:fade-in duration-200'}
          >
            <RouteErrorBoundary resetKey={pathname} showDestinationsLink>
              <Suspense fallback={<LoadingState />}>{fadingOut ? held.current : outlet}</Suspense>
            </RouteErrorBoundary>
          </div>
        </main>
      </div>
    </div>
  );
};
