/** #292: the session check boot.js sends is used once, by the first check of the page load, while fresh. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { EARLY_SESSION_MAX_AGE_MS, takeEarlySession, type EarlySession } from './earlySession';

const guest = () => new Response(JSON.stringify({ authenticated: false }), { status: 200, headers: { 'Content-Type': 'application/json' } });

function plant(early: Partial<EarlySession> = {}) {
  const win = { __abjEarlySession: { at: 1_000, response: Promise.resolve(guest()), ...early } as EarlySession | undefined };
  vi.stubGlobal('window', win);
  return win;
}

beforeEach(() => vi.stubGlobal('document', { documentElement: { lang: 'bn' } }));
afterEach(() => vi.unstubAllGlobals());

describe('takeEarlySession (#292)', () => {
  it('gives the answer once, then nothing', () => {
    const win = plant();
    expect(takeEarlySession(1_500, '')).toBeInstanceOf(Promise);
    expect(win.__abjEarlySession).toBeUndefined();
    expect(takeEarlySession(1_600, '')).toBeUndefined();
  });

  it('refuses an old answer or an API on another address, and still clears it', () => {
    for (const [now, base] of [[1_000 + EARLY_SESSION_MAX_AGE_MS + 1, ''], [1_500, 'https://api.example']] as const) {
      const win = plant();
      expect(takeEarlySession(now, base)).toBeUndefined();
      expect(win.__abjEarlySession).toBeUndefined();
    }
  });
});
