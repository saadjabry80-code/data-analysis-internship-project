"use client";

import Link from "next/link";
import { AlertTriangle, CheckCircle2, DatabaseZap, Inbox, Loader2, RotateCcw } from "lucide-react";
import type { ReactNode } from "react";
import { Button, Card, Skeleton } from "./primitives";
import { cn } from "@/lib/utils";

export function LoadingBlock({ height = "h-64", label }: { height?: string; label?: string }) {
  return (
    <div className={cn("relative", height)} aria-busy="true" aria-live="polite">
      <Skeleton className="absolute inset-0" />
      {label && <span className="absolute inset-0 flex items-center justify-center text-xs text-ink-faint">{label}</span>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center justify-center gap-3 rounded-xl border border-neg/30 bg-neg/5 p-8 text-center">
      <AlertTriangle className="h-6 w-6 text-neg" />
      <div>
        <p className="text-sm font-medium text-ink">Couldn’t load this data</p>
        <p className="mt-1 max-w-md text-xs text-ink-muted">{message}</p>
      </div>
      {onRetry && <Button variant="outline" size="sm" onClick={onRetry}><RotateCcw className="h-3.5 w-3.5" />Retry</Button>}
    </div>
  );
}

export function EmptyState({ title, description, action, icon }: {
  title: string; description?: ReactNode; action?: ReactNode; icon?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-line p-10 text-center">
      {icon ?? <Inbox className="h-6 w-6 text-ink-faint" />}
      <div>
        <p className="text-sm font-medium text-ink">{title}</p>
        {description && <p className="mt-1 max-w-md text-xs text-ink-muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function NoDataYet() {
  return (
    <Card className="p-2">
      <EmptyState
        icon={<DatabaseZap className="h-7 w-7 text-gold" />}
        title="No data imported yet"
        description="Upload a Kaggle trending CSV/Excel file, fetch live data with your YouTube API key, or load the clearly-labelled synthetic demo dataset to explore the app."
        action={<Link href="/settings"><Button>Go to data sources</Button></Link>}
      />
    </Card>
  );
}

export function SuccessNote({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="flex items-start gap-2 rounded-lg border border-pos/30 bg-pos/5 px-3 py-2 text-xs text-ink">
      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-pos" />
      <div>{children}</div>
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-4 w-4 animate-spin", className)} />;
}

/** Wraps a data block with loading / error / empty states. */
export function DataState<T>({ state, height, empty, children }: {
  state: { data: T | null; error: string | null; loading: boolean; reload: () => void };
  height?: string; empty?: (d: T) => boolean; children: (d: T) => ReactNode;
}) {
  if (state.error) return <ErrorState message={state.error} onRetry={state.reload} />;
  if (state.loading && !state.data) return <LoadingBlock height={height} />;
  if (!state.data) return null;
  if (empty?.(state.data))
    return <EmptyState title="No data for the current filters" description="Try widening the date range or clearing filters." />;
  return <div className={cn(state.loading && "opacity-60 transition-opacity")}>{children(state.data)}</div>;
}
