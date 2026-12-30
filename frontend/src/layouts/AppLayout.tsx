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

const PAGE_TITLES: Record<string, string> = {
  '/': 'Executive Overview',
  '/forecasts': 'Demand Forecasting',
  '/delivery-risk': 'Delivery Risk Intelligence',
  '/shipments': 'Shipment Management',
  '/sellers': 'Seller Intelligence',
  '/inventory': 'Inventory Optimizer',
  '/copilot': 'AI Copilot',
  '/reports': 'Reports & Exports',
  '/pipeline': 'Data Pipeline & Model Monitoring',
  '/settings': 'Settings & Access Control',
  '/settings/users': 'User Management',
};

const ROLE_BADGE_STYLE: Record<UserRole, string> = {
  admin: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  analyst: 'bg-sky-50 text-sky-700 ring-sky-200',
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

  const currentTitle = PAGE_TITLES[location.pathname] || 'Workspace';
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
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#D4AF37] text-slate-950">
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
            className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex flex-1 flex-col overflow-hidden bg-[#37441E]">
          <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Primary navigation">
            {visibleItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/'}
                  onClick={() => setSidebarOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-white/15 text-white ring-1 ring-inset ring-white/30'
                        : 'text-[#f2f6e9] hover:bg-[#2B3517] hover:text-white'
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          {/* <div className="border-t border-[#2B3517] px-5 py-4 text-xs text-[#e4ecd3]">
            <div className="flex items-center gap-2 text-white">
              <Activity className="h-3.5 w-3.5 text-lime-200" />
              <span className="font-medium">Phase 5 — Live Platform</span>
            </div>
            <p className="mt-1 leading-relaxed text-[#e4ecd3]">
              Connected to PostgreSQL ETL warehouse &amp; XGBoost v1 inference APIs.
            </p>
          </div> */}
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
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-400">
                <span>SupplyChainIQ</span>
                <span>/</span>
                <span className="text-slate-600">{currentTitle}</span>
              </div>
              <h1 className="text-sm font-semibold text-[#37441E] sm:text-base">{currentTitle}</h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`hidden items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold sm:inline-flex ${
                apiState === 'healthy'
                  ? 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200'
                  : apiState === 'degraded'
                    ? 'bg-amber-50 text-amber-800 ring-1 ring-inset ring-amber-200'
                    : 'bg-rose-50 text-rose-700 ring-1 ring-inset ring-rose-200'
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
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ring-1 ring-inset ${ROLE_BADGE_STYLE[user.role]}`}
                >
                  {user.role}
                </span>
                <button
                  type="button"
                  onClick={() => void handleLogout()}
                  title="Log out"
                  aria-label="Log out"
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 sm:p-6">
          <div className="mx-auto max-w-[1400px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
