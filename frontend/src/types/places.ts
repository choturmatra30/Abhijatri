import type { Provenance, PublicMedia } from './index';

/** Places inside a destination with their stays, food and activities (#266; Docs/api/API.md 5.28). */

export type PlaceType = 'beach' | 'nature' | 'waterfall' | 'river' | 'park' | 'heritage' | 'religious' | 'viewpoint' | 'museum' | 'town';
export type ListingKind = 'stay' | 'eat' | 'do';
export type PriceBand = 'budget' | 'mid' | 'premium';
export type PriceUnit = 'room_night' | 'person_meal' | 'person' | 'boat_trip' | 'vehicle_trip' | 'group';

export interface PlacePhoto {
  src: string;
  alt_bn: string;
  alt_en: string;
  credit: string;
  licence: string;
  source_url: string;
}

export interface VisitInfo {
  fee_min_bdt: number | null;
  fee_max_bdt: number | null;
  fee_note_bn: string | null;
  fee_note_en: string | null;
  hours_bn: string | null;
  hours_en: string | null;
  verified_on: string;
  refresh_due_on: string;
  source_ref: string;
  is_estimate: boolean;
}

export interface PlaceBase {
  id: string;
  destination_id: string;
  slug: string;
  place_type: PlaceType;
  name_bn: string;
  name_en: string;
  summary_bn: string;
  summary_en: string;
  latitude: number;
  longitude: number;
  visit_info: VisitInfo | null;
  photo: PlacePhoto | null;
  is_estimate: boolean;
  /** After this day the record reads "not recently verified", also offline. */
  refresh_due_on: string;
  provenance: Provenance;
}

export interface ListingPrice {
  min_bdt: number;
  max_bdt: number;
  unit: PriceUnit;
  verified_on: string;
  refresh_due_on: string;
  source_ref: string;
  is_estimate: boolean;
}

export interface PackListing {
  id: string;
  place_id: string;
  kind: ListingKind;
  name_bn: string;
  name_en: string;
  summary_bn: string;
  summary_en: string;
  price_band: PriceBand | null;
  price: ListingPrice | null;
  facilities: string[];
  phone: string | null;
  website: string | null;
  address_bn: string | null;
  address_en: string | null;
  latitude: number | null;
  longitude: number | null;
  distance_km: number | null;
  is_estimate: boolean;
  refresh_due_on: string;
  provenance: Provenance;
}

export interface Listing extends PackListing {
  /** Staff are looking at a "wrong info" report about it. Live state: never inside a pack. */
  being_checked: boolean;
}

export interface PlaceCard extends PlaceBase {
  stay_count: number;
  eat_count: number;
  do_count: number;
  /** Published reviews of this place (#268); 0 when read from an offline pack. */
  review_count: number;
  being_checked: boolean;
}

export interface PlaceList {
  destination_id: string;
  as_of: string;
  items: PlaceCard[];
}

export interface PlaceDetail extends PlaceCard {
  destination_name_bn: string;
  destination_name_en: string;
  as_of: string;
  stays: Listing[];
  eats: Listing[];
  activities: Listing[];
}

export interface PlaceRating {
  average: number | null;
  score: number | null;
  count: number;
}

/** The two audiences are never added together (Review.md 6). */
export interface PlaceReviewSummary {
  place_id: string;
  review_count: number;
  media_count: number;
  /** Verified Members; average and score stay null below `min_reviews_for_score`. */
  community_rating: PlaceRating;
  guest_feedback: PlaceRating;
  min_reviews_for_score: number;
}

export interface PlaceMediaPage {
  items: (PublicMedia & { review_id: string; published_at: string })[];
  next_cursor: string | null;
}

/** One place inside an offline pack, with all its listings. */
export interface PackPlace extends PlaceBase {
  listings: PackListing[];
}
