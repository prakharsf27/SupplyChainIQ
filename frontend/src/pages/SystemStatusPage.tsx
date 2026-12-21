import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Code2,
  Database,
  Loader2,
  RefreshCw,
  Server,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { API_BASE_URL } from '../services/apiClient';
import { fetchBackendHealth } from '../services/healthApi';
import type { HealthCheckResult } from '../types/health';

type ViewState =
  | { kind: 'loading' }
  | { kind: 'success'; result: HealthCheckResult }
  | { kind: 'error'; message: string };

const PHASES = [
  { id: 'Phase 0', title: 'Architecture & ER Design', status: 'Complete' },
  { id: 'Phase 1', title: 'Monorepo, API & UI Foundation', status: 'Active' },
  { id: 'Phase 2', title: 'Olist ETL (Bronze / Silver / Gold)', status: 'Pending' },
  { id: 'Phase 3', title: 'ML Forecasting & Delay Risk', status: 'Pending' },
  { id: 'Phase 4', title: 'Backend Auth, Analytics & Reports', status: 'Pending' },
  { id: 'Phase 5', title: 'Full Enterprise Dashboard UI', status: 'Pending' },
  { id: 'Phase 6', title: 'Amazon Bedrock AI Copilot', status: 'Pending' },
  { id: 'Phase 7', title: 'End-to-End QA & CI/CD', status: 'Pending' },
  { id: 'Phase 8', title: 'AWS Terraform Deployment', status: 'Pending' },
];

