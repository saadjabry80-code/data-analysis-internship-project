import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Sidebar, NAV } from "@/components/layout/Sidebar";
import { MultiSelect } from "@/components/ui/primitives";
import { DataState } from "@/components/ui/states";
import { KpiCard, WordCloud } from "@/components/widgets";

describe("Sidebar navigation", () => {
  it("renders all ten sections and marks the active one", () => {
    (globalThis as { __pathname?: string }).__pathname = "/sentiment";
    render(<Sidebar collapsed={false} onToggle={() => {}} mobileOpen={false} onNavigate={() => {}} />);
    expect(NAV).toHaveLength(10);
    for (const item of NAV) expect(screen.getByRole("link", { name: item.label })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sentiment Intelligence" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Overview" })).not.toHaveAttribute("aria-current");
  });
  it("collapse button calls onToggle", async () => {
    const onToggle = vi.fn();
    render(<Sidebar collapsed={false} onToggle={onToggle} mobileOpen={false} onNavigate={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
    expect(onToggle).toHaveBeenCalledOnce();
  });
});

describe("MultiSelect filter", () => {
  it("toggles options and reports selection", async () => {
    const onChange = vi.fn();
    render(<MultiSelect label="Country" value={[]} onChange={onChange}
      options={[{ value: "US", label: "United States" }, { value: "GB", label: "United Kingdom" }]} />);
    await userEvent.click(screen.getByRole("button", { name: "Country" }));
    await userEvent.click(screen.getByRole("option", { name: /United Kingdom/ }));
    expect(onChange).toHaveBeenCalledWith(["GB"]);
  });
  it("summarises multiple selections", () => {
    render(<MultiSelect label="Country" value={["US", "GB"]} onChange={() => {}}
      options={[{ value: "US", label: "United States" }, { value: "GB", label: "United Kingdom" }]} />);
    expect(screen.getByRole("button", { name: "Country" })).toHaveTextContent("2 selected");
  });
});

describe("DataState", () => {
  const base = { reload: vi.fn() };
  it("shows error with retry", async () => {
    render(<DataState state={{ ...base, data: null, error: "boom", loading: false }}>{() => <p>ok</p>}</DataState>);
    expect(screen.getByRole("alert")).toHaveTextContent("boom");
    await userEvent.click(screen.getByRole("button", { name: /retry/i }));
    expect(base.reload).toHaveBeenCalled();
  });
  it("shows loading then empty then content", () => {
    const { rerender } = render(<DataState state={{ ...base, data: null, error: null, loading: true }}>{() => <p>ok</p>}</DataState>);
    expect(document.querySelector("[aria-busy=true]")).toBeTruthy();
    rerender(<DataState state={{ ...base, data: { n: 0 }, error: null, loading: false }} empty={(d) => d.n === 0}>{() => <p>ok</p>}</DataState>);
    expect(screen.getByText(/No data for the current filters/)).toBeInTheDocument();
    rerender(<DataState state={{ ...base, data: { n: 1 }, error: null, loading: false }} empty={(d) => d.n === 0}>{() => <p>ok</p>}</DataState>);
    expect(screen.getByText("ok")).toBeInTheDocument();
  });
});

describe("widgets", () => {
  it("KpiCard shows label and value", () => {
    render(<KpiCard label="Total views" value="1.2M" sub="peak" />);
    expect(screen.getByTestId("kpi-Total views")).toHaveTextContent("1.2M");
  });
  it("WordCloud scales font by count", () => {
    render(<WordCloud terms={[{ term: "music", count: 10 }, { term: "news", count: 1 }]} />);
    const big = screen.getByText("music");
    const small = screen.getByText("news");
    expect(parseFloat(big.style.fontSize)).toBeGreaterThan(parseFloat(small.style.fontSize));
  });
});
