/** Shared by the service worker (src/sw.ts) and the app, so both read and write the same caches. */
export const CACHE_VERSION = 'v1';
export const PUBLIC_API_CACHE = `abj-public-api-${CACHE_VERSION}`;
/** Self-hosted, licensed destination and place photos (`/images/...`), never user media (Decisions 2026-12-01). */
export const STATIC_IMAGE_CACHE = `abj-images-${CACHE_VERSION}`;
/** Map tiles the reader has viewed (never pre-downloaded: OSM tile usage policy; lib/mapTiles.ts). */
export const MAP_TILE_CACHE = `abj-map-tiles-${CACHE_VERSION}`;
/** A map tile address: `/{z}/{x}/{y}.png` on any tile server (the server is configurable). */
export const MAP_TILE_PATH = /^\/\d{1,2}\/\d{1,7}\/\d{1,7}\.png$/;
/** Viewed tiles are kept 30 days: above the policy's 7-day floor, and past the 7-day pack age. */
export const MAP_TILE_MAX_AGE_SECONDS = 30 * 24 * 60 * 60;
/**
 * Added by the service worker to a destination or review answer it served from its saved-copy cache
 * because the network failed or stalled. The app then prefers a downloaded pack, which is the newer,
 * user-chosen copy (Offline-Frontend-Guideline 10 "the pack wins"; Handoff F2).
 */
export const SAVED_COPY_HEADER = 'X-Abhijatri-Saved-Copy';
/** PF 18.4 default maximum age for saved destination content until the Step 8 decision. */
export const MAX_OFFLINE_AGE_MS = 7 * 24 * 60 * 60 * 1000;
