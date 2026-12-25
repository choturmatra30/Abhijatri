/** #262: the early planner destination list (boot.js) is used once, while fresh, and only on the app's own address. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { EARLY_PLANNER_MAX_AGE_MS, takeEarlyPlanner, type EarlyPlanner } from './earlyPlanner';

const ok = () => new Response(JSON.stringify({ items: [] }), { status: 200, headers: { 'Content-Type': 'application/json' } });

function plant(early: Partial<EarlyPlanner> = {}) {
  const win = { __abjEarlyPlanner: { at: 1_000, response: Promise.resolve(ok()), ...early } as EarlyPlanner | undefined };
  vi.stubGlobal('window', win);
  return win;
}

afterEach(() => vi.unstubAllGlobals());

describe('takeEarlyPlanner', () => {
  it('gives the answer once, then nothing', () => {
    const win = plant();
    expect(takeEarlyPlanner(1_500, '')).toBeInstanceOf(Promise);
    expect(win.__abjEarlyPlanner).toBeUndefined();
    expect(takeEarlyPlanner(1_600, '')).toBeUndefined();
  });

  it('refuses an old answer or an API on another address, and still clears it', () => {
    for (const [now, base] of [[1_000 + EARLY_PLANNER_MAX_AGE_MS + 1, ''], [1_500, 'https://api.example']] as const) {
      const win = plant();
      expect(takeEarlyPlanner(now, base)).toBeUndefined();
      expect(win.__abjEarlyPlanner).toBeUndefined();
    }
  });

  it('does nothing when boot.js sent nothing', () => {
    vi.stubGlobal('window', {});
    expect(takeEarlyPlanner(1_500, '')).toBeUndefined();
  });
});
