import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Database, GitBranch, RefreshCw } from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingSkeleton,
  StatusBadge,
} from '../components/ui';
import { extractApiError } from '../services/apiClient';
import { pipelineApi } from '../services/supplyChainApi';
import type {
  ModelMetricItem,
  ModelRegistryItem,
  PipelineRunItem,
  QualityReport,
} from '../types/api';
import { formatDateTime, formatNumber } from '../utils/formatters';

export function PipelinePage() {
  const [latest, setLatest] = useState<PipelineRunItem | null>(null);
  const [runs, setRuns] = useState<PipelineRunItem[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [dq, setDq] = useState<QualityReport | null>(null);
  const [models, setModels] = useState<ModelRegistryItem[]>([]);
  const [selectedModel, setSelectedModel] = useState<ModelRegistryItem | null>(null);
  const [metrics, setMetrics] = useState<ModelMetricItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [lat, r, c, q, m] = await Promise.all([
        pipelineApi.latest(),
        pipelineApi.runs(),
        pipelineApi.tableCounts(),
        pipelineApi.qualityReport(),
        pipelineApi.models(),
      ]);
      setLatest(lat);
      setRuns(r);
      setCounts(c);
      setDq(q);
      setModels(m);
      if (m.length > 0 && !selectedModel) {
        setSelectedModel(m[0]);
        const met = await pipelineApi.modelMetrics(m[0].id);
        setMetrics(met);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load pipeline monitoring data.'));
    } finally {
      setLoading(false);
    }
  }, [selectedModel]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function selectModel(model: ModelRegistryItem) {
    setSelectedModel(model);
    try {
      const met = await pipelineApi.modelMetrics(model.id);
      setMetrics(met);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load model metrics.'));
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-600">
          Admin-only view of verified ETL executions, PostgreSQL row counts, data quality checks,
          and registered MLflow/PostgreSQL models.
        </p>
        <button
          type="button"
          onClick={() => void loadAll()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#37441E] px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-[#2B3517] disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadAll()} />}

      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="Latest ETL Status"
              value={latest?.status?.toUpperCase() || 'NONE'}
              subtext={latest ? `${latest.duration_seconds ?? '—'}s duration` : 'No runs recorded'}
              icon={<GitBranch className="h-4 w-4" />}
              tone={latest?.status === 'succeeded' ? 'success' : 'danger'}
              headerTone="olive"
            />
            <KpiCard
              label="Rows Processed"
              value={formatNumber(latest?.records_processed ?? 0)}
              subtext={`${formatNumber(latest?.records_rejected ?? 0)} quarantined`}
              icon={<Database className="h-4 w-4" />}
              tone="info"
              headerTone="gold"
            />
            <KpiCard
              label="Data Quality Gate"
              value={dq?.overall_status || 'UNAVAILABLE'}
              subtext={
                dq?.total_checks !== undefined
                  ? `${dq.passed_checks}/${dq.total_checks} checks passed`
                  : ''
              }
              icon={<CheckCircle2 className="h-4 w-4" />}
              tone={dq?.overall_status === 'PASSED' ? 'success' : 'warning'}
              headerTone="olive"
            />
            <KpiCard
              label="Registered Models"
              value={String(models.length)}
              subtext="Active XGBoost champions"
              tone="info"
              headerTone="gold"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartCard title="Pipeline Execution History" subtitle="Audit rows from pipeline_executions">
              {runs.length === 0 ? (
                <EmptyState title="No runs yet" description="Execute the ETL CLI to populate history." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Layer</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2 text-right">Processed</th>
                        <th className="px-3 py-2 text-right">Duration</th>
                        <th className="px-3 py-2">Started</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {runs.map((r) => (
                        <tr key={r.id}>
                          <td className="px-3 py-2 font-medium">{r.layer}</td>
                          <td className="px-3 py-2">
                            <StatusBadge
                              label={r.status}
                              tone={r.status === 'succeeded' ? 'success' : 'danger'}
                            />
                          </td>
                          <td className="px-3 py-2 text-right font-mono">{formatNumber(r.records_processed)}</td>
                          <td className="px-3 py-2 text-right font-mono">{r.duration_seconds ?? '—'}s</td>
                          <td className="px-3 py-2 text-slate-500">{formatDateTime(r.started_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </ChartCard>

            <ChartCard title="PostgreSQL Table Row Counts" subtitle="Live warehouse record totals">
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                {Object.entries(counts).map(([table, count]) => (
                  <div
                    key={table}
                    className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2"
                  >
                    <span className="truncate font-mono text-slate-700">{table}</span>
                    <span className="font-semibold text-slate-900">{formatNumber(count)}</span>
                  </div>
                ))}
              </div>
            </ChartCard>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartCard title="Registered ML Models" subtitle="Select a model to inspect evaluation metrics">
              <div className="space-y-2.5">
                {models.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => void selectModel(m)}
                    className={`w-full rounded-xl border p-3.5 text-left transition ${
                      selectedModel?.id === m.id
                        ? 'border-sky-500 bg-sky-50/70'
                        : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-semibold text-slate-900">{m.model_name}</p>
                      <StatusBadge label={`v${m.version} · ${m.algorithm}`} tone="info" />
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {m.task_type} · Trained {formatDateTime(m.trained_at)}
                    </p>
                  </button>
                ))}
              </div>
            </ChartCard>

            <ChartCard
              title={`Model Metrics${selectedModel ? ` — ${selectedModel.model_name}` : ''}`}
              subtitle="Logged evaluation metrics from PostgreSQL model_metrics"
            >
              <div className="max-h-72 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Split</th>
                      <th className="px-3 py-2">Metric</th>
                      <th className="px-3 py-2 text-right">Value</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {metrics.map((m, idx) => (
                      <tr key={`${m.split_name}-${m.metric_name}-${idx}`}>
                        <td className="px-3 py-1.5 font-mono text-[11px] text-slate-600">{m.split_name}</td>
                        <td className="px-3 py-1.5 text-slate-800">{m.metric_name}</td>
                        <td className="px-3 py-1.5 text-right font-mono font-medium">
                          {Number(m.metric_value).toFixed(4)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ChartCard>
          </div>

          {dq && dq.checks.length > 0 && (
            <ChartCard
              title="Data Quality Check Results"
              subtitle={`${dq.passed_checks}/${dq.total_checks} passed · Generated ${formatDateTime(dq.generated_at)}`}
            >
              <div className="max-h-72 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Check</th>
                      <th className="px-3 py-2">Category</th>
                      <th className="px-3 py-2">Result</th>
                      <th className="px-3 py-2">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {dq.checks.map((chk) => (
                      <tr key={chk.check_name}>
                        <td className="px-3 py-1.5 font-mono text-[11px] text-slate-800">{chk.check_name}</td>
                        <td className="px-3 py-1.5 text-slate-600">{chk.category}</td>
                        <td className="px-3 py-1.5">
                          <StatusBadge
                            label={chk.passed ? 'PASS' : 'FAIL'}
                            tone={chk.passed ? 'success' : 'danger'}
                          />
                        </td>
                        <td className="px-3 py-1.5 text-slate-500">{chk.details}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ChartCard>
          )}
        </>
      )}
    </div>
  );
}
