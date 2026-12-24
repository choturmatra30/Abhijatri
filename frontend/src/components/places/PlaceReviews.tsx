import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Images, Loader2, MessageSquarePlus, PlayCircle } from 'lucide-react';
import { getPlaceMedia, getPlaceReviewSummary } from '../../api/places';
import { getReviewFeed } from '../../api/reviews';
import { useLanguage } from '../../context/LanguageContext';
import { useImagePolicy } from '../../hooks/useNetworkState';
import type { PlaceReviewSummary } from '../../types/places';
import { formatNumber } from '../../utils/format';
import { describeError, ErrorState, LoadingState } from '../common/StatusViews';
import { MediaViewer } from '../reviews/MediaViewer';
import { ReviewCard } from '../reviews/ReviewCard';

const PAGE_SIZE = 10;
const MEDIA_PAGE = 12;

/** Cursor paging for one place: the first page on mount, more on request, nothing twice. */
function usePages<T extends { id: string }>(load: (after: string | null, signal: AbortSignal) => Promise<{ items: T[]; next_cursor: string | null }>) {
  const [items, setItems] = useState<T[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const running = useRef<AbortController | null>(null);
  const fetchPage = useCallback(
    async (after: string | null) => {
      running.current?.abort();
      const controller = new AbortController();
      running.current = controller;
      setLoading(true);
      setError(null);
      try {
        const page = await load(after, controller.signal);
        if (controller.signal.aborted) return;
        setItems((current) => (after ? [...current, ...page.items.filter((item) => !current.some((known) => known.id === item.id))] : page.items));
        setCursor(page.next_cursor);
      } catch (failure: unknown) {
        if (!controller.signal.aborted) setError(failure);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    },
    [load],
  );
  useEffect(() => {
    setItems([]);
    setCursor(null);
    void fetchPage(null);
    return () => running.current?.abort();
  }, [fetchPage]);
  return { items, cursor, loading, error, retry: () => void fetchPage(null), more: () => void fetchPage(cursor) };
}

/** "Photos and videos" and "Visitor reviews" of one place (#268). It needs a connection; the pack has no place reviews. */
export const PlaceReviews: React.FC<{ destinationId: string; placeId: string; className?: string }> = ({ destinationId, placeId, className = '' }) => {
  const { t } = useLanguage();
  const [summary, setSummary] = useState<PlaceReviewSummary | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setSummary(null);
    // Only extra numbers: without them the reviews still show.
    getPlaceReviewSummary(destinationId, placeId, controller.signal).then(setSummary, () => undefined);
    return () => controller.abort();
  }, [destinationId, placeId]);
  const loadReviews = useCallback(
    (after: string | null, signal: AbortSignal) => getReviewFeed(destinationId, { after, limit: PAGE_SIZE, placeId, signal }),
    [destinationId, placeId],
  );
  const reviews = usePages(loadReviews);

  return (
    <>
      {summary !== null && summary.media_count > 0 && <PlaceMedia destinationId={destinationId} placeId={placeId} className={className} />}
      <section aria-labelledby="place-reviews-heading" className={`${className} flex flex-col gap-4 p-5 sm:p-6`}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 flex-col gap-2">
            <h2 id="place-reviews-heading" className="text-base font-bold font-title text-foreground">{t('দর্শনার্থীদের রিভিউ', 'Visitor reviews')}</h2>
            {summary !== null && summary.review_count > 0 && <PlaceRatings summary={summary} />}
          </div>
          <Link
            to={`/reviews/write?destination=${destinationId}&place=${placeId}`}
            className="inline-flex min-h-11 items-center gap-2 rounded-full bg-surface-sage px-4 text-xs font-bold text-forest-primary dark:bg-dark-surface-2 dark:text-neon-lime"
          >
            <MessageSquarePlus size={16} aria-hidden="true" />
            {t('রিভিউ লিখুন', 'Write a review')}
          </Link>
        </div>
        {reviews.loading && reviews.items.length === 0 && <LoadingState label={t('রিভিউ লোড হচ্ছে…', 'Loading reviews…')} />}
        {!reviews.loading && reviews.error !== null && reviews.items.length === 0 && <ErrorState error={reviews.error} onRetry={reviews.retry} />}
        {!reviews.loading && reviews.error === null && reviews.items.length === 0 && (
          <p className="text-sm text-muted-foreground">{t('এই জায়গা নিয়ে এখনও কোনো প্রকাশিত রিভিউ নেই।', 'No published reviews of this place yet.')}</p>
        )}
        {reviews.items.length > 0 && (
          <ul className="flex flex-col gap-3">
            {reviews.items.map((review) => (
              <ReviewCard key={review.id} review={review} destinationId={destinationId} />
            ))}
          </ul>
        )}
        <More pages={reviews} label={t('আরও রিভিউ দেখুন', 'Show more reviews')} />
      </section>
    </>
  );
};

