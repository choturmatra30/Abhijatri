import { describe, expect, it } from 'vitest';
import { briefBody, hasErrors, length, toContactDrafts, tripEnd, validateBriefDraft, type BriefDraft } from './tripBriefs';

const en = (_bn: string, english: string) => english;
const draft = (over: Partial<BriefDraft> = {}): BriefDraft => ({ title: 'Cox trip', notes: '', contacts: [], ...over });

describe('validateBriefDraft', () => {
  it('accepts a title alone', () => {
    expect(hasErrors(validateBriefDraft(draft(), en))).toBe(false);
  });

  it('needs a title of at most 120 characters, counted as the server counts', () => {
    expect(validateBriefDraft(draft({ title: '   ' }), en).title).toMatch(/Enter a title/);
    expect(validateBriefDraft(draft({ title: 'ক'.repeat(120) }), en).title).toBeUndefined();
    expect(validateBriefDraft(draft({ title: 'a'.repeat(121) }), en).title).toMatch(/120/);
  });

  it('limits notes to 2,000 characters', () => {
    expect(validateBriefDraft(draft({ notes: 'x'.repeat(2001) }), en).notes).toBeTruthy();
  });

  it('checks each contact row on its own', () => {
    const errors = validateBriefDraft(
      draft({ contacts: [{ name: 'Driver', phone: '+880 1700-000000', note: '' }, { name: '', phone: '12', note: 'n'.repeat(161) }] }),
      en,
    );
    expect(errors.contacts?.[0]).toBeUndefined();
    expect(errors.contacts?.[1]?.name).toMatch(/Enter a name/);
    expect(errors.contacts?.[1]?.phone).toMatch(/6 to 20/);
    expect(errors.contacts?.[1]?.note).toMatch(/160/);
  });

  it('refuses letters in a phone number', () => {
    expect(validateBriefDraft(draft({ contacts: [{ name: 'A', phone: 'call me', note: '' }] }), en).contacts?.[0]?.phone).toBeTruthy();
  });
});

describe('briefBody', () => {
  it('trims and sends empty optional parts as null', () => {
    expect(briefBody(draft({ title: '  Trip ', notes: '  ', contacts: [{ name: ' Rafi ', phone: ' ', note: '' }] }))).toEqual({
      title: 'Trip',
      notes: null,
      contacts: [{ name: 'Rafi', phone: null, note: null }],
    });
  });

  it('round-trips server contacts into editable rows', () => {
    expect(toContactDrafts([{ name: 'A', phone: null, note: 'x' }])).toEqual([{ name: 'A', phone: '', note: 'x' }]);
  });
});

describe('helpers', () => {
  it('counts code points', () => {
    expect(length('বাংলা')).toBe(5);
  });

  it('gives the last day of the trip', () => {
    expect(tripEnd('2027-01-14', 3)).toBe('2027-01-16');
    expect(tripEnd('2027-01-14', 1)).toBe('2027-01-14');
  });
});
