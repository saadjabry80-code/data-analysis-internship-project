"use client";

import { forwardRef, useEffect, useRef, useState, type ButtonHTMLAttributes, type HTMLAttributes,
  type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";
import { Check, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

/* Design-system primitives in the shadcn/ui style (owned source, Tailwind tokens). */

type Variant = "primary" | "secondary" | "ghost" | "outline" | "danger";
const variants: Record<Variant, string> = {
  primary: "bg-electric text-white hover:bg-electric/90 shadow-[0_0_0_1px_rgba(61,123,255,.4)]",
  secondary: "bg-bg-hover text-ink hover:bg-line-strong",
  ghost: "text-ink-muted hover:text-ink hover:bg-bg-hover",
  outline: "border border-line text-ink hover:bg-bg-hover hover:border-line-strong",
  danger: "bg-neg/15 text-neg hover:bg-neg/25",
};

export const Button = forwardRef<HTMLButtonElement, ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant; size?: "sm" | "md" | "icon";
}>(function Button({ className, variant = "primary", size = "md", ...props }, ref) {
  return (
    <button
      ref={ref}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-electric/60 disabled:opacity-50 disabled:pointer-events-none",
        size === "sm" && "h-8 px-3 text-xs", size === "md" && "h-9 px-4 text-sm", size === "icon" && "h-9 w-9",
        variants[variant], className)}
      {...props}
    />
  );
});

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-xl border border-line bg-bg-panel/80 animate-fade-in", className)} {...props} />;
}

export function CardHeader({ title, subtitle, action, className }: {
  title: ReactNode; subtitle?: ReactNode; action?: ReactNode; className?: string;
}) {
  return (
    <div className={cn("flex items-start justify-between gap-3 px-5 pt-4 pb-2", className)}>
      <div className="min-w-0">
        <h3 className="text-sm font-semibold text-ink tracking-tight">{title}</h3>
        {subtitle && <p className="mt-0.5 text-xs text-ink-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 pb-5", className)} {...props} />;
}

export function Badge({ className, tone = "default", ...props }: HTMLAttributes<HTMLSpanElement> & {
  tone?: "default" | "gold" | "blue" | "violet" | "pos" | "neg" | "neu";
}) {
  const tones = {
    default: "bg-bg-hover text-ink-muted border-line", gold: "bg-gold-soft text-gold border-gold/30",
    blue: "bg-electric-soft text-electric border-electric/30", violet: "bg-violet-soft text-violet border-violet/30",
    pos: "bg-pos/10 text-pos border-pos/30", neg: "bg-neg/10 text-neg border-neg/30", neu: "bg-neu/10 text-neu border-neu/30",
  };
  return <span className={cn("inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-2xs font-medium",
    tones[tone], className)} {...props} />;
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...props }, ref) {
  return <input ref={ref} className={cn("h-9 w-full rounded-lg border border-line bg-bg-raised px-3 text-sm text-ink",
    "placeholder:text-ink-faint focus:outline-none focus:border-electric/60 focus:ring-1 focus:ring-electric/40",
    "[color-scheme:dark]", className)} {...props} />;
});

