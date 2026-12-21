import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchBackendHealth } from '../services/healthApi';
import { SystemStatusPage } from './SystemStatusPage';

vi.mock('../services/healthApi', () => ({
  fetchBackendHealth: vi.fn(),
}));

const mockedFetch = vi.mocked(fetchBackendHealth);

describe('SystemStatusPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders healthy backend and database status', async () => {
    mockedFetch.mockResolvedValueOnce({
      roundTripMs: 12.4,
      data: {
        status: 'healthy',
        service: 'SupplyChainIQ API',
        version: '0.1.0',
        environment: 'development',
        timestamp: '2026-12-21T13:21:00Z',
        uptime_seconds: 42.5,
        database: { status: 'connected', latency_ms: 1.8, error: null },
        capabilities: { bedrock_configured: false, phase: 'Phase 1 — Foundation' },
      },
    });

    render(<SystemStatusPage />);

    expect(screen.getByRole('status')).toHaveTextContent(/Checking backend API/i);

    await waitFor(() => {
      expect(screen.getByText('All foundation services are healthy')).toBeInTheDocument();
    });
    expect(screen.getByText('connected')).toBeInTheDocument();
    expect(screen.getByText('SELECT 1 latency: 1.8 ms')).toBeInTheDocument();
    expect(screen.getByText('Round-trip: 12.4 ms')).toBeInTheDocument();
    expect(screen.getByText('Not Configured')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Raw Health Payload/i }));
    expect(screen.getByText(/"service": "SupplyChainIQ API"/)).toBeInTheDocument();
  });

  it('renders degraded state when database is disconnected', async () => {
    mockedFetch.mockResolvedValueOnce({
      roundTripMs: 9.1,
      data: {
        status: 'degraded',
        service: 'SupplyChainIQ API',
        version: '0.1.0',
        environment: 'development',
        timestamp: '2026-12-21T13:21:00Z',
        uptime_seconds: 10.2,
        database: {
          status: 'disconnected',
          latency_ms: null,
          error: 'OperationalError: unable to reach PostgreSQL',
        },
        capabilities: { bedrock_configured: false, phase: 'Phase 1 — Foundation' },
      },
    });

    render(<SystemStatusPage />);

    await waitFor(() => {
      expect(
        screen.getByText('Backend is running, but database connectivity is degraded'),
      ).toBeInTheDocument();
    });
    expect(screen.getByText('disconnected')).toBeInTheDocument();
  });

  it('renders error alert when backend is unreachable', async () => {
    mockedFetch.mockRejectedValueOnce(new Error('Network Error'));

    render(<SystemStatusPage />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Backend API Unreachable');
    });
    expect(screen.getByRole('alert')).toHaveTextContent('Network Error');
  });
});
