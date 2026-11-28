"use client";

import { useEffect, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { FlaskConical } from "lucide-react";
import { FilterProvider, useFilters } from "@/components/filters/FilterProvider";
import { readLocal, writeLocal, cn } from "@/lib/utils";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

function DemoBanner() {
  const { meta, filters, patch } = useFilters();
  if (!meta?.has_demo_data) return null;
  const real = meta.sources.filter((s) => s.source_type !== "demo").map((s) => s.source_type);
  const excluding = filters.source.length > 0 && !filters.source.includes("demo");
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-gold/20 bg-gold/[.07] px-4 py-2 text-xs text-gold lg:px-6">
      <FlaskConical className="h-3.5 w-3.5" />
      <span>
        {excluding ? "Demo data is loaded but excluded by the source filter." :
          "Includes SYNTHETIC demo data — charts built from it are illustrative, not real YouTube statistics."}
      </span>
      {real.length > 0 && !excluding && (
        <button className="underline underline-offset-2 hover:text-ink" onClick={() => patch({ source: real })}>
          Show real data only
        </button>
      )}
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const pathname = usePathname();
  useEffect(() => setCollapsed(readLocal("trendlens.sidebar", false)), []);
  useEffect(() => setMobileOpen(false), [pathname]);
  return (
    <FilterProvider>
      <div className="min-h-screen">
        <Sidebar collapsed={collapsed} mobileOpen={mobileOpen} onNavigate={() => setMobileOpen(false)}
          onToggle={() => { setCollapsed((c) => { writeLocal("trendlens.sidebar", !c); return !c; }); }} />
        <div className={cn("transition-[padding] duration-200", collapsed ? "lg:pl-[68px]" : "lg:pl-60")}>
          <Topbar onMenu={() => setMobileOpen(true)} />
          <DemoBanner />
          <main className="mx-auto max-w-[1600px] px-4 py-6 lg:px-6">{children}</main>
        </div>
      </div>
    </FilterProvider>
  );
}
