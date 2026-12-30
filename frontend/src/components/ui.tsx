import type { ReactNode } from 'react';
import { AlertCircle, ChevronLeft, ChevronRight, Inbox, X } from 'lucide-react';

export function KpiCard({
  label,
  value,
  subtext,
  icon,
  tone = 'default',
  headerTone = 'default',
}: {
  label: string;
  value: string;
  subtext?: string;
  icon?: ReactNode;
  tone?: 'default' | 'success' | 'warning' | 'danger' | 'info';
  headerTone?: 'default' | 'olive' | 'gold';
}) {
  const toneRing: Record<string, string> = {
    default: 'text-slate-600 bg-slate-100',
    success: 'text-emerald-700 bg-emerald-50',
    warning: 'text-amber-800 bg-amber-50',
    danger: 'text-rose-700 bg-rose-50',
    info: 'text-sky-700 bg-sky-50',
  };
  const headerStyles: Record<string, string> = {
    default: 'bg-transparent text-[#37441E] px-4 pt-4 pb-0',
    olive: 'bg-[#37441E] text-white px-4 py-2.5 border-b border-[#2B3517]',
    gold: 'bg-[#D4AF37] text-slate-950 px-4 py-2.5 border-b border-[#c29e2a]',
  };
  const iconHeaderStyles: Record<string, string> = {
    default: toneRing[tone],
    olive: 'bg-white/15 text-[#E8CF78]',
    gold: 'bg-slate-950/10 text-slate-900',
  };
  const isSolidHeader = headerTone !== 'default';
  return (
    <div className="group flex h-full flex-col overflow-hidden rounded-xl border border-slate-200/90 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.05)] transition-shadow hover:shadow-md">
      <div className={`flex items-center justify-between gap-2 ${headerStyles[headerTone]}`}>
        <p className="text-[11px] font-semibold uppercase tracking-wider">{label}</p>
        {icon && (
          <div className={`shrink-0 rounded-md p-1.5 ${iconHeaderStyles[headerTone]}`}>
            {icon}
          </div>
        )}
      </div>
      <div className={`flex flex-1 flex-col justify-center ${isSolidHeader ? 'p-4' : 'px-4 pb-4 pt-2.5'}`}>
        <p className="tabular-nums text-2xl font-semibold tracking-tight text-slate-900">{value}</p>
        {subtext && <p className="mt-1 text-xs leading-snug text-slate-500">{subtext}</p>}
      </div>
    </div>
  );
}

export function ChartCard({
  title,
  subtitle,
  action,
  headerTone = 'default',
  children,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  headerTone?: 'default' | 'olive' | 'gold';
  children: ReactNode;
}) {
  const isSolid = headerTone !== 'default';
  const headerClass =
    headerTone === 'olive'
      ? 'bg-[#37441E] text-white px-5 py-3.5 border-b border-[#2B3517]'
      : headerTone === 'gold'
        ? 'bg-[#D4AF37] text-slate-950 px-5 py-3.5 border-b border-[#c29e2a]'
        : 'px-5 pt-4 pb-3 border-b border-slate-100';
  const titleClass = isSolid ? 'text-sm font-semibold tracking-tight' : 'text-sm font-semibold tracking-tight text-[#37441E]';
  const subtitleClass =
    headerTone === 'olive'
      ? 'mt-0.5 text-xs text-[#e4ecd3]'
      : headerTone === 'gold'
        ? 'mt-0.5 text-xs text-slate-900/80'
        : 'mt-0.5 text-xs text-slate-500';
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200/90 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.05)]">
      <div className={`flex flex-wrap items-start justify-between gap-3 ${headerClass}`}>
        <div className="min-w-0">
          <h3 className={titleClass}>{title}</h3>
          {subtitle && <p className={subtitleClass}>{subtitle}</p>}
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

export function StatusBadge({
  label,
  tone = 'neutral',
}: {
  label: string;
  tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info' | 'purple';
}) {
  const styles: Record<string, string> = {
    neutral: 'bg-slate-100 text-slate-700 ring-slate-200',
    success: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    warning: 'bg-amber-50 text-amber-900 ring-amber-200',
    danger: 'bg-rose-50 text-rose-800 ring-rose-200',
    info: 'bg-sky-50 text-sky-800 ring-sky-200',
    purple: 'bg-indigo-50 text-indigo-800 ring-indigo-200',
  };
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11px] font-semibold tracking-tight ring-1 ring-inset ${styles[tone]}`}
    >
      {label}
    </span>
  );
}

export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-3 py-1">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-9 animate-pulse rounded-lg bg-slate-200/70"
          style={{ width: `${Math.max(70, 100 - (i % 3) * 8)}%` }}
        />
      ))}
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50/90 p-4 text-sm text-rose-900 shadow-sm sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
        <span className="leading-snug">{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="w-fit shrink-0 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 transition-colors hover:bg-rose-100"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/80 px-6 py-10 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-slate-200">
        <Inbox className="h-5 w-5 text-slate-400" />
      </div>
      <p className="mt-3 text-sm font-semibold text-slate-800">{title}</p>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">{description}</p>
    </div>
  );
}

export function Pagination({
  page,
  totalPages,
  total,
  onPageChange,
}: {
  page: number;
  totalPages: number;
  total: number;
  onPageChange: (next: number) => void;
}) {
  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs text-slate-600">
      <span className="tabular-nums">
        Page <strong className="text-slate-900">{page}</strong> of{' '}
        <strong className="text-slate-900">{Math.max(totalPages, 1)}</strong> (
        {total.toLocaleString()} records)
      </span>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ChevronLeft className="h-3.5 w-3.5" /> Prev
        </button>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Next <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-[1px]"
    >
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-2xl">
        <div className="sticky top-0 flex items-center justify-between border-b border-slate-200 bg-white px-5 py-3.5">
          <h3 className="text-sm font-semibold tracking-tight text-[#37441E]">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}
