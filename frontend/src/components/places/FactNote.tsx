import React from 'react';
import { ExternalLink } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { formatCalendarDate } from '../../utils/format';
import { needsRecheck } from './placeText';

interface Props {
  /** The page's day (`as_of`), so the note is right offline too. */
  today: string;
  sourceRef: string;
  publisher?: string;
  licence?: string;
  verifiedOn: string;
  refreshDueOn: string;
  isEstimate: boolean;
  beingChecked?: boolean;
}

/** Where a fact comes from, when it was checked, and an honest label when it is an estimate, old or in question. */
export const FactNote: React.FC<Props> = ({ today, sourceRef, publisher, licence, verifiedOn, refreshDueOn, isEstimate, beingChecked }) => {
  const { language, t } = useLanguage();
  const label = 'rounded-md px-1.5 py-0.5 font-semibold';
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-muted-foreground">
      {isEstimate && <span className={`${label} bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200`}>{t('আনুমানিক', 'Estimate')}</span>}
      {needsRecheck(refreshDueOn, today) && (
        <span className={`${label} bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200`}>{t('সম্প্রতি যাচাই হয়নি', 'Not recently verified')}</span>
      )}
      {beingChecked && <span className={`${label} bg-sky-100 text-sky-900 dark:bg-sky-900/40 dark:text-sky-200`}>{t('তথ্য যাচাই চলছে', 'Being checked')}</span>}
      <a href={sourceRef} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-6 items-center gap-1 underline underline-offset-2 hover:text-foreground">
        {t('সূত্র', 'Source')}
        {publisher && <span lang="en">: {publisher}</span>}
        <ExternalLink size={11} aria-hidden="true" />
      </a>
      <span>
        {t('যাচাই', 'Verified')}: {formatCalendarDate(verifiedOn, language)}
      </span>
      {licence?.includes('OpenStreetMap') && (
        <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer license" lang="en" className="underline underline-offset-2">
          ODbL
        </a>
      )}
    </div>
  );
};
