import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, AlertCircle, CheckCircle2, History, Info } from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingSkeleton,
  StatusBadge,
} from './ui';
import { extractApiError } from '../services/apiClient';
import { forecastsApi } from '../services/supplyChainApi';
import type {
  BacktestEvaluationResponse,
  BacktestOptionsResponse,
  HorizonLabel,
} from '../types/api';
import { formatCategoryLabel, formatNumber } from '../utils/formatters';

function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined) return 'N/A';
  return `${(v * 100).toFixed(digits)}%`;
}

export function BacktestPanel() {
  const [options, setOptions] = useState<BacktestOptionsResponse | null>(null);
  const [cutoffDate, setCutoffDate] = useState<string>('');
  const [horizon, setHorizon] = useState<HorizonLabel>('30d');
  const [category, setCategory] = useState<string>('');
  const [evalWeeks, setEvalWeeks] = useState<number>(4);

  const [evaluation, setEvaluation] = useState<BacktestEvaluationResponse | null>(null);
  const [loadingOptions, setLoadingOptions] = useState(true);
  const [loadingEval, setLoadingEval] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadOptions = useCallback(async () => {
    setLoadingOptions(true);
    setError(null);
    try {
      const opts = await forecastsApi.backtestOptions();
      setOptions(opts);
      // Prefer a cutoff supporting 30d/90d (e.g., 2018-05-21) when available.
      const preferred =
        opts.cutoffs.find((c) => c.cutoff_date === '2018-05-21') ??
        opts.cutoffs.find((c) => c.supported_horizons.includes('30d')) ??
        opts.cutoffs[opts.cutoffs.length - 1];
      if (preferred) {
        setCutoffDate(preferred.cutoff_date);
        const defaultHorizon: HorizonLabel = preferred.supported_horizons.includes('30d')
          ? '30d'
          : preferred.supported_horizons[preferred.supported_horizons.length - 1] || '7d';
        setHorizon(defaultHorizon);
        const hMeta = opts.horizons.find((h) => h.value === defaultHorizon);
        setEvalWeeks(hMeta?.weeks ?? 1);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load backtesting configuration.'));
    } finally {
      setLoadingOptions(false);
    }
  }, []);

  useEffect(() => {
    void loadOptions();
  }, [loadOptions]);

  const selectedCutoffInfo = useMemo(
    () => options?.cutoffs.find((c) => c.cutoff_date === cutoffDate) ?? null,
    [options, cutoffDate],
  );

  const horizonWeeks = useMemo(() => {
    const found = options?.horizons.find((h) => h.value === horizon);
    return found?.weeks ?? 4;
  }, [options, horizon]);

  const runEvaluation = useCallback(async () => {
    if (!cutoffDate || !selectedCutoffInfo) return;
    if (!selectedCutoffInfo.supported_horizons.includes(horizon)) return;
    setLoadingEval(true);
    setError(null);
    try {
      const boundedEval = Math.min(Math.max(1, evalWeeks), horizonWeeks);
      const res = await forecastsApi.backtest({
        cutoff_date: cutoffDate,
        horizon,
        category: category || undefined,
        eval_weeks: boundedEval,
      });
      setEvaluation(res);
    } catch (err) {
      setError(extractApiError(err, 'Failed to run backtest evaluation.'));
      setEvaluation(null);
    } finally {
      setLoadingEval(false);
    }
  }, [cutoffDate, selectedCutoffInfo, horizon, category, evalWeeks, horizonWeeks]);

  useEffect(() => {
    void runEvaluation();
  }, [runEvaluation]);

  function handleCutoffChange(nextCutoff: string) {
    setCutoffDate(nextCutoff);
    const info = options?.cutoffs.find((c) => c.cutoff_date === nextCutoff);
    if (info && !info.supported_horizons.includes(horizon)) {
      const fallback = info.supported_horizons[info.supported_horizons.length - 1] || '7d';
      setHorizon(fallback);
      const hMeta = options?.horizons.find((h) => h.value === fallback);
      setEvalWeeks(hMeta?.weeks ?? 1);
    }
  }

  function handleHorizonChange(nextHorizon: HorizonLabel) {
    setHorizon(nextHorizon);
    const hMeta = options?.horizons.find((h) => h.value === nextHorizon);
    setEvalWeeks(hMeta?.weeks ?? 1);
  }

  const chartData = useMemo(() => {
    if (!evaluation) return [];
    return evaluation.series.map((p) => {
      const lo = p.lower_80;
      const hi = p.upper_80;
      return {
        week: p.week_start_date,
        segment: p.segment,
        trainActual: p.segment === 'train' ? p.actual : undefined,
        evalActual: p.segment === 'eval' ? p.actual : undefined,
        actual: p.actual,
        predicted: p.predicted ?? undefined,
        baseline: p.baseline_predicted ?? undefined,
        lower80: lo ?? undefined,
        upper80: hi ?? undefined,
        range80: lo !== null && hi !== null ? ([lo, hi] as [number, number]) : undefined,
        error: p.error ?? undefined,
        absError: p.abs_error ?? undefined,
        inInterval: p.in_interval_80,
      };
    });
  }, [evaluation]);

  const errorChartData = useMemo(
    () => chartData.filter((d) => d.segment === 'eval' && d.error !== undefined),
    [chartData],
  );

  if (loadingOptions) {
    return <LoadingSkeleton rows={6} />;
  }

  if (error && !options) {
    return <ErrorBanner message={error} onRetry={() => void loadOptions()} />;
  }

  if (!options || options.cutoffs.length === 0) {
    return (
      <EmptyState
        title="No backtest artifacts available"
        description="Run the offline backtesting script to generate precomputed historical evaluation artifacts."
      />
    );
  }

  const m = evaluation?.metrics;
  const globalRef = options.champion_reference?.overall_backtest_4w;
  const improvementPct =
    m?.wape_improvement_vs_baseline !== null && m?.wape_improvement_vs_baseline !== undefined
      ? m.wape_improvement_vs_baseline * 100
      : null;

  return (
    <div className="space-y-6">
      {/* Data quality & scope notice */}
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <div className="space-y-1">
          <p>
            <strong>Historical Olist span (2016–2018):</strong> Complete weekly observations run{' '}
            <code className="rounded bg-amber-100 px-1">{options.dataset_span.first_complete_week}</code>{' '}
            to{' '}
            <code className="rounded bg-amber-100 px-1">{options.dataset_span.last_complete_week}</code>{' '}
            ({options.dataset_span.complete_weeks} weeks, {options.dataset_span.categories}{' '}
            categories). Incomplete trailing weeks{' '}
            <strong>{options.dataset_span.excluded_incomplete_weeks.join(', ')}</strong> (
            {options.dataset_span.excluded_incomplete_rows} rows) are excluded from both training
            and evaluation.
          </p>
          <p className="text-amber-900/90">
            <strong>Zero-leakage offline backtesting:</strong> Models are precomputed strictly on
            data &le; cutoff date (zero retraining during page load). Observed zero-demand weeks
            inside complete periods are kept as genuine zeros and excluded from MAPE only.
          </p>
        </div>
      </div>

      {/* Interactive Controls */}
      <div className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <label className="text-xs">
          <span className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Product Category
          </span>
          <select
            aria-label="Backtest category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
          >
            <option value="">All {options.categories.length} Categories</option>
            {options.categories.map((cat) => (
              <option key={cat} value={cat}>
                {formatCategoryLabel(cat)}
              </option>
            ))}
          </select>
        </label>

        <label className="text-xs">
          <span className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Historical Cutoff Date
          </span>
          <select
            aria-label="Historical cutoff date"
            value={cutoffDate}
            onChange={(e) => handleCutoffChange(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
          >
            {options.cutoffs.map((c) => (
              <option key={c.cutoff_date} value={c.cutoff_date}>
                {c.cutoff_date} (up to {c.max_eval_weeks}w actuals)
              </option>
            ))}
          </select>
        </label>

        <label className="text-xs">
          <span className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Forecast Horizon
          </span>
          <select
            aria-label="Backtest horizon"
            value={horizon}
            onChange={(e) => handleHorizonChange(e.target.value as HorizonLabel)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
          >
            {options.horizons.map((h) => {
              const supported = selectedCutoffInfo?.supported_horizons.includes(h.value) ?? false;
              return (
                <option key={h.value} value={h.value} disabled={!supported}>
                  {h.label}
                  {supported ? '' : ' (exceeds 2018-08-20)'}
                </option>
              );
            })}
          </select>
        </label>

        <label className="text-xs">
          <span className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Evaluation Period (weeks)
          </span>
          <input
            type="number"
            aria-label="Evaluation period weeks"
            min={1}
            max={horizonWeeks}
            value={Math.min(evalWeeks, horizonWeeks)}
            onChange={(e) =>
              setEvalWeeks(Math.min(horizonWeeks, Math.max(1, Number(e.target.value) || 1)))
            }
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
          />
        </label>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void runEvaluation()} />}

      {loadingEval ? (
        <LoadingSkeleton rows={6} />
      ) : !evaluation || !m ? (
        <EmptyState
          title="No evaluation results"
          description="Select a valid historical cutoff date and supported horizon to inspect backtest accuracy."
        />
      ) : (
        <>
          {/* Selected Evaluation Period Metrics */}
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#37441E]">
                <History className="h-4 w-4" />
                <span>
                  Selected Window Metrics — Cutoff {evaluation.cutoff_date}, {evaluation.eval_weeks}w
                  evaluation (
                  {evaluation.category
                    ? formatCategoryLabel(evaluation.category)
                    : `All ${options.categories.length} categories`}
                  )
                </span>
              </div>
              <StatusBadge
                label={
                  improvementPct === null
                    ? 'Baseline N/A'
                    : improvementPct >= 0
                      ? `Beats naive by +${improvementPct.toFixed(2)}% WAPE`
                      : `Trails naive by ${improvementPct.toFixed(2)}% WAPE`
                }
                tone={
                  improvementPct === null ? 'neutral' : improvementPct >= 0 ? 'success' : 'warning'
                }
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                label="Derived Score: 100×(1−WAPE)"
                value={m.normalized_score !== null ? m.normalized_score.toFixed(1) : 'N/A'}
                subtext="Derived score — not guaranteed accuracy"
                icon={<Activity className="h-4 w-4" />}
                headerTone="olive"
              />
              <KpiCard
                label="WAPE (vs. Naive Baseline)"
                value={fmtPct(m.wape, 2)}
                subtext={`Naive: ${fmtPct(m.baseline_wape, 2)} | ${
                  improvementPct !== null
                    ? `${improvementPct >= 0 ? '+' : ''}${improvementPct.toFixed(2)} pts`
                    : 'N/A'
                }`}
                headerTone="gold"
              />
              <KpiCard
                label="MAE / RMSE"
                value={m.mae !== null ? `${formatNumber(m.mae, 2)} / ${formatNumber(m.rmse ?? 0, 2)}` : 'N/A'}
                subtext={`Bias (pred − actual): ${m.bias !== null ? `${m.bias > 0 ? '+' : ''}${formatNumber(m.bias, 2)}` : 'N/A'}`}
                headerTone="olive"
              />
              <KpiCard
                label="80% Interval Coverage"
                value={fmtPct(m.coverage_80, 1)}
                subtext={`${m.n_observations.toLocaleString()} obs · ${m.n_zero_actuals} zero-demand`}
                icon={
                  m.coverage_80 !== null && m.coverage_80 >= 0.7 ? (
                    <CheckCircle2 className="h-4 w-4" />
                  ) : (
                    <AlertCircle className="h-4 w-4" />
                  )
                }
                headerTone="gold"
              />
            </div>

            <div className="grid gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <p className="text-[11px] uppercase tracking-wide text-slate-500">
                  MAPE (Non-Zero Actuals)
                </p>
                <p className="mt-0.5 font-mono font-semibold text-slate-900">
                  {fmtPct(m.mape, 1)}{' '}
                  <span className="font-sans font-normal text-slate-500">
                    ({m.mape_n_nonzero} used, {m.mape_excluded_zeros} zero excluded)
                  </span>
                </p>
              </div>
              <div>
                <p className="text-[11px] uppercase tracking-wide text-slate-500">
                  Total Actual vs. Predicted
                </p>
                <p className="mt-0.5 font-mono font-semibold text-slate-900">
                  {formatNumber(m.total_actual, 0)} vs. {formatNumber(m.total_predicted, 1)}
                </p>
              </div>
              <div>
                <p className="text-[11px] uppercase tracking-wide text-slate-500">
                  Metric Scope
                </p>
                <p className="mt-0.5 font-medium text-slate-800">
                  {evaluation.category
                    ? `Category-specific (${evaluation.category})`
                    : 'Panel-level (category × week)'}
                </p>
              </div>
              <div>
                <p className="text-[11px] uppercase tracking-wide text-slate-500">
                  Global Model Ref. (4w, all cuts)
                </p>
                <p className="mt-0.5 font-mono text-slate-700">
                  {globalRef
                    ? `WAPE ${(globalRef.wape * 100).toFixed(2)}% (MAE ${globalRef.mae.toFixed(2)})`
                    : 'Unavailable'}
                </p>
              </div>
            </div>
          </div>

          {/* Chart 1: Actual vs Predicted + 80% PI + Cutoff Marker */}
          <ChartCard
            title="Historical Training vs. Backtest Actuals & Predictions"
            subtitle={`Solid olive: training demand (≤ ${evaluation.cutoff_date}) · Dark solid: observed evaluation actuals · Dashed blue: XGBoost prediction · Shaded gold: 80% PI`}
          >
            {chartData.length === 0 ? (
              <EmptyState title="No series data" description="No weekly points found for selection." />
            ) : (
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={chartData} margin={{ bottom: 18, left: 10, right: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis
                      dataKey="week"
                      tick={{ fontSize: 10 }}
                      label={{
                        value: 'Week Start Date',
                        position: 'insideBottom',
                        offset: -10,
                        fontSize: 11,
                        fill: '#64748B',
                      }}
                    />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      label={{
                        value: 'Weekly Units',
                        angle: -90,
                        position: 'insideLeft',
                        fontSize: 11,
                        fill: '#64748B',
                      }}
                    />
                    <Tooltip
                      content={({ active, payload, label }) => {
                        if (!active || !payload || payload.length === 0) return null;
                        const row = payload[0]?.payload as (typeof chartData)[number];
                        return (
                          <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs shadow-md">
                            <p className="font-semibold text-[#37441E]">
                              Week: {label}{' '}
                              <span className="font-normal text-slate-500">
                                ({row.segment === 'train' ? 'Training' : 'Evaluation'})
                              </span>
                            </p>
                            <p className="mt-1 text-slate-700">
                              Actual demand:{' '}
                              <strong className="font-mono">{formatNumber(row.actual, 1)}</strong>
                            </p>
                            {row.predicted !== undefined && (
                              <>
                                <p className="text-sky-700">
                                  Predicted demand:{' '}
                                  <strong className="font-mono">
                                    {formatNumber(row.predicted, 1)}
                                  </strong>
                                </p>
                                <p className="text-slate-600">
                                  Absolute error:{' '}
                                  <strong className="font-mono">
                                    {formatNumber(row.absError ?? 0, 1)}
                                  </strong>
                                </p>
                                <p className="text-amber-800">
                                  80% interval:{' '}
                                  <strong className="font-mono">
                                    [{formatNumber(row.lower80 ?? 0, 1)},{' '}
                                    {formatNumber(row.upper80 ?? 0, 1)}]
                                  </strong>
                                </p>
                              </>
                            )}
                          </div>
                        );
                      }}
                    />
                    <Legend verticalAlign="top" height={28} />
                    <ReferenceLine
                      x={evaluation.cutoff_date}
                      stroke="#B45309"
                      strokeDasharray="4 4"
                      strokeWidth={2}
                      label={{
                        value: 'Cutoff',
                        position: 'top',
                        fill: '#92400E',
                        fontSize: 11,
                        fontWeight: 600,
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="range80"
                      name="80% Prediction Interval"
                      stroke="#D4AF37"
                      strokeOpacity={0.6}
                      fill="#D4AF37"
                      fillOpacity={0.22}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="trainActual"
                      name="Training Actuals"
                      stroke="#37441E"
                      strokeWidth={2}
                      dot={{ r: 2 }}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="evalActual"
                      name="Eval Actuals"
                      stroke="#0F172A"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="predicted"
                      name="Predicted Demand"
                      stroke="#0284C7"
                      strokeWidth={2.25}
                      strokeDasharray="5 3"
                      dot={{ r: 3 }}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="baseline"
                      name="Naive Baseline"
                      stroke="#94A3B8"
                      strokeWidth={1.5}
                      strokeDasharray="2 3"
                      dot={false}
                      connectNulls={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            )}
          </ChartCard>

          {/* Chart 2: Weekly Forecast Error */}
          <ChartCard
            title="Weekly Forecast Error (Predicted − Actual)"
            subtitle="Positive bars indicate over-forecasting; negative bars indicate under-forecasting"
          >
            {errorChartData.length === 0 ? (
              <EmptyState title="No evaluation errors" description="No weekly error points available." />
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={errorChartData} margin={{ bottom: 18, left: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis
                      dataKey="week"
                      tick={{ fontSize: 10 }}
                      label={{
                        value: 'Evaluation Week Start',
                        position: 'insideBottom',
                        offset: -10,
                        fontSize: 11,
                        fill: '#64748B',
                      }}
                    />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      label={{
                        value: 'Signed Error (units)',
                        angle: -90,
                        position: 'insideLeft',
                        fontSize: 11,
                        fill: '#64748B',
                      }}
                    />
                    <Tooltip
                      formatter={(value: unknown) => [
                        `${Number(value) > 0 ? '+' : ''}${formatNumber(Number(value), 2)} units`,
                        'Error (Pred − Actual)',
                      ]}
                    />
                    <ReferenceLine y={0} stroke="#475569" strokeWidth={1} />
                    <Bar dataKey="error" name="Forecast Error" radius={[4, 4, 0, 0]}>
                      {errorChartData.map((d) => (
                        <Cell
                          key={d.week}
                          fill={(d.error ?? 0) >= 0 ? '#37441E' : '#DC2626'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </ChartCard>

          <div className="rounded-xl border border-slate-200/80 bg-slate-50 px-4 py-3 text-[11px] leading-relaxed text-slate-600">
            <p>
              <strong className="text-[#37441E]">Metric guide:</strong> <strong>WAPE</strong>{' '}
              (Weighted Absolute Percentage Error) weights errors by actual demand volume, avoiding
              division-by-zero on sparse category-weeks. The <strong>80% prediction interval</strong>{' '}
              is estimated from empirical pre-cutoff validation residuals (q10–q90) and scaled with
              horizon length.
            </p>
            <p className="mt-1">
              <strong className="text-[#37441E]">Seasonality limitation:</strong>{' '}
              {evaluation.seasonality_note}
            </p>
          </div>
        </>
      )}
    </div>
  );
}
