import { defineConfig } from "@playwright/test";

const origin = "http://127.0.0.1:3110";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 360_000,
  expect: { timeout: 45_000 },
  use: {
    baseURL: origin,
    channel: process.env.VERITY_BROWSER_CHANNEL,
    trace: "retain-on-failure",
  },
  webServer: {
    command: "node e2e/start-production.mjs",
    url: origin,
    timeout: 240_000,
    stdout: "pipe",
    env: { BACKEND_ORIGIN: "http://127.0.0.1:8110", NEXT_TELEMETRY_DISABLED: "1" },
  },
});
