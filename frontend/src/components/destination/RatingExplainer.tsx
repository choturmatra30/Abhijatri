import React from 'react';
import { Info } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import type { RatingSummary as Rating } from '../../types';
import { formatNumber } from '../../utils/format';
import { COMMUNITY_RATING_THRESHOLD, PRIOR_MEAN, PRIOR_WEIGHT, communityScore } from './RatingSummary';

/**
 * "How these ratings work" (H02): what each rating counts, what it leaves out, and this destination's own
 * numbers, so a reader can check the score. Rules from Review.md 6.1 to 6.4 and backend/app/eligibility.py.
 */
export const RatingExplainer: React.FC<{ community: Rating; guest: Rating }> = ({ community, guest }) => {
  const { language, t } = useLanguage();
  const n = (value: number, digits = 0) => formatNumber(value, language, digits);
  const score = communityScore(community);
  const item = 'flex flex-col gap-1';
  const head = 'font-semibold text-foreground';

  return (
    <details className="group rounded-md border border-border px-4 py-3 text-sm text-muted-foreground">
      <summary className="flex items-center gap-2 min-h-[44px] -my-2 cursor-pointer font-semibold text-foreground">
        <Info size={16} className="text-primary shrink-0" aria-hidden="true" />
        {t('এই রেটিংগুলো কীভাবে হিসাব হয়', 'How these ratings work')}
      </summary>
      <div className="flex flex-col gap-4 pt-3">
        <div className={item}>
          <p className={head}>{t('কমিউনিটি রেটিং', 'Community Rating')}</p>
          <p>
            {t(
              'শুধু যাচাইকৃত সদস্যদের (Verified Member) প্রকাশিত রিভিউ গোনা হয়। গোনা হয় না: অতিথির রিভিউ, যাচাই ছাড়া সদস্যের রিভিউ, একই মাসের দ্বিতীয় রিভিউ, স্বার্থের সংঘাত থাকা রিভিউ, গুরুতর রিপোর্ট খোলা থাকা রিভিউ, আর লুকানো বা প্রত্যাহার করা রিভিউ।',
              'Only published reviews by Verified Members count. Left out: guest reviews, reviews by members without the Verified Member badge, a second review of the same visit month, reviews with a declared conflict of interest, reviews under an open serious report, and hidden or withdrawn reviews.',
            )}
          </p>
          <p>
            {t(
              `অল্প রিভিউ যেন রেটিং বেশি দোলাতে না পারে, তাই হিসাবে ${n(PRIOR_WEIGHT)}টি কাল্পনিক ${n(PRIOR_MEAN, 1)} রেটিং যোগ করা হয়: (রেটিংগুলোর যোগফল + ${n(PRIOR_WEIGHT)} × ${n(PRIOR_MEAN, 1)}) ÷ (রিভিউ সংখ্যা + ${n(PRIOR_WEIGHT)})। ${n(COMMUNITY_RATING_THRESHOLD)}টি গোনার মতো রিভিউ হওয়ার আগে রেটিং দেখানো হয় না।`,
              `So that a few reviews cannot swing it, the score adds ${PRIOR_WEIGHT} imaginary ratings of ${PRIOR_MEAN.toFixed(1)}: (sum of ratings + ${PRIOR_WEIGHT} × ${PRIOR_MEAN.toFixed(1)}) ÷ (number of reviews + ${PRIOR_WEIGHT}). It is not shown until ${COMMUNITY_RATING_THRESHOLD} reviews count.`,
            )}
          </p>
          <p className="text-foreground">
            {score !== null && community.average !== null
              ? t(
                  `এখানে: ${n(community.count)}টি রিভিউ, গড় ${n(community.average, 2)}; দেখানো রেটিং ${n(score, 1)}।`,
                  `Here: ${community.count} review${community.count === 1 ? '' : 's'} averaging ${community.average.toFixed(2)}, so the rating shown is ${score.toFixed(1)}.`,
                )
              : t(
                  `এখানে: ${n(community.count)}টি গোনার মতো রিভিউ, ${n(COMMUNITY_RATING_THRESHOLD)}টি দরকার। ততদিন "সম্পাদকীয় গন্তব্য নির্বাচন" দেখানো হয়: আমাদের দলের গবেষণা করা তথ্য, ভ্রমণকারীদের র‍্যাংকিং নয়।`,
                  `Here: ${community.count} counted review${community.count === 1 ? '' : 's'} of the ${COMMUNITY_RATING_THRESHOLD} needed. Until then it shows "Seeded Destination Selection": content researched by our team, not a ranking by travellers.`,
                )}
          </p>
        </div>

        <div className={item}>
          <p className={head}>{t('অতিথি মতামত', 'Guest Feedback')}</p>
          <p>
            {t(
              'অতিথিদের প্রকাশিত রিভিউর সাধারণ গড়, সংখ্যাসহ (স্বার্থের সংঘাত থাকা রিভিউ বাদে)। এটি কমিউনিটি রেটিংয়ের সঙ্গে কখনো মেশানো হয় না।',
              'The plain average of published guest reviews, with their count (leaving out any with a declared conflict of interest). It is never combined with the Community Rating.',
            )}
          </p>
          <p className="text-foreground">
            {guest.average !== null && guest.count > 0
              ? t(`এখানে: ${n(guest.count)}টি রিভিউ, গড় ${n(guest.average, 1)}।`, `Here: ${guest.count} review${guest.count === 1 ? '' : 's'} averaging ${guest.average.toFixed(1)}.`)
              : t('এখানে: এখনো কোনো অতিথি রিভিউ নেই।', 'Here: no guest reviews yet.')}
          </p>
        </div>

        <div className={item}>
          <p className={head}>{t('মডারেশন ও নিরপেক্ষতা', 'Moderation and fairness')}</p>
          <p>
            {t(
              'প্রতিটি রিভিউ প্রকাশের আগে একজন মডারেটর পড়েন। লুকানো, প্রত্যাহার বা মুছে ফেলা রিভিউ সঙ্গে সঙ্গে রেটিং থেকে বাদ যায়। কেউ টাকা দিয়ে রেটিং বা তালিকার ক্রম বদলাতে পারে না; বিজ্ঞাপন বা স্পনসরশিপ এতে কোনো ভূমিকা রাখে না।',
              'A moderator reads every review before it is published. A hidden, withdrawn or deleted review leaves the ratings at once. No one can pay to change a rating or the order of a list; advertising and sponsorship play no part.',
            )}
          </p>
        </div>
      </div>
    </details>
  );
};
