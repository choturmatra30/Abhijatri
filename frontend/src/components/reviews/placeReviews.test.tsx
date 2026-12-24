// #268: the place on a review, the full-screen viewer and the two separate ratings of a place.
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { reportReview, reportReviewAnonymously } from '../../api/reports';
import { buildGuestReviewPayload, getReviewFeed, type GuestReviewDraft } from '../../api/reviews';
import type { StoredDraft } from '../../offline/draftStore';
import { draftRequest } from '../../offline/submitDraft';
import type { PublicMedia, PublicReview, ReviewDetail } from '../../types';
import type { PlaceReviewSummary } from '../../types/places';
import { diffEdit, valuesFromDetail } from '../../utils/reviewAuthor';
import { PlaceRatings } from '../places/PlaceReviews';
import { MediaViewer, step, swipeStep } from './MediaViewer';
import { ReviewCard } from './ReviewCard';
import { ReviewMediaGallery } from './ReviewMediaGallery';

vi.mock('../../context/LanguageContext', () => ({ useLanguage: () => ({ language: 'en', t: (_bn: string, en: string) => en }) }));
vi.mock('../../context/SessionContext', () => ({ useSession: () => ({ session: { kind: 'guest' } }) }));
vi.mock('../../hooks/useNetworkState', () => ({ useImagePolicy: () => 'full', useOnlineStatus: () => true }));

beforeEach(() => vi.stubGlobal('document', { documentElement: { lang: 'en' } }));
afterEach(() => vi.unstubAllGlobals());

const draft: GuestReviewDraft = {
  destinationId: 'd1', clientDraftId: 'c1', receipt: 'r', guestScopeSecret: 's', displayName: 'Rahim', language: 'EN', travellerType: 'SOLO',
  comfortTier: 'STANDARD', visitMonth: '2026-12', title: 'Fine', note: 'Good', overallRating: 4, categoryRatings: {},
};