export function SystemStatusPage() {
  const [state, setState] = useState<ViewState>({ kind: 'loading' });
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [showRawJson, setShowRawJson] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const loadHealth = useCallback(async (background = false) => {
    if (background) {
      setIsRefreshing(true);
    } else {
      setState({ kind: 'loading' });
    }
    try {
      const result = await fetchBackendHealth();
      setState({ kind: 'success', result });
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : 'Unable to reach the FastAPI backend health endpoint.';
      setState({ kind: 'error', message });
    } finally {
      setIsRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth(false);
  }, [loadHealth]);

  useEffect(() => {
    if (!autoRefresh) return;
    const timer = window.setInterval(() => {
      void loadHealth(true);
    }, 15000);
    return () => window.clearInterval(timer);
  }, [autoRefresh, loadHealth]);

  const health = state.kind === 'success' ? state.result.data : null;
  const roundTripMs = state.kind === 'success' ? state.result.roundTripMs : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            System Status &amp; Foundation Check
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Live connectivity verification between the React frontend, FastAPI backend, and
            PostgreSQL database via <code className="rounded bg-slate-200/70 px-1.5 py-0.5 text-xs">{API_BASE_URL}/health</code>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(event) => setAutoRefresh(event.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
            />
            Auto-refresh (15s)
          </label>
          <button
            type="button"
            onClick={() => void loadHealth(state.kind === 'success')}
            disabled={isRefreshing || state.kind === 'loading'}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
            Check Health
          </button>
        </div>
      </div>

      {state.kind === 'loading' && (
        <div
          role="status"
          className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600 shadow-sm"
        >
          <Loader2 className="h-5 w-5 animate-spin text-sky-600" />
          Checking backend API and database health...
        </div>
      )}

      {state.kind === 'error' && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-rose-900 shadow-sm"
        >
          <div className="flex items-start gap-3">
            <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
            <div>
              <h3 className="text-sm font-semibold">Backend API Unreachable</h3>
              <p className="mt-1 text-sm text-rose-800">{state.message}</p>
              <p className="mt-2 text-xs text-rose-700">
                Verify the FastAPI server is running at{' '}
                <code className="rounded bg-rose-100 px-1 py-0.5">{API_BASE_URL}</code> and that
                CORS allows this origin.
              </p>
            </div>
          </div>
        </div>
      )}

      {health && (
        <>
          <div
            className={`flex flex-col gap-3 rounded-xl border p-4 sm:flex-row sm:items-center sm:justify-between ${
              health.status === 'healthy'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                : 'border-amber-200 bg-amber-50 text-amber-900'
            }`}
          >
            <div className="flex items-center gap-3">
              {health.status === 'healthy' ? (
                <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
              ) : (
                <AlertTriangle className="h-5 w-5 shrink-0 text-amber-600" />
              )}
              <div>
                <p className="text-sm font-semibold">
                  {health.status === 'healthy'
                    ? 'All foundation services are healthy'
                    : 'Backend is running, but database connectivity is degraded'}
                </p>
                <p className="text-xs opacity-80">
                  {health.service} v{health.version} · {health.environment} environment · Checked{' '}
                  {new Date(health.timestamp).toLocaleString()}
                </p>
              </div>
            </div>
            <span
              className={`inline-flex w-fit items-center rounded-full px-2.5 py-1 text-xs font-semibold uppercase tracking-wide ${
                health.status === 'healthy'
                  ? 'bg-emerald-600 text-white'
                  : 'bg-amber-600 text-white'
              }`}
            >
              {health.status}
            </span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-medium uppercase tracking-wide">FastAPI Backend</span>
                <Server className="h-4 w-4 text-sky-600" />
              </div>
              <p className="mt-3 text-xl font-semibold text-slate-900">Connected</p>
              <p className="mt-1 text-xs text-slate-500">
                Round-trip: {roundTripMs !== null ? `${roundTripMs} ms` : '—'}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-medium uppercase tracking-wide">PostgreSQL DB</span>
                <Database
                  className={`h-4 w-4 ${
                    health.database.status === 'connected' ? 'text-emerald-600' : 'text-amber-600'
                  }`}
                />
              </div>
              <p className="mt-3 text-xl font-semibold capitalize text-slate-900">
                {health.database.status}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {health.database.latency_ms !== null
                  ? `SELECT 1 latency: ${health.database.latency_ms} ms`
                  : health.database.error || 'No latency recorded'}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-medium uppercase tracking-wide">API Uptime</span>
                <Clock className="h-4 w-4 text-slate-500" />
              </div>
              <p className="mt-3 text-xl font-semibold text-slate-900">
                {health.uptime_seconds.toFixed(1)}s
              </p>
              <p className="mt-1 text-xs text-slate-500">{health.capabilities.phase}</p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-medium uppercase tracking-wide">Amazon Bedrock</span>
                <Sparkles className="h-4 w-4 text-slate-400" />
              </div>
              <p className="mt-3 text-xl font-semibold text-slate-900">
                {health.capabilities.bedrock_configured ? 'Configured' : 'Not Configured'}
              </p>
              <p className="mt-1 text-xs text-slate-500">Scheduled for Phase 6 integration</p>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
            <button
              type="button"
              onClick={() => setShowRawJson((prev) => !prev)}
              className="flex w-full items-center justify-between px-5 py-3.5 text-left text-sm font-medium text-slate-800 hover:bg-slate-50"
            >
              <span className="flex items-center gap-2">
                <Code2 className="h-4 w-4 text-slate-500" />
                Raw Health Payload
              </span>
              <span className="text-xs text-slate-500">{showRawJson ? 'Hide' : 'Show'}</span>
            </button>
            {showRawJson && (
              <pre className="overflow-x-auto border-t border-slate-200 bg-slate-950 p-4 text-xs leading-relaxed text-slate-200">
                {JSON.stringify(health, null, 2)}
              </pre>
            )}
          </div>
        </>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-900">Delivery Roadmap</h3>
        <p className="mt-1 text-xs text-slate-500">
          Business analytics modules remain empty until real Olist ETL pipelines and ML models are
          verified.
        </p>
        <div className="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {PHASES.map((phase) => (
            <div
              key={phase.id}
              className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5"
            >
              <div>
                <p className="text-xs font-semibold text-slate-900">{phase.id}</p>
                <p className="text-xs text-slate-600">{phase.title}</p>
              </div>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                  phase.status === 'Complete'
                    ? 'bg-emerald-100 text-emerald-700'
                    : phase.status === 'Active'
                      ? 'bg-sky-100 text-sky-700'
                      : 'bg-slate-200 text-slate-600'
                }`}
              >
                {phase.status}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
