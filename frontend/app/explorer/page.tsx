"use client";

import { useEffect, useState } from "react";
import { ArrowDown, ArrowUp, Code2, Columns3, Download, Search } from "lucide-react";
import { FilterBar } from "@/components/filters/FilterBar";
import { useFilters } from "@/components/filters/FilterProvider";
import { Button, Card, CardBody, CardHeader, Input, MultiSelect, Select } from "@/components/ui/primitives";
import { DataState, NoDataYet } from "@/components/ui/states";
import { MethodNote, PageHeader } from "@/components/widgets";
import { downloadUrl } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { readLocal, writeLocal } from "@/lib/utils";

interface ExplorerResponse {
  columns: string[]; available_columns: string[]; rows: Record<string, unknown>[];
  total: number; page: number; page_size: number; pages: number;
}
const DEFAULT_COLS = ["video_id", "title", "country", "category_name", "trending_date", "views", "likes", "comments", "engagement_rate", "sentiment_label", "source_type"];
const NUMERIC = new Set(["views", "likes", "comments", "engagement_rate", "duration_seconds"]);

export default function ExplorerPage() {
  const { query, meta } = useFilters();
  const [cols, setCols] = useState<string[]>(DEFAULT_COLS);
  const [sort, setSort] = useState("views");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(50);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [showSql, setShowSql] = useState(false);
  useEffect(() => setCols(readLocal("trendlens.explorerCols", DEFAULT_COLS)), []);
  useEffect(() => setPage(1), [query, sort, order, size, search]);

  const params = { ...query, q: search || undefined, columns: cols.join(","), sort, order, page, page_size: size };
  const state = useApi<ExplorerResponse>("/api/explorer", params);
  const sql = useApi<{ title: string; sql: string }[]>(showSql ? "/api/explorer/sql-examples" : null);
  if (meta?.empty) return (<><PageHeader title="Data Explorer" /><NoDataYet /></>);

  const sortBy = (c: string) => { if (c === sort) setOrder((o) => (o === "desc" ? "asc" : "desc")); else { setSort(c); setOrder("desc"); } };
  const exportParams = { ...query, q: search || undefined, columns: cols.join(","), sort, order };

  return (
    <>
      <PageHeader title="Data Explorer" description="Snapshot-level records through a safe query layer: whitelisted columns, bound parameters, no raw SQL from the browser."
        actions={<>
          <Button variant="outline" size="sm" onClick={() => setShowSql((s) => !s)}><Code2 className="h-3.5 w-3.5" />SQL examples</Button>
          <a href={downloadUrl("/api/explorer/export", { ...exportParams, format: "csv" })}><Button variant="outline" size="sm"><Download className="h-3.5 w-3.5" />CSV</Button></a>
          <a href={downloadUrl("/api/explorer/export", { ...exportParams, format: "xlsx" })}><Button size="sm"><Download className="h-3.5 w-3.5" />Excel</Button></a>
        </>} />
      <FilterBar />
      {showSql && (
        <Card className="mb-4"><CardHeader title="SQL used by the analytics layer" subtitle="Read-only examples; the API runs these with bound parameters" />
          <CardBody className="space-y-3">
            <DataState state={sql} height="h-32">{(ex) => <>{ex.map((e) => (
              <div key={e.title}><p className="mb-1 text-xs font-medium text-ink">{e.title}</p>
                <pre className="overflow-x-auto rounded-lg border border-line bg-bg p-3 font-mono text-2xs leading-relaxed text-ink-muted">{e.sql}</pre></div>))}</>}
            </DataState>
          </CardBody></Card>
      )}
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <form className="relative min-w-[240px] flex-1" onSubmit={(e) => { e.preventDefault(); setSearch(q.trim()); }}>
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-ink-faint" />
          <Input aria-label="Search records" placeholder="Search title / channel / ID, press Enter" value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" />
        </form>
        <div className="w-64">
          <MultiSelect label="Columns" value={cols} onChange={(v) => { const next = v.length ? v : DEFAULT_COLS; setCols(next); writeLocal("trendlens.explorerCols", next); }}
            options={(state.data?.available_columns ?? DEFAULT_COLS).map((c) => ({ value: c, label: c }))} />
        </div>
        <div className="w-32"><Select aria-label="Rows per page" value={size} onChange={(e) => setSize(Number(e.target.value))}>
          {[25, 50, 100, 250].map((n) => <option key={n} value={n}>{n} rows</option>)}</Select></div>
      </div>
      <DataState state={state} height="h-[50vh]" empty={(d) => d.total === 0}>
        {(d) => (
          <Card>
            <div className="max-h-[65vh] overflow-auto">
              <table className="data">
                <thead><tr>{d.columns.map((c) => (
                  <th key={c} className={NUMERIC.has(c) ? "text-right" : ""}>
                    <button onClick={() => sortBy(c)} className="inline-flex items-center gap-1 uppercase hover:text-ink" aria-label={`Sort by ${c.replace(/_/g, " ")}`}>
                      {c.replace(/_/g, " ")}{sort === c && (order === "desc" ? <ArrowDown className="h-3 w-3" /> : <ArrowUp className="h-3 w-3" />)}
                    </button></th>))}</tr></thead>
                <tbody>{d.rows.map((r, i) => (
                  <tr key={i}>{d.columns.map((c) => (
                    <td key={c} className={NUMERIC.has(c) ? "text-right font-mono tabular" : "max-w-[320px] truncate"} title={String(r[c] ?? "")}>
                      {fmtCell(c, r[c])}</td>))}</tr>))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between border-t border-line px-4 py-3 text-xs text-ink-muted">
              <span className="flex items-center gap-2"><Columns3 className="h-3.5 w-3.5" />{d.total.toLocaleString()} rows · page {d.page} of {d.pages}</span>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" disabled={d.page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
                <Button size="sm" variant="outline" disabled={d.page >= d.pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
              </div>
            </div>
          </Card>
        )}
      </DataState>
      <div className="mt-3"><MethodNote>Exports respect the current filters, search, columns and sort (up to 200,000 rows). Text cells that start with
        =, +, - or @ are prefixed with an apostrophe to prevent spreadsheet formula injection.</MethodNote></div>
    </>
  );
}

function fmtCell(col: string, v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  if (col === "engagement_rate" && typeof v === "number") return `${v.toFixed(2)}%`;
  if (typeof v === "number") return Number.isInteger(v) ? v.toLocaleString() : v.toFixed(2);
  return String(v);
}
