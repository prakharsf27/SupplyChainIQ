export type UserRole = 'admin' | 'analyst' | 'viewer';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: 'bearer';
  expires_at: string;
  user: User;
}

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface DashboardSummary {
  total_orders: number;
  delivered_orders: number;
  delayed_orders: number;
  on_time_orders: number;
  cancelled_orders: number;
  on_time_delivery_pct: number;
  delayed_delivery_pct: number;
  avg_delivery_days: number | null;
  total_revenue: number;
  avg_order_value: number;
  active_sellers: number;
  active_categories: number;
  date_range: { min_purchase_ts: string | null; max_purchase_ts: string | null };
}

export interface DemandTrendPoint {
  period: string;
  order_count: number;
  item_quantity: number;
  gross_revenue: number;
}

export interface CategoryPerformanceItem {
  category_name_en: string;
  order_count: number;
  item_quantity: number;
  gross_revenue: number;
  delayed_orders: number;
  delay_rate_pct: number;
}

export interface StateDeliveryStat {
  state: string;
  total_orders: number;
  delivered_orders: number;
  delayed_orders: number;
  delay_rate_pct: number;
  avg_delivery_days: number | null;
  avg_estimated_days: number | null;
}

export interface SellerRankingItem {
  seller_id: string;
  seller_state: string;
  seller_city: string;
  total_orders: number;
  delivered_orders: number;
  delayed_orders: number;
  cancelled_orders: number;
  delivered_pct: number;
  delayed_pct: number;
  gross_sales: number;
  avg_delivery_days: number | null;
  avg_review_score: number | null;
  reliability_score: number | null;
  insufficient_history: boolean;
  entity_type: string;
}

export interface SellerDetail extends SellerRankingItem {
  monthly_trend: Array<{
    month: string;
    total_orders: number;
    delayed_orders: number;
    gross_sales: number;
    reliability_score: number | null;
  }>;
}

export interface SellerSummaryResponse {
  entity_type: string;
  min_orders_threshold: number;
  top_performing: SellerRankingItem[];
  underperforming: SellerRankingItem[];
}

export interface SellerGeoStat {
  state: string;
  seller_count: number;
  total_orders: number;
  delayed_orders: number;
  delay_rate_pct: number;
  avg_delivery_days: number | null;
  gross_sales: number;
}

export interface SellerMethodology {
  entity_type: string;
  note: string;
  min_delivered_orders_for_stability: number;
  reliability_score_formula: {
    range: string;
    on_time_delivery_weight: number;
    customer_review_weight: number;
    non_cancellation_weight: number;
    missing_component_handling: string;
  };
}

export interface ShipmentItem {
  order_id: string;
  customer_id: string;
  customer_state: string;
  primary_seller_state: string | null;
  primary_category_en: string;
  order_status: string;
  purchase_ts: string;
  delivered_customer_ts: string | null;
  estimated_delivery_ts: string | null;
  delivery_days: number | null;
  estimated_days: number | null;
  delay_days: number | null;
  is_delayed: boolean | null;
  item_count: number;
  total_order_value: number;
  total_freight_value: number;
  avg_review_score: number | null;
}

export interface ShipmentDetail extends ShipmentItem {
  items: Array<{
    order_item_id: number;
    product_id: string;
    seller_id: string;
    price: number;
    freight_value: number;
    shipping_limit_ts: string;
  }>;
  payments: Array<{
    payment_sequential: number;
    payment_type: string;
    payment_installments: number;
    payment_value: number;
  }>;
}

export interface DeliveryStatusStat {
  order_status: string;
  order_count: number;
  percentage: number;
}

export interface DeliveryTimeBucket {
  bucket: string;
  order_count: number;
  percentage: number;
}

export type HorizonLabel = '7d' | '30d' | '90d';

export interface ForecastRow {
  category_name_en: string;
  week_start_date: string;
  horizon_step: number;
  predicted_qty: number;
  lower_80: number;
  upper_80: number;
  lower_95: number;
  upper_95: number;
}

