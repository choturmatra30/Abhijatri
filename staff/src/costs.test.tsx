/** #267 in the staff app: what a cost report shows, which actions it offers, and the requests. */
import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { decideCostCandidate, getCostCandidates, setCsrfToken, useCostCandidate as makeDraftPrice } from './api';
import { BASIS_UNITS, CAPACITY_UNITS, CandidateActions, CandidateCard, UNITS } from './screens/Costs';
import type { CostCandidate } from './types';

const label = (en: string) => ({ bn: `${en} বাংলা`, en });
const item: CostCandidate = {
  id: 'c1', origin: 'QUICK_FORM', status: 'NEW', sealed: false, destination: { id: 'd1', name_bn: 'সিলেট', name_en: 'Sylhet' }, start_date: '2026-12-01', end_date: '2026-12-03', days: 3,
  party_size: 4, total_bdt: 23000, per_person_day_bdt: 1917, expected_per_person_day_bdt: 500, expected_complete: false, outlier: true,
  groups: [{ group: 'food', label: label('Food'), total_bdt: 6000 }, { group: 'activity', label: label('Activities'), total_bdt: 0 }], categories: [{ category: 'food', label: label('Food'), total_bdt: 6000 }],
  places: [{ id: 'p1', name_bn: 'রাতারগুল', name_en: 'Ratargul' }], plan: { source: 'TRIP_BRIEF', actual: '6000.00', by_category: [{ group: 'food', planned: { expected: '5000.00' }, actual: '6000.00', difference: '1000.00' }] },
  price_record_ids: [], decision_reason: null, decided_at: null, created_at: '2026-12-24T00:00:00Z',
};
const card = (part: Partial<CostCandidate> = {}, lang: 'en' | 'bn' = 'en') => renderToStaticMarkup(<CandidateCard item={{ ...item, ...part }} lang={lang} />);
const buttons = (part: Partial<CostCandidate> = {}) => renderToStaticMarkup(<CandidateActions item={{ ...item, ...part }} lang="en" onDone={async () => undefined} />);

describe('a cost report', () => {
  it('shows its origin, the figures, the plan and the warning', () => {
    const html = card();
    for (const text of ['Quick form', 'Unusually high', 'Sylhet', '2026-12-01', '4 people', '৳23,000', '৳1,917', '৳500', 'some prices are missing', '+৳1,000', 'Ratargul']) expect(html).toContain(text);
    expect(html).not.toContain('Activities');
    expect(card({ origin: 'LEDGER', outlier: null, expected_per_person_day_bdt: null })).toContain('No current price to compare with');
    expect(card({}, 'bn')).toContain('দ্রুত ফর্ম');
  });
  it('knows the eight planner units and what each needs', () => {
    expect(UNITS.map(([unit]) => unit).sort()).toEqual(['per_day_night', 'per_entry', 'per_group', 'per_meal', 'per_person', 'per_room', 'per_trip', 'per_vehicle']);
    expect([[...CAPACITY_UNITS].sort(), [...BASIS_UNITS].sort()]).toEqual([['per_group', 'per_room', 'per_vehicle'], ['per_day_night', 'per_group']]);
  });
  it('never offers a price for a sealed trip, an unknown destination or a dismissed report', () => {
    expect(buttons()).toContain('Use as community price');
    expect(buttons({ sealed: true })).not.toContain('Use as community price');
    expect(buttons({ destination: null })).not.toContain('Use as community price');
    expect(buttons({ status: 'DISMISSED' })).toBe('');
    expect(buttons({ status: 'USED' })).not.toContain('Dismiss');
  });
});

describe('the requests', () => {
  type Call = [URL, RequestInit];
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    setCsrfToken(null);
    fetchMock = vi.fn(async (url: URL) => new Response(JSON.stringify(url.pathname.endsWith('/csrf') ? { csrf_token: 'c.1' } : { items: [], next_cursor: null }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());
  const call = (part: string) => (fetchMock.mock.calls as unknown as Call[]).find(([url]) => url.pathname.endsWith(part))!;
  it('filters, uses, dismisses and seals', async () => {
    await getCostCandidates({ status: 'NEW', origin: 'LEDGER' });
    expect(call('/admin/cost-candidates')[0].searchParams.get('origin')).toBe('LEDGER');
    await makeDraftPrice('c1', { item_id: 'i1', tier: 'standard', unit: 'per_meal', low: 1, expected: 2, high: 3 });
    expect(JSON.parse(String(call('/c1/use')[1].body))).toMatchObject({ item_id: 'i1', high: 3 });
    await decideCostCandidate('c1', 'dismiss', 'Looks invented');
    expect(JSON.parse(String(call('/c1/dismiss')[1].body))).toEqual({ reason: 'Looks invented' });
    await decideCostCandidate('c1', 'seal', 'Accuracy trip');
    expect((call('/c1/seal')[1].headers as Record<string, string>)['X-CSRF-Token']).toBe('c.1');
  });
});
