import path from "node:path";

import { defineConfig } from "vitest/config";

// Unit tests for ESOKONI's small helper functions. Run: npm test
export default defineConfig({
  resolve: { alias: { "@": path.resolve(__dirname, "src"), "server-only": path.resolve(__dirname, "tests/empty.ts") } },
  test: { include: ["tests/**/*.test.ts"], environment: "node" },
});
