/** #291: the compact summary beside the planner's form on a wide window. */
import { renderToString } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import { PlanSummary } from './PlanSummary';
import type { Estimate } from '../../types/planner';

const estimate = {
  destination: { id: 'b', name: { bn: 'বান্দরবান', en: 'Bandarban' } },
  trip: { party: 2 },
  display_total: { low: 30150, expected: 32800, high: 38750 },
  display_per_person: { low: 15075, expected: 16400, high: 19375 },
} as unknown as Estimate;

const render = (props: Partial<React.ComponentProps<typeof PlanSummary>>) => {
  vi.stubGlobal('window', { localStorage: { getItem: () => 'en', setItem: () => undefined } });
  vi.stubGlobal('document', { documentElement: { lang: 'en' } });
  return renderToString(<LanguageProvider><PlanSummary estimate={null} outdated={false} onShowDetails={() => undefined} {...props} /></LanguageProvider>).replace(/<!-- -->/g, '');
};

describe('PlanSummary (#291)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows only on a wide window; narrower windows keep one column', () => {
    expect(render({})).toContain('hidden xl:flex');
  });

  it('before the first estimate, says the total will stay here', () => {
    expect(render({})).toContain('the total stays here while you adjust your choices');
  });

  it('shows the total, per person, range and the verdict for a current estimate', () => {
    const html = render({ estimate, verdict: <p>VERDICT</p> });
    expect(html).toContain('৳32,800');
    expect(html).toContain('৳16,400');
    expect(html).toContain('৳30,150 – ৳38,750');
    expect(html).toContain('VERDICT');
    expect(html).not.toContain('Previous estimate');
  });

  it('marks a previous estimate after an edit and drops the verdict', () => {
    const html = render({ estimate, outdated: true, verdict: <p>VERDICT</p> });
    expect(html).toContain('Previous estimate');
    expect(html).toContain('opacity-60');
    expect(html).not.toContain('VERDICT');
  });
});
