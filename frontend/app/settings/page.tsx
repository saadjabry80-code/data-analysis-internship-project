"use client";

import { useEffect, useRef, useState } from "react";
import { CloudDownload, FlaskConical, KeyRound, RefreshCw, Upload } from "lucide-react";
import { useFilters } from "@/components/filters/FilterProvider";
import { Badge, Button, Card, CardBody, CardHeader, Field, Input, Select, Tabs } from "@/components/ui/primitives";
import { ErrorState, Spinner, SuccessNote } from "@/components/ui/states";
import { MethodNote, PageHeader } from "@/components/widgets";
import { apiGet, apiPost, downloadUrl } from "@/lib/api";
import { relativeTime } from "@/lib/format";
import type { ImportRow } from "@/lib/types";
import { useApi } from "@/lib/useApi";

type Tab = "import" | "live" | "history" | "prefs";

interface Preview {
  filename: string; file_type: string; encoding: string | null; row_count: number; columns: string[];
  detection: { mapping: Record<string, string>; confidence: Record<string, string>; missing_required: string[];
    canonical_fields: string[]; required_fields: string[]; unmapped_source: string[] };
  country_hint: string | null; needs_country: boolean; preview: Record<string, string>[];
}

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>("import");
  return (
    <>
      <PageHeader title="Settings & Data Sources" description="Import datasets, collect live snapshots from the YouTube Data API, review processing history and set preferences." />
      <div className="mb-5"><Tabs value={tab} onChange={setTab} items={[
        { value: "import", label: "Import dataset" }, { value: "live", label: "Live YouTube API" },
        { value: "history", label: "Import history" }, { value: "prefs", label: "Preferences" }]} /></div>
      {tab === "import" && <ImportWizard onDone={() => setTab("history")} />}
      {tab === "live" && <LivePanel />}
      {tab === "history" && <History />}
      {tab === "prefs" && <Preferences />}
    </>
  );
}

