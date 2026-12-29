import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Info, Loader2, Play, TrendingUp } from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingSkeleton,
  StatusBadge,
} from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { extractApiError } from '../services/apiClient';
import { dashboardApi, forecastsApi } from '../services/supplyChainApi';
import type {
  DemandTrendPoint,
  ForecastRow,
  ForecastRunResponse,
  ForecastRunSummary,
  HorizonLabel,
} from '../types/api';
import { formatDateTime, formatNumber } from '../utils/formatters';

const HORIZON_OPTIONS: Array<{ value: HorizonLabel; label: string; weeks: number }> = [
  { value: '7d', label: '7 days (1 week)', weeks: 1 },
  { value: '30d', label: '30 days (4 weeks)', weeks: 4 },
  { value: '90d', label: '90 days (13 weeks)', weeks: 13 },
];

export function ForecastsPage() {
  const { hasRole } = useAuth();
  const canGenerate = hasRole('admin', 'analyst');

  const [categories, setCategories] = useState<string[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('');
  const [horizon, setHorizon] = useState<HorizonLabel>('30d');
  const [history, setHistory] = useState<ForecastRunSummary[]>([]);
  const [actualWeekly, setActualWeekly] = useState<DemandTrendPoint[]>([]);
  const [forecast, setForecast] = useState<ForecastRunResponse | null>(null);
  const [selectedRunRows, setSelectedRunRows] = useState<ForecastRow[] | null>(null);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMetadata = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cats, hist, trends] = await Promise.all([
        forecastsApi.categories(),
        forecastsApi.history(15),
        dashboardApi.trends({ granularity: 'week' }),
      ]);
      setCategories(cats);
      setHistory(hist);
      setActualWeekly(trends.slice(-16));
    } catch (err) {
      setError(extractApiError(err, 'Failed to load forecasting metadata.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadMetadata();
  }, [loadMetadata]);

  async function handleGenerate() {
    setGenerating(true);
    setError(null);
    setSelectedRunRows(null);
    try {
      const res = await forecastsApi.generate({
        horizon,
        categories: selectedCategory ? [selectedCategory] : undefined,
        persist: true,
      });
      setForecast(res);
      const updatedHist = await forecastsApi.history(15);
      setHistory(updatedHist);
      if (selectedCategory) {
        const catTrends = await dashboardApi.trends({
          category: selectedCategory,
          granularity: 'week',
        });
        setActualWeekly(catTrends.slice(-16));
      } else {
        const allTrends = await dashboardApi.trends({ granularity: 'week' });
        setActualWeekly(allTrends.slice(-16));
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to generate demand forecast.'));
    } finally {
      setGenerating(false);
    }
  }

  async function handleLoadRun(runId: string) {
    setError(null);
    try {
      const rows = await forecastsApi.historyRows(runId);
      setSelectedRunRows(rows);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load forecast run details.'));
    }
  }

  const combinedChartData = useMemo(() => {
    const activeRows = selectedRunRows ?? forecast?.weekly_series ?? [];
    const map = new Map<
      string,
      { week: string; actual?: number; predicted?: number; lower80?: number; upper80?: number }
    >();
    for (const a of actualWeekly) {
      map.set(a.period, { week: a.period, actual: a.item_quantity });
    }
    const aggPred = new Map<string, { pred: number; l80: number; u80: number }>();
    for (const r of activeRows) {
      const curr = aggPred.get(r.week_start_date) || { pred: 0, l80: 0, u80: 0 };
      curr.pred += r.predicted_qty;
      curr.l80 += r.lower_80;
      curr.u80 += r.upper_80;
      aggPred.set(r.week_start_date, curr);
    }
    for (const [wk, v] of aggPred.entries()) {
      const existing = map.get(wk) || { week: wk };
      map.set(wk, {
        ...existing,
        predicted: Math.round(v.pred * 10) / 10,
        lower80: Math.round(v.l80 * 10) / 10,
        upper80: Math.round(v.u80 * 10) / 10,
      });
    }
    return Array.from(map.values()).sort((a, b) => a.week.localeCompare(b.week));
  }, [actualWeekly, selectedRunRows, forecast]);

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2.5 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
        <p>
          <strong>Weekly category granularity:</strong> Forecasts are generated by the Phase 3
          XGBoost model (v1) across 74 categories using complete weekly observations through{' '}
          <code className="rounded bg-sky-100 px-1">2018-08-20</code>. Horizons map as{' '}
          <strong>7d = 1 week</strong>, <strong>30d = 4 weeks</strong>, and{' '}
          <strong>90d = 13 weeks</strong> (not daily SKU-level forecasts).
        </p>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-end sm:justify-between">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
              Horizon
            </label>
            <select
              value={horizon}
              onChange={(e) => setHorizon(e.target.value as HorizonLabel)}
              className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
            >
              {HORIZON_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
              Product Category
            </label>
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
            >
              <option value="">All 74 Categories (Aggregate)</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {!canGenerate && (
            <StatusBadge label="Viewer: Read-only" tone="warning" />
          )}
          <button
            type="button"
            disabled={!canGenerate || generating || loading}
            onClick={() => void handleGenerate()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {generating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            Generate Forecast
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadMetadata()} />}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : (
        <>
          {forecast && (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                label="Predicted Total Units"
                value={formatNumber(forecast.total_predicted_units, 1)}
                subtext={`${forecast.horizon_label} (${forecast.horizon_weeks} week${forecast.horizon_weeks > 1 ? 's' : ''})`}
                icon={<TrendingUp className="h-4 w-4" />}
                tone="info"
                headerTone="olive"
              />
              <KpiCard
                label="80% Lower Bound"
                value={formatNumber(forecast.total_lower_80, 1)}
                subtext="Empirical residual q10"
                headerTone="gold"
              />
              <KpiCard
                label="80% Upper Bound"
                value={formatNumber(forecast.total_upper_80, 1)}
                subtext="Empirical residual q90"
                headerTone="olive"
              />
              <KpiCard
                label="Champion Model"
                value={`XGBoost v${forecast.model_version}`}
                subtext="29.94% backtest WAPE"
                tone="success"
                headerTone="gold"
              />
            </div>
          )}

          <ChartCard
            title="Historical vs. Predicted Weekly Demand"
            subtitle="Last 16 observed weeks paired with forecasted weekly quantities and 80% uncertainty range"
          >
            {combinedChartData.length === 0 ? (
              <EmptyState
                title="No forecast generated yet"
                description="Select a horizon and click Generate Forecast to inspect weekly projections."
              />
            ) : (
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={combinedChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="week" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Area
                      type="monotone"
                      dataKey="upper80"
                      name="80% Upper"
                      stroke="none"
                      fill="#BAE6FD"
                      fillOpacity={0.5}
                    />
                    <Line
                      type="monotone"
                      dataKey="actual"
                      name="Actual Units"
                      stroke="#0F172A"
                      strokeWidth={2}
                      dot={{ r: 2 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="predicted"
                      name="Predicted Units"
                      stroke="#0284C7"
                      strokeWidth={2}
                      strokeDasharray="5 3"
                      dot={{ r: 2 }}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            )}
          </ChartCard>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartCard
              title="Top Category Totals (Current Forecast)"
              subtitle="Summed predicted units across selected horizon"
            >
              {!forecast || forecast.category_totals.length === 0 ? (
                <EmptyState
                  title="Run a forecast to compare categories"
                  description="Category totals appear after generating a forecast."
                />
              ) : (
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={forecast.category_totals.slice(0, 10)} layout="vertical" margin={{ left: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis type="number" tick={{ fontSize: 11 }} />
                      <YAxis type="category" dataKey="category_name_en" width={125} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="predicted_qty" name="Predicted Units" fill="#0284C7" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>

            <ChartCard
              title="Saved Forecast History"
              subtitle="Persisted PostgreSQL forecast runs (click to load)"
            >
              {history.length === 0 ? (
                <EmptyState
                  title="No saved runs yet"
                  description="Forecast runs generated by analysts or admins are recorded here."
                />
              ) : (
                <div className="max-h-72 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Horizon</th>
                        <th className="px-3 py-2">Category</th>
                        <th className="px-3 py-2 text-right">Units</th>
                        <th className="px-3 py-2">Created</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {history.map((run) => (
                        <tr
                          key={run.id}
                          onClick={() => void handleLoadRun(run.id)}
                          className="cursor-pointer hover:bg-slate-50"
                        >
                          <td className="px-3 py-2 font-medium text-slate-800">
                            {run.horizon_label} ({run.horizon_weeks}w)
                          </td>
                          <td className="px-3 py-2 text-slate-600">
                            {run.category_filter || 'All (74)'}
                          </td>
                          <td className="px-3 py-2 text-right font-mono text-slate-800">
                            {formatNumber(run.total_predicted_units, 1)}
                          </td>
                          <td className="px-3 py-2 text-slate-500">{formatDateTime(run.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </ChartCard>
          </div>
        </>
      )}
    </div>
  );
}
