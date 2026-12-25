import { useCallback, useMemo, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';

export type Translate = (bn: string, en: string) => string;

/**
 * A message kept as "how to say it", not as finished text (#286, #301): it is put into words in the language shown at
 * the time, so the errors on a form change with a language switch, in place, without another submit.
 * `(say) => say('…', '…')`, `(say) => accountErrorMessage(error, say)`.
 */
export type Words = (say: Translate) => string;

/** One message (a form's problem line). Returns the text in the current language, and the setter. */
export function useMessage(): [string | null, (words: Words | null) => void] {
  const { t } = useLanguage();
  const [words, setWords] = useState<Words | null>(null);
  const set = useCallback((next: Words | null) => setWords(() => next), []);
  return [words ? words(t) : null, set];
}

/** A message per field. Returns the texts in the current language, and the setter. */
export function useFieldMessages<K extends string>(): [Partial<Record<K, string>>, (next: Partial<Record<K, Words>>) => void] {
  const { t } = useLanguage();
  const [words, setWords] = useState<Partial<Record<K, Words>>>({});
  const text = useMemo(() => {
    const out: Partial<Record<K, string>> = {};
    for (const key of Object.keys(words) as K[]) {
      const say = words[key];
      if (say) out[key] = say(t);
    }
    return out;
  }, [words, t]);
  return [text, setWords];
}
