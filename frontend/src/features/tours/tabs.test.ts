import { describe, expect, it } from 'vitest';
import { openTab, tourTabPath } from './tabs';

describe('tour tab addresses (#159)', () => {
  it('gives every tab its own address and keeps a private code', () => {
    expect(tourTabPath('TR-AB12', 'budget')).toBe('/tours/TR-AB12/budget');
    expect(tourTabPath('TR-AB12', 'overview')).toBe('/tours/TR-AB12');
    expect(tourTabPath('TR-AB12', 'safety', '?code=XY')).toBe('/tours/TR-AB12/safety?code=XY');
  });
  it('reopens the tab from the address after a reload', () => {
    expect(openTab('budget', ['overview', 'tourmates', 'budget'])).toBe('budget');
  });
  it('falls back to Overview for a tab this tour does not have', () => {
    expect(openTab('budget', ['overview', 'tourmates'])).toBe('overview');
    expect(openTab(undefined, ['overview'])).toBe('overview');
  });
});
