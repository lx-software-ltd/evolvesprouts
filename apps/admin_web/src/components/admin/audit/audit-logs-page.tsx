'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';

import { ApiKeysPanel } from '@/components/admin/audit/api-keys-panel';
import { AuditLogsPanel } from '@/components/admin/audit/audit-logs-panel';
import { CognitoUsersPanel } from '@/components/admin/audit/cognito-users-panel';
import { PermissionsPanel } from '@/components/admin/audit/permissions-panel';
import { AdminTabStrip } from '@/components/ui/admin-tab-strip';
import { ConfirmDialog } from '@/components/ui/confirm-dialog';
import { useMeScopes } from '@/hooks/use-me-scopes';
import { useQueryTabState } from '@/hooks/use-query-tab-state';
import { AUDITABLE_AUDIT_LOG_TABLES } from '@/types/audit-log';

type AuditView = 'logs' | 'permissions' | 'api-keys' | 'users';

type PendingLeave = { kind: 'tab'; view: AuditView } | { kind: 'href'; href: string };

const AUDIT_VIEW_KEYS: readonly AuditView[] = ['logs', 'permissions', 'api-keys', 'users'];

export function AuditLogsPage() {
  const scopes = useMeScopes(true);
  const decided = scopes.loaded && !scopes.failed;
  const hideKeys = decided && !scopes.access;
  const showPermissions = !decided || scopes.access || scopes.scopes.includes('console');
  const tabItems = [
    { key: 'logs' as const, label: 'Logs' },
    ...(showPermissions ? [{ key: 'permissions' as const, label: 'Permissions' }] : []),
    ...(hideKeys ? [] : [{ key: 'api-keys' as const, label: 'API keys' }]),
    ...(hideKeys ? [] : [{ key: 'users' as const, label: 'Users' }]),
  ];
  const router = useRouter();
  const [activeView, setActiveView] = useQueryTabState<AuditView>(AUDIT_VIEW_KEYS, 'logs');
  const [permissionsDirty, setPermissionsDirty] = useState(false);
  const [pendingLeave, setPendingLeave] = useState<PendingLeave | null>(null);

  const requestView = (next: AuditView) => {
    if (activeView === 'permissions' && permissionsDirty && next !== 'permissions') {
      setPendingLeave({ kind: 'tab', view: next });
      return;
    }
    setActiveView(next);
  };

  useEffect(() => {
    if (!permissionsDirty) {
      return;
    }
    const onClick = (event: MouseEvent) => {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) {
        return;
      }
      const target = event.target;
      if (!(target instanceof Element)) {
        return;
      }
      const anchor = target.closest('a');
      if (!(anchor instanceof HTMLAnchorElement)) {
        return;
      }
      if (anchor.target && anchor.target !== '_self') {
        return;
      }
      const raw = anchor.getAttribute('href');
      if (!raw || raw.startsWith('#')) {
        return;
      }
      let url: URL;
      try {
        url = new URL(anchor.href, window.location.href);
      } catch {
        return;
      }
      if (url.origin !== window.location.origin) {
        return;
      }
      const next = url.pathname.replace(/\/$/, '') || '/';
      if (next === '/audit') {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      setPendingLeave({ kind: 'href', href: `${url.pathname}${url.search}${url.hash}` });
    };
    document.addEventListener('click', onClick, true);
    return () => document.removeEventListener('click', onClick, true);
  }, [permissionsDirty]);

  return (
    <div className='space-y-6'>
      <AdminTabStrip
        aria-label='Audit views'
        items={tabItems}
        activeKey={activeView}
        onChange={requestView}
      />
      <ConfirmDialog
        open={pendingLeave !== null}
        title='Discard unsaved changes?'
        description={
          pendingLeave?.kind === 'href'
            ? 'The permissions grid has edits that have not been saved. Discard them and leave this page?'
            : 'The permissions grid has edits that have not been saved. Discard them and switch views?'
        }
        confirmLabel='Discard changes'
        cancelLabel='Keep editing'
        variant='danger'
        onConfirm={() => {
          const next = pendingLeave;
          setPermissionsDirty(false);
          setPendingLeave(null);
          if (next?.kind === 'tab') {
            setActiveView(next.view);
          } else if (next?.kind === 'href') {
            router.push(next.href);
          }
        }}
        onCancel={() => setPendingLeave(null)}
      />
      {activeView === 'permissions' && showPermissions ? (
        <PermissionsPanel readOnly={decided && !scopes.access} onDirtyChange={setPermissionsDirty} />
      ) : activeView === 'api-keys' && !hideKeys ? (
        <ApiKeysPanel />
      ) : activeView === 'users' && !hideKeys ? (
        <CognitoUsersPanel />
      ) : (
        <AuditLogsPanel auditableTables={AUDITABLE_AUDIT_LOG_TABLES} />
      )}
    </div>
  );
}