/* ------------------------------------------------------------------ import wizard */
function ImportWizard({ onDone }: { onDone: () => void }) {
  const { refresh, meta } = useFilters();
  const [file, setFile] = useState<File | null>(null);
  const [catFile, setCatFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [country, setCountry] = useState("");
  const [source, setSource] = useState("upload");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [job, setJob] = useState<(ImportRow & { log: { step: string; level: string; message: string }[] }) | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const poll = useRef<ReturnType<typeof setInterval> | null>(null);
  useEffect(() => () => { if (poll.current) clearInterval(poll.current); }, []);

  const doPreview = async (f: File) => {
    setFile(f); setPreview(null); setJob(null); setErr(null); setBusy("Reading file…");
    try {
      const fd = new FormData();
      fd.append("file", f);
      const p = await apiPost<Preview>("/api/imports/preview", fd);
      setPreview(p);
      setMapping(p.detection.mapping);
      setCountry(p.country_hint ?? "");
    } catch (e) { setErr((e as Error).message); } finally { setBusy(null); }
  };

  const missing = preview ? preview.detection.required_fields.filter((f) => !mapping[f]) : [];
  const needsCountry = preview && !mapping.country && !country;
  const countryInvalid = country !== "" && !/^[A-Za-z]{2}$/.test(country);

  const runImport = async () => {
    if (!file || !preview) return;
    setErr(null); setBusy("Uploading…");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("column_mapping", JSON.stringify(mapping));
      fd.append("source_type", source);
      if (country) fd.append("country", country.toUpperCase());
      if (catFile) fd.append("category_file", catFile);
      const r = await apiPost<{ import_id: number }>("/api/imports", fd);
      setBusy("Processing — cleaning, storing and classifying sentiment…");
      poll.current = setInterval(async () => {
        try {
          const s = await apiGet<ImportRow & { log: { step: string; level: string; message: string }[] }>(`/api/imports/${r.import_id}`);
          if (s.status !== "processing") {
            if (poll.current) clearInterval(poll.current);
            setJob(s); setBusy(null); refresh();
          }
        } catch (e) { if (poll.current) clearInterval(poll.current); setErr((e as Error).message); setBusy(null); }
      }, 1200);
    } catch (e) { setErr((e as Error).message); setBusy(null); }
  };

  const loadDemo = async () => {
    setErr(null); setBusy("Loading synthetic demo data…");
    try { await apiPost("/api/demo/load"); refresh(); onDone(); } catch (e) { setErr((e as Error).message); } finally { setBusy(null); }
  };

  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card className="xl:col-span-2">
        <CardHeader title="1 · Choose a file" subtitle="CSV, TSV or Excel · Kaggle “Trending YouTube Video Statistics” format works out of the box" />
        <CardBody>
          <div role="button" tabIndex={0} onClick={() => inputRef.current?.click()} onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) doPreview(f); }}
            className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-line-strong bg-bg-raised/50 px-6 py-10 text-center hover:border-electric/50">
            <Upload className="h-6 w-6 text-electric" />
            <p className="text-sm text-ink">{file ? file.name : "Drop a file here or click to browse"}</p>
            <p className="text-2xs text-ink-faint">The original file is stored unchanged; a cleaned copy is created separately.</p>
            <input ref={inputRef} data-testid="file-input" type="file" accept=".csv,.tsv,.txt,.xlsx,.xls,.xlsm" className="hidden"
              onChange={(e) => { const f = e.target.files?.[0]; if (f) doPreview(f); }} />
          </div>
          {busy && <p className="mt-3 flex items-center gap-2 text-xs text-ink-muted" aria-live="polite"><Spinner />{busy}</p>}
          {err && <div className="mt-3"><ErrorState message={err} /></div>}
        </CardBody>

        {preview && (
          <>
            <CardHeader title="2 · Map columns" subtitle={`${preview.row_count.toLocaleString()} rows · ${preview.file_type}${preview.encoding ? ` · ${preview.encoding}` : ""} · detected automatically, adjust if needed`} />
            <CardBody>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {preview.detection.canonical_fields.filter((f) => f !== "source_type").map((f) => (
                  <Field key={f} label={`${f}${preview.detection.required_fields.includes(f) ? " *" : ""}`}
                    hint={preview.detection.confidence[f] ? `auto: ${preview.detection.confidence[f]}` : undefined}>
                    <Select aria-label={`Source column for ${f}`} value={mapping[f] ?? ""} onChange={(e) => setMapping((m) => {
                      const n = { ...m }; if (e.target.value) n[f] = e.target.value; else delete n[f]; return n; })}>
                      <option value="">— not mapped —</option>
                      {preview.columns.map((c) => <option key={c} value={c}>{c}</option>)}
                    </Select>
                  </Field>
                ))}
              </div>
              {missing.length > 0 && <p role="alert" className="mt-3 text-xs text-neg">Required fields not mapped: {missing.join(", ")}</p>}
            </CardBody>
            <CardHeader title="3 · Preview" subtitle="First rows exactly as uploaded" />
            <div className="max-h-72 overflow-auto px-2 pb-3">
              <table className="data"><thead><tr>{preview.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                <tbody>{preview.preview.slice(0, 10).map((r, i) => (<tr key={i}>{preview.columns.map((c) => <td key={c} className="max-w-[220px] truncate">{String(r[c] ?? "")}</td>)}</tr>))}</tbody></table>
            </div>
          </>
        )}
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader title="Import options" />
          <CardBody className="space-y-3">
            <Field label="Country (ISO code)" hint={preview?.country_hint ? `Detected from file name: ${preview.country_hint}` : "Used when the file has no country column"}>
              <Input value={country} maxLength={2} placeholder="e.g. US" aria-invalid={countryInvalid} onChange={(e) => setCountry(e.target.value.toUpperCase())} />
            </Field>
            {countryInvalid && <p role="alert" className="text-xs text-neg">Use a two-letter ISO code such as US, GB or IN.</p>}
            <Field label="Source type">
              <Select value={source} onChange={(e) => setSource(e.target.value)}>
                <option value="upload">Uploaded dataset</option><option value="kaggle">Kaggle historical dataset</option><option value="demo">Demo / synthetic</option>
              </Select>
            </Field>
            <Field label="Category mapping (optional)" hint="Kaggle XX_category_id.json to override default category names">
              <Input type="file" accept=".json" onChange={(e) => setCatFile(e.target.files?.[0] ?? null)} className="pt-1.5 text-xs" />
            </Field>
            <Button className="w-full" disabled={!preview || missing.length > 0 || !!needsCountry || countryInvalid || !!busy} onClick={runImport}>
              {busy ? <Spinner /> : <Upload className="h-4 w-4" />}Import & process
            </Button>
            {needsCountry && <p className="text-xs text-gold">Map a country column or enter a country code.</p>}
          </CardBody>
        </Card>
        {job && (
          <Card>
            <CardHeader title={`Import #${job.id} ${job.status}`} action={<Badge tone={job.status === "completed" ? "pos" : "neg"}>{job.status}</Badge>} />
            <CardBody className="space-y-2">
              {job.status === "completed" ? (
                <SuccessNote>{job.rows_in?.toLocaleString()} rows in → <strong>{job.rows_retained?.toLocaleString()}</strong> retained,
                  {" "}{job.rows_removed?.toLocaleString()} removed, {job.rows_modified?.toLocaleString()} modified.</SuccessNote>
              ) : <p className="text-xs text-neg">{job.error}</p>}
              {Object.entries(job.removed_by_reason ?? {}).map(([k, v]) => (
                <p key={k} className="flex justify-between text-xs text-ink-muted"><span>{k.replace(/_/g, " ")}</span><span className="font-mono">{v}</span></p>))}
              <details className="text-xs text-ink-muted"><summary className="cursor-pointer text-ink">Cleaning log ({job.log.length})</summary>
                <ul className="mt-2 space-y-1">{job.log.map((l, i) => <li key={i}><Badge tone={l.level === "warning" ? "gold" : l.level === "error" ? "neg" : "default"}>{l.step}</Badge> {l.message}</li>)}</ul></details>
              {job.status === "completed" && <a href={downloadUrl(`/api/imports/${job.id}/cleaned`)} className="text-xs text-electric underline">Download cleaned dataset</a>}
            </CardBody>
          </Card>
        )}
        <Card>
          <CardHeader title="No data yet?" subtitle="Load the bundled sample to try every feature" />
          <CardBody className="space-y-2">
            <MethodNote>The demo files are <strong>synthetic</strong>. They are tagged “demo” everywhere, and reports built on them say so.</MethodNote>
            <Button variant="outline" className="w-full" onClick={loadDemo} disabled={!!busy || meta?.has_demo_data}>
              <FlaskConical className="h-4 w-4" />{meta?.has_demo_data ? "Demo data already loaded" : "Load demo data"}
            </Button>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ live API */
function LivePanel() {
  const { meta, refresh } = useFilters();
  const status = useApi<{ configured: boolean; quota: { used: number; budget: number; remaining: number }; note: string }>("/api/youtube/status");
  const history = useApi<{ id: number; country: string; category_id: number | null; requested_at: string; status: string; items: number; quota_units: number; error: string | null }[]>("/api/youtube/collections");
  const [region, setRegion] = useState("US");
  const [category, setCategory] = useState("");
  const [pages, setPages] = useState(2);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  const fetchNow = async () => {
    setBusy(true); setErr(null); setOk(null);
    try {
      const r = await apiPost<{ items: number; collected_at: string; note: string }>("/api/youtube/collect",
        { region: region.toUpperCase(), category_id: category ? Number(category) : null, max_pages: pages });
      setOk(`Stored ${r.items} videos as a snapshot taken ${relativeTime(r.collected_at)}. ${r.note}`);
      history.reload(); status.reload(); refresh();
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };

  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card>
        <CardHeader title="Fetch current most-popular videos" subtitle="videos.list · chart=mostPopular · official API only" />
        <CardBody className="space-y-3">
          {status.data && !status.data.configured && (
            <div className="rounded-lg border border-gold/30 bg-gold/5 p-3 text-xs text-ink-muted">
              <p className="mb-1 flex items-center gap-1.5 font-medium text-gold"><KeyRound className="h-3.5 w-3.5" />API key not configured</p>
              Set <code className="text-ink">YOUTUBE_API_KEY</code> in <code className="text-ink">backend/.env</code> and restart the API. The key stays on the server and is never sent to the browser.
            </div>
          )}
          <Field label="Region (ISO code)"><Input value={region} maxLength={2} onChange={(e) => setRegion(e.target.value.toUpperCase())} /></Field>
          <Field label="Category (optional)" hint="Some categories are not available for mostPopular in every region">
            <Select value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">All categories</option>
              {[[1, "Film & Animation"], [10, "Music"], [17, "Sports"], [20, "Gaming"], [22, "People & Blogs"], [23, "Comedy"], [24, "Entertainment"],
                [25, "News & Politics"], [26, "Howto & Style"], [27, "Education"], [28, "Science & Technology"]].map(([id, n]) => <option key={id} value={id}>{n}</option>)}
            </Select>
          </Field>
          <Field label="Pages (50 videos each, 1 quota unit each)"><Select value={pages} onChange={(e) => setPages(Number(e.target.value))}>
            {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{n} page{n > 1 ? "s" : ""} · up to {n * 50} videos</option>)}</Select></Field>
          <Button className="w-full" onClick={fetchNow} disabled={busy || !status.data?.configured || !/^[A-Z]{2}$/.test(region)}>
            {busy ? <Spinner /> : <CloudDownload className="h-4 w-4" />}Fetch snapshot
          </Button>
          {err && <p role="alert" className="text-xs text-neg">{err}</p>}
          {ok && <SuccessNote>{ok}</SuccessNote>}
          {status.data && <p className="text-2xs text-ink-faint">Local quota tracker: {status.data.quota.used} / {status.data.quota.budget} units used today.</p>}
        </CardBody>
      </Card>
      <Card className="xl:col-span-2">
        <CardHeader title="Collection history" action={<Button variant="ghost" size="icon" aria-label="Reload history" onClick={history.reload}><RefreshCw className="h-4 w-4" /></Button>} />
        <div className="px-2 pb-3">
          <table className="data"><thead><tr><th>When</th><th>Region</th><th>Category</th><th className="text-right">Videos</th><th className="text-right">Quota</th><th>Status</th></tr></thead>
            <tbody>
              {(history.data ?? []).length === 0 && <tr><td colSpan={6} className="py-6 text-center text-xs text-ink-faint">No live collections yet.</td></tr>}
              {(history.data ?? []).map((h) => (<tr key={h.id}><td className="text-xs">{relativeTime(h.requested_at)}</td><td>{h.country}</td><td>{h.category_id ?? "all"}</td>
                <td className="text-right font-mono">{h.items}</td><td className="text-right font-mono">{h.quota_units}</td>
                <td><Badge tone={h.status === "completed" ? "pos" : h.status === "failed" ? "neg" : "gold"} title={h.error ?? undefined}>{h.status}</Badge></td></tr>))}
            </tbody></table>
        </div>
        <CardBody><MethodNote>Each fetch stores a timestamped snapshot of YouTube’s <em>current</em> most-popular chart — it is not a full history of trending.
          Schedule regular fetches (e.g. daily) to build duration and time-series data. Snapshots on the same day replace earlier ones for that day.
          {meta && ` Data last updated ${relativeTime(meta.last_updated)}.`}</MethodNote></CardBody>
      </Card>
    </div>
  );
}

