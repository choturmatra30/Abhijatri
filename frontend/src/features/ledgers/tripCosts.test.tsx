// #267: what each person is asked after a trip, the per-category difference, and the quick cost form.
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { answerShare, sendQuickCosts, type ShareState } from '../../api/tripCosts';
import { routeTitle } from '../../utils/pageTitle';
import { differenceText } from './LedgerScreens';
import { shareStep } from './PostTripPanel';
import { QuickCostPage } from './QuickCostPage';
import { readQuickForm, wholeTaka, type QuickForm } from './quickCosts';
import { ledgerError } from './text';
import { ApiError } from '../../api/client';

const session = { kind: 'member', userId: 'u1' };
vi.mock('../../context/LanguageContext', () => ({ useLanguage: () => ({ language: 'en', t: (_bn: string, en: string) => en }) }));
vi.mock('../../context/SessionContext', () => ({ useSession: () => ({ session, status: 'ready' }) }));
const en = (_bn: string, text: string) => text;
const bn = (text: string) => text;

const base: ShareState = { pending: true, outcome: null, offered: false, agreed: 0, needed: 3, you_agreed: false, blocked: null, destinations: [], place_ids: [] };

describe('what each person is asked', () => {
  it('asks the organiser to close first, then to share', () => {
    expect(shareStep(base, true, true)).toBe('close');
    expect(shareStep(base, false, true)).toBe('offer');
    expect(shareStep({ ...base, blocked: 'PLACEHOLDERS' }, false, true)).toBe('blocked');
  });
  it('lets a member wait, answer once, then wait for the others', () => {
    expect(shareStep(base, false, false)).toBe('wait_organiser');
    expect(shareStep({ ...base, offered: true, agreed: 1 }, false, false)).toBe('answer');
    expect(shareStep({ ...base, offered: true, agreed: 2, you_agreed: true }, false, false)).toBe('wait_others');
  });
});

describe('planned against actual', () => {
  const tk = (text: string) => `৳${text}`;
  it('says more, less or as planned', () => {
    expect(differenceText(en, '500.00', tk)).toBe('৳500 more than planned');
    expect(differenceText(en, '-20.00', tk)).toBe('৳20 less than planned');
    expect(differenceText(en, '0.20', tk)).toBe('as planned');
    expect(differenceText(bn, '500.00', tk)).toBe('পরিকল্পনার চেয়ে ৳500 বেশি');
    expect(differenceText(en, undefined, tk)).toBe('');
  });
});

describe('the quick cost form', () => {
  const form: QuickForm = { destinationId: 'd1', start: '2026-12-10', end: '2026-12-12', party: '৪', totals: { food: '৬,০০০', other: '' }, placeIds: ['p1'] };
  const problem = (change: Partial<QuickForm>) => { const read = readQuickForm({ ...form, ...change }, '2026-12-24'); return 'problem' in read ? read.problem : null; };
  it('reads Bangla digits and leaves out blank categories', () => {
    expect(readQuickForm(form, '2026-12-24')).toEqual({ body: { destination_id: 'd1', start_date: '2026-12-10', end_date: '2026-12-12', party_size: 4, totals: { food: 6000 }, place_ids: ['p1'] } });
    expect(wholeTaka('12.5')).toBeNull();
    expect(wholeTaka('99999999')).toBeNull();
  });
  it('names the first thing to correct', () => {
    expect(problem({ destinationId: '' })).toBe('destination');
    expect(problem({ end: '2026-12-01' })).toBe('dates');
    expect(problem({ end: '2026-12-30' })).toBe('future');
    expect(problem({ start: '2025-01-01' })).toBe('old');
    expect(problem({ start: '2026-09-01' })).toBe('long');
    expect(problem({ party: '31' })).toBe('party');
    expect(problem({ totals: { food: 'lots' } })).toBe('amount');
    expect(problem({ totals: { food: '0' } })).toBe('empty');
  });
  it('has a box for each of the eight categories and a page title', () => {
    const html = renderToStaticMarkup(<MemoryRouter><QuickCostPage /></MemoryRouter>);
    for (const label of ['Intercity transport', 'Accommodation', 'Food', 'Local transport', 'Entry fees', 'Guide and permits', 'Activities', 'Other', 'Send the costs']) expect(html).toContain(label);
    expect(routeTitle('/trip-costs', en)).toContain('Real trip costs');
  });
  it('explains a second submission and a trip that has a ledger', () => {
    expect(ledgerError(en, new ApiError(409, 'TRIP_ALREADY_SHARED', ''))).toContain('already sent');
    expect(ledgerError(en, new ApiError(409, 'TRIP_HAS_LEDGER', ''))).toContain('Share from the ledger');
  });
});

describe('the requests', () => {
  type Call = [URL | string, RequestInit];
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    vi.stubGlobal('document', { documentElement: { lang: 'en' } });
    fetchMock = vi.fn(async (url: URL | string) => new Response(JSON.stringify(String(url).includes('/csrf') ? { csrf_token: 'c.1' } : { received: true }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());
  const sent = (part: string) => (fetchMock.mock.calls as unknown as Call[]).find(([url]) => String(url).includes(part))!;
  it('posts the answer and the form', async () => {
    await answerShare('L1', { action: 'OFFER', place_ids: ['p1'] });
    expect(JSON.parse(String(sent('/ledgers/L1/feedback')[1].body))).toEqual({ action: 'OFFER', place_ids: ['p1'] });
    await sendQuickCosts({ destination_id: 'd1', start_date: '2026-12-10', end_date: '2026-12-12', party_size: 4, totals: { food: 1 }, place_ids: [] });
    expect(sent('/trip-costs')[1].method).toBe('POST');
  });
});
