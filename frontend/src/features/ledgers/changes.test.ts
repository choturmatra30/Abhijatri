import { expenseDay } from './ExpenseForm';
import { describe, expect, it } from 'vitest';
import { changeRows, proposedFacts, snapshotFacts, type Facts } from './changes';

const en = (_bn: string, text: string) => text;
const bn = (text: string) => text;
const name = (id: string) => ({ a: 'Rafi', b: 'Nila' })[id] ?? id;
const base: Facts = { description: 'Dinner', amount: 90000, category: 'food', day: '2026-12-17', note: null, payers: [['a', 90000]], method: 'EQUAL', split: [['a', null], ['b', null]] };

describe('what changed in an expense', () => {
  it('shows the current and proposed amount and nothing else', () => {
    const rows = changeRows(base, proposedFacts(base, { amount: '600', _preview: [] }), en, 'en', name);
    expect(rows).toEqual([{ key: 'amount', label: 'Amount', before: '৳900.00', after: '৳600.00' }]);
  });

  it('leaves out fields that were sent but did not change', () => {
    const same = { description: 'Dinner', amount: '900.00', category: 'food', incurred_on: '2026-12-17', note: null, payers: [{ participant_id: 'a', amount: '900.00' }], split: { method: 'EQUAL', entries: [{ participant_id: 'b' }, { participant_id: 'a' }] } };
    expect(changeRows(base, proposedFacts(base, same), en, 'en', name)).toEqual([]);
  });

  it('describes a new payer, split and date', () => {
    const after = proposedFacts(base, { incurred_on: '2026-12-16', payers: [{ participant_id: 'b', amount: '900' }], split: { method: 'PERCENT', entries: [{ participant_id: 'a', value: '60' }, { participant_id: 'b', value: '40' }] } });
    const rows = changeRows(base, after, en, 'en', name);
    expect(rows.map((r) => r.key)).toEqual(['day', 'payers', 'split']);
    expect(rows[1]).toMatchObject({ before: 'Rafi', after: 'Nila' });
    expect(rows[2].after).toBe('Percent: Nila 40%, Rafi 60%');
  });

  it('compares stored revisions and writes Bangla digits', () => {
    const snap = (amount: number, share: number) => ({ description: 'Dinner', amount_paisa: amount, category: 'food', incurred_on: '2026-12-17', note: null, split_method: 'EQUAL', payers: { a: amount }, shares: { a: share, b: share }, inputs: {} });
    const rows = changeRows(snapshotFacts(snap(240000, 120000))!, snapshotFacts(snap(260000, 130000))!, bn, 'bn', name);
    expect(rows).toEqual([{ key: 'amount', label: 'পরিমাণ', before: '৳২,৪০০.০০', after: '৳২,৬০০.০০' }]);
    expect(snapshotFacts({ description: 'old' })).toBeNull();
  });
});

describe('the date a new expense starts with (CS-B2)', () => {
  const trip = { start: '2026-12-31', end: '2027-01-02' };
  it('is today, or the nearest day the ledger accepts', () => {
    expect(expenseDay(undefined, '2026-12-17')).toBe('2026-12-17');
    expect(expenseDay(trip, '2026-12-17')).toBe('2026-12-24');
    expect(expenseDay(trip, '2027-01-01')).toBe('2027-01-01');
    expect(expenseDay(trip, '2027-03-01')).toBe('2027-01-09');
  });
});
