/** #266 and #268 in the staff app: "wrong info" reports, and a report about one photo. */
import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { setCsrfToken, transitionPlaceReport } from './api';
import { PlaceReportBody, PlaceReportForm } from './screens/PlaceReportForms';
import { ReportBody } from './screens/Queue';
import type { PlaceReportSubject, QueueItem, ReportSubject } from './types';

type Call = [URL, RequestInit];
const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  setCsrfToken(null);
  fetchMock = vi.fn(async (url: URL) => (url.pathname.endsWith('/csrf') ? json({ csrf_token: 'c.1' }) : json({ state: 'being_checked' })));
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

const subject: PlaceReportSubject = {
  kind: 'place_report', report_id: 'r1', state: 'open', version: 1, reason_code: 'wrong_price', reason_label: { bn: 'দাম ভুল', en: 'Wrong price' },
  source: 'anonymous', note: 'It is 500 now', target_type: 'listing', target_id: 'l1', target_name_bn: 'হোটেল', target_name_en: 'Hotel', listing_kind: 'stay',
  place: { id: 'p1', slug: 'laboni', name_bn: 'লাবণী', name_en: 'Laboni' }, destination: null, created_at: '2026-12-24T00:00:00Z',
  current: { phone: null, website: null, price_min_bdt: 400, price_max_bdt: 450, price_unit: 'room_night', latitude: null, longitude: null, source_ref: 'https://x.example', verified_on: '2026-12-24' },
};
const item = { id: 't1' } as QueueItem;
const form = (state: PlaceReportSubject['state']) =>
  renderToStaticMarkup(<PlaceReportForm lang="en" item={item} subject={{ ...subject, state }} lease={{ token: 'x' }} busy={false} run={async () => undefined} />);

describe('wrong-info reports', () => {
  it('shows what was reported beside what the page says now', () => {
    const shown = renderToStaticMarkup(<PlaceReportBody subject={subject} lang="en" />);
    for (const text of ['Hotel', 'Laboni', 'Wrong price', 'It is 500 now', '৳400–450', '2026-12-24', 'Guest']) expect(shown).toContain(text);
  });
  it('offers decisions only while the report is open', () => {
    expect(form('open')).toContain('<button');
    expect(form('resolved')).toBe('');
  });
  it('sends the lease, the version and the reason', async () => {
    await transitionPlaceReport('r1', { to: 'being_checked', reasonCode: 'checking', note: '', expectedVersion: 1, taskId: 't1', leaseToken: 'x' });
    const [url, init] = (fetchMock.mock.calls as unknown as Call[]).find(([u]) => u.pathname.includes('/place-reports/'))!;
    expect(url.pathname).toBe('/api/v1/admin/place-reports/r1/transition');
    expect(JSON.parse(String(init.body))).toMatchObject({ to: 'being_checked', expected_version: 1, task_id: 't1', lease_token: 'x' });
  });
});

describe('a report about one photo', () => {
  const report = { kind: 'report', report_id: 'r2', state: 'open', version: 1, reason_code: 'privacy', details: null, review_id: 'v1', review_status: 'PUBLISHED', review_version: 1, review_title: 'Fine', review_body: 'Good', created_at: '' } as ReportSubject;
  it('names the photo; a report about the whole review does not', () => {
    const media = { id: 'm1', kind: 'image' as const, content_type: 'image/webp', alt_text: 'A face', caption: null, duration_ms: null };
    const shown = renderToStaticMarkup(<ReportBody lang="en" subject={{ ...report, media } as ReportSubject} />);
    for (const text of ['Reported photo', 'A face', 'Show photo']) expect(shown).toContain(text);
    expect(renderToStaticMarkup(<ReportBody lang="en" subject={report} />)).not.toContain('Reported photo');
  });
});
