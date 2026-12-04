import { useEffect, useState } from "react";

import { ApiError, getJson, type Params } from "./api";

export type ApiState<T> = { data?: T; error?: ApiError; loading: boolean };

/** Fetch a route; refetches when the path or params change. `path: null` skips the call. */
export function useApi<T>(path: string | null, params: Params = {}): ApiState<T> {
  const [state, setState] = useState<ApiState<T>>({ loading: path !== null });
  const key = JSON.stringify(params);

  useEffect(() => {
    if (path === null) return;
    const controller = new AbortController();
    setState((s) => ({ data: s.data, loading: true }));
    getJson<T>(path, JSON.parse(key) as Params, controller.signal)
      .then((data) => setState({ data, loading: false }))
      .catch((e: unknown) => {
        if (controller.signal.aborted) return;
        const error = e instanceof ApiError ? e : new ApiError(0, String(e));
        setState({ error, loading: false });
      });
    return () => controller.abort();
  }, [path, key]);

  return state;
}
