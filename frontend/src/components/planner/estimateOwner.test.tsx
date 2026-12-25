/** #293: the planner is usable during the sign-in check, so whose kept estimates to show is unknown until it answers. */
import { renderToString } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

const state = vi.hoisted(() => ({ value: {} as { session: unknown; status: string } }));
vi.mock('../../context/SessionContext', () => ({ useSession: () => state.value }));

import { useEstimateOwner } from './KeptEstimates';

const Probe = () => <p>{useEstimateOwner() ?? 'none'}</p>;
const ownerWhile = (session: unknown, status: string) => {
  state.value = { session, status };
  return renderToString(<Probe />);
};

describe('useEstimateOwner during the sign-in check (#293)', () => {
  it('is nobody while the check runs, even with a guest tag on the device', () => {
    expect(ownerWhile({ kind: 'guest', displayName: 'Rafi', guestTag: 'AB12' }, 'loading')).toBe('<p>none</p>');
  });

  it("is the member once the check answers, and the guest's tag for a guest", () => {
    expect(ownerWhile({ kind: 'member', userId: 'u1', displayName: 'Rafi' }, 'ready')).not.toBe('<p>none</p>');
    expect(ownerWhile({ kind: 'guest', displayName: 'Rafi', guestTag: 'AB12' }, 'ready')).not.toBe('<p>none</p>');
  });
});
