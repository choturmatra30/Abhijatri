import React, { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, ArrowUpDown, MapPin, Search } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useDestinationCatalog } from '../hooks/useDestinationCatalog';
import { EmptyState, ErrorState, LoadingState, OfflineEmptyState, OfflineSavedNotice } from '../components/common/StatusViews';
import { CommunityRatingLine, GuestFeedbackLine, PhotoCredits } from '../components/destination/CardBits';
import { destinationImage } from '../data/destinationImages';
import { buttonVariants } from '@/components/ui/button';
import type { DestinationSummary } from '../types';
import { sortDestinations, type DestinationSort } from '../utils/destinationSort';
import { formatNumber, pick } from '../utils/format';

export const DestinationsPage: React.FC = () => {
  const { t } = useLanguage();
  // The front page's search arrives as `?q=` (UI refresh, 22 Nov 2026).
  const [searchParams] = useSearchParams();
  const [query, setQuery] = useState(() => searchParams.get('q') ?? '');
  const [sort, setSort] = useState<DestinationSort>('name');
  const { data: catalog, error, loading, reload } = useDestinationCatalog();
  const data = catalog?.items ?? null;
  const savedOnly = catalog?.saved ?? false;

  const visible = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase();
    const found =
      !data || !needle
        ? (data ?? [])
        : data.filter((d) => [d.name_bn, d.name_en, d.region_bn, d.region_en].some((v) => v?.toLocaleLowerCase().includes(needle)));
    return sortDestinations(found, sort);
  }, [data, query, sort]);

  return (
    <div className="flex flex-col gap-6 pb-12">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold font-title text-on-surface dark:text-on-dark tracking-tight">
            {t('গন্তব্য ও ভ্রমণ গাইড', 'Destinations & Guides')}
          </h1>
          <p className="text-sm text-on-surface-variant dark:text-on-dark-muted font-body mt-1">
            {t(
              'সূত্র ও তারিখসহ দ্বিভাষিক তথ্য, নিরাপত্তা সতর্কতা ও জরুরি যোগাযোগ।',
              'Bilingual, source-dated guidance with safety advisories and emergency contacts.',
            )}
          </p>
        </div>

        <div className="flex flex-col sm:flex-row gap-3 w-full md:w-auto">
          <label className="relative w-full sm:w-72">
            <span className="sr-only">{t('গন্তব্য খুঁজুন', 'Filter destinations')}</span>
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 text-on-surface-variant" size={16} aria-hidden="true" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('নাম বা এলাকা দিয়ে খুঁজুন', 'Filter by name or region')}
              className="w-full pl-10 pr-4 min-h-[44px] rounded-full bg-surface-sage/50 dark:bg-dark-surface-1 border border-surface-muted/40 dark:border-dark-surface-2 text-sm text-on-surface dark:text-on-dark"
            />
          </label>
          <label className="relative w-full sm:w-52">
            <span className="sr-only">{t('সাজানোর ক্রম', 'Sort order')}</span>
            <ArrowUpDown className="absolute left-3.5 top-1/2 -translate-y-1/2 text-on-surface-variant pointer-events-none" size={16} aria-hidden="true" />
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as DestinationSort)}
              className="w-full pl-10 pr-4 min-h-[44px] rounded-full bg-surface-sage/50 dark:bg-dark-surface-1 border border-surface-muted/40 dark:border-dark-surface-2 text-sm text-on-surface dark:text-on-dark"
            >
              <option value="name">{t('নাম অনুযায়ী', 'By name')}</option>
              <option value="best">{t('সেরা রেটিং আগে', 'Best rated first')}</option>
            </select>
          </label>
        </div>
      </div>

      {sort === 'best' && !loading && !error && visible.length > 1 && (
        <p className="text-xs text-on-surface-variant dark:text-on-dark-muted -mt-2">
          {t(
            'কমিউনিটি রেটিং থাকা গন্তব্য আগে; বাকিগুলো অতিথি মতামত অনুযায়ী। দুটি রেটিং কখনো মেশানো হয় না।',
            'Destinations with a Community Rating come first; the rest follow by Guest Feedback. The two ratings are never combined.',
          )}
        </p>
      )}

      {loading && <LoadingState label={t('গন্তব্যের তালিকা লোড হচ্ছে…', 'Loading destinations…')} />}
      {!loading && error !== null && <ErrorState error={error} onRetry={reload} />}
      {!loading && !error && savedOnly && data && data.length === 0 && <OfflineEmptyState />}
      {!loading && !error && savedOnly && data && data.length > 0 && <OfflineSavedNotice count={data.length} />}
      {!loading && !error && !savedOnly && data && data.length === 0 && (
        <EmptyState
          title={t('এখনো কোনো প্রকাশিত গন্তব্য নেই', 'No published destinations yet')}
          hint={t('কনটেন্ট প্রকাশিত হলে এখানে দেখা যাবে।', 'Destinations appear here once their content is published.')}
        />
      )}
      {!loading && !error && data && data.length > 0 && visible.length === 0 && (
        <EmptyState
          variant="no-results"
          title={t(`"${query.trim()}"-এর সাথে কোনো গন্তব্য মেলেনি`, `No destination matches "${query.trim()}"`)}
          hint={t('বানান দেখুন বা অন্য শব্দ দিয়ে খুঁজুন; বাংলা ও ইংরেজি দুই নামেই খোঁজা যায়।', 'Check the spelling or try another word; Bangla and English names both work.')}
          action={
            <button type="button" onClick={() => setQuery('')} className="min-h-[44px] px-4 text-sm font-bold underline underline-offset-2 text-forest-primary dark:text-neon-lime">
              {t('খোঁজা মুছুন', 'Clear search')}
            </button>
          }
        />
      )}

      {!loading && !error && visible.length > 0 && (
        <>
          <ul className="flex flex-col gap-4">
            {visible.map((dest) => (
              <li key={dest.id}>
                <DestinationRow destination={dest} />
              </li>
            ))}
          </ul>
          <PhotoCredits destinations={visible} />
        </>
      )}
    </div>
  );
};

