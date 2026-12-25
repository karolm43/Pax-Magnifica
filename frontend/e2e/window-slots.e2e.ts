/*
 * T-0741 — geometric e2e for the window slot layout (T-0740).
 *
 * /dev/slots renders every slot of WINDOW_SLOTS through its real default-place path
 * (T-0739), with an optional placeholder for the Activity rail (?activity=1), and the closed-chat
 * launcher in the chat slot (?chat=closed, T-0760). At the four supported viewports x three
 * rail/chat combinations this spec measures the
 * rectangles only (no screenshots):
 *
 *   (a) every slot box is inside the viewport;
 *   (b) its top is at or below `--map-viewport-top`;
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
 * A third test (T-0908) opens a real battle with a playable card: the battle stands in the same place
 * with and without the reaction, and with a notice at the top, which covers no decision.
 *
 * Runs on the main e2e config (`playwright.config.ts`): its own backend :8100 / frontend :5273,
 * never :8000/:5173 or `saves/`.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures";
import { createScenario, dismissStartOverlays } from "./tacticalScenario";
import { slotStorageKey } from "../src/shared/layout/windowSlots";
import {
  EXPECTED_DECISION_MIN_EDGE_CLAMP,
  evaluateDecisionEdgeClampDrift,
  evaluateSlotFacts,
  rectsIntersect,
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
// the rail combos with the wider open panel are already covered above.
const QUERIES = [
  "",
  "?activity=1",
  "?chat=closed",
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
  test("no slot leaves the viewport, covers the bar or hand dock, or overlaps a coexisting slot", async ({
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
    // The closed chat really is the launcher, inside the right column.
    await page.setViewportSize({ width: 1920, height: 1080 });
    await openSlots(page, "?chat=closed");
    const launcher = page.getByRole("button", { name: "Open chat (3 unread)" });
    await expect(launcher).toHaveAttribute("data-window-slot", "chat");
    const launcherBox = await launcher.boundingBox();
    expect(launcherBox, "launcher rendered").not.toBeNull();
    if (launcherBox) {
      const rightColumn = await page.evaluate(() => {
        const el = document.createElement("div");
        el.style.cssText =
          "position:absolute;visibility:hidden;left:var(--slot-right-x);width:var(--slot-right-w)";
        document.documentElement.appendChild(el);
        const { x, width } = el.getBoundingClientRect();
        el.remove();
        return { x, width };
      });
      expect(launcherBox.x).toBeGreaterThanOrEqual(rightColumn.x - 1);
      expect(launcherBox.x + launcherBox.width).toBeLessThanOrEqual(rightColumn.x + rightColumn.width + 1);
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

  test("a reaction leaves the battle where it was, and the notice covers no decision (T-0908)", async ({ page }) => {
    test.setTimeout(120_000);
    await page.setViewportSize({ width: 1920, height: 1080 });
    await createScenario(page);
    // The start overlays go before the battle: their "Skip" has the name of the reaction's own button.
    await page.addInitScript(() => localStorage.setItem("tutorial:tips-off", "1"));
    await page.goto("/game");
    await dismissStartOverlays(page);
    // Both fleets already stand in the active system, and I hold a card for the start of a combat round.
    const { state } = (await (await page.request.get("/bot/state")).json()) as {
      state: {
        active_combat: unknown;
        systems: Record<string, unknown>;
        players: Record<string, { private: { action_cards: string[] } }>;
      };
    };
    state.players.p1.private.action_cards = ["mb1"];
    state.systems["101"] = {
      position: "101",
      system_id: "110",
      space_units: { p1: { dreadnought: 2 }, p2: { cruiser: 1 } },
      planet_units: {},
      planet_owners: {},
      command_tokens: [],
    };
    const send = async (method: "post" | "put", path: string, data: unknown) => {
      const response = await page.request[method](`/bot${path}`, { data });
      expect(response.ok(), `${path}: ${await response.text()}`).toBe(true);
    };
    await send("put", "/state", state);
    await send("post", "/tactical/activate", { position: "101" });
    for (let step = 0; step < 4; step += 1) {
      const now = (await (await page.request.get("/bot/state")).json()) as { state: typeof state };
      if (now.state.active_combat) break;
      await send("post", "/tactical/step/next", {});
    }

    const battle = page.getByRole("dialog", { name: /^Space combat:/ });
    await expect(battle).toBeVisible({ timeout: 30_000 });
    const places = () =>
      battle.evaluate((window) =>
        [
          window,
          ...Array.from(window.querySelectorAll('[aria-label^="Attacker:"], [aria-label^="Defender:"]')),
        ].map((el) => {
          const { x, y, width, height } = el.getBoundingClientRect();
          return [x, y, width, height].map(Math.round);
        }),
      );

    const reaction = battle.getByRole("status", { name: "Reaction window" });
    await expect(reaction.getByRole("button", { name: /^Play Morale Boost/ })).toBeVisible();
    // The fleets fly in: measure once nothing moves any more.
    let last = "";
    await expect
      .poll(async () => {
        const before = last;
        last = JSON.stringify(await places());
        return last === before;
      }, { intervals: [400] })
      .toBe(true);
    const withReaction = await places();
    expect(withReaction.length).toBeGreaterThanOrEqual(3);

    // A notice at the top, over the battle: it is shown, and it lies on no decision.
    await page.evaluate(`(async () => {
      const { useAppStore } = await import("/src/state/appStore.ts");
      useAppStore.getState().setNotice("A notice for the layout check.", "info");
    })()`);
    const notice = page.locator("[data-notice-area] > *");
    await expect(notice).toBeVisible();
    const [box, decision] = [(await notice.boundingBox())!, (await reaction.boundingBox())!];
    expect(rectsIntersect(box, decision), "the notice lies on the reaction").toBe(false);
    expect(await places()).toEqual(withReaction);
    await expect(notice).toBeHidden();

    await reaction.getByRole("button", { name: "Pass", exact: true }).click();
    await expect(reaction).toBeHidden();
    expect(await places()).toEqual(withReaction);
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
