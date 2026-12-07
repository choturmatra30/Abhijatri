import 'fake-indexeddb/auto';
import { afterEach, describe, expect, it } from 'vitest';
import { DB_NAME, resetDbForTests } from './db';
import { claimBriefs, clearBriefs, forgetBrief, keepBrief, lastBriefOwner, pruneBriefs, readBrief, readBriefs } from './briefStore';
import type { TripBrief } from '../types/planner';

const brief = (id: string, updated = '2026-12-06T10:00:00Z'): TripBrief =>
  ({ id, title: `Trip ${id}`, updated_at: updated, contacts: [{ name: 'Driver', phone: '01700000000' }] }) as unknown as TripBrief;

afterEach(async () => {
  await resetDbForTests();
  await new Promise<void>((resolve) => {
    const request = indexedDB.deleteDatabase(DB_NAME);
    request.onsuccess = request.onerror = request.onblocked = () => resolve();
  });
});

describe('trip brief copies on the device (E09)', () => {
  it('keeps a brief with its contacts and remembers the owner', async () => {
    await keepBrief('user-a', brief('b1'));
    expect((await readBrief('user-a', 'b1'))?.contacts[0].phone).toBe('01700000000');
    expect(await lastBriefOwner()).toBe('user-a');
  });

  it('never shows one member another member’s copy', async () => {
    await keepBrief('user-a', brief('b1'));
    expect(await readBrief('user-b', 'b1')).toBeNull();
    expect(await readBriefs('user-b')).toEqual([]);
  });

  it('lists the newest change first', async () => {
    await keepBrief('user-a', brief('old', '2026-12-01T00:00:00Z'));
    await keepBrief('user-a', brief('new', '2026-12-05T00:00:00Z'));
    expect((await readBriefs('user-a')).map((b) => b.id)).toEqual(['new', 'old']);
  });

  it('drops copies the server no longer lists, and single deletions', async () => {
    await keepBrief('user-a', brief('b1'));
    await keepBrief('user-a', brief('b2'));
    await keepBrief('user-a', brief('b3'));
    await pruneBriefs('user-a', new Set(['b1', 'b3']));
    await forgetBrief('b3');
    expect((await readBriefs('user-a')).map((b) => b.id)).toEqual(['b1']);
  });

  it('removes another member’s copies when someone else signs in', async () => {
    await keepBrief('user-a', brief('b1'));
    await claimBriefs('user-b');
    expect(await readBriefs('user-a')).toEqual([]);
    expect(await lastBriefOwner()).toBe('user-b');
  });

  it('sign-out removes every copy and the remembered owner', async () => {
    await keepBrief('user-a', brief('b1'));
    await keepBrief('user-a', brief('b2'));
    await clearBriefs();
    expect(await readBriefs('user-a')).toEqual([]);
    expect(await lastBriefOwner()).toBeNull();
  });
});
