import { defineConfig, devices } from "@playwright/test";

/* Requires the API on :8000 (empty database) and `npm run dev` or `npm start` on :3000. */
export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  fullyParallel: false,
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
  webServer: process.env.E2E_NO_SERVER ? undefined : {
    command: "npm run dev", url: "http://localhost:3000", reuseExistingServer: true, timeout: 120_000,
  },
});
