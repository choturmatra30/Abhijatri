/** #303: with saved packs, the page says when the app itself cannot reopen without internet yet. */
import { renderToString } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import type { ShellState } from '../../offline/appShellReady';
import { ShellReadyNotice } from './ShellReadyNotice';

const render = (shell: ShellState) =>
  renderToString(
    <LanguageProvider>
      <ShellReadyNotice shell={shell} />
    </LanguageProvider>,
  );

describe('ShellReadyNotice (#303)', () => {
  beforeEach(() => vi.stubGlobal('document', { documentElement: { lang: '' } }));
  afterEach(() => vi.unstubAllGlobals());

  it('while installing, asks the traveller to stay connected until packs say Ready', () => {
    const html = render('installing');
    expect(html).toContain('role="status"');
    expect(html).toContain('সংযোগ রাখুন');
  });

  it('a failed install is an alert with Try again', () => {
    const html = render('failed');
    expect(html).toContain('role="alert"');
    expect(html).toContain('আবার চেষ্টা করুন');
  });

  it('says when this browser cannot reopen the app offline at all', () => {
    expect(render('unsupported')).toContain('প্রাইভেট উইন্ডো');
  });

  it('when the app was ready from the start, shows nothing but keeps the status region for later announcements', () => {
    expect(render('ready')).toBe('<div role="status" aria-live="polite" class="sr-only"></div>');
  });
});
