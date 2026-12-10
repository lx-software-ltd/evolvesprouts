'use client';

import { useQuery } from '@tanstack/react-query';

import { getMeScopes } from '@/lib/access-api';
import { AdminApiError } from '@/lib/api-admin-client';
import { getAdminQueryClient } from '@/lib/admin-query-client';

export interface MeScopesState {
  loaded: boolean;
  failed: boolean;
  retryable: boolean;
  group: string;
  scopes: string[];
  access: boolean;
  reload: () => void;
}

const EMPTY: MeScopesState = {
  loaded: false,
  failed: false,
  retryable: false,
  group: '',
  scopes: [],
  access: false,
  reload: () => undefined,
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
      retry: 2,
      retryDelay: 0,
    },
    queryClient
  );
  const reload = () => {
    void query.refetch();
  };

  if (!enabled || (query.isPending && query.failureCount === 0)) {
    return EMPTY;
  }
  if (query.isError || !query.data) {
    const denied =
      query.error instanceof AdminApiError && query.error.statusCode < 500;
    return { ...EMPTY, loaded: true, failed: true, retryable: !denied, reload };
  }
  return {
    loaded: true,
    failed: false,
    retryable: false,
    group: query.data.group,
    scopes: query.data.scopes,
    access: query.data.access,
    reload,
  };
}

export function invalidateMeScopes(): Promise<void> {
  return getAdminQueryClient().invalidateQueries({ queryKey: ME_SCOPES_QUERY_KEY });
}
