/**
 * Playwright config of the trailer capture (T-0247) - separate from `playwright.config.ts` on
 * purpose: `npm run e2e` must never pick up the trailer spec.
 *
 * Same isolated servers as the E2E suite (backend :8100 from `scripts/e2e_server.py`, Vite :5273
 * with `CUSTODIAN_BACKEND`), so a game on :8000/:5173 and `saves/` are untouched.
 *
 * One worker, one browser window of exactly the video frame: 1920x1080 at deviceScaleFactor 1.
 * `trailer/capture.trailer.ts` screenshots that window frame by frame; `trailer/shots.ts` lists
 * what is filmed.
 */
import { defineConfig, devices } from "@playwright/test";
import { fileURLToPath } from "node:url";

const BACKEND_PORT = 8100;
const FRONTEND_PORT = 5273;
const FRONTEND_DIR = fileURLToPath(new URL("..", import.meta.url));
const REPO_DIR = fileURLToPath(new URL("../..", import.meta.url));

export default defineConfig({
  testDir: ".",
  testMatch: /capture\.trailer\.ts$/,
  // One stateful backend, one window, one shot after another.
  workers: 1,
  fullyParallel: false,
  // A frame-per-navigation shot of 9 s is ~270 reloads; no timeout of its own.
  timeout: 0,
  reporter: [["list"]],
  outputDir: fileURLToPath(new URL("../test-results/trailer/", import.meta.url)),
  use: {
    baseURL: `http://localhost:${FRONTEND_PORT}`,
    viewport: { width: 1920, height: 1080 },
    deviceScaleFactor: 1,
    video: "off",
    trace: "off",
    screenshot: "off",
  },
  projects: [
    {
      name: "trailer",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1920, height: 1080 },
        deviceScaleFactor: 1,
        video: "off",
        trace: "off",
        screenshot: "off",
      },
    },
  ],
  webServer: [
    {
      command: `uv run python scripts/e2e_server.py --port ${BACKEND_PORT}`,
      cwd: REPO_DIR,
      url: `http://127.0.0.1:${BACKEND_PORT}/docs`,
      reuseExistingServer: false,
      timeout: 180_000,
    },
    {
      command: `npx vite --port ${FRONTEND_PORT} --strictPort`,
      cwd: FRONTEND_DIR,
      url: `http://localhost:${FRONTEND_PORT}/`,
      env: { CUSTODIAN_BACKEND: `http://127.0.0.1:${BACKEND_PORT}` },
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
