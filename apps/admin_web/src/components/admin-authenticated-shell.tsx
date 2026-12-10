'use client';

import { useEffect, type ReactNode } from 'react';

import { usePathname, useRouter } from 'next/navigation';

import {
  AdminAccessDeniedScreen,
  AdminScopesRetryScreen,
} from '@/components/admin-access-denied-screen';
import { AppShell } from '@/components/app-shell';
import { useAuth } from '@/components/auth-provider';
import { LoginScreen } from '@/components/login-screen';
import { StatusBanner } from '@/components/status-banner';
import { useMeScopes } from '@/hooks/use-me-scopes';
import { usePrefetchAdminSection } from '@/hooks/use-prefetch-admin-section';
import {
  ADMIN_NAV_DASHBOARD,
  ADMIN_NAV_ITEMS,
  adminSectionKeyFromPathname,
  visibleAdminNavItems,
} from '@/lib/admin-nav';

export function AdminAuthenticatedShell({ children }: { children: ReactNode }) {
  const { status, user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const activeSectionKey = adminSectionKeyFromPathname(pathname);
  const prefetchSection = usePrefetchAdminSection();
  const scopes = useMeScopes(status === 'authenticated');
  const scopeList = !scopes.loaded || scopes.failed ? null : scopes.scopes;
  const navItems = visibleAdminNavItems(
    ADMIN_NAV_ITEMS.map((item) => ({ ...item })),
    scopeList,
    scopes.access
  );

  useEffect(() => {
    if (status !== 'authenticated' || !scopes.loaded || scopes.failed || scopeList === null) {
      return;
    }
    const onFinance = pathname === '/finance' || pathname.startsWith('/finance/');
    if (!onFinance || navItems.some((item) => item.href === '/finance')) {
      return;
    }
    router.replace(navItems[0]?.href ?? '/dashboard');
  }, [navItems, pathname, router, scopeList, scopes.failed, scopes.loaded, status]);

  if (status === 'loading') {
    return (
      <main className='mx-auto flex min-h-screen max-w-lg items-center px-6'>
        <StatusBanner variant='info' title='Loading'>
          Preparing your admin session.
        </StatusBanner>
      </main>
    );
  }

  if (status === 'authenticated_no_access') {
    return <AdminAccessDeniedScreen onSignOut={logout} />;
  }

  if (status === 'authenticated' && scopes.loaded && scopes.failed && scopes.retryable) {
    return <AdminScopesRetryScreen onRetry={scopes.reload} onSignOut={logout} />;
  }

  if (status === 'authenticated' && scopes.loaded && scopes.failed) {
    return <AdminAccessDeniedScreen onSignOut={logout} />;
  }

  if (
    status === 'authenticated' &&
    scopes.loaded &&
    !scopes.failed &&
    !scopes.scopes.includes('console')
  ) {
    return <AdminAccessDeniedScreen onSignOut={logout} />;
  }

  if (status === 'authenticated') {
    return (
      <AppShell
        leadingNavItems={visibleAdminNavItems([{ ...ADMIN_NAV_DASHBOARD }], scopeList, scopes.access)}
        navItems={navItems}
        activeKey={activeSectionKey}
        onLogout={logout}
        onNavItemIntent={prefetchSection}
        userEmail={user?.email}
        lastAuthTime={user?.lastAuthTime}
      >
        {children}
      </AppShell>
    );
  }

  return <LoginScreen />;
}
