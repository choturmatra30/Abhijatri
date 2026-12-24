/** #285: the planner's number fields take Bangla digits; type="number" left them empty in Chromium. */
import { renderToString } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../../context/LanguageContext';
import { NumberField, numberFieldText } from './NumberField';

describe('NumberField (#285)', () => {
  beforeEach(() => vi.stubGlobal('document', { documentElement: { lang: '' } }));
  afterEach(() => vi.unstubAllGlobals());

  it('stores Western digits for either digit set, without spaces or thousands commas', () => {
    expect(numberFieldText('৪')).toBe('4');
    expect(numberFieldText('২৫,০০০')).toBe('25000');
    expect(numberFieldText(' 25 000 ')).toBe('25000');
    expect(numberFieldText('৪.৫')).toBe('4.5'); // kept, so the form says it is not a whole number
  });

  it('is a text field with the numeric keyboard, showing the number in Bangla on a Bangla page', () => {
    const html = renderToString(
      <LanguageProvider>
        <NumberField id="planner-party" value="4" onValueChange={() => undefined} />
      </LanguageProvider>,
    );
    expect(html).toContain('type="text"');
    expect(html).toContain('inputMode="numeric"');
    expect(html).toContain('value="৪"');
  });
});
