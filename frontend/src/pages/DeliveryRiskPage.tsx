import { useCallback, useEffect, useState, type FormEvent } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, Loader2, ShieldAlert } from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
  StatusBadge,
} from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { extractApiError } from '../services/apiClient';
import { predictionsApi } from '../services/supplyChainApi';
import type {
  DeliveryPredictionInput,
  DeliveryPredictionResponse,
  PredictionHistoryItem,
} from '../types/api';
import { formatDateTime } from '../utils/formatters';

const DEFAULT_FORM: DeliveryPredictionInput = {
  order_id: '',
  purchase_month: 3,
  purchase_quarter: 1,
  purchase_dayofweek: 2,
  purchase_hour: 14,
  purchase_is_weekend: 0,
  primary_category_en: 'bed_bath_table',
  customer_state: 'RJ',
  primary_seller_state: 'SP',
  is_same_state: 0,
  haversine_distance_km: 357,
  item_count: 1,
  distinct_sellers: 1,
  distinct_products: 1,
  total_price: 120,
  total_freight_value: 18.5,
  freight_ratio: 0.154,
  total_weight_g: 800,
  total_volume_cm3: 4000,
  avg_photos_qty: 2,
  payment_value_total: 138.5,
  max_installments: 3,
  primary_payment_type: 'credit_card',
  estimated_days: 15,
  seller_prior_delivered_count: 25,
  seller_prior_delayed_count: 4,
  seller_prior_delay_rate: 0.16,
  include_shap: true,
};

function riskTone(level: string): 'success' | 'warning' | 'danger' {
  if (level === 'High') return 'danger';
  if (level === 'Medium') return 'warning';
  return 'success';
}

