/** #264: every page has a non-empty description in the reader's language. */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { routeDescription } from './pageTitle';

const bn = (b: string) => b;
const en = (_b: string, e: string) => e;
const PATHS = [
  '/', '/guest', '/login', '/register', '/forgot-password', '/overview', '/privacy', '/terms', '/takedown', '/destinations',
  '/destinations/abc', '/destinations/abc/places/xyz', '/planner', '/offline-packs', '/trips', '/trips/1', '/trip-costs',
  '/ledgers', '/ledgers/new', '/ledgers/123/expenses', '/communities', '/communities/sajek', '/communities/posts/9',
  '/reviews', '/reviews/write', '/account/reviews/5/edit', '/tours', '/tours/find', '/t/ABC123', '/verify', '/verify/status',
  '/account/notifications', '/health', '/no-such-page', '/planner/',
];

describe('routeDescription (#264)', () => {
  it('gives every address a non-empty description in both languages', () => {
    for (const path of PATHS) {
      expect(routeDescription(path, bn).length, path).toBeGreaterThan(20);
      expect(routeDescription(path, en).length, path).toBeGreaterThan(20);
      expect(routeDescription(path, bn), path).not.toBe(routeDescription(path, en));
    }
  });

  it('describes the page where there is one, and the app elsewhere', () => {
    expect(routeDescription('/planner', en)).toMatch(/^Estimate a trip's cost/);
    expect(routeDescription('/destinations/abc', en)).toMatch(/^A destination guide/);
    expect(routeDescription('/ledgers/123/expenses', en)).toMatch(/shared spending/);
    expect(routeDescription('/no-such-page', en)).toMatch(/^A Bangla-first offline travel companion/);
  });

  it('index.html has a bilingual description and the Open Graph tags link previews read', () => {
    const html = readFileSync(resolve(__dirname, '../../index.html'), 'utf8');
    expect(html).toMatch(/<meta name="description" content="[^"]{60,}"/);
    for (const tag of ['og:title', 'og:description', 'og:image', 'og:type']) expect(html).toContain(`property="${tag}"`);
  });
});
