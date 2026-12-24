/** The quick cost form's checks (#267), kept apart from the page so they can be tested. */

import type { QuickCosts } from '../../api/tripCosts';
import { latinDigits } from './money';
import { CATEGORIES } from './text';

export interface QuickForm { destinationId: string; start: string; end: string; party: string; totals: Record<string, string>; placeIds: string[] }
export type QuickProblem = 'destination' | 'dates' | 'future' | 'old' | 'long' | 'party' | 'amount' | 'empty';

const DAY = 86_400_000;
const MAX_TAKA = 10_000_000;

/** Whole taka, in Bangla or English digits, with or without commas; null when it cannot be read. Blank is 0. */
export function wholeTaka(text: string): number | null {
  const plain = latinDigits(text).replace(/[,\s৳]/g, '');
  if (!plain) return 0;
  if (!/^\d+$/.test(plain)) return null;
  const value = Number(plain);
  return value <= MAX_TAKA ? value : null;
}

/** The request, or the first thing to correct. `today` is the day in Bangladesh (YYYY-MM-DD). */
export function readQuickForm(form: QuickForm, today: string): { body: QuickCosts } | { problem: QuickProblem; category?: string } {
  if (!form.destinationId) return { problem: 'destination' };
  if (!form.start || !form.end || form.end < form.start) return { problem: 'dates' };
  if (form.end > today) return { problem: 'future' };
  const day = (value: string) => Date.parse(`${value}T00:00:00Z`) / DAY;
  if (day(today) - day(form.start) > 366) return { problem: 'old' };
  if (day(form.end) - day(form.start) + 1 > 60) return { problem: 'long' };
  const party = wholeTaka(form.party);
  if (party === null || party < 1 || party > 30) return { problem: 'party' };
  const totals: Record<string, number> = {};
  for (const category of CATEGORIES) {
    const amount = wholeTaka(form.totals[category] ?? '');
    if (amount === null) return { problem: 'amount', category };
    if (amount > 0) totals[category] = amount;
  }
  if (Object.keys(totals).length === 0) return { problem: 'empty' };
  return { body: { destination_id: form.destinationId, start_date: form.start, end_date: form.end, party_size: party, totals, place_ids: form.placeIds } };
}
