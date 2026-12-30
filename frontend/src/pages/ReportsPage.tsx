import { useCallback, useEffect, useState } from 'react';
import { Calendar, Download, FileSpreadsheet, FileText, Loader2 } from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
  StatusBadge,
} from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { extractApiError } from '../services/apiClient';
import { dashboardApi, reportsApi } from '../services/supplyChainApi';
import type { ReportHistoryItem, ReportType } from '../types/api';
import { formatDateTime, triggerBlobDownload } from '../utils/formatters';

const REPORT_TYPES: Array<{ value: ReportType; title: string; description: string }> = [
  { value: 'executive', title: 'Executive Analytics', description: 'KPIs & top category revenue summary.' },
  { value: 'delivery_performance', title: 'Delivery Performance', description: 'Shipment SLA durations and delay flags.' },
  { value: 'demand_forecasts', title: 'Demand Forecasts', description: 'XGBoost weekly category projections & bounds.' },
  { value: 'seller_performance', title: 'Seller Performance', description: 'Marketplace seller scorecards & reliability.' },
  { value: 'inventory_scenarios', title: 'Inventory Simulation', description: 'Saved SIMULATED restock scenarios.' },
];

export function ReportsPage() {
  const { hasRole } = useAuth();
  const canGenerate = hasRole('admin', 'analyst');

  const [reportType, setReportType] = useState<ReportType>('executive');
  const [format, setFormat] = useState<'csv' | 'pdf'>('csv');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [datasetRange, setDatasetRange] = useState<{ min: string; max: string } | null>(null);
  const [category, setCategory] = useState('');
  const [limit, setLimit] = useState(200);

  const [history, setHistory] = useState<ReportHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const [h, summary] = await Promise.all([reportsApi.history(), dashboardApi.summary()]);
      setHistory(h);
      const minIso = summary.date_range.min_purchase_ts?.slice(0, 10) || '';
      const maxIso = summary.date_range.max_purchase_ts?.slice(0, 10) || '';
      if (minIso && maxIso) {
        setDatasetRange({ min: minIso, max: maxIso });
        setStartDate((prev) => prev || minIso);
        setEndDate((prev) => prev || maxIso);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load report history.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  async function handleDownload() {
    setDownloading(true);
    setError(null);
    setNotice(null);
    try {
      const { blob, filename, mimeType } = await reportsApi.generate({
        report_type: reportType,
        format,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        category: category.trim() || undefined,
        limit,
      });
      triggerBlobDownload(blob, filename, mimeType);
      setNotice(`Downloaded ${filename}`);
      await loadHistory();
    } catch (err) {
      setError(extractApiError(err, 'Report generation failed.'));
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div className="space-y-6">
      {datasetRange && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <Calendar className="h-4 w-4 shrink-0 text-amber-700" />
            <span>
              <strong>Historical Olist dataset range:</strong>{' '}
              <code className="rounded bg-amber-100 px-1">{datasetRange.min}</code> to{' '}
              <code className="rounded bg-amber-100 px-1">{datasetRange.max}</code>. Date filters
              default to available historical data rather than today&apos;s date.
            </span>
          </div>
          <button
            type="button"
            onClick={() => {
              setStartDate(datasetRange.min);
              setEndDate(datasetRange.max);
            }}
            className="rounded-md border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-medium text-amber-900 hover:bg-amber-100"
          >
            Reset to full range
          </button>
        </div>
      )}

      {error && <ErrorBanner message={error} />}
      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {notice}
        </div>
      )}

      <ChartCard
        title="Generate Export"
        subtitle="Exports preserve backend-provided filenames and MIME types (PDF caps visual table display at 60 rows)"
        action={!canGenerate ? <StatusBadge label="Viewer: Read-only" tone="warning" /> : undefined}
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {REPORT_TYPES.map((rt) => (
            <button
              key={rt.value}
              type="button"
              onClick={() => setReportType(rt.value)}
              className={`rounded-xl border p-3.5 text-left transition ${
                reportType === rt.value
                  ? 'border-[#37441E] bg-[#37441E]/5 ring-1 ring-[#37441E]/25'
                  : 'border-slate-200 bg-white hover:bg-slate-50'
              }`}
            >
              <p className="text-xs font-semibold text-slate-900">{rt.title}</p>
              <p className="mt-1 text-[11px] text-slate-500">{rt.description}</p>
            </button>
          ))}
        </div>

        <div className="mt-5 flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[11px] font-medium uppercase text-slate-500">Format</label>
            <div className="mt-1 flex gap-1.5">
              <button
                type="button"
                onClick={() => setFormat('csv')}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
                  format === 'csv'
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-300 bg-white text-slate-700'
                }`}
              >
                <FileSpreadsheet className="h-3.5 w-3.5" /> CSV
              </button>
              <button
                type="button"
                onClick={() => setFormat('pdf')}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
                  format === 'pdf'
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-300 bg-white text-slate-700'
                }`}
              >
                <FileText className="h-3.5 w-3.5" /> PDF
              </button>
            </div>
          </div>

          <label className="text-xs">
            <span className="block text-[11px] font-medium uppercase text-slate-500">Start Date</span>
            <input
              type="date"
              min={datasetRange?.min}
              max={datasetRange?.max}
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <label className="text-xs">
            <span className="block text-[11px] font-medium uppercase text-slate-500">End Date</span>
            <input
              type="date"
              min={datasetRange?.min}
              max={datasetRange?.max}
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <label className="text-xs">
            <span className="block text-[11px] font-medium uppercase text-slate-500">Category</span>
            <input
              type="text"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="Optional"
              className="mt-1 w-36 rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <label className="text-xs">
            <span className="block text-[11px] font-medium uppercase text-slate-500">Row Limit</span>
            <input
              type="number"
              min={1}
              max={5000}
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              className="mt-1 w-24 rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </label>
          <button
            type="button"
            disabled={!canGenerate || downloading}
            onClick={() => void handleDownload()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#37441E] px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-[#2B3517] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {downloading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            Generate &amp; Download
          </button>
        </div>
      </ChartCard>

      <ChartCard title="Report Generation History" subtitle="Audit trail from report_generations">
        {loading ? (
          <LoadingSkeleton rows={3} />
        ) : history.length === 0 ? (
          <EmptyState title="No reports generated yet" description="Download a CSV or PDF above to see history." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Filename</th>
                  <th className="px-3 py-2">Type</th>
                  <th className="px-3 py-2">Format</th>
                  <th className="px-3 py-2 text-right">Rows</th>
                  <th className="px-3 py-2">Generated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((r) => (
                  <tr key={r.id}>
                    <td className="px-3 py-2 font-mono text-slate-800">{r.filename}</td>
                    <td className="px-3 py-2 text-slate-600">{r.report_type}</td>
                    <td className="px-3 py-2 uppercase">
                      <StatusBadge label={r.format} tone={r.format === 'pdf' ? 'danger' : 'success'} />
                    </td>
                    <td className="px-3 py-2 text-right font-mono">{r.row_count}</td>
                    <td className="px-3 py-2 text-slate-500">{formatDateTime(r.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </ChartCard>
    </div>
  );
}
