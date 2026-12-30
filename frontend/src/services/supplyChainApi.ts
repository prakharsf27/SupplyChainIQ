import { apiClient } from './apiClient';
import type {
  BacktestEvaluationResponse,
  BacktestOptionsResponse,
  CategoryPerformanceItem,
  CopilotChatResponse,
  CopilotConversationSummary,
  CopilotMessageItem,
  CopilotStatus,
  DashboardSummary,
  DeliveryPredictionInput,
  DeliveryPredictionResponse,
  DeliveryStatusStat,
  DeliveryTimeBucket,
  DemandTrendPoint,
  ForecastRow,
  ForecastRunResponse,
  ForecastRunSummary,
  HorizonLabel,
  InventoryScenarioResult,
  InventorySimulationInput,
  ModelMetricItem,
  ModelRegistryItem,
  PaginatedResponse,
  PipelineRunItem,
  PredictionHistoryItem,
  QualityReport,
  ReportHistoryItem,
  ReportType,
  SellerDetail,
  SellerGeoStat,
  SellerMethodology,
  SellerRankingItem,
  SellerSummaryResponse,
  ShipmentDetail,
  ShipmentItem,
  StateDeliveryStat,
  TokenResponse,
  User,
  UserRole,
} from '../types/api';

// Auth & Users
export const authApi = {
  login: (email: string, password: string) =>
    apiClient.post<TokenResponse>('/auth/login', { email, password }).then((r) => r.data),
  register: (email: string, full_name: string, password: string) =>
    apiClient
      .post<TokenResponse>('/auth/register', { email, full_name, password })
      .then((r) => r.data),
  logout: () => apiClient.post('/auth/logout').then((r) => r.data),
  me: () => apiClient.get<User>('/auth/me').then((r) => r.data),
  listUsers: () => apiClient.get<User[]>('/auth/users').then((r) => r.data),
  updateUser: (userId: string, payload: { role: UserRole; is_active?: boolean }) =>
    apiClient.patch<User>(`/auth/users/${userId}`, payload).then((r) => r.data),
};

// Executive Dashboard
export const dashboardApi = {
  summary: (params?: { start_date?: string; end_date?: string; category?: string }) =>
    apiClient.get<DashboardSummary>('/dashboard/summary', { params }).then((r) => r.data),
  trends: (params?: {
    start_date?: string;
    end_date?: string;
    category?: string;
    granularity?: 'week' | 'month';
  }) => apiClient.get<DemandTrendPoint[]>('/dashboard/trends', { params }).then((r) => r.data),
  categories: (params?: { start_date?: string; end_date?: string; limit?: number }) =>
    apiClient
      .get<CategoryPerformanceItem[]>('/dashboard/categories', { params })
      .then((r) => r.data),
  deliveryByState: (params?: { start_date?: string; end_date?: string }) =>
    apiClient
      .get<StateDeliveryStat[]>('/dashboard/delivery-by-state', { params })
      .then((r) => r.data),
  sellerSummary: (params?: { top_n?: number; min_orders?: number }) =>
    apiClient.get<SellerSummaryResponse>('/dashboard/seller-summary', { params }).then((r) => r.data),
};

// Shipments
export const shipmentsApi = {
  list: (params: Record<string, string | number | boolean | undefined>) =>
    apiClient.get<PaginatedResponse<ShipmentItem>>('/shipments', { params }).then((r) => r.data),
  detail: (orderId: string) =>
    apiClient.get<ShipmentDetail>(`/shipments/${encodeURIComponent(orderId)}`).then((r) => r.data),
  statusStats: () => apiClient.get<DeliveryStatusStat[]>('/shipments/stats/status').then((r) => r.data),
  stateStats: (params?: { start_date?: string; end_date?: string }) =>
    apiClient.get<StateDeliveryStat[]>('/shipments/stats/by-state', { params }).then((r) => r.data),
  deliveryTimeBuckets: () =>
    apiClient.get<DeliveryTimeBucket[]>('/shipments/stats/delivery-time').then((r) => r.data),
};

// Sellers
export const sellersApi = {
  list: (params: Record<string, string | number | undefined>) =>
    apiClient.get<PaginatedResponse<SellerRankingItem>>('/sellers', { params }).then((r) => r.data),
  detail: (sellerId: string) =>
    apiClient.get<SellerDetail>(`/sellers/${encodeURIComponent(sellerId)}`).then((r) => r.data),
  geo: () => apiClient.get<SellerGeoStat[]>('/sellers/geo').then((r) => r.data),
  methodology: () => apiClient.get<SellerMethodology>('/sellers/methodology').then((r) => r.data),
};

