"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { ArrowDownWideNarrow, ExternalLink, GitCompare, Search, X } from "lucide-react";
import { LineChart } from "@/components/charts/charts";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Badge, Button, Card, CardBody, CardHeader, Input, Select } from "@/components/ui/primitives";
import { DataState, NoDataYet } from "@/components/ui/states";
import { MethodNote, PageHeader, SampleNote, SentimentBadge } from "@/components/widgets";
import { compact, dateLabel, pct } from "@/lib/format";
import type { Base, VideoRow } from "@/lib/types";
import { useApi } from "@/lib/useApi";

interface VideosResponse extends Base { total: number; page: number; pages: number; page_size: number; items: VideoRow[] }
interface CompareItem {
  video: { video_id: string; title: string; channel_title: string; category_name: string; thumbnail_url: string | null; published_at: string | null };
  peak: { views: number; likes: number | null; comments: number | null; engagement_rate: number | null };
  countries: string[]; observed_days: number; sentiment: { label: string; score: number } | null;
  snapshots: { country: string; trending_date: string; views: number }[];
}

const SORTS = [
  { value: "views", label: "Views" }, { value: "likes", label: "Likes" }, { value: "comments", label: "Comments" },
  { value: "engagement_rate", label: "Engagement rate" }, { value: "trending_days", label: "Days trending" },
  { value: "published_at", label: "Publish date" },
];

