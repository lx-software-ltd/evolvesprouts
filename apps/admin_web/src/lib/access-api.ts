import { adminApiRequest } from './api-admin-client';

import type { components } from '@/types/generated/admin-api.generated';

type Schemas = components['schemas'];

export type MeScopes = Schemas['MeScopesResponse'];
export type AccessScopeGrid = Schemas['AccessScopeGrid'];

export function getMeScopes(signal?: AbortSignal): Promise<MeScopes> {
  return adminApiRequest<MeScopes>({
    endpointPath: '/v1/admin/me/scopes',
    method: 'GET',
    signal,
  });
}

export function getAccessScopes(signal?: AbortSignal): Promise<AccessScopeGrid> {
  return adminApiRequest<AccessScopeGrid>({
    endpointPath: '/v1/admin/access-scopes',
    method: 'GET',
    signal,
  });
}

export function saveAccessScopes(
  grants: Record<string, { admin: boolean; manager: boolean; instructor: boolean; user: boolean }>,
  version: number
): Promise<AccessScopeGrid> {
  return adminApiRequest<AccessScopeGrid>({
    endpointPath: '/v1/admin/access-scopes',
    method: 'PUT',
    body: { grants, version },
  });
}
