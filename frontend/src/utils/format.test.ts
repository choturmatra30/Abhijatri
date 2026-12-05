import { describe, expect, it } from 'vitest';
import { formatNumber, localDigits } from './format';

describe('numbers in the page language (M1-26)', () => {
  it('formats counts with Bangla numerals in Bangla', () => {
    expect(formatNumber(12, 'bn')).toBe('১২');
    expect(formatNumber(12, 'en')).toBe('12');
  });

  it('converts the digits of fixed-form strings only in Bangla', () => {
    expect(localDigits('1:05', 'bn')).toBe('১:০৫');
    expect(localDigits('1:05', 'en')).toBe('1:05');
  });
});
