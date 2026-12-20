/**
 * Money for the Cost Splitter (Features/Cost-Splitter-System-Design.md 11.3, fixes B1).
 *
 * Every amount is an integer number of paisa. Text is parsed digit by digit, never through a binary
 * float, so "0.29" is 29 paisa (CST-U03). Bangla digits and thousands or lakh commas are accepted
 * (CST-U01). The API receives decimal strings ("1200.50"), never JSON numbers with a fraction.
 */

import type { Language } from '../../types';

export const MAX_EXPENSE_PAISA = 100_000_000; // ৳10,00,000.00 (CS-B2)

export type MoneyProblem = 'REQUIRED' | 'INVALID_VALUE' | 'TOO_PRECISE' | 'OUT_OF_RANGE';

export class InputError extends Error {
  constructor(readonly field: string, readonly code: string) {
    super(`${field}: ${code}`);
    this.name = 'InputError';
  }
}

const BANGLA = '০১২৩৪৫৬৭৮৯';
// Whole part: plain digits, Western thousands (1,234,567) or lakh grouping (12,34,567). The last comma group
// always has three digits, so "12,34" or "5,50" is refused, never read as whole taka (issue #119).
const NUMBER = /^(\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d+)(?:\.(\d+))?$/;

/** Bangla digits to Latin; anything else unchanged. */
export function latinDigits(text: string): string {
  return text.replace(/[০-৯]/g, (d) => String(BANGLA.indexOf(d)));
}

/** Latin digits to Bangla, for display in Bangla. */
export function banglaDigits(text: string): string {
  return text.replace(/[0-9]/g, (d) => BANGLA[Number(d)]);
}

/** Decimal text to an integer scaled by 10^places, or an InputError (the server's rules, 11.3). */
export function parseScaled(value: unknown, places: number, field = 'amount'): number {
  if (typeof value === 'number' && !Number.isInteger(value)) throw new InputError(field, 'INVALID_VALUE'); // floats refused
  if (typeof value !== 'string' && typeof value !== 'number') {
    if (value === null || value === undefined) throw new InputError(field, 'REQUIRED');
    throw new InputError(field, 'INVALID_VALUE');
  }
  const raw = latinDigits(String(value).trim());
  if (raw === '') throw new InputError(field, 'REQUIRED');
  const match = NUMBER.exec(raw);
  if (!match) throw new InputError(field, raw.startsWith('-') && NUMBER.test(raw.slice(1)) ? 'OUT_OF_RANGE' : 'INVALID_VALUE');
  const fraction = match[2] ?? '';
  if (fraction.length > places) throw new InputError(field, 'TOO_PRECISE');
  const whole = match[1].replace(/,/g, '');
  if (whole.length > 12) throw new InputError(field, 'OUT_OF_RANGE');
  return Number(whole) * 10 ** places + Number(fraction.padEnd(places, '0') || '0');
}

/** BDT text to paisa. */
export function parseMoney(value: unknown, field = 'amount', { allowZero = false, maximum = MAX_EXPENSE_PAISA } = {}): number {
  const paisa = parseScaled(value, 2, field);
  if (paisa < 0 || (paisa === 0 && !allowZero) || paisa > maximum) throw new InputError(field, 'OUT_OF_RANGE');
  return paisa;
}

/** The problem with a typed amount, or null when it is usable. */
export function moneyProblem(value: string, options?: { allowZero?: boolean }): MoneyProblem | null {
  try {
    parseMoney(value, 'amount', options);
    return null;
  } catch (error) {
    return error instanceof InputError ? (error.code as MoneyProblem) : 'INVALID_VALUE';
  }
}

/** Paisa to the API's decimal string: 120050 -> "1200.50", -30000 -> "-300.00". */
export function paisaText(paisa: number): string {
  const sign = paisa < 0 ? '-' : '';
  const abs = Math.abs(paisa);
  return `${sign}${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, '0')}`;
}

/** South Asian grouping: 1234567 -> "12,34,567". */
function lakhGroups(whole: string): string {
  if (whole.length <= 3) return whole;
  const last = whole.slice(-3);
  const rest = whole.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',');
  return `${rest},${last}`;
}

/**
 * Paisa for people to read: "৳১২,০০০.৫০" in Bangla, "৳12,000.50" in English. Paisa are shown only
 * when there are any, so whole amounts stay short. `signed` adds "+" for positive amounts.
 */
export function formatTaka(paisa: number, language: Language, { signed = false, alwaysPaisa = false } = {}): string {
  const abs = Math.abs(paisa);
  const whole = lakhGroups(String(Math.floor(abs / 100)));
  const part = abs % 100;
  const text = `৳${whole}${part || alwaysPaisa ? `.${String(part).padStart(2, '0')}` : ''}`;
  const sign = paisa < 0 ? '−' : signed && paisa > 0 ? '+' : '';
  const shown = `${sign}${text}`;
  return language === 'bn' ? banglaDigits(shown) : shown;
}

/** A count or plain number in the page's digits. */
export function digits(value: number | string, language: Language): string {
  return language === 'bn' ? banglaDigits(String(value)) : String(value);
}
