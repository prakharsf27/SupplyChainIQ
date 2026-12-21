import { Link } from 'react-router-dom';
import { ArrowLeft, CalendarClock } from 'lucide-react';

interface ModulePlannedPageProps {
  title: string;
  phase: string;
  description: string;
}

export function ModulePlannedPage({ title, phase, description }: ModulePlannedPageProps) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center shadow-sm">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-500">
        <CalendarClock className="h-6 w-6" />
      </div>
      <span className="mt-4 inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
        Scheduled for {phase}
      </span>
      <h2 className="mt-3 text-xl font-semibold text-slate-900">{title}</h2>
      <p className="mx-auto mt-2 max-w-lg text-sm text-slate-600">{description}</p>
      <p className="mx-auto mt-2 max-w-lg text-xs text-slate-500">
        No mock charts or placeholder analytics are displayed here. This module will connect to
        live API endpoints once its prerequisite phase is complete.
      </p>
      <Link
        to="/"
        className="mt-6 inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to System Status
      </Link>
    </div>
  );
}
