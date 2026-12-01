/**
 * Map tiles: OpenStreetMap's standard raster tiles, free and keyless.
 *
 * The OSM Foundation tile usage policy (operations.osmfoundation.org/policies/tiles, read 1 Dec 2026)
 * shapes everything here and in the service worker (src/sw.ts):
 * - the URL must be exactly `https://tile.openstreetmap.org/{z}/{x}/{y}.png` (no a/b/c subdomains);
 * - the attribution must stay visible on the map;
 * - tiles the reader has viewed may be cached, for at least 7 days when the cache cannot read the
 *   HTTP headers (a service worker cache cannot), so viewed areas keep working offline;
 * - pre-downloading an area for offline use ("save this map") is NOT allowed and gets blocked, so the
 *   app never fetches a tile the reader is not looking at.
 * The policy also asks for the URL to be configurable, hence `VITE_MAP_TILE_URL`.
 */
export const MAP_TILE_URL: string = import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';

/** The tile server's origin, for the service worker's cache route. */
export const MAP_TILE_ORIGIN: string = new URL(MAP_TILE_URL.replace(/\{[a-z]\}/g, '0')).origin;

export const MAP_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors';

/** The policy asks map users to offer a way to report mistakes in the map data. */
export const MAP_REPORT_URL = 'https://www.openstreetmap.org/fixthemap';

/** OpenStreetMap's own page for a point, with a marker, for "Open larger map". */
export function openStreetMapUrl(latitude: number, longitude: number, zoom = 13): string {
  const lat = latitude.toFixed(5);
  const lng = longitude.toFixed(5);
  return `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=${zoom}/${lat}/${lng}`;
}
