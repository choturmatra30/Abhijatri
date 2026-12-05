import React, { useCallback, useEffect, useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { loadDestination } from '../../offline/destinationSource';
import { useRevealCard } from '../common/useRevealCard';
import { describeError } from '../common/StatusViews';
import { AdvisoryCard } from './AdvisoryCard';
import { formatNumber, pick } from '../../utils/format';
import type { Advisory, DestinationSummary } from '../../types';

const countLabel = (count: number, t: (bn: string, en: string) => string) =>
  t(`${formatNumber(count, 'bn')}টি সতর্কতা`, `${count} ${count === 1 ? 'advisory' : 'advisories'}`);

type Entry = { status: 'loading' } | { status: 'done'; advisories: Advisory[] } | { status: 'error'; error: unknown };

/**
 * Advisories already loaded in this tab, kept when the overview is left so coming back does not load
 * them again (owner, 30 Nov 2026); after five minutes a copy is fetched again in the background.
 */
const ADVISORIES_FRESH_MS = 5 * 60_000;
const loaded = new Map<string, { advisories: Advisory[]; at: number }>();
const freshCopy = (id: string) => {
  const copy = loaded.get(id);
  return copy && Date.now() - copy.at < ADVISORIES_FRESH_MS ? copy : undefined;
};

/** The browser reports data saving or a 2G connection: then nothing loads until a name is pointed at or clicked. */
function savingData(): boolean {
  const connection = (navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } }).connection;
  return Boolean(connection?.saveData) || /2g/.test(connection?.effectiveType ?? '');
}

/** Runs `fn` when the browser is idle (at the latest after `timeout` ms). */
function whenIdle(fn: () => void, timeout: number): () => void {
  if (window.requestIdleCallback) {
    const handle = window.requestIdleCallback(fn, { timeout });
    return () => window.cancelIdleCallback(handle);
  }
  const handle = window.setTimeout(fn, 300);
  return () => window.clearTimeout(handle);
}

/**
 * The overview's "Advisories" panel (owner, 30 Nov 2026): the destinations with advisories in effect.
 * Clicking a name opens a card like the header's user card with that destination's advisories
 * (`GET /destinations/{id}`), instead of going to the destination page.
 *
 * Loaded advisories are kept for the tab, so returning to the overview does not fetch them again.
 *
 * Loading is lazy so the page never feels slow at first (owner): nothing is fetched until the page and
 * its photos have loaded and the browser is idle; then the destinations load one at a time, each
 * after another idle moment. Pointing at or focusing a name loads that one at once, ahead of the
 * rest. With data saving or a 2G connection only pointing or clicking loads. A click before the
 * advisories arrive shows a short loading state.
 */
export const AdvisoriesPanel: React.FC<{ destinations: DestinationSummary[]; className?: string }> = ({ destinations, className = '' }) => {
  const { t } = useLanguage();
  const withAdvisories = destinations.filter((d) => d.active_advisory_count > 0);
  // Start from what this tab already loaded (even an older copy shows at once while it is refreshed).
  const [entries, setEntries] = useState<Record<string, Entry>>(() =>
    Object.fromEntries([...loaded].map(([id, copy]) => [id, { status: 'done', advisories: copy.advisories } as Entry])),
  );
  const requests = useRef(new Map<string, Promise<void>>());

  const load = useCallback((id: string): Promise<void> => {
    if (freshCopy(id)) return Promise.resolve();
    const pending = requests.current.get(id);
    if (pending) return pending;
    // Keep an older copy on screen while it is refreshed; show "loading" only when there is none.
    if (!loaded.has(id)) setEntries((current) => ({ ...current, [id]: { status: 'loading' } }));
    // M1-12: the same loader as the destination page: a downloaded pack when offline (its expired
    // advisories marked), never the service worker's stale copy when a pack exists.
    const request = loadDestination(id)
      .then(({ profile }) => {
        loaded.set(id, { advisories: profile.advisories, at: Date.now() });
        setEntries((current) => ({ ...current, [id]: { status: 'done', advisories: profile.advisories } }));
      })
      .catch((error: unknown) => {
        requests.current.delete(id); // "Try again" may ask again
        // A failed refresh keeps the older copy; with none, the card shows the error.
        if (!loaded.has(id)) setEntries((current) => ({ ...current, [id]: { status: 'error', error } }));
      })
      .finally(() => {
        if (loaded.has(id)) requests.current.delete(id); // a later refresh after five minutes may ask again
      });
    requests.current.set(id, request);
    return request;
  }, []);

  const ids = withAdvisories.map((d) => d.id).join(',');
  useEffect(() => {
    if (!ids || savingData()) return undefined;
    let cancelled = false;
    let cancelIdle = () => {};
    const next = (queue: string[]) => {
      cancelIdle = whenIdle(() => {
        const [id, ...rest] = queue;
        if (cancelled || !id) return;
        void load(id).then(() => {
          if (!cancelled) next(rest);
        });
      }, 3000);
    };
    const start = () => next(ids.split(','));
    if (document.readyState === 'complete') start();
    else window.addEventListener('load', start, { once: true });
    return () => {
      cancelled = true;
      cancelIdle();
      window.removeEventListener('load', start);
    };
  }, [ids, load]);

  return (
    // `relative z-10` keeps an open card above the destination cards beside the panel.
    <aside aria-labelledby="advisories-heading" className={`relative z-10 flex flex-col gap-3 ${className}`}>
      <h2 id="advisories-heading" className="text-base font-bold font-title text-amber-800 dark:text-amber-300">
        {t('সতর্কতা', 'Advisories')}
      </h2>
      {withAdvisories.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t('এখন কোনো সতর্কতা কার্যকর নেই।', 'No advisories in effect right now.')}</p>
      ) : (
        <ul className="flex flex-col divide-y divide-border">
          {withAdvisories.map((d) => (
            <AdvisoryRow key={d.id} destination={d} entry={entries[d.id]} load={() => void load(d.id)} />
          ))}
        </ul>
      )}
    </aside>
  );
};

