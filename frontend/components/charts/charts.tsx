"use client";

import { COLORS, Plot, SEQ_BLUE, SERIES } from "./Plot";
import { SENTIMENT_COLORS, compact } from "@/lib/format";
import type { Heatmap } from "@/lib/types";

/* Reusable chart recipes. Each takes plain arrays from the API — no data is invented here. */

export function LineChart({ x, series, height = 280, yTitle, ariaLabel }: {
  x: string[]; series: { name: string; y: (number | null)[]; color?: string; dash?: boolean; width?: number }[];
  height?: number; yTitle?: string; ariaLabel: string;
}) {
  return (
    <Plot ariaLabel={ariaLabel} height={height} data={series.map((s, i) => ({
      type: "scatter", mode: "lines", name: s.name, x, y: s.y,
      line: { color: s.color ?? SERIES[i], width: s.width ?? 2, dash: s.dash ? "dot" : "solid", shape: "spline", smoothing: 0.4 },
      hovertemplate: `%{x}<br>${s.name}: %{y:,.2f}<extra></extra>`,
    }))} layout={{ yaxis: { title: yTitle }, showlegend: series.length > 1, hovermode: "x unified" }} />
  );
}

export function BarChart({ labels, values, height = 300, horizontal = true, color = COLORS.blue, valueFormat = ",.0f",
  ariaLabel, text, xTitle }: {
  labels: string[]; values: (number | null)[]; height?: number; horizontal?: boolean; color?: string | string[];
  valueFormat?: string; ariaLabel: string; text?: string[]; xTitle?: string;
}) {
  const h = horizontal ? Math.max(height, labels.length * 26 + 40) : height;
  return (
    <Plot ariaLabel={ariaLabel} height={h} data={[{
      type: "bar", orientation: horizontal ? "h" : "v",
      x: horizontal ? values : labels, y: horizontal ? labels : values,
      marker: { color, line: { width: 0 } }, text, textposition: text ? "outside" : undefined,
      hovertemplate: `%{${horizontal ? "y" : "x"}}: %{${horizontal ? "x" : "y"}:${valueFormat}}<extra></extra>`,
    }]} layout={{
      yaxis: horizontal ? { autorange: "reversed" } : {}, xaxis: horizontal ? { title: xTitle } : { tickangle: -30 },
      margin: { l: horizontal ? 130 : 48, r: 24, t: 8, b: horizontal ? 36 : 80 },
    }} />
  );
}

export function GroupedBar({ labels, series, height = 300, ariaLabel, stacked = false, horizontal = false, percent = false }: {
  labels: string[]; series: { name: string; values: number[]; color?: string }[]; height?: number; ariaLabel: string;
  stacked?: boolean; horizontal?: boolean; percent?: boolean;
}) {
  return (
    <Plot ariaLabel={ariaLabel} height={horizontal ? Math.max(height, labels.length * 26 + 60) : height}
      data={series.map((s, i) => ({
        type: "bar", name: s.name, orientation: horizontal ? "h" : "v",
        x: horizontal ? s.values : labels, y: horizontal ? labels : s.values,
        marker: { color: s.color ?? SERIES[i] },
        hovertemplate: `%{${horizontal ? "y" : "x"}} · ${s.name}: %{${horizontal ? "x" : "y"}:${percent ? ".1%" : ",.2f"}}<extra></extra>`,
      }))}
      layout={{ barmode: stacked ? "stack" : "group", showlegend: true,
        yaxis: horizontal ? { autorange: "reversed" } : { tickformat: percent ? ".0%" : undefined },
        xaxis: horizontal ? { tickformat: percent ? ".0%" : undefined } : { tickangle: -25 },
        margin: { l: horizontal ? 120 : 48, r: 16, t: 8, b: horizontal ? 50 : 80 } }} />
  );
}

export function Donut({ labels, values, height = 260, ariaLabel, colors }: {
  labels: string[]; values: number[]; height?: number; ariaLabel: string; colors?: string[];
}) {
  return (
    <Plot ariaLabel={ariaLabel} height={height} data={[{
      type: "pie", hole: 0.62, labels, values, sort: false,
      marker: { colors: colors ?? labels.map((l, i) => SENTIMENT_COLORS[l] ?? SERIES[i]), line: { color: "#13151b", width: 2 } },
      textinfo: "percent", textfont: { color: "#0a0b0e", size: 11 },
      hovertemplate: "%{label}: %{value:,} (%{percent})<extra></extra>",
    }]} layout={{ showlegend: true, legend: { orientation: "v", x: 1, y: 0.5 }, margin: { l: 8, r: 8, t: 8, b: 8 } }} />
  );
}

