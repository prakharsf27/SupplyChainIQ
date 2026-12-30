import { render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ForecastsPage } from './ForecastsPage';
import { dashboardApi, forecastsApi } from '../services/supplyChainApi';

const mockUseAuth = vi.fn();
vi.mock('../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

vi.mock('../services/supplyChainApi', () => ({
  forecastsApi: {
    categories: vi.fn(),
    history: vi.fn(),
    historyRows: vi.fn(),
    generate: vi.fn(),
  },
  dashboardApi: {
    trends: vi.fn(),
  },
}));

describe('ForecastsPage', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    if (!globalThis.ResizeObserver) {
      globalThis.ResizeObserver = class {
        observe() {}
        unobserve() {}
        disconnect() {}
      };
    }
    mockUseAuth.mockReturnValue({
      user: { id: 'u1', email: 'viewer@example.com', full_name: 'Viewer', role: 'viewer' },
      hasRole: () => false,
    });
  });

  it('auto-loads latest saved forecast for viewer while keeping generate restricted', async () => {
    vi.mocked(forecastsApi.categories).mockResolvedValueOnce(['bed_bath_table']);
    vi.mocked(forecastsApi.history).mockResolvedValueOnce([
      {
        id: 'run-1',
        horizon_label: '30d',
        horizon_weeks: 4,
        category_filter: null,
        total_predicted_units: 420.5,
        created_at: '2026-12-23T19:46:46Z',
      },
    ]);
    vi.mocked(forecastsApi.historyRows).mockResolvedValueOnce([
      {
        category_name_en: 'bed_bath_table',
        week_start_date: '2018-08-27',
        horizon_step: 1,
        predicted_qty: 120.5,
        lower_80: 90.0,
        upper_80: 155.0,
        lower_95: 70.0,
        upper_95: 180.0,
      },
      {
        category_name_en: 'bed_bath_table',
        week_start_date: '2018-09-03',
        horizon_step: 2,
        predicted_qty: 300.0,
        lower_80: 250.0,
        upper_80: 360.0,
        lower_95: 210.0,
        upper_95: 400.0,
      },
    ]);
    vi.mocked(dashboardApi.trends).mockResolvedValueOnce([
      { period: '2018-08-20', order_count: 100, item_quantity: 115, gross_revenue: 12000 },
    ]);

    render(<ForecastsPage />);

    await waitFor(() => {
      expect(forecastsApi.historyRows).toHaveBeenCalledWith('run-1');
    });
    await waitFor(() => {
      expect(screen.getAllByText('420.5').length).toBeGreaterThanOrEqual(2);
    });
    expect(screen.getByText(/Saved Forecast Run: All 74 Categories/i)).toBeInTheDocument();
    expect(screen.getByText('Viewer: Read-only')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Generate Forecast/i })).toBeDisabled();
  });
});