/* ------------------------------------------------------------------ history & prefs */
function History() {
  const state = useApi<ImportRow[]>("/api/imports");
  return (
    <Card>
      <CardHeader title="Dataset imports" subtitle="Every import with its row accounting — no rows are discarded silently"
        action={<Button variant="ghost" size="icon" aria-label="Reload" onClick={state.reload}><RefreshCw className="h-4 w-4" /></Button>} />
      <div className="overflow-x-auto px-2 pb-3">
        {state.error ? <ErrorState message={state.error} onRetry={state.reload} /> : (
          <table className="data"><thead><tr><th>#</th><th>File</th><th>Source</th><th>Status</th><th className="text-right">Rows in</th><th className="text-right">Retained</th>
            <th className="text-right">Removed</th><th className="text-right">Modified</th><th>Removal reasons</th><th>When</th><th /></tr></thead>
            <tbody>
              {(state.data ?? []).length === 0 && <tr><td colSpan={11} className="py-6 text-center text-xs text-ink-faint">No imports yet.</td></tr>}
              {(state.data ?? []).map((i) => (<tr key={i.id}>
                <td className="font-mono text-ink-faint">{i.id}</td><td className="text-ink">{i.filename}</td>
                <td><Badge tone={i.source_type === "demo" ? "gold" : "default"}>{i.source_type}</Badge></td>
                <td><Badge tone={i.status === "completed" ? "pos" : i.status === "failed" ? "neg" : "gold"} title={i.error ?? undefined}>{i.status}</Badge></td>
                <td className="text-right font-mono">{i.rows_in?.toLocaleString() ?? "—"}</td><td className="text-right font-mono">{i.rows_retained?.toLocaleString() ?? "—"}</td>
                <td className="text-right font-mono">{i.rows_removed?.toLocaleString() ?? "—"}</td><td className="text-right font-mono">{i.rows_modified?.toLocaleString() ?? "—"}</td>
                <td className="max-w-[260px] text-2xs">{Object.entries(i.removed_by_reason ?? {}).map(([k, v]) => `${k.replace(/_/g, " ")}: ${v}`).join(" · ") || (i.error ?? "—")}</td>
                <td className="whitespace-nowrap text-xs">{relativeTime(i.finished_at ?? i.created_at)}</td>
                <td>{i.status === "completed" && <a className="text-xs text-electric underline" href={downloadUrl(`/api/imports/${i.id}/cleaned`)}>cleaned CSV</a>}</td>
              </tr>))}
            </tbody></table>)}
      </div>
    </Card>
  );
}

