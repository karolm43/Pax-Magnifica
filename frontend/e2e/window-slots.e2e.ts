/*
 * T-0741 — geometric e2e for the window slot layout (T-0740).
 *
 * /dev/slots renders every slot of WINDOW_SLOTS through its real default-place path
 * (T-0739), with optional placeholders for the reaction banner (?banner=1) and the Activity
 * rail (?activity=1), and the closed-chat launcher in the chat slot (?chat=closed, T-0760). At
 * the four supported viewports x six banner/rail/chat combinations this spec measures the
 * rectangles only (no screenshots):
 *
 *   (a) every slot box is inside the viewport;
 *   (b) its top is at or below `max(--map-viewport-top, --banner-slot-h)` (the banner variable
 *       is the banner slot's bottom edge, not a sum - T-0740 correction);
 *   (c) its bottom is at or above the hand-dock clearance (`--hand-dock-clear` from the bottom);
 *   (d) two boxes intersect only when the pair is in EXCLUSIVE_SLOT_PAIRS or is the `decision`
 *       box over a slot of DECISION_MAY_COVER (both lists are read from the source module);
 *   (e) with the Activity rail open no slot's right edge goes under the rail
 *       (`--activity-w`, probed live without a fallback and required to be positive);
 *   (f) the `decision` window keeps its `--slot-decision-min` width unless the viewport edge
 *       clamp wins (there is no room from the left edge to the right column even at the edge:
 *       `--slot-centre-end - --slot-edge < --slot-decision-min`); the clamped set must equal
 *       EXPECTED_DECISION_MIN_EDGE_CLAMP exactly, and a clamped box must still fill the
 *       available width.
 *
 * All verdicts live in `audit/windowChecks.ts` (`evaluateSlotFacts`, unit-tested there). The
 * page must also render exactly one `[data-window-slot]` box per WINDOW_SLOTS id, so a new
 * slot cannot be skipped. A failure message names the viewport, the query, and the slot ids.
 * The run writes `fuzz_reports/window_slots/summary.json` (read by the release gate, T-0749);
 * if the sweep throws, the summary is still written with an `error` field marking it incomplete.
 *
 * A second test drags the `decision` box by its header 200 px, reloads (it stays), and then
 * calls `resetAllWindowPositions()` through the page - the same function Settings > Display >
 * "Reset window positions" calls - and asserts it is back at its default rect.
 *
 * Runs on the main e2e config (`playwright.config.ts`): its own backend :8100 / frontend :5273,
 * never :8000/:5173 or `saves/`.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures";
import { slotStorageKey } from "../src/shared/layout/windowSlots";
import {
  EXPECTED_DECISION_MIN_EDGE_CLAMP,
  evaluateDecisionEdgeClampDrift,
  evaluateSlotFacts,
  type SlotLayoutFailure,
  type SlotPageFacts,
} from "./audit/windowChecks";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SUMMARY_FILE = path.resolve(HERE, "../../fuzz_reports/window_slots/summary.json");

const VIEWPORTS = [
  { width: 2560, height: 1440 },
  { width: 1920, height: 1080 },
  { width: 1366, height: 768 },
  { width: 1280, height: 720 },
] as const;

// `?chat=closed` swaps the chat panel for the closed-chat launcher in the same slot (T-0760),
// so the launcher goes through every check (a)-(e) as the `chat` box. Without the Activity rail:
// the launcher is in the left column, and the rail combos are already covered above.
const QUERIES = [
  "",
  "?banner=1",
  "?activity=1",
  "?banner=1&activity=1",
  "?chat=closed",
  "?chat=closed&banner=1",
] as const;

/** Summary entry schema read by gate row E (T-0749). */
type SummaryFailure = {
  viewport: string;
  query: string;
  slots: string[];
  rule: string;
};

/** Wait until /dev/slots has rendered its slots and published the hand-dock variable. */
async function waitForSlotsReady(page: Page): Promise<void> {
  await page.waitForFunction(
    () =>
      document.querySelectorAll("[data-window-slot]").length > 0 &&
      document.documentElement.style.getPropertyValue("--hand-dock-clear") !== "",
    null,
    { timeout: 15_000 },
  );
  if (new URL(page.url()).searchParams.get("banner") === "1") {
    await page.waitForFunction(
      () =>
        document.documentElement.style.getPropertyValue("--banner-slot-h") !== "",
      null,
      { timeout: 15_000 },
    );
  }
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise<void>((resolve) => {
      requestAnimationFrame(() => {
        requestAnimationFrame(() => resolve());
      });
    });
  });
}

async function openSlots(page: Page, query: string): Promise<void> {
  await page.goto(`/dev/slots${query}`);
  await waitForSlotsReady(page);
}

