/** #153: every status, role and choice the server sends reads in Bangla (and English), never as a code. */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { ITEM_KIND, label, LIFECYCLE, POLICY, ROLE } from './text';

const backend = (file: string) => readFileSync(fileURLToPath(new URL(`../../../../backend/app/tours/${file}`, import.meta.url)), 'utf8');
const policy = backend('policy.py');
const tuple = (name: string) => [...(policy.match(new RegExp(`${name} = \\(([^)]*)\\)`))?.[1] ?? '').matchAll(/"([A-Z_]+)"/g)].map((m) => m[1]);
const bn = (b: string) => b;
const en = (_: string, e: string) => e;
const bangla = /[\u0980-\u09FF]/;

describe('tour labels (#153)', () => {
  const lifecycles = ['DRAFT', ...tuple('LIVE_LIFECYCLES'), ...tuple('FINAL_LIFECYCLES')];
  it.each(lifecycles)('lifecycle %s reads in Bangla', (code) => {
    expect(LIFECYCLE[code]).toBeDefined();
    expect(label(LIFECYCLE, code, bn)).toMatch(bangla);
  });

  it.each(tuple('ORGANISER_ROLES').concat('TOURMATE'))('role %s reads in Bangla', (code) => {
    expect(label(ROLE, code, bn)).toMatch(bangla);
  });

  it.each(['OPEN', 'WOMEN', 'MEN', 'STUDENTS', 'FAMILY', 'INVITE_ONLY'])('policy %s is known to the server and translated', (code) => {
    expect(backend('service.py') + policy + backend('schemas.py')).toContain(`"${code}"`);
    expect(label(POLICY, code, bn)).toMatch(bangla);
  });

  it('itinerary kinds match the server', () => {
    const kinds = [...(backend('workspace.py').match(/ITEM_KINDS = \(([^)]*)\)/)?.[1] ?? '').matchAll(/"([A-Z_]+)"/g)].map((m) => m[1]);
    expect(Object.keys(ITEM_KIND).sort()).toEqual(kinds.sort());
  });

  it('an unknown future code reads as words, not SHOUTED_CODE', () => {
    expect(label(LIFECYCLE, 'ON_HOLD', en)).toBe('On hold');
    expect(label(LIFECYCLE, null, en)).toBe('');
  });
});
