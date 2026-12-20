/** The Community client against the API contract (Docs/api/API.md 5.26 and 5.27; Community-Frontend 12.1). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { forgetCsrfToken } from './auth';
import { ApiError } from './client';
import * as api from './community';

type Call = [string, RequestInit];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
let fetchMock: ReturnType<typeof vi.fn>;
const calls = () => (fetchMock.mock.calls as unknown as Call[]).filter((c) => !c[0].endsWith('/auth/csrf'));
const header = (call: Call, name: string) => (call[1].headers as Record<string, string> | undefined)?.[name];
const KEY = '3f2a1c0e-1111-4222-8333-444455556666';
const TOKEN = 'Ab_cd-EF0123456789abcdefGHIJKLMNOPQRSTUVWXy';

beforeEach(() => {
  forgetCsrfToken();
  vi.stubGlobal('document', { documentElement: { lang: 'en' } });
  fetchMock = vi.fn(async (url: string) => (url.endsWith('/csrf') ? json({ csrf_token: 'csrf.1' }) : json({ items: [], next_cursor: null })));
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

describe('reads', () => {
  it('send the session cookie, no CSRF token, and only the filters given', async () => {
    await api.listCommunities({ kind: 'TOPIC', mine: false, q: 'sajek', after: null, limit: 20 });
    await api.listPosts('p-abc', { kind: null, after: 'CUR' });
    await api.getQueue('p-abc', 'REPORTED', null);
    const [list, feed, queue] = calls();
    expect(list[0]).toMatch(/\/api\/v1\/communities\?kind=TOPIC&q=sajek&limit=20$/);
    expect(feed[0]).toMatch(/\/api\/v1\/communities\/p-abc\/posts\?after=CUR$/);
    expect(queue[0]).toMatch(/\/api\/v1\/communities\/p-abc\/moderation\/queue\?reason=REPORTED$/);
    for (const call of calls()) {
      expect(call[1].method).toBe('GET');
      expect(call[1].credentials).toBe('include');
      expect(header(call, 'X-CSRF-Token')).toBeUndefined();
    }
  });

  it('escape ids in paths', async () => {
    await api.getPost('a/b');
    expect(calls()[0][0]).toContain('/api/v1/community-posts/a%2Fb');
  });
});

describe('writes', () => {
  it('carry CSRF, the idempotency key and a JSON body on the documented path and method', async () => {
    const cases: [() => Promise<unknown>, string, string, unknown][] = [
      [() => api.createCommunity({ name_en: 'Hikers' }, KEY), 'POST', '/api/v1/communities', { name_en: 'Hikers' }],
      [() => api.joinCommunity('sajek', KEY), 'POST', '/api/v1/communities/sajek/membership', {}],
      [() => api.leaveCommunity('sajek', KEY), 'POST', '/api/v1/communities/sajek/membership/leave', {}],
      [() => api.editPendingPost('p1', { expected_version: 2, title: 'T' }, KEY), 'PATCH', '/api/v1/community-posts/p1/pending', { expected_version: 2, title: 'T' }],
      [() => api.withdrawPost('p1', 3, KEY), 'POST', '/api/v1/community-posts/p1/withdraw', { expected_version: 3 }],
      [() => api.setAcceptedReply('p1', null, 4, KEY), 'PUT', '/api/v1/community-posts/p1/accepted-reply', { reply_id: null, expected_version: 4 }],
      [() => api.createReply('p1', { body: 'Thanks', client_id: 'c' }, KEY), 'POST', '/api/v1/community-posts/p1/replies', { body: 'Thanks', client_id: 'c' }],
      [() => api.withdrawReply('r1', 1, KEY), 'POST', '/api/v1/community-replies/r1/withdraw', { expected_version: 1 }],
      [() => api.reportContent({ target_kind: 'REPLY', target_id: 'r1', reason: 'privacy' }, KEY), 'POST', '/api/v1/community-reports', { target_kind: 'REPLY', target_id: 'r1', reason: 'privacy' }],
      [() => api.blockPerson('u1', KEY), 'POST', '/api/v1/community-blocks', { user_id: 'u1' }],
      [() => api.unblockPerson('u1', KEY), 'POST', '/api/v1/community-blocks/u1/remove', {}],
      [() => api.acceptInvitation('i1', KEY), 'POST', '/api/v1/community-invitations/i1/accept', {}],
      [() => api.declineInvitation('i1', KEY), 'POST', '/api/v1/community-invitations/i1/decline', {}],
      [() => api.revokeInvitation('i1', KEY), 'POST', '/api/v1/community-invitations/i1/revoke', {}],
      [() => api.invite('p-abc', 'u2', KEY), 'POST', '/api/v1/communities/p-abc/invitations', { invitee_user_id: 'u2' }],
      [() => api.withdrawJoinRequest('j1', KEY), 'POST', '/api/v1/community-join-requests/j1/withdraw', {}],
      [() => api.decideJoinRequest('j1', { decision: 'APPROVE_JOIN', reason_code: 'known' }, KEY), 'POST', '/api/v1/community-join-requests/j1/decisions', { decision: 'APPROVE_JOIN', reason_code: 'known' }],
      [() => api.decide('p-abc', 'POST', 'p1', { decision: 'HIDE', reason_code: 'spam', expected_version: 2 }, KEY), 'POST', '/api/v1/communities/p-abc/moderation/POST/p1/decisions', { decision: 'HIDE', reason_code: 'spam', expected_version: 2 }],
      [() => api.setModerators('p-abc', ['u2'], 5, KEY), 'PUT', '/api/v1/communities/p-abc/moderators', { moderator_user_ids: ['u2'], expected_version: 5 }],
      [() => api.transferOwnership('p-abc', 'u2', 5, KEY), 'POST', '/api/v1/communities/p-abc/owner-transfer', { new_owner_user_id: 'u2', expected_version: 5 }],
      [() => api.archiveCommunity('p-abc', 5, 'inactive', KEY), 'POST', '/api/v1/communities/p-abc/archive', { expected_version: 5, reason_code: 'inactive' }],
      [() => api.completePhoto('p1', 'm1', KEY), 'POST', '/api/v1/community-posts/p1/media/m1/complete', {}],
    ];
    for (const [send, method, path, body] of cases) {
      fetchMock.mockClear();
      await send();
      const call = calls()[0];
      expect(call[0], path).toMatch(new RegExp(`${path.replace(/[/?]/g, (c) => `\\${c}`)}$`));
      expect(call[1].method, path).toBe(method);
      expect(call[1].credentials, path).toBe('include');
      expect(header(call, 'X-CSRF-Token'), path).toBe('csrf.1');
      expect(header(call, 'Idempotency-Key'), path).toBe(KEY);
      expect(JSON.parse(String(call[1].body)), path).toEqual(body);
    }
  });

  it('send the share token in the body only, never in a URL', async () => {
    await api.requestToJoin('p-abcde12345', TOKEN, 'hello', KEY);
    const call = calls()[0];
    expect(call[0]).not.toContain(TOKEN);
    expect(call[0]).toMatch(/\/api\/v1\/communities\/p-abcde12345\/join-requests$/);
    expect(JSON.parse(String(call[1].body))).toEqual({ share_token: TOKEN, message: 'hello' });
    for (const c of fetchMock.mock.calls as unknown as Call[]) expect(c[0]).not.toContain(TOKEN);
  });

  it('surface server refusals as ApiError with the code', async () => {
    fetchMock = vi.fn(async (url: string) => (url.endsWith('/csrf') ? json({ csrf_token: 'csrf.1' }) : json({ error: { code: 'VERIFICATION_REQUIRED', message: 'no', request_id: 'r', field_errors: [] } }, 403)));
    vi.stubGlobal('fetch', fetchMock);
    const failure = await api.createPost('sajek', { kind: 'TIP', title: 'Carry cash', body: 'x'.repeat(30), language: 'EN', report_subject: null, observed_on: null, with_images: false, client_id: 'c' }, KEY).catch((e: unknown) => e);
    expect(failure).toBeInstanceOf(ApiError);
    expect((failure as ApiError).code).toBe('VERIFICATION_REQUIRED');
  });
});

describe('deleting an account', () => {
  it('confirms the password first and sends the typed confirmation', async () => {
    fetchMock = vi.fn(async (url: string) => (url.endsWith('/csrf') ? json({ csrf_token: 'csrf.1' }) : json({ status: 'deleted' })));
    vi.stubGlobal('fetch', fetchMock);
    await api.confirmPassword('secret pass');
    await api.deleteMyAccount();
    const [reauth, removal] = calls();
    expect(reauth[0]).toMatch(/\/api\/v1\/auth\/reauth$/);
    expect(JSON.parse(String(reauth[1].body))).toEqual({ password: 'secret pass' });
    expect(removal[0]).toMatch(/\/api\/v1\/me\/deletion$/);
    expect(JSON.parse(String(removal[1].body))).toEqual({ confirmation: 'DELETE' });
    expect(header(removal, 'X-CSRF-Token')).toBe('csrf.1');
  });
});
