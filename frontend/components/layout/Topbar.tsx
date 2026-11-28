"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Bell, BookOpen, CircleUserRound, Database, Menu, RefreshCw, Search, Settings } from "lucide-react";
import { useFilters } from "@/components/filters/FilterProvider";
import { Badge, Input, Popover } from "@/components/ui/primitives";
import { API_URL } from "@/lib/api";
import { relativeTime } from "@/lib/format";
import { useApi } from "@/lib/useApi";
import { cn } from "@/lib/utils";

interface Activity { kind: string; id: number; label: string; status: string; items: number | null; at: string; error: string | null }

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const router = useRouter();
  const { meta, refresh, metaError } = useFilters();
  const [q, setQ] = useState("");
  const [spinning, setSpinning] = useState(false);
  const activity = useApi<Activity[]>("/api/activity");
  const failed = (activity.data ?? []).filter((a) => a.status === "failed").length;

  const doRefresh = () => {
    setSpinning(true);
    refresh();
    setTimeout(() => setSpinning(false), 800);
  };

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-line bg-bg/85 px-4 backdrop-blur lg:px-6">
      <button className="text-ink-muted hover:text-ink lg:hidden" onClick={onMenu} aria-label="Open navigation">
        <Menu className="h-5 w-5" />
      </button>
      <form role="search" className="relative w-full max-w-md" onSubmit={(e) => {
        e.preventDefault();
        if (q.trim()) router.push(`/videos?q=${encodeURIComponent(q.trim())}`);
      }}>
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-ink-faint" />
        <Input aria-label="Search videos, channels or IDs" placeholder="Search videos, channels, IDs…" value={q}
          onChange={(e) => setQ(e.target.value)} className="pl-9" />
      </form>
      <div className="ml-auto flex items-center gap-1.5">
        <button onClick={doRefresh} title="Refresh data"
          className="hidden items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs text-ink-muted hover:bg-bg-hover hover:text-ink sm:flex">
          <span className={cn("h-1.5 w-1.5 rounded-full", metaError ? "bg-neg" : meta?.empty ? "bg-ink-faint" : "bg-pos")} />
          {metaError ? "API offline" : `Updated ${relativeTime(meta?.last_updated)}`}
          <RefreshCw className={cn("h-3.5 w-3.5", spinning && "animate-spin")} />
        </button>
        <Popover align="right" className="w-80" trigger={(_, toggle) => (
          <button onClick={toggle} aria-label="Notifications" className="relative rounded-lg p-2 text-ink-muted hover:bg-bg-hover hover:text-ink">
            <Bell className="h-[18px] w-[18px]" />
            {failed > 0 && <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-neg" />}
          </button>
        )}>
          <p className="px-2 pb-1.5 pt-1 text-xs font-semibold text-ink">Activity</p>
          <div className="max-h-80 overflow-y-auto">
            {(activity.data ?? []).length === 0 && <p className="px-2 py-4 text-xs text-ink-faint">No imports, collections or reports yet.</p>}
            {(activity.data ?? []).map((a) => (
              <div key={`${a.kind}-${a.id}`} className="flex items-start gap-2 rounded-lg px-2 py-2 hover:bg-bg-hover">
                <Database className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-faint" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs text-ink">{a.kind === "collection" ? `Live fetch · ${a.label}` : a.label}</p>
                  <p className="text-2xs text-ink-faint">{a.kind} · {relativeTime(a.at)}{a.items != null ? ` · ${a.items} rows` : ""}</p>
                  {a.error && <p className="mt-0.5 line-clamp-2 text-2xs text-neg">{a.error}</p>}
                </div>
                <Badge tone={a.status === "completed" ? "pos" : a.status === "failed" ? "neg" : "gold"}>{a.status}</Badge>
              </div>
            ))}
          </div>
        </Popover>
        <Popover align="right" trigger={(_, toggle) => (
          <button onClick={toggle} aria-label="User menu" className="rounded-lg p-1.5 text-ink-muted hover:bg-bg-hover hover:text-ink">
            <CircleUserRound className="h-6 w-6" />
          </button>
        )}>
          {(close) => (
            <div className="text-sm">
              <div className="border-b border-line px-2 pb-2 pt-1">
                <p className="font-medium text-ink">Local workspace</p>
                <p className="text-2xs text-ink-faint">Single-user mode · no account required</p>
              </div>
              <Link href="/settings" onClick={close} className="mt-1 flex items-center gap-2 rounded-lg px-2 py-1.5 text-ink-muted hover:bg-bg-hover hover:text-ink">
                <Settings className="h-4 w-4" />Settings & data sources
              </Link>
              <a href={`${API_URL}/docs`} target="_blank" rel="noreferrer" className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-ink-muted hover:bg-bg-hover hover:text-ink">
                <BookOpen className="h-4 w-4" />API documentation
              </a>
            </div>
          )}
        </Popover>
      </div>
    </header>
  );
}
