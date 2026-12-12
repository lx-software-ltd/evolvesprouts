import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

vi.mock('next/link', () => ({
  default: ({
    children,
    href,
    ...rest
  }: {
    children: React.ReactNode;
    href: string;
    [key: string]: unknown;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

import { AppShell } from '@/components/app-shell';
import { AdminTabStrip } from '@/components/ui/admin-tab-strip';

const navItems = [
  { key: 'a', label: 'Section A', href: '/a' },
  { key: 'b', label: 'Section B', href: '/b' },
];

describe('AppShell', () => {
  it('renders leading navigation above a divider before primary sections', () => {
    const onLogout = vi.fn();
    render(
      <AppShell
        leadingNavItems={[{ key: 'dash', label: 'Dashboard', href: '/dashboard' }]}
        navItems={navItems}
        activeKey='dash'
        onLogout={onLogout}
      >
        <p>Main</p>
      </AppShell>
    );

    const nav = document.getElementById('admin-primary-nav');
    expect(nav).not.toBeNull();
    expect(document.querySelector('[data-testid="leading-nav-divider"]')).not.toBeNull();
    expect(screen.getByRole('link', { name: 'Dashboard' })).toHaveAttribute('href', '/dashboard');
    expect(screen.getByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
  });

  it('renders navigation links for each section', () => {
    const onLogout = vi.fn();

    render(
      <AppShell
        navItems={navItems}
        activeKey='a'
        onLogout={onLogout}
        userEmail='admin@example.com'
        lastAuthTime='2025-01-15T12:00:00.000Z'
      >
        <p>Main</p>
      </AppShell>
    );

    expect(screen.getByRole('heading', { name: 'Section A' })).toBeInTheDocument();
    const sectionBLink = screen.getByRole('link', { name: 'Section B' });
    expect(sectionBLink).toHaveAttribute('href', '/b');
    expect(screen.getAllByText('admin@example.com').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Last login:/).length).toBeGreaterThanOrEqual(1);
  });

  it('calls onLogout from desktop header sign out', async () => {
    const user = userEvent.setup();
    const onLogout = vi.fn();

    render(
      <AppShell
        navItems={navItems}
        activeKey='a'
        onLogout={onLogout}
        userEmail='admin@example.com'
      >
        <p>Main</p>
      </AppShell>
    );

    const signOutButtons = screen.getAllByRole('button', { name: 'Sign out' });
    expect(signOutButtons.length).toBe(2);

    await user.click(signOutButtons[0]);
    expect(onLogout).toHaveBeenCalledTimes(1);
  });

  it('pins the navigation card under the header and keeps it content-sized', () => {
    render(
      <AppShell
        navItems={navItems}
        activeKey='a'
        onLogout={vi.fn()}
        userEmail='admin@example.com'
      >
        <p>Main</p>
      </AppShell>
    );

    const aside = screen.getByRole('complementary', { name: 'Admin navigation' });
    expect(aside).toHaveClass('admin-shell-nav-card');
    expect(aside).not.toHaveClass('h-full', 'self-stretch', 'flex-1');
    const pin = aside.parentElement;
    expect(pin).toHaveClass(
      'admin-shell-nav',
      'lg:sticky',
      'lg:self-start',
      'lg:top-(--admin-shell-nav-top)',
      'lg:max-h-[calc(100dvh-var(--admin-shell-nav-top)-1.5rem)]'
    );
  });

  it('persists desktop sidebar collapse to localStorage when toggled', async () => {
    const user = userEvent.setup();
    const onLogout = vi.fn();
    const store: Record<string, string> = {};

    const getItemSpy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(
      (key) => store[key] ?? null
    );
    const setItemSpy = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(
      (key, value) => {
        store[key] = String(value);
      }
    );

    try {
      render(
        <AppShell
          navItems={navItems}
          activeKey='a'
          onLogout={onLogout}
          userEmail='admin@example.com'
        >
          <p>Main</p>
        </AppShell>
      );

      await user.click(screen.getByRole('button', { name: 'Collapse navigation panel' }));
      expect(setItemSpy).toHaveBeenCalledWith('evolvesprouts-admin-sidebar-collapsed', '1');

      await user.click(screen.getByRole('button', { name: 'Expand navigation panel' }));
      expect(setItemSpy).toHaveBeenCalledWith('evolvesprouts-admin-sidebar-collapsed', '0');
    } finally {
      getItemSpy.mockRestore();
      setItemSpy.mockRestore();
    }
  });

  it('gives the main column the full shell width and parks the expand control in the tab row', async () => {
    const user = userEvent.setup();
    render(
      <AppShell navItems={navItems} activeKey='a' onLogout={vi.fn()}>
        <AdminTabStrip
          aria-label='Services views'
          items={[
            { key: 'catalog', label: 'Service Catalogue' },
            { key: 'instances', label: 'Instances' },
          ]}
          activeKey='catalog'
          onChange={() => {}}
        />
      </AppShell>
    );

    await user.click(screen.getByRole('button', { name: 'Collapse navigation panel' }));

    const main = document.getElementById('main-content');
    const grid = main?.parentElement;
    const aside = screen.getByRole('complementary', { name: 'Admin navigation' });
    const expand = screen.getByRole('button', { name: 'Expand navigation panel' });
    const tab = screen.getByRole('button', { name: 'Service Catalogue' });
    const group = screen.getByRole('group', { name: 'Services views' });

    expect(grid).toHaveClass('lg:grid-cols-1');
    expect(grid).not.toHaveClass('lg:grid-cols-[3rem_minmax(0,1fr)]');
    expect(aside.parentElement).toHaveClass('hidden');
    expect(aside.parentElement).not.toHaveClass('lg:flex');
    expect(main).toContainElement(expand);
    expect(aside).not.toContainElement(expand);
    expect(group).toContainElement(expand);
    expect(group.firstElementChild).toBe(expand);
    expect(expand).toHaveClass(
      'h-9',
      'hidden',
      'lg:inline-flex',
      'mr-3',
      'bg-white',
      'border-slate-300',
      'shadow-sm',
      'text-slate-900'
    );
    expect(tab).toHaveClass('h-9', 'bg-white', 'border-slate-300', 'shadow-sm', 'text-slate-900');
    expect(screen.queryByTestId('collapsed-nav-tab')).not.toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Expand navigation panel' })).toHaveLength(1);

    await user.click(expand);
    expect(screen.queryByRole('button', { name: 'Expand navigation panel' })).not.toBeInTheDocument();
    expect(grid).toHaveClass('lg:grid-cols-[220px_minmax(0,1fr)]');
    expect(aside.parentElement).toHaveClass('lg:flex');
  });

  it('shows a tab-height expand control when the page has no tab row', async () => {
    const user = userEvent.setup();
    render(
      <AppShell navItems={navItems} activeKey='a' onLogout={vi.fn()}>
        <p>Tags</p>
      </AppShell>
    );

    await user.click(screen.getByRole('button', { name: 'Collapse navigation panel' }));

    const main = document.getElementById('main-content');
    const expand = screen.getByRole('button', { name: 'Expand navigation panel' });
    const slot = screen.getByTestId('collapsed-nav-tab');

    expect(main?.firstElementChild).toBe(slot);
    expect(slot).toContainElement(expand);
    expect(slot).toHaveClass('rounded-lg', 'bg-slate-100', 'p-1', 'hidden', 'lg:inline-flex');
    expect(expand).toHaveClass('h-9', 'bg-white', 'border-slate-300', 'shadow-sm');
    expect(expand).not.toHaveClass('mr-3');
    expect(screen.getByRole('complementary', { name: 'Admin navigation' })).not.toContainElement(
      expand
    );
  });

  it('leaves nested tab strips alone and still offers the expand control', async () => {
    const user = userEvent.setup();
    render(
      <AppShell navItems={navItems} activeKey='a' onLogout={vi.fn()}>
        <AdminTabStrip
          hostNavToggle={false}
          aria-label='Insight assignment filter'
          items={[
            { key: 'all', label: 'All' },
            { key: 'mine', label: 'Mine' },
          ]}
          activeKey='all'
          onChange={() => {}}
        />
      </AppShell>
    );

    await user.click(screen.getByRole('button', { name: 'Collapse navigation panel' }));

    const expand = screen.getByRole('button', { name: 'Expand navigation panel' });
    expect(screen.getByRole('group', { name: 'Insight assignment filter' })).not.toContainElement(
      expand
    );
    expect(screen.getByTestId('collapsed-nav-tab')).toContainElement(expand);
    expect(expand).toHaveClass('h-9');
  });
});
