import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mockUsePathname = vi.fn(() => '/finance');

vi.mock('next/navigation', () => ({
  usePathname: () => mockUsePathname(),
  useRouter: () => ({ replace: vi.fn() }),
}));

const mockUseAuth = vi.fn();
const { mockGetMeScopes } = vi.hoisted(() => ({
  mockGetMeScopes: vi.fn(() => new Promise(() => undefined)),
}));

vi.mock('@/lib/access-api', () => ({
  getMeScopes: (...args: unknown[]) => mockGetMeScopes(...args),
}));

vi.mock('@/components/auth-provider', () => ({
  useAuth: () => mockUseAuth(),
}));

import { AdminAuthenticatedShell } from '@/components/admin-authenticated-shell';
import { AdminApiError } from '@/lib/api-admin-client';
import { getAdminQueryClient } from '@/lib/admin-query-client';

describe('AdminAuthenticatedShell', () => {
  beforeEach(() => {
    mockUsePathname.mockReturnValue('/finance');
    getAdminQueryClient().clear();
    mockGetMeScopes.mockReset();
    mockGetMeScopes.mockImplementation(() => new Promise(() => undefined));
  });

  it('shows access denied with sign out when authenticated without staff groups', async () => {
    const user = userEvent.setup();
    const logout = vi.fn();
    mockUseAuth.mockReturnValue({
      status: 'authenticated_no_access',
      user: { email: 'x@example.com', groups: [] },
      logout,
    });

    render(
      <AdminAuthenticatedShell>
        <p>Secret</p>
      </AdminAuthenticatedShell>
    );

    expect(screen.queryByText('Secret')).not.toBeInTheDocument();
    expect(screen.getByText(/Access not granted/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(logout).toHaveBeenCalledTimes(1);
  });

  it('renders app shell when authenticated with staff group', () => {
    mockUsePathname.mockReturnValue('/dashboard');
    mockUseAuth.mockReturnValue({
      status: 'authenticated',
      user: { email: 'a@example.com', groups: ['manager'] },
      logout: vi.fn(),
    });

    render(
      <AdminAuthenticatedShell>
        <p>Main work area</p>
      </AdminAuthenticatedShell>
    );

    expect(screen.getByRole('heading', { level: 1, name: 'Dashboard' })).toBeInTheDocument();
    expect(within(screen.getByRole('main')).getByText('Main work area')).toBeInTheDocument();
  });

  it('shows a retry screen when scopes fail temporarily', async () => {
    mockGetMeScopes.mockRejectedValue(
      new AdminApiError({ statusCode: 503, payload: {}, message: 'unavailable' })
    );
    mockUseAuth.mockReturnValue({
      status: 'authenticated',
      user: { email: 'a@example.com', groups: ['admin'] },
      logout: vi.fn(),
    });
    render(
      <AdminAuthenticatedShell>
        <p>Secret</p>
      </AdminAuthenticatedShell>
    );
    expect(await screen.findByText(/Permissions could not be loaded/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
    expect(screen.queryByText(/Access not granted/)).not.toBeInTheDocument();
  });

  it('shows access denied when scopes return 403', async () => {
    mockGetMeScopes.mockRejectedValue(
      new AdminApiError({ statusCode: 403, payload: {}, message: 'forbidden' })
    );
    mockUseAuth.mockReturnValue({
      status: 'authenticated',
      user: { email: 'a@example.com', groups: ['admin'] },
      logout: vi.fn(),
    });
    render(
      <AdminAuthenticatedShell>
        <p>Secret</p>
      </AdminAuthenticatedShell>
    );
    expect(await screen.findByText(/Access not granted/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument();
  });
});
