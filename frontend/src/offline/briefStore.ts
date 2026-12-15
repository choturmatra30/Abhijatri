/**
 * Saved trip briefs kept on this device for offline reading (E09; owner decisions 6 Dec 2026):
 * every brief the member saves or opens is kept, contacts included; sign-out deletes them all.
 * The server stays the source of truth: these copies are refreshed whenever the server answers.
 *
 * Copies belong to one member (`user_id`). The last signed-in member is remembered so that, when the
 * app starts offline and cannot ask who is signed in, that member's copies can still be read.
 * Signing in as someone else removes the previous member's copies.
 */

import type { TripBrief } from '../types/planner';
import { withDb, type StoreResult } from './db';

const OWNER_KEY = 'trip_briefs_owner';

export async function keepBrief(userId: string, brief: TripBrief): Promise<StoreResult<void>> {
  return withDb(async (db) => {
    await db.put('trip_briefs', { id: brief.id, user_id: userId, brief: brief as unknown as Record<string, unknown>, stored_at: new Date().toISOString() });
    await db.put('meta', userId, OWNER_KEY);
  });
}

export async function readBrief(userId: string, id: string): Promise<TripBrief | null> {
  const result = await withDb((db) => db.get('trip_briefs', id));
  if (!result.ok || !result.value || result.value.user_id !== userId) return null;
  return result.value.brief as unknown as TripBrief;
}

/** This member's kept briefs, newest change first (as the server lists them). */
export async function readBriefs(userId: string): Promise<TripBrief[]> {
  const result = await withDb((db) => db.getAllFromIndex('trip_briefs', 'by_user', userId));
  if (!result.ok) return [];
  return result.value
    .map((row) => row.brief as unknown as TripBrief)
    .sort((a, b) => (a.updated_at === b.updated_at ? b.id.localeCompare(a.id) : b.updated_at.localeCompare(a.updated_at)));
}

export async function forgetBrief(id: string): Promise<void> {
  await withDb((db) => db.delete('trip_briefs', id));
}

/** Drops copies of briefs the server no longer lists (deleted on another device). */
export async function pruneBriefs(userId: string, keepIds: Set<string>): Promise<void> {
  await withDb(async (db) => {
    const keys = await db.getAllKeysFromIndex('trip_briefs', 'by_user', userId);
    await Promise.all(keys.filter((key) => !keepIds.has(key)).map((key) => db.delete('trip_briefs', key)));
  });
}

/** A member signed in: any other member's copies on this device are removed. */
export async function claimBriefs(userId: string): Promise<void> {
  await withDb(async (db) => {
    const rows = await db.getAll('trip_briefs');
    await Promise.all(rows.filter((row) => row.user_id !== userId).map((row) => db.delete('trip_briefs', row.id)));
    await db.put('meta', userId, OWNER_KEY);
  });
}

/** Sign-out: every kept brief and the remembered owner are removed (owner decision, 6 Dec 2026). */
export async function clearBriefs(): Promise<void> {
  await withDb(async (db) => {
    await db.clear('trip_briefs');
    await db.delete('meta', OWNER_KEY);
  });
}

/** The member whose copies may be shown when the app cannot reach the server; null when none. */
export async function lastBriefOwner(): Promise<string | null> {
  const result = await withDb((db) => db.get('meta', OWNER_KEY));
  return result.ok && typeof result.value === 'string' ? result.value : null;
}