// Demand Forecasting
export const forecastsApi = {
  categories: () => apiClient.get<string[]>('/forecasts/categories').then((r) => r.data),
  generate: (payload: { horizon: HorizonLabel; categories?: string[]; persist?: boolean }) =>
    apiClient.post<ForecastRunResponse>('/forecasts/generate', payload).then((r) => r.data),
  history: (limit = 25) =>
    apiClient.get<ForecastRunSummary[]>('/forecasts/history', { params: { limit } }).then((r) => r.data),
  historyRows: (runId: string) =>
    apiClient.get<ForecastRow[]>(`/forecasts/history/${runId}`).then((r) => r.data),
  backtestOptions: () =>
    apiClient.get<BacktestOptionsResponse>('/forecasts/backtest/options').then((r) => r.data),
  backtest: (params: {
    cutoff_date: string;
    horizon: HorizonLabel;
    category?: string;
    eval_weeks?: number;
  }) =>
    apiClient
      .get<BacktestEvaluationResponse>('/forecasts/backtest', { params })
      .then((r) => r.data),
};

// Delivery Delay Prediction
export const predictionsApi = {
  predictOne: (payload: DeliveryPredictionInput) =>
    apiClient.post<DeliveryPredictionResponse>('/predictions/delivery', payload).then((r) => r.data),
  predictBatch: (orders: DeliveryPredictionInput[]) =>
    apiClient
      .post<{
        count: number;
        model_name: string;
        model_version: string;
        predictions: DeliveryPredictionResponse[];
      }>('/predictions/delivery/batch', { orders })
      .then((r) => r.data),
  history: (params?: { limit?: number; risk_level?: string }) =>
    apiClient
      .get<PredictionHistoryItem[]>('/predictions/delivery/history', { params })
      .then((r) => r.data),
};

// Inventory Optimizer (Simulated)
export const inventoryApi = {
  simulate: (payload: InventorySimulationInput) =>
    apiClient.post<InventoryScenarioResult>('/inventory/simulate', payload).then((r) => r.data),
  scenarios: () =>
    apiClient.get<InventoryScenarioResult[]>('/inventory/scenarios').then((r) => r.data),
  deleteScenario: (scenarioId: string) =>
    apiClient.delete(`/inventory/scenarios/${scenarioId}`).then(() => undefined),
};

// Reports (CSV / PDF Blob Download)
export const reportsApi = {
  generate: async (payload: {
    report_type: ReportType;
    format: 'csv' | 'pdf';
    start_date?: string;
    end_date?: string;
    category?: string;
    limit?: number;
  }) => {
    const response = await apiClient.post('/reports/generate', payload, {
      responseType: 'blob',
    });
    const disposition = String(response.headers['content-disposition'] || '');
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] || `supplychainiq_${payload.report_type}.${payload.format}`;
    const mimeType = String(
      response.headers['content-type'] ||
        (payload.format === 'pdf' ? 'application/pdf' : 'text/csv; charset=utf-8'),
    );
    return { blob: response.data as Blob, filename, mimeType };
  },
  history: () => apiClient.get<ReportHistoryItem[]>('/reports/history').then((r) => r.data),
};

// Admin Pipeline & Model Monitoring
export const pipelineApi = {
  latest: () => apiClient.get<PipelineRunItem | null>('/pipeline/latest').then((r) => r.data),
  runs: () => apiClient.get<PipelineRunItem[]>('/pipeline/runs').then((r) => r.data),
  tableCounts: () => apiClient.get<Record<string, number>>('/pipeline/table-counts').then((r) => r.data),
  qualityReport: () => apiClient.get<QualityReport>('/pipeline/quality-report').then((r) => r.data),
  models: () => apiClient.get<ModelRegistryItem[]>('/models').then((r) => r.data),
  modelMetrics: (modelId: string) =>
    apiClient.get<ModelMetricItem[]>(`/models/${modelId}/metrics`).then((r) => r.data),
};

// GenAI Copilot (Google Gemini)
export const copilotApi = {
  status: () => apiClient.get<CopilotStatus>('/copilot/status').then((r) => r.data),
  createConversation: (title = 'New conversation') =>
    apiClient
      .post<CopilotConversationSummary>('/copilot/conversations', { title })
      .then((r) => r.data),
  conversations: () =>
    apiClient.get<CopilotConversationSummary[]>('/copilot/conversations').then((r) => r.data),
  renameConversation: (conversationId: string, title: string) =>
    apiClient
      .patch<CopilotConversationSummary>(`/copilot/conversations/${conversationId}`, { title })
      .then((r) => r.data),
  deleteConversation: (conversationId: string) =>
    apiClient.delete(`/copilot/conversations/${conversationId}`).then(() => undefined),
  messages: (conversationId: string) =>
    apiClient
      .get<CopilotMessageItem[]>(`/copilot/conversations/${conversationId}/messages`)
      .then((r) => r.data),
  chat: (message: string, conversationId?: string) =>
    apiClient
      .post<CopilotChatResponse>(
        '/copilot/chat',
        { message, conversation_id: conversationId || null },
        { timeout: 45000 },
      )
      .then((r) => r.data),
};