export function DeliveryRiskPage() {
  const { hasRole } = useAuth();
  const canPredict = hasRole('admin', 'analyst');

  const [form, setForm] = useState<DeliveryPredictionInput>(DEFAULT_FORM);
  const [result, setResult] = useState<DeliveryPredictionResponse | null>(null);
  const [history, setHistory] = useState<PredictionHistoryItem[]>([]);
  const [riskFilter, setRiskFilter] = useState('');
  const [loadingHist, setLoadingHist] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoadingHist(true);
    try {
      const data = await predictionsApi.history({
        limit: 25,
        risk_level: riskFilter || undefined,
      });
      setHistory(data);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load prediction history.'));
    } finally {
      setLoadingHist(false);
    }
  }, [riskFilter]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  function updateField<K extends keyof DeliveryPredictionInput>(
    key: K,
    val: DeliveryPredictionInput[K],
  ) {
    setForm((prev) => ({ ...prev, [key]: val }));
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const payload: DeliveryPredictionInput = {
        ...form,
        order_id: form.order_id?.trim() || null,
        is_same_state: form.customer_state.toUpperCase() === form.primary_seller_state.toUpperCase() ? 1 : 0,
        freight_ratio: form.total_price > 0 ? Number((form.total_freight_value / form.total_price).toFixed(4)) : 0,
        purchase_quarter: Math.ceil(form.purchase_month / 3),
        purchase_is_weekend: form.purchase_dayofweek >= 5 ? 1 : 0,
      };
      const res = await predictionsApi.predictOne(payload);
      setResult(res);
      await loadHistory();
    } catch (err) {
      setError(extractApiError(err, 'Prediction request failed.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
        <p>
          <strong>Decision-support estimate:</strong> Delay probabilities come from the class-weighted
          XGBoost v1 model (<code className="rounded bg-amber-100 px-1">scale_pos_weight=10.065</code>)
          using strictly pre-delivery features. Risk categories map probability to{' '}
          <strong>Low (&lt;0.50)</strong>, <strong>Medium (0.50–0.69)</strong>, and{' '}
          <strong>High (&ge;0.70)</strong> — these are risk estimates, not guaranteed delivery outcomes.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-6 lg:grid-cols-5">
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#37441E]">Pre-Delivery Shipment Input</h3>
            {!canPredict && <StatusBadge label="Viewer: Read-only" tone="warning" />}
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <label className="col-span-2">
              <span className="text-slate-600">Order ID (optional reference)</span>
              <input
                type="text"
                value={form.order_id || ''}
                onChange={(e) => updateField('order_id', e.target.value)}
                placeholder="e.g. demo_shipment_01"
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Category</span>
              <input
                type="text"
                required
                value={form.primary_category_en}
                onChange={(e) => updateField('primary_category_en', e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Payment Type</span>
              <select
                value={form.primary_payment_type}
                onChange={(e) => updateField('primary_payment_type', e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5"
              >
                <option value="credit_card">credit_card</option>
                <option value="boleto">boleto</option>
                <option value="voucher">voucher</option>
                <option value="debit_card">debit_card</option>
              </select>
            </label>
            <label>
              <span className="text-slate-600">Customer State</span>
              <input
                type="text"
                maxLength={2}
                required
                value={form.customer_state}
                onChange={(e) => updateField('customer_state', e.target.value.toUpperCase())}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 uppercase"
              />
            </label>
            <label>
              <span className="text-slate-600">Seller State</span>
              <input
                type="text"
                maxLength={2}
                required
                value={form.primary_seller_state}
                onChange={(e) => updateField('primary_seller_state', e.target.value.toUpperCase())}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 uppercase"
              />
            </label>
            <label>
              <span className="text-slate-600">Distance (km)</span>
              <input
                type="number"
                min={0}
                value={form.haversine_distance_km ?? ''}
                onChange={(e) =>
                  updateField('haversine_distance_km', e.target.value === '' ? null : Number(e.target.value))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Estimated SLA (days)</span>
              <input
                type="number"
                min={1}
                step="0.5"
                required
                value={form.estimated_days}
                onChange={(e) => updateField('estimated_days', Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Purchase Month (1-12)</span>
              <input
                type="number"
                min={1}
                max={12}
                required
                value={form.purchase_month}
                onChange={(e) => updateField('purchase_month', Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Order Price (BRL)</span>
              <input
                type="number"
                min={0}
                step="0.01"
                required
                value={form.total_price}
                onChange={(e) => updateField('total_price', Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Freight Value (BRL)</span>
              <input
                type="number"
                min={0}
                step="0.01"
                required
                value={form.total_freight_value}
                onChange={(e) => updateField('total_freight_value', Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Seller Prior Delivered</span>
              <input
                type="number"
                min={0}
                required
                value={form.seller_prior_delivered_count}
                onChange={(e) => updateField('seller_prior_delivered_count', Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Seller Prior Delay Rate</span>
              <input
                type="number"
                min={0}
                max={1}
                step="0.01"
                value={form.seller_prior_delay_rate ?? ''}
                onChange={(e) =>
                  updateField(
                    'seller_prior_delay_rate',
                    e.target.value === '' ? null : Number(e.target.value),
                  )
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
          </div>

          <button
            type="submit"
            disabled={!canPredict || submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#37441E] px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-[#2B3517] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldAlert className="h-4 w-4" />}
            Predict Delay Risk + SHAP
          </button>
        </form>

        <div className="space-y-5 lg:col-span-3">
          {result ? (
            <ChartCard
              title="Prediction Result & SHAP Feature Contributions"
              subtitle={`Model: ${result.model_name} (v${result.model_version}) · Threshold: ${result.threshold_used}`}
              action={<StatusBadge label={`${result.risk_level} Risk`} tone={riskTone(result.risk_level)} />}
            >
              <div className="mb-4 grid grid-cols-3 gap-3">
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-[11px] uppercase text-slate-500">Delay Score</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">
                    {(result.delay_probability * 100).toFixed(1)}%
                  </p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-[11px] uppercase text-slate-500">Risk Category</p>
                  <p className="mt-1 text-lg font-semibold text-slate-900">{result.risk_level}</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-[11px] uppercase text-slate-500">Flagged Late</p>
                  <p className="mt-1 text-lg font-semibold text-slate-900">
                    {result.is_flagged_delayed ? 'Yes' : 'No'}
                  </p>
                </div>
              </div>

              {result.shap_top_factors && result.shap_top_factors.length > 0 && (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={result.shap_top_factors}
                      layout="vertical"
                      margin={{ left: 30, right: 16 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis type="number" tick={{ fontSize: 10 }} />
                      <YAxis type="category" dataKey="feature" width={160} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <ReferenceLine x={0} stroke="#475569" />
                      <Bar dataKey="shap_value" name="SHAP Impact">
                        {result.shap_top_factors.map((f) => (
                          <Cell
                            key={f.feature}
                            fill={f.shap_value > 0 ? '#EF4444' : '#10B981'}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              <p className="mt-2 text-[11px] text-slate-500">
                Red bars push delay risk <strong>higher</strong>; green bars reduce delay risk.
              </p>
            </ChartCard>
          ) : (
            <EmptyState
              title="No shipment scored yet"
              description="Submit pre-delivery attributes on the left to compute XGBoost delay risk and SHAP drivers."
            />
          )}

          <ChartCard
            title="Prediction History"
            subtitle="Recent scores persisted in prediction_logs"
            action={
              <select
                value={riskFilter}
                onChange={(e) => setRiskFilter(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs"
              >
                <option value="">All Risk Levels</option>
                <option value="High">High</option>
                <option value="Medium">Medium</option>
                <option value="Low">Low</option>
              </select>
            }
          >
            {loadingHist ? (
              <LoadingSkeleton rows={3} />
            ) : history.length === 0 ? (
              <EmptyState title="No logged predictions" description="Scored shipments will appear here." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Order ID</th>
                      <th className="px-3 py-2">Probability</th>
                      <th className="px-3 py-2">Risk</th>
                      <th className="px-3 py-2">Model</th>
                      <th className="px-3 py-2">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {history.map((h) => (
                      <tr key={h.id}>
                        <td className="px-3 py-2 font-mono text-slate-800">{h.order_id || '—'}</td>
                        <td className="px-3 py-2 font-mono">{(h.delay_probability * 100).toFixed(1)}%</td>
                        <td className="px-3 py-2">
                          <StatusBadge label={h.risk_level} tone={riskTone(h.risk_level)} />
                        </td>
                        <td className="px-3 py-2 text-slate-600">v{h.model_version}</td>
                        <td className="px-3 py-2 text-slate-500">{formatDateTime(h.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
