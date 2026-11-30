import React from 'react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../context/LanguageContext';
import { useDestinationCatalog } from '../hooks/useDestinationCatalog';
import { EmptyState, ErrorState, OfflineEmptyState, OfflineSavedNotice, SlowNetworkHint } from '../components/common/StatusViews';
import { RatingSummary } from '../components/destination/RatingSummary';
import { buttonVariants } from '@/components/ui/button';
import { formatNumber, pick } from '../utils/format';

/**
 * The member and guest home. Plain on purpose (owner's UI checks, 30 Nov 2026): the counts are one
 * line of figures, not three icon cards; destinations are a list in one panel; no decorative icons,
 * shadows or hover lifts. While loading, the page's own shape is shown instead of a spinner.
 */
export const OverviewPage: React.FC = () => {
  const { language, t } = useLanguage();
  const { data: catalog, error, loading, reload } = useDestinationCatalog();
  // Offline the list holds only saved destinations, so site-wide counts are not shown.
  const savedOnly = catalog?.saved ?? false;
  const destinations = catalog?.items ?? [];
  const advisoryTotal = destinations.reduce((sum, d) => sum + d.active_advisory_count, 0);
  const guestReviewTotal = destinations.reduce((sum, d) => sum + d.guest_feedback.count, 0);
  const withAdvisories = destinations.filter((d) => d.active_advisory_count > 0);

  const figures = [
    { value: destinations.length, label: t('প্রকাশিত গন্তব্য', 'published destinations') },
    { value: advisoryTotal, label: t('কার্যকর ভ্রমণ সতর্কতা', 'advisories in effect') },
    { value: guestReviewTotal, label: t('প্রকাশিত অতিথি রিভিউ', 'published guest reviews') },
  ];

  return (
    <div className="flex flex-col gap-8 pb-12">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl lg:text-4xl font-bold font-title text-foreground tracking-tight">
            {t('স্বাগতম অভিযাত্রীতে', 'Welcome to Abhijatri')}
          </h1>
          <p className="text-sm sm:text-base text-muted-foreground font-body mt-1 max-w-2xl">
            {t(
              'বাংলাদেশ ভ্রমণের জন্য সূত্র ও তারিখসহ গাইড, নিরাপত্তা সতর্কতা আর মডারেশন করা ভ্রমণকারীর রিভিউ।',
              'Source-dated guides, safety advisories and moderated traveller reviews for travel in Bangladesh.',
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/destinations" className={buttonVariants()}>
            {t('গন্তব্য দেখুন', 'Browse destinations')}
          </Link>
          <Link to="/reviews/write" className={buttonVariants({ variant: 'outline' })}>
            {t('রিভিউ লিখুন', 'Write a review')}
          </Link>
        </div>
      </div>

      {loading && <OverviewSkeleton />}
      {!loading && error !== null && <ErrorState error={error} onRetry={reload} />}

      {!loading && !error && savedOnly && (destinations.length === 0 ? <OfflineEmptyState /> : <OfflineSavedNotice count={destinations.length} />)}
      {!loading && !error && !savedOnly && destinations.length === 0 && (
        <EmptyState
          title={t('এখনো কোনো প্রকাশিত গন্তব্য নেই', 'No published destinations yet')}
          hint={t('গাইড প্রকাশিত হলে এখানে সংখ্যা ও সতর্কতা দেখা যাবে।', 'Counts and advisories appear here once guides are published.')}
        />
      )}
      {!loading && !error && destinations.length > 0 && (
        <>
          {!savedOnly && (
            <dl className="flex flex-wrap gap-x-10 gap-y-3 border-y border-border py-4">
              {figures.map(({ value, label }) => (
                <div key={label} className="flex items-baseline gap-2">
                  <dt className="sr-only">{label}</dt>
                  <dd className="text-2xl font-bold font-title text-foreground">{formatNumber(value, language)}</dd>
                  <dd aria-hidden="true" className="text-sm text-muted-foreground">{label}</dd>
                </div>
              ))}
            </dl>
          )}

          {withAdvisories.length > 0 && (
            <section aria-labelledby="safety-heading" className="flex flex-col gap-3">
              <h2 id="safety-heading" className="text-base font-bold font-title text-amber-800 dark:text-amber-300">
                {t('যাওয়ার আগে সতর্কতা দেখুন', 'Check advisories before you go')}
              </h2>
              <ul className="flex flex-wrap gap-2">
                {withAdvisories.map((d) => (
                  <li key={d.id}>
                    <Link
                      to={`/destinations/${d.id}`}
                      className="inline-flex items-center gap-2 min-h-11 px-3.5 rounded-md border border-border bg-card text-sm font-semibold text-foreground hover:border-surface-muted transition-colors"
                    >
                      {pick(language, d.name_bn, d.name_en)}
                      <span className="text-amber-800 dark:text-amber-300">
                        {formatNumber(d.active_advisory_count, language)}
                        <span className="sr-only">{t('টি সতর্কতা', ' advisories')}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section aria-labelledby="destinations-heading" className="flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 id="destinations-heading" className="text-xl sm:text-2xl font-bold font-title text-foreground">
                {t('গন্তব্যসমূহ', 'Destinations')}
              </h2>
              <Link to="/destinations" className="inline-flex items-center min-h-11 text-sm font-semibold text-primary hover:underline underline-offset-4">
                {t('সব দেখুন', 'View all')}
              </Link>
            </div>
            <ul className="tonal-card divide-y divide-border overflow-hidden">
              {destinations.slice(0, 6).map((dest) => (
                <li key={dest.id}>
                  <Link
                    to={`/destinations/${dest.id}`}
                    className="group grid gap-x-6 gap-y-1.5 px-5 py-4 md:grid-cols-[minmax(10rem,14rem)_1fr_auto] md:items-center hover:bg-muted/60 transition-colors"
                  >
                    <span className="flex flex-col">
                      <span className="text-base font-bold font-title text-foreground group-hover:text-primary">
                        {pick(language, dest.name_bn, dest.name_en)}
                      </span>
                      <span className="text-xs text-muted-foreground">{pick(language, dest.region_bn, dest.region_en)}</span>
                    </span>
                    <span className="text-sm text-muted-foreground font-body line-clamp-2">{pick(language, dest.summary_bn, dest.summary_en)}</span>
                    <span className="md:justify-self-end">
                      <RatingSummary community={dest.community_rating} guest={dest.guest_feedback} compact />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
};

/** The figures line and five destination rows as grey blocks, so the page does not jump when data arrives. */
const OverviewSkeleton: React.FC = () => {
  const { t } = useLanguage();
  const block = 'rounded bg-muted';
  return (
    <div role="status" aria-busy="true" className="flex flex-col gap-8">
      <span className="sr-only">{t('লোড হচ্ছে…', 'Loading…')}</span>
      <div aria-hidden="true" className="flex flex-wrap gap-x-10 gap-y-3 border-y border-border py-4">
        {[0, 1, 2].map((i) => (
          <span key={i} className="flex items-baseline gap-2">
            <span className={`${block} h-7 w-8`} />
            <span className={`${block} h-4 w-36`} />
          </span>
        ))}
      </div>
      <div aria-hidden="true" className="flex flex-col gap-3">
        <span className={`${block} h-7 w-40`} />
        <div className="tonal-card divide-y divide-border">
          {[0, 1, 2, 3, 4].map((i) => (
            <div key={i} className="grid gap-x-6 gap-y-2 px-5 py-4 md:grid-cols-[minmax(10rem,14rem)_1fr_auto] md:items-center">
              <span className="flex flex-col gap-1.5">
                <span className={`${block} h-5 w-32`} />
                <span className={`${block} h-3 w-20`} />
              </span>
              <span className={`${block} h-4 w-full max-w-md`} />
              <span className={`${block} h-5 w-44`} />
            </div>
          ))}
        </div>
      </div>
      <SlowNetworkHint active />
    </div>
  );
};
