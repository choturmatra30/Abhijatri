/** #292: only the first session check of a page load takes boot.js's answer; later checks ask the server. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const guest = () => new Response(JSON.stringify({ authenticated: false }), { status: 200, headers: { 'Content-Type': 'application/json' } });
const take = vi.fn(() => Promise.resolve(guest()));
vi.mock('./earlySession', () => ({ takeEarlySession: () => take() }));

const { getSession } = await import('./auth');

beforeEach(() => {
  take.mockClear();
  vi.stubGlobal('document', { documentElement: { lang: 'bn' } });
});
afterEach(() => vi.unstubAllGlobals());

describe('getSession and the early answer (#292)', () => {
  it('the first check uses it instead of asking again', async () => {
    const fetch = vi.fn(async () => guest());
    vi.stubGlobal('fetch', fetch);
    await expect(getSession({ early: true })).resolves.toEqual({ authenticated: false });
    expect(take).toHaveBeenCalledTimes(1);
    expect(fetch).not.toHaveBeenCalled();
  });

  it('a later check (refresh, after sign-in) never takes it and asks the server', async () => {
    const fetch = vi.fn(async () => guest());
    vi.stubGlobal('fetch', fetch);
    await getSession();
    expect(take).not.toHaveBeenCalled();
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
