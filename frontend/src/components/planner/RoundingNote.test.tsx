/** #290: a short rounding note beside the figures when the shares do not add up to the total. */
import { renderToString } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import { RoundingNote } from './EstimateResult';
import type { Estimate } from '../../types/planner';

const est = (party: number, each: number, total: number) =>
  ({ trip: { party }, display_per_person: { expected: each }, display_total: { expected: total } }) as unknown as Estimate;
const text = (language: 'bn' | 'en', e: Estimate) => {
  vi.stubGlobal('window', { localStorage: { getItem: () => language, setItem: () => undefined } });
  vi.stubGlobal('document', { documentElement: { lang: language } });
  return renderToString(<LanguageProvider><RoundingNote estimate={e} /></LanguageProvider>).replace(/<!-- -->/g, '').replace(/<[^>]+>/g, '');
};

describe('RoundingNote (#290)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it("explains the issue's case: 2 × ৳15,720 is ৳10 less than ৳31,450", () => {
    expect(text('en', est(2, 15720, 31450))).toBe('Each amount is rounded to the nearest ৳10 on its own, so 2 × ৳15,720 = ৳31,440, ৳10 less than the total. The total is the exact sum, rounded once.');
  });

  it('says more when the shares add up to more, in Bangla too', () => {
    expect(text('bn', est(3, 10480, 31430))).toContain('৩ × ৳১০,৪৮০ = ৳৩১,৪৪০, যা মোটের চেয়ে ৳১০ বেশি');
  });

  it('says nothing when they agree or for one traveller', () => {
    expect(text('en', est(2, 16400, 32800))).toBe('');
    expect(text('en', est(1, 16400, 16400))).toBe('');
  });
});
