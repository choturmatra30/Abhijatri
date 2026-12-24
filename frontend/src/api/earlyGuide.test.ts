/** #233: the early guide request (boot.js) is used once, for the right guide, while fresh. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, NETWORK_ERROR, apiRequest } from './client';
import { EARLY_GUIDE_MAX_AGE_MS, takeEarlyGuide, type EarlyGuide } from './earlyGuide';

const ID = '3f2b8c1e-9d4a-4b7e-8f21-0000000000a1';
const profile = { id: ID, name_bn: 'সাজেক', name_en: 'Sajek' };
const ok = () => new Response(JSON.stringify(profile), { status: 200, headers: { 'Content-Type': 'application/json' } });

function plant(early: Partial<EarlyGuide> = {}) {
  const win = { __abjEarlyGuide: { id: ID, at: 1_000, response: Promise.resolve(ok()), ...early } as EarlyGuide | undefined };
  vi.stubGlobal('window', win);
  return win;
}

beforeEach(() => vi.stubGlobal('document', { documentElement: { lang: 'bn' } }));
afterEach(() => vi.unstubAllGlobals());

describe('takeEarlyGuide', () => {
  it('gives the answer for the same guide once, then nothing', () => {
    const win = plant();
    expect(takeEarlyGuide(ID, 1_500, '')).toBeInstanceOf(Promise);
    expect(win.__abjEarlyGuide).toBeUndefined();
    expect(takeEarlyGuide(ID, 1_600, '')).toBeUndefined();
  });

  it('refuses another guide, an old answer, or an API on another address, and still clears it', () => {
    for (const [id, now, base] of [['other-id', 1_500, ''], [ID, 1_000 + EARLY_GUIDE_MAX_AGE_MS + 1, ''], [ID, 1_500, 'https://api.example']] as const) {
      const win = plant();
      expect(takeEarlyGuide(id, now, base)).toBeUndefined();
      expect(win.__abjEarlyGuide).toBeUndefined();
    }
  });

  it('does nothing when boot.js sent nothing', () => {
    vi.stubGlobal('window', {});
    expect(takeEarlyGuide(ID, 1_500, '')).toBeUndefined();
  });
});

describe('apiRequest with an early answer', () => {
  it('uses it instead of sending the request again', async () => {
    const fetch = vi.fn(async () => ok());
    vi.stubGlobal('fetch', fetch);
    await expect(apiRequest(`/api/v1/destinations/${ID}`, { prefetched: Promise.resolve(ok()) })).resolves.toEqual(profile);
    expect(fetch).not.toHaveBeenCalled();
  });

  it('sends the request itself when the early one never reached the server', async () => {
    const fetch = vi.fn(async () => ok());
    vi.stubGlobal('fetch', fetch);
    await expect(apiRequest(`/api/v1/destinations/${ID}`, { prefetched: Promise.reject(new TypeError('Failed to fetch')) })).resolves.toEqual(profile);
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it('reports a server error in the early answer like any other (no second request)', async () => {
    const fetch = vi.fn(async () => ok());
    vi.stubGlobal('fetch', fetch);
    const failed = new Response(JSON.stringify({ error: { code: 'NOT_FOUND', message: 'x', request_id: 'r', field_errors: [] } }), { status: 404 });
    await expect(apiRequest(`/api/v1/destinations/${ID}`, { prefetched: Promise.resolve(failed) })).rejects.toMatchObject({ status: 404, code: 'NOT_FOUND' });
    expect(fetch).not.toHaveBeenCalled();
  });

  it('stops waiting when the page goes away', async () => {
    vi.stubGlobal('fetch', vi.fn());
    const leave = new AbortController();
    const pending = apiRequest(`/api/v1/destinations/${ID}`, { prefetched: new Promise<Response>(() => undefined), signal: leave.signal });
    leave.abort();
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' });
  });

  it('turns a failed fallback into the usual network error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('offline'); }));
    const error = await apiRequest(`/api/v1/destinations/${ID}`, { prefetched: Promise.reject(new TypeError('offline')) }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe(NETWORK_ERROR);
  });
});