const AdvisoryRow: React.FC<{ destination: DestinationSummary; entry: Entry | undefined; load: () => void }> = ({ destination: d, entry, load }) => {
  const { language, t } = useLanguage();
  const name = pick(language, d.name_bn, d.name_en);
  const panelId = useId();
  const advisories = entry?.status === 'done' ? entry.advisories : null;
  const failure = entry?.status === 'error' ? entry.error : null;

  // Rows: the heading, each advisory (or one loading / error row), the link to the destination.
  const rows = 2 + (advisories ? Math.max(advisories.length, 1) : 1);
  const card = useRevealCard<HTMLLIElement>(rows);
  let row = 0;

  return (
    <li className="relative" ref={card.wrapper}>
      <button
        ref={card.trigger}
        type="button"
        aria-expanded={card.open}
        aria-controls={panelId}
        // Pointing at or focusing a name loads it ahead of the background queue.
        onPointerEnter={load}
        onFocus={load}
        onClick={() => {
          if (!card.open) load();
          card.toggle();
        }}
        className="w-full flex items-center justify-between gap-3 min-h-11 py-1.5 text-left text-sm group cursor-pointer"
      >
        <span className="font-semibold text-foreground group-hover:text-primary group-hover:underline underline-offset-4">{name}</span>
        <span className="shrink-0 text-xs font-semibold text-amber-800 dark:text-amber-300">{countLabel(d.active_advisory_count, t)}</span>
      </button>

      {card.shown && (
        <div
          id={panelId}
          className={`absolute left-0 right-0 sm:left-auto top-full mt-1 z-30 sm:w-[min(26rem,calc(100vw-2rem))] max-h-[70vh] overflow-auto p-4 rounded-md border border-surface-muted bg-card text-card-foreground flex flex-col gap-3 origin-top-right ${card.boxClass}`}
          style={card.boxStyle}
        >
          <div className={card.rowClass} style={card.rowStyle(row++)}>
            <p className="text-lg font-bold font-title leading-tight text-foreground">{name}</p>
            <p className="text-xs text-muted-foreground">{countLabel(d.active_advisory_count, t)}</p>
          </div>

          {advisories ? (
            advisories.length === 0 ? (
              <p className={`text-sm text-muted-foreground ${card.rowClass}`} style={card.rowStyle(row++)}>
                {t('এই মুহূর্তে কোনো কার্যকর সতর্কতা নেই।', 'No advisories are in effect right now.')}
              </p>
            ) : (
              advisories.map((advisory) => (
                <div key={advisory.id} className={card.rowClass} style={card.rowStyle(row++)}>
                  <AdvisoryCard advisory={advisory} />
                </div>
              ))
            )
          ) : failure ? (
            <div className={`flex flex-col items-start gap-2 ${card.rowClass}`} style={card.rowStyle(row++)}>
              <p role="alert" className="text-sm text-error-alert dark:text-red-400">{describeError(failure, t)}</p>
              <button type="button" onClick={load} className="text-sm font-semibold text-primary hover:underline underline-offset-4 cursor-pointer">
                {t('আবার চেষ্টা করুন', 'Try again')}
              </button>
            </div>
          ) : (
            <div role="status" className={`flex flex-col gap-2 ${card.rowClass}`} style={card.rowStyle(row++)}>
              <span className="sr-only">{t('সতর্কতা লোড হচ্ছে…', 'Loading advisories…')}</span>
              <span aria-hidden="true" className="h-4 w-2/3 rounded bg-muted" />
              <span aria-hidden="true" className="h-3 w-full rounded bg-muted" />
              <span aria-hidden="true" className="h-3 w-5/6 rounded bg-muted" />
            </div>
          )}

          <div className={card.rowClass} style={card.rowStyle(row++)}>
            <Link
              to={`/destinations/${d.id}`}
              onClick={card.closeNow}
              className="inline-flex items-center min-h-10 text-sm font-semibold text-primary hover:underline underline-offset-4"
            >
              {t('গন্তব্যের পাতা খুলুন', 'Open the destination page')}
            </Link>
          </div>
        </div>
      )}
    </li>
  );
};
