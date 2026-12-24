import { destinationImage } from '../data/destinationImages';
import { placeImage } from '../data/placeImages';
import type { GuideItem } from '../types';
import type { PackPlace } from '../types/places';
import { STATIC_IMAGE_CACHE } from './cacheNames';

/*
 * The licensed photos of a destination saved as an offline pack (Decisions 2026-12-01). The service worker
 * caches every /images/ photo the reader views (sw.ts route 4); this also stores the ones not seen yet, so
 * a saved destination shows its heading photo and every "Places to see" photo in airplane mode.
 * Only self-hosted /images/ files: never review media, never another site's images.
 */

/** Heading photo (both sizes: the browser picks one by screen width) and the place photos. */
export function offlineImageUrls(
  destinationNameEn: string,
  guideItems: Pick<GuideItem, 'title_en'>[],
  places: Pick<PackPlace, 'photo'>[] = [],
): string[] {
  const urls = new Set<string>();
  const heading = destinationImage(destinationNameEn);
  if (heading) {
    urls.add(heading.srcSmall);
    urls.add(heading.src);
  }
  for (const item of guideItems) {
    const image = placeImage(item.title_en);
    if (image) urls.add(image.src);
  }
  for (const place of places) if (place.photo) urls.add(place.photo.src);
  return [...urls].filter((url) => url.startsWith('/images/'));
}

function cacheStorage(): CacheStorage | null {
  return typeof caches === 'undefined' ? null : caches;
}

/** Stores the photos that are not stored yet. A failure only means the photo shows online only. */
export async function saveImagesForOffline(urls: string[]): Promise<number> {
  const storage = cacheStorage();
  if (!storage || urls.length === 0) return 0;
  let saved = 0;
  try {
    const cache = await storage.open(STATIC_IMAGE_CACHE);
    for (const url of urls) {
      if (await cache.match(url)) continue;
      try {
        const response = await fetch(url, { credentials: 'omit' });
        if (response.ok) {
          await cache.put(url, response);
          saved += 1;
        }
      } catch {
        // Offline or a quota error: keep going; the pack itself is already stored.
      }
    }
  } catch {
    // Cache storage unavailable (private window, blocked site data).
  }
  return saved;
}

/**
 * #299: which of these photos are not in the photo cache (never saved, a failed download, or evicted). Read from the
 * cache itself, so it stays true after a restart. No cache storage: nothing can be saved, so nothing is reported.
 */
export async function missingImages(urls: string[]): Promise<string[]> {
  const storage = cacheStorage();
  if (!storage || urls.length === 0) return [];
  try {
    const cache = await storage.open(STATIC_IMAGE_CACHE);
    const found = await Promise.all(urls.map(async (url) => Boolean(await cache.match(url))));
    return urls.filter((_, index) => !found[index]);
  } catch {
    return [];
  }
}

/** Frees the space of a removed pack's photos; they come back when viewed online again. */
export async function forgetImages(urls: string[]): Promise<void> {
  const storage = cacheStorage();
  if (!storage || urls.length === 0) return;
  try {
    const cache = await storage.open(STATIC_IMAGE_CACHE);
    await Promise.all(urls.map((url) => cache.delete(url)));
  } catch {
    // Nothing to free.
  }
}
