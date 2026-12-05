import { describe, expect, it } from 'vitest';
import { DOC_TYPE_LABEL, EVIDENCE_LABEL, GENDER_LABEL, OCCUPATION_LABEL, labelOf } from './verificationLabels';

const bn = (b: string) => b;
const en = (_b: string, e: string) => e;

describe('verificationLabels', () => {
  it('provides non-empty Bangla and English labels for every code', () => {
    for (const table of [DOC_TYPE_LABEL, GENDER_LABEL, OCCUPATION_LABEL, EVIDENCE_LABEL]) {
      for (const [b, e] of Object.values(table)) {
        expect(b.trim().length).toBeGreaterThan(0);
        expect(e.trim().length).toBeGreaterThan(0);
      }
    }
  });

  it('returns the localized label or falls back cleanly', () => {
    expect(labelOf(DOC_TYPE_LABEL, 'NID', bn)).toBe('জাতীয় পরিচয়পত্র (এনআইডি)');
    expect(labelOf(DOC_TYPE_LABEL, 'NID', en)).toBe('National ID');
    expect(labelOf(GENDER_LABEL, 'FEMALE', bn)).toBe('নারী');
    expect(labelOf(OCCUPATION_LABEL, 'SELF_EMPLOYED', en)).toBe('Self-employed');
    expect(labelOf(DOC_TYPE_LABEL, 'UNKNOWN_CODE', en)).toBe('UNKNOWN_CODE');
    expect(labelOf(DOC_TYPE_LABEL, null, en)).toBe('');
    expect(labelOf(DOC_TYPE_LABEL, undefined, bn)).toBe('');
  });
});
