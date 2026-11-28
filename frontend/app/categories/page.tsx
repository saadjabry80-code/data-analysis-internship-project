"use client";

import { useState } from "react";
import { BarChart, Bubble, GroupedBar, HeatmapChart } from "@/components/charts/charts";
import { COLORS, SEQ_GOLD } from "@/components/charts/Plot";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Card, CardBody, CardHeader, Tabs } from "@/components/ui/primitives";
import { DataState, NoDataYet } from "@/components/ui/states";
import { MethodNote, PageHeader, SampleNote } from "@/components/widgets";
import { compact, pct, share } from "@/lib/format";
import type { Base, CategoryRow } from "@/lib/types";
import { useAnalytics } from "@/lib/useApi";

interface CategoriesResponse extends Base {
  categories: CategoryRow[];
  computed_with: string;
  matrix: { categories: string[]; metrics: string[]; z: number[][]; raw: number[][]; min_n: number };
  by_country: { countries: string[]; categories: string[]; counts: number[][]; shares: number[][] };
}

type Metric = "median_views" | "avg_views" | "avg_engagement" | "entries" | "avg_trending_days";
const METRICS: { value: Metric; label: string }[] = [
  { value: "median_views", label: "Median views" }, { value: "avg_views", label: "Mean views" },
  { value: "avg_engagement", label: "Engagement" }, { value: "entries", label: "Trending entries" },
  { value: "avg_trending_days", label: "Days trending" },
];

export default function CategoriesPage() {
  const { meta } = useFilters();
  const state = useAnalytics<CategoriesResponse>("/api/categories");
  const [metric, setMetric] = useState<Metric>("median_views");
  if (meta?.empty) return (<><PageHeader title="Category Analytics" /><NoDataYet /></>);

  return (
    <>
      <PageHeader title="Category & Genre Analytics" description="Which categories perform best — using each video's peak observed statistics so long-trending videos are not over-counted." />
      <FilterBar />
      <DataState state={state} height="h-[60vh]" empty={(d) => d.categories.length === 0}>
        {(d) => {
          const sorted = [...d.categories].sort((a, b) => (b[metric] ?? 0) - (a[metric] ?? 0));
          return (
            <>
              <SampleNote base={d} extra={<span>Aggregates computed with {d.computed_with}</span>} />
              <Card>
                <CardHeader title="Category ranking" subtitle="Switch the metric to re-rank"
                  action={<Tabs value={metric} onChange={setMetric} items={METRICS} />} />
                <CardBody>
                  <BarChart ariaLabel={`Categories ranked by ${metric}`} labels={sorted.map((c) => c.category_name)}
                    values={sorted.map((c) => c[metric])} valueFormat={metric === "avg_engagement" ? ".2f" : ",.0f"}
                    color={metric === "avg_engagement" ? COLORS.teal : metric === "avg_trending_days" ? COLORS.gold : COLORS.blue} />
                </CardBody>
              </Card>

              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <Card>
                  <CardHeader title="Performance matrix" subtitle={`Percentile rank (0–100) of each category per metric · categories with ≥ ${d.matrix.min_n} entries`} />
                  <CardBody>
                    <HeatmapChart ariaLabel="Category performance matrix" z={d.matrix.z} x={d.matrix.metrics} y={d.matrix.categories}
                      height={Math.max(300, d.matrix.categories.length * 30 + 80)} colorscale={SEQ_GOLD} zFormat=".0f" />
                  </CardBody>
                </Card>
                <Card>
                  <CardHeader title="Reach vs engagement" subtitle="Median views (log) vs mean engagement · bubble = trending entries" />
                  <CardBody>
                    <Bubble ariaLabel="Category reach versus engagement" logX xTitle="median views" yTitle="engagement %"
                      x={d.categories.map((c) => c.median_views ?? 0)} y={d.categories.map((c) => c.avg_engagement ?? 0)}
                      size={d.categories.map((c) => c.entries)} labels={d.categories.map((c) => c.category_name)} height={Math.max(300, d.matrix.categories.length * 30 + 80)} />
                  </CardBody>
                </Card>
              </div>

              <Card className="mt-4">
                <CardHeader title="Mean vs median views" subtitle="A large gap means a few viral videos dominate the mean" />
                <CardBody>
                  <GroupedBar ariaLabel="Mean versus median views per category" labels={d.categories.map((c) => c.category_name)} series={[
                    { name: "Mean", values: d.categories.map((c) => c.avg_views), color: COLORS.blue },
                    { name: "Median", values: d.categories.map((c) => c.median_views ?? 0), color: COLORS.gold },
                  ]} />
                </CardBody>
              </Card>

              <Card className="mt-4">
                <CardHeader title="Category popularity by country" subtitle="Share of each country's trending entries (rows sum to 100%) — normalised for different sample sizes" />
                <CardBody>
                  <HeatmapChart ariaLabel="Category share by country heatmap" z={d.by_country.shares} x={d.by_country.categories}
                    y={d.by_country.countries} zFormat=".1%" height={Math.max(260, d.by_country.countries.length * 34 + 110)} />
                </CardBody>
              </Card>

              <Card className="mt-4">
                <CardHeader title="All categories" subtitle="From the SQL aggregation layer (medians from pandas)" />
                <div className="overflow-x-auto px-2 pb-3">
                  <table className="data">
                    <thead><tr><th>#</th><th>Category</th><th className="text-right">Videos</th><th className="text-right">Entries</th>
                      <th className="text-right">Share</th><th className="text-right">Total views</th><th className="text-right">Mean views</th>
                      <th className="text-right">Median views</th><th className="text-right">Avg likes</th><th className="text-right">Avg comments</th>
                      <th className="text-right">Avg eng.</th><th className="text-right">Avg days</th></tr></thead>
                    <tbody>{d.categories.map((c) => (
                      <tr key={c.category_name}>
                        <td className="font-mono text-ink-faint">{c.rank_avg_views}</td><td className="text-ink">{c.category_name}</td>
                        <td className="text-right font-mono">{c.videos.toLocaleString()}</td>
                        <td className="text-right font-mono">{c.entries.toLocaleString()}</td>
                        <td className="text-right font-mono">{share(c.share_of_entries, 1)}</td>
                        <td className="text-right font-mono">{compact(c.total_views)}</td>
                        <td className="text-right font-mono">{compact(c.avg_views)}</td>
                        <td className="text-right font-mono">{compact(c.median_views)}</td>
                        <td className="text-right font-mono">{compact(c.avg_likes)}</td>
                        <td className="text-right font-mono">{compact(c.avg_comments)}</td>
                        <td className="text-right font-mono">{pct(c.avg_engagement)}</td>
                        <td className="text-right font-mono">{c.avg_trending_days?.toFixed(1) ?? "—"}</td>
                      </tr>))}
                    </tbody>
                  </table>
                </div>
              </Card>
              <div className="mt-3"><MethodNote>Categories come from each dataset’s category IDs mapped with YouTube’s videoCategories list
                (or a supplied category JSON) — none are hard-coded into the analysis. Videos without a category appear as “Unknown”.</MethodNote></div>
            </>
          );
        }}
      </DataState>
    </>
  );
}
