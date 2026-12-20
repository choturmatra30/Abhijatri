/**
 * Composer rules, the same as the server's (backend app/community/posts.py and schemas.py), so mistakes show before
 * sending. The server still decides: its `field_errors` replace these on submit.
 */

import type { ContentLanguage, PostInput, PostKind, ReportSubject } from '../../api/community';
import { currentDisplayDate } from '../../utils/format';

export const LIMITS = {
  title: [5, 120], body: [20, 4000], reply: [2, 2000], name: [3, 80], description: [1, 300],
  message: [0, 500], note: [0, 500], details: [0, 1000], altText: [1, 250], caption: [0, 300],
} as const;
export const FIELD_REPORT_MAX_AGE_DAYS = 30;
export const MAX_PHOTOS = 3;
export const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const;

/** Code points after NFC and trimming, as the server counts (Python `len` of the NFC text). */
export const textLength = (text: string): number => [...text.normalize('NFC').trim()].length;

export type Problem = 'REQUIRED' | 'TOO_SHORT' | 'TOO_LONG' | 'INVALID';

export function lengthProblem(text: string, [minimum, maximum]: readonly [number, number], required = true): Problem | null {
  const n = textLength(text);
  if (n === 0) return required ? 'REQUIRED' : null;
  if (n < minimum) return 'TOO_SHORT';
  if (n > maximum) return 'TOO_LONG';
  return null;
}

/** ISO dates `yyyy-mm-dd` compare correctly as strings. */
export function addDays(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split('-').map(Number);
  const date = new Date(Date.UTC(y, m - 1, d + days));
  return date.toISOString().slice(0, 10);
}

/** The window for "Date you saw it": today in Dhaka and the 30 days before (CM 5; FIELD_REPORT_DATE_INVALID). */
export function observedWindow(now: Date = new Date()): { min: string; max: string } {
  const today = currentDisplayDate(now);
  return { min: addDays(today, -FIELD_REPORT_MAX_AGE_DAYS), max: today };
}

export interface Draft {
  kind: PostKind;
  title: string;
  body: string;
  language: ContentLanguage;
  report_subject: ReportSubject | '';
  observed_on: string;
}

export function draftProblems(draft: Draft, now: Date = new Date()): Partial<Record<keyof Draft, Problem>> {
  const problems: Partial<Record<keyof Draft, Problem>> = {};
  const title = lengthProblem(draft.title, LIMITS.title);
  const body = lengthProblem(draft.body, LIMITS.body);
  if (title) problems.title = title;
  if (body) problems.body = body;
  if (draft.kind === 'FIELD_REPORT') {
    if (!draft.report_subject) problems.report_subject = 'REQUIRED';
    if (!draft.observed_on) problems.observed_on = 'REQUIRED';
    else {
      const { min, max } = observedWindow(now);
      if (draft.observed_on < min || draft.observed_on > max) problems.observed_on = 'INVALID';
    }
  }
  return problems;
}

/** The request body; only field reports carry a subject and a date. */
export function buildPost(draft: Draft, clientId: string, withImages: boolean): PostInput {
  const report = draft.kind === 'FIELD_REPORT';
  return {
    kind: draft.kind,
    title: draft.title.normalize('NFC').trim(),
    body: draft.body.normalize('NFC').trim(),
    language: draft.language,
    report_subject: report && draft.report_subject ? draft.report_subject : null,
    observed_on: report && draft.observed_on ? draft.observed_on : null,
    with_images: withImages,
    client_id: clientId,
  };
}

export function photoProblem(file: { type: string; size: number }, maxBytes: number): 'TYPE' | 'TOO_LARGE' | null {
  if (!(PHOTO_TYPES as readonly string[]).includes(file.type)) return 'TYPE';
  if (file.size > maxBytes) return 'TOO_LARGE';
  return null;
}
