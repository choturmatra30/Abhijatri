/**
 * What changed between two versions of an expense, as rows people can read (design 8.7 screen 5b, "current and
 * proposed", and 8.12, "amount ৳2,400.00 → ৳2,600.00"). Works on an expense, a correction's proposed changes and a
 * stored revision snapshot, so the review card and the history describe a change the same way.
 */

import type { ExpenseView } from '../../api/ledgers';
import type { Language } from '../../types';
import { formatCalendarDate } from '../../utils/format';
import { digits, formatTaka, parseMoney } from './money';
import { CATEGORY_LABELS, SPLIT_LABELS } from './text';

type T = (bn: string, en: string) => string;
type SplitMethod = ExpenseView['split']['method'];

export interface Facts {
  description: string;
  amount: number;
  category: string;
  day: string | null;
  note: string | null;
  /** Participant id and paisa; one payer always pays the whole amount. */
  payers: [string, number][];
  method: SplitMethod;
  /** Participant id and the split input: paisa for EXACT, percent or weight as typed, null for EQUAL. */
  split: [string, number | null][];
}
export interface ChangeRow { key: keyof Facts; label: string; before: string; after: string }

const input = (method: SplitMethod, raw: unknown, paisa: number): number | null =>
  method === 'EQUAL' ? null : method === 'EXACT' ? paisa : Number(raw ?? 0);

export function factsOf(e: ExpenseView): Facts {
  return {
    description: e.description, amount: e.amount_paisa, category: e.category, day: e.incurred_on, note: e.note,
    payers: e.payers.map((p) => [p.participant_id, p.amount_paisa]),
    method: e.split.method,
    split: e.split.shares.map((s) => [s.participant_id, input(e.split.method, s.input, s.share_paisa)]),
  };
}

/** The expense as it would be after a correction: only the fields the request names change. */
export function proposedFacts(current: Facts, changes: Record<string, unknown>): Facts {
  const next: Facts = { ...current };
  const amount = changes.amount;
  if (typeof amount === 'string') next.amount = parseMoney(amount);
  if (typeof changes.description === 'string') next.description = changes.description;
  if (typeof changes.category === 'string') next.category = changes.category;
  if (typeof changes.incurred_on === 'string') next.day = changes.incurred_on;
  if ('note' in changes) next.note = (changes.note as string | null) || null;
  const payers = changes.payers as { participant_id: string; amount: string }[] | null | undefined;
  if (payers?.length) next.payers = payers.map((p) => [p.participant_id, parseMoney(p.amount, 'payers', { allowZero: true })]);
  if (next.payers.length === 1) next.payers = [[next.payers[0][0], next.amount]];
  const split = changes.split as { method: SplitMethod; entries: { participant_id: string; value?: string | null }[] } | null | undefined;
  if (split?.entries?.length) {
    next.method = split.method;
    next.split = split.entries.map((s) => [s.participant_id, input(split.method, s.value, split.method === 'EXACT' ? parseMoney(s.value ?? '0', 'split', { allowZero: true }) : 0)]);
  }
  return next;
}

/** A stored revision (backend `Draft.snapshot`); null when a field is missing, as in some migrated history. */
export function snapshotFacts(snapshot: Record<string, unknown> | undefined): Facts | null {
  if (!snapshot || typeof snapshot.amount_paisa !== 'number' || !snapshot.payers || !snapshot.shares || !snapshot.split_method) return null;
  const method = snapshot.split_method as SplitMethod;
  const inputs = (snapshot.inputs ?? {}) as Record<string, unknown>;
  return {
    description: String(snapshot.description ?? ''), amount: snapshot.amount_paisa, category: String(snapshot.category ?? ''),
    day: (snapshot.incurred_on as string | null) ?? null, note: (snapshot.note as string | null) || null,
    payers: Object.entries(snapshot.payers as Record<string, number>), method,
    split: Object.entries(snapshot.shares as Record<string, number>).map(([pid, paisa]) => [pid, input(method, inputs[pid], paisa)]),
  };
}

const same = (a: [string, number | null][], b: [string, number | null][]) => {
  const other = new Map(b);
  return a.length === b.length && a.every(([pid, value]) => other.has(pid) && other.get(pid) === value);
};

export function changeRows(before: Facts, after: Facts, t: T, language: Language, name: (id: string) => string): ChangeRow[] {
  const money = (paisa: number) => formatTaka(paisa, language, { alwaysPaisa: true });
  const category = (code: string) => (CATEGORY_LABELS[code] ? t(CATEGORY_LABELS[code][0], CATEGORY_LABELS[code][1]) : code);
  // Stored revisions come back in no useful order, so people are listed by name.
  const byName = <V,>(list: [string, V][]) => [...list].sort((a, b) => name(a[0]).localeCompare(name(b[0])));
  const payers = (f: Facts) => byName(f.payers).map(([pid, paisa]) => (f.payers.length > 1 ? `${name(pid)} ${money(paisa)}` : name(pid))).join(', ');
  const split = (f: Facts) => {
    const part = ([pid, value]: [string, number | null]) =>
      value === null ? name(pid) : `${name(pid)} ${f.method === 'EXACT' ? money(value) : digits(value, language)}${f.method === 'PERCENT' ? '%' : ''}`;
    return `${t(SPLIT_LABELS[f.method][0], SPLIT_LABELS[f.method][1])}: ${byName(f.split).map(part).join(', ')}`;
  };
  const day = (value: string | null) => (value ? formatCalendarDate(value, language) : '—');
  const rows: ChangeRow[] = [];
  const add = (key: keyof Facts, label: string, a: string, b: string) => rows.push({ key, label, before: a, after: b });
  if (before.amount !== after.amount) add('amount', t('পরিমাণ', 'Amount'), money(before.amount), money(after.amount));
  if (before.description !== after.description) add('description', t('বিবরণ', 'Description'), before.description, after.description);
  if (before.category !== after.category) add('category', t('ধরন', 'Category'), category(before.category), category(after.category));
  if (before.day !== after.day) add('day', t('তারিখ', 'Date'), day(before.day), day(after.day));
  // One payer always pays the whole amount, so a new amount alone is not a change of payer.
  const onePayer = before.payers.length === 1 && after.payers.length === 1 && before.payers[0][0] === after.payers[0][0];
  if (!onePayer && !same(before.payers, after.payers)) add('payers', t('পরিশোধ করেছেন', 'Paid by'), payers(before), payers(after));
  if (before.method !== after.method || !same(before.split, after.split)) add('split', t('ভাগ', 'Split'), split(before), split(after));
  if ((before.note ?? '') !== (after.note ?? '')) add('note', t('নোট', 'Note'), before.note ?? '—', after.note ?? '—');
  return rows;
}
