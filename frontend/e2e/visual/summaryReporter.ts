/*
 * T-0748 — writes `fuzz_reports/visual/summary.json` after / during the visual-approval run:
 *
 *   { date, status, result, total, expected, changed: [kind, ...], failed: [kind, ...] }
 *
 * `status` is `in-progress` while the run is going, `passed` only when the whole fixture set ran,
 * every test passed, the FullResult status is `passed`, and both lists are empty; `no-fixtures`
 * when the local fixture index is absent/empty (fresh clone before fixture generation); otherwise
 * `failed`. `result` records the raw FullResult.status. `total` / `expected` expose filtered runs
 * (`--grep` etc.): total != expected is not green.
 *
 * `changed` = a window kind differed from its approved baseline (or the baseline is missing);
 * `failed` = every other failure, plus skipped tests and run-level not-green markers (in-progress
 * marker, incomplete run, failed run status, missing fixtures). Gate row E (T-0749) turns red when
 * either list is non-empty or `status` is not `passed`.
 *
 * On approve runs (`--update-snapshots`, config `updateSnapshots !== "none"`) it also prunes
 * baseline PNG/sidecar orphans that no longer belong to a current fixture kind.
 */
import fs from "node:fs";
import path from "node:path";
import type {
  FullConfig,
  FullResult,
  Reporter,
  TestCase,
  TestResult,
} from "@playwright/test/reporter";
import { BASELINES, REPO, fixtureState, slugFor } from "./visualFixtures.mjs";

const SUMMARY = path.join(REPO, "fuzz_reports", "visual", "summary.json");
const FIXTURES_MISSING =
  "missing fixtures: frontend/e2e/visual/saves/official/index.json — run npm run e2e:visual:fixtures";

const SCREENSHOT_FAILURE = /toHaveScreenshot|Screenshot comparison failed|snapshot doesn't exist/i;

type Summary = {
  date: string;
  status: "in-progress" | "passed" | "failed" | "no-fixtures";
  result: string | null;
  total: number;
  expected: number;
  changed: string[];
  failed: string[];
};

function writeSummary(summary: Summary): void {
  fs.mkdirSync(path.dirname(SUMMARY), { recursive: true });
  fs.writeFileSync(SUMMARY, `${JSON.stringify(summary, null, 2)}\n`, "utf8");
}

export default class VisualSummaryReporter implements Reporter {
  private total = 0;
  private changed: string[] = [];
  private failed: string[] = [];
  private expected = 0;
  private noFixtures = true;
  private fixtureError: string | null = null;
  private updateSnapshots = "none";

  onBegin(config: FullConfig): void {
    this.updateSnapshots = config.updateSnapshots;
    this.total = 0;
    this.changed = [];
    this.failed = [];
    this.fixtureError = null;
    // Invalidate any previous summary FIRST, before touching the fixture index: a crash or a
    // broken index must never leave a stale green summary.json on disk.
    writeSummary({
      date: new Date().toISOString(),
      status: "in-progress",
      result: null,
      total: 0,
      expected: 0,
      changed: [],
      failed: ["in-progress"],
    });
    let state: ReturnType<typeof fixtureState>;
    try {
      state = fixtureState();
    } catch (error) {
      this.fixtureError = `fixture index invalid: ${(error as Error).message}`;
      writeSummary({
        date: new Date().toISOString(),
        status: "failed",
        result: null,
        total: 0,
        expected: 0,
        changed: [],
        failed: [this.fixtureError],
      });
      return;
    }
    this.expected = state.fixtures.length;
    this.noFixtures = !state.indexPresent || state.fixtures.length === 0;
    if (this.noFixtures) {
      writeSummary({
        date: new Date().toISOString(),
        status: "no-fixtures",
        result: null,
        total: 0,
        expected: 0,
        changed: [],
        failed: [FIXTURES_MISSING],
      });
    }
  }

  onTestEnd(test: TestCase, result: TestResult): void {
    this.total += 1;
    if (result.status === "passed") return;
    const kind = test.title;
    const message = result.errors.map((error) => error.message ?? "").join("\n");
    if (result.status === "failed" && SCREENSHOT_FAILURE.test(message)) {
      this.changed.push(kind);
    } else {
      // includes skipped tests (result.status === "skipped")
      this.failed.push(kind);
    }
  }

  onEnd(result: FullResult): void {
    if (this.fixtureError !== null) {
      writeSummary({
        date: new Date().toISOString(),
        status: "failed",
        result: result.status,
        total: this.total,
        expected: 0,
        changed: [],
        failed: [this.fixtureError],
      });
      return;
    }
    if (this.noFixtures) {
      writeSummary({
        date: new Date().toISOString(),
        status: "no-fixtures",
        result: result.status,
        total: this.total,
        expected: 0,
        changed: [],
        failed: [FIXTURES_MISSING],
      });
      return;
    }
    if (this.total !== this.expected) {
      this.failed.push(`incomplete run: ${this.total} of ${this.expected} tests ran`);
    }
    if (
      result.status !== "passed" &&
      this.changed.length === 0 &&
      this.failed.length === 0
    ) {
      this.failed.push(`run status: ${result.status}`);
    }
    const changed = [...new Set(this.changed)].sort();
    const failed = [...new Set(this.failed)].sort();
    const green = result.status === "passed" && changed.length === 0 && failed.length === 0;
    writeSummary({
      date: new Date().toISOString(),
      status: green ? "passed" : "failed",
      result: result.status,
      total: this.total,
      expected: this.expected,
      changed,
      failed,
    });
    if (this.updateSnapshots !== "none") this.pruneOrphans();
  }

  /** Approve runs: drop baseline PNG/sidecars whose window kind no longer exists. */
  private pruneOrphans(): void {
    if (!fs.existsSync(BASELINES)) return;
    const valid = new Set(
      fixtureState().fixtures.flatMap((fixture) => {
        const slug = slugFor(fixture.key);
        return [`${slug}.png`, `${slug}.json`];
      }),
    );
    for (const name of fs.readdirSync(BASELINES)) {
      if (!name.endsWith(".png") && !name.endsWith(".json")) continue;
      if (valid.has(name)) continue;
      fs.rmSync(path.join(BASELINES, name), { force: true });
    }
  }
}
