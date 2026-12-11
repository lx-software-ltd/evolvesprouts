import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { mockListAuditLogs, mockListApiKeys, mockListCognitoUsers, mockUseAuth, mockGetAccessScopes, mockPush } =
  vi.hoisted(() => ({
    mockListAuditLogs: vi.fn(),
    mockListApiKeys: vi.fn(),
    mockListCognitoUsers: vi.fn(),
    mockUseAuth: vi.fn(),
    mockGetAccessScopes: vi.fn(() => new Promise(() => undefined)),
    mockPush: vi.fn(),
  }));

vi.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush }),
}));

vi.mock('@/lib/access-api', () => ({
  getMeScopes: () => new Promise(() => undefined),
  getAccessScopes: () => mockGetAccessScopes(),
  saveAccessScopes: vi.fn(),
}));

vi.mock('@/lib/audit-logs-api', () => ({
  listAuditLogs: mockListAuditLogs,
}));

vi.mock('@/lib/api-keys-api', () => ({
  listAdminApiKeys: (...args: unknown[]) => mockListApiKeys(...args),
  createAdminApiKey: vi.fn(),
  revokeAdminApiKey: vi.fn(),
}));

vi.mock('@/lib/cognito-users-api', () => ({
  listCognitoUsers: (...args: unknown[]) => mockListCognitoUsers(...args),
  createCognitoUser: vi.fn(),
  updateCognitoUser: vi.fn(),
  deleteCognitoUser: vi.fn(),
  getCognitoUser: vi.fn(),
  primaryStaffGroup: () => '',
}));

vi.mock('@/components/auth-provider', () => ({
  useAuth: mockUseAuth,
}));

import { AuditLogsPage } from '@/components/admin/audit/audit-logs-page';

