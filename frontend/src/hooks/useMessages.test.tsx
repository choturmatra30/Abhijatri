/** #301: a form's messages are kept as how to say them and put into words in the language shown at the time. */
import { useRef } from 'react';
import { renderToString } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageProvider } from '../context/LanguageContext';
import { useFieldMessages, useMessage } from './useMessages';

/** Sets the same messages a form sets after a refused submit, then shows them. */
const Form: React.FC = () => {
  const [problem, setProblem] = useMessage();
  const [errors, setErrors] = useFieldMessages<'email'>();
  const done = useRef(false);
  if (!done.current) {
    done.current = true;
    setProblem((say) => say('অনুরোধটি সম্পন্ন করা যায়নি।', 'The request could not be completed.'));
    setErrors({ email: (say) => say('ইমেইল লিখুন।', 'Enter your email.') });
  }
  return <p>{problem} | {errors.email}</p>;
};

const render = (language: 'bn' | 'en') => {
  vi.stubGlobal('window', { localStorage: { getItem: () => language, setItem: () => undefined } });
  vi.stubGlobal('document', { documentElement: { lang: language } });
  return renderToString(<LanguageProvider><Form /></LanguageProvider>);
};

describe('useMessage and useFieldMessages (#301)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('the same stored messages read in Bangla on a Bangla page', () => {
    expect(render('bn')).toBe('<p>অনুরোধটি সম্পন্ন করা যায়নি।<!-- --> | <!-- -->ইমেইল লিখুন।</p>');
  });

  it('and in English on an English page', () => {
    expect(render('en')).toBe('<p>The request could not be completed.<!-- --> | <!-- -->Enter your email.</p>');
  });
});
