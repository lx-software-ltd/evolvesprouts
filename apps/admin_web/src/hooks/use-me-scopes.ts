'use client';

import { useQuery } from '@tanstack/react-query';

import { getMeScopes } from '@/lib/access-api';
import { getAdminQueryClient } from '@/lib/admin-query-client';

export interface MeScopesState {
  loaded: boolean;
  failed: boolean;
  group: string;
  scopes: string[];
  access: boolean;
}

const EMPTY: MeScopesState = {
  loaded: false,
  failed: false,
  group: '',
  scopes: [],
  access: false,
};

export const ME_SCOPES_QUERY_KEY = ['me-scopes'] as const;

/** A scopes error denies the shell. A pending request keeps the current screens. */
export function useMeScopes(enabled: boolean): MeScopesState {
  const queryClient = getAdminQueryClient();
  const query = useQuery(
    {
      queryKey: ME_SCOPES_QUERY_KEY,
      queryFn: ({ signal }) => getMeScopes(signal),
      enabled,
      retry: false,
    },
    queryClient
  );

  if (!enabled || query.isPending) {
    return EMPTY;
  }
  if (query.isError || !query.data) {
    return { ...EMPTY, loaded: true, failed: true };
  }
  return {
    loaded: true,
    failed: false,
    group: query.data.group,
    scopes: query.data.scopes,
    access: query.data.access,
  };
}

export function invalidateMeScopes(): Promise<void> {
  return getAdminQueryClient().invalidateQueries({ queryKey: ME_SCOPES_QUERY_KEY });
}
