import { useCallback, useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Search } from 'lucide-react';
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
import { shipmentsApi } from '../services/supplyChainApi';
import type {
  DeliveryTimeBucket,
  PaginatedResponse,
  ShipmentDetail,
  ShipmentItem,
  StateDeliveryStat,
} from '../types/api';
import { formatCurrencyBRL, formatDateTime } from '../utils/formatters';

export function ShipmentsPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [stateFilter, setStateFilter] = useState('');
  const [delayedOnly, setDelayedOnly] = useState(false);
  const [sortBy, setSortBy] = useState('purchase_ts');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');

  const [tableData, setTableData] = useState<PaginatedResponse<ShipmentItem> | null>(null);
  const [buckets, setBuckets] = useState<DeliveryTimeBucket[]>([]);
  const [stateStats, setStateStats] = useState<StateDeliveryStat[]>([]);
  const [detail, setDetail] = useState<ShipmentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadShipments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await shipmentsApi.list({
        page,
        page_size: 15,
        search: search.trim() || undefined,
        order_status: statusFilter || undefined,
        state: stateFilter.trim() ? stateFilter.trim().toUpperCase() : undefined,
        delayed_only: delayedOnly ? true : undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      setTableData(res);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load shipments.'));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, stateFilter, delayedOnly, sortBy, sortDir]);

  useEffect(() => {
    void loadShipments();
  }, [loadShipments]);

  useEffect(() => {
    Promise.all([shipmentsApi.deliveryTimeBuckets(), shipmentsApi.stateStats()])
      .then(([b, s]) => {
        setBuckets(b);
        setStateStats(s.slice(0, 12));
      })
      .catch(() => {
        // Non-blocking supplementary charts
      });
  }, []);

  async function openDetail(orderId: string) {
    try {
      const d = await shipmentsApi.detail(orderId);
      setDetail(d);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load shipment details.'));
    }
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-5 lg:grid-cols-2">
        <ChartCard title="Delivery Time Distribution" subtitle="Actual delivery duration buckets">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={buckets}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="order_count" name="Orders" fill="#0284C7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard title="Avg Delivery Days by State" subtitle="Top 12 states by order volume">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stateStats}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="state" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="avg_delivery_days" name="Avg Days" fill="#0F172A" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <div className="relative min-w-[200px] flex-1">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
              placeholder="Search order ID, customer ID, or category..."
              className="w-full rounded-lg border border-slate-300 py-1.5 pl-8 pr-3 text-xs"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="">All Statuses</option>
            <option value="delivered">delivered</option>
            <option value="shipped">shipped</option>
            <option value="canceled">canceled</option>
            <option value="processing">processing</option>
            <option value="invoiced">invoiced</option>
          </select>
          <input
            type="text"
            maxLength={2}
            value={stateFilter}
            onChange={(e) => {
              setPage(1);
              setStateFilter(e.target.value.toUpperCase());
            }}
            placeholder="State (e.g. SP)"
            className="w-28 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs uppercase"
          />
          <select
            value={`${sortBy}:${sortDir}`}
            onChange={(e) => {
              const [col, dir] = e.target.value.split(':');
              setSortBy(col);
              setSortDir(dir as 'asc' | 'desc');
            }}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="purchase_ts:desc">Newest first</option>
            <option value="delay_days:desc">Most delayed</option>
            <option value="delivery_days:desc">Longest delivery</option>
            <option value="total_order_value:desc">Highest value</option>
          </select>
          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={delayedOnly}
              onChange={(e) => {
                setPage(1);
                setDelayedOnly(e.target.checked);
              }}
              className="rounded border-slate-300 text-sky-600"
            />
            Delayed only
          </label>
        </div>

        {error && <ErrorBanner message={error} onRetry={() => void loadShipments()} />}

        {loading ? (
          <LoadingSkeleton rows={6} />
        ) : !tableData || tableData.items.length === 0 ? (
          <EmptyState title="No matching shipments" description="Try adjusting search or filters." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Order ID</th>
                    <th className="px-3 py-2">Route</th>
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2 text-right">Days</th>
                    <th className="px-3 py-2 text-right">Delay</th>
                    <th className="px-3 py-2 text-right">Value</th>
                    <th className="px-3 py-2">SLA</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {tableData.items.map((s) => {
                    const isCanceled = s.order_status === 'canceled' || s.order_status === 'unavailable';
                    const categoryDisplay =
                      !s.primary_category_en || s.primary_category_en.toLowerCase() === 'unknown'
                        ? 'N/A'
                        : s.primary_category_en;
                    const valueDisplay =
                      isCanceled && Number(s.total_order_value) === 0
                        ? 'N/A'
                        : formatCurrencyBRL(s.total_order_value);
                    return (
                      <tr
                        key={s.order_id}
                        onClick={() => void openDetail(s.order_id)}
                        className="cursor-pointer hover:bg-slate-50"
                      >
                        <td className="px-3 py-2 font-mono text-sky-700">{s.order_id.slice(0, 12)}…</td>
                        <td className="px-3 py-2 text-slate-700">
                          {s.primary_seller_state || 'N/A'} → {s.customer_state || 'N/A'}
                        </td>
                        <td className={`px-3 py-2 ${categoryDisplay === 'N/A' ? 'italic text-slate-400' : 'text-slate-600'}`}>
                          {categoryDisplay}
                        </td>
                        <td className="px-3 py-2">
                          <StatusBadge
                            label={s.order_status}
                            tone={
                              s.order_status === 'delivered'
                                ? 'success'
                                : isCanceled
                                  ? 'danger'
                                  : 'info'
                            }
                          />
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-600">
                          {s.delivery_days !== null && s.delivery_days !== undefined ? s.delivery_days : 'N/A'}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-600">
                          {s.delay_days !== null && s.delay_days !== undefined
                            ? `${s.delay_days > 0 ? '+' : ''}${s.delay_days}d`
                            : 'N/A'}
                        </td>
                        <td className={`px-3 py-2 text-right font-mono ${valueDisplay === 'N/A' ? 'italic text-slate-400' : ''}`}>
                          {valueDisplay}
                        </td>
                        <td className="px-3 py-2">
                          {isCanceled ? (
                            <StatusBadge label="Not delivered" tone="neutral" />
                          ) : s.is_delayed === true ? (
                            <StatusBadge label="Delayed" tone="danger" />
                          ) : s.is_delayed === false ? (
                            <StatusBadge label="On time" tone="success" />
                          ) : (
                            <StatusBadge label="In transit" tone="neutral" />
                          )}
                        </td>
                      </tr>
                    );
                  })}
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

      <Modal open={Boolean(detail)} title={`Shipment ${detail?.order_id || ''}`} onClose={() => setDetail(null)}>
        {detail && (
          <div className="space-y-4 text-xs">
            {(detail.order_status === 'canceled' || detail.order_status === 'unavailable') && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-rose-900">
                This order has status <strong>{detail.order_status}</strong>. Missing delivery
                timestamps, durations, and values are displayed as <strong>N/A</strong> rather than
                estimated.
              </div>
            )}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Purchased</p>
                <p className="mt-0.5 font-medium">
                  {detail.purchase_ts ? formatDateTime(detail.purchase_ts) : 'N/A'}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Delivered</p>
                <p className="mt-0.5 font-medium">
                  {detail.delivered_customer_ts ? formatDateTime(detail.delivered_customer_ts) : 'N/A'}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Estimated</p>
                <p className="mt-0.5 font-medium">
                  {detail.estimated_delivery_ts ? formatDateTime(detail.estimated_delivery_ts) : 'N/A'}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-slate-500">Review Score</p>
                <p className="mt-0.5 font-medium">
                  {detail.avg_review_score !== null && detail.avg_review_score !== undefined
                    ? `${detail.avg_review_score} / 5`
                    : 'N/A'}
                </p>
              </div>
            </div>
            <div>
              <h4 className="mb-2 font-semibold text-[#37441E]">Order Items ({detail.items.length})</h4>
              {detail.items.length === 0 ? (
                <EmptyState
                  title="No order items recorded"
                  description="No line-item records exist for this order in the historical Olist dataset."
                />
              ) : (
                <div className="overflow-x-auto rounded-lg border border-slate-200">
                  <table className="w-full text-left">
                    <thead className="bg-slate-50 text-[10px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-1.5">#</th>
                        <th className="px-3 py-1.5">Product</th>
                        <th className="px-3 py-1.5">Seller</th>
                        <th className="px-3 py-1.5 text-right">Price</th>
                        <th className="px-3 py-1.5 text-right">Freight</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {detail.items.map((it) => (
                        <tr key={it.order_item_id}>
                          <td className="px-3 py-1.5">{it.order_item_id}</td>
                          <td className="px-3 py-1.5 font-mono">{it.product_id.slice(0, 12)}…</td>
                          <td className="px-3 py-1.5 font-mono">{it.seller_id.slice(0, 12)}…</td>
                          <td className="px-3 py-1.5 text-right font-mono">{formatCurrencyBRL(it.price)}</td>
                          <td className="px-3 py-1.5 text-right font-mono">{formatCurrencyBRL(it.freight_value)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
