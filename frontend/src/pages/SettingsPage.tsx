import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Server, Shield, UserCheck, Users } from 'lucide-react';
import {
  ChartCard,
  ErrorBanner,
  LoadingSkeleton,
  StatusBadge,
} from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { API_BASE_URL, extractApiError } from '../services/apiClient';
import { fetchBackendHealth } from '../services/healthApi';
import type { HealthResponse } from '../types/health';
import { formatDateTime } from '../utils/formatters';

export function SettingsPage() {
  const { user, hasRole, refreshUser } = useAuth();
  const isAdmin = hasRole('admin');

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h] = await Promise.all([fetchBackendHealth(), refreshUser()]);
      setHealth(h.data);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load settings.'));
    } finally {
      setLoading(false);
    }
  }, [refreshUser]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} />}

      <div className="grid gap-5 lg:grid-cols-2">
        <ChartCard title="Account Profile" subtitle="Authenticated user details">
          {user && (
            <dl className="space-y-3 text-xs">
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="flex items-center gap-1.5 text-slate-500">
                  <UserCheck className="h-3.5 w-3.5" /> Full Name
                </dt>
                <dd className="font-medium text-slate-900">{user.full_name}</dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">Email</dt>
                <dd className="font-mono text-slate-800">{user.email}</dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="flex items-center gap-1.5 text-slate-500">
                  <Shield className="h-3.5 w-3.5" /> Role
                </dt>
                <dd>
                  <StatusBadge label={user.role.toUpperCase()} tone="info" />
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Member Since</dt>
                <dd className="text-slate-700">{formatDateTime(user.created_at)}</dd>
              </div>
            </dl>
          )}
        </ChartCard>

        <ChartCard title="API & Runtime Status" subtitle={API_BASE_URL}>
          {loading ? (
            <LoadingSkeleton rows={3} />
          ) : health ? (
            <dl className="space-y-3 text-xs">
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="flex items-center gap-1.5 text-slate-500">
                  <Server className="h-3.5 w-3.5" /> Service
                </dt>
                <dd className="font-medium text-slate-900">
                  {health.service} v{health.version}
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">Health Status</dt>
                <dd>
                  <StatusBadge
                    label={health.status}
                    tone={health.status === 'healthy' ? 'success' : 'warning'}
                  />
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">PostgreSQL DB</dt>
                <dd className="font-mono text-slate-800">
                  {health.database.status} ({health.database.latency_ms ?? '—'} ms)
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <dt className="text-slate-500">AI Copilot Provider</dt>
                <dd>
                  {health.capabilities.gemini_configured ? (
                    <StatusBadge label="Google Gemini (Configured)" tone="success" />
                  ) : health.capabilities.bedrock_configured ? (
                    <StatusBadge label="Amazon Bedrock (Configured)" tone="success" />
                  ) : (
                    <StatusBadge label="Unavailable" tone="warning" />
                  )}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Configured Model</dt>
                <dd className="font-mono text-slate-800">
                  {health.capabilities.ai_model || 'Not configured'}
                </dd>
              </div>
            </dl>
          ) : null}
        </ChartCard>
      </div>

      {isAdmin && (
        <ChartCard
          title="Users & Role Management"
          subtitle="Admin-only workspace for reviewing accounts and updating RBAC roles"
          headerTone="olive"
          action={
            <Link
              to="/settings/users"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#D4AF37] px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-[#c59f2d]"
            >
              Manage Users <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          }
        >
          <div className="flex items-start gap-3 text-xs text-slate-600">
            <Users className="mt-0.5 h-4 w-4 shrink-0 text-[#37441E]" />
            <p>
              View registered users, verify account status, and update roles between{' '}
              <strong className="text-slate-800">viewer</strong>,{' '}
              <strong className="text-slate-800">analyst</strong>, and{' '}
              <strong className="text-slate-800">admin</strong> with confirmation prompts and
              backend-enforced safeguards.
            </p>
          </div>
        </ChartCard>
      )}
    </div>
  );
}
