/**
 * Playwright config of the trailer harness (T-0247/T-0250) - separate from `playwright.config.ts`
 * on purpose: `npm run e2e` must never pick up the trailer specs.
 *
 * Same isolated servers as the E2E suite (backend :8100 from `scripts/e2e_server.py`, Vite :5273
 * with `CUSTODIAN_BACKEND`), so a game on :8000/:5173 and `saves/` are untouched.
 *
 * `KIND` selects the spec:
 * - unset (or anything but `live`): `capture.trailer.ts`, the dev-page animation shots, one
 *   screenshot per frozen frame in a 1920x1080 window;
 * - `KIND=live`: `live.trailer.ts`, the real game shots. That spec launches its own headed
 *   Chromium at 1920x1080 and records the page through CDP `Page.startScreencast`, so this
 *   config's viewport does not apply to it.
 *
 * One worker, one game: the backend holds a single state.
 */
import { defineConfig, devices } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { BACKEND_PORT, FRONTEND_PORT } from "./live/ports";

const FRONTEND_DIR = fileURLToPath(new URL("..", import.meta.url));
const REPO_DIR = fileURLToPath(new URL("../..", import.meta.url));
const KIND = process.env.KIND?.trim();
const SPEC =
  KIND === "cinema"
    ? /cinema\.trailer\.ts$/
    : KIND === "live"
      ? /live\.trailer\.ts$/
      : /capture\.trailer\.ts$/;

export default defineConfig({
  testDir: ".",
  testMatch: SPEC,
  // One stateful backend, one window, one shot after another.
  workers: 1,
  fullyParallel: false,
  // A frame-per-navigation shot of 9 s is ~270 reloads; no timeout of its own.
  timeout: 0,
  reporter: [["list"]],
  outputDir: fileURLToPath(new URL("../test-results/trailer/", import.meta.url)),
  use: {
    baseURL: `http://localhost:${FRONTEND_PORT}`,
    viewport: KIND === "cinema" ? null : { width: 1920, height: 1080 },
    video: "off",
    trace: "off",
    screenshot: "off",
  },
  projects: [
    KIND === "cinema"
      ? {
          // The cinema spec opens its own fullscreen window (`live/gpuCapture.ts`): the page
          // takes the real window size, so no viewport or device scale may be injected.
          name: "trailer",
          use: { viewport: null, video: "off", trace: "off", screenshot: "off" },
        }
      : {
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
      // `--bots`: BOT seats play by themselves (shot 41); HUMAN-seat fixtures are unaffected.
      command: `uv run python scripts/e2e_server.py --port ${BACKEND_PORT} --bots`,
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
