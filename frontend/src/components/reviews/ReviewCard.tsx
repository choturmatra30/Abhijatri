import React from 'react';
import { Link } from 'react-router-dom';
import { ImageOff, MapPin, Star } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { detectReviewLanguage } from '../../api/reviews';
import type { PackMedia, PublicReview } from '../../types';
import { formatNumber, formatTimestamp, pick } from '../../utils/format';
import { CategoryChips } from '../destination/CategoryAverages';
import { ReportReview } from './ReportReview';
import { ReviewMediaGallery } from './ReviewMediaGallery';

/**
 * The feed (API.md 5.8) does not return the review's declared language, so tag it by the script it
 * is written in. Mixed text inherits the page language. Replace with the API field once it exists.
 */
function reviewLang(review: PublicReview): 'bn' | 'en' | undefined {
  const detected = detectReviewLanguage(`${review.title} ${review.body}`);
  return detected === 'BN' ? 'bn' : detected === 'EN' ? 'en' : undefined;
}

/** One published review, on the destination and on the place it is about. */
export const ReviewCard: React.FC<{
  review: PublicReview;
  destinationId: string;
  /** Names the place the review is about; left out on that place's own page. */
  showPlace?: boolean;
  /** Set for a review read from the offline pack: its media opens, and reporting works, only online. */
  offlineMedia?: PackMedia[];
}> = ({ review, destinationId, showPlace = false, offlineMedia }) => {
  const { language, t } = useLanguage();
  return (
    <li className="tonal-card p-5 flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-on-surface-variant dark:text-on-dark-muted">
        <span role="img" className="inline-flex items-center gap-0.5" aria-label={t(
            `৫-এর মধ্যে ${formatNumber(review.overall_rating, language)} তারকা`,
            `${review.overall_rating} out of 5 stars`,
          )}>
          {[1, 2, 3, 4, 5].map((n) => (
            <Star
              key={n}
              size={14}
              aria-hidden="true"
              className={n <= review.overall_rating ? 'fill-foreground text-foreground' : 'text-surface-muted dark:text-on-dark-muted'}
            />
          ))}
        </span>
        {/* A guest's name is never shown: "Anonymous guest · TAG" (owner, 22 Oct 2026). */}
        <span className="font-semibold text-on-surface dark:text-on-dark">
          {review.author_type === 'GUEST' ? t('বেনামী অতিথি', 'Anonymous guest') : review.author_display_name || t('সদস্য', 'Member')}
          {review.author_type === 'GUEST' && review.guest_tag && (
            <>
              {' · '}
              <code className="font-mono font-normal tracking-wide">{review.guest_tag}</code>
            </>
          )}
        </span>
        {/* What kind of review this is and where its stars count (H02). The feed does not say whether a
            member is a Verified Member, so a member review makes no claim about the Community Rating. */}
        <span className="px-1.5 py-0.5 rounded bg-muted text-[11px] font-semibold text-muted-foreground">
          {review.author_type === 'GUEST'
            ? t('অতিথির রিভিউ · কমিউনিটি রেটিংয়ে নয়', 'Guest review · not in the Community Rating')
            : t('সদস্যের রিভিউ', 'Member review')}
        </span>
        <span className="ml-auto">
          {t('প্রকাশ', 'Published')} {formatTimestamp(review.published_at, language)}
        </span>
      </div>
      {showPlace && review.place && (
        <Link to={`/destinations/${destinationId}/places/${review.place.slug}`} className="inline-flex min-h-9 items-center gap-1 self-start text-xs font-semibold text-primary hover:underline underline-offset-4">
          <MapPin size={13} aria-hidden="true" />
          {pick(language, review.place.name_bn, review.place.name_en)}
        </Link>
      )}
      {/* Plain text only: React escapes it, and user HTML is never rendered (Review.md 10). */}
      {/* Each review keeps its own language, not the page's (UI-Architecture L6, U3). */}
      <h3 lang={reviewLang(review)} className="text-base font-bold font-title text-on-surface dark:text-on-dark">{review.title}</h3>
      <p lang={reviewLang(review)} className="text-sm font-body leading-relaxed text-on-surface dark:text-on-dark whitespace-pre-line">{review.body}</p>
      <ReviewMediaGallery reviewId={review.id} media={review.media} />
      {offlineMedia && offlineMedia.length > 0 && (
        <p className="inline-flex items-center gap-1.5 text-xs text-on-surface-variant dark:text-on-dark-muted">
          <ImageOff size={13} aria-hidden="true" />
          {t(
            `${formatNumber(offlineMedia.length, language)}টি ছবি বা ভিডিও সংযোগ ফিরলে খোলা যাবে`,
            `${offlineMedia.length} photo or video item(s) open when you are online`,
          )}
        </p>
      )}
      <CategoryChips ratings={review.category_ratings} />
      {/* Reporting needs the server; it returns with the connection. */}
      {!offlineMedia && <ReportReview reviewId={review.id} />}
    </li>
  );
};
