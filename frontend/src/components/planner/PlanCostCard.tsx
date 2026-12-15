import React from 'react';
import { Link } from 'react-router-dom';
import { Calculator } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useApiResource } from '../../hooks/useApiResource';
import { useOnlineStatus } from '../../hooks/useNetworkState';
import { listPlannerDestinations } from '../../api/planner';
import { buttonVariants } from '@/components/ui/button';

/**
 * "Plan the cost" on a destination page (E13): opens the planner with this destination chosen.
 * Shown only when the destination has a price list (GET /planner/destinations), so the link never leads
 * to a planner that cannot calculate. Hidden offline, since an estimate needs the server.
 */
export const PlanCostCard: React.FC<{ destinationId: string; className?: string }> = ({ destinationId, className }) => {
  const { t } = useLanguage();
  const online = useOnlineStatus();
  const { data } = useApiResource((signal) => (online ? listPlannerDestinations(signal) : Promise.resolve(null)), [online]);

  if (!online || !data?.some((d) => d.id === destinationId)) return null;

  return (
    <section aria-labelledby="plan-cost-heading" className={className}>
      <h2 id="plan-cost-heading" className="flex items-center gap-2 text-sm font-bold font-title text-foreground">
        <Calculator size={16} className="text-primary" aria-hidden="true" />
        {t('ভ্রমণের খরচ', 'Trip cost')}
      </h2>
      <p className="text-sm text-muted-foreground">
        {t(
          'আপনার দল, দিন ও পছন্দ অনুযায়ী উৎস ও তারিখসহ খরচের হিসাব দেখুন; সাইন ইন করলে সংরক্ষণও করা যায়।',
          'See an itemised estimate with sources and dates for your group, days and choices; sign in to save it.',
        )}
      </p>
      <Link to={`/planner?destination=${encodeURIComponent(destinationId)}`} className={buttonVariants({ size: 'sm', className: 'self-start' })}>
        <Calculator aria-hidden="true" />
        {t('খরচের হিসাব করুন', 'Plan the cost')}
      </Link>
    </section>
  );
};
