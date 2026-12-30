import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AlertTriangle, Boxes, Loader2, Trash2 } from 'lucide-react';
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
import { forecastsApi, inventoryApi } from '../services/supplyChainApi';
import type { InventoryScenarioResult, InventorySimulationInput } from '../types/api';
import { formatDateTime, formatNumber } from '../utils/formatters';

export function InventoryPage() {
  const { hasRole } = useAuth();
  const canSimulate = hasRole('admin', 'analyst');

  const [categories, setCategories] = useState<string[]>([]);
  const [scenarios, setScenarios] = useState<InventoryScenarioResult[]>([]);
  const [result, setResult] = useState<InventoryScenarioResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState<InventorySimulationInput>({
    scenario_name: 'Peak Season Buffer Plan',
    category_name_en: 'bed_bath_table',
    current_stock: 250,
    avg_daily_demand: 15,
    use_forecast_demand: true,
    lead_time_days: 10,
    safety_stock_days: 7,
    planning_period_days: 30,
    save: true,
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cats, sc] = await Promise.all([forecastsApi.categories(), inventoryApi.scenarios()]);
      setCategories(cats);
      setScenarios(sc);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load inventory simulator data.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await inventoryApi.simulate(form);
      setResult(res);
      if (form.save) {
        await loadAll();
      }
    } catch (err) {
      setError(extractApiError(err, 'Inventory simulation failed.'));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(id: string) {
    try {
      await inventoryApi.deleteScenario(id);
      setScenarios((prev) => prev.filter((s) => s.id !== id));
    } catch (err) {
      setError(extractApiError(err, 'Failed to delete scenario.'));
    }
  }

  const scenarioKey = (s: {
    scenario_name: string;
    category_name_en?: string | null;
    current_stock: number;
    lead_time_days: number;
    safety_stock_days: number;
    planning_period_days: number;
  }) =>
    [
      s.scenario_name.trim().toLowerCase(),
      s.category_name_en || '',
      s.current_stock,
      s.lead_time_days,
      s.safety_stock_days,
      s.planning_period_days,
    ].join('|');

  const keyCounts = new Map<string, number>();
  for (const s of scenarios) {
    const k = scenarioKey(s);
    keyCounts.set(k, (keyCounts.get(k) || 0) + 1);
  }

  const comparisonData = scenarios.slice(0, 8).map((s) => ({
    name: `${s.scenario_name.slice(0, 12)}${s.id ? ` #${s.id.slice(0, 4)}` : ''}`,
    current: s.current_stock,
    reorder_point: s.reorder_point,
    replenish: s.suggested_replenishment_qty,
  }));

  const isDuplicateDraft = form.save && keyCounts.has(scenarioKey(form));

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2.5 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-xs text-indigo-900">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
        <p>
          <StatusBadge label="SIMULATED" tone="purple" />{' '}
          <strong className="ml-1">Simulated inventory planning:</strong> The Olist dataset does
          not contain real warehouse inventory snapshots. All stock levels, reorder points, and
          stockout risk scores are calculated from your inputs and/or the XGBoost 30-day demand
          forecast.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-6 lg:grid-cols-5">
        <form
          onSubmit={handleSubmit}
          className="space-y-3.5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#37441E]">Scenario Parameters</h3>
            <StatusBadge label="SIMULATED" tone="purple" />
          </div>

          <label className="block text-xs">
            <span className="text-slate-600">Scenario Name</span>
            <input
              type="text"
              required
              value={form.scenario_name}
              onChange={(e) => setForm((p) => ({ ...p, scenario_name: e.target.value }))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </label>

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={form.use_forecast_demand}
              onChange={(e) => setForm((p) => ({ ...p, use_forecast_demand: e.target.checked }))}
              className="rounded border-slate-300 text-sky-600"
            />
            Derive daily demand from 30d XGBoost forecast
          </label>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <label className="col-span-2">
              <span className="text-slate-600">Product Category</span>
              <select
                value={form.category_name_en || ''}
                onChange={(e) => setForm((p) => ({ ...p, category_name_en: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5"
              >
                {categories.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span className="text-slate-600">Current Stock</span>
              <input
                type="number"
                min={0}
                required
                value={form.current_stock}
                onChange={(e) => setForm((p) => ({ ...p, current_stock: Number(e.target.value) }))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            {!form.use_forecast_demand && (
              <label>
                <span className="text-slate-600">Avg Daily Demand</span>
                <input
                  type="number"
                  min={0}
                  step="0.1"
                  required
                  value={form.avg_daily_demand ?? 0}
                  onChange={(e) => setForm((p) => ({ ...p, avg_daily_demand: Number(e.target.value) }))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </label>
            )}
            <label>
              <span className="text-slate-600">Lead Time (days)</span>
              <input
                type="number"
                min={1}
                required
                value={form.lead_time_days}
                onChange={(e) => setForm((p) => ({ ...p, lead_time_days: Number(e.target.value) }))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Safety Stock (days)</span>
              <input
                type="number"
                min={0}
                required
                value={form.safety_stock_days}
                onChange={(e) => setForm((p) => ({ ...p, safety_stock_days: Number(e.target.value) }))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label>
              <span className="text-slate-600">Planning Period (days)</span>
              <input
                type="number"
                min={1}
                required
                value={form.planning_period_days}
                onChange={(e) => setForm((p) => ({ ...p, planning_period_days: Number(e.target.value) }))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </label>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={form.save}
              onChange={(e) => setForm((p) => ({ ...p, save: e.target.checked }))}
              className="rounded border-slate-300 text-sky-600"
            />
            Save scenario to PostgreSQL for comparison
          </label>

          {isDuplicateDraft && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-900">
              A saved scenario with this exact name and parameters already exists. Consider renaming
              it so comparisons remain easy to distinguish.
            </p>
          )}

          <button
            type="submit"
            disabled={!canSimulate || submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#37441E] px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-[#2B3517] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Boxes className="h-4 w-4" />}
            Run Simulation
          </button>
        </form>

        <div className="space-y-5 lg:col-span-3">
          {result ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                label="Reorder Point"
                value={formatNumber(result.reorder_point, 1)}
                subtext={`Lead-time demand: ${formatNumber(result.lead_time_demand, 1)}`}
                tone="info"
                headerTone="olive"
              />
              <KpiCard
                label="Suggested Replenishment"
                value={formatNumber(result.suggested_replenishment_qty, 1)}
                subtext={`Target: ${formatNumber(result.target_inventory, 1)}`}
                tone="warning"
                headerTone="gold"
              />
              <KpiCard
                label="Stockout Risk"
                value={`${(result.estimated_stockout_risk * 100).toFixed(1)}%`}
                subtext={`Band: ${result.risk_band}`}
                tone={result.risk_band === 'High' ? 'danger' : result.risk_band === 'Medium' ? 'warning' : 'success'}
                headerTone="olive"
              />
              <KpiCard
                label="Projected Remaining"
                value={formatNumber(result.projected_remaining_inventory, 1)}
                subtext={`Demand source: ${result.demand_source}`}
                headerTone="gold"
              />
            </div>
          ) : (
            <EmptyState
              title="Run a scenario simulation"
              description="Configure stock, lead time, and safety stock parameters to inspect replenishment recommendations."
            />
          )}

          {comparisonData.length > 0 && (
            <ChartCard title="Saved Scenario Comparison (SIMULATED)" subtitle="Current stock vs reorder point & suggested order quantity">
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={comparisonData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="current" name="Current Stock" fill="#0F172A" />
                    <Bar dataKey="reorder_point" name="Reorder Point" fill="#0284C7" />
                    <Bar dataKey="replenish" name="Suggested Order" fill="#F59E0B" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          )}
        </div>
      </div>

      <ChartCard title="Saved Inventory Scenarios" subtitle="All scenarios are tagged SIMULATED in PostgreSQL">
        {loading ? (
          <LoadingSkeleton rows={3} />
        ) : scenarios.length === 0 ? (
          <EmptyState title="No saved scenarios" description="Save a simulation to compare stock strategies side by side." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Scenario</th>
                  <th className="px-3 py-2">Category</th>
                  <th className="px-3 py-2">Inputs (Stock / LT / SS / Plan)</th>
                  <th className="px-3 py-2 text-right">Reorder Pt</th>
                  <th className="px-3 py-2 text-right">Replenish</th>
                  <th className="px-3 py-2">Risk</th>
                  <th className="px-3 py-2">Created</th>
                  <th className="px-3 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {scenarios.map((s) => {
                  const isDup = (keyCounts.get(scenarioKey(s)) || 0) > 1;
                  return (
                    <tr key={s.id}>
                      <td className="px-3 py-2 font-medium text-slate-800">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span>{s.scenario_name}</span>
                          <StatusBadge label="SIMULATED" tone="purple" />
                          {s.id && (
                            <span className="font-mono text-[10px] text-slate-400">
                              #{s.id.slice(0, 6)}
                            </span>
                          )}
                          {isDup && <StatusBadge label="Duplicate inputs" tone="warning" />}
                        </div>
                      </td>
                      <td className="px-3 py-2 text-slate-600">{s.category_name_en || 'N/A'}</td>
                      <td className="px-3 py-2 font-mono text-[11px] text-slate-600">
                        {formatNumber(s.current_stock, 0)} / {s.lead_time_days}d / {s.safety_stock_days}d /{' '}
                        {s.planning_period_days}d
                      </td>
                      <td className="px-3 py-2 text-right font-mono">{formatNumber(s.reorder_point, 1)}</td>
                      <td className="px-3 py-2 text-right font-mono">
                        {formatNumber(s.suggested_replenishment_qty, 1)}
                      </td>
                      <td className="px-3 py-2">
                        <StatusBadge
                          label={s.risk_band}
                          tone={
                            s.risk_band === 'High'
                              ? 'danger'
                              : s.risk_band === 'Medium'
                                ? 'warning'
                                : 'success'
                          }
                        />
                      </td>
                      <td className="px-3 py-2 text-slate-500">{formatDateTime(s.created_at)}</td>
                      <td className="px-3 py-2 text-right">
                        {canSimulate && s.id && (
                          <button
                            type="button"
                            onClick={() => void handleDelete(s.id!)}
                            aria-label={`Delete ${s.scenario_name}`}
                            className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </ChartCard>
    </div>
  );
}
