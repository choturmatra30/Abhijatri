/** #322: the reminder shows once per sign-in, on the page signing in returned to. */
import { describe, expect, it } from 'vitest';
import { markSignedIn, takeLanding } from './signInLanding';

describe('takeLanding', () => {
  it('names the landing page once per sign-in', () => {
    expect(takeLanding('/tours')).toBeNull();
    markSignedIn();
    expect(takeLanding('/tours')).toBe('/tours');
    expect(takeLanding('/community')).toBeNull();
  });
  it('leaves Overview and the form itself alone, and does not wait for the next page', () => {
    for (const path of ['/overview', '/overview/', '/verify']) {
      markSignedIn();
      expect(takeLanding(path)).toBeNull();
      expect(takeLanding('/tours')).toBeNull();
    }
  });
});
