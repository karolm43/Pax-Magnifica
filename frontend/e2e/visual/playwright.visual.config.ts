/*
 * T-0748 — visual approval baselines for the official decision windows.
 *
 * Same two isolated servers as `playwright.audit.config.ts` (backend :8100, frontend :5273), but the
 * backend seeds the local-only, git-ignored fixture saves from `e2e/visual/saves/official`
 * (`--seed-saves` over the per-content `index.json` layout). One worker: the backend holds ONE game,
 * and every test loads its own save into it.
 *
 * The spec lives in `e2e/visual/windows.visual.ts` (not `*.e2e.ts`, so the default config never
 * picks it up). Each test screenshots the primary decision WINDOW ELEMENT at the 2560x1440
 * viewport (window placement is T-0741's job) and compares it with Playwright's own snapshot
 * mechanism: `frontend/e2e/visual/__baselines__/<kind-slug>.png`. Approve a changed baseline with
 * `npm run e2e:visual:approve` (`--update-snapshots`); the approve script's CLI flag overrides
 * `updateSnapshots: "none"` here, so a compare run never auto-approves a missing baseline and
 * never writes into `__baselines__`.
 *
 * Reports: HTML under `fuzz_reports/visual/report/`, diff/actual images under
 * `fuzz_reports/visual/test-results/`, and `fuzz_reports/visual/summary.json` written by
 * `summaryReporter.ts` (in-progress marker in `onBegin`, completed summary with FullResult status
 * in `onEnd`; gate row E / T-0749 reads it). `__baselines__/index.html` (the generated contact
 * sheet) is git-ignored.
 */
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

const BACKEND_PORT = Number(process.env.E2E_BACKEND_PORT || 8100);
const FRONTEND_PORT = Number(process.env.E2E_FRONTEND_PORT || 5273);

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, "../..");
const REPO = path.resolve(FRONTEND, "..");
const VISUAL_REPORTS = path.join(REPO, "fuzz_reports", "visual");

export default defineConfig({
  testDir: ".",
  testMatch: "**/*.visual.ts",
  outputDir: path.join(VISUAL_REPORTS, "test-results"),
  snapshotPathTemplate: "{testDir}/__baselines__/{arg}{ext}",
  // Compare runs never approve a missing baseline (`e2e:visual:approve` overrides this via CLI).
  updateSnapshots: "none",
  // One backend holds one game state: the run must load its saves one at a time.
  workers: 1,
  fullyParallel: false,
  timeout: 120_000,
  expect: { timeout: 20_000 },
  reporter: [
    ["list"],
    ["html", { outputFolder: path.join(VISUAL_REPORTS, "report"), open: "never" }],
    ["./summaryReporter.ts"],
  ],
  use: {
    trace: "off",
    screenshot: "off",
    video: "off",
    // Deterministic rasterisation: software compositing + grayscale text AA (no GPU layer drift).
    launchOptions: { args: ["--disable-lcd-text", "--disable-gpu"] },
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 2560, height: 1440 } },
    },
  ],
  webServer: [
    {
      command: `uv run python scripts/e2e_server.py --port ${BACKEND_PORT} --seed-saves frontend/e2e/visual/saves`,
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
