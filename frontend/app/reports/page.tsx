"use client";

import { useState } from "react";
import { Download, FileSpreadsheet, FileText, Sparkles } from "lucide-react";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Badge, Button, Card, CardBody, CardHeader, Field, Input } from "@/components/ui/primitives";
import { DataState, ErrorState, NoDataYet, Spinner, SuccessNote } from "@/components/ui/states";
import { InsightCard, PageHeader, SampleNote } from "@/components/widgets";
import { apiPost, downloadUrl } from "@/lib/api";
import { dateLabel, relativeTime } from "@/lib/format";
import type { Base, ImportRow, Insight } from "@/lib/types";
import { useAnalytics, useApi } from "@/lib/useApi";

interface ReportRow { id: number; title: string; filters: Record<string, unknown>; status: string; size_bytes: number | null; error: string | null; created_at: string }

export default function ReportsPage() {
  const { query, meta, activeCount } = useFilters();
  const insights = useAnalytics<Base & { insights: Insight[]; executive_summary: string }>("/api/insights");
  const reports = useApi<ReportRow[]>("/api/reports");
  const imports = useApi<ImportRow[]>("/api/imports");
  const [title, setTitle] = useState("YouTube Trending Analytics Report");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [done, setDone] = useState<number | null>(null);
  if (meta?.empty) return (<><PageHeader title="Reports" /><NoDataYet /></>);

  const generate = async () => {
    setBusy(true); setErr(null); setDone(null);
    try {
      const r = await apiPost<{ id: number }>("/api/reports", { title: title.trim() || "YouTube Trending Analytics Report" }, query);
      setDone(r.id);
      reports.reload();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Reports & Exports" description="Automated insights, an executive summary, and downloadable PDF, Excel and CSV outputs — all computed from the filtered data." />
      <FilterBar />
      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Executive summary" subtitle="Generated from calculated results; every number below comes from the analytics layer"
            action={<Sparkles className="h-4 w-4 text-gold" />} />
          <CardBody>
            <DataState state={insights} height="h-40">
              {(d) => (<><SampleNote base={d} /><p className="text-sm leading-relaxed text-ink-muted">{d.executive_summary}</p></>)}
            </DataState>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Generate PDF report" subtitle={`Uses the current filters (${activeCount || "none"} active)`} />
          <CardBody className="space-y-3">
            <Field label="Report title"><Input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} /></Field>
            <Button onClick={generate} disabled={busy} className="w-full">{busy ? <Spinner /> : <FileText className="h-4 w-4" />}
              {busy ? "Building report…" : "Generate PDF"}</Button>
            {err && <p role="alert" className="text-xs text-neg">{err}</p>}
            {done && <SuccessNote>Report ready. <a className="underline" href={downloadUrl(`/api/reports/${done}/download`)}>Download PDF</a></SuccessNote>}
            <div className="border-t border-line pt-3">
              <p className="mb-2 text-xs font-medium text-ink-muted">Data exports</p>
              <div className="flex flex-wrap gap-2">
                <a href={downloadUrl("/api/exports/workbook", query)}><Button variant="outline" size="sm"><FileSpreadsheet className="h-3.5 w-3.5" />Excel workbook</Button></a>
                <a href={downloadUrl("/api/explorer/export", { ...query, format: "csv" })}><Button variant="outline" size="sm"><Download className="h-3.5 w-3.5" />CSV records</Button></a>
              </div>
            </div>
          </CardBody>
        </Card>
      </div>

      <h2 className="mb-3 mt-6 text-sm font-semibold text-ink">Findings</h2>
      <DataState state={insights} height="h-32" empty={(d) => d.insights.length === 0}>
        {(d) => <div className="grid gap-3 lg:grid-cols-2 xl:grid-cols-3">{d.insights.map((i, k) => <InsightCard key={k} insight={i} />)}</div>}
      </DataState>

      <div className="mt-6 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader title="Generated reports" />
          <div className="px-2 pb-3">
            {reports.error ? <ErrorState message={reports.error} onRetry={reports.reload} /> : (
              <table className="data">
                <thead><tr><th>Report</th><th>Created</th><th>Status</th><th className="text-right">Size</th><th /></tr></thead>
                <tbody>
                  {(reports.data ?? []).length === 0 && <tr><td colSpan={5} className="py-6 text-center text-xs text-ink-faint">No reports yet.</td></tr>}
                  {(reports.data ?? []).map((r) => (
                    <tr key={r.id}>
                      <td><p className="text-ink">{r.title}</p><p className="text-2xs text-ink-faint">{Object.keys(r.filters).length ? JSON.stringify(r.filters) : "no filters"}</p></td>
                      <td className="whitespace-nowrap text-xs">{relativeTime(r.created_at)}</td>
                      <td><Badge tone={r.status === "completed" ? "pos" : r.status === "failed" ? "neg" : "gold"} title={r.error ?? undefined}>{r.status}</Badge></td>
                      <td className="text-right font-mono text-xs">{r.size_bytes ? `${(r.size_bytes / 1024).toFixed(0)} KB` : "—"}</td>
                      <td>{r.status === "completed" && <a href={downloadUrl(`/api/reports/${r.id}/download`)} className="text-electric" aria-label={`Download report ${r.id}`}><Download className="h-4 w-4" /></a>}</td>
                    </tr>))}
                </tbody>
              </table>)}
          </div>
        </Card>
        <Card>
          <CardHeader title="Cleaned datasets" subtitle="Download the standardized version of any import (originals are kept unchanged)" />
          <div className="px-2 pb-3">
            <table className="data">
              <thead><tr><th>File</th><th>Imported</th><th className="text-right">Retained</th><th /></tr></thead>
              <tbody>
                {(imports.data ?? []).filter((i) => i.status === "completed").length === 0 && <tr><td colSpan={4} className="py-6 text-center text-xs text-ink-faint">No completed imports.</td></tr>}
                {(imports.data ?? []).filter((i) => i.status === "completed").map((i) => (
                  <tr key={i.id}><td className="text-ink">{i.filename} <Badge tone={i.source_type === "demo" ? "gold" : "default"}>{i.source_type}</Badge></td>
                    <td className="text-xs">{dateLabel(i.finished_at)}</td><td className="text-right font-mono">{i.rows_retained?.toLocaleString()}</td>
                    <td><a href={downloadUrl(`/api/imports/${i.id}/cleaned`)} className="text-electric" aria-label={`Download cleaned ${i.filename}`}><Download className="h-4 w-4" /></a></td></tr>))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </>
  );
}
