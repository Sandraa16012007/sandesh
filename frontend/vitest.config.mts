import { defineConfig } from "vitest/config";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig({
  root: resolve(__dirname),
  resolve: {
    alias: [
      { find: "@", replacement: resolve(__dirname) },
    ],
  },
  test: {
    root: resolve(__dirname),
    environment: "jsdom",
    include: ["**/*.{test,spec}.?(c|m)[jt]s?(x)"],
    setupFiles: [resolve(__dirname, "test/setup.tsx")],
    globals: true,
  },
});
