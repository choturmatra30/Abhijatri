import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { LEGAL_VERSION } from './LegalDocument';

const SRC = resolve(dirname(fileURLToPath(import.meta.url)), '../..');

describe('Legal pages (Privacy, Terms, Takedown)', () => {
  it('uses an ISO calendar date for LEGAL_VERSION', () => {
    expect(LEGAL_VERSION).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it('registers /privacy, /terms and /takedown in App.tsx and links them in Sidebar.tsx', () => {
    const app = readFileSync(resolve(SRC, 'App.tsx'), 'utf8');
    const sidebar = readFileSync(resolve(SRC, 'components/layout/Sidebar.tsx'), 'utf8');

    for (const route of ['privacy', 'terms', 'takedown']) {
      expect(app).toContain(`path="${route}"`);
      expect(sidebar).toContain(`to="/${route}"`);
    }
  });
});
