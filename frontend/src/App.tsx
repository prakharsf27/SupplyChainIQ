import { Suspense, lazy, type ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ErrorBoundary } from './components/ErrorBoundary';
import { ProtectedRoute } from './components/ProtectedRoute';
import { LoadingSkeleton } from './components/ui';
import { AuthProvider } from './context/AuthContext';
import { AppLayout } from './layouts/AppLayout';

const LoginPage = lazy(() => import('./pages/LoginPage').then((m) => ({ default: m.LoginPage })));
const RegisterPage = lazy(() =>
  import('./pages/RegisterPage').then((m) => ({ default: m.RegisterPage })),
);
const OverviewPage = lazy(() =>
  import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage })),
);
const ForecastsPage = lazy(() =>
  import('./pages/ForecastsPage').then((m) => ({ default: m.ForecastsPage })),
);
const DeliveryRiskPage = lazy(() =>
  import('./pages/DeliveryRiskPage').then((m) => ({ default: m.DeliveryRiskPage })),
);
const ShipmentsPage = lazy(() =>
  import('./pages/ShipmentsPage').then((m) => ({ default: m.ShipmentsPage })),
);
const SellersPage = lazy(() =>
  import('./pages/SellersPage').then((m) => ({ default: m.SellersPage })),
);
const InventoryPage = lazy(() =>
  import('./pages/InventoryPage').then((m) => ({ default: m.InventoryPage })),
);
const CopilotPage = lazy(() =>
  import('./pages/CopilotPage').then((m) => ({ default: m.CopilotPage })),
);
const ReportsPage = lazy(() =>
  import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })),
);
const PipelinePage = lazy(() =>
  import('./pages/PipelinePage').then((m) => ({ default: m.PipelinePage })),
);
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })),
);
const AdminUsersPage = lazy(() =>
  import('./pages/AdminUsersPage').then((m) => ({ default: m.AdminUsersPage })),
);

function RouteFallback() {
  return (
    <div className="p-6">
      <LoadingSkeleton rows={5} />
    </div>
  );
}

function ProtectedPage({
  children,
  roles,
}: {
  children: ReactNode;
  roles?: Array<'admin' | 'analyst' | 'viewer'>;
}) {
  return (
    <ProtectedRoute allowedRoles={roles}>
      <AppLayout>
        <ErrorBoundary>
          <Suspense fallback={<RouteFallback />}>{children}</Suspense>
        </ErrorBoundary>
      </AppLayout>
    </ProtectedRoute>
  );
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={<RouteFallback />}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route
              path="/"
              element={
                <ProtectedPage>
                  <OverviewPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/forecasts"
              element={
                <ProtectedPage>
                  <ForecastsPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/delivery-risk"
              element={
                <ProtectedPage>
                  <DeliveryRiskPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/shipments"
              element={
                <ProtectedPage>
                  <ShipmentsPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/sellers"
              element={
                <ProtectedPage>
                  <SellersPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/inventory"
              element={
                <ProtectedPage>
                  <InventoryPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/copilot"
              element={
                <ProtectedPage>
                  <CopilotPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/reports"
              element={
                <ProtectedPage>
                  <ReportsPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/pipeline"
              element={
                <ProtectedPage roles={['admin']}>
                  <PipelinePage />
                </ProtectedPage>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedPage>
                  <SettingsPage />
                </ProtectedPage>
              }
            />
            <Route
              path="/settings/users"
              element={
                <ProtectedPage roles={['admin']}>
                  <AdminUsersPage />
                </ProtectedPage>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
