import React from 'react';
import { useLanguage } from '../../context/LanguageContext';
import { localDigits, westernDigits } from '../../utils/format';

/** What the form stores for typed text: Western digits; spaces and thousands commas dropped ("২৫,০০০" → "25000"). */
export function numberFieldText(typed: string): string {
  return westernDigits(typed).replace(/[\s,]/g, '');
}

type Props = Omit<React.InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange' | 'type' | 'inputMode'> & {
  /** Western digits, as the form keeps them. */
  value: string;
  onValueChange: (value: string) => void;
};

/**
 * A whole-number field that takes Bangla or Western digits (#285). `type="number"` drops Bangla digits in Chromium,
 * leaving the field empty, so this is a text field with the numeric keyboard. The form keeps Western digits, so
 * validation and requests are the same for "৪" and "4"; the field shows them in the page language. Range checks stay
 * with the form's own validation (forms using it set `noValidate`).
 */
export const NumberField: React.FC<Props> = ({ value, onValueChange, ...rest }) => {
  const { language } = useLanguage();
  return (
    <input
      {...rest}
      type="text"
      inputMode="numeric"
      autoComplete="off"
      value={localDigits(value, language)}
      onChange={(event) => onValueChange(numberFieldText(event.target.value))}
    />
  );
};