describe('AuditLogsPage', () => {
  beforeEach(() => {
    window.history.replaceState(null, '', '/audit');
    mockUseAuth.mockReturnValue({ user: { subject: 'me-sub' } });
    mockListAuditLogs.mockResolvedValue({ items: [], next_cursor: null });
    mockListApiKeys.mockResolvedValue([]);
    mockListCognitoUsers.mockResolvedValue({ items: [], next_cursor: null });
    mockGetAccessScopes.mockReset();
    mockGetAccessScopes.mockImplementation(() => new Promise(() => undefined));
    mockPush.mockReset();
  });

  it('asks before leaving unsaved permission edits', async () => {
    mockGetAccessScopes.mockResolvedValue({
      version: 1,
      scopes: [
        {
          key: 'contacts.view',
          label: 'Contacts',
          description: 'View contacts.',
          door: 'both',
          kind: 'view',
          sort_order: 1,
          grants: { admin: true, manager: false, instructor: false, user: false },
        },
      ],
    });
    const user = userEvent.setup();
    render(<AuditLogsPage />);
    await user.click(screen.getByRole('button', { name: 'Permissions' }));
    await user.click(await screen.findByRole('checkbox', { name: 'Contacts Manager' }));
    await user.click(screen.getByRole('button', { name: 'Logs' }));
    expect(await screen.findByRole('alertdialog')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Keep editing' }));
    expect(screen.getByRole('checkbox', { name: 'Contacts Manager' })).toBeChecked();
    await user.click(screen.getByRole('button', { name: 'Logs' }));
    await user.click(screen.getByRole('button', { name: 'Discard changes' }));
    await waitFor(() => {
      expect(screen.getByRole('table')).toBeInTheDocument();
    });
    expect(screen.queryByRole('checkbox', { name: 'Contacts Manager' })).not.toBeInTheDocument();
  });

  it('asks before a sidebar link leaves unsaved permission edits', async () => {
    mockGetAccessScopes.mockResolvedValue({
      version: 1,
      scopes: [
        {
          key: 'contacts.view',
          label: 'Contacts',
          description: 'View contacts.',
          door: 'both',
          kind: 'view',
          sort_order: 1,
          grants: { admin: true, manager: false, instructor: false, user: false },
        },
      ],
    });
    const user = userEvent.setup();
    render(<AuditLogsPage />);
    const link = document.createElement('a');
    link.href = '/contacts';
    link.textContent = 'Contacts';
    document.body.appendChild(link);
    await user.click(screen.getByRole('button', { name: 'Permissions' }));
    await user.click(await screen.findByRole('checkbox', { name: 'Contacts Manager' }));
    await user.click(link);
    expect(await screen.findByRole('alertdialog')).toHaveTextContent('leave this page');
    await user.click(screen.getByRole('button', { name: 'Keep editing' }));
    expect(mockPush).not.toHaveBeenCalled();
    expect(screen.getByRole('checkbox', { name: 'Contacts Manager' })).toBeChecked();
    await user.click(link);
    await user.click(screen.getByRole('button', { name: 'Discard changes' }));
    expect(mockPush).toHaveBeenCalledWith('/contacts');
    link.remove();
  });

  it('switches to the Users tab', async () => {
    const user = userEvent.setup();
    render(<AuditLogsPage />);
    await user.click(screen.getByRole('button', { name: 'Users' }));
    expect(await screen.findByRole('button', { name: 'New user' })).toBeInTheDocument();
    expect(mockListCognitoUsers).toHaveBeenCalled();
  });

  it('switches to the API keys tab', async () => {
    const user = userEvent.setup();
    render(<AuditLogsPage />);
    await user.click(screen.getByRole('button', { name: 'API keys' }));
    expect(await screen.findByRole('button', { name: 'New API key' })).toBeInTheDocument();
    expect(mockListApiKeys).toHaveBeenCalled();
  });

  it('renders the audit log table first, without a listing title', async () => {
    render(<AuditLogsPage />);
    await waitFor(() => {
      expect(screen.getByRole('table')).toBeInTheDocument();
    });
    expect(screen.queryByRole('heading')).toBeNull();
  });

  it('gives Timestamp a wider desktop share paid for by Changed fields', async () => {
    render(<AuditLogsPage />);
    await waitFor(() => {
      expect(screen.getByRole('table')).toBeInTheDocument();
    });
    expect(screen.getByRole('columnheader', { name: /^Timestamp/ }).className).toContain('lg:w-[18%]');
    expect(screen.getByRole('columnheader', { name: 'Changed fields' }).className).toContain('lg:w-[24%]');
    expect(screen.getByRole('columnheader', { name: 'Table / action' }).className).not.toMatch(/lg:w-\[/);
  });

  it('shows four filters that apply on change, with no Apply, Clear, or Record ID controls', async () => {
    const user = userEvent.setup();
    render(<AuditLogsPage />);
    await waitFor(() => {
      expect(mockListAuditLogs).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByLabelText('Action')).toBeInTheDocument();
    expect(screen.getByLabelText('Table')).toBeInTheDocument();
    expect(screen.getByLabelText('Time range')).toBeInTheDocument();
    expect(screen.getByLabelText('Actor')).toBeInTheDocument();
    expect(screen.queryByLabelText('Record ID')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Apply filters' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Clear' })).toBeNull();

    await user.selectOptions(screen.getByLabelText('Action'), 'UPDATE');

    await waitFor(() => {
      expect(mockListAuditLogs).toHaveBeenCalledWith(
        expect.objectContaining({ action: 'UPDATE' }),
        undefined,
        25
      );
    });
    expect(mockListAuditLogs).toHaveBeenLastCalledWith(
      expect.not.objectContaining({ record_id: expect.anything() }),
      undefined,
      25
    );
  });

  it('expands a log row into its detail instead of opening a dialog', async () => {
    const user = userEvent.setup();
    mockListAuditLogs.mockResolvedValue({
      items: [
        {
          id: '00000000-0000-4000-8000-000000000007',
          table_name: 'contacts',
          record_id: 'c-77',
          action: 'UPDATE' as const,
          timestamp: '2024-01-07T00:00:00.000Z',
          source: 'trigger',
          user_email: 'ops@example.com',
          changed_fields: ['first_name'],
          old_values: { first_name: 'Ann' },
          new_values: { first_name: 'Anne' },
          request_id: 'req-1',
        },
      ],
      next_cursor: null,
    });
    render(<AuditLogsPage />);
    const table = await screen.findByRole('table');
    const expandButton = await within(table).findByRole('button', { name: /^Expand contacts UPDATE/ });
    expect(within(table).queryByRole('button', { name: 'View details' })).toBeNull();

    await user.click(expandButton);

    expect(await screen.findByText('Old values')).toBeInTheDocument();
    expect(screen.getByText('New values')).toBeInTheDocument();
    expect(screen.getByText('c-77')).toBeInTheDocument();
    expect(screen.getByText('req-1')).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('shows API key name in the Actor column', async () => {
    mockListAuditLogs.mockResolvedValue({
      items: [
        {
          id: '00000000-0000-4000-8000-000000000003',
          table_name: 'contacts',
          record_id: 'c1',
          action: 'UPDATE' as const,
          timestamp: '2024-01-03T00:00:00.000Z',
          source: 'trigger',
          user_id: 'api-key:00000000-0000-4000-8000-000000000099',
          user_email: 'Prod CRM full access',
        },
      ],
      next_cursor: null,
    });
    render(<AuditLogsPage />);
    await waitFor(() => {
      const table = screen.getByRole('table');
      expect(within(table).getAllByText('Prod CRM full access').length).toBeGreaterThan(0);
      expect(within(table).getByText('contacts')).toBeInTheDocument();
    });
  });

  it('stacks table name above the action badge in one column', async () => {
    mockListAuditLogs.mockResolvedValue({
      items: [
        {
          id: '00000000-0000-4000-8000-000000000005',
          table_name: 'customer_invoices',
          record_id: 'inv-1',
          action: 'DRAFT_CREATED_CUSTOMIZED',
          timestamp: '2024-01-05T00:00:00.000Z',
          source: 'application',
        },
      ],
      next_cursor: null,
    });
    render(<AuditLogsPage />);
    await waitFor(() => {
      const table = screen.getByRole('table');
      expect(within(table).getByRole('columnheader', { name: 'Table / action' })).toBeInTheDocument();
      expect(within(table).queryByRole('columnheader', { name: /^Table$/ })).not.toBeInTheDocument();
      expect(within(table).queryByRole('columnheader', { name: /^Action$/ })).not.toBeInTheDocument();
      const stackedCell = within(table).getByText('customer_invoices').closest('td');
      expect(stackedCell).not.toBeNull();
      expect(within(stackedCell as HTMLElement).getByText('DRAFT_CREATED_CUSTOMIZED')).toBeInTheDocument();
    });
  });

  it('shows webhook actor label in the Actor column', async () => {
    mockListAuditLogs.mockResolvedValue({
      items: [
        {
          id: '00000000-0000-4000-8000-000000000004',
          table_name: 'whatsapp_conversations',
          record_id: 'w1',
          action: 'UPDATE' as const,
          timestamp: '2024-01-04T00:00:00.000Z',
          source: 'trigger',
          user_id: 'webhook:whatsapp',
          user_email: 'WhatsApp webhook',
        },
      ],
      next_cursor: null,
    });
    render(<AuditLogsPage />);
    await waitFor(() => {
      const table = screen.getByRole('table');
      expect(within(table).getAllByText('WhatsApp webhook').length).toBeGreaterThan(0);
      expect(within(table).getByText('whatsapp_conversations')).toBeInTheDocument();
    });
  });

  it('passes the actor filter to listAuditLogs after typing, without an Apply step', async () => {
    const user = userEvent.setup();
    render(<AuditLogsPage />);
    await waitFor(() => {
      expect(mockListAuditLogs).toHaveBeenCalled();
    });

    await user.type(screen.getByLabelText('Actor'), 'ops@example.com');

    await waitFor(() => {
      expect(mockListAuditLogs).toHaveBeenCalledWith(
        expect.objectContaining({ email: 'ops@example.com' }),
        undefined,
        25
      );
    });
  });

  it('appends items when Load more is used with next_cursor', async () => {
    const user = userEvent.setup();
    const first = {
      id: '00000000-0000-4000-8000-000000000001',
      table_name: 'assets',
      record_id: 'r1',
      action: 'INSERT' as const,
      timestamp: '2024-01-01T00:00:00.000Z',
      source: 'trigger',
    };
    const second = {
      id: '00000000-0000-4000-8000-000000000002',
      table_name: 'asset_access_grants',
      record_id: 'r2',
      action: 'UPDATE' as const,
      timestamp: '2024-01-02T00:00:00.000Z',
      source: 'trigger',
    };
    mockListAuditLogs.mockReset();
    mockListAuditLogs
      .mockResolvedValueOnce({ items: [first], next_cursor: 'cursor-token' })
      .mockResolvedValueOnce({ items: [second], next_cursor: null })
      .mockResolvedValue({ items: [], next_cursor: null });

    render(<AuditLogsPage />);
    await waitFor(() => {
      const table = screen.getByRole('table');
      expect(within(table).getByText('assets')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /load more/i }));
    await waitFor(() => {
      expect(mockListAuditLogs).toHaveBeenNthCalledWith(2, expect.anything(), 'cursor-token', 25);
      const table = screen.getByRole('table');
      expect(within(table).getByText('asset_access_grants')).toBeInTheDocument();
    });
  });
});
