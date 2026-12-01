import React from 'react';
import { MessageSquare, ShieldCheck, Star } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { ImageCredit } from '../common/ImageCredit';
import { destinationImage } from '../../data/destinationImages';
import { placeImage } from '../../data/placeImages';
import { formatNumber, pick } from '../../utils/format';
import type { DestinationSummary, GuideItem, RatingSummary } from '../../types';
import { communityScore } from './RatingSummary';

/**
 * Guest Feedback on a destination card: short on screen ("Guest ★ 4.1 (12)"), in full for screen
 * readers ("Guest Feedback 4.1, 12 reviews"). Shared by the Overview and Destinations cards.
 */
export const GuestFeedbackLine: React.FC<{ guest: RatingSummary }> = ({ guest }) => {
  const { language, t } = useLanguage();
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
      <MessageSquare size={13} className="shrink-0 text-primary" aria-hidden="true" />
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
  );
};

/**
 * The Community Rating on a destination card, only when the destination has one (from five Verified
 * Member reviews, Review.md 6.4); never merged with Guest Feedback (Review.md 6.1).
 */
export const CommunityRatingLine: React.FC<{ community: RatingSummary }> = ({ community }) => {
  const { language, t } = useLanguage();
  const score = communityScore(community);
  if (score === null) return null;
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
      <ShieldCheck size={13} className="shrink-0 text-primary" aria-hidden="true" />
      <span aria-hidden="true">
        {t('কমিউনিটি', 'Community')}{' '}
        <Star size={12} className="inline -mt-0.5 fill-foreground text-foreground" />{' '}
        <span className="font-semibold text-foreground">{formatNumber(score, language, 1)}</span> ({formatNumber(community.count, language)})
      </span>
      <span className="sr-only">
        {t(
          `কমিউনিটি রেটিং ${formatNumber(score, language, 1)}, ${formatNumber(community.count, language)}টি যাচাইকৃত রিভিউ`,
          `Community Rating ${formatNumber(score, language, 1)}, ${community.count} verified review${community.count === 1 ? '' : 's'}`,
        )}
      </span>
    </span>
  );
};

/**
 * The CC BY-SA photos need their credits (author, licence, source, change); one list under the cards
 * keeps the cards clean (owner, 30 Nov 2026). On a destination page the "Places to see" photos are
 * credited in the same list (Docs/Image-Credits.md).
 */
export const PhotoCredits: React.FC<{
  destinations: Pick<DestinationSummary, 'name_bn' | 'name_en'>[];
  places?: Pick<GuideItem, 'title_bn' | 'title_en'>[];
}> = ({ destinations, places = [] }) => {
  const { language, t } = useLanguage();
  const shown = [
    ...destinations.map((d) => ({ name: pick(language, d.name_bn, d.name_en), image: destinationImage(d.name_en) })),
    ...places.map((p) => ({ name: pick(language, p.title_bn, p.title_en), image: placeImage(p.title_en) })),
  ].filter((entry): entry is { name: string; image: NonNullable<typeof entry.image> } => entry.image !== undefined);
  if (shown.length === 0) return null;
  return (
    <details className="text-xs text-muted-foreground [&_a:hover]:text-foreground">
      <summary className="w-fit cursor-pointer hover:text-foreground">{t('ছবির কৃতিত্ব', 'Photo credits')}</summary>
      <ul className="mt-2 flex flex-col gap-1">
        {shown.map(({ name, image }) => (
          <li key={name}>
            <span className="font-semibold text-foreground">{name}</span>: <ImageCredit credit={image.credit} />
          </li>
        ))}
      </ul>
    </details>
  );
};
