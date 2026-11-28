"use client";

import Link from "next/link";
import { Activity, BarChart2, Clock4, Eye, Globe2, MessageCircle, PlaySquare, ThumbsUp } from "lucide-react";
import { BarChart, Choropleth, Donut, Histogram, LineChart, PublishHeatmap } from "@/components/charts/charts";
import { COLORS } from "@/components/charts/Plot";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { DataState, LoadingBlock, NoDataYet } from "@/components/ui/states";
import { InsightCard, KpiCard, PageHeader, SampleNote, SentimentBadge } from "@/components/widgets";
import { compact, pct } from "@/lib/format";
import type { Insight, Overview } from "@/lib/types";
import { useAnalytics } from "@/lib/useApi";

export default function OverviewPage() {
  const { meta, timezone } = useFilters();
  const ov = useAnalytics<Overview>("/api/overview", { tz: timezone });
  const ins = useAnalytics<{ insights: Insight[]; executive_summary: string }>("/api/insights");

  if (meta?.empty) return (<><PageHeader title="Overview" /><NoDataYet /></>);

  return (
    <>
      <PageHeader title="Overview" description="Trending performance across countries, categories and time. All figures update with the filters." />
      <FilterBar />
      <DataState state={ov} height="h-[60vh]" empty={(d) => !!d.empty}>
        {(d) => (
          <>
            <SampleNote base={d} />
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <KpiCard label="Videos analyzed" value={compact(d.kpis.total_videos, 1)} sub={`${d.kpis.snapshots.toLocaleString()} snapshots`} icon={PlaySquare} />
              <KpiCard label="Total views" value={compact(d.kpis.total_views)} sub="sum of peak observed views per video" icon={Eye} accent="gold" />
              <KpiCard label="Avg views / video" value={compact(d.kpis.avg_views)} sub={`median ${compact(d.kpis.median_views)}`} icon={BarChart2} />
              <KpiCard label="Avg likes" value={compact(d.kpis.avg_likes)} icon={ThumbsUp} accent="violet" />
              <KpiCard label="Avg comments" value={compact(d.kpis.avg_comments)} icon={MessageCircle} accent="violet" />
              <KpiCard label="Avg engagement" value={pct(d.kpis.avg_engagement_rate)} sub={`median ${pct(d.kpis.median_engagement_rate)} · (likes+comments)/views`} icon={Activity} accent="teal" />
              <KpiCard label="Countries" value={String(d.kpis.countries)} sub={`${d.kpis.categories} categories`} icon={Globe2} />
              <KpiCard label="Avg trending duration" value={d.kpis.avg_observed_trending_days != null ? `${d.kpis.avg_observed_trending_days.toFixed(1)} d` : "—"} sub="observed snapshot days" icon={Clock4} accent="gold" />
            </div>

            <div className="mt-4 grid gap-4 xl:grid-cols-3">
              <Card className="xl:col-span-2">
                <CardHeader title="Trending videos over time" subtitle="Unique videos on the chart per day, with 7-day rolling average" />
                <CardBody>
                  <LineChart ariaLabel="Trending videos over time" x={d.trending_over_time.map((p) => p.date)} series={[
                    { name: "Daily", y: d.trending_over_time.map((p) => p.videos), color: "#3a4050", width: 1.2 },
                    { name: "7-day avg", y: d.trending_over_time.map((p) => p.videos_7d), color: COLORS.blue, width: 2.4 },
                  ]} />
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Title sentiment" subtitle="Share of video-country entries" />
                <CardBody>
                  <Donut ariaLabel="Sentiment distribution" labels={d.sentiment.map((s) => s.label)} values={d.sentiment.map((s) => s.count)} />
                </CardBody>
              </Card>
            </div>

            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card>
                <CardHeader title="Most popular categories" subtitle="Trending entries per category" />
                <CardBody>
                  {(() => { const byEntries = [...d.categories].sort((a, b) => b.entries - a.entries); return (
                    <BarChart ariaLabel="Trending entries by category" labels={byEntries.map((c) => c.category_name)}
                      values={byEntries.map((c) => c.entries)} xTitle="trending entries" />); })()}
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Views by country" subtitle="Median peak views — hover for sample sizes" />
                <CardBody>
                  <Choropleth ariaLabel="Median views by country map" title="Median views"
                    iso3={d.views_by_country.filter((c) => c.iso3).map((c) => c.iso3 as string)}
                    values={d.views_by_country.filter((c) => c.iso3).map((c) => c.median_views)}
                    names={d.views_by_country.filter((c) => c.iso3).map((c) => `${c.name} (n=${c.videos})`)} />
                </CardBody>
              </Card>
            </div>

            <Card className="mt-4">
              <CardHeader title="Top 10 trending videos" subtitle="Ranked by peak observed views"
                action={<Link href="/videos" className="text-xs text-electric hover:underline">View all</Link>} />
              <div className="overflow-x-auto px-2 pb-3">
                <table className="data">
                  <thead><tr><th>#</th><th>Video</th><th>Category</th><th className="text-right">Views</th><th className="text-right">Likes</th>
                    <th className="text-right">Engagement</th><th>Countries</th><th>Sentiment</th></tr></thead>
                  <tbody>
                    {d.top_videos.map((v, i) => (
                      <tr key={v.video_id}>
                        <td className="font-mono text-ink-faint">{i + 1}</td>
                        <td className="max-w-[360px]">
                          <Link href={`/videos/${encodeURIComponent(v.video_id)}`} className="flex items-center gap-3 hover:text-ink">
                            {v.thumbnail_url ? <img src={v.thumbnail_url} alt="" className="h-9 w-16 shrink-0 rounded object-cover" loading="lazy" />
                              : <div className="h-9 w-16 shrink-0 rounded bg-bg-hover" />}
                            <span className="line-clamp-2 text-ink">{v.title}</span>
                          </Link>
                        </td>
                        <td>{v.category_name}</td>
                        <td className="text-right font-mono tabular text-ink">{compact(v.views)}</td>
                        <td className="text-right font-mono tabular">{compact(v.likes)}</td>
                        <td className="text-right font-mono tabular">{pct(v.engagement_rate)}</td>
                        <td>{(v.countries ?? []).join(", ")}</td>
                        <td><SentimentBadge label={v.sentiment_label} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card>
                <CardHeader title="Engagement by category" subtitle="Mean engagement rate %, categories ranked" />
                <CardBody>
                  <BarChart ariaLabel="Engagement by category" color={COLORS.teal} valueFormat=".2f"
                    labels={d.engagement_by_category.map((c) => c.category_name)} values={d.engagement_by_category.map((c) => c.avg_engagement)}
                    xTitle="engagement rate (%)" />
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Views distribution" subtitle="Peak views per video, log-spaced bins (heavily right-skewed)" />
                <CardBody><Histogram ariaLabel="Views distribution histogram" bins={d.views_histogram.bins} height={300} /></CardBody>
              </Card>
            </div>

            <Card className="mt-4">
              <CardHeader title="Publishing activity" subtitle={`When trending videos were published · weekday × hour (${d.publish_heatmap.tz}) · n=${d.publish_heatmap.n.toLocaleString()}`} />
              <CardBody><PublishHeatmap hm={d.publish_heatmap} /></CardBody>
            </Card>
          </>
        )}
      </DataState>

      <div className="mt-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-ink">Automated insights</h2>
          <Link href="/reports" className="text-xs text-electric hover:underline">Executive summary & reports</Link>
        </div>
        {ins.loading && !ins.data ? <LoadingBlock height="h-32" /> : (
          <div className="grid gap-3 lg:grid-cols-3">
            {(ins.data?.insights ?? []).slice(0, 6).map((i, k) => <InsightCard key={k} insight={i} />)}
          </div>
        )}
      </div>
    </>
  );
}
