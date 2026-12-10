'use client';

import { useEffect, useState } from 'react';

import { StatusBanner } from '@/components/status-banner';
import { toErrorMessage } from '@/hooks/hook-errors';
import { getAccessScopes, saveAccessScopes } from '@/lib/access-api';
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
  grants: GrantCell;
};

export function PermissionsPanel({ readOnly = false }: { readOnly?: boolean }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [version, setVersion] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState('');
  const [isSaving, setIsSaving] = useState(false);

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
        setVersion(payload.version);
        setRows(
          payload.scopes.map((row) => ({
            key: row.key,
            label: row.label,
            description: row.description,
            grants: { ...row.grants },
          }))
        );
      })
      .catch((caught: unknown) => {
        setError(toErrorMessage(caught, 'Failed to load permissions.', { honorBackendMessage: true }));
      });
    return () => controller.abort();
  }, []);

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
      setVersion(payload.version);
      setRows(
        payload.scopes.map((row) => ({
          key: row.key,
          label: row.label,
          description: row.description,
          grants: { ...row.grants },
        }))
      );
    } catch (caught) {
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
      <div className='flex justify-end'>
        <button
          type='button'
          className='rounded-md bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-60'
          disabled={readOnly || isSaving || rows.length === 0}
          onClick={() => void save()}
        >
          {isSaving ? 'Saving…' : 'Save permissions'}
        </button>
      </div>
      <div className='overflow-x-auto rounded-lg border border-slate-200'>
        <table className='min-w-full text-sm'>
          <thead className='bg-slate-50 text-left text-slate-600'>
            <tr>
              <th className='px-3 py-2 font-medium'>Scope</th>
              {GROUPS.map((group) => (
                <th key={group.key} className='px-3 py-2 font-medium'>
                  {group.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key} className='border-t border-slate-100'>
                <td className='px-3 py-2'>
                  <div className='font-medium text-slate-900'>{row.label}</div>
                  <div className='text-slate-500'>{row.description}</div>
                </td>
                {GROUPS.map((group) => {
                  const checked = group.key === 'admin' ? true : row.grants[group.key];
                  return (
                    <td key={group.key} className='px-3 py-2'>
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
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