function Preferences() {
  const { timezone, setTimezone, meta, refresh } = useFilters();
  const [token, setToken] = useState("");
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { try { setToken(window.localStorage.getItem("trendlens.adminToken") ?? ""); } catch { /* ignore */ } }, []);
  const save = () => {
    try { if (token) window.localStorage.setItem("trendlens.adminToken", token); else window.localStorage.removeItem("trendlens.adminToken"); } catch { /* ignore */ }
    setSaved(true); setTimeout(() => setSaved(false), 1500);
  };
  const recompute = async () => {
    setBusy(true); setMsg(null);
    try { const r = await apiPost<{ classified: number; model: string }>("/api/sentiment/recompute"); setMsg(`Re-classified ${r.classified} titles with ${r.model}.`); refresh(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card><CardHeader title="Display" />
        <CardBody className="space-y-3">
          <Field label="Time zone for hour-of-day charts"><Select value={timezone} onChange={(e) => setTimezone(e.target.value)}>
            {["UTC", "America/Los_Angeles", "America/New_York", "Europe/London", "Europe/Berlin", "Asia/Kolkata", "Asia/Tokyo", "Australia/Sydney"].map((z) => <option key={z}>{z}</option>)}
          </Select></Field>
        </CardBody></Card>
      <Card><CardHeader title="Write access" subtitle="Only needed if the server sets ADMIN_TOKEN" />
        <CardBody className="space-y-3">
          <Field label="Admin token" hint="Stored in this browser only and sent as X-Admin-Token on imports, fetches and reports">
            <Input type="password" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
          </Field>
          <Button variant="outline" onClick={save}>{saved ? "Saved" : "Save token"}</Button>
        </CardBody></Card>
      <Card><CardHeader title="Sentiment model" subtitle={`Active primary model: ${meta?.sentiment_model ?? "—"}`} />
        <CardBody className="space-y-3">
          <MethodNote>The backend picks the best installed model (SENTIMENT_BACKEND=auto): multilingual transformer → VADER → built-in English lexicon.
            After installing a better model, re-run classification for all titles.</MethodNote>
          <Button variant="outline" onClick={recompute} disabled={busy}>{busy ? <Spinner /> : <RefreshCw className="h-4 w-4" />}Re-classify all titles</Button>
          {msg && <p className="text-xs text-ink-muted">{msg}</p>}
        </CardBody></Card>
    </div>
  );
}
