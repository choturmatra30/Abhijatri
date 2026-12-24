/** #288: the budget verdict beside the total, with the amount left or over at the expected cost. */
import { renderToString } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import { BudgetVerdict } from './DecisionHelp';
import type { Estimate } from '../../types/planner';

const estimate = {
  display_total: { low: 28000, expected: 32800, high: 38000 },
  display_per_person: { low: 14000, expected: 16400, high: 19000 },
  no_data: [],
} as unknown as Estimate;

const text = (language: 'bn' | 'en', budget: number, basis: 'group' | 'person' = 'group') => {
  vi.stubGlobal('window', { localStorage: { getItem: () => language, setItem: () => undefined } });
  vi.stubGlobal('document', { documentElement: { lang: language } });
  return renderToString(<LanguageProvider><BudgetVerdict budget={budget} basis={basis} estimate={estimate} /></LanguageProvider>)
    .replace(/<!-- -->/g, '').replace(/<[^>]+>/g, '');
};

describe('BudgetVerdict (#288)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('says over and by how much', () => {
    expect(text('en', 25000)).toBe('Budget ৳25,000 for the whole group: Over budget · ৳7,800 over');
  });

  it('says how much is left when the expected cost fits, and follows a budget edit', () => {
    expect(text('en', 35000)).toBe('Budget ৳35,000 for the whole group: Tight · ৳2,200 left at the expected cost');
    expect(text('en', 40000)).toBe('Budget ৳40,000 for the whole group: Within budget · ৳7,200 left at the expected cost');
  });

  it('compares a per-person budget with the per-person cost, in Bangla too', () => {
    expect(text('bn', 15000, 'person')).toBe('বাজেট ৳১৫,০০০ জনপ্রতি: বাজেটের বেশি · ৳১,৪০০ বেশি');
  });
});