describe('the place on a review', () => {
  it('is sent only when one was chosen', () => {
    expect(buildGuestReviewPayload({ ...draft, placeId: 'p1' }).place_id).toBe('p1');
    for (const placeId of [undefined, null, '']) expect('place_id' in buildGuestReviewPayload({ ...draft, placeId })).toBe(false);
  });
  it('travels with a saved draft, and an older draft still sends', () => {
    const fields = { display_name: 'Rahim', language: 'EN', traveller_type: 'SOLO', comfort_tier: 'STANDARD', visit_month: '2026-12', overall_rating: 4, category_ratings: {}, title: 'Fine', body: 'Good', consent: true };
    const stored = (extra: object) => ({ client_draft_id: 'c1', destination_id: 'd1', receipt: 'r', author: { kind: 'member', user_id: 'u' }, fields: { ...fields, ...extra } }) as unknown as StoredDraft;
    expect(draftRequest(stored({ place_id: 'p1' }), 'en', '').body.place_id).toBe('p1');
    expect('place_id' in draftRequest(stored({}), 'en', '').body).toBe(false);
  });
  it('can be changed and cleared in an edit, and is left alone otherwise', () => {
    const original = valuesFromDetail({ title: 'T', body: 'B', overall_rating: 4, visit_month: '2026-12-01', language: 'EN', traveller_type: 'SOLO', comfort_tier: 'STANDARD', category_ratings: {}, place_id: 'p1' } as unknown as ReviewDetail);
    expect(diffEdit(original, original)).toEqual({});
    expect(diffEdit(original, { ...original, placeId: 'p2' })).toEqual({ place_id: 'p2' });
    expect(diffEdit(original, { ...original, placeId: null })).toEqual({ place_id: null });
    expect(diffEdit(original, { ...original, placeId: undefined })).toEqual({});
  });
  it('filters the feed on the server', async () => {
    const fetchMock = vi.fn(async (_url: string | URL) => new Response(JSON.stringify({ items: [], next_cursor: null }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    await getReviewFeed('d1', { placeId: 'p1' });
    await getReviewFeed('d1', { placeId: '' });
    expect(String(fetchMock.mock.calls[0][0])).toContain('place_id=p1');
    expect(String(fetchMock.mock.calls[1][0])).not.toContain('place_id');
  });
});

describe('the full-screen viewer', () => {
  it('stops at both ends', () => {
    expect([step(0, -1, 3), step(0, 1, 3), step(2, 1, 3), step(0, 1, 1)]).toEqual([0, 1, 2, 0]);
  });
  it('moves on a sideways swipe only', () => {
    expect([swipeStep(-80, 5), swipeStep(80, 5), swipeStep(-20, 0), swipeStep(-60, 90)]).toEqual([1, -1, 0, 0]);
  });
  const photo: PublicMedia = { id: 'm1', kind: 'image', content_type: 'image/webp', url: 'https://x/a', alt_text: 'The long beach', caption: null, width: 1, height: 1, duration_ms: null };
  const video: PublicMedia = { ...photo, id: 'm2', kind: 'video', url: 'https://x/v', alt_text: 'Waves' };
  const viewer = (index: number) => renderToStaticMarkup(<MediaViewer items={[photo, video].map((m) => ({ ...m, review_id: 'r1' }))} index={index} onIndex={() => undefined} />);
  it('shows the alt text, the position and a report button for this photo', () => {
    const shown = viewer(0);
    for (const text of ['alt="The long beach"', '1 / 2', 'Report this photo', 'aria-label="Previous"', 'aria-label="Next"']) expect(shown).toContain(text);
  });
  it('gives a video controls and never starts it', () => {
    const shown = viewer(1);
    expect(shown).toMatch(/<video[^>]*controls/);
    expect(shown).not.toContain('autoplay');
    expect(shown).toContain('Report this video');
  });
  it('opens from the gallery, whose photos load lazily with alt text', () => {
    const shown = renderToStaticMarkup(<ReviewMediaGallery reviewId="r1" media={[photo, video]} />);
    expect(shown).toContain('aria-label="Open full screen: The long beach"');
    expect(shown).toContain('loading="lazy"');
    expect(shown).toContain('Full screen and report');
  });
  it('names the photo in the report', async () => {
    const fetchMock = vi.fn(async (_url: string | URL, _init?: RequestInit) => new Response(JSON.stringify({ csrf_token: 'a.b', received: true }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    await reportReviewAnonymously({ reviewId: 'r1', mediaId: 'm1', reasonCode: 'privacy' });
    await reportReview('r1', 'privacy', '', 'm1');
    const bodies = fetchMock.mock.calls.map((call) => String(call[1]?.body ?? '')).filter((body) => body.includes('reason_code'));
    expect(bodies.map((body) => JSON.parse(body).media_id)).toEqual(['m1', 'm1']);
  });
});

describe('reviews of a place', () => {
  const review = { id: 'r1', author_type: 'MEMBER', guest_tag: null, status: 'PUBLISHED', overall_rating: 4, published_at: '2026-12-20T10:00:00Z', title: 'Fine', body: 'Good', place: { id: 'p1', slug: 'inani-beach', name_bn: 'ইনানী', name_en: 'Inani' } } as PublicReview;
  const card = (showPlace: boolean) => renderToStaticMarkup(<MemoryRouter><ReviewCard review={review} destinationId="d1" showPlace={showPlace} /></MemoryRouter>);
  it('link to the place on the destination page, not on its own page', () => {
    expect(card(true)).toContain('/destinations/d1/places/inani-beach');
    expect(card(false)).not.toContain('Inani');
  });
  const summary: PlaceReviewSummary = {
    place_id: 'p1', review_count: 10, media_count: 0, min_reviews_for_score: 5,
    community_rating: { average: null, score: null, count: 4 }, guest_feedback: { average: 1, score: null, count: 6 },
  };
  it('keep the two ratings apart and show no score below five', () => {
    const shown = renderToStaticMarkup(<PlaceRatings summary={summary} />);
    expect(shown).toContain('4 reviews · a score shows from 5');
    expect(shown).toContain('average 1.0 / 5 · 6 reviews');
    expect(renderToStaticMarkup(<PlaceRatings summary={{ ...summary, community_rating: { average: 5, score: 4.25, count: 5 } }} />)).toContain('4.3 / 5 · 5 reviews');
  });
});
