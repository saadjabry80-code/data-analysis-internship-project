"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, CalendarClock, ChevronsLeft, ChevronsRight, Clock4, FileText, Globe2, LayoutDashboard,
  MessageSquareText, PlaySquare, Settings, Table2 } from "lucide-react";
import { cn } from "@/lib/utils";

export const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/videos", label: "Trending Videos", icon: PlaySquare },
  { href: "/categories", label: "Category Analytics", icon: BarChart3 },
  { href: "/sentiment", label: "Sentiment Intelligence", icon: MessageSquareText },
  { href: "/regions", label: "Regional Comparison", icon: Globe2 },
  { href: "/duration", label: "Trending Duration", icon: Clock4 },
  { href: "/time", label: "Time Analytics", icon: CalendarClock },
  { href: "/explorer", label: "Data Explorer", icon: Table2 },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/settings", label: "Settings", icon: Settings },
] as const;

export function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar({ collapsed, onToggle, mobileOpen, onNavigate }: {
  collapsed: boolean; onToggle: () => void; mobileOpen: boolean; onNavigate: () => void;
}) {
  const pathname = usePathname() || "/";
  return (
    <>
      {mobileOpen && <div className="fixed inset-0 z-30 bg-black/60 lg:hidden" onClick={onNavigate} aria-hidden />}
      <aside
        aria-label="Main navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex flex-col border-r border-line bg-bg-raised/95 backdrop-blur transition-all duration-200",
          collapsed ? "lg:w-[68px]" : "lg:w-60", "w-64",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0",
        )}
      >
        <div className={cn("flex h-14 items-center gap-2.5 border-b border-line px-4", collapsed && "lg:justify-center lg:px-0")}>
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-gold to-[#a8761a] shadow-[0_0_18px_-4px_rgba(212,165,55,.7)]">
            <svg viewBox="0 0 24 24" className="h-4 w-4 text-bg" fill="currentColor" aria-hidden>
              <path d="M4 18 9.5 11l3.5 4 7-9v12z" />
            </svg>
          </div>
          <span className={cn("font-semibold tracking-tight text-ink", collapsed && "lg:hidden")}>
            Trend<span className="text-gold">Lens</span>
          </span>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto p-2.5">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = isActive(pathname, href);
            return (
              <Link key={href} href={href} onClick={onNavigate} title={collapsed ? label : undefined}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                  active ? "bg-electric-soft text-ink" : "text-ink-muted hover:bg-bg-hover hover:text-ink",
                  collapsed && "lg:justify-center lg:px-0",
                )}>
                {active && <span className="absolute left-0 top-1.5 bottom-1.5 w-0.5 rounded-full bg-electric" />}
                <Icon className={cn("h-[18px] w-[18px] shrink-0", active ? "text-electric" : "text-ink-faint group-hover:text-ink-muted")} />
                <span className={cn("truncate", collapsed && "lg:hidden")}>{label}</span>
              </Link>
            );
          })}
        </nav>
        <button onClick={onToggle} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="hidden h-11 items-center justify-center gap-2 border-t border-line text-xs text-ink-faint hover:text-ink lg:flex">
          {collapsed ? <ChevronsRight className="h-4 w-4" /> : <><ChevronsLeft className="h-4 w-4" />Collapse</>}
        </button>
      </aside>
    </>
  );
}
