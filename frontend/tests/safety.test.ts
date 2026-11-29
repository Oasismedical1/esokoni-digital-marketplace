import { describe, expect, it } from "vitest";

import { safeNext } from "@/lib/safe-next";

describe("safeNext (where to go after signing in)", () => {
  it("allows pages on ESOKONI", () => {
    expect(safeNext("/listings/ESK-1/plot")).toBe("/listings/ESK-1/plot");
  });
  it("refuses other websites and tricks", () => {
    expect(safeNext("https://evil.example")).toBe("/dashboard");
    expect(safeNext("//evil.example")).toBe("/dashboard");
    expect(safeNext("/\\evil.example")).toBe("/dashboard");
  });
  it("never loops back to the sign-in pages", () => {
    expect(safeNext("/auth/login")).toBe("/dashboard");
  });
  it("uses the fallback when empty", () => {
    expect(safeNext(null, "/")).toBe("/");
  });
});
