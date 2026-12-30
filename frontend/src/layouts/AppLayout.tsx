import { useEffect, useState, type ReactNode } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Bot,
  Boxes,
  FileBarChart2,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldAlert,
  Store,
  TrendingUp,
  Truck,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { fetchBackendHealth } from '../services/healthApi';
import type { UserRole } from '../types/api';

interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
  roles?: UserRole[];
}

const navItems: NavItem[] = [
  { label: 'Overview', to: '/', icon: LayoutDashboard },
  { label: 'Demand Forecasting', to: '/forecasts', icon: TrendingUp },
  { label: 'Delivery Risk', to: '/delivery-risk', icon: ShieldAlert },
  { label: 'Shipments', to: '/shipments', icon: Truck },
  { label: 'Seller Intelligence', to: '/sellers', icon: Store },
  { label: 'Inventory Optimizer', to: '/inventory', icon: Boxes },
  { label: 'AI Copilot', to: '/copilot', icon: Bot },
  { label: 'Reports', to: '/reports', icon: FileBarChart2 },
  { label: 'Data Pipeline', to: '/pipeline', icon: GitBranch, roles: ['admin'] },
  { label: 'Settings', to: '/settings', icon: Settings },
];

const PAGE_META: Record<string, { title: string; subtitle: string }> = {
  '/': {
    title: 'Executive Overview',
    subtitle: 'Operational KPIs, demand trends, and SLA health across Olist (2016–2018)',
  },
  '/forecasts': {
    title: 'Demand Forecasting',
    subtitle: 'Weekly category projections, uncertainty intervals, and leak-free backtesting',
  },
  '/delivery-risk': {
    title: 'Delivery Risk Intelligence',
    subtitle: 'Pre-delivery delay probability scoring and SHAP factor explanations',
  },
  '/shipments': {
    title: 'Shipment Management',
    subtitle: 'Order fulfillment status, delivery timelines, and state-level performance',
  },
  '/sellers': {
    title: 'Seller Intelligence',
    subtitle: 'Marketplace seller reliability scores, review signals, and geographic footprint',
  },
  '/inventory': {
    title: 'Inventory Optimizer',
    subtitle: 'Simulated replenishment planning driven by demand forecasts and lead times',
  },
  '/copilot': {
    title: 'AI Copilot',
    subtitle: 'Read-only, database-grounded supply chain assistant powered by Google Gemini',
  },
  '/reports': {
    title: 'Reports & Exports',
    subtitle: 'Historical CSV and PDF operational reports with RBAC-protected generation',
  },
  '/pipeline': {
    title: 'Data Pipeline & Model Monitoring',
    subtitle: 'Admin view of ETL executions, data quality checks, and ML registry metadata',
  },
  '/settings': {
    title: 'Settings & Access Control',
    subtitle: 'Account profile, runtime health, AI provider status, and admin shortcuts',
  },
  '/settings/users': {
    title: 'User Management',
    subtitle: 'Admin-only RBAC role administration with confirmation and audit logging',
  },
};

const ROLE_BADGE_STYLE: Record<UserRole, string> = {
  admin: 'bg-indigo-50 text-indigo-800 ring-indigo-200',
  analyst: 'bg-sky-50 text-sky-800 ring-sky-200',
  viewer: 'bg-slate-100 text-slate-700 ring-slate-200',
};

export function AppLayout({ children }: { children: ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [apiState, setApiState] = useState<'healthy' | 'degraded' | 'offline'>('healthy');
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    fetchBackendHealth()
      .then((res) => {
        if (active) setApiState(res.data.status);
      })
      .catch(() => {
        if (active) setApiState('offline');
      });
    return () => {
      active = false;
    };
  }, [location.pathname]);

  const currentMeta = PAGE_META[location.pathname] || {
    title: 'Workspace',
    subtitle: 'SupplyChainIQ Intelligence Platform',
  };
  const visibleItems = navItems.filter(
    (item) => !item.roles || (user && item.roles.includes(user.role)),
  );

  async function handleLogout() {
    await logout();
    navigate('/login');
  }

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 backdrop-blur-[1px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-slate-900 text-slate-100 shadow-lg transition-transform duration-200 lg:static lg:translate-x-0 lg:shadow-none ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-slate-800 px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#D4AF37] text-slate-950 shadow-sm">
              <BarChart3 className="h-4 w-4" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-[#D4AF37]">SupplyChainIQ</p>
              <p className="text-[11px] text-[#E6CA6A]/80">Control Tower</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex flex-1 flex-col overflow-hidden bg-[#37441E]">
          <nav
            className="flex-1 space-y-1 overflow-y-auto px-3 py-4"
            aria-label="Primary navigation"
          >
            {visibleItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/'}
                  onClick={() => setSidebarOpen(false)}
                  className={({ isActive }) =>
                    `relative flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors ${
                      isActive
                        ? 'bg-white/15 text-white ring-1 ring-inset ring-white/25'
                        : 'text-[#e9f0da] hover:bg-[#2B3517] hover:text-white'
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      {isActive && (
                        <span
                          aria-hidden="true"
                          className="absolute left-0 top-2 bottom-2 w-1 rounded-r bg-[#D4AF37]"
                        />
                      )}
                      <Icon
                        className={`h-4 w-4 shrink-0 ${isActive ? 'text-[#E8CF78]' : 'text-[#cad7b0]'}`}
                      />
                      <span>{item.label}</span>
                    </>
                  )}
                </NavLink>
              );
            })}
          </nav>

          <div className="border-t border-[#2B3517] px-4 py-3 text-[11px] text-[#d6e2bd]">
            <p className="font-semibold text-[#E8CF78]">Olist Historical Analytics</p>
            <p className="mt-0.5 leading-snug text-[#cad7b0]">
              Dataset span: 2016–2018 · XGBoost v1
            </p>
          </div>
        </div>
      </aside>

      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex min-h-16 shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2.5 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-400">
                <span>SupplyChainIQ</span>
                <span>/</span>
                <span className="truncate text-slate-600">{currentMeta.title}</span>
              </div>
              <h1 className="truncate text-sm font-semibold tracking-tight text-[#37441E] sm:text-base">
                {currentMeta.title}
              </h1>
              <p className="hidden truncate text-[11px] text-slate-500 md:block">
                {currentMeta.subtitle}
              </p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-3">
            <span
              className={`hidden items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold sm:inline-flex ${
                apiState === 'healthy'
                  ? 'bg-emerald-50 text-emerald-800 ring-1 ring-inset ring-emerald-200'
                  : apiState === 'degraded'
                    ? 'bg-amber-50 text-amber-900 ring-1 ring-inset ring-amber-200'
                    : 'bg-rose-50 text-rose-800 ring-1 ring-inset ring-rose-200'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  apiState === 'healthy'
                    ? 'bg-emerald-500'
                    : apiState === 'degraded'
                      ? 'bg-amber-500'
                      : 'bg-rose-500'
                }`}
              />
              API {apiState}
            </span>

            {user && (
              <div className="flex items-center gap-2.5 border-l border-slate-200 pl-3">
                <div className="hidden text-right sm:block">
                  <p className="text-xs font-semibold text-slate-900">{user.full_name}</p>
                  <p className="text-[11px] text-slate-500">{user.email}</p>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ring-1 ring-inset ${ROLE_BADGE_STYLE[user.role]}`}
                >
                  {user.role}
                </span>
                <button
                  type="button"
                  onClick={() => void handleLogout()}
                  title="Log out"
                  aria-label="Log out"
                  className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 overflow-y-auto bg-slate-50 p-4 sm:p-6">
          <div className="mx-auto max-w-[1440px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
