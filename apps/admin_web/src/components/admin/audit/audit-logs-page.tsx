'use client';

import { ApiKeysPanel } from '@/components/admin/audit/api-keys-panel';
import { AuditLogsPanel } from '@/components/admin/audit/audit-logs-panel';
import { CognitoUsersPanel } from '@/components/admin/audit/cognito-users-panel';
import { PermissionsPanel } from '@/components/admin/audit/permissions-panel';
import { AdminTabStrip } from '@/components/ui/admin-tab-strip';
import { useMeScopes } from '@/hooks/use-me-scopes';
import { useQueryTabState } from '@/hooks/use-query-tab-state';
import { AUDITABLE_AUDIT_LOG_TABLES } from '@/types/audit-log';

type AuditView = 'logs' | 'permissions' | 'api-keys' | 'users';

const AUDIT_VIEW_KEYS: readonly AuditView[] = ['logs', 'permissions', 'api-keys', 'users'];

export function AuditLogsPage() {
  const scopes = useMeScopes(true);
  const hideAccess = scopes.loaded && !scopes.failed && !scopes.access;
  const tabItems = [
    { key: 'logs' as const, label: 'Logs' },
    ...(hideAccess ? [] : [{ key: 'permissions' as const, label: 'Permissions' }]),
    ...(hideAccess ? [] : [{ key: 'api-keys' as const, label: 'API keys' }]),
    ...(hideAccess ? [] : [{ key: 'users' as const, label: 'Users' }]),
  ];
  const [activeView, setActiveView] = useQueryTabState<AuditView>(AUDIT_VIEW_KEYS, 'logs');

  return (
    <div className='space-y-6'>
      <AdminTabStrip
        aria-label='Audit views'
        items={tabItems}
        activeKey={activeView}
        onChange={setActiveView}
      />
      {activeView === 'permissions' && !hideAccess ? (
        <PermissionsPanel />
      ) : activeView === 'api-keys' && !hideAccess ? (
        <ApiKeysPanel />
      ) : activeView === 'users' && !hideAccess ? (
        <CognitoUsersPanel />
      ) : (
        <AuditLogsPanel auditableTables={AUDITABLE_AUDIT_LOG_TABLES} />
      )}
    </div>
  );
}
