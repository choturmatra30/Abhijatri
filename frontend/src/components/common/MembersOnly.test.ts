/** #292: a guest gets the Tours sign-in prompt as soon as the session says guest; nobody else is held back. */
import { describe, expect, it } from 'vitest';
import type { Session } from '../../context/SessionContext';
import { membersOnlyAccess } from './MembersOnly';

const guest: Session = { kind: 'guest', displayName: null, guestTag: null };
const member: Session = { kind: 'member', userId: 'u1', displayName: 'Rafi', email: 'r@example.com', verifiedMember: false, role: null };

describe('membersOnlyAccess (#292)', () => {
  it('shows the sign-in prompt only once the server has answered "guest"', () => {
    expect(membersOnlyAccess(guest, 'ready')).toBe('sign-in');
  });

  it('loads the page while the session is still being asked, so a member never waits for it', () => {
    expect(membersOnlyAccess(guest, 'loading')).toBe('page');
  });

  it('an unreachable server keeps the page and its own offline message', () => {
    expect(membersOnlyAccess(guest, 'unreachable')).toBe('page');
  });

  it('every signed-in member gets the page; its access check still decides verified, adult and feature on', () => {
    expect(membersOnlyAccess(member, 'ready')).toBe('page');
    expect(membersOnlyAccess({ ...member, verifiedMember: true }, 'ready')).toBe('page');
  });
});
