'use client';

import { useState } from 'react';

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
  const [activeView, setActiveView] = useQueryTabState<AuditView>(AUDIT_VIEW_KEYS, 'logs');
  const [permissionsDirty, setPermissionsDirty] = useState(false);
  const [pendingView, setPendingView] = useState<AuditView | null>(null);

  const requestView = (next: AuditView) => {
    if (activeView === 'permissions' && permissionsDirty && next !== 'permissions') {
      setPendingView(next);
      return;
    }
    setActiveView(next);
  };

  return (
    <div className='space-y-6'>
      <AdminTabStrip
        aria-label='Audit views'
        items={tabItems}
        activeKey={activeView}
        onChange={requestView}
      />
      <ConfirmDialog
        open={pendingView !== null}
        title='Discard unsaved changes?'
        description='The permissions grid has edits that have not been saved. Discard them and switch views?'
        confirmLabel='Discard changes'
        cancelLabel='Keep editing'
        variant='danger'
        onConfirm={() => {
          const next = pendingView;
          setPermissionsDirty(false);
          setPendingView(null);
          if (next) {
            setActiveView(next);
          }
        }}
        onCancel={() => setPendingView(null)}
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
