import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://127.0.0.1:3000",
    channel: process.env.PW_CHANNEL || "msedge",
    headless: true,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "edge-desktop",
      use: { viewport: { width: 1440, height: 900 } },
    },
  ],
});
