/**
 * Cost planner reads and the estimate call (E07, Docs/api/API.md 5.24).
 * Destinations and options are public and cacheable (60 s, ETag). An estimate is calculated by
 * the server and stores nothing; it is limited to 30 a minute per network, so the page calculates only
 * when the traveller asks.
 */

import type { Estimate, EstimateRequest, PlannerDestination, PlannerOptions } from '../types/planner';
import { apiRequest } from './client';

export async function listPlannerDestinations(signal?: AbortSignal): Promise<PlannerDestination[]> {
  const result = await apiRequest<{ items: PlannerDestination[] }>('/api/v1/planner/destinations', { signal, cache: 'no-cache' });
  return result.items;
}

export function getPlannerOptions(destinationId: string, signal?: AbortSignal): Promise<PlannerOptions> {
  return apiRequest<PlannerOptions>(`/api/v1/planner/destinations/${encodeURIComponent(destinationId)}/options`, {
    signal,
    // Prices change through staff maintenance; check with the server (a cheap 304 when unchanged).
    cache: 'no-cache',
  });
}

export function createEstimate(body: EstimateRequest, signal?: AbortSignal): Promise<Estimate> {
  return apiRequest<Estimate>('/api/v1/planner/estimates', { method: 'POST', body, signal, timeoutMs: 30_000 });
}