function VideosInner() {
  const params = useSearchParams();
  const router = useRouter();
  const { query, meta } = useFilters();
  const [q, setQ] = useState(params.get("q") ?? "");
  const [search, setSearch] = useState(params.get("q") ?? "");
  const [sort, setSort] = useState("views");
  const [order, setOrder] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<string[]>([]);
  const [comparing, setComparing] = useState(false);

  useEffect(() => { const v = params.get("q") ?? ""; setQ(v); setSearch(v); setPage(1); }, [params]);
  useEffect(() => setPage(1), [query, sort, order]);

  const state = useApi<VideosResponse>("/api/videos", { ...query, q: search || undefined, sort, order, page, page_size: 20 });
  const cmp = useApi<CompareItem[]>(comparing && selected.length >= 2 ? "/api/videos/compare" : null, { ids: selected.join(",") });

  if (meta?.empty) return (<><PageHeader title="Trending Videos" /><NoDataYet /></>);
  const toggle = (id: string) => setSelected((s) => s.includes(id) ? s.filter((x) => x !== id) : s.length >= 4 ? s : [...s, id]);

  return (
    <>
      <PageHeader title="Trending Videos" description="Every video-country entry with its peak observed statistics."
        actions={selected.length > 0 && (
          <>
            <span className="text-xs text-ink-muted">{selected.length} selected (max 4)</span>
            <Button size="sm" variant="outline" onClick={() => { setSelected([]); setComparing(false); }}>Clear</Button>
            <Button size="sm" disabled={selected.length < 2} onClick={() => setComparing(true)}><GitCompare className="h-3.5 w-3.5" />Compare</Button>
          </>
        )} />
      <FilterBar />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <form className="relative min-w-[240px] flex-1" onSubmit={(e) => { e.preventDefault(); setSearch(q.trim()); router.replace(q.trim() ? `/videos?q=${encodeURIComponent(q.trim())}` : "/videos"); }}>
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-ink-faint" />
          <Input aria-label="Search trending videos" placeholder="Search title, channel or video ID and press Enter" value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" />
        </form>
        <div className="w-44"><Select aria-label="Sort by" value={sort} onChange={(e) => setSort(e.target.value)}>
          {SORTS.map((s) => <option key={s.value} value={s.value}>Sort: {s.label}</option>)}</Select></div>
        <Button variant="outline" size="icon" aria-label={`Order ${order === "desc" ? "descending" : "ascending"}`} onClick={() => setOrder((o) => (o === "desc" ? "asc" : "desc"))}>
          <ArrowDownWideNarrow className={order === "asc" ? "h-4 w-4 rotate-180" : "h-4 w-4"} />
        </Button>
      </div>

      {comparing && selected.length >= 2 && (
        <Card className="mb-4">
          <CardHeader title="Video comparison" subtitle="Peak observed statistics and views across snapshots"
            action={<Button variant="ghost" size="icon" aria-label="Close comparison" onClick={() => setComparing(false)}><X className="h-4 w-4" /></Button>} />
          <CardBody>
            <DataState state={cmp} height="h-48">
              {(items) => (
                <>
                  <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                    {items.map((it) => (
                      <div key={it.video.video_id} className="rounded-lg border border-line p-3">
                        <p className="line-clamp-2 text-sm font-medium text-ink">{it.video.title}</p>
                        <p className="mb-2 text-2xs text-ink-faint">{it.video.channel_title} · {it.video.category_name}</p>
                        <dl className="grid grid-cols-2 gap-y-1 text-xs">
                          <dt className="text-ink-faint">Peak views</dt><dd className="text-right font-mono">{compact(it.peak.views)}</dd>
                          <dt className="text-ink-faint">Likes</dt><dd className="text-right font-mono">{compact(it.peak.likes)}</dd>
                          <dt className="text-ink-faint">Comments</dt><dd className="text-right font-mono">{compact(it.peak.comments)}</dd>
                          <dt className="text-ink-faint">Engagement</dt><dd className="text-right font-mono">{pct(it.peak.engagement_rate)}</dd>
                          <dt className="text-ink-faint">Observed days</dt><dd className="text-right font-mono">{it.observed_days}</dd>
                          <dt className="text-ink-faint">Countries</dt><dd className="text-right">{it.countries.join(", ")}</dd>
                          <dt className="text-ink-faint">Sentiment</dt><dd className="text-right"><SentimentBadge label={it.sentiment?.label} /></dd>
                        </dl>
                      </div>
                    ))}
                  </div>
                  <div className="mt-4">
                    <LineChart ariaLabel="Views over snapshots for compared videos" height={260}
                      x={[...new Set(items.flatMap((i) => i.snapshots.map((s) => s.trending_date)))].sort()}
                      series={items.map((it) => {
                        const dates = [...new Set(items.flatMap((i) => i.snapshots.map((s) => s.trending_date)))].sort();
                        const byDate = new Map<string, number>();
                        it.snapshots.forEach((s) => byDate.set(s.trending_date, Math.max(byDate.get(s.trending_date) ?? 0, s.views)));
                        return { name: it.video.title.slice(0, 28), y: dates.map((dt) => byDate.get(dt) ?? null) };
                      })} />
                  </div>
                </>
              )}
            </DataState>
          </CardBody>
        </Card>
      )}

      <DataState state={state} height="h-[50vh]" empty={(d) => d.total === 0}>
        {(d) => (
          <>
            <SampleNote base={d} extra={<span>{d.total.toLocaleString()} matching entries</span>} />
            <Card>
              <div className="overflow-x-auto">
                <table className="data">
                  <thead><tr>
                    <th className="w-8"><span className="sr-only">Select</span></th><th>Video</th><th>Country</th><th>Category</th>
                    <th className="text-right">Views</th><th className="text-right">Likes</th><th className="text-right">Comments</th>
                    <th className="text-right">Eng.</th><th>Published</th><th>Trending</th><th>Sentiment</th><th />
                  </tr></thead>
                  <tbody>
                    {d.items.map((v) => (
                      <tr key={`${v.video_id}-${v.country}`}>
                        <td><input type="checkbox" aria-label={`Select ${v.title} for comparison`} className="accent-[#3d7bff]"
                          checked={selected.includes(v.video_id)} onChange={() => toggle(v.video_id)} /></td>
                        <td className="min-w-[280px] max-w-[380px]">
                          <Link href={`/videos/${encodeURIComponent(v.video_id)}`} className="flex items-center gap-3">
                            {v.thumbnail_url ? <img src={v.thumbnail_url} alt="" loading="lazy" className="h-10 w-[72px] shrink-0 rounded object-cover" />
                              : <div className="h-10 w-[72px] shrink-0 rounded bg-bg-hover" />}
                            <span className="min-w-0">
                              <span className="line-clamp-2 text-ink hover:text-electric">{v.title}</span>
                              <span className="block truncate text-2xs text-ink-faint">{v.channel_title}</span>
                            </span>
                          </Link>
                        </td>
                        <td><Badge>{v.country}</Badge></td>
                        <td className="whitespace-nowrap">{v.category_name}</td>
                        <td className="text-right font-mono tabular text-ink">{compact(v.views)}</td>
                        <td className="text-right font-mono tabular">{compact(v.likes)}</td>
                        <td className="text-right font-mono tabular">{compact(v.comments)}</td>
                        <td className="text-right font-mono tabular">{pct(v.engagement_rate)}</td>
                        <td className="whitespace-nowrap text-xs">{dateLabel(v.published_at)}</td>
                        <td className="whitespace-nowrap text-xs">{dateLabel(v.first_trending)}<span className="text-ink-faint"> · {v.trending_days}d</span></td>
                        <td><SentimentBadge label={v.sentiment_label} /></td>
                        <td><a href={`https://www.youtube.com/watch?v=${encodeURIComponent(v.video_id)}`} target="_blank" rel="noreferrer"
                          aria-label="Open on YouTube" className="text-ink-faint hover:text-gold"><ExternalLink className="h-4 w-4" /></a></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex items-center justify-between border-t border-line px-4 py-3 text-xs text-ink-muted">
                <span>Page {d.page} of {d.pages}</span>
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" disabled={d.page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
                  <Button size="sm" variant="outline" disabled={d.page >= d.pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
                </div>
              </div>
            </Card>
            <div className="mt-3"><MethodNote>Engagement rate = (likes + comments) ÷ views × 100. It is a proxy built from public counts, not
              YouTube’s impression-based engagement. Videos with 0 views show “—”; missing likes or comments (e.g. disabled) count as 0.</MethodNote></div>
          </>
        )}
      </DataState>
    </>
  );
}

export default function VideosPage() {
  return <Suspense><VideosInner /></Suspense>;
}
