/** Staff Community calls against the contract (Docs/api/API.md 5.26, staff part). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  archiveStaffCommunity,
  createOpenCommunity,
  createPromotion,
  decideCommunityContent,
  decidePromotion,
  getCommunityQueue,
  listStaffCommunities,
  setCommunityModerators,
  setCsrfToken,
  transferCommunity,
} from './api';

type Call = [URL, RequestInit];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
let fetchMock: ReturnType<typeof vi.fn>;
const writes = () => (fetchMock.mock.calls as unknown as Call[]).filter(([url]) => !url.pathname.endsWith('/csrf'));
const header = (call: Call, name: string) => (call[1].headers as Record<string, string>)[name];

beforeEach(() => {
  setCsrfToken(null);
  fetchMock = vi.fn(async (url: URL) => (url.pathname.endsWith('/csrf') ? json({ csrf_token: 'c.1' }) : json({ items: [], next_cursor: null, reason_codes: {} })));
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

describe('staff community client', () => {
  it('reads the queue and the community list with filters and no CSRF token', async () => {
    await getCommunityQueue('AUTO_HIDDEN');
    await listStaffCommunities({ kind: 'PRIVATE', status: undefined, q: 'hik' });
    const [queue, list] = writes();
    expect(queue[0].pathname).toBe('/api/v1/admin/community/queue');
    expect(queue[0].searchParams.get('reason')).toBe('AUTO_HIDDEN');
    expect(list[0].pathname).toBe('/api/v1/admin/community/communities');
    expect([...list[0].searchParams.keys()].sort()).toEqual(['kind', 'q']);
    for (const call of writes()) {
      expect(call[1].method).toBe('GET');
      expect(header(call, 'X-CSRF-Token')).toBeUndefined();
    }
  });

  it('decides with the task lease, the version and an idempotency key', async () => {
    await decideCommunityContent('REPLY', 'r1', { decision: 'HIDE', reason_code: 'spam', expected_version: 3, task_id: 't1', lease_token: 'l1' }, 'k1');
    const [call] = writes();
    expect(call[0].pathname).toBe('/api/v1/admin/community/REPLY/r1/decisions');
    expect(call[1].method).toBe('POST');
    expect(header(call, 'X-CSRF-Token')).toBe('c.1');
    expect(header(call, 'Idempotency-Key')).toBe('k1');
    expect(JSON.parse(String(call[1].body))).toEqual({ decision: 'HIDE', reason_code: 'spam', expected_version: 3, task_id: 't1', lease_token: 'l1' });
  });

  it('manages communities and candidates on the documented paths and methods', async () => {
    const cases: [() => Promise<unknown>, string, string, unknown][] = [
      [() => createOpenCommunity({ kind: 'TOPIC', slug: 'solo-travel', name_en: 'Solo travel' }, 'k'), 'POST', '/api/v1/admin/community/communities', { kind: 'TOPIC', slug: 'solo-travel', name_en: 'Solo travel' }],
      [() => setCommunityModerators('c1', ['u1'], 2, 'k'), 'PUT', '/api/v1/admin/community/communities/c1/moderators', { moderator_user_ids: ['u1'], expected_version: 2 }],
      [() => transferCommunity('c1', 'u2', 2, 'k'), 'POST', '/api/v1/admin/community/communities/c1/owner-transfer', { new_owner_user_id: 'u2', expected_version: 2 }],
      [() => archiveStaffCommunity('c1', 2, 'inactive', 'k'), 'POST', '/api/v1/admin/community/communities/c1/archive', { expected_version: 2, reason_code: 'inactive' }],
      [() => createPromotion('p1', { target: 'PRICE_CANDIDATE' }, 'k'), 'POST', '/api/v1/admin/community/posts/p1/promotions', { target: 'PRICE_CANDIDATE' }],
      [() => decidePromotion('pr1', { decision: 'ACCEPTED', result_ref: 'advisory-42' }, 'k'), 'POST', '/api/v1/admin/community/promotions/pr1/decisions', { decision: 'ACCEPTED', result_ref: 'advisory-42' }],
    ];
    for (const [send, method, path, body] of cases) {
      fetchMock.mockClear();
      await send();
      const [call] = writes();
      expect(call[0].pathname, path).toBe(path);
      expect(call[1].method, path).toBe(method);
      expect(header(call, 'Idempotency-Key'), path).toBe('k');
      expect(JSON.parse(String(call[1].body)), path).toEqual(body);
    }
  });
});
