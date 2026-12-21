import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AppLayout } from './layouts/AppLayout';
import { ModulePlannedPage } from './pages/ModulePlannedPage';
import { SystemStatusPage } from './pages/SystemStatusPage';

export function App() {
  return (
    <BrowserRouter>
      <AppLayout>
        <Routes>
          <Route path="/" element={<SystemStatusPage />} />
          <Route
            path="/forecasts"
            element={
              <ModulePlannedPage
                title="Demand Forecasting"
                phase="Phase 3 & Phase 5"
                description="Weekly product-category demand forecasts (7, 30, and 90-day horizons) with baseline comparisons, MAE/WAPE evaluation, and uncertainty ranges."
              />
            }
          />
          <Route
            path="/delivery-risk"
            element={
              <ModulePlannedPage
                title="Delivery Delay Prediction"
                phase="Phase 3 & Phase 5"
                description="Leak-free shipment delay probability scoring categorized into Low, Medium, and High risk bands with SHAP explanations."
              />
            }
          />
          <Route
            path="/sellers"
            element={
              <ModulePlannedPage
                title="Seller Performance Intelligence"
                phase="Phase 4 & Phase 5"
                description="Marketplace seller rankings, delivery SLA metrics, cancellation rates, review satisfaction, and transparent reliability score methodology."
              />
            }
          />
          <Route
            path="/inventory"
            element={
              <ModulePlannedPage
                title="Inventory Optimization Simulator"
                phase="Phase 4 & Phase 5"
                description="Clearly labeled simulation tool using forecasted demand and user-entered stock, lead-time, and safety-stock parameters."
              />
            }
          />
          <Route
            path="/copilot"
            element={
              <ModulePlannedPage
                title="Generative AI Business Copilot"
                phase="Phase 6"
                description="Amazon Bedrock assistant grounded in typed, allowlisted backend analytics tools with cited metrics and conversation history."
              />
            }
          />
          <Route
            path="/reports"
            element={
              <ModulePlannedPage
                title="Reports & Analytics"
                phase="Phase 4 & Phase 5"
                description="Monthly operational, delivery, demand, seller, and inventory scenario exports generated from real database records in CSV and PDF formats."
              />
            }
          />
          <Route
            path="/pipeline"
            element={
              <ModulePlannedPage
                title="Data Pipeline Monitoring"
                phase="Phase 2 & Phase 5"
                description="Bronze/Silver/Gold ETL execution history, data quality status, dataset freshness, and admin-only controlled run triggers."
              />
            }
          />
          <Route
            path="/settings"
            element={
              <ModulePlannedPage
                title="Settings & Access Control"
                phase="Phase 4 & Phase 5"
                description="JWT authentication, role-based access control (Administrator, Operations Manager, Business Analyst), and runtime settings."
              />
            }
          />
        </Routes>
      </AppLayout>
    </BrowserRouter>
  );
}

export default App;
