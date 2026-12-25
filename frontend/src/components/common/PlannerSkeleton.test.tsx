/** #296: one loading shape for the planner while its code and its price list load. */
import { renderToString } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import { PlannerSkeleton } from './StatusViews';

const render = (language: 'bn' | 'en', heading?: boolean) => {
  vi.stubGlobal('window', { localStorage: { getItem: () => language, setItem: () => undefined }, addEventListener: () => undefined, removeEventListener: () => undefined });
  vi.stubGlobal('document', { documentElement: { lang: language } });
  return renderToString(<LanguageProvider><PlannerSkeleton heading={heading} /></LanguageProvider>);
};
const count = (html: string, needle: string) => html.split(needle).length - 1;

describe('PlannerSkeleton (#296)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('has one busy live region with the same words in both waits', () => {
    for (const heading of [true, false]) {
      const html = render('en', heading);
      expect(count(html, 'role="status"')).toBe(1);
      expect(html).toContain('aria-busy="true"');
      expect(html).toContain('Loading the cost planner…');
    }
    expect(render('bn')).toContain('খরচ পরিকল্পনা লোড হচ্ছে…');
  });

  it("holds the heading's place only while the page's code loads (the page draws its own heading)", () => {
    expect(count(render('en', true), 'h-5 flex items-center')).toBe(4); // English summary: 4 lines on a phone
    expect(count(render('bn', true), 'h-5 flex items-center')).toBe(3); // Bangla: 3
    expect(count(render('en', false), 'h-5 flex items-center')).toBe(0);
  });

  it('turns the spinner only when motion is allowed', () => {
    expect(render('en')).toContain('motion-safe:animate-spin');
    expect(render('en')).not.toContain('animate-pulse');
  });
});
