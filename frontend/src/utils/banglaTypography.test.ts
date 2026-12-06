import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const SRC = resolve(dirname(fileURLToPath(import.meta.url)), '..');

describe('Bangla typography safeguards (F03 / U16)', () => {
  it('resets letter-spacing and uppercase text-transform for :lang(bn) in global.css', () => {
    const css = readFileSync(resolve(SRC, 'global.css'), 'utf8');

    expect(css).toMatch(/:lang\(bn\)\[class\*='tracking-'\]\s*\{[^}]*letter-spacing:\s*normal\s*!important/);
    expect(css).toMatch(/:lang\(bn\)\.uppercase\s*\{[^}]*text-transform:\s*none\s*!important/);
  });

  it('scopes uppercase tracking-wider on ReviewsPage eyebrow to English mode', () => {
    const page = readFileSync(resolve(SRC, 'pages/ReviewsPage.tsx'), 'utf8');

    expect(page).not.toMatch(/className="[^"]*\buppercase\b[^"]*\btracking-wider\b[^"]*"/);
    expect(page).toContain("language === 'en' ? ' uppercase tracking-wider' : ''");
  });
});