/**
 * Collect every slot rectangle and the three chrome clearances. CSS custom properties are
 * layout px (T-0703), while getBoundingClientRect is client px, so boxes and the viewport are
 * divided by `--ui-scale` and everything is judged in one space (layout px).
 *
 * Probes (like `windows.audit.ts:706`): a computed `top: var(--token)` resolves `calc(...)` to
 * px; `--map-viewport-top`, `--hand-dock-clear`, `--activity-w` and the slot decision probes
 * have no fallback, so an undefined variable yields `auto` and the Node parser reports
 * "could not resolve" instead of silently using 0 (or a baked-in 54px).
 */
async function collectSlotFacts(page: Page): Promise<SlotPageFacts> {
  return page.evaluate(() => {
    const root = document.documentElement;
    const rootStyle = getComputedStyle(root);
    const parsedScale = (raw: string): number => {
      const value = Number.parseFloat(raw);
      return Number.isFinite(value) && value > 0 ? value : 1;
    };
    const scale = parsedScale(
      root.style.getPropertyValue("--ui-scale") || rootStyle.zoom || "1",
    );
    const probe = (target: string): string => {
      const el = document.createElement("div");
      el.style.cssText = `position:absolute;visibility:hidden;top:${target}`;
      root.appendChild(el);
      const resolved = getComputedStyle(el).top;
      el.remove();
      return resolved;
    };
    const boxes = Array.from(
      document.querySelectorAll<HTMLElement>("[data-window-slot]"),
    ).map((el) => {
      const rect = el.getBoundingClientRect();
      return {
        slot: el.getAttribute("data-window-slot") ?? "",
        rect: {
          x: rect.x / scale,
          y: rect.y / scale,
          width: rect.width / scale,
          height: rect.height / scale,
        },
      };
    });
    return {
      viewport: {
        width: window.innerWidth / scale,
        height: window.innerHeight / scale,
      },
      viewportTopCss: probe("var(--map-viewport-top)"),
      bannerSlotCss: probe("var(--banner-slot-h, 0px)"),
      handDockClearCss: probe("var(--hand-dock-clear)"),
      activityWCss: probe("var(--activity-w)"),
      decisionMinCss: probe("var(--slot-decision-min)"),
      slotEdgeCss: probe("var(--slot-edge)"),
      centreEndCss: probe("var(--slot-centre-end)"),
      decisionFrameWidth: (() => {
        const marker = document.querySelector<HTMLElement>(
          '[data-window-slot="decision"]',
        );
        const frame = marker?.closest<HTMLElement>("[data-floating]") ?? null;
        const rect = frame?.getBoundingClientRect() ?? null;
        return rect ? rect.width / scale : null;
      })(),
      boxes,
    };
  });
}

function writeSummary(
  failures: SlotLayoutFailure[],
  decisionMinEdgeClamp: string[],
  error: string | null,
): void {
  const summaryFailures: SummaryFailure[] = failures.map((failure) => ({
    viewport: failure.viewport,
    query: failure.query,
    slots: failure.slots,
    rule: failure.rule,
  }));
  const summary: {
    date: string;
    viewports: string[];
    failures: SummaryFailure[];
    decisionMinEdgeClamp: string[];
    error?: string;
  } = {
    date: new Date().toISOString(),
    viewports: VIEWPORTS.map((viewport) => `${viewport.width}x${viewport.height}`),
    failures: summaryFailures,
    decisionMinEdgeClamp,
  };
  if (error !== null) summary.error = error;
  fs.mkdirSync(path.dirname(SUMMARY_FILE), { recursive: true });
  fs.writeFileSync(SUMMARY_FILE, `${JSON.stringify(summary, null, 2)}\n`, "utf8");
}

