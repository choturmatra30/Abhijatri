/** #147: private tour messages never outlive the session on a shared phone. */
import 'fake-indexeddb/auto';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DB_NAME, resetDbForTests, withDb } from './db';
import type { ChatMessage } from '../api/tours';

vi.mock('../api/tours', () => ({ postMessage: vi.fn() }));
const { cacheChat, cachedChat, claimChat, clearChatStores, queueChat, waitingChatCount } = await import('./tourChat');

const message = (seq: number, body: string) => ({ seq, id: `m${seq}`, client_msg_id: null, kind: 'TEXT', sender: 'Imran', is_you: true, body, status: 'VISIBLE', edited: false, pinned: false, collapsed: false, seen_by: 1, created_at: '2027-01-21T08:00:00Z' }) as ChatMessage;
const count = async (store: 'chat_messages' | 'chat_outbox') => {
  const result = await withDb((db) => db.count(store));
  return result.ok ? result.value : -1;
};

afterEach(async () => {
  await resetDbForTests();
  await new Promise<void>((resolve) => {
    const request = indexedDB.deleteDatabase(DB_NAME);
    request.onsuccess = request.onerror = request.onblocked = () => resolve();
  });
});

describe('tour chat on the device (#147)', () => {
  it('sign-out leaves chat_messages and chat_outbox empty', async () => {
    await cacheChat('T-1', 'imran', [message(1, 'Meet at the jetty at 6'), message(2, 'Room 204')]);
    await queueChat('T-1', 'imran', 'On my way');
    await clearChatStores();
    expect(await count('chat_messages')).toBe(0);
    expect(await count('chat_outbox')).toBe(0);
  });

  it("signing in as another member removes the first member's copies and never shows them", async () => {
    await cacheChat('T-1', 'imran', [message(1, 'Meet at the jetty at 6')]);
    await queueChat('T-1', 'imran', 'On my way');
    expect(await cachedChat('T-1', 'jannat')).toEqual([]);
    await claimChat('jannat');
    expect(await count('chat_messages')).toBe(0);
    expect(await waitingChatCount('imran')).toBe(0);
  });

  it("keeps the signed-in member's own copy", async () => {
    await cacheChat('T-1', 'jannat', [message(1, 'Hello')]);
    await claimChat('jannat');
    expect((await cachedChat('T-1', 'jannat')).map((m) => m.body)).toEqual(['Hello']);
  });
});
