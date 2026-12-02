import { describe, expect, it } from 'vitest';
import { BoundaryCore, classifyRouteError, isChunkLoadError } from './RouteErrorBoundary';

describe('isChunkLoadError', () => {
  it('detects Chrome/Edge dynamic import failures', () => {
    expect(isChunkLoadError(new TypeError('Failed to fetch dynamically imported module: https://example.com/assets/ReviewsPage-abc.js'))).toBe(true);
  });

  it('detects Firefox dynamic import failures', () => {
    expect(isChunkLoadError(new TypeError('error loading dynamically imported module: https://example.com/assets/ReviewsPage-abc.js'))).toBe(true);
  });

  it('detects Safari dynamic import failures', () => {
    expect(isChunkLoadError(new TypeError('Importing a module script failed.'))).toBe(true);
  });

  it('detects Vite CSS preload and named ChunkLoadError failures', () => {
    expect(isChunkLoadError(new Error('Unable to preload CSS for /assets/x.css'))).toBe(true);
    const named = new Error('Loading chunk 42 failed.');
    named.name = 'ChunkLoadError';
    expect(isChunkLoadError(named)).toBe(true);
  });

  it('ignores non-chunk errors and non-objects', () => {
    expect(isChunkLoadError(new TypeError('Cannot read properties of undefined'))).toBe(false);
    expect(isChunkLoadError(new Error('Network request failed'))).toBe(false);
    expect(isChunkLoadError(null)).toBe(false);
    expect(isChunkLoadError('Failed to fetch dynamically imported module')).toBe(false);
  });
});

describe('classifyRouteError', () => {
  const chunkError = new TypeError('Failed to fetch dynamically imported module: /assets/page.js');
  const otherError = new Error('Unexpected render failure');

  it('returns offline-chunk when a chunk fails while offline', () => {
    expect(classifyRouteError(chunkError, false)).toBe('offline-chunk');
  });

  it('returns stale-chunk when a chunk fails while online', () => {
    expect(classifyRouteError(chunkError, true)).toBe('stale-chunk');
  });

  it('returns unexpected for non-chunk errors regardless of connection state', () => {
    expect(classifyRouteError(otherError, false)).toBe('unexpected');
    expect(classifyRouteError(otherError, true)).toBe('unexpected');
  });
});

describe('BoundaryCore', () => {
  it('captures a thrown error in getDerivedStateFromError', () => {
    const err = new Error('boom');
    expect(BoundaryCore.getDerivedStateFromError(err)).toEqual({ error: err });
  });
});