test.describe("window slot layout (T-0741)", () => {
  test("no slot leaves the viewport, covers the bar, banner slot or hand dock, or overlaps a coexisting slot", async ({
    page,
  }) => {
    test.setTimeout(120_000);
    const failures: SlotLayoutFailure[] = [];
    const decisionMinEdgeClamp: string[] = [];
    let sweepError: string | null = null;
    try {
      for (const viewport of VIEWPORTS) {
        await page.setViewportSize({ width: viewport.width, height: viewport.height });
        const viewportLabel = `${viewport.width}x${viewport.height}`;
        for (const query of QUERIES) {
          await openSlots(page, query);
          const facts = await collectSlotFacts(page);
          const verdict = evaluateSlotFacts(
            viewportLabel,
            `/dev/slots${query}`,
            facts,
          );
          failures.push(...verdict.failures);
          if (verdict.decisionMinEdgeClamped) {
            decisionMinEdgeClamp.push(`${viewportLabel} /dev/slots${query}`);
          }
        }
      }
      // Drift entries go into `failures` inside the try so the finally block writes them to
      // summary.json (gate row E) instead of a false green `failures: []`.
      for (const drift of evaluateDecisionEdgeClampDrift(decisionMinEdgeClamp).drifted) {
        failures.push({
          viewport: drift.viewport,
          query: drift.query,
          slots: ["decision"],
          rule: "decision-edge-clamp-drift",
          detail: drift.detail,
        });
      }
    } catch (error) {
      sweepError = error instanceof Error ? error.message : String(error);
      throw error;
    } finally {
      writeSummary(failures, decisionMinEdgeClamp, sweepError);
    }
    // The closed chat really is the launcher, inside the left column (T-0760).
    await page.setViewportSize({ width: 1920, height: 1080 });
    await openSlots(page, "?chat=closed");
    const launcher = page.getByRole("button", { name: "Open chat (3 unread)" });
    await expect(launcher).toHaveAttribute("data-window-slot", "chat");
    const launcherBox = await launcher.boundingBox();
    expect(launcherBox, "launcher rendered").not.toBeNull();
    if (launcherBox) {
      const leftColumn = await page.evaluate(() => {
        const el = document.createElement("div");
        el.style.cssText =
          "position:absolute;visibility:hidden;left:var(--slot-left-x);width:var(--slot-left-w)";
        document.documentElement.appendChild(el);
        const style = getComputedStyle(el);
        const box = { x: Number.parseFloat(style.left), w: Number.parseFloat(style.width) };
        el.remove();
        return box;
      });
      expect(launcherBox.x).toBeGreaterThanOrEqual(leftColumn.x - 1);
      expect(launcherBox.x + launcherBox.width).toBeLessThanOrEqual(leftColumn.x + leftColumn.w + 1);
    }
    console.log(
      `decision-minimum edge-clamp exception used by: ${
        decisionMinEdgeClamp.length > 0 ? decisionMinEdgeClamp.join(", ") : "none"
      }`,
    );
    const message = failures
      .map(
        (failure) =>
          `${failure.viewport} ${failure.query} [${failure.slots.join(", ")}] ${failure.rule}: ${failure.detail}`,
      )
      .join("\n");
    expect(failures, `slot layout failures:\n${message}`).toEqual([]);
    const actualEdgeClamp = [...decisionMinEdgeClamp].sort();
    const expectedEdgeClamp = [...EXPECTED_DECISION_MIN_EDGE_CLAMP].sort();
    expect(
      actualEdgeClamp,
      `decision-minimum edge-clamp exception combos drifted from the expected set (got: ${
        actualEdgeClamp.length > 0 ? actualEdgeClamp.join(", ") : "none"
      })`,
    ).toEqual(expectedEdgeClamp);
  });

  test("the decision box drag persists and the Settings reset returns it to its default rect", async ({
    page,
  }) => {
    test.setTimeout(60_000);
    await page.setViewportSize({ width: 1920, height: 1080 });
    await openSlots(page, "");

    const decision = page.getByRole("region", { name: "decision", exact: true });
    const initialBox = await decision.boundingBox();
    expect(initialBox, "decision box rendered").not.toBeNull();
    if (!initialBox) return;
    const headerBox = await decision
      .getByTitle("Drag to move · double-click resets position")
      .boundingBox();
    expect(headerBox, "decision header rendered").not.toBeNull();
    if (!headerBox) return;

    // Drag the header 200 px to the right (1920x1080 is UI scale 1, so client px = layout px).
    await page.mouse.move(
      headerBox.x + headerBox.width / 2,
      headerBox.y + headerBox.height / 2,
    );
    await page.mouse.down();
    await page.mouse.move(
      headerBox.x + headerBox.width / 2 + 200,
      headerBox.y + headerBox.height / 2,
      { steps: 8 },
    );
    await page.mouse.up();

    await expect
      .poll(async () => {
        const box = await decision.boundingBox();
        return box ? Math.round(box.x) : null;
      })
      .toBe(Math.round(initialBox.x + 200));

    const movedBox = await decision.boundingBox();
    expect(movedBox).not.toBeNull();
    const decisionKey = slotStorageKey("decision");
    expect(await page.evaluate((key) => localStorage.getItem(key), decisionKey)).not.toBeNull();

    // Reload: the saved slot place survives.
    await page.reload();
    await waitForSlotsReady(page);
    const reloadedBox = await decision.boundingBox();
    expect(reloadedBox).not.toBeNull();
    if (reloadedBox && movedBox) {
      expect(Math.abs(reloadedBox.x - movedBox.x)).toBeLessThanOrEqual(2);
      expect(Math.abs(reloadedBox.y - movedBox.y)).toBeLessThanOrEqual(2);
    }

    // Reset through the page: the same `resetAllWindowPositions` the Settings button calls.
    await page.evaluate(`(async () => {
      const mod = await import("/src/shared/layout/windowSlots.ts");
      mod.resetAllWindowPositions();
    })()`);

    await expect
      .poll(async () => {
        const box = await decision.boundingBox();
        return box
          ? `${Math.round(box.x)},${Math.round(box.y)}`
          : null;
      })
      .toBe(`${Math.round(initialBox.x)},${Math.round(initialBox.y)}`);
    expect(await page.evaluate((key) => localStorage.getItem(key), decisionKey)).toBeNull();
  });
});
