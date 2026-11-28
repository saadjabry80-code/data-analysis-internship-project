"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { apiGet } from "@/lib/api";
import { readLocal, writeLocal } from "@/lib/utils";
import type { Meta } from "@/lib/types";

export interface FilterState {
  country: string[];
  category: string[];
  date_from: string;
  date_to: string;
  sentiment: string[];
  source: string[];
  min_views: string;
  min_engagement: string;
}

export const EMPTY_FILTERS: FilterState = {
  country: [], category: [], date_from: "", date_to: "", sentiment: [], source: [], min_views: "", min_engagement: "",
};

interface Ctx {
  filters: FilterState;
  setFilters: (f: FilterState) => void;
  patch: (p: Partial<FilterState>) => void;
  reset: () => void;
  query: Record<string, string | string[]>;
  activeCount: number;
  meta: Meta | null;
  metaError: string | null;
  refreshKey: number;
  refresh: () => void;
  timezone: string;
  setTimezone: (tz: string) => void;
}

const FilterContext = createContext<Ctx | null>(null);

export function toQuery(f: FilterState): Record<string, string | string[]> {
  const q: Record<string, string | string[]> = {};
  if (f.country.length) q.country = f.country;
  if (f.category.length) q.category = f.category;
  if (f.sentiment.length) q.sentiment = f.sentiment;
  if (f.source.length) q.source = f.source;
  if (f.date_from) q.date_from = f.date_from;
  if (f.date_to) q.date_to = f.date_to;
  if (f.min_views && Number(f.min_views) >= 0) q.min_views = f.min_views;
  if (f.min_engagement && Number(f.min_engagement) >= 0) q.min_engagement = f.min_engagement;
  return q;
}

export function FilterProvider({ children }: { children: ReactNode }) {
  const [filters, setFiltersState] = useState<FilterState>(EMPTY_FILTERS);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [timezone, setTz] = useState("UTC");

  useEffect(() => {
    setFiltersState({ ...EMPTY_FILTERS, ...readLocal<Partial<FilterState>>("trendlens.filters", {}) });
    setTz(readLocal("trendlens.tz", "UTC"));
  }, []);

  useEffect(() => {
    const ac = new AbortController();
    apiGet<Meta>("/api/meta", undefined, ac.signal)
      .then((m) => { setMeta(m); setMetaError(null); })
      .catch((e) => { if (e.name !== "AbortError") setMetaError(e.message); });
    return () => ac.abort();
  }, [refreshKey]);

  const setFilters = useCallback((f: FilterState) => {
    setFiltersState(f);
    writeLocal("trendlens.filters", f);
  }, []);
  const patch = useCallback((p: Partial<FilterState>) => {
    setFiltersState((prev) => {
      const next = { ...prev, ...p };
      writeLocal("trendlens.filters", next);
      return next;
    });
  }, []);
  const reset = useCallback(() => setFilters(EMPTY_FILTERS), [setFilters]);
  const refresh = useCallback(() => setRefreshKey((k) => k + 1), []);
  const setTimezone = useCallback((tz: string) => { setTz(tz); writeLocal("trendlens.tz", tz); }, []);

  const query = useMemo(() => toQuery(filters), [filters]);
  const activeCount = Object.keys(query).length;

  const value = useMemo(() => ({ filters, setFilters, patch, reset, query, activeCount, meta, metaError, refreshKey,
    refresh, timezone, setTimezone }),
  [filters, setFilters, patch, reset, query, activeCount, meta, metaError, refreshKey, refresh, timezone, setTimezone]);
  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>;
}

export function useFilters(): Ctx {
  const ctx = useContext(FilterContext);
  if (!ctx) throw new Error("useFilters must be used inside <FilterProvider>");
  return ctx;
}
