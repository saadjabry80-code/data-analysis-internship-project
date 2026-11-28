"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, ExternalLink } from "lucide-react";
import { LineChart } from "@/components/charts/charts";
import { Badge, Button, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { DataState } from "@/components/ui/states";
import { KpiCard, SentimentBadge } from "@/components/widgets";
import { compact, dateLabel, duration, pct } from "@/lib/format";
import { useApi } from "@/lib/useApi";

interface Detail {
  video: { video_id: string; title: string; channel_title: string | null; category_name: string; description: string | null;
    tags: string[]; published_at: string | null; thumbnail_url: string | null; duration_seconds: number | null;
    language: string | null; youtube_url: string };
  snapshots: { country: string; trending_date: string; views: number; likes: number | null; comments: number | null;
    engagement_rate: number | null; source_type: string }[];
  sentiment: { model: string; language: string; label: string; score: number; is_primary: boolean }[];
}

export default function VideoDetailPage() {
  const { id } = useParams<{ id: string }>();
  const state = useApi<Detail>(`/api/videos/${encodeURIComponent(id)}`);
  return (
    <>
      <Link href="/videos" className="mb-4 inline-flex items-center gap-1.5 text-xs text-ink-muted hover:text-ink">
        <ArrowLeft className="h-3.5 w-3.5" />Back to videos
      </Link>
      <DataState state={state} height="h-[60vh]">
        {({ video: v, snapshots, sentiment }) => {
          const countries = [...new Set(snapshots.map((s) => s.country))];
          const dates = [...new Set(snapshots.map((s) => s.trending_date))].sort();
          const peak = snapshots.reduce((m, s) => (s.views > (m?.views ?? -1) ? s : m), snapshots[0]);
          return (
            <>
              <div className="mb-5 flex flex-col gap-5 md:flex-row">
                {v.thumbnail_url ? <img src={v.thumbnail_url} alt="" className="aspect-video w-full rounded-xl object-cover md:w-80" />
                  : <div className="aspect-video w-full rounded-xl bg-bg-hover md:w-80" />}
                <div className="min-w-0 flex-1">
                  <h1 className="text-xl font-semibold tracking-tight text-ink">{v.title}</h1>
                  <p className="mt-1 text-sm text-ink-muted">{v.channel_title} · {v.category_name} · published {dateLabel(v.published_at)}
                    {v.duration_seconds ? ` · ${duration(v.duration_seconds)}` : ""}</p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {countries.map((c) => <Badge key={c}>{c}</Badge>)}
                    {[...new Set(snapshots.map((s) => s.source_type))].map((s) => <Badge key={s} tone={s === "demo" ? "gold" : "blue"}>{s}</Badge>)}
                    {v.language && <Badge tone="violet">lang: {v.language}</Badge>}
                  </div>
                  <a href={v.youtube_url} target="_blank" rel="noreferrer" className="mt-4 inline-block">
                    <Button variant="outline" size="sm"><ExternalLink className="h-3.5 w-3.5" />Open on YouTube</Button>
                  </a>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
                <KpiCard label="Peak views" value={compact(peak?.views)} />
                <KpiCard label="Likes" value={compact(peak?.likes)} accent="violet" />
                <KpiCard label="Comments" value={compact(peak?.comments)} accent="violet" />
                <KpiCard label="Engagement" value={pct(peak?.engagement_rate)} accent="teal" />
                <KpiCard label="Observed days" value={String(dates.length)} sub={`${dateLabel(dates[0])} – ${dateLabel(dates[dates.length - 1])}`} accent="gold" />
              </div>
              <div className="mt-4 grid gap-4 xl:grid-cols-3">
                <Card className="xl:col-span-2">
                  <CardHeader title="Views across snapshots" subtitle="One line per country; gaps mean the video was not observed that day" />
                  <CardBody>
                    <LineChart ariaLabel="Views across snapshots" x={dates} series={countries.map((c) => ({
                      name: c, y: dates.map((d) => snapshots.find((s) => s.country === c && s.trending_date === d)?.views ?? null),
                    }))} />
                  </CardBody>
                </Card>
                <Card>
                  <CardHeader title="Title sentiment" subtitle="Primary model and any baseline" />
                  <CardBody className="space-y-2">
                    {sentiment.length === 0 && <p className="text-xs text-ink-faint">Not analyzed.</p>}
                    {sentiment.map((s) => (
                      <div key={s.model} className="flex items-center justify-between rounded-lg border border-line px-3 py-2">
                        <div className="min-w-0">
                          <p className="truncate text-xs text-ink">{s.model}{s.is_primary && <span className="text-gold"> · primary</span>}</p>
                          <p className="text-2xs text-ink-faint">language {s.language} · score {s.score?.toFixed(3)}</p>
                        </div>
                        <SentimentBadge label={s.label} />
                      </div>
                    ))}
                    {v.tags.length > 0 && (
                      <div className="pt-2">
                        <p className="mb-1.5 text-2xs uppercase tracking-wide text-ink-faint">Tags</p>
                        <div className="flex flex-wrap gap-1">{v.tags.slice(0, 30).map((t) => <Badge key={t}>{t}</Badge>)}</div>
                      </div>
                    )}
                  </CardBody>
                </Card>
              </div>
              <Card className="mt-4">
                <CardHeader title="Snapshot history" />
                <div className="max-h-96 overflow-auto px-2 pb-3">
                  <table className="data">
                    <thead><tr><th>Date</th><th>Country</th><th className="text-right">Views</th><th className="text-right">Likes</th>
                      <th className="text-right">Comments</th><th className="text-right">Engagement</th><th>Source</th></tr></thead>
                    <tbody>{snapshots.map((s) => (
                      <tr key={`${s.country}-${s.trending_date}-${s.source_type}`}>
                        <td>{dateLabel(s.trending_date)}</td><td>{s.country}</td>
                        <td className="text-right font-mono">{s.views.toLocaleString()}</td>
                        <td className="text-right font-mono">{s.likes?.toLocaleString() ?? "—"}</td>
                        <td className="text-right font-mono">{s.comments?.toLocaleString() ?? "—"}</td>
                        <td className="text-right font-mono">{pct(s.engagement_rate)}</td><td>{s.source_type}</td>
                      </tr>))}
                    </tbody>
                  </table>
                </div>
              </Card>
              {v.description && (
                <Card className="mt-4"><CardHeader title="Description" />
                  <CardBody><p className="whitespace-pre-line text-sm text-ink-muted">{v.description.slice(0, 2000)}</p></CardBody></Card>
              )}
            </>
          );
        }}
      </DataState>
    </>
  );
}
