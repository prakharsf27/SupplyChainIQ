import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ErrorBoundary } from './ErrorBoundary';

function ThrowChunkError(): never {
  throw new Error('Failed to fetch dynamically imported module: /assets/SellersPage-old.js');
}

describe('ErrorBoundary', () => {
  it('shows reload prompt for stale lazy-chunk failures without leaking stack traces', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    render(
      <ErrorBoundary>
        <ThrowChunkError />
      </ErrorBoundary>,
    );
    expect(screen.getByRole('alert')).toHaveTextContent(/Application Updated — Reload Required/i);
    expect(screen.getByRole('button', { name: /Reload Page/i })).toBeInTheDocument();
    expect(screen.getByRole('alert').textContent).not.toContain('SellersPage-old.js');
    spy.mockRestore();
  });
});
