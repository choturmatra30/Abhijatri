/** #300: a guest's sign-in state on a members-only page has a page heading, so the boot screen lifts without its 2.5 s limit. */
import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import { SignInRequired } from './SignInRequired';

const render = (language: 'bn' | 'en') => {
  vi.stubGlobal('window', { localStorage: { getItem: () => language, setItem: () => undefined } });
  vi.stubGlobal('document', { documentElement: { lang: language } });
  return renderToString(
    <MemoryRouter initialEntries={['/ledgers']}>
      <LanguageProvider>
        <SignInRequired title={['খরচের খাতা', 'Ledgers']} message={['খরচের খাতা ব্যবহার করতে সাইন ইন করুন।', 'Sign in to use ledgers.']} />
      </LanguageProvider>
    </MemoryRouter>,
  );
};

describe('SignInRequired (#300)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('draws a page heading (what the boot screen waits for), the reason and a sign-in link', () => {
    const html = render('en');
    expect(html).toMatch(/<h1[^>]*>Ledgers<\/h1>/);
    expect(html).toContain('Sign in to use ledgers.');
    expect(html).toMatch(/<a[^>]*href="\/login"/);
  });

  it('in Bangla too', () => {
    expect(render('bn')).toMatch(/<h1[^>]*>খরচের খাতা<\/h1>/);
  });

  it('shows nothing that is still loading, so the boot screen does not keep waiting', () => {
    expect(render('en')).not.toContain('aria-busy');
  });
});
