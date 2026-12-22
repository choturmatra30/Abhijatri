import 'fake-indexeddb/auto';
import { afterEach, describe, expect, it } from 'vitest';
import { DB_NAME, resetDbForTests, withDb } from './db';
import { clearEstimates, forgetEstimate, keepEstimate, listEstimates, readEstimate } from './estimateStore';
import type { Estimate, EstimateRequest } from '../types/planner';

const estimate = (destinationId: string, expected = 10000): Estimate =>
  ({
    destination: { id: destinationId, name: { bn: 'কক্সবাজার', en: "Cox's Bazar" } },
    trip: { party: 2, days: 3 },
    lines: [],
    display_total: { low: expected - 1000, expected, high: expected + 1000 },
    display_per_person: { low: 4500, expected: expected / 2, high: 5500 },
  }) as unknown as Estimate;

const request = (destinationId: string): EstimateRequest => ({
  destination_id: destinationId,
  start_date: '2027-01-11',
  days: 3,
  party: 2,
  tier: 'standard',
  choices: {},
});

afterEach(async () => {
  await resetDbForTests();
  await new Promise<void>((resolve) => {
    const request = indexedDB.deleteDatabase(DB_NAME);
    request.onsuccess = request.onerror = request.onblocked = () => resolve();
  });
});

describe('estimates kept on the device (#181)', () => {
  it('keeps a guest estimate so it can be reopened without a connection', async () => {
    const kept = await keepEstimate(estimate('d1'), request('d1'), new Date('2026-12-22T09:00:00Z'));
    expect(kept.ok).toBe(true);
    const read = await readEstimate('d1');
    expect(read?.estimate.display_total.expected).toBe(10000);
    expect(read?.request.start_date).toBe('2027-01-11');
    expect(read?.kept_at).toBe('2026-12-22T09:00:00.000Z');
    expect(await readEstimate('other')).toBeNull();
  });

  it('keeps one estimate per destination, the newest replacing the older one', async () => {
    await keepEstimate(estimate('d1', 10000), request('d1'), new Date('2026-12-20T09:00:00Z'));
    await keepEstimate(estimate('d2', 20000), request('d2'), new Date('2026-12-21T09:00:00Z'));
    await keepEstimate(estimate('d1', 30000), request('d1'), new Date('2026-12-22T09:00:00Z'));
    const all = await listEstimates();
    expect(all.map((row) => row.destination_id)).toEqual(['d1', 'd2']);
    expect(all[0].estimate.display_total.expected).toBe(30000);
  });

  it('ignores other meta entries and damaged copies', async () => {
    await keepEstimate(estimate('d1'), request('d1'));
    await withDb(async (db) => {
      await db.put('meta', 'a-guest-secret-value', 'guest_scope_secret');
      await db.put('meta', { destination_id: 'd9' }, 'estimate:d9');
    });
    expect((await listEstimates()).map((row) => row.destination_id)).toEqual(['d1']);
    expect(await readEstimate('d9')).toBeNull();
  });

  it('forgets one destination, and sign-out clears them all but nothing else', async () => {
    await keepEstimate(estimate('d1'), request('d1'));
    await keepEstimate(estimate('d2'), request('d2'));
    await forgetEstimate('d1');
    expect((await listEstimates()).map((row) => row.destination_id)).toEqual(['d2']);
    await withDb((db) => db.put('meta', 'kept', 'trip_briefs_owner'));
    await clearEstimates();
    expect(await listEstimates()).toEqual([]);
    const other = await withDb((db) => db.get('meta', 'trip_briefs_owner'));
    expect(other.ok && other.value).toBe('kept');
  });
});
