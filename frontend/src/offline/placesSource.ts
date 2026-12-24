import { ApiError, SAVED_COPY } from '../api/client';
import { getPlace, getPlaces } from '../api/places';
import { failureKind } from '../components/common/StatusViews';
import type { ListingKind, PackPlace, PlaceCard, PlaceDetail, PlaceList } from '../types/places';
import { dhakaToday } from './advisoryState';
import type { StoredPack } from './db';
import { readPack } from './packStore';

/*
 * Places online and offline (#266 R7), by the rules of destinationSource.ts: the network first, the downloaded
 * pack without a connection. A pack built before places existed has no `places`; the screen then says so.
 */

/** The destination's pack is on this device but was built before places were added to packs. */
export const PLACES_NOT_IN_PACK = 'PLACES_NOT_IN_PACK';

export interface Loaded<T> {
  data: T;
  source: 'network' | 'pack';
}

const count = (place: PackPlace, kind: ListingKind) => place.listings.filter((item) => item.kind === kind).length;

function toCard({ listings: _listings, ...place }: PackPlace, full: PackPlace): PlaceCard {
  void _listings;
  return { ...place, stay_count: count(full, 'stay'), eat_count: count(full, 'eat'), do_count: count(full, 'do'), review_count: 0, being_checked: false };
}

export function packToPlaces(stored: StoredPack, today: string): PlaceList {
  const places = stored.pack.places;
  if (!places) throw new ApiError(0, PLACES_NOT_IN_PACK, '');
  return { destination_id: stored.pack.destination_id, as_of: today, items: places.map((place) => toCard(place, place)) };
}

export function packToPlace(stored: StoredPack, reference: string, today: string): PlaceDetail {
  const places = stored.pack.places;
  if (!places) throw new ApiError(0, PLACES_NOT_IN_PACK, '');
  const place = places.find((item) => item.slug === reference || item.id === reference);
  if (!place) throw new ApiError(404, 'NOT_FOUND', '');
  const of = (kind: ListingKind) => place.listings.filter((item) => item.kind === kind).map((item) => ({ ...item, being_checked: false }));
  return {
    ...toCard(place, place),
    destination_name_bn: stored.pack.destination.name_bn,
    destination_name_en: stored.pack.destination.name_en,
    as_of: today,
    stays: of('stay'),
    eats: of('eat'),
    activities: of('do'),
  };
}

async function load<T>(id: string, online: (refuseSavedCopy: boolean) => Promise<T>, fromPack: (stored: StoredPack) => T): Promise<Loaded<T>> {
  const read = await readPack(id);
  const stored = read.ok ? (read.value ?? null) : null;
  if (stored && typeof navigator !== 'undefined' && navigator.onLine === false) return { data: fromPack(stored), source: 'pack' };
  try {
    return { data: await online(stored !== null), source: 'network' };
  } catch (error) {
    const kind = failureKind(error);
    if (stored && ((error instanceof ApiError && error.code === SAVED_COPY) || kind === 'offline' || kind === 'timeout')) {
      return { data: fromPack(stored), source: 'pack' };
    }
    throw error;
  }
}

export const loadPlaces = (id: string, signal?: AbortSignal): Promise<Loaded<PlaceList>> =>
  load(id, (refuseSavedCopy) => getPlaces(id, { signal, refuseSavedCopy }), (stored) => packToPlaces(stored, dhakaToday()));

export const loadPlace = (id: string, reference: string, signal?: AbortSignal): Promise<Loaded<PlaceDetail>> =>
  load(id, (refuseSavedCopy) => getPlace(id, reference, { signal, refuseSavedCopy }), (stored) => packToPlace(stored, reference, dhakaToday()));
