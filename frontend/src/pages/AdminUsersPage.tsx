import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, RefreshCw, Search, ShieldAlert, Users } from 'lucide-react';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
  Modal,
  StatusBadge,
} from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { extractApiError } from '../services/apiClient';
import { authApi } from '../services/supplyChainApi';
import type { User, UserRole } from '../types/api';
import { formatDateTime } from '../utils/formatters';

interface PendingRoleChange {
  target: User;
  nextRole: UserRole;
}

const ROLE_TONE: Record<UserRole, 'purple' | 'info' | 'neutral'> = {
  admin: 'purple',
  analyst: 'info',
  viewer: 'neutral',
};

const ROLE_DESCRIPTIONS: Record<UserRole, string> = {
  viewer: 'Read-only access to dashboards, forecasts, and analytics.',
  analyst: 'Can run predictions, inventory simulations, and generate reports.',
  admin: 'Full access including pipeline monitoring and user role management.',
};

export function AdminUsersPage() {
  const { user: currentUser, refreshUser } = useAuth();

  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState<'all' | UserRole>('all');
  const [pending, setPending] = useState<PendingRoleChange | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [list] = await Promise.all([authApi.listUsers(), refreshUser()]);
      setUsers(list);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load registered users.'));
    } finally {
      setLoading(false);
    }
  }, [refreshUser]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const activeAdminCount = useMemo(
    () => users.filter((u) => u.role === 'admin' && u.is_active).length,
    [users],
  );

  const filteredUsers = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return users.filter((u) => {
      if (roleFilter !== 'all' && u.role !== roleFilter) return false;
      if (!q) return true;
      return (
        u.full_name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        u.role.toLowerCase().includes(q)
      );
    });
  }, [users, searchQuery, roleFilter]);

  function requestRoleChange(target: User, nextRole: UserRole) {
    if (nextRole === target.role) return;
    setError(null);
    setSuccess(null);
    setPending({ target, nextRole });
  }

  async function confirmRoleChange() {
    if (!pending) return;
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await authApi.updateUser(pending.target.id, { role: pending.nextRole });
      setUsers((prev) => prev.map((u) => (u.id === pending.target.id ? updated : u)));
      setSuccess(
        `Updated role for ${updated.full_name} (${updated.email}) to ${updated.role}.`,
      );
      setPending(null);
    } catch (err) {
      setError(extractApiError(err, 'Failed to update user role.'));
      setPending(null);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/settings"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-[#37441E]"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Settings
        </Link>
        <button
          type="button"
          onClick={() => void loadUsers()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadUsers()} />}

      {success && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>{success}</span>
        </div>
      )}

      <ChartCard
        title="Admin User Management"
        subtitle="Manage RBAC roles across registered accounts (authorization enforced by the FastAPI backend)"
        headerTone="olive"
        action={
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-2.5 py-1 text-[11px] font-medium text-white">
            <Users className="h-3.5 w-3.5" />
            {users.length} total &middot; {activeAdminCount} active admin
            {activeAdminCount === 1 ? '' : 's'}
          </span>
        }
      >
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full sm:max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by name or email..."
              aria-label="Search users"
              className="w-full rounded-lg border border-slate-300 bg-white py-1.5 pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-[#37441E] focus:outline-none focus:ring-1 focus:ring-[#37441E]"
            />
          </div>

          <div className="flex items-center gap-2 text-xs">
            <label htmlFor="role-filter" className="text-slate-500">
              Role:
            </label>
            <select
              id="role-filter"
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value as 'all' | UserRole)}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#37441E] focus:outline-none focus:ring-1 focus:ring-[#37441E]"
            >
              <option value="all">All roles</option>
              <option value="viewer">viewer</option>
              <option value="analyst">analyst</option>
              <option value="admin">admin</option>
            </select>
          </div>
        </div>

        {loading ? (
          <LoadingSkeleton rows={4} />
        ) : filteredUsers.length === 0 ? (
          <EmptyState
            title="No matching users"
            description="No registered accounts match your current search or role filter."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-3 py-2.5">Name</th>
                  <th className="px-3 py-2.5">Email</th>
                  <th className="px-3 py-2.5">Current Role</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Change Role</th>
                  <th className="px-3 py-2.5">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredUsers.map((u) => {
                  const isSelf = currentUser?.id === u.id;
                  const isLastActiveAdmin =
                    u.role === 'admin' && u.is_active && activeAdminCount <= 1;
                  return (
                    <tr key={u.id} className="hover:bg-slate-50/70">
                      <td className="px-3 py-2.5 font-medium text-slate-900">
                        <div className="flex items-center gap-2">
                          <span>{u.full_name}</span>
                          {isSelf && (
                            <span className="rounded bg-[#D4AF37]/20 px-1.5 py-0.5 text-[10px] font-semibold text-[#37441E]">
                              You
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 font-mono text-slate-600">{u.email}</td>
                      <td className="px-3 py-2.5">
                        <StatusBadge label={u.role.toUpperCase()} tone={ROLE_TONE[u.role]} />
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge
                          label={u.is_active ? 'Active' : 'Inactive'}
                          tone={u.is_active ? 'success' : 'danger'}
                        />
                      </td>
                      <td className="px-3 py-2.5">
                        <select
                          aria-label={`Change role for ${u.email}`}
                          value={u.role}
                          disabled={isSelf || submitting}
                          title={
                            isSelf
                              ? 'You cannot change your own role.'
                              : isLastActiveAdmin
                                ? 'Cannot demote the last active admin.'
                                : 'Select a new role'
                          }
                          onChange={(e) => requestRoleChange(u, e.target.value as UserRole)}
                          className="rounded border border-slate-300 bg-white px-2 py-1 text-xs disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-400"
                        >
                          <option value="viewer">viewer</option>
                          <option value="analyst">analyst</option>
                          <option value="admin">admin</option>
                        </select>
                      </td>
                      <td className="px-3 py-2.5 text-slate-500">{formatDateTime(u.created_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        <p className="mt-4 text-[11px] text-slate-500">
          New self-registered accounts always receive the least-privilege{' '}
          <strong className="text-slate-700">viewer</strong> role. Users cannot change their own
          role, and the last active admin cannot be demoted.
        </p>
      </ChartCard>

      <Modal
        open={Boolean(pending)}
        title="Confirm Role Change"
        onClose={() => {
          if (!submitting) setPending(null);
        }}
      >
        {pending && (
          <div className="space-y-4 text-sm text-slate-700">
            <p>
              Change role for <strong className="text-slate-900">{pending.target.full_name}</strong>{' '}
              (<span className="font-mono text-xs">{pending.target.email}</span>)?
            </p>

            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-xs">
              <StatusBadge
                label={pending.target.role.toUpperCase()}
                tone={ROLE_TONE[pending.target.role]}
              />
              <span className="text-slate-400">&rarr;</span>
              <StatusBadge label={pending.nextRole.toUpperCase()} tone={ROLE_TONE[pending.nextRole]} />
            </div>

            <p className="text-xs text-slate-600">{ROLE_DESCRIPTIONS[pending.nextRole]}</p>

            {pending.nextRole === 'admin' && (
              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>
                  Granting <strong>admin</strong> gives full access to pipeline monitoring and user
                  role management.
                </span>
              </div>
            )}

            {pending.target.role === 'admin' && pending.nextRole !== 'admin' && (
              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>
                  Removing <strong>admin</strong> will revoke access to pipeline monitoring and user
                  management.
                </span>
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={submitting}
                onClick={() => setPending(null)}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void confirmRoleChange()}
                className="rounded-lg bg-[#37441E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#2B3517] disabled:opacity-50"
              >
                {submitting ? 'Updating...' : 'Confirm Role Change'}
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
