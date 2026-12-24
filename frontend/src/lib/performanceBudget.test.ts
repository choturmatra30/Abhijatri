/** #156: prerendered guide pages and the CI performance budget. */
import { describe, expect, it } from 'vitest';
import { escapeHtml, guidePageHtml, safeId } from '../../scripts/guide-html.mjs';
import { deferredInFirstLoad, firstLoad, globToRegExp, guideVisibleMs, missingDeferred, staticImports } from '../../scripts/check-performance.mjs';
import { DEFERRED_CHUNKS } from '../../scripts/shell.mjs';
import { ONLINE_ONLY_CHUNKS, SHELL_GLOB } from '../../scripts/shell.mjs';

const INDEX = '<!doctype html><html><head><title>Abhijatri</title></head><body><div id="boot-curtain" role="status"><span lang="bn">লোড</span></div><div id="root"></div></body></html>';

describe('prerendered guide (#156)', () => {
  const html = guidePageHtml(INDEX, { id: 'x', name_bn: 'সাজেক', name_en: 'Sajek', summary_bn: 'মেঘের দেশ', summary_en: 'Above the clouds' });
  it('puts the name and summary in the HTML, in both languages, before any script', () => {
    const at = html.indexOf('Above the clouds');
    expect(at).toBeGreaterThan(0);
    expect(html).toContain('<span lang="bn">সাজেক</span>');
    expect(html).toContain('<span lang="bn">মেঘের দেশ</span>');
    expect(at).toBeLessThan(html.indexOf('id="root"'));
  });
  it('keeps the boot screen the app removes, and names the guide in the title', () => {
    expect(html).toContain('<div id="boot-curtain" role="status">');
    expect(html).toContain('<title>Sajek | সাজেক · Abhijatri</title>');
  });
  it('shows one loading line, not the plain boot screen\'s as well', () => {
    expect(html.match(/লোড/g)).toHaveLength(1);
    expect(html).toContain('</article></div><div id="root">');
  });
  it('escapes guide text and refuses ids that are paths', () => {
    expect(escapeHtml('<img onerror="x">')).toBe('&lt;img onerror=&quot;x&quot;&gt;');
    expect(guidePageHtml(INDEX, { id: 'x', name_bn: '<b>', name_en: '<b>', summary_bn: null, summary_en: null })).not.toContain('<b>');
    expect(safeId('6f1c2a7e-1111-4222-8333-944444444444')).toBe(true);
    expect(safeId('../../etc')).toBe(false);
  });
  it('fails loudly when index.html has no boot screen', () => {
    expect(() => guidePageHtml('<html></html>', { id: 'x', name_bn: 'a', name_en: 'a', summary_bn: null, summary_en: null })).toThrow();
  });
});

describe('performance budget (#156)', () => {
  it('models Slow 3G: six round trips of 400 ms plus bytes at 400 kbps', () => {
    expect(guideVisibleMs(0, 0)).toBe(2400);
    expect(guideVisibleMs(50_000, 0)).toBe(3400);
    expect(guideVisibleMs(150_000, 0)).toBeGreaterThan(5000);
  });
  it('reads the shell globs like Workbox', () => {
    expect(globToRegExp('**/*.{js,css}').test('assets/a-1.js')).toBe(true);
    expect(globToRegExp('assets/leaflet-*').test('assets/leaflet-src-abc.js')).toBe(true);
    expect(globToRegExp('fonts/**').test('fonts/x.woff2')).toBe(true);
    expect(globToRegExp('assets/Community*').test('assets/ToursPage-1.js')).toBe(false);
  });
  it('finds static imports, not dynamic ones', () => {
    const code = 'import{a as b}from"./button-1.js";import"./side-2.js";export{c}from"./re-3.js";const m=()=>import("./lazy-4.js");';
    expect(staticImports(code, 'assets/Page-0.js').sort()).toEqual(['assets/button-1.js', 'assets/re-3.js', 'assets/side-2.js']);
  });
  it('never leaves the core offline pages out of the shell', () => {
    for (const page of ['DestinationDetailPage', 'PlacePage', 'PlacesSection', 'ReviewFeedSection', 'ReviewsPage', 'OfflinePacksPage', 'PlannerPage', 'SavedTripsPage', 'LedgerPages', 'LedgerView', 'index']) {
      expect(ONLINE_ONLY_CHUNKS.some((glob) => globToRegExp(glob).test(`assets/${page}-abc.js`))).toBe(false);
    }
    expect(SHELL_GLOB.globIgnores).toContain('destinations/**');
  });
});

describe('deferred code stays out of the first download (#233)', () => {
  const code: Record<string, string> = {
    'assets/index-1.js': 'import{a}from"./button-2.js";const c=()=>import("./PlanCostCard-3.js");',
    'assets/button-2.js': 'export const a=1;',
    'assets/PlanCostCard-3.js': 'import{a}from"./button-2.js";',
  };
  it('follows static imports only', () => {
    expect(firstLoad(['assets/index-1.js'], (path: string) => code[path]).sort()).toEqual(['assets/button-2.js', 'assets/index-1.js']);
  });
  it('flags a deferred file that the first download imports', () => {
    expect(deferredInFirstLoad(['assets/index-1.js', 'assets/button-2.js'])).toEqual([]);
    expect(deferredInFirstLoad(['assets/index-1.js', 'assets/PlanCostCard-3.js', 'assets/leaflet-src-9.js'])).toEqual(['assets/PlanCostCard-3.js', 'assets/leaflet-src-9.js']);
  });
  it('flags a deferred file the build no longer writes (#262: it went into the first file)', () => {
    const all = DEFERRED_CHUNKS.map((pattern: string) => pattern.replace('*', 'x1.js'));
    expect(missingDeferred(['assets/index-1.js', ...all])).toEqual([]);
    expect(missingDeferred(['assets/index-1.js', ...all.filter((file: string) => !file.startsWith('assets/PlanCostCard-'))])).toEqual(['assets/PlanCostCard-*']);
  });
});
