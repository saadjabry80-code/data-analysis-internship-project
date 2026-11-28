"use client";

import dynamic from "next/dynamic";
import { Skeleton } from "@/components/ui/primitives";

/* Plotly loaded client-side only (it touches `window`). One themed wrapper for every chart. */

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Any = any;

const PlotlyComponent = dynamic(
  async () => {
    const Plotly = (await import("plotly.js-dist-min")).default;
    const factory = (await import("react-plotly.js/factory")).default;
    return factory(Plotly);
  },
  { ssr: false, loading: () => <Skeleton className="h-full w-full" /> },
);

export const COLORS = {
  blue: "#3d7bff", gold: "#d4a537", violet: "#9b7bff", teal: "#2dd4bf", red: "#f87171", slate: "#94a3b8",
  grid: "#1f222a", axis: "#5f6573", text: "#c9ccd5",
};
export const SERIES = ["#3d7bff", "#d4a537", "#9b7bff", "#2dd4bf", "#f87171", "#60a5fa", "#f59e0b", "#a78bfa",
  "#34d399", "#94a3b8", "#fb7185", "#38bdf8"];
export const SEQ_BLUE: [number, string][] = [[0, "#11141b"], [0.35, "#1e3a8a"], [0.7, "#3d7bff"], [1, "#bcd0ff"]];
export const SEQ_GOLD: [number, string][] = [[0, "#14130f"], [0.4, "#5c4614"], [0.75, "#d4a537"], [1, "#f6e2a8"]];

export function baseLayout(overrides: Any = {}): Any {
  const axis = { gridcolor: COLORS.grid, zerolinecolor: COLORS.grid, linecolor: COLORS.grid,
    tickfont: { color: COLORS.axis, size: 11 }, automargin: true };
  return {
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: "var(--font-sans), Inter, system-ui, sans-serif", color: COLORS.text, size: 12 },
    margin: { l: 48, r: 16, t: 8, b: 40 },
    hoverlabel: { bgcolor: "#171a21", bordercolor: "#2e323d", font: { color: "#e8e9ed", size: 12 } },
    legend: { orientation: "h", y: -0.18, font: { size: 11, color: COLORS.axis } },
    colorway: SERIES, bargap: 0.28, ...overrides,
    xaxis: { ...axis, ...(overrides.xaxis ?? {}) },
    yaxis: { ...axis, ...(overrides.yaxis ?? {}) },
  };
}

export function Plot({ data, layout, height = 300, className, ariaLabel }: {
  data: Any[]; layout?: Any; height?: number; className?: string; ariaLabel: string;
}) {
  return (
    <div className={className} style={{ height }} role="img" aria-label={ariaLabel}>
      <PlotlyComponent
        data={data}
        layout={baseLayout({ ...(layout ?? {}), height })}
        config={{ displaylogo: false, responsive: true, modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
          toImageButtonOptions: { format: "png", scale: 2 } }}
        useResizeHandler
        style={{ width: "100%", height: "100%" }}
      />
    </div>
  );
}