export function HeatmapChart({ z, x, y, height = 260, ariaLabel, colorscale = SEQ_BLUE, zFormat = ",.0f", xTitle }: {
  z: number[][]; x: (string | number)[]; y: (string | number)[]; height?: number; ariaLabel: string;
  colorscale?: [number, string][]; zFormat?: string; xTitle?: string;
}) {
  return (
    <Plot ariaLabel={ariaLabel} height={height} data={[{
      type: "heatmap", z, x, y, colorscale, xgap: 2, ygap: 2,
      hovertemplate: `%{y} · %{x}: %{z:${zFormat}}<extra></extra>`,
      colorbar: { thickness: 10, outlinewidth: 0, tickfont: { color: COLORS.axis, size: 10 } },
    }]} layout={{ xaxis: { title: xTitle, showgrid: false, type: "category" },
      yaxis: { showgrid: false, autorange: "reversed", type: "category" }, margin: { l: 110, r: 16, t: 8, b: 60 } }} />
  );
}

export function PublishHeatmap({ hm, height = 260 }: { hm: Heatmap; height?: number }) {
  return (
    <HeatmapChart ariaLabel={`Publishing activity heatmap (${hm.tz})`} z={hm.z} x={Array.from({ length: 24 }, (_, i) => `${i}h`)}
      y={hm.weekdays} height={height} xTitle={`hour of day (${hm.tz})`} />
  );
}

export function Choropleth({ iso3, values, names, height = 340, ariaLabel, title, format = ",.0f" }: {
  iso3: string[]; values: number[]; names: string[]; height?: number; ariaLabel: string; title: string; format?: string;
}) {
  return (
    <Plot ariaLabel={ariaLabel} height={height} data={[{
      type: "choropleth", locationmode: "ISO-3", locations: iso3, z: values, text: names,
      colorscale: SEQ_BLUE, marker: { line: { color: "#0a0b0e", width: 0.5 } },
      hovertemplate: `%{text}<br>${title}: %{z:${format}}<extra></extra>`,
      colorbar: { thickness: 10, outlinewidth: 0, tickfont: { color: COLORS.axis, size: 10 } },
    }]} layout={{
      margin: { l: 0, r: 0, t: 0, b: 0 },
      geo: { bgcolor: "rgba(0,0,0,0)", showframe: false, showcoastlines: false, showland: true, landcolor: "#171a21",
        showcountries: true, countrycolor: "#262a33", projection: { type: "natural earth" }, lataxis: { range: [-58, 85] } },
    }} />
  );
}

export function Histogram({ bins, height = 260, ariaLabel }: {
  bins: { from: number; to: number; count: number }[]; height?: number; ariaLabel: string;
}) {
  return (
    <Plot ariaLabel={ariaLabel} height={height} data={[{
      type: "bar", x: bins.map((b) => `${compact(b.from, 0)}–${compact(b.to, 0)}`), y: bins.map((b) => b.count),
      marker: { color: COLORS.violet }, hovertemplate: "%{x} views: %{y:,} videos<extra></extra>",
    }]} layout={{ bargap: 0.05, xaxis: { tickangle: -40, title: "peak views (log-spaced bins)" }, yaxis: { title: "videos" },
      margin: { l: 48, r: 8, t: 8, b: 90 } }} />
  );
}

export function BoxPlot({ groups, height = 320, ariaLabel, yTitle }: {
  groups: { name: string; values: number[] }[]; height?: number; ariaLabel: string; yTitle?: string;
}) {
  return (
    <Plot ariaLabel={ariaLabel} height={height} data={groups.map((g, i) => ({
      type: "box", name: g.name, y: g.values, boxpoints: false, marker: { color: SERIES[i % SERIES.length] },
      line: { width: 1.5 },
    }))} layout={{ showlegend: false, yaxis: { title: yTitle }, xaxis: { tickangle: -30 }, margin: { l: 48, r: 8, t: 8, b: 90 } }} />
  );
}

export function Bubble({ x, y, size, labels, height = 340, ariaLabel, xTitle, yTitle, logX }: {
  x: number[]; y: number[]; size: number[]; labels: string[]; height?: number; ariaLabel: string;
  xTitle: string; yTitle: string; logX?: boolean;
}) {
  const max = Math.max(1, ...size);
  return (
    <Plot ariaLabel={ariaLabel} height={height} data={[{
      type: "scatter", mode: "markers+text", x, y, text: labels, textposition: "top center",
      textfont: { size: 10, color: COLORS.axis },
      marker: { size: size.map((s) => 10 + 40 * Math.sqrt(s / max)), color: SERIES.slice(0, labels.length),
        opacity: 0.75, line: { color: "#0a0b0e", width: 1 } },
      customdata: size, hovertemplate: `%{text}<br>${xTitle}: %{x:,.0f}<br>${yTitle}: %{y:.2f}<br>n=%{customdata}<extra></extra>`,
    }]} layout={{ xaxis: { title: xTitle, type: logX ? "log" : "linear" }, yaxis: { title: yTitle } }} />
  );
}
