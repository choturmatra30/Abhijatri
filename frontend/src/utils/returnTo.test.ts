import { describe, expect, it } from 'vitest';
import { carriedState, returnTarget, safeReturnPath } from './returnTo';

describe('post sign-in return path (M1-10)', () => {
  it('prefers the page the person came from, then ?next=, then the dashboard', () => {
    expect(returnTarget({ from: '/destinations/abc?tab=x' }, '?next=/tours')).toBe('/destinations/abc?tab=x');
    expect(returnTarget(null, '?next=%2Faccount%2Freviews')).toBe('/account/reviews');
    expect(returnTarget(undefined, '')).toBe('/overview');
  });

  it('never returns to a sign-in or account page (the "Please wait…" loop)', () => {
    for (const page of ['/login', '/login?x=1', '/register', '/forgot-password', '/reset-password', '/verify-email', '/guest', '/']) {
      expect(safeReturnPath(page)).toBeNull();
    }
    expect(returnTarget({ from: '/login' }, '')).toBe('/overview');
  });

  it('accepts only paths on this site', () => {
    for (const bad of ['https://evil.example/', '//evil.example', '/\\evil.example', 'overview', '', 42]) {
      expect(safeReturnPath(bad)).toBeNull();
    }
  });

  it('hands a safe return path on to the next account page', () => {
    expect(carriedState({ from: '/tours' })).toEqual({ from: '/tours' });
    expect(carriedState({ from: '/login' })).toBeUndefined();
    expect(carriedState(null)).toBeUndefined();
  });
});
