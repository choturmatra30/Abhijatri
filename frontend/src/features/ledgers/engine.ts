/**
 * Cost Splitter calculations: a line-by-line port of backend/app/ledgers/engine.py (design 13, 16.2).
 *
 * The client uses it to preview a split before saving and to show balances and transfers while offline;
 * the server's answer always wins. Both engines run the vectors in backend/tests/ledger_examples.json
 * (engine.test.ts), so a preview never disagrees with what the server will store.
 *
 * Tie rules (13.7.2, recorded in Decisions): the exact minimiser picks the HIGHEST index on a tie, and the
 * greedy pass breaks equal amounts by the LATER position.
 */

import { InputError, parseMoney, parseScaled, paisaText } from './money';

export { InputError } from './money';

export const EXACT_LIMIT = 16;
export const PERCENT_TOTAL_BP = 10_000;
export const MAX_SHARE_WEIGHT = 99;
export type SplitMethod = 'EQUAL' | 'EXACT' | 'PERCENT' | 'SHARES';
export const SPLIT_METHODS: SplitMethod[] = ['EQUAL', 'EXACT', 'PERCENT', 'SHARES'];

export class LedgerInvariantError extends Error {}

export interface Allocation {
  shares: Record<string, number>;
  extraPaisaTo: string[];
}

interface Entry { participantId: string; position: number; weight: number }

const cmp = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);
const mod = (a: number, n: number) => ((a % n) + n) % n;

/** Largest remainder with a rotating tie-break by rank among the people sharing (13.1). */
export function allocate(amount: number, entries: Entry[], rotation: number): Allocation {
  if (amount <= 0) throw new InputError('amount', 'OUT_OF_RANGE');
  if (!entries.length) throw new InputError('split.entries', 'EMPTY');
  const totalWeight = entries.reduce((sum, e) => sum + e.weight, 0);
  if (totalWeight <= 0 || entries.some((e) => e.weight < 0)) throw new InputError('split.entries', 'MUST_ADD_UP');
  const ordered = [...entries].sort((a, b) => a.position - b.position || cmp(a.participantId, b.participantId));
  const n = ordered.length;
  const shares: Record<string, number> = {};
  const remainders: { remainder: bigint; tie: number; id: string }[] = [];
  ordered.forEach((entry, rank) => {
    // BigInt: amount * weight reaches 10^12 for percent splits, still exact as a Number, but kept exact by construction.
    const product = BigInt(amount) * BigInt(entry.weight);
    const total = BigInt(totalWeight);
    shares[entry.participantId] = Number(product / total);
    remainders.push({ remainder: product % total, tie: mod(rank - rotation, n), id: entry.participantId });
  });
  const left = amount - Object.values(shares).reduce((a, b) => a + b, 0);
  if (left < 0 || left >= n) throw new LedgerInvariantError('allocation remainder out of range');
  remainders.sort((a, b) => (a.remainder === b.remainder ? a.tie - b.tie : a.remainder > b.remainder ? -1 : 1));
  const extra = remainders.slice(0, left).map((r) => r.id);
  extra.forEach((id) => { shares[id] += 1; });
  return { shares, extraPaisaTo: extra };
}

export function parseWeight(value: unknown, field: string): number {
  const raw = typeof value === 'number' ? String(value) : typeof value === 'string' ? value.trim().replace(/[০-৯]/g, (d) => String('০১২৩৪৫৬৭৮৯'.indexOf(d))) : '';
  if (raw === '') throw new InputError(field, 'REQUIRED');
  if (!/^\d+$/.test(raw)) throw new InputError(field, 'INVALID_VALUE');
  const weight = Number(raw);
  if (weight > MAX_SHARE_WEIGHT) throw new InputError(field, 'OUT_OF_RANGE');
  return weight;
}

export function parsePercentBp(value: unknown, field: string): number {
  const points = parseScaled(value, 2, field);
  if (points > PERCENT_TOTAL_BP) throw new InputError(field, 'OUT_OF_RANGE');
  return points;
}

export interface SplitRow { participant_id: string; value?: string | number | null }

