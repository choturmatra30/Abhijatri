// #266: places, their stays, food and activities: the texts, the refresh rule, the offline pack and the page.
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { StoredPack } from '../../offline/db';
import { PLACES_NOT_IN_PACK, packToPlace, packToPlaces } from '../../offline/placesSource';
import type { Listing, PackPlace } from '../../types/places';
import { routeTitle } from '../../utils/pageTitle';
import { ListingCard } from './ListingCard';
import { facilityNames, feeText, licenceUrl, needsRecheck, priceText, takaRange } from './placeText';

vi.mock('../../context/LanguageContext', () => ({ useLanguage: () => ({ language: 'en', t: (_bn: string, en: string) => en }) }));
vi.mock('../../context/SessionContext', () => ({ useSession: () => ({ session: { kind: 'guest' } }) }));

const provenance = { source_type: 'OFFICIAL' as const, source_ref: 'https://hotels.gov.bd/x', publisher: 'Parjatan', effective_on: '2026-12-24', verified_on: '2026-12-24', next_review_on: null, licence: 'team' };
const hotel: Listing = {
  id: 'l1', place_id: 'p1', kind: 'stay', name_bn: 'হোটেল', name_en: 'Hotel', summary_bn: 'ক', summary_en: 'A hotel', price_band: 'mid',
  price: { min_bdt: 4200, max_bdt: 7500, unit: 'room_night', verified_on: '2026-12-24', refresh_due_on: '2027-03-24', source_ref: 'https://guide.example/x', is_estimate: true },
  facilities: ['wifi', 'helipad'], phone: '01991-139020', website: null, address_bn: null, address_en: null, latitude: 21.4, longitude: 91.9, distance_km: 0.8,
  is_estimate: false, refresh_due_on: '2027-03-24', provenance, being_checked: false,
};
const { being_checked: _unused, ...packHotel } = hotel;
void _unused;
const place: PackPlace = {
  id: 'p1', destination_id: 'd1', slug: 'laboni-beach', place_type: 'beach', name_bn: 'লাবণী', name_en: 'Laboni', summary_bn: 'ক', summary_en: 'A beach',
  latitude: 21.4, longitude: 91.9, visit_info: null, photo: null, is_estimate: false, refresh_due_on: '2027-03-24', provenance, listings: [packHotel, { ...packHotel, id: 'l2', kind: 'eat' }],
};
const stored = (places?: PackPlace[]) => ({ pack: { destination_id: 'd1', destination: { name_bn: 'কক্সবাজার', name_en: "Cox's Bazar" }, places } }) as unknown as StoredPack;
const html = (listing: Listing, today: string) => renderToStaticMarkup(<MemoryRouter><ListingCard listing={listing} today={today} /></MemoryRouter>);

describe('place texts', () => {
  it('writes price ranges in both languages', () => {
    expect(takaRange(4200, 7500, 'en')).toBe('৳4,200–7,500');
    expect(takaRange(800, 800, 'bn')).toBe('৳৮০০');
    expect(priceText(hotel.price!, 'en')).toBe('৳4,200–7,500 a night');
  });
  it('says free only when the fee is known to be zero', () => {
    const visit = { fee_min_bdt: null, fee_max_bdt: null, fee_note_bn: null, fee_note_en: null, hours_bn: null, hours_en: null, verified_on: '2026-12-24', refresh_due_on: '2027-03-24', source_ref: 'x', is_estimate: false };
    expect(feeText(visit, 'en')).toBeNull();
    expect(feeText({ ...visit, fee_min_bdt: 0, fee_max_bdt: 0 }, 'en')).toBe('Free');
  });
  it('leaves out a facility it does not know', () => {
    expect(facilityNames(['wifi', 'helipad'], 'en')).toEqual(['Wi-Fi']);
  });
  it('links each open licence to its page', () => {
    expect(licenceUrl('CC BY-SA 4.0')).toBe('https://creativecommons.org/licenses/by-sa/4.0/');
    expect(licenceUrl('CC0')).toContain('publicdomain/zero');
    expect(licenceUrl('Abhijatri team photo')).toBeNull();
  });
  it('asks for a new check only after the refresh day', () => {
    expect(needsRecheck('2027-03-24', '2027-03-24')).toBe(false);
    expect(needsRecheck('2027-03-24', '2027-03-25')).toBe(true);
  });
});

describe('a listing card', () => {
  it('shows source, checked date and the estimate label of the price, and never a rating', () => {
    const shown = html(hotel, '2026-12-25');
    for (const text of ['Hotel', '৳4,200–7,500 a night', 'Estimate', 'Parjatan', '24 Dec 2026', 'Report wrong info', 'tel:01991139020', 'Mid-range']) expect(shown).toContain(text);
    expect(shown).not.toMatch(/rating|★/i);
    expect(shown).not.toContain('Not recently verified');
  });
  it('labels an old record and one that staff are checking', () => {
    expect(html(hotel, '2027-04-01')).toContain('Not recently verified');
    expect(html({ ...hotel, being_checked: true }, '2026-12-25')).toContain('Being checked');
  });
  it('says when no price is known', () => {
    expect(html({ ...hotel, price: null }, '2026-12-25')).toContain('Price not known');
  });
});

describe('places in an offline pack', () => {
  it('gives the same cards and tabs as the live answer', () => {
    const list = packToPlaces(stored([place]), '2026-12-25');
    expect(list.items[0]).toMatchObject({ slug: 'laboni-beach', stay_count: 1, eat_count: 1, do_count: 0, being_checked: false });
    expect(list.items[0]).not.toHaveProperty('listings');
    const detail = packToPlace(stored([place]), 'laboni-beach', '2026-12-25');
    expect([detail.stays.length, detail.eats.length, detail.activities.length, detail.as_of]).toEqual([1, 1, 0, '2026-12-25']);
    expect(detail.destination_name_en).toBe("Cox's Bazar");
  });
  it('says so when the pack was built before places, and 404 for an unknown place', () => {
    expect(() => packToPlaces(stored(undefined), 'x')).toThrow(expect.objectContaining({ code: PLACES_NOT_IN_PACK }));
    expect(() => packToPlace(stored([place]), 'nope', 'x')).toThrow(expect.objectContaining({ code: 'NOT_FOUND' }));
  });
});

it('the place page names itself', () => {
  expect(routeTitle('/destinations/6f1c2a7e-1111-4222-8333-944444444444/places/laboni-beach', (_b, e) => e)).toBeNull();
});