export interface ForecastRunResponse {
  run_id: string | null;
  model_name: string;
  model_version: string;
  granularity: string;
  horizon_label: HorizonLabel;
  horizon_weeks: number;
  total_predicted_units: number;
  total_lower_80: number;
  total_upper_80: number;
  category_totals: Array<{
    category_name_en: string;
    predicted_qty: number;
    lower_80: number;
    upper_80: number;
  }>;
  weekly_series: ForecastRow[];
  note: string;
}

export interface ForecastRunSummary {
  id: string;
  horizon_label: string;
  horizon_weeks: number;
  category_filter: string | null;
  total_predicted_units: number;
  created_at: string;
}

export interface BacktestHorizonOption {
  value: HorizonLabel;
  label: string;
  weeks: number;
}

export interface BacktestCutoffOption {
  cutoff_date: string;
  train_weeks: number;
  max_eval_weeks: number;
  supported_horizons: HorizonLabel[];
  eval_end_date: string;
}

export interface BacktestMetrics {
  n_observations: number;
  n_zero_actuals: number;
  total_actual: number;
  total_predicted: number;
  mae: number | null;
  rmse: number | null;
  wape: number | null;
  mape: number | null;
  mape_n_nonzero: number;
  mape_excluded_zeros: number;
  bias: number | null;
  normalized_score: number | null;
  coverage_80: number | null;
  baseline_wape: number | null;
  wape_improvement_vs_baseline: number | null;
}

export interface BacktestPoint {
  week_start_date: string;
  segment: 'train' | 'eval';
  horizon_step: number | null;
  actual: number;
  predicted: number | null;
  baseline_predicted: number | null;
  lower_80: number | null;
  upper_80: number | null;
  error: number | null;
  abs_error: number | null;
  in_interval_80: boolean | null;
}

export interface BacktestDatasetSpan {
  first_complete_week: string;
  last_complete_week: string;
  excluded_incomplete_weeks: string[];
  excluded_incomplete_rows: number;
  categories: number;
  complete_weeks: number;
  zero_demand_handling: string;
}

export interface BacktestChampionReference {
  champion_model: string;
  overall_backtest_4w: {
    mae: number;
    rmse: number;
    wape: number;
    bias: number;
    n_observations: number;
  } | null;
  naive_backtest_4w: {
    mae: number;
    rmse: number;
    wape: number;
    bias: number;
    n_observations: number;
  } | null;
}

export interface BacktestOptionsResponse {
  categories: string[];
  horizons: BacktestHorizonOption[];
  cutoffs: BacktestCutoffOption[];
  dataset_span: BacktestDatasetSpan;
  pooled_backtest_metrics: BacktestMetrics | null;
  champion_reference: BacktestChampionReference | null;
  seasonality_note: string;
  model_name: string;
  baseline_name: string;
}

export interface BacktestEvaluationResponse {
  cutoff_date: string;
  horizon_label: HorizonLabel;
  horizon_weeks: number;
  eval_weeks: number;
  category: string | null;
  metric_scope: string;
  model_name: string;
  baseline_name: string;
  dataset_span: BacktestDatasetSpan;
  metrics: BacktestMetrics;
  aggregate_weekly_metrics: BacktestMetrics | null;
  overall_model_metrics: BacktestChampionReference | null;
  series: BacktestPoint[];
  seasonality_note: string;
}

export interface DeliveryPredictionInput {
  order_id?: string | null;
  purchase_month: number;
  purchase_quarter: number;
  purchase_dayofweek: number;
  purchase_hour: number;
  purchase_is_weekend: number;
  primary_category_en: string;
  customer_state: string;
  primary_seller_state: string;
  is_same_state: number;
  haversine_distance_km: number | null;
  item_count: number;
  distinct_sellers: number;
  distinct_products: number;
  total_price: number;
  total_freight_value: number;
  freight_ratio: number;
  total_weight_g: number | null;
  total_volume_cm3: number | null;
  avg_photos_qty: number | null;
  payment_value_total: number;
  max_installments: number;
  primary_payment_type: string;
  estimated_days: number;
  seller_prior_delivered_count: number;
  seller_prior_delayed_count: number;
  seller_prior_delay_rate: number | null;
  include_shap: boolean;
}

