'use client';

import { useEffect, useState } from 'react';

import { getMeScopes } from '@/lib/access-api';
import { isAbortRequestError } from '@/lib/api-admin-client';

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

/** Fail open: a scopes outage keeps the current screens visible. */
export function useMeScopes(enabled: boolean): MeScopesState {
  const [state, setState] = useState<MeScopesState>(EMPTY);

  useEffect(() => {
    if (!enabled) {
      return;
    }
    const controller = new AbortController();
    getMeScopes(controller.signal)
      .then((payload) => {
        setState({
          loaded: true,
          failed: false,
          group: payload.group,
          scopes: payload.scopes,
          access: payload.access,
        });
      })
      .catch((caught: unknown) => {
        if (isAbortRequestError(caught)) {
          return;
        }
        setState({ ...EMPTY, loaded: true, failed: true });
      });
    return () => controller.abort();
  }, [enabled]);

  return state;
}
