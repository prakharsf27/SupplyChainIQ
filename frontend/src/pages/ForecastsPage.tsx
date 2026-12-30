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
import { History, Info, Loader2, Play, TrendingUp } from 'lucide-react';
import { BacktestPanel } from '../components/BacktestPanel';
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
import { formatCategoryLabel, formatDateTime, formatNumber } from '../utils/formatters';

const HORIZON_OPTIONS: Array<{ value: HorizonLabel; label: string; weeks: number }> = [
  { value: '7d', label: '7 days (1 week)', weeks: 1 },
  { value: '30d', label: '30 days (4 weeks)', weeks: 4 },
  { value: '90d', label: '90 days (13 weeks)', weeks: 13 },
];

const LAST_COMPLETE_WEEK = '2018-08-20';

export function ForecastsPage() {
  const { hasRole } = useAuth();
  const canGenerate = hasRole('admin', 'analyst');

  const [activeTab, setActiveTab] = useState<'forecast' | 'backtest'>('forecast');
  const [categories, setCategories] = useState<string[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('');
  const [horizon, setHorizon] = useState<HorizonLabel>('30d');
  const [history, setHistory] = useState<ForecastRunSummary[]>([]);
  const [actualWeekly, setActualWeekly] = useState<DemandTrendPoint[]>([]);
  const [forecast, setForecast] = useState<ForecastRunResponse | null>(null);
  const [selectedRunSummary, setSelectedRunSummary] = useState<ForecastRunSummary | null>(null);
  const [selectedRunRows, setSelectedRunRows] = useState<ForecastRow[] | null>(null);

  const [loading, setLoading] = useState(true);
  const [loadingRun, setLoadingRun] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchActualsForFilter = useCallback(async (categoryFilter?: string | null) => {
    const trimmed = categoryFilter?.trim() || '';
    const singleCategory = trimmed && !trimmed.includes(',') ? trimmed : undefined;
    const trends = await dashboardApi.trends({
      category: singleCategory,
      granularity: 'week',
    });
    // Exclude incomplete trailing Olist weeks (2018-08-27: 132 items, 2018-09-03: 1 item)
    // so historical actuals align with the model's last complete training week.
    const completeOnly = trends.filter((t) => t.period <= LAST_COMPLETE_WEEK);
    return completeOnly.slice(-16);
  }, []);

  const loadMetadata = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cats, hist] = await Promise.all([
        forecastsApi.categories(),
        forecastsApi.history(15),
      ]);
      setCategories(cats);
      setHistory(hist);

      if (hist.length > 0) {
        // Automatically load the most recent saved forecast so viewers see predictions
        // and uncertainty intervals immediately without needing generate permission.
        const latest = hist[0];
        const [rows, trends] = await Promise.all([
          forecastsApi.historyRows(latest.id),
          fetchActualsForFilter(latest.category_filter),
        ]);
        setSelectedRunSummary(latest);
        setSelectedRunRows(rows);
        setActualWeekly(trends);
        setForecast(null);
      } else {
        const trends = await fetchActualsForFilter();
        setActualWeekly(trends);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load forecasting metadata.'));
    } finally {
      setLoading(false);
    }
  }, [fetchActualsForFilter]);

  useEffect(() => {
    void loadMetadata();
  }, [loadMetadata]);

  async function handleGenerate() {
    setGenerating(true);
    setError(null);
    setSelectedRunRows(null);
    setSelectedRunSummary(null);
    try {
      const res = await forecastsApi.generate({
        horizon,
        categories: selectedCategory ? [selectedCategory] : undefined,
        persist: true,
      });
      setForecast(res);
      const [updatedHist, trends] = await Promise.all([
        forecastsApi.history(15),
        fetchActualsForFilter(selectedCategory || null),
      ]);
      setHistory(updatedHist);
      setActualWeekly(trends);
    } catch (err) {
      setError(extractApiError(err, 'Failed to generate demand forecast.'));
    } finally {
      setGenerating(false);
    }
  }

  async function handleLoadRun(run: ForecastRunSummary) {
    setLoadingRun(true);
    setError(null);
    try {
      const [rows, trends] = await Promise.all([
        forecastsApi.historyRows(run.id),
        fetchActualsForFilter(run.category_filter),
      ]);
      setForecast(null);
      setSelectedRunSummary(run);
      setSelectedRunRows(rows);
      setActualWeekly(trends);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load forecast run details.'));
    } finally {
      setLoadingRun(false);
    }
  }

  const activeRows = useMemo(
    () => selectedRunRows ?? forecast?.weekly_series ?? [],
    [selectedRunRows, forecast],
  );

  const activeSummary = useMemo(() => {
    if (forecast) {
      return {
        horizonLabel: forecast.horizon_label,
        horizonWeeks: forecast.horizon_weeks,
        categoryLabel: selectedCategory
          ? formatCategoryLabel(selectedCategory)
          : 'All 74 Categories',
        totalPredicted: forecast.total_predicted_units,
        totalLower80: forecast.total_lower_80,
        totalUpper80: forecast.total_upper_80,
        modelVersion: forecast.model_version,
        source: 'Newly Generated' as const,
        categoryTotals: forecast.category_totals,
      };
    }
    if (selectedRunSummary && selectedRunRows && selectedRunRows.length > 0) {
      let totalPredicted = 0;
      let totalLower80 = 0;
      let totalUpper80 = 0;
      const byCat = new Map<string, number>();
      for (const r of selectedRunRows) {
        totalPredicted += r.predicted_qty;
        totalLower80 += r.lower_80;
        totalUpper80 += r.upper_80;
        byCat.set(r.category_name_en, (byCat.get(r.category_name_en) || 0) + r.predicted_qty);
      }
      const categoryTotals = Array.from(byCat.entries())
        .map(([category_name_en, predicted_qty]) => ({
          category_name_en,
          predicted_qty: Math.round(predicted_qty * 100) / 100,
          lower_80: 0,
          upper_80: 0,
        }))
        .sort((a, b) => b.predicted_qty - a.predicted_qty);
      return {
        horizonLabel: selectedRunSummary.horizon_label,
        horizonWeeks: selectedRunSummary.horizon_weeks,
        categoryLabel: selectedRunSummary.category_filter
          ? formatCategoryLabel(selectedRunSummary.category_filter)
          : 'All 74 Categories',
        totalPredicted: Math.round(totalPredicted * 100) / 100,
        totalLower80: Math.round(totalLower80 * 100) / 100,
        totalUpper80: Math.round(totalUpper80 * 100) / 100,
        modelVersion: '1',
        source: 'Saved Forecast Run' as const,
        categoryTotals,
      };
    }
    return null;
  }, [forecast, selectedCategory, selectedRunRows, selectedRunSummary]);

  const combinedChartData = useMemo(() => {
    const map = new Map<
      string,
      {
        week: string;
        actual?: number;
        predicted?: number;
        lower80?: number;
        upper80?: number;
        range80?: [number, number];
      }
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
      const predicted = Math.round(v.pred * 10) / 10;
      const lower80 = Math.max(0, Math.round(v.l80 * 10) / 10);
      const upper80 = Math.max(lower80, Math.round(v.u80 * 10) / 10);
      map.set(wk, {
        ...existing,
        predicted,
        lower80,
        upper80,
        range80: [lower80, upper80],
      });
    }
    return Array.from(map.values()).sort((a, b) => a.week.localeCompare(b.week));
  }, [actualWeekly, activeRows]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'forecast'}
          onClick={() => setActiveTab('forecast')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'forecast'
              ? 'bg-[#37441E] text-white'
              : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <TrendingUp className="h-3.5 w-3.5" /> Demand Forecast
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'backtest'}
          onClick={() => setActiveTab('backtest')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'backtest'
              ? 'bg-[#37441E] text-white'
              : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <History className="h-3.5 w-3.5" /> Backtesting &amp; Accuracy
        </button>
      </div>

      {activeTab === 'backtest' ? (
        <BacktestPanel />
      ) : (
        <>
          <div className="flex items-start gap-2.5 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
            <p>
              <strong>Weekly category granularity (Olist 2016–2018):</strong> Forecasts are generated by
              the Phase 3 XGBoost model (v1) across 74 categories using complete weekly observations
              through <code className="rounded bg-sky-100 px-1">2018-08-20</code>. Incomplete trailing
              weeks (<code className="rounded bg-sky-100 px-1">2018-08-27</code>,{' '}
              <code className="rounded bg-sky-100 px-1">2018-09-03</code>) are excluded to avoid
              artificial end-of-dataset drops. The mid-November 2018 spike reflects the learned{' '}
              <strong>Black Friday 2017</strong> peak (week{' '}
              <code className="rounded bg-sky-100 px-1">2017-11-20</code>: 3,490 units).
            </p>
          </div>

          <div className="flex flex-col gap-4 rounded-xl border border-slate-200/90 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.05)] sm:flex-row sm:items-end sm:justify-between">
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label
                  htmlFor="forecast-horizon"
                  className="block text-[11px] font-semibold uppercase tracking-wide text-[#37441E]"
                >
                  Forecast Horizon
                </label>
                <select
                  id="forecast-horizon"
                  value={horizon}
                  onChange={(e) => setHorizon(e.target.value as HorizonLabel)}
                  className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-800 transition-colors hover:border-slate-400"
                >
                  {HORIZON_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label
                  htmlFor="forecast-category"
                  className="block text-[11px] font-semibold uppercase tracking-wide text-[#37441E]"
                >
                  Product Category
                </label>
                <select
                  id="forecast-category"
                  value={selectedCategory}
                  onChange={(e) => setSelectedCategory(e.target.value)}
                  className="mt-1 min-w-[210px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-800 transition-colors hover:border-slate-400"
                >
                  <option value="">All 74 Categories (Aggregate)</option>
                  {categories.map((cat) => (
                    <option key={cat} value={cat}>
                      {formatCategoryLabel(cat)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              {!canGenerate && <StatusBadge label="Viewer: Read-only" tone="warning" />}
              <button
                type="button"
                disabled={!canGenerate || generating || loading}
                onClick={() => void handleGenerate()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#37441E] px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-[#2B3517] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {generating ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
                Generate Forecast
              </button>
            </div>
          </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadMetadata()} />}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : (
        <>
          {activeSummary && (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                label="Predicted Total Units"
                value={formatNumber(activeSummary.totalPredicted, 1)}
                subtext={`${activeSummary.horizonLabel} (${activeSummary.horizonWeeks} week${activeSummary.horizonWeeks > 1 ? 's' : ''}) · ${activeSummary.categoryLabel}`}
                icon={<TrendingUp className="h-4 w-4" />}
                tone="info"
                headerTone="olive"
              />
              <KpiCard
                label="80% Lower Bound"
                value={formatNumber(activeSummary.totalLower80, 1)}
                subtext="Empirical residual q10"
                headerTone="gold"
              />
              <KpiCard
                label="80% Upper Bound"
                value={formatNumber(activeSummary.totalUpper80, 1)}
                subtext="Empirical residual q90"
                headerTone="olive"
              />
              <KpiCard
                label="Champion Model"
                value={`XGBoost v${activeSummary.modelVersion}`}
                subtext={`29.94% backtest WAPE · ${activeSummary.source}`}
                tone="success"
                headerTone="gold"
              />
            </div>
          )}

          <ChartCard
            title="Historical vs. Predicted Weekly Demand"
            subtitle={
              activeSummary
                ? `Last 16 observed weeks vs. ${activeSummary.source.toLowerCase()} (${activeSummary.categoryLabel}, ${activeSummary.horizonWeeks}w horizon) with 80% uncertainty interval`
                : 'Last 16 observed weeks paired with forecasted weekly quantities and 80% uncertainty range'
            }
            action={
              activeSummary ? (
                <StatusBadge
                  label={`${activeSummary.source}: ${activeSummary.categoryLabel}`}
                  tone={activeSummary.source === 'Newly Generated' ? 'success' : 'info'}
                />
              ) : undefined
            }
          >
            {loadingRun ? (
              <LoadingSkeleton rows={5} />
            ) : combinedChartData.length === 0 ? (
              <EmptyState
                title="No forecast data available"
                description="No historical weekly observations or saved forecasts were found."
              />
            ) : (
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={combinedChartData} margin={{ bottom: 18, left: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis
                      dataKey="week"
                      tick={{ fontSize: 10 }}
                      label={{ value: 'Week Start Date', position: 'insideBottom', offset: -10, fontSize: 11, fill: '#64748B' }}
                    />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      label={{ value: 'Weekly Units', angle: -90, position: 'insideLeft', fontSize: 11, fill: '#64748B' }}
                    />
                    <Tooltip
                      formatter={(value: unknown, name: string) => {
                        if (Array.isArray(value) && value.length === 2) {
                          return [`${formatNumber(Number(value[0]), 1)} – ${formatNumber(Number(value[1]), 1)} units`, name];
                        }
                        return [`${formatNumber(Number(value), 1)} units`, name];
                      }}
                    />
                    <Legend verticalAlign="top" height={28} />
                    <Area
                      type="monotone"
                      dataKey="range80"
                      name="80% Uncertainty Interval"
                      stroke="#D4AF37"
                      strokeOpacity={0.6}
                      strokeWidth={1}
                      fill="#D4AF37"
                      fillOpacity={0.22}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="actual"
                      name="Historical Actuals"
                      stroke="#37441E"
                      strokeWidth={2.25}
                      dot={{ r: 2.5 }}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="predicted"
                      name="Predicted Units"
                      stroke="#0284C7"
                      strokeWidth={2.25}
                      strokeDasharray="5 3"
                      dot={{ r: 3 }}
                      connectNulls={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            )}
          </ChartCard>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartCard
              title="Top Category Totals (Active Forecast)"
              subtitle="Summed predicted units across selected horizon"
            >
              {!activeSummary || activeSummary.categoryTotals.length === 0 ? (
                <EmptyState
                  title="No forecast selected"
                  description="Select a saved forecast run or generate a new forecast to compare categories."
                />
              ) : (
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={activeSummary.categoryTotals.slice(0, 10).map((c) => ({
                        ...c,
                        label: formatCategoryLabel(c.category_name_en),
                      }))}
                      layout="vertical"
                      margin={{ left: 12, right: 16 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis
                        type="number"
                        tick={{ fontSize: 11 }}
                        tickFormatter={(v: number) => formatNumber(v, 0)}
                      />
                      <YAxis type="category" dataKey="label" width={145} tick={{ fontSize: 11 }} />
                      <Tooltip
                        formatter={(v: unknown) => [`${formatNumber(Number(v), 1)} units`, 'Predicted']}
                      />
                      <Bar dataKey="predicted_qty" name="Predicted Units" fill="#37441E" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>

            <ChartCard
              title="Saved Forecast History"
              subtitle="Persisted PostgreSQL forecast runs (click any row to inspect)"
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
                      {history.map((run) => {
                        const isSelected = !forecast && selectedRunSummary?.id === run.id;
                        return (
                          <tr
                            key={run.id}
                            onClick={() => void handleLoadRun(run)}
                            className={`cursor-pointer transition-colors ${
                              isSelected ? 'bg-[#37441E]/10 font-medium' : 'hover:bg-slate-50'
                            }`}
                          >
                            <td className="px-3 py-2 font-medium text-slate-800">
                              {run.horizon_label} ({run.horizon_weeks}w)
                            </td>
                            <td className="px-3 py-2 text-slate-600">
                              {run.category_filter
                                ? formatCategoryLabel(run.category_filter)
                                : 'All (74)'}
                            </td>
                            <td className="px-3 py-2 text-right font-mono text-slate-800">
                              {formatNumber(run.total_predicted_units, 1)}
                            </td>
                            <td className="px-3 py-2 text-slate-500">{formatDateTime(run.created_at)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </ChartCard>
          </div>
        </>
      )}
        </>
      )}
    </div>
  );
}
