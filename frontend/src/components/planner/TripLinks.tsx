import React from 'react';
import { Link } from 'react-router-dom';
import { MapPinned, PenLine } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { PackDownloadButton } from '../offline/PackDownloadButton';
import { pick } from '../../utils/format';
import type { BilingualText } from '../../types/planner';
import { buttonVariants } from '@/components/ui/button';

/**
 * The rest of the trip around an estimate or a saved brief (E13): the destination's guide, advisories,
 * contacts and reviews, writing a review, and (on a saved brief) its offline pack, so the guide is
 * readable on the trip without internet alongside the brief.
 */
export const TripLinks: React.FC<{ destination: { id: string; name: BilingualText }; offlinePack?: boolean }> = ({ destination, offlinePack = false }) => {
  const { language, t } = useLanguage();
  const name = pick(language, destination.name.bn, destination.name.en);
  const id = encodeURIComponent(destination.id);
  return (
    <section aria-labelledby="trip-links-heading" className="tonal-card p-6 flex flex-col gap-3 print:hidden">
      <h2 id="trip-links-heading" className="text-base font-bold font-title text-on-surface dark:text-on-dark">
        {t(`${name}: ভ্রমণের আগে`, `${name}: before you go`)}
      </h2>
      <p className="text-sm text-on-surface-variant dark:text-on-dark-muted">
        {t('গাইড, সতর্কতা, জরুরি নম্বর ও ভ্রমণকারীদের রিভিউ দেখুন।', 'Check the guide, advisories, emergency numbers and travellers’ reviews.')}
      </p>
      <div className="flex flex-wrap gap-2">
        <Link to={`/destinations/${id}`} className={buttonVariants({ variant: 'outline', size: 'sm' })}>
          <MapPinned aria-hidden="true" />
          {t('গাইড ও রিভিউ দেখুন', 'Open the guide and reviews')}
        </Link>
        <Link to={`/reviews/write?destination=${id}`} className={buttonVariants({ variant: 'outline', size: 'sm' })}>
          <PenLine aria-hidden="true" />
          {t('ঘুরে এসে রিভিউ লিখুন', 'Write a review after your trip')}
        </Link>
      </div>
      {offlinePack && <PackDownloadButton destinationId={destination.id} />}
    </section>
  );
};
