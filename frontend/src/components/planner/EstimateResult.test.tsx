// #250: a confidence label capped at Medium because a cost has no price always says why, in both languages.
import { renderToStaticMarkup } from 'react-dom/server';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { Estimate } from '../../types/planner';
import { EstimateResult } from './EstimateResult';

const page = vi.hoisted(() => ({ language: 'en' as 'bn' | 'en' }));
vi.mock('../../context/LanguageContext', () => ({
  useLanguage: () => ({ language: page.language, t: (bn: string, en: string) => (page.language === 'bn' ? bn : en) }),
}));

const REASON = {
  en: 'The score is high, but some costs have no price in our list, so confidence is shown as Medium.',
  bn: 'স্কোর বেশি হলেও কিছু খরচের দাম আমাদের তালিকায় নেই',
};
const range = { low: 1000, expected: 1200, high: 1500 };
const text = { bn: 'লেখা', en: 'text' };
const meals = { item_key: 'meals', name: { bn: 'খাবার', en: 'Meals' } };

const shown = (label: Estimate['confidence']['label'], score: string, noData: Estimate['no_data']) => {
  const estimate = {
    rules_version: 'planner-rules-1.0.0', catalogue_version: 'abcdef1234', as_of: '2026-12-24', is_demo: false,
    destination: { id: 'd1', name: { bn: 'সিলেট', en: 'Sylhet' } },
    trip: { start_date: '2027-01-07', end_date: '2027-01-09', days: 3, nights: 2, party: 4, tier: 'standard', tier_label: text, meals_per_day: 3, vehicle_days: 1, choices: {}, traveller_types: null },
    lines: [], display_total: range, display_per_person: range, display_shared_expected: 0, display_individual_expected: 1200,
    confidence: { label, score, text }, assumptions: [], expired: [], no_data: noData, warnings: [], disclaimer: text,
  } as unknown as Estimate;
  return renderToStaticMarkup(<EstimateResult estimate={estimate} outdated={false} />);
};

describe('capped confidence (#250)', () => {
  beforeEach(() => {
    page.language = 'en';
  });

  it.each(['en', 'bn'] as const)('says why a high score is shown as Medium (%s)', (language) => {
    page.language = language;
    const html = shown('Medium', '0.8400', [meals]);
    expect(html).toContain(language === 'en' ? '84%' : '৮৪%');
    expect(html).toContain(REASON[language]);
    expect(html).toContain(meals.name[language]);
  });

  it('counts a score of exactly 80% as capped', () => {
    expect(shown('Medium', '0.8000', [meals])).toContain(REASON.en);
  });

  it('adds no reason when nothing was capped', () => {
    expect(shown('High', '0.8400', [])).not.toContain(REASON.en);
    expect(shown('Medium', '0.7100', [meals])).not.toContain(REASON.en);
  });
});
