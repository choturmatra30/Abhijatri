/** #295: the open ledgers boot.js asks for are used once, by the list of the same member, while fresh. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { EARLY_LEDGERS_MAX_AGE_MS, takeEarlyLedgers, type EarlyLedgers } from './earlyLedgers';

const list = () => new Response(JSON.stringify({ items: [], next: null, open_count: 0, open_limit: 20 }), { status: 200 });

function plant(answer: EarlyLedgers['answer'], at = 1_000) {
  const win = { __abjEarlyLedgers: { at, answer } as EarlyLedgers | undefined };
  vi.stubGlobal('window', win);
  return win;
}

afterEach(() => vi.unstubAllGlobals());

describe('takeEarlyLedgers (#295)', () => {
  it('gives the answer to the member it was asked for, once', async () => {
    const response = list();
    const win = plant(Promise.resolve({ userId: 'u1', response: Promise.resolve(response) }));
    const taken = takeEarlyLedgers('u1', 1_500, '');
    expect(win.__abjEarlyLedgers).toBeUndefined();
    await expect(taken).resolves.toBe(response);
    expect(takeEarlyLedgers('u1', 1_600, '')).toBeUndefined();
  });

  it("never gives another member's list: it rejects, so the list is asked for again", async () => {
    plant(Promise.resolve({ userId: 'u1', response: Promise.resolve(list()) }));
    await expect(takeEarlyLedgers('u2', 1_500, '')).rejects.toThrow();
  });

  it('rejects when the early session was not a member (nothing was asked for)', async () => {
    plant(Promise.resolve(null));
    await expect(takeEarlyLedgers('u1', 1_500, '')).rejects.toThrow();
  });

  it('refuses an old answer or an API on another address, and still clears it', () => {
    for (const [now, base] of [[1_000 + EARLY_LEDGERS_MAX_AGE_MS + 1, ''], [1_500, 'https://api.example']] as const) {
      const win = plant(Promise.resolve({ userId: 'u1', response: Promise.resolve(list()) }));
      expect(takeEarlyLedgers('u1', now, base)).toBeUndefined();
      expect(win.__abjEarlyLedgers).toBeUndefined();
    }
  });

  it('gives nothing when boot.js asked for nothing (another page, or no fetch)', () => {
    vi.stubGlobal('window', {});
    expect(takeEarlyLedgers('u1', 1_500, '')).toBeUndefined();
  });
});
