import React, { useEffect, useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { getDestination } from '../../api/destinations';
import { useRevealCard } from '../common/useRevealCard';
import { describeError } from '../common/StatusViews';
import { AdvisoryCard } from './AdvisoryCard';
import { formatNumber, pick } from '../../utils/format';
import type { Advisory, DestinationSummary } from '../../types';

const countLabel = (count: number, t: (bn: string, en: string) => string) =>
  t(`${formatNumber(count, 'bn')}টি সতর্কতা`, `${count} ${count === 1 ? 'advisory' : 'advisories'}`);

/**
 * The overview's "Advisories" panel (owner, 30 Nov 2026): the destinations with advisories in effect.
 * Once the names show, each destination's advisories (`GET /destinations/{id}`) load in the
 * background, so clicking a name opens a card like the header's user card with them already there,
 * instead of going to the destination page. A click before they arrive shows a short loading state.
 */
export const AdvisoriesPanel: React.FC<{ destinations: DestinationSummary[]; className?: string }> = ({ destinations, className = '' }) => {
  const { t } = useLanguage();
  const withAdvisories = destinations.filter((d) => d.active_advisory_count > 0);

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
            <AdvisoryRow key={d.id} destination={d} />
          ))}
        </ul>
      )}
    </aside>
  );
};

const AdvisoryRow: React.FC<{ destination: DestinationSummary }> = ({ destination: d }) => {
  const { language, t } = useLanguage();
  const name = pick(language, d.name_bn, d.name_en);
  const panelId = useId();
  const [advisories, setAdvisories] = useState<Advisory[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);

  const started = useRef(false);
  const load = () => {
    if (advisories || loading) return;
    started.current = true;
    setLoading(true);
    setFailure(null);
    getDestination(d.id)
      .then((profile) => setAdvisories(profile.advisories))
      .catch((error: unknown) => setFailure(error))
      .finally(() => setLoading(false));
  };

  // Fetch in the background when the browser is idle after the names render.
  useEffect(() => {
    if (started.current) return undefined;
    const idle = window.requestIdleCallback ?? ((run: () => void) => window.setTimeout(run, 200));
    const cancel = window.cancelIdleCallback ?? window.clearTimeout;
    const handle = idle(() => {
      if (!started.current) load();
    });
    return () => cancel(handle);
    // Runs once per destination row; `load` guards against a second fetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
