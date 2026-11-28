"use client";

import { BarChart, HeatmapChart, LineChart, PublishHeatmap } from "@/components/charts/charts";
import { COLORS, SEQ_GOLD } from "@/components/charts/Plot";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Card, CardBody, CardHeader, Select } from "@/components/ui/primitives";
import { DataState, NoDataYet } from "@/components/ui/states";
import { MethodNote, PageHeader, SampleNote } from "@/components/widgets";
import { SENTIMENT_COLORS } from "@/lib/format";
import type { Base, Heatmap } from "@/lib/types";
import { useAnalytics } from "@/lib/useApi";

interface TimeResponse extends Base {
  daily: { date: string; videos: number; avg_views: number; avg_engagement: number; videos_7d: number; avg_views_7d: number; avg_engagement_7d: number }[];
  weekday: { weekday: string; snapshots: number; dates: number; per_collection_day: number }[];
  monthly: { month: string; videos: number; snapshots: number; avg_views: number; collection_days: number }[];
  category_monthly: { months: string[]; series: { category: string; shares: number[] }[] };
  sentiment_monthly: { month: string; positive?: number; neutral?: number; negative?: number }[];
  publish_heatmap: Heatmap;
  trending_heatmap: { weeks: number[]; weekdays: string[]; z: number[][] };
}

const ZONES = ["UTC", "America/Los_Angeles", "America/New_York", "Europe/London", "Europe/Berlin", "Asia/Kolkata", "Asia/Tokyo", "Asia/Seoul", "Australia/Sydney"];

export default function TimePage() {
  const { meta, timezone, setTimezone } = useFilters();
  const state = useAnalytics<TimeResponse>("/api/time", { tz: timezone });
  if (meta?.empty) return (<><PageHeader title="Time Analytics" /><NoDataYet /></>);
  return (
    <>
      <PageHeader title="Time-Series Analytics" description="Daily, weekly and seasonal patterns in trending volume, views, categories and sentiment."
        actions={<div className="w-56"><Select aria-label="Time zone for hour-of-day charts" value={timezone} onChange={(e) => setTimezone(e.target.value)}>
          {ZONES.map((z) => <option key={z} value={z}>TZ: {z}</option>)}</Select></div>} />
      <FilterBar />
      <DataState state={state} height="h-[60vh]" empty={(d) => d.daily.length === 0}>
        {(d) => (
          <>
            <SampleNote base={d} />
            <div className="grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Trending volume" subtitle="Unique trending videos per day with 7-day rolling average" />
                <CardBody><LineChart ariaLabel="Daily trending volume" x={d.daily.map((x) => x.date)} series={[
                  { name: "Daily", y: d.daily.map((x) => x.videos), color: "#3a4050", width: 1.2 },
                  { name: "7-day avg", y: d.daily.map((x) => x.videos_7d), color: COLORS.blue }]} /></CardBody></Card>
              <Card><CardHeader title="Views over time" subtitle="Mean snapshot views per day (7-day rolling)" />
                <CardBody><LineChart ariaLabel="Average views over time" x={d.daily.map((x) => x.date)} series={[
                  { name: "Avg views", y: d.daily.map((x) => x.avg_views), color: "#3a4050", width: 1.2 },
                  { name: "7-day avg", y: d.daily.map((x) => x.avg_views_7d), color: COLORS.gold }]} /></CardBody></Card>
            </div>
            <div className="mt-4 grid gap-4 xl:grid-cols-3">
              <Card><CardHeader title="Trending entries by weekday" subtitle="Per collection day — corrects for uneven sampling" />
                <CardBody><BarChart horizontal={false} ariaLabel="Trending entries per weekday" labels={d.weekday.map((w) => w.weekday)}
                  values={d.weekday.map((w) => w.per_collection_day)} valueFormat=".1f" color={COLORS.violet} /></CardBody></Card>
              <Card className="xl:col-span-2"><CardHeader title="Publishing hours" subtitle={`When trending videos were published (${d.publish_heatmap.tz}) · n=${d.publish_heatmap.n.toLocaleString()}`} />
                <CardBody><PublishHeatmap hm={d.publish_heatmap} /></CardBody></Card>
            </div>
            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Category popularity over time" subtitle="Monthly share of new trending entries (top categories)" />
                <CardBody><LineChart ariaLabel="Category share over time" x={d.category_monthly.months}
                  series={d.category_monthly.series.map((s) => ({ name: s.category, y: s.shares }))} /></CardBody></Card>
              <Card><CardHeader title="Sentiment over time" subtitle="Monthly share of classified titles" />
                <CardBody><LineChart ariaLabel="Sentiment share over time" x={d.sentiment_monthly.map((m) => m.month)} series={
                  (["positive", "neutral", "negative"] as const).map((l) => ({ name: l, color: SENTIMENT_COLORS[l], y: d.sentiment_monthly.map((m) => m[l] ?? 0) }))} /></CardBody></Card>
            </div>
            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Trending calendar" subtitle="Snapshots per day · ISO week × weekday" />
                <CardBody><HeatmapChart ariaLabel="Trending calendar heatmap" z={d.trending_heatmap.z} x={d.trending_heatmap.weekdays}
                  y={d.trending_heatmap.weeks.map((w) => `W${w}`)} colorscale={SEQ_GOLD} height={Math.max(240, d.trending_heatmap.weeks.length * 22 + 60)} /></CardBody></Card>
              <Card><CardHeader title="Monthly summary" />
                <div className="overflow-x-auto px-2 pb-3"><table className="data">
                  <thead><tr><th>Month</th><th className="text-right">Videos</th><th className="text-right">Snapshots</th><th className="text-right">Collection days</th><th className="text-right">Avg views</th></tr></thead>
                  <tbody>{d.monthly.map((m) => (<tr key={m.month}><td className="text-ink">{m.month}</td><td className="text-right font-mono">{m.videos.toLocaleString()}</td>
                    <td className="text-right font-mono">{m.snapshots.toLocaleString()}</td><td className="text-right font-mono">{m.collection_days}</td>
                    <td className="text-right font-mono">{Math.round(m.avg_views).toLocaleString()}</td></tr>))}</tbody></table></div></Card>
            </div>
            <div className="mt-3"><MethodNote>Trending dates are calendar dates as recorded by each dataset. Publish times are parsed as UTC and converted to the
              selected time zone for hour-of-day charts. Seasonal conclusions need at least a full year of snapshots.</MethodNote></div>
          </>
        )}
      </DataState>
    </>
  );
}
