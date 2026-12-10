import { adminApiRequest } from './api-admin-client';
import { isRecord } from './type-guards';

import type { components } from '@/types/generated/admin-api.generated';

type ApiSchemas = components['schemas'];

export type AdminApiKeySummary = ApiSchemas['ApiKeySummary'];
export type AdminApiKeyCreated = ApiSchemas['ApiKeyCreatedResponse'];
export type CreateAdminApiKeyRequest = ApiSchemas['CreateApiKeyRequest'];

export async function listAdminApiKeys(signal?: AbortSignal): Promise<AdminApiKeySummary[]> {
  const payload = await adminApiRequest<ApiSchemas['ApiKeyListResponse']>({
    endpointPath: '/v1/admin/api-keys',
    method: 'GET',
    signal,
  });
  return Array.isArray(payload.items) ? payload.items : [];
}

export async function createAdminApiKey(
  body: CreateAdminApiKeyRequest
): Promise<AdminApiKeyCreated> {
  const payload = await adminApiRequest<AdminApiKeyCreated>({
    endpointPath: '/v1/admin/api-keys',
    method: 'POST',
    body,
    expectedSuccessStatuses: [201],
  });
  return payload;
}

export async function updateAdminApiKeyGroup(
  id: string,
  group: AdminApiKeySummary['scope'],
  confirmMoneyChange = false
): Promise<AdminApiKeySummary> {
  return adminApiRequest<AdminApiKeySummary>({
    endpointPath: `/v1/admin/api-keys/${encodeURIComponent(id)}`,
    method: 'PATCH',
    body: { group, confirm_money_change: confirmMoneyChange },
  });
}

export async function revokeAdminApiKey(id: string): Promise<AdminApiKeySummary> {
  const payload = await adminApiRequest<AdminApiKeySummary>({
    endpointPath: `/v1/admin/api-keys/${encodeURIComponent(id)}`,
    method: 'DELETE',
  });
  return payload;
}
