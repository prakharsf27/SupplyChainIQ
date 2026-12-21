import { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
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

  useEffect(() => {
    void loadSellers();
  }, [loadSellers]);

  useEffect(() => {
    Promise.all([sellersApi.geo(), sellersApi.methodology()])
      .then(([g, m]) => {
        setGeo(g.slice(0, 12));
        setMethodology(m);
      })
      .catch(() => {});
  }, []);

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

      <ChartCard
        title="Geographic Distribution of Marketplace Sellers"
        subtitle="Top 12 states by fulfilled order volume"
      >
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={geo}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="state" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="total_orders" name="Orders Fulfilled" fill="#0284C7" radius={[4, 4, 0, 0]} />
              <Bar dataKey="seller_count" name="Seller Count" fill="#0F172A" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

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
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={detail.monthly_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="month" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="total_orders" name="Orders" stroke="#0F172A" strokeWidth={2} />
                  <Line type="monotone" dataKey="delayed_orders" name="Delayed" stroke="#EF4444" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