/** One expense's shares for any split method (13.2). */
export function split(amount: number, method: SplitMethod, entries: SplitRow[], positions: Record<string, number>, rotation: number): Allocation {
  if (!SPLIT_METHODS.includes(method)) throw new InputError('split.method', 'INVALID_VALUE');
  if (!entries.length) throw new InputError('split.entries', 'EMPTY');
  const seen = new Set<string>();
  entries.forEach((row, index) => {
    const id = row.participant_id;
    if (!id || !(id in positions)) throw new InputError(`split.entries[${index}].participant_id`, 'INVALID_VALUE');
    if (seen.has(id)) throw new InputError(`split.entries[${index}].participant_id`, 'DUPLICATE');
    seen.add(id);
  });
  const ids = entries.map((row) => row.participant_id);
  if (method === 'EQUAL') return allocate(amount, ids.map((id) => ({ participantId: id, position: positions[id], weight: 1 })), rotation);
  if (method === 'SHARES') {
    const weights = entries.map((row, i) => parseWeight(row.value, `split.entries[${i}].value`));
    if (weights.reduce((a, b) => a + b, 0) <= 0) throw new InputError('split.entries', 'MUST_ADD_UP');
    return allocate(amount, ids.map((id, i) => ({ participantId: id, position: positions[id], weight: weights[i] })), rotation);
  }
  if (method === 'PERCENT') {
    const points = entries.map((row, i) => parsePercentBp(row.value, `split.entries[${i}].value`));
    if (points.reduce((a, b) => a + b, 0) !== PERCENT_TOTAL_BP) throw new InputError('split.entries', 'MUST_ADD_UP');
    return allocate(amount, ids.map((id, i) => ({ participantId: id, position: positions[id], weight: points[i] })), rotation);
  }
  const exact = entries.map((row, i) => parseMoney(row.value, `split.entries[${i}].value`, { allowZero: true }));
  if (exact.reduce((a, b) => a + b, 0) !== amount) throw new InputError('split.entries', 'MUST_ADD_UP');
  return { shares: Object.fromEntries(ids.map((id, i) => [id, exact[i]])), extraPaisaTo: [] };
}

/** Payer amounts: each > 0, adding up to the expense (13.2). */
export function payers(amount: number, rows: { participant_id: string; amount: string }[], known: Iterable<string>): Record<string, number> {
  const allowed = new Set(known);
  if (!rows.length) throw new InputError('payers', 'EMPTY');
  const result: Record<string, number> = {};
  rows.forEach((row, index) => {
    if (!allowed.has(row.participant_id)) throw new InputError(`payers[${index}].participant_id`, 'INVALID_VALUE');
    if (row.participant_id in result) throw new InputError(`payers[${index}].participant_id`, 'DUPLICATE');
    result[row.participant_id] = parseMoney(row.amount, `payers[${index}].amount`);
  });
  if (Object.values(result).reduce((a, b) => a + b, 0) !== amount) throw new InputError('payers', 'MUST_ADD_UP');
  return result;
}

// ---------------------------------------------------------------- balances (13.3)

export interface ExpenseFigures { payers: Record<string, number>; shares: Record<string, number> }
export interface SettlementFigures { from: string; to: string; amount: number; state: string }
export interface Position {
  paid: number; share: number; confirmedSent: number; confirmedReceived: number; pendingOutgoing: number; pendingIncoming: number; balance: number;
}

const empty = (): Position => ({ paid: 0, share: 0, confirmedSent: 0, confirmedReceived: 0, pendingOutgoing: 0, pendingIncoming: 0, balance: 0 });

/** Confirmed balances; pending amounts beside them, never inside (CS-03). A companion counts for the guardian. */
export function positions(participants: string[], expenses: ExpenseFigures[], settlements: SettlementFigures[], guardianOf: Record<string, string> = {}): Record<string, Position> {
  const table: Record<string, Position> = Object.fromEntries(participants.map((id) => [id, empty()]));
  const row = (id: string) => (table[guardianOf[id] ?? id] ??= empty());
  expenses.forEach((e) => {
    Object.entries(e.payers).forEach(([id, v]) => { row(id).paid += v; });
    Object.entries(e.shares).forEach(([id, v]) => { row(id).share += v; });
  });
  settlements.forEach((s) => {
    if (s.state === 'CONFIRMED') { row(s.from).confirmedSent += s.amount; row(s.to).confirmedReceived += s.amount; }
    else if (s.state === 'PENDING') { row(s.from).pendingOutgoing += s.amount; row(s.to).pendingIncoming += s.amount; }
  });
  let sum = 0;
  Object.values(table).forEach((p) => { p.balance = p.paid - p.share + p.confirmedSent - p.confirmedReceived; sum += p.balance; });
  if (sum !== 0) throw new LedgerInvariantError('confirmed balances do not sum to zero');
  return table;
}

// ---------------------------------------------------------------- fewest transfers (13.7)

export interface Transfer { from: string; to: string; amount: number }
type Item = [id: string, value: number, position: number];

export function greedy(items: Item[]): Transfer[] {
  const creditors = items.filter((i) => i[1] > 0).sort((a, b) => b[1] - a[1] || b[2] - a[2]).map((i) => i[0]);
  const debtors = items.filter((i) => i[1] < 0).sort((a, b) => a[1] - b[1] || b[2] - a[2]).map((i) => i[0]);
  const left: Record<string, number> = Object.fromEntries(items.map(([id, v]) => [id, Math.abs(v)]));
  const out: Transfer[] = [];
  let i = 0;
  let j = 0;
  while (i < debtors.length && j < creditors.length) {
    const debtor = debtors[i];
    const creditor = creditors[j];
    const amount = Math.min(left[debtor], left[creditor]);
    out.push({ from: debtor, to: creditor, amount });
    left[debtor] -= amount;
    left[creditor] -= amount;
    if (left[debtor] === 0) i += 1;
    if (left[creditor] === 0) j += 1;
  }
  return out;
}

