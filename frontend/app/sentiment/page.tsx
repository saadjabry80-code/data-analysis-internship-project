"use client";

import { BarChart, Donut, GroupedBar } from "@/components/charts/charts";
import { COLORS } from "@/components/charts/Plot";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Badge, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { DataState, NoDataYet } from "@/components/ui/states";
import { MethodNote, PageHeader, SampleNote, WordCloud } from "@/components/widgets";
import { SENTIMENT_COLORS, compact } from "@/lib/format";
import type { Base, Term } from "@/lib/types";
import { useAnalytics } from "@/lib/useApi";

interface GroupShare { group: string; n: number; positive_share: number; neutral_share: number; negative_share: number }
interface Test {
  metric: string; kruskal_h?: number; kruskal_p?: number; pos_vs_neg_p?: number; rank_biserial?: number;
  n_positive?: number; n_negative?: number; interpretation: string;
}
interface SentimentResponse extends Base {
  distribution: { label: string; count: number; share: number }[];
  by_category: GroupShare[]; by_country: GroupShare[];
  languages: { language: string; count: number }[]; unsupported: number;
  association: { n: number; tests: Test[]; groups: { label: string; n: number; median_views: number; median_engagement: number }[] };
  text: { keywords: Term[]; phrases: Term[]; tags: Term[]; emotional_words: Term[];
    by_category: { group: string; n: number; keywords: Term[] }[]; by_country: { group: string; n: number; keywords: Term[] }[];
    positive_keywords: Term[]; negative_keywords: Term[] };
  examples: { positive: { video_id: string; title: string; sentiment_score: number }[]; negative: { video_id: string; title: string; sentiment_score: number }[] };
  model: string | null;
}

function ShareBars({ rows, label }: { rows: GroupShare[]; label: string }) {
  const top = rows.slice(0, 14);
  return (
    <GroupedBar ariaLabel={label} horizontal stacked percent labels={top.map((r) => `${r.group} (n=${r.n})`)} series={[
      { name: "positive", values: top.map((r) => r.positive_share), color: SENTIMENT_COLORS.positive },
      { name: "neutral", values: top.map((r) => r.neutral_share), color: SENTIMENT_COLORS.neutral },
      { name: "negative", values: top.map((r) => r.negative_share), color: SENTIMENT_COLORS.negative },
    ]} />
  );
}

