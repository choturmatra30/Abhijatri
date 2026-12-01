import { describe, expect, it } from 'vitest';
import { offlineImageUrls } from './offlineImages';
import { MAP_TILE_PATH } from './cacheNames';

describe('offlineImageUrls', () => {
  it('lists the heading photo in both sizes and every place photo, once each', () => {
    const urls = offlineImageUrls('Bandarban', [
      { title_en: 'Nilgiri' },
      { title_en: 'Boga Lake' },
      { title_en: 'Nilgiri' },
      { title_en: 'Getting there' },
    ]);
    expect(urls).toEqual([
      '/images/destinations/bandarban-480.webp',
      '/images/destinations/bandarban.webp',
      '/images/places/nilgiri.webp',
      '/images/places/boga-lake.webp',
    ]);
  });

  it('is empty for a destination without photos', () => {
    expect(offlineImageUrls('Nowhere', [{ title_en: 'Getting there' }])).toEqual([]);
  });

  it('only ever names self-hosted /images/ files', () => {
    const urls = offlineImageUrls("Cox's Bazar", [{ title_en: 'Seafood' }, { title_en: 'Inani beach' }]);
    expect(urls.every((url) => url.startsWith('/images/'))).toBe(true);
  });
});

describe('MAP_TILE_PATH', () => {
  it('matches map tile addresses only', () => {
    expect(MAP_TILE_PATH.test('/12/3082/1793.png')).toBe(true);
    expect(MAP_TILE_PATH.test('/0/0/0.png')).toBe(true);
    expect(MAP_TILE_PATH.test('/images/places/nilgiri.webp')).toBe(false);
    expect(MAP_TILE_PATH.test('/api/v1/destinations')).toBe(false);
    expect(MAP_TILE_PATH.test('/12/3082/1793.jpg')).toBe(false);
  });
});
