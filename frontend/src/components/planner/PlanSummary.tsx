import React, { forwardRef } from 'react';
import { ArrowDown, History } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { formatNumber, pick } from '../../utils/format';
import { formatTaka } from '../../utils/planner';
import type { Estimate } from '../../types/planner';
import { RoundingNote } from './EstimateResult';
import { Button } from '@/components/ui/button';

const muted = 'text-on-surface-variant dark:text-on-dark-muted';

/**
 * #291: on a wide window (1280 px and up) the planner's form leaves room on its right; this compact summary stays in
 * view there, so the cost can be read while the choices are adjusted: the total, per person, the likely range and the
 * budget verdict, and a way to the full breakdown below. After an edit it says plainly that the figures are the
 * previous estimate. Not shown on narrower windows (`hidden xl:flex`), where the page stays one column.
 * The heading takes focus after Calculate on a wide window instead of the page scrolling away from the form.
 */
export const PlanSummary = forwardRef<HTMLHeadingElement, {
  estimate: Estimate | null;
  outdated: boolean;
  verdict?: React.ReactNode;
  onShowDetails: () => void;
}>(({ estimate, outdated, verdict, onShowDetails }, headingRef) => {
  const { language, t } = useLanguage();
  const taka = (value: number) => formatTaka(value, (n) => formatNumber(n, language));
  return (
    <aside aria-labelledby="plan-summary-heading" className="hidden xl:flex sticky top-20 tonal-card p-5 flex-col gap-3">
      <h2 id="plan-summary-heading" ref={headingRef} tabIndex={-1} className="text-base font-bold font-title text-on-surface dark:text-on-dark outline-none">
        {t('আপনার হিসাব', 'Your estimate')}
        {estimate && <span className={`block text-sm font-normal ${muted}`}>{pick(language, estimate.destination.name.bn, estimate.destination.name.en)}</span>}
      </h2>
      {!estimate ? (
        <p className={`text-sm ${muted}`}>
          {t('ভ্রমণের তথ্য দিয়ে হিসাব করুন; পছন্দ বদলানোর সময় মোট খরচ এখানে দেখা যাবে।', 'Fill in the trip and calculate; the total stays here while you adjust your choices.')}
        </p>
      ) : (
        <>
          {outdated && (
            <p className="flex gap-2 items-start rounded-lg border border-border bg-muted p-2.5 text-sm">
              <History size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>{t('আগের হিসাব', 'Previous estimate')}</strong>{' '}
                {t('আপনি তথ্য বদলেছেন; নতুন হিসাবের জন্য আবার হিসাব করুন।', 'You changed the trip; calculate again to update it.')}
              </span>
            </p>
          )}
          <div className={`flex flex-col gap-3 transition-opacity${outdated ? ' opacity-60' : ''}`}>
            <div>
              <p className={`text-xs font-bold ${muted}`}>{t('মোট (প্রত্যাশিত)', 'Total (expected)')}</p>
              <p className="text-2xl font-bold font-title text-on-surface dark:text-on-dark">{taka(estimate.display_total.expected)}</p>
              <p className={`text-xs ${muted}`}>{t('সম্ভাব্য পরিসর', 'Likely range')}: {taka(estimate.display_total.low)} – {taka(estimate.display_total.high)}</p>
            </div>
            <div>
              <p className={`text-xs font-bold ${muted}`}>{t('জনপ্রতি (প্রত্যাশিত)', 'Per person (expected)')}</p>
              <p className="text-lg font-bold font-title text-on-surface dark:text-on-dark">{taka(estimate.display_per_person.expected)}</p>
              <RoundingNote estimate={estimate} className="mt-1" />
            </div>
          </div>
          {!outdated && verdict}
          <Button type="button" variant="outline" size="sm" className="self-start" onClick={onShowDetails}>
            <ArrowDown aria-hidden="true" />
            {t('পুরো হিসাব দেখুন', 'See the full breakdown')}
          </Button>
        </>
      )}
    </aside>
  );
});
PlanSummary.displayName = 'PlanSummary';
