"use client";

import { useMemo, useState } from "react";
import { BarChart, Choropleth, GroupedBar, HeatmapChart } from "@/components/charts/charts";
import { COLORS } from "@/components/charts/Plot";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Badge, Card, CardBody, CardHeader, MultiSelect, Select } from "@/components/ui/primitives";
import { DataState, NoDataYet } from "@/components/ui/states";
import { MethodNote, PageHeader, SampleNote } from "@/components/widgets";
import { SENTIMENT_COLORS, compact, duration, pct, share } from "@/lib/format";
import type { Base, RegionRow } from "@/lib/types";
import { useAnalytics } from "@/lib/useApi";

interface RegionsResponse extends Base {
  countries: RegionRow[];
  category_by_country: { countries: string[]; categories: string[]; shares: number[][]; counts: number[][] };
}

const MAP_METRICS = [
  { value: "median_views", label: "Median views", fmt: ",.0f" },
  { value: "median_engagement", label: "Median engagement %", fmt: ".2f" },
  { value: "videos", label: "Trending videos", fmt: ",.0f" },
  { value: "videos_per_collection_day", label: "Videos per collection day", fmt: ".1f" },
  { value: "avg_observed_days", label: "Avg observed days", fmt: ".2f" },
  { value: "positive_share", label: "Positive title share", fmt: ".1%" },
] as const;
type MapMetric = (typeof MAP_METRICS)[number]["value"];

export default function RegionsPage() {
  const { meta } = useFilters();
  const state = useAnalytics<RegionsResponse>("/api/regions");
  const [metric, setMetric] = useState<MapMetric>("median_views");
  const [compare, setCompare] = useState<string[]>([]);
  if (meta?.empty) return (<><PageHeader title="Regional Comparison" /><NoDataYet /></>);
  const m = MAP_METRICS.find((x) => x.value === metric)!;

  return (
    <>
      <PageHeader title="Regional Comparison" description="Compare countries using medians and shares, with the sample size beside every number." />
      <FilterBar show={["category", "date", "sentiment", "source", "min_views", "min_engagement", "country"]} />
      <DataState state={state} height="h-[60vh]" empty={(d) => d.countries.length === 0}>
        {(d) => (
          <RegionsBody d={d} metric={metric} setMetric={setMetric} m={m} compare={compare} setCompare={setCompare} />
        )}
      </DataState>
    </>
  );
}

