'use client';

import { useEffect, useState } from 'react';

import { StatusBanner } from '@/components/status-banner';
import {
  AdminDataTable,
  AdminDataTableBody,
  AdminDataTableCell,
  AdminDataTableHead,
  AdminDataTableHeadCell,
} from '@/components/ui/admin-data-table';
import { Button } from '@/components/ui/button';
import { toErrorMessage } from '@/hooks/hook-errors';
import { invalidateMeScopes } from '@/hooks/use-me-scopes';
import { getAccessScopes, saveAccessScopes } from '@/lib/access-api';
import { AdminApiError } from '@/lib/api-admin-client';
import { applyGrantToggle, type EditableGroup, type GrantCell } from '@/lib/access-grants';

const GROUPS: { key: EditableGroup | 'admin'; label: string }[] = [
  { key: 'admin', label: 'Admin' },
  { key: 'manager', label: 'Manager' },
  { key: 'instructor', label: 'Instructor' },
  { key: 'user', label: 'User' },
];

type Row = {
  key: string;
  label: string;
  description: string;
  door: string;
  grants: GrantCell;
};

export function PermissionsPanel({
  readOnly = false,
  onDirtyChange,
}: {
  readOnly?: boolean;
  onDirtyChange?: (dirty: boolean) => void;
}) {
  const [rows, setRows] = useState<Row[]>([]);
  const [version, setVersion] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [loadId, setLoadId] = useState(0);

  useEffect(() => {
    onDirtyChange?.(dirty);
  }, [dirty, onDirtyChange]);

  useEffect(() => {
    if (!dirty) {
      return;
    }
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  useEffect(() => {
    const controller = new AbortController();
    getAccessScopes(controller.signal)
      .then((payload) => {
        setVersion(payload.version ?? 0);
        setRows(
          payload.scopes.map((row) => ({
            key: row.key,
            label: row.label,
            description: row.description,
            door: row.door,
            grants: { ...row.grants },
          }))
        );
        setDirty(false);
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        setError(toErrorMessage(caught, 'Failed to load permissions.', { honorBackendMessage: true }));
      });
    return () => controller.abort();
  }, [loadId]);

  const grants = Object.fromEntries(rows.map((row) => [row.key, row.grants]));

  const toggle = (key: string, group: EditableGroup, next: boolean) => {
    const updated = applyGrantToggle(grants, key, group, next);
    setDirty(true);
    setRows((current) => current.map((row) => ({ ...row, grants: updated[row.key] ?? row.grants })));
  };

  const save = async () => {
    setIsSaving(true);
    setError('');
    try {
      const payload = await saveAccessScopes(
        Object.fromEntries(
          rows.map((row) => [
            row.key,
            {
              admin: true,
              manager: row.grants.manager,
              instructor: row.grants.instructor,
              user: row.grants.user,
            },
          ])
        ),
        version
      );
      setDirty(false);
      setVersion(payload.version ?? version);
      setRows(
        payload.scopes.map((row) => ({
          key: row.key,
          label: row.label,
          description: row.description,
          door: row.door,
          grants: { ...row.grants },
        }))
      );
      await invalidateMeScopes();
    } catch (caught) {
      if (caught instanceof AdminApiError && caught.statusCode === 409) {
        setError('The grid changed. Reloaded the latest version.');
        setLoadId((current) => current + 1);
        return;
      }
      setError(toErrorMessage(caught, 'Save failed.', { honorBackendMessage: true }));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className='space-y-4'>
      {error ? (
        <StatusBanner variant='error' title='Permissions'>
          {error}
        </StatusBanner>
      ) : null}
      {dirty ? (
        <StatusBanner variant='info' title='Unsaved changes'>
          Save permissions before leaving this page.
        </StatusBanner>
      ) : null}
      <div className='flex justify-end'>
        <Button
          type='button'
          variant='primary'
          loading={isSaving}
          disabled={readOnly || rows.length === 0}
          onClick={() => void save()}
        >
          Save permissions
        </Button>
      </div>
      <AdminDataTable tableClassName='min-w-full text-sm'>
        <AdminDataTableHead>
          <tr>
            <AdminDataTableHeadCell>Scope</AdminDataTableHeadCell>
            <AdminDataTableHeadCell>Door</AdminDataTableHeadCell>
            {GROUPS.map((group) => (
              <AdminDataTableHeadCell key={group.key}>{group.label}</AdminDataTableHeadCell>
            ))}
          </tr>
        </AdminDataTableHead>
        <AdminDataTableBody>
          {rows.map((row) => (
            <tr key={row.key}>
              <AdminDataTableCell>
                <div className='font-medium text-slate-900'>{row.label}</div>
                <div className='text-slate-500'>{row.description}</div>
              </AdminDataTableCell>
              <AdminDataTableCell>{row.door}</AdminDataTableCell>
              {GROUPS.map((group) => {
                const checked = group.key === 'admin' ? true : row.grants[group.key];
                return (
                  <AdminDataTableCell key={group.key}>
                    <input
                      type='checkbox'
                      aria-label={`${row.label} ${group.label}`}
                      checked={checked}
                      disabled={readOnly || group.key === 'admin'}
                      onChange={(event) => {
                        if (group.key === 'admin') {
                          return;
                        }
                        toggle(row.key, group.key, event.target.checked);
                      }}
                    />
                  </AdminDataTableCell>
                );
              })}
            </tr>
          ))}
        </AdminDataTableBody>
      </AdminDataTable>
    </div>
  );
}
