import { fileURLToPath } from "node:url";

import { defineConfig, devices } from "@playwright/test";

// End-to-end tests run the real application as `start.cmd` does: the built
// interface served by the backend, with a throwaway data directory.
const PORT = 8790;
const BASE_URL = `http://127.0.0.1:${String(PORT)}`;
const DATA_DIR = fileURLToPath(new URL("./node_modules/.tmp/e2e-data", import.meta.url));
const isCI = Boolean(process.env.CI);

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: isCI,
  retries: isCI ? 1 : 0,
  reporter: isCI ? [["github"], ["html", { open: "never" }]] : [["list"]],
  use: {
    baseURL: BASE_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: `npm run build:app && uv run --project ../backend --frozen python -m minecontrol --port ${String(PORT)}`,
    url: `${BASE_URL}/api/v1/health`,
    reuseExistingServer: !isCI,
    timeout: 120_000,
    env: { MINECONTROL_DATA_DIR: DATA_DIR },
    stdout: "ignore",
    stderr: "pipe",
  },
});