export interface ShapFactor {
  feature: string;
  shap_value: number;
  direction: 'increases_delay_risk' | 'reduces_delay_risk';
}

export interface DeliveryPredictionResponse {
  prediction_id: string | null;
  order_id: string | null;
  delay_probability: number;
  risk_level: 'Low' | 'Medium' | 'High';
  is_flagged_delayed: boolean;
  threshold_used: number;
  model_name: string;
  model_version: string;
  shap_top_factors: ShapFactor[] | null;
  warning: string | null;
}

export interface PredictionHistoryItem {
  id: string;
  order_id: string | null;
  delay_probability: number;
  risk_level: 'Low' | 'Medium' | 'High';
  model_version: string;
  shap_top_factors: ShapFactor[] | null;
  created_at: string;
}

export interface InventorySimulationInput {
  scenario_name: string;
  category_name_en?: string | null;
  current_stock: number;
  avg_daily_demand?: number | null;
  use_forecast_demand: boolean;
  lead_time_days: number;
  safety_stock_days: number;
  planning_period_days: number;
  save: boolean;
}

export interface InventoryScenarioResult {
  id: string | null;
  scenario_name: string;
  category_name_en: string | null;
  is_simulated: true;
  disclaimer: string;
  demand_source: string;
  current_stock: number;
  avg_daily_demand: number;
  forecasted_demand_period: number;
  lead_time_days: number;
  safety_stock_days: number;
  planning_period_days: number;
  lead_time_demand: number;
  safety_stock_qty: number;
  reorder_point: number;
  target_inventory: number;
  suggested_replenishment_qty: number;
  projected_remaining_inventory: number;
  estimated_stockout_risk: number;
  risk_band: 'Low' | 'Medium' | 'High';
  created_at: string | null;
}

export type ReportType =
  | 'executive'
  | 'delivery_performance'
  | 'demand_forecasts'
  | 'seller_performance'
  | 'inventory_scenarios';

export interface ReportHistoryItem {
  id: string;
  report_type: string;
  format: 'csv' | 'pdf';
  filename: string;
  filters: Record<string, unknown> | null;
  row_count: number;
  created_at: string;
}

export interface PipelineRunItem {
  id: string;
  pipeline_name: string;
  layer: string;
  status: string;
  records_processed: number;
  records_rejected: number;
  quality_summary: {
    overall_status?: string;
    total_checks?: number;
    passed_checks?: number;
    failed_checks?: number;
  } | null;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
  duration_seconds: number | null;
}

export interface QualityReport {
  overall_status: string;
  generated_at?: string;
  total_checks?: number;
  passed_checks?: number;
  failed_checks?: number;
  checks: Array<{
    check_name: string;
    category: string;
    table: string;
    passed: boolean;
    details: string;
    failed_count: number;
  }>;
}

export interface ModelRegistryItem {
  id: string;
  model_name: string;
  task_type: string;
  algorithm: string;
  version: string;
  is_active: boolean;
  metadata_json: Record<string, unknown> | null;
  trained_at: string;
}

export interface ModelMetricItem {
  split_name: string;
  metric_name: string;
  metric_value: number;
  metadata_json: Record<string, unknown> | null;
}

export interface CopilotStatus {
  provider: 'gemini' | 'bedrock' | 'unavailable' | 'development';
  gemini_configured: boolean;
  bedrock_configured: boolean;
  model_name: string | null;
  available_tools: string[];
  message: string;
}

export interface CopilotConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface CopilotMessageItem {
  id: string;
  role: string;
  content: string;
  tool_sources: Record<string, unknown> | null;
  provider: string;
  model_name?: string | null;
  response_metadata?: {
    latency_ms?: number;
    tools_used?: string[];
    data_origins?: string[];
    total_tokens?: number | null;
  } | null;
  created_at: string;
}

export interface CopilotChatResponse {
  conversation_id: string;
  conversation_title: string;
  user_message: CopilotMessageItem;
  assistant_message: CopilotMessageItem;
  provider: string;
  model_name: string;
  tools_used: string[];
}
