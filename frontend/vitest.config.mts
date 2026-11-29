import path from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig } from "vitest/config";

const root = path.dirname(fileURLToPath(import.meta.url));

// Unit tests for ESOKONI's small helper functions. Run: npm test
// (.mts so Vite loads it as an ES module - no warning about CommonJS)
export default defineConfig({
  resolve: { alias: { "@": path.resolve(root, "src"), "server-only": path.resolve(root, "tests/empty.ts") } },
  test: { include: ["tests/**/*.test.ts"], environment: "node" },
});
