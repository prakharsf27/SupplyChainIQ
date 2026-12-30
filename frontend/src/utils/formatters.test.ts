import {
  formatCategoryLabel,
  formatCurrencyBRL,
  formatMathText,
  formatNumber,
  formatPct,
} from './formatters';
import { describe, expect, it } from 'vitest';

describe('formatters', () => {
  it('formats numbers, currency, percentages, and null values safely', () => {
    expect(formatNumber(99252)).toBe('99,252');
    expect(formatNumber(null)).toBe('—');
    expect(formatCurrencyBRL(15815)).toContain('15,815');
    expect(formatPct(91.87, 1)).toBe('91.9%');
    expect(formatPct(undefined)).toBe('—');
  });

  it('formats category slugs into human-readable labels', () => {
    expect(formatCategoryLabel('bed_bath_table')).toBe('Bed Bath Table');
    expect(formatCategoryLabel('unknown')).toBe('N/A');
    expect(formatCategoryLabel(null)).toBe('N/A');
  });

  it('converts inline LaTeX math tokens while preserving currency and code blocks', () => {
    expect(formatMathText('High risk if probability $\\ge 0.70$ or $\\le 0.30$')).toBe(
      'High risk if probability ≥ 0.70 or ≤ 0.30',
    );
    expect(formatMathText('Formula: $100 \\times (1 - \\text{WAPE})$')).toBe(
      'Formula: 100 × (1 - WAPE)',
    );
    expect(formatMathText('Prices from $100 to $200 stay intact')).toBe(
      'Prices from $100 to $200 stay intact',
    );
    expect(formatMathText('Keep `code $\\ge 0.70$` untouched')).toBe(
      'Keep `code $\\ge 0.70$` untouched',
    );
  });
});
