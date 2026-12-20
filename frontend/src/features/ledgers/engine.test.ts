/**
 * The TypeScript engine against the same vectors as the Python engine (backend/tests/ledger_examples.json),
 * so a preview on the device never disagrees with what the server stores (CST-U, R, N, S, B, C).
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { convert, greedy, minimiseTransfers, normalise, positions, split, type Basis, type SplitMethod } from './engine';
import { InputError, formatTaka, moneyProblem, paisaText, parseMoney } from './money';

const file = fileURLToPath(new URL('../../../../backend/tests/ledger_examples.json', import.meta.url));
const EXAMPLES: any = JSON.parse(readFileSync(file, 'utf-8'));

const code = (work: () => unknown): string => {
  try {
    work();
    return 'OK';
  } catch (error) {
    return error instanceof InputError ? error.code : String(error);
  }
};
const sorted = (rows: [string, string, number][]) => [...rows].sort((a, b) => (a.join() < b.join() ? -1 : 1));

describe('parse money (CST-U01..U03)', () => {
  for (const c of EXAMPLES.parse) {
    it(`${c.id} ${c.text}`, () => {
      if (c.error) expect(code(() => parseMoney(c.text))).toBe(c.error);
      else expect(parseMoney(c.text)).toBe(c.paisa);
    });
  }
  it('refuses a float and keeps 0.29 exact', () => {
    expect(code(() => parseMoney(0.29))).toBe('INVALID_VALUE');
    expect(parseMoney('0.29')).toBe(29);
    expect(moneyProblem('10.005')).toBe('TOO_PRECISE');
  });
  it('round-trips paisa text and shows Bangla digits with lakh groups', () => {
    for (const p of [1, 29, 120050, 100_000_000]) expect(parseMoney(paisaText(p))).toBe(p);
    expect(paisaText(-30000)).toBe('-300.00');
    expect(formatTaka(1200050, 'bn')).toBe('৳১২,০০০.৫০');
    expect(formatTaka(12000000, 'en')).toBe('৳1,20,000');
    expect(formatTaka(-30000, 'en')).toBe('−৳300');
  });
});

describe('splits (CST-R)', () => {
  for (const c of EXAMPLES.splits) {
    it(c.id, () => {
      const entries = c.entries.map(([participant_id, value]: [string, string | null]) => ({ participant_id, value }));
      const run = () => split(c.amount, c.method as SplitMethod, entries, EXAMPLES.positions, c.rotation);
      if (c.error) {
        expect(code(run)).toBe(c.error);
        return;
      }
      const result = run();
      expect(result.shares).toEqual(c.shares);
      expect(Object.values(result.shares).reduce((a, b) => a + b, 0)).toBe(c.amount);
    });
  }
  it('CST-R09: random splits always add up and stay within a paisa', () => {
    let seed = 7;
    const next = () => (seed = (seed * 1103515245 + 12345) % 2 ** 31);
    for (let run = 0; run < 300; run += 1) {
      const n = 1 + (next() % 30);
      const amount = 1 + (next() % 100_000_000);
      const ids = Array.from({ length: n }, (_, i) => `p${i}`);
      const pos = Object.fromEntries(ids.map((id, i) => [id, i]));
      const weights = ids.map(() => 1 + (next() % 99));
      const total = weights.reduce((a, b) => a + b, 0);
      const result = split(amount, 'SHARES', ids.map((id, i) => ({ participant_id: id, value: String(weights[i]) })), pos, next());
      expect(Object.values(result.shares).reduce((a, b) => a + b, 0)).toBe(amount);
      ids.forEach((id, i) => expect(Math.abs(result.shares[id] - (amount * weights[i]) / total)).toBeLessThan(1));
    }
  });
});

describe('balances and transfers (CST-N, CST-S)', () => {
  for (const c of EXAMPLES.balances) {
    it(c.id, () => {
      const table = positions(
        c.participants,
        c.expenses,
        c.settlements.map(([from, to, amount, state]: [string, string, number, string]) => ({ from, to, amount, state })),
      );
      const net = Object.fromEntries(Object.entries(table).map(([id, p]) => [id, p.balance]));
      expect(net).toEqual(c.net);
      for (const [id, pending] of Object.entries(c.pending_outgoing ?? {})) expect(table[id].pendingOutgoing).toBe(pending);
      const order = Object.fromEntries(c.participants.map((id: string, i: number) => [id, i]));
      const [transfers, optimal] = minimiseTransfers(net, order);
      expect(sorted(transfers.map((t) => [t.from, t.to, t.amount]))).toEqual(sorted(c.transfers));
      if ('optimal' in c) expect(optimal).toBe(c.optimal);
    });
  }
  for (const c of EXAMPLES.transfers) {
    it(c.id, () => {
      const order = Object.fromEntries(Object.keys(c.net).sort().map((id, i) => [id, i]));
      const [transfers, optimal] = minimiseTransfers(c.net, order);
      expect(sorted(transfers.map((t) => [t.from, t.to, t.amount]))).toEqual(sorted(c.transfers));
      expect(optimal).toBe(c.optimal);
    });
  }
  it('CST-S02: greedy alone needs four transfers, the exact minimiser three', () => {
    const net = { A: 60000, B: 40000, C: -30000, D: -30000, E: -40000 };
    expect(greedy(Object.entries(net).map(([id, v], i) => [id, v, i]))).toHaveLength(4);
    expect(minimiseTransfers(net, { A: 0, B: 1, C: 2, D: 3, E: 4 })[0]).toHaveLength(3);
  });
});

describe('budget basis (CST-B) and currency (CST-C)', () => {
  const paisa = (text: string) => parseMoney(text, 'x', { allowZero: true, maximum: Number.MAX_SAFE_INTEGER });
  for (const c of EXAMPLES.budget) {
    it(c.id, () => {
      const run = () => normalise(c.basis as Basis, paisa(c.low), paisa(c.high), c.days, c.party);
      if (c.error) {
        expect(code(run)).toBe(c.error);
        return;
      }
      const n = run();
      expect(n.group.map(paisaText)).toEqual(c.group);
      expect(n.personTrip.map(paisaText)).toEqual(c.person_trip);
      expect(n.personDay?.map(paisaText)).toEqual(c.person_day);
    });
  }
  for (const c of EXAMPLES.currency) {
    it(c.id, () => expect(convert(c.minor, c.exponent, c.rate)).toBe(c.paisa));
  }
});
