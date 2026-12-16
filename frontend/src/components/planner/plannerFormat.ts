/**
 * Number and money display for the planner (UI-Architecture L7: digits follow the interface language,
 * always through `formatNumber`). Amounts are whole BDT already rounded to 10 by the server.
 */

import type { Language } from '../../types';
import type { Bilingual } from '../../types/planner';
import { formatNumber, pick } from '../../utils/format';

/** `৳১২,৩৪০` in Bangla, `৳12,340` in English. */
export function taka(value: number, language: Language): string {
  return `৳${formatNumber(value, language)}`;
}

/** A low–high range, collapsing to one figure when both ends are equal. */
export function takaRange(low: number, high: number, language: Language): string {
  return low === high ? taka(low, language) : `${taka(low, language)} – ${taka(high, language)}`;
}

/** An exact decimal string from the API ("9.90") shown with up to two decimals in the page language. */
export function decimal(value: string, language: Language): string {
  const n = Number(value);
  if (!Number.isFinite(n)) return value;
  const digits = Number.isInteger(n) ? 0 : Math.round(n * 100) % 10 === 0 ? 1 : 2;
  return formatNumber(n, language, digits);
}

/** A 0–1 confidence score ("0.7898") as a whole percent ("৭৯%"). */
export function percent(score: string, language: Language): string {
  const n = Number(score);
  return `${formatNumber(Number.isFinite(n) ? Math.round(n * 100) : 0, language)}%`;
}

export const bi = (language: Language, text: Bilingual | null | undefined): string =>
  text ? pick(language, text.bn, text.en) : '';
