/**
 * Saved Trip Briefs (E09, Docs/api/API.md 5.24.3). Every route needs the member session; writes carry
 * the CSRF token (`call` adds it). Edits send `If-Match` with the brief's version, so a newer change
 * made elsewhere is never overwritten (409 EDIT_CONFLICT). Another member's brief is always 404.
 */

import type { BriefContact, EstimateRequest, RecalculateResult, TripBrief, TripBriefList } from '../types/planner';
import { call } from './auth';

const BASE = '/api/v1/trip-briefs';
const match = (version: number) => ({ 'If-Match': `"${version}"` });

export const listTripBriefs = (after?: string | null) =>
  call<TripBriefList>(after ? `${BASE}?limit=50&after=${encodeURIComponent(after)}` : `${BASE}?limit=50`, { method: 'GET' });

/** Every brief (at most 50 per member, so normally one page). */
export async function listAllTripBriefs(): Promise<TripBriefList['items']> {
  const items: TripBriefList['items'] = [];
  let after: string | null = null;
  do {
    const page: TripBriefList = await listTripBriefs(after);
    items.push(...page.items);
    after = page.next_cursor;
  } while (after);
  return items;
}

export const getTripBrief = (id: string) => call<TripBrief>(`${BASE}/${encodeURIComponent(id)}`, { method: 'GET' });

/** The server calculates the estimate again from `trip`; a retry with the same key returns the same brief. */
export const createTripBrief = (
  body: { title: string; trip: EstimateRequest; notes?: string | null; contacts?: BriefContact[] },
  idempotencyKey: string,
) => call<TripBrief>(BASE, { method: 'POST', body, session: true, idempotencyKey, timeoutMs: 30_000 });

export const updateTripBrief = (id: string, version: number, body: { title?: string; notes?: string | null; contacts?: BriefContact[] }) =>
  call<TripBrief>(`${BASE}/${encodeURIComponent(id)}`, { method: 'PATCH', body, session: true, headers: match(version), timeoutMs: 30_000 });

export const recalculateTripBrief = (id: string, version: number) =>
  call<RecalculateResult>(`${BASE}/${encodeURIComponent(id)}/recalculate`, { method: 'POST', session: true, headers: match(version), timeoutMs: 30_000 });

export const copyTripBrief = (id: string) => call<TripBrief>(`${BASE}/${encodeURIComponent(id)}/copy`, { method: 'POST', session: true, timeoutMs: 30_000 });

export const deleteTripBrief = (id: string, version: number) =>
  call<void>(`${BASE}/${encodeURIComponent(id)}`, { method: 'DELETE', session: true, headers: match(version), timeoutMs: 30_000 });
