import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { allPlaceImages, placeImage } from './placeImages';

const publicDir = fileURLToPath(new URL('../../public', import.meta.url));
const credits = readFileSync(fileURLToPath(new URL('../../../Docs/Frontend/Image-Credits.md', import.meta.url)), 'utf8');

/** The slides of the five seeded destinations (attractions and food), 1 Dec 2026. */
const SEEDED_SLIDES = [
  'Nilachal', 'Nilgiri', 'Boga Lake', 'Keokradong', 'Nafakhum Falls',
  'Laboni beach', 'Sugandha beach', 'Kolatoli beach', 'Marine Drive', 'Himchari National Park', 'Inani beach', 'Seafood',
  'Ruilui Para', 'Konglak Para',
  'Karamjal', 'Kotka', 'Kochikhali', 'Hiron Point',
  'Ratargul Swamp Forest', 'Jaflong', 'Shatkora curry',
];

describe('place photos', () => {
  it('cover every seeded slide', () => {
    for (const title of SEEDED_SLIDES) expect(placeImage(title), title).toBeDefined();
  });

  it('are self-hosted WebP files that exist', () => {
    for (const [title, image] of allPlaceImages()) {
      expect(image.src, title).toMatch(/^\/images\/places\/[a-z-]+\.webp$/);
      expect(existsSync(publicDir + image.src), image.src).toBe(true);
      expect(image.width).toBe(640);
    }
  });

  it('carry a complete open licence record, also listed in Docs/Image-Credits.md', () => {
    for (const [title, { credit, src }] of allPlaceImages()) {
      expect(credit.author.trim(), title).not.toBe('');
      expect(credit.licence, title).toMatch(/^(CC BY(-SA)? [0-9.]+|CC0)$/);
      expect(credit.licenceUrl, title).toMatch(/^https:\/\/creativecommons\.org\//);
      expect(credit.source, title).toMatch(/^https:\/\/commons\.wikimedia\.org\/wiki\/File:/);
      expect(credits, title).toContain(src.split('/').pop());
    }
  });

  it('returns nothing for an entry without a photo', () => {
    expect(placeImage('Getting there')).toBeUndefined();
  });
});
