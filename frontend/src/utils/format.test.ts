import { describe, expect, it } from 'vitest';
import { formatNumber, localDigits, pick, pickLang, westernDigits } from './format';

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

describe('fallback text keeps its own language (M1-27)', () => {
  it('names the fallback language only when the other one is shown', () => {
    expect(pick('bn', '', 'Sajek')).toBe('Sajek');
    expect(pickLang('bn', '', 'Sajek')).toBe('en');
    expect(pickLang('en', 'সাজেক', null)).toBe('bn');
    expect(pickLang('bn', 'সাজেক', 'Sajek')).toBeUndefined();
    expect(pickLang('en', 'সাজেক', 'Sajek')).toBeUndefined();
    expect(pickLang('bn', null, null)).toBeUndefined();
  });
});

describe('westernDigits (#285)', () => {
  it('turns every Bangla digit into its Western one and leaves the rest', () => {
    expect(westernDigits('০১২৩৪৫৬৭৮৯')).toBe('0123456789');
    expect(westernDigits('৳২৫,০০০ and 4')).toBe('৳25,000 and 4');
  });
});