export default function SentimentPage() {
  const { meta } = useFilters();
  const state = useAnalytics<SentimentResponse>("/api/sentiment");
  if (meta?.empty) return (<><PageHeader title="Sentiment Intelligence" /><NoDataYet /></>);
  return (
    <>
      <PageHeader title="Sentiment Intelligence" description="Title sentiment, language coverage, keywords and a statistical check of whether sentiment is associated with performance." />
      <FilterBar />
      <DataState state={state} height="h-[60vh]" empty={(d) => d.distribution.length === 0}>
        {(d) => (
          <>
            <SampleNote base={d} extra={<Badge tone="violet">model: {d.model ?? "—"}</Badge>} />
            <div className="grid gap-4 xl:grid-cols-3">
              <Card>
                <CardHeader title="Sentiment distribution" subtitle={`${d.unsupported.toLocaleString()} titles in unsupported languages are not classified`} />
                <CardBody><Donut ariaLabel="Sentiment distribution" labels={d.distribution.map((x) => x.label)} values={d.distribution.map((x) => x.count)} /></CardBody>
              </Card>
              <Card className="xl:col-span-2">
                <CardHeader title="Is sentiment associated with performance?" subtitle={`Non-parametric tests on ${d.association.n.toLocaleString()} classified titles`} />
                <CardBody className="space-y-3">
                  <div className="grid gap-2 sm:grid-cols-3">
                    {d.association.groups.map((g) => (
                      <div key={g.label} className="rounded-lg border border-line p-3">
                        <p className="text-xs font-medium" style={{ color: SENTIMENT_COLORS[g.label] }}>{g.label}</p>
                        <p className="mt-1 font-mono text-lg text-ink">{compact(g.median_views)}</p>
                        <p className="text-2xs text-ink-faint">median views · {g.median_engagement?.toFixed(2)}% median eng. · n={g.n.toLocaleString()}</p>
                      </div>
                    ))}
                  </div>
                  {d.association.tests.map((t) => (
                    <div key={t.metric} className="rounded-lg bg-bg-raised px-3 py-2.5">
                      <p className="text-sm text-ink">{t.interpretation}</p>
                      <p className="mt-1 font-mono text-2xs text-ink-faint">
                        {t.metric}: Kruskal–Wallis H={t.kruskal_h?.toFixed(2) ?? "—"}, p={t.kruskal_p?.toExponential(2) ?? "—"}
                        {t.pos_vs_neg_p !== undefined && ` · positive vs negative Mann–Whitney p=${t.pos_vs_neg_p.toExponential(2)}, rank-biserial r=${t.rank_biserial}`}
                      </p>
                    </div>
                  ))}
                  <MethodNote>These are associations among trending videos only. They do not show that a positive (or negative) title causes more views.</MethodNote>
                </CardBody>
              </Card>
            </div>

            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Sentiment by category" subtitle="Share of classified titles" />
                <CardBody><ShareBars rows={d.by_category} label="Sentiment share by category" /></CardBody></Card>
              <Card><CardHeader title="Sentiment by country" subtitle="Share of classified titles" />
                <CardBody><ShareBars rows={d.by_country} label="Sentiment share by country" /></CardBody></Card>
            </div>

            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Keyword cloud" subtitle="Size = number of titles containing the word" />
                <CardBody><WordCloud terms={d.text.keywords} /></CardBody></Card>
              <Card><CardHeader title="Most frequent keywords" subtitle="Document frequency in unique titles (stop-words removed)" />
                <CardBody><BarChart ariaLabel="Keyword frequency" labels={d.text.keywords.slice(0, 15).map((k) => k.term)}
                  values={d.text.keywords.slice(0, 15).map((k) => k.count)} color={COLORS.violet} /></CardBody></Card>
            </div>

            <div className="mt-4 grid gap-4 lg:grid-cols-2 xl:grid-cols-4">
              <TermList title="Positive-title keywords" terms={d.text.positive_keywords} tone="pos" />
              <TermList title="Negative-title keywords" terms={d.text.negative_keywords} tone="neg" />
              <TermList title="Emotional language" terms={d.text.emotional_words} tone="gold" />
              <TermList title="Common phrases" terms={d.text.phrases} tone="blue" />
            </div>

            <div className="mt-4 grid gap-4 xl:grid-cols-2">
              <Card><CardHeader title="Most positive titles" />
                <CardBody className="space-y-1.5">{d.examples.positive.map((e) => <Example key={e.video_id} {...e} />)}</CardBody></Card>
              <Card><CardHeader title="Most negative titles" />
                <CardBody className="space-y-1.5">{d.examples.negative.map((e) => <Example key={e.video_id} {...e} />)}</CardBody></Card>
            </div>

            <div className="mt-4 grid gap-4 xl:grid-cols-3">
              <Card className="xl:col-span-2"><CardHeader title="Keywords by category" subtitle="Top terms per category (≥ 5 titles)" />
                <CardBody className="grid gap-3 sm:grid-cols-2">{d.text.by_category.slice(0, 8).map((g) => (
                  <div key={g.group}><p className="mb-1 text-xs font-medium text-ink">{g.group} <span className="text-ink-faint">n={g.n}</span></p>
                    <div className="flex flex-wrap gap-1">{g.keywords.map((k) => <Badge key={k.term}>{k.term} · {k.count}</Badge>)}</div></div>))}
                </CardBody></Card>
              <Card><CardHeader title="Languages detected" subtitle="Unsupported languages are excluded from classification" />
                <CardBody><BarChart ariaLabel="Detected title languages" labels={d.languages.map((l) => l.language)} values={d.languages.map((l) => l.count)} color={COLORS.gold} /></CardBody></Card>
            </div>
            <Card className="mt-4"><CardHeader title="Keywords by region" />
              <CardBody className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{d.text.by_country.map((g) => (
                <div key={g.group}><p className="mb-1 text-xs font-medium text-ink">{g.group} <span className="text-ink-faint">n={g.n}</span></p>
                  <div className="flex flex-wrap gap-1">{g.keywords.map((k) => <Badge key={k.term}>{k.term} · {k.count}</Badge>)}</div></div>))}
              </CardBody></Card>
            <div className="mt-3"><MethodNote>
              Model limitations: sentiment models are trained on longer text (tweets/reviews) and miss sarcasm, slang and context in short titles.
              The built-in lexicon (used when no ML package is installed) covers English only. Language is detected per title; titles in languages
              the active model does not support are labelled <em>unsupported</em> rather than being scored by an English-only model.
            </MethodNote></div>
          </>
        )}
      </DataState>
    </>
  );
}

function TermList({ title, terms, tone }: { title: string; terms: Term[]; tone: "pos" | "neg" | "gold" | "blue" }) {
  return (
    <Card><CardHeader title={title} />
      <CardBody>{terms.length === 0 ? <p className="text-xs text-ink-faint">Not enough data</p> : (
        <div className="flex flex-wrap gap-1">{terms.slice(0, 15).map((t) => <Badge key={t.term} tone={tone}>{t.term} · {t.count}</Badge>)}</div>)}
      </CardBody></Card>
  );
}

function Example({ title, sentiment_score }: { title: string; sentiment_score: number }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg px-2 py-1.5 hover:bg-bg-hover">
      <span className="line-clamp-1 text-sm text-ink-muted">{title}</span>
      <span className="font-mono text-2xs text-ink-faint">{sentiment_score.toFixed(2)}</span>
    </div>
  );
}
