import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiRequest } from '../api/client';
import { SAVED_COPY_HEADER } from './cacheNames';
import {
  getServerReachability,
  onServerRecovered,
  reportServerReachable,
  reportServerUnreachable,
  resetServerReachability,
} from './serverReachability';

beforeEach(() => {
  resetServerReachability();
  vi.stubGlobal('document', { documentElement: { lang: 'en' } });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('serverReachability', () => {
  it('starts unknown and does not fire recovery on initial reachable answer', () => {
    const recovered = vi.fn();
    onServerRecovered(recovered);

    expect(getServerReachability()).toBe('unknown');
    reportServerReachable();
    expect(getServerReachability()).toBe('reachable');
    expect(recovered).not.toHaveBeenCalled();
  });

  it('fires onServerRecovered once when recovering from unreachable', () => {
    const recovered = vi.fn();
    const unsub = onServerRecovered(recovered);

    reportServerUnreachable();
    expect(getServerReachability()).toBe('unreachable');

    reportServerReachable();
    reportServerReachable();
    expect(getServerReachability()).toBe('reachable');
    expect(recovered).toHaveBeenCalledTimes(1);

    unsub();
    reportServerUnreachable();
    reportServerReachable();
    expect(recovered).toHaveBeenCalledTimes(1);
  });
});

describe('apiRequest reachability integration', () => {
  it('marks unreachable on network error and recovers on subsequent live 200', async () => {
    const recovered = vi.fn();
    onServerRecovered(recovered);

    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))));
    await expect(apiRequest('/api/v1/destinations')).rejects.toMatchObject({ code: 'NETWORK_ERROR' });
    expect(getServerReachability()).toBe('unreachable');
    expect(recovered).not.toHaveBeenCalled();

    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200 })));
    await apiRequest('/api/v1/destinations');
    expect(getServerReachability()).toBe('reachable');
    expect(recovered).toHaveBeenCalledTimes(1);
  });

  it('marks unreachable on 503 and does not recover on a service-worker saved copy', async () => {
    const recovered = vi.fn();
    onServerRecovered(recovered);

    vi.stubGlobal('fetch', vi.fn(async () => new Response(null, { status: 503 })));
    await expect(apiRequest('/api/v1/destinations')).rejects.toMatchObject({ status: 503 });
    expect(getServerReachability()).toBe('unreachable');

    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ ok: true }), { status: 200, headers: { [SAVED_COPY_HEADER]: '1' } })),
    );
    await apiRequest('/api/v1/destinations');
    expect(getServerReachability()).toBe('unreachable');
    expect(recovered).not.toHaveBeenCalled();
  });
});
