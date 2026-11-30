import React from 'react';
import { Link } from 'react-router-dom';
import { Star } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useDestinationCatalog } from '../hooks/useDestinationCatalog';
import { EmptyState, ErrorState, OfflineEmptyState, OfflineSavedNotice, SlowNetworkHint } from '../components/common/StatusViews';
import { communityScore } from '../components/destination/RatingSummary';
import { ImageCredit } from '../components/common/ImageCredit';
import { destinationImage } from '../data/destinationImages';
import { buttonVariants } from '@/components/ui/button';
import { formatNumber, pick } from '../utils/format';
import type { DestinationSummary } from '../types';

/**
 * The member and guest home (owner, 30 Nov 2026): one line of figures; then destination cards with the
 * front page's licensed photos, and beside them a panel of the destinations with advisories in effect
 * (above the cards on a phone). No decorative icons, shadows or hover lifts; a skeleton while loading.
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

          <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_17rem] lg:items-start">
            {/* First in reading order (and above the cards on a phone): check before you go. */}
            <aside aria-labelledby="safety-heading" className="tonal-card [--card-radius:0.75rem] shadow-[0_6px_20px_rgb(0_0_0/0.08)] dark:shadow-[0_6px_20px_rgb(0_0_0/0.45)] p-4 flex flex-col gap-3 lg:order-2 lg:sticky lg:top-20">
              <h2 id="safety-heading" className="text-base font-bold font-title text-amber-800 dark:text-amber-300">
                {t('যাওয়ার আগে সতর্কতা দেখুন', 'Check advisories before you go')}
              </h2>
              {withAdvisories.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t('এখন কোনো সতর্কতা কার্যকর নেই।', 'No advisories in effect right now.')}</p>
              ) : (
                <ul className="flex flex-col divide-y divide-border">
                  {withAdvisories.map((d) => (
                    <li key={d.id}>
                      <Link
                        to={`/destinations/${d.id}`}
                        className="flex items-center justify-between gap-3 min-h-11 py-1.5 text-sm group"
                      >
                        <span className="font-semibold text-foreground group-hover:text-primary group-hover:underline underline-offset-4">
                          {pick(language, d.name_bn, d.name_en)}
                        </span>
                        <span className="shrink-0 text-xs font-semibold text-amber-800 dark:text-amber-300">
                          {t(
                            `${formatNumber(d.active_advisory_count, 'bn')}টি সতর্কতা`,
                            `${d.active_advisory_count} ${d.active_advisory_count === 1 ? 'advisory' : 'advisories'}`,
                          )}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </aside>

            <section aria-labelledby="destinations-heading" className="flex flex-col gap-4 lg:order-1 min-w-0">
              <div className="flex items-center justify-between gap-3">
                <h2 id="destinations-heading" className="text-xl sm:text-2xl font-bold font-title text-foreground">
                  {t('গন্তব্যসমূহ', 'Destinations')}
                </h2>
                <Link to="/destinations" className="inline-flex items-center min-h-11 text-sm font-semibold text-primary hover:underline underline-offset-4">
                  {t('সব দেখুন', 'View all')}
                </Link>
              </div>
              <ul className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(14rem,1fr))]">
                {destinations.slice(0, 6).map((dest) => (
                  <li key={dest.id} className="flex">
                    <DestinationCard destination={dest} />
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </>
      )}
    </div>
  );
};

/**
 * A compact destination card after the owner's reference image (30 Nov 2026): licensed photo with the
 * credit CC BY-SA requires, the Community Rating on the photo when it has one (never merged with Guest
 * Feedback), name and region, then Guest Feedback with its count beside a "Read about" button. Soft
 * shadow and rounder corners here by the owner's choice; the full ratings are on the destination page.
 */
const DestinationCard: React.FC<{ destination: DestinationSummary }> = ({ destination: d }) => {
  const { language, t } = useLanguage();
  const name = pick(language, d.name_bn, d.name_en);
  const image = destinationImage(d.name_en);
  const score = communityScore(d.community_rating);
  const guest = d.guest_feedback;

  return (
    <article className="tonal-card [--card-radius:0.75rem] shadow-[0_6px_20px_rgb(0_0_0/0.08)] dark:shadow-[0_6px_20px_rgb(0_0_0/0.45)] overflow-hidden flex flex-col w-full">
      {image && (
        <div className="relative">
          <img
            src={image.srcSmall}
            srcSet={`${image.srcSmall} 480w, ${image.src} 1024w`}
            sizes="(min-width: 1024px) 20rem, 100vw"
            width={image.width}
            height={image.height}
            alt={image.alt[language]}
            loading="lazy"
            decoding="async"
            className="w-full aspect-[2/1] object-cover bg-muted"
          />
          {score !== null && (
            <span className="absolute top-2 right-2 inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-card text-foreground text-xs font-bold">
              <Star size={12} className="fill-foreground" aria-hidden="true" />
              <span className="sr-only">{t('কমিউনিটি রেটিং', 'Community Rating')} </span>
              {formatNumber(score, language, 1)}
            </span>
          )}
        </div>
      )}
      <div className="flex flex-1 flex-col gap-3 p-3">
        <div>
          <h3 className="text-base font-bold font-title text-foreground leading-tight">{name}</h3>
          <p className="text-xs text-muted-foreground">{pick(language, d.region_bn, d.region_en)}</p>
        </div>
        <div className="mt-auto flex flex-wrap items-center justify-between gap-2">
          {/* Short on screen ("Guest ★ 4.1 (12)"); screen readers hear "Guest Feedback 4.1, 12 reviews". */}
          <span className="text-xs text-muted-foreground">
            {guest.average !== null && guest.count > 0 ? (
              <>
                <span aria-hidden="true">
                  {t('অতিথি', 'Guest')}{' '}
                  <Star size={12} className="inline -mt-0.5 fill-foreground text-foreground" />{' '}
                  <span className="font-semibold text-foreground">{formatNumber(guest.average, language, 1)}</span>{' '}
                  ({formatNumber(guest.count, language)})
                </span>
                <span className="sr-only">
                  {t(
                    `অতিথি মতামত ${formatNumber(guest.average, language, 1)}, ${formatNumber(guest.count, language)}টি রিভিউ`,
                    `Guest Feedback ${formatNumber(guest.average, language, 1)}, ${guest.count} review${guest.count === 1 ? '' : 's'}`,
                  )}
                </span>
              </>
            ) : (
              t('অতিথি রিভিউ নেই', 'No guest reviews')
            )}
          </span>
          <Link to={`/destinations/${d.id}`} className={buttonVariants({ size: 'sm', className: 'min-h-9 px-3' })}>
            {t('বিস্তারিত পড়ুন', 'Read about')}
            <span className="sr-only"> {name}</span>
          </Link>
        </div>
      </div>
      {image && (
        <p className="px-3 pb-2.5 -mt-1 min-h-[calc(2.75em+0.625rem)] text-[10px] leading-snug text-muted-foreground [&_a:hover]:text-foreground">
          <ImageCredit credit={image.credit} />
        </p>
      )}
    </article>
  );
};

/** The figures line, the advisories panel and destination cards as grey blocks, so the page does not jump when data arrives. */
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
      <div aria-hidden="true" className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_17rem] lg:items-start">
        <div className="tonal-card [--card-radius:0.75rem] p-4 flex flex-col gap-3 lg:order-2">
          <span className={`${block} h-5 w-48`} />
          {[0, 1, 2].map((i) => (
            <span key={i} className={`${block} h-4 w-full`} />
          ))}
        </div>
        <div className="flex flex-col gap-4 lg:order-1">
          <span className={`${block} h-7 w-40`} />
          <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(14rem,1fr))]">
            {[0, 1, 2].map((i) => (
              <div key={i} className="tonal-card [--card-radius:0.75rem] overflow-hidden">
                <span className="block w-full aspect-[2/1] bg-muted" />
                <div className="p-3 flex flex-col gap-2">
                  <span className={`${block} h-5 w-32`} />
                  <span className={`${block} h-3 w-20`} />
                  <span className="flex items-center justify-between mt-1">
                    <span className={`${block} h-3 w-24`} />
                    <span className={`${block} h-9 w-24`} />
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
      <SlowNetworkHint active />
    </div>
  );
};