/** The two ratings side by side, never added together; no score below the minimum (Review.md 6). */
export const PlaceRatings: React.FC<{ summary: PlaceReviewSummary }> = ({ summary }) => {
  const { language, t } = useLanguage();
  const one = (value: number) => formatNumber(value, language, 1);
  const { community_rating: community, guest_feedback: guest, min_reviews_for_score: minimum } = summary;
  return (
    <dl className="flex flex-wrap gap-x-6 gap-y-2 text-xs text-foreground">
      <div>
        <dt className="font-semibold">{t('কমিউনিটি রেটিং (যাচাইকৃত সদস্য)', 'Community Rating (Verified Members)')}</dt>
        <dd className="text-muted-foreground">
          {community.score !== null
            ? t(`${one(community.score)} / ৫ · ${formatNumber(community.count, 'bn')}টি রিভিউ`, `${one(community.score)} / 5 · ${community.count} reviews`)
            : t(
                `${formatNumber(community.count, 'bn')}টি রিভিউ · ${formatNumber(minimum, 'bn')}টি হলে স্কোর দেখানো হবে`,
                `${community.count} review${community.count === 1 ? '' : 's'} · a score shows from ${minimum}`,
              )}
        </dd>
      </div>
      <div>
        <dt className="font-semibold">{t('অতিথি মতামত', 'Guest Feedback')}</dt>
        <dd className="text-muted-foreground">
          {guest.average !== null
            ? t(`গড় ${one(guest.average)} / ৫ · ${formatNumber(guest.count, 'bn')}টি রিভিউ`, `average ${one(guest.average)} / 5 · ${guest.count} review${guest.count === 1 ? '' : 's'}`)
            : t('এখনও নেই', 'None yet')}
        </dd>
      </div>
    </dl>
  );
};

const PlaceMedia: React.FC<{ destinationId: string; placeId: string; className: string }> = ({ destinationId, placeId, className }) => {
  const { t } = useLanguage();
  const policy = useImagePolicy();
  const [requested, setRequested] = useState(false);
  const [viewing, setViewing] = useState<number | null>(null);
  const load = useCallback(
    (after: string | null, signal: AbortSignal) => getPlaceMedia(destinationId, placeId, { after, limit: MEDIA_PAGE, signal }),
    [destinationId, placeId],
  );
  const media = usePages(load);
  if (policy === 'none') return null;
  return (
    <section aria-labelledby="place-media-heading" className={`${className} flex flex-col gap-3 p-5 sm:p-6`}>
      <h2 id="place-media-heading" className="text-base font-bold font-title text-foreground">{t('ছবি ও ভিডিও', 'Photos and videos')}</h2>
      {policy === 'small' && !requested ? (
        // Data Saver or a slow connection: nothing heavy loads before the reader asks (PF 19.3).
        <button type="button" onClick={() => setRequested(true)} className="inline-flex min-h-11 items-center gap-1.5 self-start rounded-full border border-border px-3 text-xs font-semibold hover:bg-muted">
          <Images size={14} aria-hidden="true" />
          {t('ছবি ও ভিডিও দেখুন (ডেটা লাগবে)', 'Show photos and videos (uses data)')}
        </button>
      ) : (
        <>
          {media.loading && media.items.length === 0 && <LoadingState label={t('ছবি লোড হচ্ছে…', 'Loading photos…')} />}
          {!media.loading && media.error !== null && media.items.length === 0 && <ErrorState error={media.error} onRetry={media.retry} />}
          <ul className="flex snap-x gap-2 overflow-x-auto pb-2">
            {media.items.map((item, index) => (
              <li key={item.id} className="shrink-0 snap-start">
                <button
                  type="button"
                  onClick={() => setViewing(index)}
                  aria-label={item.kind === 'image' ? t(`ছবি খুলুন: ${item.alt_text}`, `Open photo: ${item.alt_text}`) : t(`ভিডিও খুলুন: ${item.alt_text}`, `Open video: ${item.alt_text}`)}
                  className="block h-32 w-40 overflow-hidden rounded-lg bg-muted focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {item.kind === 'image' ? (
                    <img src={item.url} alt={item.alt_text} loading="lazy" decoding="async" width={160} height={128} className="h-full w-full object-cover" />
                  ) : (
                    <span className="flex h-full w-full items-center justify-center bg-black text-white">
                      <PlayCircle size={32} aria-hidden="true" />
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
          <More pages={media} label={t('আরও ছবি ও ভিডিও', 'More photos and videos')} />
          <MediaViewer items={media.items} index={viewing} onIndex={setViewing} />
        </>
      )}
    </section>
  );
};

const More: React.FC<{ pages: { items: unknown[]; cursor: string | null; loading: boolean; error: unknown; more: () => void }; label: string }> = ({ pages, label }) => {
  const { t } = useLanguage();
  if (pages.items.length === 0 || (!pages.cursor && pages.error === null)) return null;
  return (
    <>
      {pages.error !== null && <p role="alert" className="text-xs text-error-alert dark:text-red-400">{describeError(pages.error, t)}</p>}
      {pages.cursor && (
        <button type="button" onClick={pages.more} disabled={pages.loading} className="inline-flex min-h-11 items-center gap-2 self-center rounded-full border border-border px-5 text-xs font-bold text-primary disabled:opacity-60">
          {pages.loading && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}
          {label}
        </button>
      )}
    </>
  );
};
