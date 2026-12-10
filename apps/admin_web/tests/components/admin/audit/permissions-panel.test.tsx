import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

vi.mock('@/lib/access-api', () => ({
  getAccessScopes: () =>
    Promise.resolve({
      scopes: [
        {
          key: 'contacts.edit',
          label: 'Contacts edit',
          description: 'Change contacts.',
          door: 'both',
          kind: 'edit',
          sort_order: 2,
          grants: { admin: true, manager: false, instructor: false, user: false },
        },
        {
          key: 'contacts.view',
          label: 'Contacts',
          description: 'View contacts.',
          door: 'both',
          kind: 'view',
          sort_order: 1,
          grants: { admin: true, manager: false, instructor: false, user: false },
        },
        {
          key: 'areas.view',
          label: 'Areas',
          description: 'View areas.',
          door: 'staff',
          kind: 'view',
          sort_order: 9,
          grants: { admin: true, manager: false, instructor: false, user: false },
        },
      ],
    }),
  saveAccessScopes: vi.fn(),
}));

import { PermissionsPanel } from '@/components/admin/audit/permissions-panel';

describe('PermissionsPanel', () => {
  it('keeps Admin ticked and ticks Manager when User edit is ticked', async () => {
    const user = userEvent.setup();
    render(<PermissionsPanel />);

    const admin = await screen.findByRole('checkbox', { name: 'Contacts Admin' });
    expect(admin).toBeChecked();
    expect(admin).toBeDisabled();

    expect(screen.getByRole('columnheader', { name: 'Door' })).toBeInTheDocument();
    const card = screen.getByTestId('admin-record-table');
    const labels = within(card)
      .getAllByRole('row')
      .slice(1)
      .map((row) => within(row).getByText(/^(Areas|Contacts|Contacts edit)$/).textContent);
    expect(labels).toEqual(['Areas', 'Contacts', 'Contacts edit']);

    await user.type(screen.getByLabelText('Search'), 'edit');
    expect(screen.queryByRole('checkbox', { name: 'Areas Admin' })).toBeNull();
    expect(screen.getByRole('checkbox', { name: 'Contacts edit User' })).toBeInTheDocument();

    await user.click(screen.getByRole('checkbox', { name: 'Contacts edit User' }));
    expect(screen.getByText('Save permissions before leaving this page.')).toBeInTheDocument();

    expect(screen.getByRole('checkbox', { name: 'Contacts edit User' })).toBeChecked();
    expect(screen.getByRole('checkbox', { name: 'Contacts edit Manager' })).toBeChecked();

    await user.clear(screen.getByLabelText('Search'));
    expect(screen.getByRole('checkbox', { name: 'Contacts User' })).toBeChecked();
    expect(screen.getByRole('checkbox', { name: 'Contacts Manager' })).toBeChecked();

    await user.click(screen.getByRole('checkbox', { name: 'Contacts Manager' }));
    expect(screen.getByRole('checkbox', { name: 'Contacts User' })).not.toBeChecked();
    expect(screen.getByRole('checkbox', { name: 'Contacts edit User' })).not.toBeChecked();
  });
});
