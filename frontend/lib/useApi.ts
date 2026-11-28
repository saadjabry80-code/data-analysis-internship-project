"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiGet } from "./api";
import { useFilters } from "@/components/filters/FilterProvider";

export interface ApiState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

/** Fetch ``path`` with params; refetches when params, the global refresh key or ``reload`` change. */
export function useApi<T>(path: string | null, params?: Record<string, unknown>): ApiState<T> {
  const { refreshKey } = useFilters();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(!!path);
  const [nonce, setNonce] = useState(0);
  const key = JSON.stringify(params ?? {});
  const last = useRef<string>("");

  useEffect(() => {
    if (!path) { setLoading(false); return; }
    const ac = new AbortController();
    setLoading(true);
    setError(null);
    const sig = `${path}|${key}|${refreshKey}|${nonce}`;
    last.current = sig;
    apiGet<T>(path, JSON.parse(key), ac.signal)
      .then((d) => { if (last.current === sig) { setData(d); setLoading(false); } })
      .catch((e: Error) => {
        if (e.name === "AbortError") return;
        if (last.current === sig) { setError(e.message || "Request failed"); setLoading(false); }
      });
    return () => ac.abort();
  }, [path, key, refreshKey, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { data, error, loading, reload };
}

/** Shortcut: analytics endpoint with the global filters applied. */
export function useAnalytics<T>(path: string, extra?: Record<string, unknown>): ApiState<T> {
  const { query } = useFilters();
  return useApi<T>(path, { ...query, ...(extra ?? {}) });
}
