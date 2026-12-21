import { useState, type ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  Boxes,
  FileBarChart2,
  GitBranch,
  LayoutDashboard,
  Menu,
  Settings,
  ShieldAlert,
  Store,
  TrendingUp,
  X,
} from 'lucide-react';

interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
  badge?: string;
}

const navItems: NavItem[] = [
  { label: 'Overview', to: '/', icon: LayoutDashboard, badge: 'Live' },
  { label: 'Demand Forecasting', to: '/forecasts', icon: TrendingUp, badge: 'P3' },
  { label: 'Delivery Risk', to: '/delivery-risk', icon: ShieldAlert, badge: 'P3' },
  { label: 'Seller Intelligence', to: '/sellers', icon: Store, badge: 'P4' },
  { label: 'Inventory Optimizer', to: '/inventory', icon: Boxes, badge: 'P4' },
  { label: 'AI Copilot', to: '/copilot', icon: Bot, badge: 'P6' },
  { label: 'Reports', to: '/reports', icon: FileBarChart2, badge: 'P4' },
  { label: 'Data Pipeline', to: '/pipeline', icon: GitBranch, badge: 'P2' },
  { label: 'Settings', to: '/settings', icon: Settings, badge: 'P4' },
];

interface AppLayoutProps {
  children: ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-slate-900 text-slate-100 transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-800 px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500 text-white">
              <BarChart3 className="h-4.5 w-4.5" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-white">SupplyChainIQ</p>
              <p className="text-[11px] text-slate-400">Intelligence Platform</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Primary navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-sky-500/15 text-sky-300 ring-1 ring-inset ring-sky-500/30'
                      : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                  }`
                }
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </span>
                {item.badge && (
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                      item.badge === 'Live'
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 px-5 py-4 text-xs text-slate-400">
          <div className="flex items-center gap-2 text-slate-300">
            <Activity className="h-3.5 w-3.5 text-sky-400" />
            <span className="font-medium">Phase 1 — Foundation</span>
          </div>
          <p className="mt-1 leading-relaxed text-slate-400">
            No simulated business metrics are shown prior to Phase 2 ETL ingestion.
          </p>
        </div>
      </aside>

      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-sm font-semibold text-slate-900 sm:text-base">
                SupplyChainIQ Workspace
              </h1>
              <p className="hidden text-xs text-slate-500 sm:block">
                Predictive Supply Chain &amp; Logistics Intelligence Platform
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-600">
              v0.1.0 Foundation
            </span>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
