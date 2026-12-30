import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AdminUsersPage } from './AdminUsersPage';
import { authApi } from '../services/supplyChainApi';
import type { User } from '../types/api';

const mockUseAuth = vi.fn();
vi.mock('../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

vi.mock('../services/supplyChainApi', () => ({
  authApi: {
    listUsers: vi.fn(),
    updateUser: vi.fn(),
  },
}));

const MOCK_USERS: User[] = [
  {
    id: 'u-admin',
    email: 'admin@example.com',
    full_name: 'Admin Owner',
    role: 'admin',
    is_active: true,
    created_at: '2026-12-21T10:00:00Z',
  },
  {
    id: 'u-viewer',
    email: 'viewer@example.com',
    full_name: 'Viewer User',
    role: 'viewer',
    is_active: true,
    created_at: '2026-12-22T10:00:00Z',
  },
  {
    id: 'u-inactive',
    email: 'inactive@example.com',
    full_name: 'Inactive Analyst',
    role: 'analyst',
    is_active: false,
    created_at: '2026-12-23T10:00:00Z',
  },
];

describe('AdminUsersPage', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mockUseAuth.mockReturnValue({
      user: MOCK_USERS[0],
      hasRole: (r: string) => r === 'admin',
      refreshUser: vi.fn().mockResolvedValue(MOCK_USERS[0]),
    });
  });

  it('lists users with name, email, role, and account status and disables self role change', async () => {
    vi.mocked(authApi.listUsers).mockResolvedValueOnce(MOCK_USERS);

    render(
      <MemoryRouter>
        <AdminUsersPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Admin Owner')).toBeInTheDocument();
    });
    expect(screen.getByText('viewer@example.com')).toBeInTheDocument();
    expect(screen.getByText('Inactive Analyst')).toBeInTheDocument();
    expect(screen.getByText('Inactive')).toBeInTheDocument();
    expect(screen.getByText('You')).toBeInTheDocument();

    const adminSelect = screen.getByLabelText('Change role for admin@example.com');
    expect(adminSelect).toBeDisabled();

    const viewerSelect = screen.getByLabelText('Change role for viewer@example.com');
    expect(viewerSelect).not.toBeDisabled();
  });

  it('requires confirmation before changing a user role', async () => {
    vi.mocked(authApi.listUsers).mockResolvedValueOnce(MOCK_USERS);
    vi.mocked(authApi.updateUser).mockResolvedValueOnce({
      ...MOCK_USERS[1],
      role: 'analyst',
    });

    render(
      <MemoryRouter>
        <AdminUsersPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByLabelText('Change role for viewer@example.com')).toBeInTheDocument();
    });

    // Change selection -> opens confirmation modal without calling API yet.
    fireEvent.change(screen.getByLabelText('Change role for viewer@example.com'), {
      target: { value: 'analyst' },
    });
    expect(screen.getByRole('heading', { name: 'Confirm Role Change' })).toBeInTheDocument();
    expect(authApi.updateUser).not.toHaveBeenCalled();

    // Cancel -> closes modal without calling API.
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('heading', { name: 'Confirm Role Change' })).not.toBeInTheDocument();
    expect(authApi.updateUser).not.toHaveBeenCalled();

    // Change again and confirm -> calls API and updates row.
    fireEvent.change(screen.getByLabelText('Change role for viewer@example.com'), {
      target: { value: 'analyst' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Role Change' }));

    await waitFor(() => {
      expect(authApi.updateUser).toHaveBeenCalledWith('u-viewer', { role: 'analyst' });
    });
    await waitFor(() => {
      expect(
        screen.getByText(/Updated role for Viewer User \(viewer@example\.com\) to analyst\./i),
      ).toBeInTheDocument();
    });
  });

  it('surfaces backend error banner when role update is rejected', async () => {
    vi.mocked(authApi.listUsers).mockResolvedValueOnce(MOCK_USERS);
    vi.mocked(authApi.updateUser).mockRejectedValueOnce(
      new Error('Cannot demote or deactivate the last active admin'),
    );

    render(
      <MemoryRouter>
        <AdminUsersPage />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByLabelText('Change role for viewer@example.com')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Change role for viewer@example.com'), {
      target: { value: 'admin' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Role Change' }));

    await waitFor(() => {
      expect(
        screen.getByText('Cannot demote or deactivate the last active admin'),
      ).toBeInTheDocument();
    });
  });
});
