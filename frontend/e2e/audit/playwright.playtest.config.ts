/*
 * T-0344 — the agent playtest harness's own Playwright config.
 *
 * Same two isolated servers as `playwright.audit.config.ts` (backend :8100, frontend :5273),
 * but the backend runs the bot loop (`--bots`, no seeded saves): each test creates an all-BOT
 * game through the API and photographs the table for every state change until the game ends
 * (see `playtest.playtest.ts`). One worker, 4 h per test: a full bot game is the unit here.
 * T-0736: the bot spec (`E2E_BOT`, default `greedy:explore=0.3`) is passed as `--bot`, the
 * monkey spec (`monkey.playtest.ts`) joins the run, and the server saves games into
 * `fuzz_reports/monkey/saves` so a failing monkey game can copy its save into the finding.
 *
 * The `.playtest.ts` suffix keeps the spec out of the windows sweep's audit glob and out of
 * the default e2e glob, so `npm run e2e` and `npm run e2e:windows` never collect it.
 * Run with `npm run e2e:playtest`.
 */
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";
import { MONKEY_SAVES_DIR } from "../fixtures";

const BACKEND_PORT = Number(process.env.E2E_BACKEND_PORT || 8100);
const FRONTEND_PORT = Number(process.env.E2E_FRONTEND_PORT || 5273);

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, "../..");
const REPO = path.resolve(FRONTEND, "..");
// T-0736: the monkey's bot seats play the app-tester greedy (explore=0.3); playtest inherits it.
// An explicitly empty E2E_BOT opts out of --bot (the backend's engine_config.json decides).
const rawBot = process.env.E2E_BOT;
const BOT_SPEC = rawBot === undefined ? "greedy:explore=0.3" : rawBot.trim();
const BOT_FLAG = BOT_SPEC ? ` --bot ${JSON.stringify(BOT_SPEC)}` : "";
export default defineConfig({
  testDir: ".",
  testMatch: "**/*.playtest.ts",
  // One backend holds one game state: the bot games run one at a time.
  workers: 1,
  fullyParallel: false,
  // One full bot game per test; the per-game budget is `PLAYTEST_MINUTES` in the spec.
  timeout: 4 * 60 * 60 * 1000,
  expect: { timeout: 20_000 },
  // No HTML report: the screenshots + sidecars under `fuzz_reports/playtest/` are the report.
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
      command: `uv run python scripts/e2e_server.py --port ${BACKEND_PORT} --bots${BOT_FLAG} --saves-dir ${JSON.stringify(MONKEY_SAVES_DIR)}`,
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
