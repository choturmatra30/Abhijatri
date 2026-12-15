/**
 * Saved trip brief form rules (E09). Limits mirror the API (`TripBriefCreate`, `BriefContact`):
 * title 1 to 120 characters, notes up to 2,000, at most 5 contacts with a name (1 to 80), an optional
 * phone (`+`, digits, spaces, brackets and dashes, 6 to 20) and an optional note (up to 160).
 */

import type { BriefContact } from '../types/planner';
import { addDays } from './planner';

type Translate = (bn: string, en: string) => string;

export const BRIEF_LIMITS = { title: 120, notes: 2000, contacts: 5, contactName: 80, contactPhone: 20, contactNote: 160 } as const;
const PHONE = /^\+?[0-9 ()-]{6,20}$/;

export interface ContactDraft {
  name: string;
  phone: string;
  note: string;
}

export interface BriefDraft {
  title: string;
  notes: string;
  contacts: ContactDraft[];
}

export interface BriefDraftErrors {
  title?: string;
  notes?: string;
  /** One entry per contact row, keyed by field. */
  contacts?: Record<number, Partial<Record<keyof ContactDraft, string>>>;
}

/** Characters as the server counts them (code points), so Bangla text is not over-counted. */
export const length = (text: string) => [...text].length;

export const toContactDrafts = (contacts: BriefContact[]): ContactDraft[] =>
  contacts.map((c) => ({ name: c.name, phone: c.phone ?? '', note: c.note ?? '' }));

export function validateBriefDraft(draft: BriefDraft, t: Translate): BriefDraftErrors {
  const errors: BriefDraftErrors = {};
  const title = draft.title.trim();
  if (!title) errors.title = t('একটি নাম দিন।', 'Enter a title.');
  else if (length(title) > BRIEF_LIMITS.title) errors.title = t('নাম ১২০ অক্ষরের মধ্যে রাখুন।', 'Keep the title within 120 characters.');
  if (length(draft.notes) > BRIEF_LIMITS.notes) errors.notes = t('নোট ২,০০০ অক্ষরের মধ্যে রাখুন।', 'Keep the notes within 2,000 characters.');
  draft.contacts.forEach((contact, index) => {
    const row: Partial<Record<keyof ContactDraft, string>> = {};
    const name = contact.name.trim();
    if (!name) row.name = t('নাম দিন, অথবা সারিটি মুছে দিন।', 'Enter a name, or remove this row.');
    else if (length(name) > BRIEF_LIMITS.contactName) row.name = t('নাম ৮০ অক্ষরের মধ্যে রাখুন।', 'Keep the name within 80 characters.');
    const phone = contact.phone.trim();
    if (phone && !PHONE.test(phone)) row.phone = t('৬ থেকে ২০ অক্ষরের ফোন নম্বর দিন (অঙ্ক, +, ফাঁকা, বন্ধনী বা ড্যাশ)।', 'Enter a phone number of 6 to 20 characters (digits, +, spaces, brackets or dashes).');
    if (length(contact.note.trim()) > BRIEF_LIMITS.contactNote) row.note = t('নোট ১৬০ অক্ষরের মধ্যে রাখুন।', 'Keep the note within 160 characters.');
    if (Object.keys(row).length) errors.contacts = { ...errors.contacts, [index]: row };
  });
  return errors;
}

export const hasErrors = (errors: BriefDraftErrors) => Boolean(errors.title || errors.notes || (errors.contacts && Object.keys(errors.contacts).length));

/** The body the API takes: trimmed, empty optional parts sent as null. */
export function briefBody(draft: BriefDraft): { title: string; notes: string | null; contacts: BriefContact[] } {
  return {
    title: draft.title.trim(),
    notes: draft.notes.trim() ? draft.notes.trim() : null,
    contacts: draft.contacts.map((c) => ({ name: c.name.trim(), phone: c.phone.trim() || null, note: c.note.trim() || null })),
  };
}

/** The last day of a trip that starts on `start` and lasts `days` days. */
export const tripEnd = (start: string, days: number) => addDays(start, Math.max(0, days - 1));