/**
 * A full-width destination card (owner, 30 Nov 2026): the destination's photo on the right fades
 * sideways into the card, with the text on the left: name, region,
 * a short summary, the Community Rating when there is one and the Guest Feedback. The advisories
 * sit in a box at the top right and "View" at the bottom right. On a phone the photo sits on top and fades downwards. No photo credit on the card:
 * the credits are listed once under the cards.
 */
const DestinationRow: React.FC<{ destination: DestinationSummary }> = ({ destination: d }) => {
  const { language, t } = useLanguage();
  const name = pick(language, d.name_bn, d.name_en);
  const region = pick(language, d.region_bn, d.region_en);
  const image = destinationImage(d.name_en);

  return (
    <article className="relative overflow-hidden tonal-card [--card-radius:0.75rem] shadow-[0_6px_20px_rgb(0_0_0/0.08)] dark:shadow-[0_6px_20px_rgb(0_0_0/0.45)]">
      {image && (
        <>
          <img
            src={image.srcSmall}
            srcSet={`${image.srcSmall} 480w, ${image.src} 1024w`}
            sizes="(min-width: 640px) 40rem, 100vw"
            width={image.width}
            height={image.height}
            alt={image.alt[language]}
            loading="lazy"
            decoding="async"
            className="absolute top-0 inset-x-0 h-44 w-full object-cover bg-muted sm:inset-y-0 sm:left-auto sm:h-full sm:w-[62%]"
          />
          {/* The photo fades into the card: downwards on a phone, sideways from the text on wider screens. */}
          <div
            aria-hidden="true"
            className="absolute top-0 inset-x-0 h-44 bg-linear-to-t from-card from-5% via-card/70 via-40% to-transparent sm:inset-y-0 sm:left-auto sm:h-full sm:w-[62%] sm:bg-linear-to-r sm:from-0% sm:via-card/80 sm:via-30% sm:to-70%"
          />
        </>
      )}

      <div className={`relative flex flex-col gap-2 p-5 pb-16 sm:pb-5 sm:pr-0 sm:min-h-44 sm:max-w-[60%] ${image ? 'pt-36 sm:pt-5' : ''}`}>
        <h2 className="text-xl font-bold font-title text-foreground leading-tight">{name}</h2>
        {region && (
          <p className="flex items-start gap-1 text-xs text-muted-foreground">
            <MapPin size={13} className="shrink-0 mt-px text-primary" aria-hidden="true" />
            {region}
          </p>
        )}
        {(d.summary_bn || d.summary_en) && (
          <p className="text-sm text-muted-foreground font-body leading-relaxed line-clamp-2">{pick(language, d.summary_bn, d.summary_en)}</p>
        )}
        <div className="mt-auto pt-1 flex flex-wrap items-center gap-x-4 gap-y-1">
          <CommunityRatingLine community={d.community_rating} />
          <GuestFeedbackLine guest={d.guest_feedback} />
        </div>
      </div>

      {/* Advisories in a box at the top right (owner, 30 Nov 2026); a solid fill keeps it readable on the photo. */}
      {d.active_advisory_count > 0 && (
        <span className="absolute top-4 right-4 inline-flex items-center px-2 py-0.5 rounded-md border border-amber-400 bg-card text-xs font-semibold text-amber-800 dark:border-amber-700 dark:text-amber-300">
          {t(
            `${formatNumber(d.active_advisory_count, 'bn')}টি সতর্কতা`,
            `${d.active_advisory_count} ${d.active_advisory_count === 1 ? 'advisory' : 'advisories'}`,
          )}
        </span>
      )}

      <Link
        to={`/destinations/${d.id}`}
        className={buttonVariants({ size: 'sm', className: 'absolute bottom-4 right-4 min-h-9 px-3 gap-1 text-xs' })}
      >
        {t('দেখুন', 'View')}
        <span className="sr-only"> {name}</span>
        <ArrowRight size={14} aria-hidden="true" />
      </Link>
    </article>
  );
};

