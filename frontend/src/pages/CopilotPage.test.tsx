import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { CopilotPage } from './CopilotPage';
import { copilotApi } from '../services/supplyChainApi';

vi.mock('../services/supplyChainApi', () => ({
  copilotApi: {
    status: vi.fn(),
    createConversation: vi.fn(),
    conversations: vi.fn(),
    renameConversation: vi.fn(),
    deleteConversation: vi.fn(),
    messages: vi.fn(),
    chat: vi.fn(),
  },
}));

describe('CopilotPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    Element.prototype.scrollIntoView = vi.fn();
  });

  it('displays Gemini active state and renders markdown chat responses', async () => {
    vi.mocked(copilotApi.status).mockResolvedValueOnce({
      provider: 'gemini',
      gemini_configured: true,
      bedrock_configured: false,
      model_name: 'gemini-2.5-flash',
      available_tools: ['get_dashboard_kpis', 'get_delivery_delay_analysis'],
      message: 'Connected to Google Gemini.',
    });
    vi.mocked(copilotApi.conversations).mockResolvedValue([]);
    vi.mocked(copilotApi.chat).mockResolvedValueOnce({
      conversation_id: 'conv-1',
      conversation_title: 'Delay Check',
      provider: 'gemini',
      model_name: 'gemini-2.5-flash',
      tools_used: ['get_delivery_delay_analysis'],
      user_message: {
        id: 'm1',
        role: 'user',
        content: 'Why are shipments getting delayed?',
        tool_sources: null,
        provider: 'user',
        created_at: '2026-12-29T13:45:00Z',
      },
      assistant_message: {
        id: 'm2',
        role: 'assistant',
        content: '**Historical Olist (2016–2018):** Delay rate is 8.1%.',
        tool_sources: { get_delivery_delay_analysis: {} },
        provider: 'gemini',
        model_name: 'gemini-2.5-flash',
        response_metadata: {
          latency_ms: 410,
          tools_used: ['get_delivery_delay_analysis'],
          data_origins: ['historical_olist_2016_2018'],
        },
        created_at: '2026-12-29T13:45:01Z',
      },
    });

    render(<CopilotPage />);

    await waitFor(() => {
      expect(screen.getByText(/Gemini Copilot Active \(gemini-2.5-flash\)/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Why are shipments getting delayed\?/i }));

    await waitFor(() => {
      expect(screen.getByText(/Historical Olist \(2016–2018\):/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/1 tool\(s\) used/i)).toBeInTheDocument();
  });

  it('shows unavailable banner honestly when Gemini is unconfigured', async () => {
    vi.mocked(copilotApi.status).mockResolvedValueOnce({
      provider: 'unavailable',
      gemini_configured: false,
      bedrock_configured: false,
      model_name: null,
      available_tools: ['get_dashboard_kpis'],
      message: 'GEMINI_API_KEY is not configured.',
    });
    vi.mocked(copilotApi.conversations).mockResolvedValueOnce([]);

    render(<CopilotPage />);

    await waitFor(() => {
      expect(screen.getByText(/AI Provider Unavailable/i)).toBeInTheDocument();
    });
    expect(screen.getByText('Provider: unavailable')).toBeInTheDocument();
  });

  it('shows error banner and retry button on API failure', async () => {
    vi.mocked(copilotApi.status).mockResolvedValue({
      provider: 'gemini',
      gemini_configured: true,
      bedrock_configured: false,
      model_name: 'gemini-2.5-flash',
      available_tools: ['get_dashboard_kpis'],
      message: 'Connected',
    });
    vi.mocked(copilotApi.conversations).mockResolvedValue([]);
    vi.mocked(copilotApi.chat).mockRejectedValueOnce(new Error('Gemini rate limit reached'));

    render(<CopilotPage />);

    await waitFor(() => {
      expect(screen.getByText(/Gemini Copilot Active/i)).toBeInTheDocument();
    });

    fireEvent.change(
      screen.getByPlaceholderText(/Ask about delivery delays/i),
      { target: { value: 'Summarize KPIs' } },
    );
    fireEvent.click(screen.getByRole('button', { name: /^Send$/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Gemini rate limit reached');
    });
    expect(screen.getAllByRole('button', { name: /Retry/i }).length).toBeGreaterThanOrEqual(1);
  });
});
