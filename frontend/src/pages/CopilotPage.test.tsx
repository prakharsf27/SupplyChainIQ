import { render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { CopilotPage } from './CopilotPage';
import { copilotApi } from '../services/supplyChainApi';

vi.mock('../services/supplyChainApi', () => ({
  copilotApi: {
    status: vi.fn(),
    conversations: vi.fn(),
    messages: vi.fn(),
    chat: vi.fn(),
  },
}));

describe('CopilotPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('clearly displays unavailable Phase 6 state without fake AI replies', async () => {
    vi.mocked(copilotApi.status).mockResolvedValueOnce({
      provider: 'unavailable',
      bedrock_configured: false,
      available_tools: ['get_dashboard_summary', 'get_top_delay_states'],
      message: 'Amazon Bedrock integration is scheduled for Phase 6.',
    });
    vi.mocked(copilotApi.conversations).mockResolvedValueOnce([]);

    render(<CopilotPage />);

    await waitFor(() => {
      expect(screen.getByText(/Awaiting Phase 6 Amazon Bedrock integration/i)).toBeInTheDocument();
    });
    expect(screen.getByText('Provider: unavailable')).toBeInTheDocument();
    expect(screen.getByText(/get_dashboard_summary/)).toBeInTheDocument();
  });
});
