"use client";

import Link from "next/link";
import { BarChart, BoxPlot } from "@/components/charts/charts";
import { COLORS, Plot, SERIES } from "@/components/charts/Plot";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Badge, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { DataState, NoDataYet } from "@/components/ui/states";
import { KpiCard, MethodNote, PageHeader, SampleNote } from "@/components/widgets";
import { compact, dateLabel, share } from "@/lib/format";
import type { Base } from "@/lib/types";
import { useAnalytics } from "@/lib/useApi";

interface DurationResponse extends Base {
  summary: { n: number; mean_observed_days: number; median_observed_days: number; p90_observed_days: number;
    max_observed_days: number; mean_continuity: number; share_single_day: number; share_censored: number };
  distribution: { days: number; count: number }[];
  by_category: { category_name: string; n: number; mean_days: number; median_days: number; mean_continuity: number }[];
  by_country: { country: string; n: number; mean_days: number; median_days: number; country_collection_days: number }[];
  box_by_category: { category: string; values: number[] }[];
  longest: { video_id: string; country: string; title: string; category_name: string; first_observed: string; last_observed: string;
    observed_days: number; snapshots: number; observed_span_days: number; collection_days_in_span: number; continuity: number;
    views_first: number; views_last: number; views_gain: number; left_censored: boolean; right_censored: boolean }[];
  timeline: { video_id: string; country: string; title: string; dates: string[]; views: number[] }[];
  method: string;
}

export default function DurationPage() {
  const { meta } = useFilters();
  const state = useAnalytics<DurationResponse>("/api/duration");
  if (meta?.empty) return (<><PageHeader title="Trending Duration" /><NoDataYet /></>);
  return (
    <>
      <PageHeader title="Trending Duration" description="How long videos stay on the trending chart — measured from snapshots, so durations are observed, not exact." />
      <FilterBar />
      <DataState state={state} height="h-[60vh]" empty={(d) => !d.summary?.n}>
        {(d) => (
          <>
            <SampleNote base={d} />
            <div className="mb-4"><MethodNote>
              <strong className="text-ink">Observed vs actual duration.</strong> {d.method} A video seen on 3 of 5 sampled days has 3 observed days and a
              5-day observed span; <em>continuity</em> is observed days ÷ days the country was sampled within that span. Videos already trending on the first
              collection day or still trending on the last are <em>censored</em> — their true duration is likely longer.
            </MethodNote></div>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <KpiCard label="Mean observed days" value={d.summary.mean_observed_days.toFixed(2)} sub={`median ${d.summary.median_observed_days} · n=${d.summary.n.toLocaleString()}`} accent="gold" />
              <KpiCard label="90th percentile" value={`${d.summary.p90_observed_days} d`} sub={`max ${d.summary.max_observed_days} days`} />
              <KpiCard label="Single-day appearances" value={share(d.summary.share_single_day)} sub="seen on exactly one snapshot" accent="violet" />
              <KpiCard label="Mean continuity" value={share(d.summary.mean_continuity)} sub={`${share(d.summary.share_censored)} censored at window edges`} accent="teal" />
            </div>
            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Duration distribution" subtitle="Video-country pairs by number of distinct days observed" />
                <CardBody>
                  <Plot ariaLabel="Trending duration distribution" height={300} data={[{ type: "bar", x: d.distribution.map((x) => x.days),
                    y: d.distribution.map((x) => x.count), marker: { color: COLORS.violet }, hovertemplate: "%{x} days: %{y:,} videos<extra></extra>" }]}
                    layout={{ xaxis: { title: "observed days", dtick: 1 }, yaxis: { title: "video-country pairs" }, bargap: 0.15 }} />
                </CardBody></Card>
              <Card><CardHeader title="Duration by category" subtitle="Spread of observed days (categories with ≥ 5 videos)" />
                <CardBody><BoxPlot ariaLabel="Observed days by category box plot" groups={d.box_by_category.map((b) => ({ name: b.category, values: b.values }))} yTitle="observed days" height={300} /></CardBody></Card>
            </div>
            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Average duration by category" />
                <CardBody><BarChart ariaLabel="Average observed days by category" labels={d.by_category.map((c) => `${c.category_name} (n=${c.n})`)}
                  values={d.by_category.map((c) => c.mean_days)} valueFormat=".2f" color={COLORS.gold} xTitle="mean observed days" /></CardBody></Card>
              <Card><CardHeader title="Duration by country" subtitle="Countries sampled on different numbers of days — shown in labels" />
                <CardBody><BarChart ariaLabel="Average observed days by country" labels={d.by_country.map((c) => `${c.country} (n=${c.n}, ${c.country_collection_days}d sampled)`)}
                  values={d.by_country.map((c) => c.mean_days)} valueFormat=".2f" xTitle="mean observed days" /></CardBody></Card>
            </div>
            <Card className="mt-4">
              <CardHeader title="Trending appearance timeline" subtitle="Each dot is a snapshot in which the video appeared (longest-observed videos)" />
              <CardBody>
                <Plot ariaLabel="Trending appearance timeline" height={Math.max(260, d.timeline.length * 30 + 60)}
                  data={d.timeline.map((t, i) => ({ type: "scatter", mode: "lines+markers", name: t.title.slice(0, 40),
                    x: t.dates, y: t.dates.map(() => `${t.title.slice(0, 32)}… · ${t.country}`),
                    marker: { size: 8, color: SERIES[i % SERIES.length] }, line: { width: 1, color: "#2e323d" },
                    customdata: t.views, hovertemplate: "%{x}<br>views %{customdata:,}<extra></extra>" }))}
                  layout={{ showlegend: false, yaxis: { autorange: "reversed", type: "category" }, margin: { l: 260, r: 16, t: 8, b: 40 } }} />
              </CardBody>
            </Card>
            <Card className="mt-4">
              <CardHeader title="Longest observed trending videos" />
              <div className="overflow-x-auto px-2 pb-3">
                <table className="data">
                  <thead><tr><th>Video</th><th>Country</th><th>Category</th><th>First seen</th><th>Last seen</th>
                    <th className="text-right">Observed days</th><th className="text-right">Span</th><th className="text-right">Continuity</th>
                    <th className="text-right">Views gained</th><th>Censoring</th></tr></thead>
                  <tbody>{d.longest.map((r) => (
                    <tr key={`${r.video_id}-${r.country}`}>
                      <td className="max-w-[320px]"><Link href={`/videos/${encodeURIComponent(r.video_id)}`} className="line-clamp-1 text-ink hover:text-electric">{r.title}</Link></td>
                      <td>{r.country}</td><td>{r.category_name}</td>
                      <td className="whitespace-nowrap">{dateLabel(r.first_observed)}</td><td className="whitespace-nowrap">{dateLabel(r.last_observed)}</td>
                      <td className="text-right font-mono text-ink">{r.observed_days}</td>
                      <td className="text-right font-mono">{r.observed_span_days}d</td>
                      <td className="text-right font-mono">{share(r.continuity)}</td>
                      <td className="text-right font-mono">{compact(r.views_gain)}</td>
                      <td>{r.left_censored && <Badge tone="gold">before window</Badge>} {r.right_censored && <Badge tone="gold">still trending</Badge>}</td>
                    </tr>))}
                  </tbody>
                </table>
              </div>
            </Card>
          </>
        )}
      </DataState>
    </>
  );
}