function RegionsBody({ d, metric, setMetric, m, compare, setCompare }: {
  d: RegionsResponse; metric: MapMetric; setMetric: (v: MapMetric) => void; m: (typeof MAP_METRICS)[number];
  compare: string[]; setCompare: (v: string[]) => void;
}) {
  const val = (r: RegionRow) => (r[metric] as number | null) ?? 0;
  const sorted = [...d.countries].sort((a, b) => val(b) - val(a));
  const selected = useMemo(() => {
    const pick = compare.length ? compare : d.countries.slice(0, 4).map((c) => c.country);
    return d.countries.filter((c) => pick.includes(c.country));
  }, [compare, d.countries]);

  return (
    <>
      <SampleNote base={d} />
      <div className="grid gap-4 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader title="World map" subtitle="Countries without data are grey"
            action={<div className="w-56"><Select aria-label="Map metric" value={metric} onChange={(e) => setMetric(e.target.value as MapMetric)}>
              {MAP_METRICS.map((x) => <option key={x.value} value={x.value}>{x.label}</option>)}</Select></div>} />
          <CardBody>
            <Choropleth ariaLabel={`${m.label} by country map`} title={m.label} format={m.fmt} height={360}
              iso3={d.countries.filter((c) => c.iso3).map((c) => c.iso3!)} values={d.countries.filter((c) => c.iso3).map(val)}
              names={d.countries.filter((c) => c.iso3).map((c) => `${c.name} (n=${c.videos})`)} />
          </CardBody>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title={`Countries by ${m.label.toLowerCase()}`} />
          <CardBody>
            <BarChart ariaLabel={`Countries ranked by ${m.label}`} labels={sorted.map((c) => `${c.name} (n=${c.videos})`)}
              values={sorted.map(val)} valueFormat={m.fmt} color={COLORS.gold} height={360} />
          </CardBody>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Side-by-side comparison" subtitle="Pick up to 6 countries"
          action={<div className="w-72"><MultiSelect label="Countries" value={compare} onChange={(v) => setCompare(v.slice(0, 6))}
            options={d.countries.map((c) => ({ value: c.country, label: c.name, hint: `${c.videos}` }))} placeholder="Top 4" /></div>} />
        <div className="overflow-x-auto px-2 pb-3">
          <table className="data">
            <thead><tr><th>Metric</th>{selected.map((c) => <th key={c.country} className="text-right">{c.name}</th>)}</tr></thead>
            <tbody>
              {([
                ["Trending videos (n)", (c: RegionRow) => c.videos.toLocaleString()],
                ["Collection days", (c: RegionRow) => c.collection_days.toLocaleString()],
                ["Videos per collection day", (c: RegionRow) => c.videos_per_collection_day.toFixed(1)],
                ["Median peak views", (c: RegionRow) => compact(c.median_views)],
                ["Mean peak views", (c: RegionRow) => compact(c.avg_views)],
                ["Median engagement", (c: RegionRow) => pct(c.median_engagement)],
                ["Most popular category", (c: RegionRow) => `${c.top_category ?? "—"} (${share(c.top_category_share)})`],
                ["Positive / neutral / negative", (c: RegionRow) => `${share(c.positive_share)} / ${share(c.neutral_share)} / ${share(c.negative_share)}`],
                ["Avg video duration", (c: RegionRow) => duration(c.avg_duration_seconds)],
                ["Peak publish hour (UTC)", (c: RegionRow) => (c.peak_publish_hour_utc != null ? `${c.peak_publish_hour_utc}:00` : "—")],
                ["Avg observed trending days", (c: RegionRow) => c.avg_observed_days?.toFixed(2) ?? "—"],
              ] as [string, (c: RegionRow) => string][]).map(([label, fn]) => (
                <tr key={label}><td className="text-ink">{label}</td>{selected.map((c) => <td key={c.country} className="text-right font-mono">{fn(c)}</td>)}</tr>
              ))}
              <tr><td className="text-ink">Top keywords</td>{selected.map((c) => (
                <td key={c.country} className="text-right"><div className="flex flex-wrap justify-end gap-1">{c.top_keywords.map((k) => <Badge key={k}>{k}</Badge>)}</div></td>))}</tr>
            </tbody>
          </table>
        </div>
      </Card>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader title="Country × category" subtitle="Share of each country’s trending videos (rows sum to 100%)" />
          <CardBody>
            <HeatmapChart ariaLabel="Country versus category heatmap" z={d.category_by_country.shares} x={d.category_by_country.categories}
              y={d.category_by_country.countries} zFormat=".1%" height={Math.max(280, d.category_by_country.countries.length * 34 + 110)} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Regional sentiment" subtitle="Share of titles per sentiment, all analysed titles" />
          <CardBody>
            <GroupedBar ariaLabel="Regional sentiment comparison" horizontal stacked percent labels={d.countries.map((c) => `${c.name} (n=${c.videos})`)} series={[
              { name: "positive", values: d.countries.map((c) => c.positive_share), color: SENTIMENT_COLORS.positive },
              { name: "neutral", values: d.countries.map((c) => c.neutral_share), color: SENTIMENT_COLORS.neutral },
              { name: "negative", values: d.countries.map((c) => c.negative_share), color: SENTIMENT_COLORS.negative },
            ]} />
          </CardBody>
        </Card>
      </div>
      <div className="mt-3"><MethodNote>Countries rarely have equal sample sizes or collection calendars. Use medians, shares and
        “per collection day” rates for comparison rather than raw totals. Sentiment shares include titles marked <em>unsupported</em> in the denominator.</MethodNote></div>
    </>
  );
}
