import { render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { InventoryPage } from './InventoryPage';
import { forecastsApi, inventoryApi } from '../services/supplyChainApi';

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ hasRole: () => true }),
}));

vi.mock('../services/supplyChainApi', () => ({
  forecastsApi: { categories: vi.fn() },
  inventoryApi: {
    scenarios: vi.fn(),
    simulate: vi.fn(),
    deleteScenario: vi.fn(),
  },
}));

describe('InventoryPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('always displays explicit SIMULATED badge and disclaimer', async () => {
    vi.mocked(forecastsApi.categories).mockResolvedValueOnce(['bed_bath_table']);
    vi.mocked(inventoryApi.scenarios).mockResolvedValueOnce([]);

    render(<InventoryPage />);

    await waitFor(() => {
      expect(screen.getAllByText('SIMULATED').length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByText(/does not contain real warehouse inventory snapshots/i)).toBeInTheDocument();
  });
});
