/** #233: a deferred part holds its place and loads nothing until it nears the screen. */
import { renderToString } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import { WhenNear } from './WhenNear';

describe('WhenNear (#233)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('renders only its placeholder at first and does not start loading the code', () => {
    vi.stubGlobal('document', { documentElement: { lang: '' } });
    const load = vi.fn(async () => (props: { name: string }) => <p>{props.name}</p>);
    const html = renderToString(
      <LanguageProvider>
        <WhenNear className="min-h-40" load={load} props={{ name: 'খরচের হিসাব' }} />
      </LanguageProvider>,
    );
    expect(html).toBe('<div class="min-h-40"></div>');
    expect(load).not.toHaveBeenCalled();
  });
});
