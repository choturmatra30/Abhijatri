/** #312 and #316: names on the tour tabs, and who sees what of the optional outside group. */
import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import type { TourWorkspace } from '../../api/tours';
import { LanguageProvider } from '../../context/LanguageContext';
import { canManageGroup, ExternalGroupCard, groupLinkError, groupWarning, JoinGroup } from './ExternalGroup';
import { fullNameOf, MemberName } from './MemberName';

const en = (_bn: string, text: string) => text;
const group = { url: 'https://chat.whatsapp.com/AbC', app: 'WHATSAPP' as const, set_at: '2026-12-26T10:00:00Z' };
const tour = (over: Partial<TourWorkspace> = {}) => ({ public_id: 'TR-1', lifecycle: 'CONFIRMED', suspended: false, permissions: [], external_group: null, ...over }) as unknown as TourWorkspace;
const html = (node: React.ReactNode) => renderToString(<LanguageProvider><MemoryRouter>{node}</MemoryRouter></LanguageProvider>);
const card = (over: Partial<TourWorkspace>) => html(<ExternalGroupCard tour={tour(over)} reload={async () => undefined} />);

beforeEach(() => { vi.stubGlobal('document', { documentElement: { lang: '' } }); });
afterEach(() => { vi.unstubAllGlobals(); });

describe('the outside group card', () => {
  it('is not there for a member of a tour without a link', () => { expect(card({})).toBe(''); });
  it('gives a member the app and a Join button; the address waits behind the warning', () => {
    const shown = card({ external_group: group });
    expect(shown).toContain('হোয়াটসঅ্যাপ');
    expect(shown).toContain('যোগ দিন');
    expect(shown).not.toContain('chat.whatsapp.com');
    expect(shown).not.toContain('লিংক সরান');
  });
  it('opens straight away once the warning was read, but asks again for a changed link', () => {
    const localStorage = { getItem: (key: string) => (key.startsWith('abhijatri_group_seen:') ? `WHATSAPP:${group.set_at}` : null), setItem: () => undefined };
    vi.stubGlobal('localStorage', localStorage);
    vi.stubGlobal('window', { localStorage });
    expect(html(<JoinGroup tourId="TR-1" group={group} />)).toContain('href="https://chat.whatsapp.com/AbC"');
    expect(html(<JoinGroup tourId="TR-1" group={{ ...group, set_at: '2027-01-01T00:00:00Z' }} />)).not.toContain('href=');
  });
  it('lets organisers add, change and remove it while the tour is confirmed or under way', () => {
    const permissions = ['tour.external_group'];
    expect(card({ permissions })).toContain('(ঐচ্ছিক)');
    expect(card({ permissions, external_group: group })).toContain('লিংক সরান');
    expect([canManageGroup(tour({ permissions })), canManageGroup(tour({ permissions, lifecycle: 'ONGOING' })), canManageGroup(tour({ permissions, lifecycle: 'RECRUITING' })), canManageGroup(tour({ permissions, suspended: true })), canManageGroup(tour())])
      .toEqual([true, true, false, false, false]);
  });
  it('warns about phone numbers and says clearly which links are refused', () => {
    expect(groupWarning(en)).toBe("Members will see each other's phone numbers there. Abhijatri can't moderate or protect messages outside the app. Keep safety reports and decisions here.");
    const refused = (code: string) => groupLinkError(new ApiError(422, 'VALIDATION_FAILED', 'x', undefined, [{ field: 'url', code }]), en);
    expect(refused('HOST_NOT_ALLOWED')).toMatch(/^Only WhatsApp, Telegram or Messenger/);
    expect(refused('INVALID_FORMAT')).toMatch(/Copy the whole group invite link/);
  });
});

describe('MemberName (#312)', () => {
  const members = [{ first_name: 'Rafi H.', name: 'Md. Rafi Hasan' }, { first_name: 'Nadia', name: 'Nadia' }];
  it('finds the full name behind a short one, and nothing when there is no more to say', () => {
    expect(['Rafi H.', 'Nadia', 'Gone', null].map((short) => fullNameOf(short, members))).toEqual(['Md. Rafi Hasan', null, null, null]);
  });
  it('offers the full name on hover and on tap', () => {
    const shown = html(<MemberName short="Rafi H." full="Md. Rafi Hasan" />);
    expect(shown).toContain('title="Md. Rafi Hasan"');
    expect(shown).toContain('aria-expanded="false"');
    expect(html(<MemberName short="Nadia" full={null} />)).toBe('<strong>Nadia</strong>');
  });
});
