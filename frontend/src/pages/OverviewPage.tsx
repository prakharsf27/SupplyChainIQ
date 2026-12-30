import { useCallback, useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  CheckCircle2,
  Clock,
  DollarSign,
  Package,
  RefreshCw,
  ShieldAlert,
  Store,
  Tag,
} from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingSkeleton,
  StatusBadge,
} from '../components/ui';
import { extractApiError } from '../services/apiClient';
import { dashboardApi, shipmentsApi } from '../services/supplyChainApi';
import type {
  CategoryPerformanceItem,
  DashboardSummary,
  DeliveryStatusStat,
  DemandTrendPoint,
  SellerSummaryResponse,
  StateDeliveryStat,
} from '../types/api';
import { formatCurrencyBRL, formatNumber, formatPct } from '../utils/formatters';

const STATUS_COLORS = ['#0EA5E9', '#10B981', '#F59E0B', '#EF4444', '#6366F1', '#64748B'];

const ROADMAP = [
  { id: 'P0', label: 'Architecture', status: 'Complete' },
  { id: 'P1', label: 'Foundation', status: 'Complete' },
  { id: 'P2', label: 'ETL Pipeline', status: 'Complete' },
  { id: 'P3', label: 'ML Models', status: 'Complete' },
  { id: 'P4', label: 'Backend APIs', status: 'Complete' },
  { id: 'P5', label: 'Frontend UI', status: 'Complete' },
  { id: 'P6', label: 'AI Copilot', status: 'Complete' },
  { id: 'P7', label: 'QA & CI/CD', status: 'Complete' },
  { id: 'P8', label: 'Cloud Deploy', status: 'In Progress' },
];

