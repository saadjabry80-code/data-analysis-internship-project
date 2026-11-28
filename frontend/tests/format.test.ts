import { describe, expect, it } from "vitest";
import { compact, duration, pct, share } from "@/lib/format";
import { buildQuery } from "@/lib/api";
import { EMPTY_FILTERS, toQuery } from "@/components/filters/FilterProvider";

describe("format helpers", () => {
  it("compacts large numbers", () => {
    expect(compact(1_234_567)).toBe("1.2M");
    expect(compact(2_500_000_000)).toBe("2.5B");
    expect(compact(999)).toBe("999");
    expect(compact(null)).toBe("—");
  });
  it("formats percentages and shares", () => {
    expect(pct(3.14159)).toBe("3.14%");
    expect(share(0.256)).toBe("26%");
    expect(pct(Number.NaN)).toBe("—");
  });
  it("formats durations", () => {
    expect(duration(185)).toBe("3:05");
    expect(duration(3720)).toBe("1h 2m");
  });
});

describe("query building", () => {
  it("drops empty values and joins arrays", () => {
    expect(buildQuery({ a: "", b: undefined, c: ["US", "GB"], d: 0 })).toBe("?c=US%2CGB&d=0");
  });
  it("converts filter state to API params", () => {
    expect(toQuery(EMPTY_FILTERS)).toEqual({});
    expect(toQuery({ ...EMPTY_FILTERS, country: ["US"], min_views: "1000", min_engagement: "-1" }))
      .toEqual({ country: ["US"], min_views: "1000" });
  });
});
