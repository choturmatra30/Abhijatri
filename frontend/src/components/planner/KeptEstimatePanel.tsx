import React, { useEffect, useState } from 'react';
import { HardDrive } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { listEstimates, type KeptEstimate } from '../../offline/estimateStore';
import { formatDateTime, pick } from '../../utils/format';
import { EstimateResult } from './EstimateResult';
import { Button } from '@/components/ui/button';

/**
 * The estimates kept on this device (#181; FR10, US3), shown when the planner cannot reach the server.
 * A guest's estimate is readable in airplane mode this way; a member's saved trip briefs stay under Saved trips.
 * `preferredDestinationId` (the planner's `?destination=`) is shown first when there is a copy for it.
 */
export const KeptEstimatePanel: React.FC<{ preferredDestinationId?: string }> = ({ preferredDestinationId }) => {
  const { language, t } = useLanguage();
  const [kept, setKept] = useState<KeptEstimate[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    void listEstimates().then((rows) => {
      if (!live) return;
      setKept(rows);
      const preferred = rows.find((row) => row.destination_id === preferredDestinationId);
      setSelected((preferred ?? rows[0])?.destination_id ?? null);
    });
    return () => {
      live = false;
    };
  }, [preferredDestinationId]);

  if (!kept || kept.length === 0) return null;
  const shown = kept.find((row) => row.destination_id === selected) ?? kept[0];

  return (
    <section aria-labelledby="kept-estimates-heading" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="kept-estimates-heading" className="flex items-center gap-2 text-lg font-bold font-title text-on-surface dark:text-on-dark">
          <HardDrive size={18} aria-hidden="true" />
          {t('এই ডিভাইসে রাখা হিসাব', 'Estimates kept on this device')}
        </h2>
        <p className="text-sm text-on-surface-variant dark:text-on-dark-muted">
          {t(
            `${formatDateTime(shown.kept_at, language)}-এ হিসাব করা। দাম বদলে থাকতে পারে; ইন্টারনেট ফিরলে আবার হিসাব করুন।`,
            `Calculated ${formatDateTime(shown.kept_at, language)}. Prices may have changed since; calculate again when you are online.`,
          )}
        </p>
      </div>
      {kept.length > 1 && (
        <div role="group" aria-label={t('গন্তব্য বাছুন', 'Choose a destination')} className="flex flex-wrap gap-2">
          {kept.map((row) => (
            <Button
              key={row.destination_id}
              type="button"
              size="sm"
              variant={row.destination_id === shown.destination_id ? 'default' : 'outline'}
              aria-pressed={row.destination_id === shown.destination_id}
              onClick={() => setSelected(row.destination_id)}
            >
              {pick(language, row.estimate.destination.name.bn, row.estimate.destination.name.en)}
            </Button>
          ))}
        </div>
      )}
      <EstimateResult estimate={shown.estimate} outdated={false} />
    </section>
  );
};