export function Select({ className, children, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <div className="relative">
      <select className={cn("h-9 w-full appearance-none rounded-lg border border-line bg-bg-raised pl-3 pr-8 text-sm text-ink",
        "focus:outline-none focus:border-electric/60", className)} {...props}>{children}</select>
      <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-4 w-4 text-ink-faint" />
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-lg bg-bg-hover/70", className)} />;
}

export function Tabs<T extends string>({ value, onChange, items }: {
  value: T; onChange: (v: T) => void; items: { value: T; label: ReactNode }[];
}) {
  return (
    <div role="tablist" className="inline-flex rounded-lg border border-line bg-bg-raised p-0.5">
      {items.map((it) => (
        <button key={it.value} role="tab" aria-selected={value === it.value} onClick={() => onChange(it.value)}
          className={cn("rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
            value === it.value ? "bg-bg-hover text-ink shadow-sm" : "text-ink-muted hover:text-ink")}>
          {it.label}
        </button>
      ))}
    </div>
  );
}

/** Click-outside popover used by menus and multi-selects. */
export function Popover({ trigger, children, align = "left", className }: {
  trigger: (open: boolean, toggle: () => void) => ReactNode; children: ReactNode | ((close: () => void) => ReactNode);
  align?: "left" | "right"; className?: string;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDoc); document.removeEventListener("keydown", onKey); };
  }, [open]);
  const close = () => setOpen(false);
  return (
    <div ref={ref} className="relative">
      {trigger(open, () => setOpen((o) => !o))}
      {open && (
        <div className={cn("absolute z-40 mt-1.5 min-w-[14rem] rounded-xl border border-line-strong bg-bg-raised p-1.5",
          "shadow-2xl shadow-black/50 animate-fade-in", align === "right" ? "right-0" : "left-0", className)}>
          {typeof children === "function" ? children(close) : children}
        </div>
      )}
    </div>
  );
}

export function MultiSelect({ label, options, value, onChange, placeholder = "All", testId }: {
  label: string; options: { value: string; label: string; hint?: string }[]; value: string[];
  onChange: (v: string[]) => void; placeholder?: string; testId?: string;
}) {
  const [q, setQ] = useState("");
  const shown = options.filter((o) => o.label.toLowerCase().includes(q.toLowerCase()));
  const toggle = (v: string) => onChange(value.includes(v) ? value.filter((x) => x !== v) : [...value, v]);
  const summary = value.length === 0 ? placeholder : value.length === 1
    ? options.find((o) => o.value === value[0])?.label ?? value[0] : `${value.length} selected`;
  return (
    <Popover trigger={(open, toggleOpen) => (
      <button type="button" onClick={toggleOpen} data-testid={testId} aria-expanded={open} aria-label={label}
        className={cn("flex h-9 w-full items-center justify-between gap-2 rounded-lg border bg-bg-raised px-3 text-left text-sm",
          value.length ? "border-electric/40 text-ink" : "border-line text-ink-muted", "hover:border-line-strong")}>
        <span className="truncate"><span className="text-ink-faint">{label}: </span>{summary}</span>
        <ChevronDown className="h-4 w-4 shrink-0 text-ink-faint" />
      </button>
    )}>
      {options.length > 8 && (
        <Input autoFocus placeholder="Search…" value={q} onChange={(e) => setQ(e.target.value)} className="mb-1 h-8" />
      )}
      <div className="max-h-64 overflow-y-auto" role="listbox" aria-multiselectable>
        {shown.map((o) => (
          <button key={o.value} type="button" role="option" aria-selected={value.includes(o.value)} onClick={() => toggle(o.value)}
            className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm text-ink hover:bg-bg-hover">
            <span className={cn("flex h-4 w-4 items-center justify-center rounded border",
              value.includes(o.value) ? "border-electric bg-electric" : "border-line-strong")}>
              {value.includes(o.value) && <Check className="h-3 w-3 text-white" />}
            </span>
            <span className="flex-1 truncate">{o.label}</span>
            {o.hint && <span className="text-2xs text-ink-faint">{o.hint}</span>}
          </button>
        ))}
        {shown.length === 0 && <p className="px-2 py-3 text-xs text-ink-faint">No options</p>}
      </div>
      {value.length > 0 && (
        <button type="button" onClick={() => onChange([])} className="mt-1 w-full rounded-lg px-2 py-1.5 text-xs text-ink-muted hover:bg-bg-hover">
          Clear selection
        </button>
      )}
    </Popover>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: ReactNode }) {
  return (
    <label className="block space-y-1.5">
      <span className="text-xs font-medium text-ink-muted">{label}</span>
      {children}
      {hint && <span className="block text-2xs text-ink-faint">{hint}</span>}
    </label>
  );
}
