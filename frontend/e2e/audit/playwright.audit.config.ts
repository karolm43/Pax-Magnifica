/*
 * T-0256 — the audit sweep's own Playwright config, so `npm run e2e` stays as fast as today.
 *
 * Same two isolated servers as `playwright.config.ts` (backend :8100, frontend :5273), but the
 * backend seeds the night's saved games into its temporary saves directory:
 *
 *   scripts/e2e_server.py --port 8100 --seed-saves fuzz_reports/windows
 *
 * One worker: the backend holds ONE game, and every test loads its own save into it.
 * The specs live in `e2e/audit/*.audit.ts` (not `*.e2e.ts`, so the default config never picks
 * them up). Run with `npm run e2e:windows`; the gallery is built by `e2e/audit/gallery.mjs`.
 */
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

const BACKEND_PORT = Number(process.env.E2E_BACKEND_PORT || 8100);
const FRONTEND_PORT = Number(process.env.E2E_FRONTEND_PORT || 5273);

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, "../..");
const REPO = path.resolve(FRONTEND, "..");

export default defineConfig({
  testDir: ".",
  testMatch: "**/*.audit.ts",
  // One backend holds one game state: the sweep must load its saves one at a time.
  workers: 1,
  fullyParallel: false,
  timeout: 120_000,
  expect: { timeout: 20_000 },
  // No HTML report: the gallery (`fuzz_reports/windows/shots/index.html`) is the report.
  reporter: [["list"]],
  use: {
    baseURL: `http://localhost:${FRONTEND_PORT}`,
    trace: "off",
    screenshot: "off",
    video: "off",
    viewport: { width: 1920, height: 1080 },
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1920, height: 1080 } },
    },
  ],
  webServer: [
    {
      command: `uv run python scripts/e2e_server.py --port ${BACKEND_PORT} --seed-saves fuzz_reports/windows`,
      cwd: REPO,
      url: `http://127.0.0.1:${BACKEND_PORT}/docs`,
      reuseExistingServer: false,
      timeout: 300_000,
    },
    {
      command: `npx vite --port ${FRONTEND_PORT} --strictPort`,
      cwd: FRONTEND,
      url: `http://localhost:${FRONTEND_PORT}/`,
      env: { CUSTODIAN_BACKEND: `http://127.0.0.1:${BACKEND_PORT}` },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
