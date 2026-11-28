"use client";

import type { LucideIcon } from "lucide-react";
import { Info } from "lucide-react";
import type { ReactNode } from "react";
import { Badge, Card } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import { dateLabel } from "@/lib/format";
import type { Base, Insight } from "@/lib/types";

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink lg:text-2xl">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm text-ink-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function KpiCard({ label, value, sub, icon: Icon, accent = "blue" }: {
  label: string; value: string; sub?: ReactNode; icon?: LucideIcon; accent?: "blue" | "gold" | "violet" | "teal";
}) {
  const ring = { blue: "text-electric bg-electric-soft", gold: "text-gold bg-gold-soft", violet: "text-violet bg-violet-soft",
    teal: "text-pos bg-pos/10" }[accent];
  return (
    <Card className="relative overflow-hidden p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium text-ink-muted">{label}</p>
        {Icon && <span className={cn("rounded-md p-1.5", ring)}><Icon className="h-3.5 w-3.5" /></span>}
      </div>
      <p className="mt-2 font-mono text-2xl font-semibold tracking-tight text-ink" data-testid={`kpi-${label}`}>{value}</p>
      {sub && <p className="mt-1 text-2xs text-ink-faint">{sub}</p>}
    </Card>
  );
}

/** Sample size + date range line shown under every analysis, so numbers always carry context. */
export function SampleNote({ base, extra }: { base: Base; extra?: ReactNode }) {
  return (
    <p className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-2xs text-ink-faint">
      <span>{base.sample.videos.toLocaleString()} videos · {base.sample.video_country.toLocaleString()} video-country entries · {base.sample.snapshots.toLocaleString()} snapshots</span>
      <span>{dateLabel(base.date_range.start)} – {dateLabel(base.date_range.end)}</span>
      {base.sources.map((s) => <Badge key={s} tone={s === "demo" ? "gold" : s === "api" ? "blue" : "default"}>{s === "demo" ? "demo · synthetic" : s}</Badge>)}
      {extra}
    </p>
  );
}

export function MethodNote({ children }: { children: ReactNode }) {
  return (
    <div className="flex gap-2 rounded-lg border border-line bg-bg-raised/60 px-3 py-2.5 text-xs text-ink-muted">
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-electric" />
      <div>{children}</div>
    </div>
  );
}

export function InsightCard({ insight }: { insight: Insight }) {
  const tone = insight.confidence === "high" ? "pos" : insight.confidence === "medium" ? "blue" : "default";
  return (
    <Card className="p-4">
      <div className="mb-1.5 flex items-start justify-between gap-2">
        <h4 className="text-sm font-semibold text-ink">{insight.title}</h4>
        <Badge tone={tone}>{insight.confidence}</Badge>
      </div>
      <p className="text-sm leading-relaxed text-ink-muted">{insight.text}</p>
      <p className="mt-2 text-2xs text-ink-faint">
        n = {insight.sample_size.toLocaleString()} · {dateLabel(insight.date_range.start)} – {dateLabel(insight.date_range.end)} · {insight.caveat}
      </p>
    </Card>
  );
}

export function WordCloud({ terms, max = 60 }: { terms: { term: string; count: number }[]; max?: number }) {
  const items = terms.slice(0, max);
  if (!items.length) return <p className="py-8 text-center text-xs text-ink-faint">No keywords</p>;
  const hi = Math.max(...items.map((t) => t.count));
  const lo = Math.min(...items.map((t) => t.count));
  const palette = ["text-electric", "text-gold", "text-violet", "text-pos", "text-ink"];
  // deterministic shuffle so the biggest words are not all on one side
  const shuffled = [...items].sort((a, b) => (hash(a.term) % 97) - (hash(b.term) % 97));
  return (
    <div className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 py-3" aria-label="Keyword word cloud">
      {shuffled.map((t) => {
        const w = hi === lo ? 0.5 : (t.count - lo) / (hi - lo);
        return (
          <span key={t.term} title={`${t.term}: ${t.count} titles`}
            className={cn("font-medium leading-tight transition-opacity hover:opacity-70", palette[hash(t.term) % palette.length])}
            style={{ fontSize: `${0.75 + w * 1.6}rem`, opacity: 0.55 + w * 0.45 }}>
            {t.term}
          </span>
        );
      })}
    </div>
  );
}

function hash(s: string) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h;
}

export function SentimentBadge({ label }: { label: string | null | undefined }) {
  if (!label) return <Badge>n/a</Badge>;
  const tone = label === "positive" ? "pos" : label === "negative" ? "neg" : label === "neutral" ? "neu" : "gold";
  return <Badge tone={tone} title={label === "unsupported" ? "Language not supported by the sentiment model" : undefined}>{label}</Badge>;
}
