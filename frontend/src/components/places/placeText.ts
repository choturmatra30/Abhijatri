import type { Language } from '../../types';
import type { ListingPrice, PlaceType, PriceBand, PriceUnit, VisitInfo } from '../../types/places';
import { formatNumber } from '../../utils/format';
import { formatTaka } from '../../utils/planner';

type Pair = [bn: string, en: string];

export const PLACE_TYPE: Record<PlaceType, Pair> = {
  beach: ['সৈকত', 'Beach'],
  nature: ['প্রকৃতি', 'Nature'],
  waterfall: ['ঝরনা', 'Waterfall'],
  river: ['নদী', 'River'],
  park: ['উদ্যান', 'Park'],
  heritage: ['ঐতিহ্য', 'Heritage'],
  religious: ['ধর্মীয় স্থান', 'Religious site'],
  viewpoint: ['দর্শনীয় পথ', 'Scenic road or viewpoint'],
  museum: ['জাদুঘর', 'Museum'],
  town: ['শহর', 'Town'],
};

export const PRICE_BAND: Record<PriceBand, Pair> = {
  budget: ['সাশ্রয়ী', 'Budget'],
  mid: ['মাঝারি', 'Mid-range'],
  premium: ['প্রিমিয়াম', 'Premium'],
};

const PRICE_UNIT: Record<PriceUnit, Pair> = {
  room_night: ['প্রতি রাত', 'a night'],
  person_meal: ['জনপ্রতি এক বেলা', 'a person for a meal'],
  person: ['জনপ্রতি', 'a person'],
  boat_trip: ['প্রতি নৌকা', 'a boat trip'],
  vehicle_trip: ['পুরো গাড়ি', 'for the whole vehicle'],
  group: ['প্রতি দল', 'a group'],
};

const FACILITY: Record<string, Pair> = {
  ac: ['এসি', 'Air conditioning'],
  breakfast: ['সকালের নাশতা', 'Breakfast'],
  hot_water: ['গরম পানি', 'Hot water'],
  parking: ['পার্কিং', 'Parking'],
  pool: ['সুইমিং পুল', 'Pool'],
  restaurant: ['রেস্তোরাঁ', 'Restaurant'],
  room_service: ['রুম সার্ভিস', 'Room service'],
  spa: ['স্পা', 'Spa'],
  tv: ['টিভি', 'TV'],
  water_park: ['ওয়াটার পার্ক', 'Water park'],
  wifi: ['ওয়াই-ফাই', 'Wi-Fi'],
};

const say = (pair: Pair, language: Language) => (language === 'bn' ? pair[0] : pair[1]);

/** A facility this app does not know yet is left out rather than shown as a code. */
export const facilityNames = (codes: string[], language: Language): string[] =>
  codes.flatMap((code) => (FACILITY[code] ? [say(FACILITY[code], language)] : []));

/** "৳4,200–7,500", or one amount when both ends are the same. */
export function takaRange(min: number, max: number, language: Language): string {
  const number = (value: number) => formatNumber(value, language);
  return min === max ? formatTaka(min, number) : `${formatTaka(min, number)}–${number(max)}`;
}

export const priceText = (price: ListingPrice, language: Language): string =>
  `${takaRange(price.min_bdt, price.max_bdt, language)} ${say(PRICE_UNIT[price.unit], language)}`;

export function feeText(visit: VisitInfo, language: Language): string | null {
  if (visit.fee_min_bdt === null || visit.fee_max_bdt === null) return null;
  if (visit.fee_max_bdt === 0) return language === 'bn' ? 'বিনামূল্যে' : 'Free';
  return takaRange(visit.fee_min_bdt, visit.fee_max_bdt, language);
}

/** The one refresh rule (#266 R3), used online and offline: after its refresh day a fact is not recently verified. */
export const needsRecheck = (refreshDueOn: string, today: string): boolean => today > refreshDueOn;

const LICENCE_URL: Record<string, string> = { CC0: 'https://creativecommons.org/publicdomain/zero/1.0/' };

/** The licence page for "CC BY-SA 4.0" and its like; null for the team's own photos. */
export function licenceUrl(licence: string): string | null {
  if (LICENCE_URL[licence]) return LICENCE_URL[licence];
  const match = /^CC (BY(?:-SA)?) ([0-9.]+)$/.exec(licence);
  return match ? `https://creativecommons.org/licenses/${match[1].toLowerCase()}/${match[2]}/` : null;
}
