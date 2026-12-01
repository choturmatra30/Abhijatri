import { describe, expect, it } from 'vitest';
import { staffPageAccess } from './StaffOnly';
import type { Session } from '../../context/SessionContext';

const member = (role: 'moderator' | 'superadmin' | null): Session => ({
  kind: 'member',
  userId: 'u1',
  displayName: 'Rafi',
  email: 'rafi@example.com',
  verifiedMember: true,
  role,
});

describe('staffPageAccess (the /health guard)', () => {
  it('waits while the session is still being checked', () => {
    expect(staffPageAccess(member('superadmin'), 'loading')).toBe('wait');
  });

  it('sends a guest away, named or not', () => {
    expect(staffPageAccess({ kind: 'guest', displayName: 'Abdullah', guestTag: '9KT3S-BTESX' }, 'ready')).toBe('leave');
    expect(staffPageAccess({ kind: 'guest', displayName: null, guestTag: null }, 'ready')).toBe('leave');
  });

  it('sends a member without a staff role away, verified or not', () => {
    expect(staffPageAccess(member(null), 'ready')).toBe('leave');
  });

  it('shows the page to a moderator or a superadmin', () => {
    expect(staffPageAccess(member('moderator'), 'ready')).toBe('show');
    expect(staffPageAccess(member('superadmin'), 'ready')).toBe('show');
  });

  it('sends everyone away when the server cannot confirm the session', () => {
    expect(staffPageAccess({ kind: 'guest', displayName: null, guestTag: null }, 'unreachable')).toBe('leave');
  });
});