/** Fewest transfers: exact subset programme up to 16 non-zero balances, greedy above. Returns [transfers, optimal]. */
export function minimiseTransfers(net: Record<string, number>, order: Record<string, number>): [Transfer[], boolean] {
  if (Object.values(net).reduce((a, b) => a + b, 0) !== 0) throw new LedgerInvariantError('balances do not sum to zero');
  const items: Item[] = Object.entries(net)
    .filter(([, v]) => v !== 0)
    .map(([id, v]): Item => [id, v, order[id] ?? 0])
    .sort((a, b) => a[2] - b[2] || cmp(a[0], b[0]));
  const k = items.length;
  if (k === 0) return [[], true];
  if (k > EXACT_LIMIT) return [greedy(items), false];
  const size = 1 << k;
  const total = new Float64Array(size);
  const best = new Int32Array(size);
  const pick = new Int32Array(size);
  for (let mask = 1; mask < size; mask += 1) {
    const low = 31 - Math.clz32(mask & -mask);
    total[mask] = total[mask & (mask - 1)] + items[low][1];
    let bestValue = -1;
    let bestIndex = -1;
    for (let i = k - 1; i >= 0; i -= 1) {
      if ((mask >> i) & 1) {
        const value = best[mask & ~(1 << i)];
        if (value > bestValue) { bestValue = value; bestIndex = i; }
      }
    }
    best[mask] = bestValue + (total[mask] === 0 ? 1 : 0);
    pick[mask] = bestIndex;
  }
  const groups: Item[][] = [];
  let current: Item[] = [];
  let mask = size - 1;
  while (mask) {
    const i = pick[mask];
    current.push(items[i]);
    mask &= ~(1 << i);
    if (total[mask] === 0) { groups.push(current); current = []; }
  }
  const transfers = groups.flatMap((group) => greedy(group));
  if (transfers.length !== k - best[size - 1]) throw new LedgerInvariantError('transfer count does not match the optimum');
  return [transfers, true];
}

// ---------------------------------------------------------------- budget basis (16.2), exact in paisa

export type Basis = 'PER_PERSON_PER_DAY' | 'PER_PERSON_PER_TRIP' | 'GROUP_PER_TRIP';

/** numerator / denominator in paisa, half up (both positive). */
const halfUp = (numerator: bigint, denominator: bigint): number => Number((numerator * 2n + denominator) / (denominator * 2n));

export interface Normalised { group: [number, number]; personTrip: [number, number]; personDay: [number, number] | null }

/** A planned range (in paisa) in all three bases, rounded half up to the paisa. */
export function normalise(basis: Basis, lowPaisa: number, highPaisa: number, days: number | null, party: number): Normalised {
  if (party <= 0) throw new InputError('party_size', 'OUT_OF_RANGE');
  const L = BigInt(lowPaisa);
  const H = BigInt(highPaisa);
  const P = BigInt(party);
  if (basis === 'PER_PERSON_PER_DAY') {
    if (!days) throw new InputError('basis', 'DATES_REQUIRED');
    const D = BigInt(days);
    return { group: [Number(L * D * P), Number(H * D * P)], personTrip: [Number(L * D), Number(H * D)], personDay: [lowPaisa, highPaisa] };
  }
  if (basis === 'PER_PERSON_PER_TRIP') {
    return { group: [Number(L * P), Number(H * P)], personTrip: [lowPaisa, highPaisa], personDay: days ? [halfUp(L, BigInt(days)), halfUp(H, BigInt(days))] : null };
  }
  return { group: [lowPaisa, highPaisa], personTrip: [halfUp(L, P), halfUp(H, P)], personDay: days ? [halfUp(L, P * BigInt(days)), halfUp(H, P * BigInt(days))] : null };
}

// ---------------------------------------------------------------- currency (Phase 5)

/** Foreign minor units at a frozen rate (BDT per unit, decimal text) to paisa, half up. */
export function convert(originalMinor: number, exponent: number, rate: string): number {
  const match = /^(\d+)(?:\.(\d{1,8}))?$/.exec(rate.trim());
  if (!match || originalMinor <= 0 || exponent < 0 || exponent > 4) throw new InputError('original', 'OUT_OF_RANGE');
  const places = (match[2] ?? '').length;
  const rateScaled = BigInt(match[1] + (match[2] ?? ''));
  if (rateScaled <= 0n) throw new InputError('original', 'OUT_OF_RANGE');
  // paisa = minor / 10^exp * rate * 100 = minor * rateScaled * 100 / (10^exp * 10^places)
  const numerator = BigInt(originalMinor) * rateScaled * 100n;
  const denominator = 10n ** BigInt(exponent + places);
  const paisa = halfUp(numerator, denominator);
  if (paisa <= 0 || paisa > 100_000_000) throw new InputError('amount', 'OUT_OF_RANGE');
  return paisa;
}

export { paisaText };
