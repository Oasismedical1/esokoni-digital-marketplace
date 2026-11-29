import { describe, expect, it } from "vitest";

import { cleanParams, toQueryString } from "@/lib/search-params";

describe("search filters in the address", () => {
  it("drops empty filters and keeps the rest", () => {
    const p = cleanParams({ q: "toyota", district: "", page: undefined });
    expect(p.q).toBe("toyota");
    expect("district" in p).toBe(false);
  });
  it("builds a query string", () => {
    expect(toQueryString({})).toBe("");
    expect(toQueryString({ q: "land" })).toContain("q=land");
  });
});
