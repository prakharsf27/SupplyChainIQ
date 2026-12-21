import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './components/ProtectedRoute';
import { AuthProvider } from './context/AuthContext';
import { AppLayout } from './layouts/AppLayout';
import { CopilotPage } from './pages/CopilotPage';
import { DeliveryRiskPage } from './pages/DeliveryRiskPage';
import { ForecastsPage } from './pages/ForecastsPage';
import { InventoryPage } from './pages/InventoryPage';
import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { PipelinePage } from './pages/PipelinePage';
import { RegisterPage } from './pages/RegisterPage';
import { ReportsPage } from './pages/ReportsPage';
import { SellersPage } from './pages/SellersPage';
import { SettingsPage } from './pages/SettingsPage';
import { ShipmentsPage } from './pages/ShipmentsPage';

function ProtectedPage({
  children,
  roles,
}: {
  children: React.ReactNode;
  roles?: Array<'admin' | 'analyst' | 'viewer'>;
}) {
  return (
    <ProtectedRoute allowedRoles={roles}>
      <AppLayout>{children}</AppLayout>
    </ProtectedRoute>
  );
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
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
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
