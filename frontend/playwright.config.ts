import { defineConfig } from "@playwright/test";

// Runs against a stack that is already up in demo mode (see README).
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 60_000,
  reporter: "list",
  outputDir: process.env.E2E_OUTPUT ?? "test-results",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000",
    channel: process.env.E2E_CHANNEL, // e.g. "msedge" or "chrome" to use an installed browser
    trace: "retain-on-failure",
  },
});
