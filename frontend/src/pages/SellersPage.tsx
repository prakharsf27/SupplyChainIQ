import { useCallback, useEffect, useState } from 'react';
import {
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
import { Info } from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
  Modal,
  Pagination,
  StatusBadge,
} from '../components/ui';
import { extractApiError } from '../services/apiClient';
import { sellersApi } from '../services/supplyChainApi';
import type {
  PaginatedResponse,
  SellerDetail,
  SellerGeoStat,
  SellerMethodology,
  SellerRankingItem,
} from '../types/api';
import { formatCurrencyBRL } from '../utils/formatters';

export function SellersPage() {
  const [page, setPage] = useState(1);
  const [stateFilter, setStateFilter] = useState('');
  const [minOrders, setMinOrders] = useState(1);
  const [sortBy, setSortBy] = useState('reliability_score');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');

  const [tableData, setTableData] = useState<PaginatedResponse<SellerRankingItem> | null>(null);
  const [geo, setGeo] = useState<SellerGeoStat[]>([]);
  const [methodology, setMethodology] = useState<SellerMethodology | null>(null);
  const [detail, setDetail] = useState<SellerDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);

  const loadSellers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await sellersApi.list({
        page,
        page_size: 15,
        state: stateFilter.trim() ? stateFilter.trim().toUpperCase() : undefined,
        min_orders: minOrders,
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      setTableData(res);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load sellers.'));
    } finally {
      setLoading(false);
    }
  }, [page, stateFilter, minOrders, sortBy, sortDir]);

  const loadSupplementary = useCallback(() => {
    setMetaError(null);
    Promise.all([sellersApi.geo(), sellersApi.methodology()])
      .then(([g, m]) => {
        setGeo(g.slice(0, 12));
        setMethodology(m);
      })
      .catch((err) => {
        setMetaError(
          extractApiError(err, 'Unable to load geographic summary right now. Please retry.'),
        );
      });
  }, []);

  useEffect(() => {
    void loadSellers();
  }, [loadSellers]);

  useEffect(() => {
    loadSupplementary();
  }, [loadSupplementary]);

  async function openDetail(sellerId: string) {
    try {
      const d = await sellersApi.detail(sellerId);
      setDetail(d);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load seller detail.'));
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-100/80 px-4 py-3 text-xs text-slate-700">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />
        <p>
          <strong>Marketplace sellers:</strong> {methodology?.note || 'Olist sellers represent marketplace sellers, not manufacturers or verified suppliers.'}{' '}
          Reliability Score (0–100) weights:{' '}
          <strong>45% on-time delivery</strong>, <strong>30% review score</strong>,{' '}
          <strong>25% non-cancellation</strong>. Sellers with fewer than{' '}
          <strong>{methodology?.min_delivered_orders_for_stability ?? 10}</strong> delivered orders
          are flagged as insufficient history.
        </p>
      </div>

      {metaError && <ErrorBanner message={metaError} onRetry={loadSupplementary} />}

      <div className="grid gap-5 lg:grid-cols-2">
        <ChartCard
          title="Geographic Distribution of Marketplace Sellers"
          subtitle="Top 12 states by fulfilled order volume"
        >
          {geo.length === 0 ? (
            <EmptyState
              title="No geographic data"
              description="Seller distribution by state will appear when backend data loads."
            />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={geo} margin={{ bottom: 18, left: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis
                    dataKey="state"
                    tick={{ fontSize: 11 }}
                    label={{ value: 'Brazilian State', position: 'insideBottom', offset: -10, fontSize: 11, fill: '#64748B' }}
                  />
                  <YAxis
                    tick={{ fontSize: 11 }}
                    label={{ value: 'Count', angle: -90, position: 'insideLeft', fontSize: 11, fill: '#64748B' }}
                  />
                  <Tooltip
                    formatter={(value: unknown, name: string) => [
                      Number(value).toLocaleString(),
                      name,
                    ]}
                  />
                  <Legend verticalAlign="top" height={26} />
                  <Bar dataKey="total_orders" name="Orders Fulfilled" fill="#37441E" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="seller_count" name="Seller Count" fill="#D4AF37" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Reliability Score (Current Page)"
          subtitle="Stable sellers (olive) vs. insufficient-history sellers (gold)"
          action={
            <div className="flex items-center gap-3 text-[11px] text-slate-600">
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm bg-[#37441E]" /> Stable
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm bg-[#D4AF37]" /> Low sample
              </span>
            </div>
          }
        >
          {!tableData || tableData.items.length === 0 ? (
            <EmptyState
              title="No seller scores to plot"
              description="Adjust state or minimum orders filter to view seller reliability."
            />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={tableData.items
                    .filter((s) => s.reliability_score !== null)
                    .slice(0, 12)
                    .map((s) => ({
                      seller: `${s.seller_id.slice(0, 6)}… (${s.seller_state})`,
                      reliability_score: s.reliability_score ?? 0,
                      insufficient_history: s.insufficient_history,
                      total_orders: s.total_orders,
                    }))}
                  margin={{ bottom: 26, left: 8 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis
                    dataKey="seller"
                    tick={{ fontSize: 9 }}
                    interval={0}
                    angle={-25}
                    textAnchor="end"
                    height={46}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{ fontSize: 11 }}
                    label={{ value: 'Score (0–100)', angle: -90, position: 'insideLeft', fontSize: 11, fill: '#64748B' }}
                  />
                  <Tooltip
                    formatter={(value: unknown, _name: string, item: { payload?: { insufficient_history?: boolean; total_orders?: number } }) => [
                      `${Number(value).toFixed(1)} / 100 (${item?.payload?.total_orders ?? 0} orders${
                        item?.payload?.insufficient_history ? ', low sample' : ''
                      })`,
                      'Reliability Score',
                    ]}
                  />
                  <Bar dataKey="reliability_score" name="Reliability Score" radius={[4, 4, 0, 0]}>
                    {tableData.items
                      .filter((s) => s.reliability_score !== null)
                      .slice(0, 12)
                      .map((entry) => (
                        <Cell
                          key={entry.seller_id}
                          fill={entry.insufficient_history ? '#D4AF37' : '#37441E'}
                        />
                      ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <input
            type="text"
            maxLength={2}
            value={stateFilter}
            onChange={(e) => {
              setPage(1);
              setStateFilter(e.target.value.toUpperCase());
            }}
            placeholder="State (e.g. SP)"
            className="w-32 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs uppercase"
          />
          <label className="flex items-center gap-1.5 text-xs text-slate-600">
            Min orders:
            <input
              type="number"
              min={1}
              value={minOrders}
              onChange={(e) => {
                setPage(1);
                setMinOrders(Math.max(1, Number(e.target.value)));
              }}
              className="w-20 rounded-lg border border-slate-300 px-2 py-1 text-xs"
            />
          </label>
          <select
            value={`${sortBy}:${sortDir}`}
            onChange={(e) => {
              const [c, d] = e.target.value.split(':');
              setSortBy(c);
              setSortDir(d as 'asc' | 'desc');
            }}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="reliability_score:desc">Highest reliability</option>
            <option value="reliability_score:asc">Lowest reliability</option>
            <option value="total_orders:desc">Most orders</option>
            <option value="gross_sales:desc">Highest gross sales</option>
            <option value="delayed_orders:desc">Most delayed</option>
          </select>
        </div>

        {error && <ErrorBanner message={error} onRetry={() => void loadSellers()} />}

        {loading ? (
          <LoadingSkeleton rows={6} />
        ) : !tableData || tableData.items.length === 0 ? (
          <EmptyState title="No sellers found" description="Adjust state or minimum orders filter." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Seller ID</th>
                    <th className="px-3 py-2">Location</th>
                    <th className="px-3 py-2 text-right">Orders</th>
                    <th className="px-3 py-2 text-right">Delayed %</th>
                    <th className="px-3 py-2 text-right">Avg Days</th>
                    <th className="px-3 py-2 text-right">Review</th>
                    <th className="px-3 py-2 text-right">Sales</th>
                    <th className="px-3 py-2 text-right">Score</th>
                    <th className="px-3 py-2">Flag</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {tableData.items.map((s) => (
                    <tr
                      key={s.seller_id}
                      onClick={() => void openDetail(s.seller_id)}
                      className="cursor-pointer hover:bg-slate-50"
                    >
                      <td className="px-3 py-2 font-mono text-sky-700">{s.seller_id.slice(0, 12)}…</td>
                      <td className="px-3 py-2 capitalize text-slate-600">
                        {s.seller_city}, {s.seller_state}
                      </td>
                      <td className="px-3 py-2 text-right font-mono">{s.total_orders}</td>
                      <td className="px-3 py-2 text-right font-mono">{s.delayed_pct}%</td>
                      <td className="px-3 py-2 text-right font-mono">{s.avg_delivery_days ?? '—'}</td>
                      <td className="px-3 py-2 text-right font-mono">{s.avg_review_score ?? '—'}</td>
                      <td className="px-3 py-2 text-right font-mono">{formatCurrencyBRL(s.gross_sales)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{s.reliability_score ?? '—'}</td>
                      <td className="px-3 py-2">
                        {s.insufficient_history ? (
                          <StatusBadge label="Low sample" tone="warning" />
                        ) : (
                          <StatusBadge label="Stable" tone="success" />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={tableData.page}
              totalPages={tableData.total_pages}
              total={tableData.total}
              onPageChange={setPage}
            />
          </>
        )}
      </div>

      <Modal open={Boolean(detail)} title={`Marketplace Seller ${detail?.seller_id || ''}`} onClose={() => setDetail(null)}>
        {detail && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Reliability Score</p>
                <p className="mt-1 text-lg font-semibold">{detail.reliability_score ?? '—'}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Delivered %</p>
                <p className="mt-1 text-lg font-semibold">{detail.delivered_pct}%</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Delayed %</p>
                <p className="mt-1 text-lg font-semibold">{detail.delayed_pct}%</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Avg Review</p>
                <p className="mt-1 text-lg font-semibold">{detail.avg_review_score ?? '—'} / 5</p>
              </div>
            </div>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={detail.monthly_trend} margin={{ bottom: 18, left: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis
                    dataKey="month"
                    tick={{ fontSize: 10 }}
                    label={{ value: 'Month', position: 'insideBottom', offset: -10, fontSize: 11, fill: '#64748B' }}
                  />
                  <YAxis
                    tick={{ fontSize: 10 }}
                    label={{ value: 'Orders', angle: -90, position: 'insideLeft', fontSize: 11, fill: '#64748B' }}
                  />
                  <Tooltip />
                  <Legend verticalAlign="top" height={24} />
                  <Line type="monotone" dataKey="total_orders" name="Total Orders" stroke="#37441E" strokeWidth={2} />
                  <Line type="monotone" dataKey="delayed_orders" name="Delayed Orders" stroke="#DC2626" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
