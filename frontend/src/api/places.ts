import type { PlaceDetail, PlaceList, PlaceMediaPage, PlaceReviewSummary } from '../types/places';
import { apiRequest } from './client';
import { call } from './auth';

/** Places and their listings (API.md 5.28): public reads, and "Report wrong info" as a member or a guest. */

const base = (destinationId: string) => `/api/v1/destinations/${encodeURIComponent(destinationId)}/places`;

export const getPlaces = (destinationId: string, options: { signal?: AbortSignal; refuseSavedCopy?: boolean } = {}) =>
  apiRequest<PlaceList>(base(destinationId), options);

export const getPlace = (destinationId: string, place: string, options: { signal?: AbortSignal; refuseSavedCopy?: boolean } = {}) =>
  apiRequest<PlaceDetail>(`${base(destinationId)}/${encodeURIComponent(place)}`, options);

/** Counts and the two separate ratings of a place (#268). */
export const getPlaceReviewSummary = (destinationId: string, place: string, signal?: AbortSignal) =>
  apiRequest<PlaceReviewSummary>(`${base(destinationId)}/${encodeURIComponent(place)}/review-summary`, { signal });

/** Approved photos and videos of a place, newest review first. The links work for about an hour. */
export const getPlaceMedia = (destinationId: string, place: string, options: { after?: string | null; limit?: number; signal?: AbortSignal } = {}) =>
  apiRequest<PlaceMediaPage>(`${base(destinationId)}/${encodeURIComponent(place)}/media`, {
    params: { after: options.after, limit: options.limit },
    signal: options.signal,
  });

export const INFO_REPORT_REASONS = [
  { value: 'closed', bn: 'বন্ধ হয়ে গেছে', en: 'Closed' },
  { value: 'wrong_price', bn: 'দাম ভুল', en: 'Wrong price' },
  { value: 'wrong_contact', bn: 'যোগাযোগের তথ্য ভুল', en: 'Wrong contact' },
  { value: 'wrong_location', bn: 'অবস্থান ভুল', en: 'Wrong location' },
  { value: 'other', bn: 'অন্যান্য', en: 'Other' },
] as const;
export type InfoReportReason = (typeof INFO_REPORT_REASONS)[number]['value'];
export const INFO_REPORT_NOTE_MAX = 500;

export interface InfoReportInput {
  target: 'place' | 'listing';
  targetId: string;
  reason: InfoReportReason;
  note: string;
}

export const reportWrongInfo = ({ target, targetId, reason, note }: InfoReportInput) =>
  call<{ report_id: string }>(`/api/v1/place-info-reports/${target}/${encodeURIComponent(targetId)}`, {
    body: { reason_code: reason, note: note.trim() || undefined },
    session: true,
  });

/** Always answered the same way, so the screen never says whether the record was reported before. */
export const reportWrongInfoAsGuest = ({ target, targetId, reason, note, turnstileToken }: InfoReportInput & { turnstileToken: string | null }) =>
  apiRequest<{ received: boolean }>('/api/v1/public/place-info-reports', {
    method: 'POST',
    body: { target_type: target, target_id: targetId, reason_code: reason, note: note.trim() || undefined, turnstile_token: turnstileToken ?? undefined },
  });
