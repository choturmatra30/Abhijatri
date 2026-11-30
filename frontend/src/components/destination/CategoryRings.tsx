import React from 'react';
import { useLanguage } from '../../context/LanguageContext';
import { REVIEW_CATEGORIES } from '../../api/reviews';
import type { CategoryAverage, ReviewCategory } from '../../types';
import { CATEGORY_LABEL } from '../reviews/reviewLabels';
import { formatNumber } from '../../utils/format';

/**
 * Ratings by category as rings (owner, 1 Dec 2026). Each of the seven categories is one ring 10 px
 * wide: the outer 5 px is the Community Rating (Verified Members), the inner 5 px is Guest Feedback,
 * each filled by its average out of 5. The two never merge (Review.md 6.1): two rings, two colours,
 * and both values written under the ring with their counts, so colour is never the only cue. The
 * colours (`--chart-community`, `--chart-guest`, global.css) passed the dataviz palette check in both
 * themes. A category with no counted rating shows an empty ring and "–".
 */

const SIZE = 88;
const STROKE = 5;
const OUTER = SIZE / 2 - STROKE / 2;
const INNER = OUTER - STROKE;

const Arc: React.FC<{ radius: number; value: number | null; color: string }> = ({ radius, value, color }) => {
  const circumference = 2 * Math.PI * radius;
  const filled = value === null ? 0 : Math.max(0, Math.min(1, value / 5)) * circumference;
  return (
    <>
      <circle cx={SIZE / 2} cy={SIZE / 2} r={radius} fill="none" stroke="var(--muted)" strokeWidth={STROKE} />
      {filled > 0 && (
        <circle
          cx={SIZE / 2}
          cy={SIZE / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={STROKE}
          strokeLinecap="round"
          strokeDasharray={`${filled} ${circumference}`}
        />
      )}
    </>
  );
};

export const CategoryRings: React.FC<{ community?: CategoryAverage[]; guest?: CategoryAverage[] }> = ({ community, guest }) => {
  const { language, t } = useLanguage();
  const byCategory = (list?: CategoryAverage[]) => new Map((list ?? []).map((a) => [a.category, a] as const));
  const communityBy = byCategory(community);
  const guestBy = byCategory(guest);

  const value = (entry?: CategoryAverage) =>
    entry ? `${formatNumber(entry.average, language, 1)} (${formatNumber(entry.count, language)})` : '–';
  const sentence = (category: ReviewCategory) => {
    const name = t(...CATEGORY_LABEL[category].name);
    const c = communityBy.get(category);
    const g = guestBy.get(category);
    const part = (label: [string, string], entry?: CategoryAverage) =>
      entry
        ? t(
            `${label[0]} ৫-এর মধ্যে ${formatNumber(entry.average, 'bn', 1)} (${formatNumber(entry.count, 'bn')}টি রিভিউ)`,
            `${label[1]} ${formatNumber(entry.average, 'en', 1)} of 5 (${entry.count} review${entry.count === 1 ? '' : 's'})`,
          )
        : t(`${label[0]} এখনো নেই`, `${label[1]} none yet`);
    return `${name}: ${part(['কমিউনিটি রেটিং', 'Community Rating'], c)}; ${part(['অতিথি মতামত', 'Guest Feedback'], g)}`;
  };

  return (
    <ul className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-x-3 gap-y-5">
      {REVIEW_CATEGORIES.map((category) => {
        const c = communityBy.get(category);
        const g = guestBy.get(category);
        const label = sentence(category);
        return (
          <li key={category} className="flex flex-col items-center gap-2 text-center">
            <svg viewBox={`0 0 ${SIZE} ${SIZE}`} width={SIZE} height={SIZE} role="img" aria-label={label} className="-rotate-90 shrink-0">
              <title>{label}</title>
              <Arc radius={OUTER} value={c?.average ?? null} color="var(--chart-community)" />
              <Arc radius={INNER} value={g?.average ?? null} color="var(--chart-guest)" />
            </svg>
            <div className="flex flex-col gap-0.5" aria-hidden="true">
              <span className="text-xs font-semibold text-foreground">{t(...CATEGORY_LABEL[category].name)}</span>
              <span className="inline-flex flex-wrap items-center justify-center gap-x-2 text-[11px] text-muted-foreground">
                <span className="inline-flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-[var(--chart-community)]" />
                  {value(c)}
                </span>
                <span className="inline-flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-[var(--chart-guest)]" />
                  {value(g)}
                </span>
              </span>
            </div>
          </li>
        );
      })}
    </ul>
  );
};

/** The legend for the rings, for the card's top right corner. */
export const CategoryRingsLegend: React.FC = () => {
  const { t } = useLanguage();
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label={t('রঙের অর্থ', 'Colour key')}>
      <li className="inline-flex items-center gap-1.5">
        <span aria-hidden="true" className="w-3 h-3 rounded-sm bg-[var(--chart-community)]" />
        {t('কমিউনিটি রেটিং', 'Community Rating')}
      </li>
      <li className="inline-flex items-center gap-1.5">
        <span aria-hidden="true" className="w-3 h-3 rounded-sm bg-[var(--chart-guest)]" />
        {t('অতিথি মতামত', 'Guest Feedback')}
      </li>
    </ul>
  );
};
