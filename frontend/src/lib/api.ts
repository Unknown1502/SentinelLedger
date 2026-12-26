"use client";

import { useCallback, useEffect, useState } from "react";

export class ApiFailure extends Error {
  constructor(message: string, readonly status: number, readonly requestId: string | null) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/sentinel/${path}`, { ...init, cache: "no-store" });
  const body = await response.json().catch(() => null);
  if (response.status === 401) window.location.assign("/login");
  if (!response.ok) {
    const error = body?.error;
    throw new ApiFailure(error?.message ?? `Request failed (${response.status}).`, response.status,
      error?.request_id ?? null);
  }
  return body as T;
}

export type Loaded<T> = { data: T | null; error: ApiFailure | null; loading: boolean; reload: () => void };

/** Fetch `path`, and again every `refreshMs` if given. Keeps the last good data when a refresh fails. */
export function useApi<T>(path: string | null, refreshMs?: number): Loaded<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiFailure | null>(null);
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    if (!path) return;
    let live = true;
    const run = () =>
      api<T>(path)
        .then((next) => {
          if (live) {
            setData(next);
            setError(null);
          }
        })
        .catch((e) => {
          if (live) setError(e instanceof ApiFailure ? e : new ApiFailure("The dashboard cannot be reached.", 0, null));
        })
        .finally(() => live && setLoading(false));
    run();
    const timer = refreshMs ? window.setInterval(run, refreshMs) : undefined;
    return () => {
      live = false;
      if (timer) window.clearInterval(timer);
    };
  }, [path, refreshMs, version]);

  return { data, error, loading, reload };
}
