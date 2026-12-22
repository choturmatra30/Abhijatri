/**
 * H02: every review state and every rating-eligibility reason the server can send has its own plain
 * explanation, so a reader never sees a raw code or a generic fallback.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { STATUS_HELP, STATUS_LABEL, eligibilityText } from './reviewLabels';
import { PRIOR_MEAN, PRIOR_WEIGHT, bayesianScore } from '../destination/RatingSummary';

const models = readFileSync(fileURLToPath(new URL('../../../../backend/app/models.py', import.meta.url)), 'utf-8').replace(/\r\n/g, '\n');

/** The members of one `class X(str, enum.Enum)` in backend/app/models.py. */
function backendEnum(name: string): string[] {
  const body = models.split(`class ${name}(str, enum.Enum):`)[1]?.split(/\n\n/)[0] ?? '';
  return [...body.matchAll(/^\s+([A-Z_]+) = "/gm)].map((m) => m[1]);
}

describe('review labels (H02)', () => {
  it('explains every review state the server has', () => {
    const states = backendEnum('ReviewStatus');
    expect(states.length).toBeGreaterThan(5);
    for (const state of states) {
      expect(STATUS_LABEL, state).toHaveProperty(state);
      expect(STATUS_HELP, state).toHaveProperty(state);
      expect(STATUS_HELP[state as keyof typeof STATUS_HELP].every((text) => text.length > 10)).toBe(true);
    }
  });

  it('explains every rating-eligibility reason the server has, each differently', () => {
    const reasons = backendEnum('RatingEligibility');
    expect(reasons).toContain('ELIGIBLE');
    const fallback = eligibilityText('NOT_A_CODE');
    const texts = reasons.map((reason) => eligibilityText(reason));
    for (const [i, text] of texts.entries()) expect(text, reasons[i]).not.toEqual(fallback);
    expect(new Set(texts.map((text) => text[1])).size).toBe(reasons.length);
  });

  it('states the prior the explainer prints, and the score follows it', () => {
    expect([PRIOR_MEAN, PRIOR_WEIGHT]).toEqual([3.5, 5]);
    // 6 reviews averaging 4.5: (27 + 17.5) / 11 = 4.045…
    expect(bayesianScore({ average: 4.5, count: 6 })).toBeCloseTo(44.5 / 11, 10);
  });
});
