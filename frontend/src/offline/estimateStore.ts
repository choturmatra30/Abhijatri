import type { Estimate, EstimateRequest } from '../types/planner';
import { withDb, type StoreResult } from './db';

/*
 * The last estimate per destination, kept on this device for offline reading (#181; Proposal FR10, US3).
 * Guests and members alike: a guest has no saved trip brief, so without this copy their estimate was lost
 * with the connection. It sits next to the destination's offline pack, whose `costs` hold the price list.
 *
 * One copy per destination (the newest calculation replaces the older one), in the `meta` store under
 * `estimate:<destination id>`, so no database upgrade is needed. An estimate holds the trip inputs and the
 * public prices only: no account, contact or receipt data. Sign-out removes them with the member's other copies.
 */

const PREFIX = 'estimate:';

export interface KeptEstimate {
  destination_id: string;
  estimate: Estimate;
  request: EstimateRequest;
  /** When it was calculated on this device (ISO time). */
  kept_at: string;
}

const isKept = (value: unknown): value is KeptEstimate => {
  const kept = value as Partial<KeptEstimate> | null;
  return (
    typeof kept === 'object' &&
    kept !== null &&
    typeof kept.destination_id === 'string' &&
    typeof kept.kept_at === 'string' &&
    typeof kept.estimate === 'object' &&
    kept.estimate !== null &&
    typeof kept.estimate.display_total === 'object' &&
    Array.isArray(kept.estimate.lines) &&
    typeof kept.request === 'object' &&
    kept.request !== null
  );
};

/** Keeps this estimate as the destination's latest. Never throws; a full or blocked storage is reported. */
export function keepEstimate(estimate: Estimate, request: EstimateRequest, now: Date = new Date()): Promise<StoreResult<KeptEstimate>> {
  const kept: KeptEstimate = { destination_id: estimate.destination.id, estimate, request, kept_at: now.toISOString() };
  return withDb(async (db) => {
    await db.put('meta', kept, PREFIX + kept.destination_id);
    return kept;
  });
}

/** The latest estimate kept for one destination, or null. A damaged copy reads as none. */
export async function readEstimate(destinationId: string): Promise<KeptEstimate | null> {
  const result = await withDb((db) => db.get('meta', PREFIX + destinationId));
  return result.ok && isKept(result.value) && result.value.destination_id === destinationId ? result.value : null;
}

/** Every kept estimate, newest first. */
export async function listEstimates(): Promise<KeptEstimate[]> {
  const result = await withDb(async (db) => {
    const keys = (await db.getAllKeys('meta')).filter((key): key is string => typeof key === 'string' && key.startsWith(PREFIX));
    return Promise.all(keys.map((key) => db.get('meta', key)));
  });
  if (!result.ok) return [];
  return result.value.filter(isKept).sort((a, b) => b.kept_at.localeCompare(a.kept_at));
}

export async function forgetEstimate(destinationId: string): Promise<void> {
  await withDb((db) => db.delete('meta', PREFIX + destinationId));
}

/** Sign-out: every kept estimate leaves with the member (as saved trip briefs do). */
export async function clearEstimates(): Promise<void> {
  await withDb(async (db) => {
    const keys = (await db.getAllKeys('meta')).filter((key) => typeof key === 'string' && key.startsWith(PREFIX));
    await Promise.all(keys.map((key) => db.delete('meta', key)));
  });
}
