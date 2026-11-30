import React from 'react';
import { useLanguage } from '../../context/LanguageContext';
import type { CategoryRatings } from '../../types';
import { CATEGORY_LABEL } from '../reviews/reviewLabels';
import { formatNumber } from '../../utils/format';

/** One review's own category scores as compact chips ("Food 4★"). */
export const CategoryChips: React.FC<{ ratings?: CategoryRatings }> = ({ ratings }) => {
  const { language, t } = useLanguage();
  const entries = Object.entries(ratings ?? {}) as [keyof typeof CATEGORY_LABEL, number][];
  if (entries.length === 0) return null;

  return (
    <ul className="flex flex-wrap gap-1.5" aria-label={t('বিষয়ভিত্তিক রেটিং', 'Ratings by category')}>
      {entries.map(([category, score]) => (
        <li
          key={category}
          className="px-2 py-0.5 rounded-full bg-surface-container dark:bg-dark-surface-2 text-[11px] font-semibold text-on-surface-variant dark:text-on-dark-muted"
        >
          {t(...CATEGORY_LABEL[category].name)} {formatNumber(score, language)}★
        </li>
      ))}
    </ul>
  );
};
