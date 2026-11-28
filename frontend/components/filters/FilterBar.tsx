"use client";

import { SlidersHorizontal, X } from "lucide-react";
import { useState } from "react";
import { Button, Input, MultiSelect } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import { useFilters } from "./FilterProvider";

const SENTIMENT_OPTIONS = ["positive", "neutral", "negative", "unsupported"].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }));
const SOURCE_LABELS: Record<string, string> = { upload: "Uploaded", kaggle: "Kaggle", api: "Live API", demo: "Demo (synthetic)" };

export type FilterKey = "country" | "category" | "date" | "sentiment" | "source" | "min_views" | "min_engagement";
const ALL: FilterKey[] = ["country", "category", "date", "sentiment", "source", "min_views", "min_engagement"];

export function FilterBar({ show = ALL, className }: { show?: FilterKey[]; className?: string }) {
  const { filters, patch, reset, activeCount, meta } = useFilters();
  const [open, setOpen] = useState(false);
  const countryOpts = (meta?.countries ?? []).map((c) => ({ value: c.code, label: `${c.name} (${c.code})`, hint: `${c.videos}` }));
  const catOpts = (meta?.categories ?? []).map((c) => ({ value: c.name, label: c.name, hint: `${c.videos}` }));
  const srcOpts = (meta?.sources ?? []).map((s) => ({ value: s.source_type, label: SOURCE_LABELS[s.source_type] ?? s.source_type }));
  const has = (k: FilterKey) => show.includes(k);

  return (
    <section aria-label="Filters" className={cn("mb-5", className)}>
      <div className="flex items-center gap-2 lg:hidden">
        <Button variant="outline" size="sm" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
          <SlidersHorizontal className="h-3.5 w-3.5" />Filters{activeCount ? ` (${activeCount})` : ""}
        </Button>
        {activeCount > 0 && <Button variant="ghost" size="sm" onClick={reset}>Reset</Button>}
      </div>
      <div className={cn("mt-3 grid gap-2 sm:grid-cols-2 lg:mt-0 lg:grid lg:grid-cols-4 xl:grid-cols-8", open ? "grid" : "hidden lg:grid")}>
        {has("country") && <MultiSelect testId="filter-country" label="Country" options={countryOpts} value={filters.country} onChange={(v) => patch({ country: v })} />}
        {has("category") && <MultiSelect testId="filter-category" label="Category" options={catOpts} value={filters.category} onChange={(v) => patch({ category: v })} />}
        {has("date") && (
          <>
            <Input type="date" aria-label="From date" value={filters.date_from} min={meta?.date_range.start ?? undefined}
              max={meta?.date_range.end ?? undefined} onChange={(e) => patch({ date_from: e.target.value })} />
            <Input type="date" aria-label="To date" value={filters.date_to} min={meta?.date_range.start ?? undefined}
              max={meta?.date_range.end ?? undefined} onChange={(e) => patch({ date_to: e.target.value })} />
          </>
        )}
        {has("sentiment") && <MultiSelect testId="filter-sentiment" label="Sentiment" options={SENTIMENT_OPTIONS} value={filters.sentiment} onChange={(v) => patch({ sentiment: v })} />}
        {has("source") && <MultiSelect testId="filter-source" label="Source" options={srcOpts} value={filters.source} onChange={(v) => patch({ source: v })} />}
        {has("min_views") && <Input type="number" min={0} step={1000} inputMode="numeric" aria-label="Minimum views" placeholder="Min views"
          value={filters.min_views} onChange={(e) => patch({ min_views: e.target.value })} />}
        {has("min_engagement") && (
          <div className="flex gap-2">
            <Input type="number" min={0} max={100} step={0.5} aria-label="Minimum engagement rate (%)" placeholder="Min eng. %"
              value={filters.min_engagement} onChange={(e) => patch({ min_engagement: e.target.value })} />
            {activeCount > 0 && (
              <Button variant="ghost" size="icon" onClick={reset} aria-label="Reset filters" title="Reset filters" className="hidden lg:inline-flex">
                <X className="h-4 w-4" />
              </Button>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
