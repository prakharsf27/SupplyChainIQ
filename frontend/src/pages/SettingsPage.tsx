import { useCallback, useEffect, useState } from 'react';
import { Server, Shield, UserCheck } from 'lucide-react';
import {
  ChartCard,
  ErrorBanner,
  LoadingSkeleton,
  StatusBadge,
} from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { API_BASE_URL, extractApiError } from '../services/apiClient';
import { fetchBackendHealth } from '../services/healthApi';
import { authApi } from '../services/supplyChainApi';
import type { User, UserRole } from '../types/api';
import type { HealthResponse } from '../types/health';
import { formatDateTime } from '../utils/formatters';

export function SettingsPage() {
  const { user, hasRole } = useAuth();
  const isAdmin = hasRole('admin');

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const h = await fetchBackendHealth();
      setHealth(h.data);
      if (isAdmin) {
        const list = await authApi.listUsers();
        setUsers(list);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load settings.'));
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleRoleChange(userId: string, role: UserRole) {
    try {
      const updated = await authApi.updateUser(userId, { role });
      setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
    } catch (err) {
      setError(extractApiError(err, 'Failed to update user role.'));
    }
  }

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
              <div className="flex justify-between">
                <dt className="text-slate-500">Amazon Bedrock</dt>
                <dd>
                  <StatusBadge
                    label={health.capabilities.bedrock_configured ? 'Configured' : 'Not configured (P6)'}
                    tone={health.capabilities.bedrock_configured ? 'success' : 'warning'}
                  />
                </dd>
              </div>
            </dl>
          ) : null}
        </ChartCard>
      </div>

      {isAdmin && (
        <ChartCard
          title="Admin User Management"
          subtitle="Manage RBAC roles across registered accounts (backend-enforced)"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Name</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Role</th>
                  <th className="px-3 py-2">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{u.full_name}</td>
                    <td className="px-3 py-2 font-mono text-slate-600">{u.email}</td>
                    <td className="px-3 py-2">
                      <StatusBadge
                        label={u.is_active ? 'Active' : 'Inactive'}
                        tone={u.is_active ? 'success' : 'danger'}
                      />
                    </td>
                    <td className="px-3 py-2">
                      <select
                        value={u.role}
                        onChange={(e) => void handleRoleChange(u.id, e.target.value as UserRole)}
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      >
                        <option value="viewer">viewer</option>
                        <option value="analyst">analyst</option>
                        <option value="admin">admin</option>
                      </select>
                    </td>
                    <td className="px-3 py-2 text-slate-500">{formatDateTime(u.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </ChartCard>
      )}
    </div>
  );
}
