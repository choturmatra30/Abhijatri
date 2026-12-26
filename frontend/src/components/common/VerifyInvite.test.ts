/** The verification card (#197, #322): who sees which card, which ones can be closed, and no memory of a close. */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { canClose, clearOldSnoozes, inviteCard } from './VerifyInvite';
import type { VerificationMine } from '../../types';

const mine = (over: Partial<VerificationMine> = {}): VerificationMine => ({
  verified_member: false, verification: null, attributes: null, emergency_contact: null, email_verified: true, cooldown_until: null, banned_until: null, case: null, ...over,
});
type State = NonNullable<VerificationMine['verification']>['state'];
const verification = (state: State, until: string | null = null) => ({ state, decided_at: null, renewal_due_at: until });
const reason = { code: 'use-new-form', bn: 'নতুন ফর্ম', en: 'Use the new form' };
const latest = (state: string, steps: Record<string, boolean> = {}) =>
  ({ state, required_steps: ['eligibility', 'personal', 'phone'], steps, decision_reason: state === 'rejected' ? reason : null }) as unknown as VerificationMine['case'];

describe('inviteCard', () => {
  it('invites a member who never applied, withdrew, or let a draft expire', () => {
    expect(inviteCard(null)).toBeNull();
    for (const value of [mine(), mine({ case: latest('withdrawn') }), mine({ case: latest('expired') }), mine({ verification: verification('incomplete') })]) {
      expect(inviteCard(value)).toEqual({ kind: 'invite' });
    }
  });
  it('shows nothing to a Verified Member, or after a ban or a revocation', () => {
    expect(inviteCard(mine({ verified_member: true, verification: verification('active'), case: latest('approved') }))).toBeNull();
    expect(inviteCard(mine({ banned_until: '2027-01-01', case: latest('rejected') }))).toBeNull();
    expect(inviteCard(mine({ verification: verification('revoked'), case: latest('rejected') }))).toBeNull();
  });
  it("shows an open application's state instead, and that card cannot be closed", () => {
    const cards = [mine({ case: latest('draft', { eligibility: true, personal: true }) }), mine({ case: latest('in_review') }), mine({ case: latest('needs_clarification') })].map(inviteCard);
    expect(cards).toEqual([{ kind: 'continue', done: 2, total: 3 }, { kind: 'review' }, { kind: 'answer' }]);
    expect(cards.map((card) => canClose(card!))).toEqual([false, false, false]);
  });
  it('tells a rejected member why, when to apply again, and whether an appeal is open', () => {
    expect(inviteCard(mine({ case: latest('rejected'), cooldown_until: '2027-01-24T10:00:00Z', appeal: { deadline_at: '2027-01-20T10:00:00Z', open: true, state: null } })))
      .toEqual({ kind: 'rejected', reason, again: '2027-01-24T10:00:00Z', appeal: true });
    const later = inviteCard(mine({ case: latest('rejected'), appeal: { deadline_at: '2026-12-01T10:00:00Z', open: false, state: 'upheld' } }));
    expect(later).toEqual({ kind: 'rejected', reason, again: null, appeal: false });
    expect(canClose(later!)).toBe(true);
  });
  it('asks for a renewal while it is due and after it lapsed, unless one is already under way', () => {
    expect(inviteCard(mine({ verified_member: true, verification: verification('renewal_due', '2027-01-10T00:00:00Z'), case: latest('approved') }))).toEqual({ kind: 'renewal', lapsed: false, until: '2027-01-10T00:00:00Z' });
    expect(inviteCard(mine({ verification: verification('lapsed', '2026-12-01T00:00:00Z') }))).toMatchObject({ kind: 'renewal', lapsed: true });
    expect(inviteCard(mine({ verified_member: true, verification: verification('renewal_due'), case: latest('submitted') }))).toEqual({ kind: 'review' });
  });
});

describe('closing', () => {
  it('is not remembered on the device, and old memories are cleared', () => {
    const code = readFileSync(fileURLToPath(new URL('./VerifyInvite.tsx', import.meta.url)), 'utf8');
    expect(code).not.toMatch(/writeStored|setItem/);
    const kept = new Map([['abhijatri_verify_invite:u1', '{}'], ['abhijatri_language', 'bn'], ['abhijatri_verify_invite:u2', '{}']]);
    clearOldSnoozes({ get length() { return kept.size; }, key: (i) => [...kept.keys()][i] ?? null, removeItem: (key) => { kept.delete(key); } });
    expect([...kept.keys()]).toEqual(['abhijatri_language']);
  });
});
