import { formatCurrencyBRL, formatNumber, formatPct } from './formatters';
import { describe, expect, it } from 'vitest';

describe('formatters', () => {
  it('formats numbers, currency, percentages, and null values safely', () => {
    expect(formatNumber(99252)).toBe('99,252');
    expect(formatNumber(null)).toBe('—');
    expect(formatCurrencyBRL(15815)).toContain('15,815');
    expect(formatPct(91.87, 1)).toBe('91.9%');
    expect(formatPct(undefined)).toBe('—');
  });
});
