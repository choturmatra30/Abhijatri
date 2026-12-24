import React, { Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react';
import { useLanguage } from '../../context/LanguageContext';
import { BoundaryCore } from './RouteErrorBoundary';

/**
 * A part of a page whose code loads only when its spot comes within `margin` of the screen (#233). Until
 * then, and while the code arrives, the spot holds `className` (give it a min-height, so nothing jumps). For
 * below-the-fold parts: their downloads then don't compete with the page's first photo and text.
 *
 * `load` returns the component (a dynamic import). The browser keeps a loaded module, so opening the page
 * again does not fetch it again. If the code cannot be fetched (connection lost, or a new version removed the
 * old file), only this part says so, with Try again; the rest of the page keeps working.
 */
export function WhenNear<P extends object>({
  load,
  props,
  className,
  margin = '300px 0px',
}: {
  load: () => Promise<React.ComponentType<P>>;
  props: P;
  className?: string;
  margin?: string;
}): React.ReactElement {
  const { t } = useLanguage();
  const spot = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const element = spot.current;
    if (near || !element) return undefined;
    if (typeof IntersectionObserver === 'undefined') { setNear(true); return undefined; }
    const watcher = new IntersectionObserver((seen) => { if (seen.some((s) => s.isIntersecting)) setNear(true); }, { rootMargin: margin });
    watcher.observe(element);
    return () => watcher.disconnect();
  }, [near, margin]);

  // A new lazy wrapper per attempt: React keeps a failed one failed, so Try again needs a fresh one.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const Part = useMemo(() => lazy(async () => ({ default: await load() })) as unknown as React.ComponentType<P>, [attempt]);

  const holder = <div ref={spot} className={className} />;
  if (!near) return holder;
  return (
    <BoundaryCore
      resetKey={String(attempt)}
      renderFallback={() => (
        <div role="alert" className={`${className ?? ''} flex flex-col items-start justify-center gap-2 p-5 text-sm text-muted-foreground`}>
          <p>{t('এই অংশটি লোড করা যায়নি। সংযোগ দেখে আবার চেষ্টা করুন।', 'This part could not load. Check your connection and try again.')}</p>
          <button
            type="button"
            onClick={() => setAttempt((n) => n + 1)}
            className="min-h-[44px] font-semibold underline underline-offset-2 text-primary"
          >
            {t('আবার চেষ্টা করুন', 'Try again')}
          </button>
        </div>
      )}
    >
      <Suspense fallback={holder}>
        {React.createElement(Part, props)}
      </Suspense>
    </BoundaryCore>
  );
}