export function OverviewPage() {
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [trends, setTrends] = useState<DemandTrendPoint[]>([]);
  const [categories, setCategories] = useState<CategoryPerformanceItem[]>([]);
  const [states, setStates] = useState<StateDeliveryStat[]>([]);
  const [sellers, setSellers] = useState<SellerSummaryResponse | null>(null);
  const [statuses, setStatuses] = useState<DeliveryStatusStat[]>([]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params = {
      ...(startDate ? { start_date: startDate } : {}),
      ...(endDate ? { end_date: endDate } : {}),
    };
    try {
      const [s, t, c, st, sel, stat] = await Promise.all([
        dashboardApi.summary(params),
        dashboardApi.trends({ ...params, granularity: 'month' }),
        dashboardApi.categories({ ...params, limit: 10 }),
        dashboardApi.deliveryByState(params),
        dashboardApi.sellerSummary({ top_n: 5, min_orders: 20 }),
        shipmentsApi.statusStats(),
      ]);
      setSummary(s);
      setTrends(t);
      setCategories(c);
      setStates(st.slice(0, 12));
      setSellers(sel);
      setStatuses(stat);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load executive dashboard data.'));
    } finally {
      setLoading(false);
    }
  }, [startDate, endDate]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-end sm:justify-between">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#37441E]">
              Start Date
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#37441E]">
              End Date
            </label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
            />
          </div>
          {(startDate || endDate) && (
            <button
              type="button"
              onClick={() => {
                setStartDate('');
                setEndDate('');
              }}
              className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              Clear filters
            </button>
          )}
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          disabled={loading}
          className="inline-flex w-fit items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadAll()} />}

      {loading && !summary ? (
        <LoadingSkeleton rows={6} />
      ) : summary ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="Total Orders"
              value={formatNumber(summary.total_orders)}
              subtext={`${formatNumber(summary.delivered_orders)} delivered`}
              icon={<Package className="h-4 w-4" />}
              tone="info"
              headerTone="olive"
            />
            <KpiCard
              label="Total Revenue"
              value={formatCurrencyBRL(summary.total_revenue)}
              subtext={`Avg order: ${formatCurrencyBRL(summary.avg_order_value)}`}
              icon={<DollarSign className="h-4 w-4" />}
              tone="success"
              headerTone="gold"
            />
            <KpiCard
              label="On-Time Delivery"
              value={formatPct(summary.on_time_delivery_pct)}
              subtext={`${formatNumber(summary.on_time_orders)} on-time orders`}
              icon={<CheckCircle2 className="h-4 w-4" />}
              tone="success"
              headerTone="olive"
            />
            <KpiCard
              label="Delayed Shipments"
              value={formatPct(summary.delayed_delivery_pct)}
              subtext={`${formatNumber(summary.delayed_orders)} late deliveries`}
              icon={<ShieldAlert className="h-4 w-4" />}
              tone="danger"
              headerTone="gold"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="Avg Delivery Time"
              value={summary.avg_delivery_days !== null ? `${summary.avg_delivery_days} days` : '—'}
              subtext="Purchase to customer delivery"
              icon={<Clock className="h-4 w-4" />}
              headerTone="gold"
            />
            <KpiCard
              label="Marketplace Sellers"
              value={formatNumber(summary.active_sellers)}
              subtext="Active in selected period"
              icon={<Store className="h-4 w-4" />}
              headerTone="olive"
            />
            <KpiCard
              label="Product Categories"
              value={formatNumber(summary.active_categories)}
              subtext="English-mapped Olist categories"
              icon={<Tag className="h-4 w-4" />}
              headerTone="gold"
            />
            <KpiCard
              label="Cancelled Orders"
              value={formatNumber(summary.cancelled_orders)}
              subtext="Excluded from demand models"
              icon={<ShieldAlert className="h-4 w-4" />}
              tone="warning"
              headerTone="olive"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartCard title="Revenue Trend (BRL)" subtitle="Monthly gross item revenue from Gold layer" headerTone="olive">
              {trends.length === 0 ? (
                <EmptyState title="No trend data" description="Adjust date filters to view trends." />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                      <Tooltip formatter={(val: number) => formatCurrencyBRL(val)} />
                      <Area
                        type="monotone"
                        dataKey="gross_revenue"
                        name="Gross Revenue"
                        stroke="#0284C7"
                        fill="#BAE6FD"
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>

            <ChartCard title="Order Volume Over Time" subtitle="Monthly distinct orders & items sold" headerTone="gold">
              {trends.length === 0 ? (
                <EmptyState title="No volume data" description="Adjust date filters to view volume." />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Line
                        type="monotone"
                        dataKey="order_count"
                        name="Orders"
                        stroke="#0F172A"
                        strokeWidth={2}
                        dot={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="item_quantity"
                        name="Items Sold"
                        stroke="#10B981"
                        strokeWidth={2}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartCard
              title="Top Product Categories by Revenue"
              subtitle="Order value & delay rate across top 10 categories"
              headerTone="gold"
            >
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={categories} layout="vertical" margin={{ left: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                    <YAxis type="category" dataKey="category_name_en" width={120} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val: number) => formatCurrencyBRL(val)} />
                    <Bar dataKey="gross_revenue" name="Revenue (BRL)" fill="#0284C7" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Delivery Delay Rate by State (Top 12)"
              subtitle="Percentage of delivered orders arriving after estimated date"
              headerTone="olive"
            >
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={states}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="state" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} unit="%" />
                    <Tooltip formatter={(val: number) => `${val}%`} />
                    <Bar dataKey="delay_rate_pct" name="Delay Rate %" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            <ChartCard title="Order Status Distribution" subtitle="All processed orders" headerTone="olive">
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={statuses}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="order_status" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="order_count" name="Orders" radius={[4, 4, 0, 0]}>
                      {statuses.map((entry, idx) => (
                        <Cell key={entry.order_status} fill={STATUS_COLORS[idx % STATUS_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <div className="lg:col-span-2">
              <ChartCard
                title="Marketplace Seller Overview"
                subtitle={`Top vs. underperforming sellers (minimum ${sellers?.min_orders_threshold ?? 20} orders)`}
                headerTone="gold"
              >
                {sellers && (
                  <div className="grid gap-4 md:grid-cols-2">
                    <div>
                      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-emerald-700">
                        Top Performing
                      </p>
                      <div className="divide-y divide-slate-100 rounded-lg border border-slate-100">
                        {sellers.top_performing.map((s) => (
                          <div key={s.seller_id} className="flex items-center justify-between px-3 py-2 text-xs">
                            <div>
                              <p className="font-mono font-medium text-slate-800">{s.seller_id.slice(0, 10)}…</p>
                              <p className="text-[11px] text-slate-500">
                                {s.seller_state} · {s.total_orders} orders
                              </p>
                            </div>
                            <StatusBadge label={`${s.reliability_score ?? '—'}`} tone="success" />
                          </div>
                        ))}
                      </div>
                    </div>
                    <div>
                      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-rose-700">
                        Needs Attention
                      </p>
                      <div className="divide-y divide-slate-100 rounded-lg border border-slate-100">
                        {sellers.underperforming.map((s) => (
                          <div key={s.seller_id} className="flex items-center justify-between px-3 py-2 text-xs">
                            <div>
                              <p className="font-mono font-medium text-slate-800">{s.seller_id.slice(0, 10)}…</p>
                              <p className="text-[11px] text-slate-500">
                                {s.seller_state} · {s.delayed_pct}% delayed
                              </p>
                            </div>
                            <StatusBadge label={`${s.reliability_score ?? '—'}`} tone="danger" />
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </ChartCard>
            </div>
          </div>

          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[#37441E]">
                Platform Delivery Roadmap
              </h3>
              <span className="text-[11px] text-slate-400">
                Data window: {summary.date_range.min_purchase_ts?.slice(0, 10) || '—'} →{' '}
                {summary.date_range.max_purchase_ts?.slice(0, 10) || '—'}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-9">
              {ROADMAP.map((p) => (
                <div key={p.id} className="rounded-lg border border-slate-100 bg-slate-50 px-2 py-2 text-center">
                  <p className="text-[11px] font-bold text-slate-800">{p.id}</p>
                  <p className="truncate text-[10px] text-slate-500">{p.label}</p>
                  <span
                    className={`mt-1 inline-block rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase ${
                      p.status === 'Complete'
                        ? 'bg-emerald-100 text-emerald-700'
                        : p.status === 'In Progress'
                          ? 'bg-sky-100 text-sky-700'
                          : 'bg-slate-200 text-slate-600'
                    }`}
                  >
                    {p.status}
                  </span>
                </div>
              ))}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
