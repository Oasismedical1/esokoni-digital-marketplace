import { describe, expect, it } from "vitest";

import { formatMoney, slugify, timeAgo } from "@/utils/format";

describe("formatMoney", () => {
  it("formats shillings with separators", () => {
    expect(formatMoney(32000000)).toBe("UGX 32,000,000");
    expect(formatMoney("2500000")).toBe("UGX 2,500,000");
  });
  it("is empty for missing or bad amounts", () => {
    expect(formatMoney(null)).toBe("");
    expect(formatMoney("")).toBe("");
    expect(formatMoney("abc")).toBe("");
  });
  it("accepts another currency", () => {
    expect(formatMoney(1000, "KES")).toBe("KES 1,000");
  });
});

describe("slugify", () => {
  it("makes readable advert addresses", () => {
    expect(slugify("Toyota Premio 2012, Soroti!")).toBe("toyota-premio-2012-soroti");
    expect(slugify("  Half acre plot -- titled ")).toBe("half-acre-plot-titled");
  });
  it("keeps addresses short", () => {
    expect(slugify("a".repeat(200)).length).toBeLessThanOrEqual(80);
  });
});

describe("timeAgo", () => {
  it("says how long ago", () => {
    const now = new Date("2026-11-29T12:00:00Z");
    expect(timeAgo("2026-11-29T11:55:00Z", now)).toMatch(/minute/);
    expect(timeAgo(null, now)).toBe("");
  });
});
