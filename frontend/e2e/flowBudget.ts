/*
 * T-0638: click budget + panel position recorder for the tactical-flow e2e test.
 *
 * Every player click goes through `clickStep(page, step, locator)`, which tags it with the
 * flow step the UI is currently showing (the trail's step/sub-step) and counts it. The
 * helper also takes one screenshot per step into `fuzz_reports/flow/` (git-ignored), reads
 * the current step from the screen (`readTrailStep`) and records the bounding box
 * of the tactical action panel. `finishFlow` prints the per-step table and asserts the click
 * budget from `flowBudget.json`; `assertPanelPosition` checks the top-left may not move more
 * than 4 px between two non-battle steps.
 */
import { mkdirSync, readFileSync } from "node:fs";
import { expect, type Locator, type Page } from "@playwright/test";

export const FLOW_STEPS = [
  "ACTIVATION",
  "MOVE_SHIPS",
  "SPACE_CANNON_OFFENSE",
  "SPACE_COMBAT",
  "INVASION_BOMBARDMENT",
  "INVASION_COMMIT",
  "INVASION_SPACE_CANNON_DEFENSE",
  "INVASION_GROUND_COMBAT",
  "INVASION_ESTABLISH",
  "INVASION_CLOSE",
  "PRODUCTION",
] as const;

export type FlowStep = (typeof FLOW_STEPS)[number];

/**
 * The step the screen must name at each shot (T-0867): the step row of the tactical action, the head of
 * the invasion scene, or the battle itself. A renamed or reordered step fails the test loudly.
 */
export const EXPECTED_TRAIL: Record<FlowStep, string> = {
  ACTIVATION: "Movement",
  MOVE_SHIPS: "Movement",
  SPACE_CANNON_OFFENSE: "Space Cannon",
  SPACE_COMBAT: "Space combat",
  INVASION_BOMBARDMENT: "Bombardment",
  INVASION_COMMIT: "Commit ground forces",
  INVASION_SPACE_CANNON_DEFENSE: "Space cannon defense",
  INVASION_GROUND_COMBAT: "Ground combat",
  INVASION_ESTABLISH: "Establish control",
  INVASION_CLOSE: "Invasion",
  PRODUCTION: "Production",
};

/** Steps whose main surface is a fullscreen scene (battle or invasion): excluded from the position check. */
const SCENE_STEPS: ReadonlySet<FlowStep> = new Set([
  "SPACE_COMBAT",
  "INVASION_BOMBARDMENT",
  "INVASION_COMMIT",
  "INVASION_SPACE_CANNON_DEFENSE",
  "INVASION_GROUND_COMBAT",
  "INVASION_ESTABLISH",
]);

const DEFAULT_SHOTS_DIR = "fuzz_reports/flow";

export type ClickOptions = {
  button?: "left" | "middle" | "right";
  modifiers?: Array<"Alt" | "Control" | "Meta" | "Shift">;
  timeout?: number;
};

export type PanelBox = { x: number; y: number; width: number; height: number };

export type PanelMove = {
  from: FlowStep;
  to: FlowStep;
  fromBox: PanelBox | null;
  toBox: PanelBox | null;
  dx: number | null;
  dy: number | null;
  violation: boolean;
};

export type StepRecord = {
  step: FlowStep;
  clicks: number;
  shot: string;
  trail: string;
  panel: PanelBox | null;
};

export type FlowReport = {
  steps: StepRecord[];
  counts: Record<string, number>;
  panelMoves: PanelMove[];
  panelViolations: PanelMove[];
};

type Tracker = {
  shotsDir: string;
  counts: Map<FlowStep, number>;
  shots: Map<FlowStep, string>;
  panels: Map<FlowStep, PanelBox | null>;
  trails: Map<FlowStep, string>;
  order: FlowStep[];
};

const trackers = new WeakMap<Page, Tracker>();

export function startFlow(page: Page, options?: { shotsDir?: string }): void {
  const shotsDir = options?.shotsDir ?? DEFAULT_SHOTS_DIR;
  mkdirSync(shotsDir, { recursive: true });
  trackers.set(page, {
    shotsDir,
    counts: new Map(),
    shots: new Map(),
    panels: new Map(),
    trails: new Map(),
    order: [],
  });
}

function trackerOf(page: Page): Tracker {
  const tracker = trackers.get(page);
  if (!tracker) throw new Error("startFlow(page) must be called before using the flow helpers.");
  return tracker;
}

/** One player click tagged with the flow step it belongs to. */
export async function clickStep(
  page: Page,
  step: FlowStep,
  target: Locator,
  options?: ClickOptions,
): Promise<void> {
  const tracker = trackerOf(page);
  tracker.counts.set(step, (tracker.counts.get(step) ?? 0) + 1);
  await target.click(options);
}

/** One player click at client coordinates (map tiles have no own box - click the hex point). */
export async function clickStepAt(
  page: Page,
  step: FlowStep,
  x: number,
  y: number,
): Promise<void> {
  const tracker = trackerOf(page);
  tracker.counts.set(step, (tracker.counts.get(step) ?? 0) + 1);
  await page.mouse.click(x, y);
}

/** Current step as the screen names it: `battle:Ground combat`, `invasion:Bombardment`, `step:Movement`. */
export async function readTrailStep(page: Page): Promise<string> {
  return page.evaluate(() => {
    const battle = document.querySelector("[role='dialog'][aria-label*=' combat:']")?.getAttribute("aria-label");
    if (battle) return `battle:${battle.split(":")[0]}`;
    const invasion = document.querySelector("[role='dialog'][aria-label^='Invasion of '] [data-scene-heading] small");
    if (invasion) return `invasion:${(invasion.textContent ?? "").split(" · ")[0]}`;
    const step = document.querySelector("[aria-label='Tactical action'] [aria-current='step']");
    return step ? `step:${step.getAttribute("title") ?? ""}` : "none";
  });
}

/** Bounding box of the action panel (region "Tactical action"), or null when folded/absent. */
export async function actionPanelBox(page: Page): Promise<PanelBox | null> {
  const panel = page.getByRole("region", {
    name: "Tactical action",
    includeHidden: true,
  });
  if ((await panel.count()) === 0) return null;
  const box = await panel.first().boundingBox();
  if (!box) return null;
  return {
    x: Math.round(box.x),
    y: Math.round(box.y),
    width: Math.round(box.width),
    height: Math.round(box.height),
  };
}

function shotName(step: FlowStep): string {
  return `${String(FLOW_STEPS.indexOf(step) + 1).padStart(2, "0")}-${step.toLowerCase().replace(/_/g, "-")}.png`;
}

/** One screenshot per flow step, plus the trail label and action panel box of that moment. */
export async function stepShot(page: Page, step: FlowStep): Promise<void> {
  const tracker = trackerOf(page);
  const trail = await readTrailStep(page);
  const expected = EXPECTED_TRAIL[step];
  const separator = trail.indexOf(":");
  const label = separator >= 0 ? trail.slice(separator + 1) : trail;
  expect(
    label,
    `step named on the screen at ${step} (got "${trail}", expected "${expected}")`,
  ).toBe(expected);
  const file = `${tracker.shotsDir}/${shotName(step)}`;
  await page.screenshot({ path: file });
  tracker.shots.set(step, file);
  tracker.trails.set(step, trail);
  tracker.panels.set(step, await actionPanelBox(page));
  if (!tracker.order.includes(step)) tracker.order.push(step);
}

/** Extra end-of-flow shot (not a click-budget step). */
export async function extraShot(page: Page, name: string): Promise<string> {
  const tracker = trackerOf(page);
  const file = `${tracker.shotsDir}/${name}.png`;
  await page.screenshot({ path: file });
  return file;
}

function movesOf(order: FlowStep[], panels: Map<FlowStep, PanelBox | null>): PanelMove[] {
  const moves: PanelMove[] = [];
  const checked = order.filter((step) => !SCENE_STEPS.has(step));
  for (let i = 1; i < checked.length; i++) {
    const from = checked[i - 1];
    const to = checked[i];
    const fromBox = panels.get(from) ?? null;
    const toBox = panels.get(to) ?? null;
    if (fromBox === null || toBox === null) {
      moves.push({ from, to, fromBox, toBox, dx: null, dy: null, violation: true });
      continue;
    }
    const dx = toBox.x - fromBox.x;
    const dy = toBox.y - fromBox.y;
    moves.push({ from, to, fromBox, toBox, dx, dy, violation: Math.abs(dx) > 4 || Math.abs(dy) > 4 });
  }
  return moves;
}

export function assertPanelPosition(report: FlowReport): void {
  expect(
    report.panelViolations.map(
      (m) =>
        `${m.from} -> ${m.to}: ` +
        (m.dx === null || m.dy === null
          ? `panel not on screen (${m.fromBox ? "ok" : "missing"} -> ${m.toBox ? "ok" : "missing"})`
          : `moved dx=${m.dx}, dy=${m.dy}`),
    ),
    "T-0640/T-0641: the action panel may not move more than 4 px between non-battle steps",
  ).toEqual([]);
}

/**
 * Prints the per-step table and panel moves, asserts the click budget from `budgetPath`,
 * and returns the full report.
 */
export function finishFlow(
  page: Page,
  options: { budgetPath?: string; checkPanelPosition?: boolean; log?: (line: string) => void },
): FlowReport {
  const tracker = trackerOf(page);
  const log = options.log ?? console.log;
  const budgetPath = options.budgetPath ?? "e2e/flowBudget.json";
  const budget = JSON.parse(readFileSync(budgetPath, "utf8")) as Record<string, number>;
  const order = tracker.order.length > 0 ? tracker.order : [...FLOW_STEPS];
  const counts: Record<string, number> = {};
  const steps: StepRecord[] = order.map((step) => {
    const clicks = tracker.counts.get(step) ?? 0;
    counts[step] = clicks;
    return {
      step,
      clicks,
      shot: tracker.shots.get(step) ?? "",
      trail: tracker.trails.get(step) ?? "",
      panel: tracker.panels.get(step) ?? null,
    };
  });
  const panelMoves = movesOf(order, tracker.panels);
  const panelViolations = panelMoves.filter((move) => move.violation);

  log("\n[flow] per-step click table");
  log(
    "[flow] step                          clicks  budget  slack  panel(x,y)     trail                       shot",
  );
  for (const row of steps) {
    const limit = budget[row.step];
    const budgetText = typeof limit === "number" ? String(limit) : "?";
    const slackText = typeof limit === "number" ? String(limit - row.clicks) : "?";
    const panelText = row.panel ? `${row.panel.x},${row.panel.y}` : "-";
    log(
      `[flow] ${row.step.padEnd(31)} ${String(row.clicks).padStart(6)}  ${budgetText.padStart(6)}  ${slackText.padStart(5)}  ${panelText.padEnd(14)}  ${row.trail.padEnd(27)} ${row.shot}`,
    );
  }
  for (const row of steps) {
    const limit = budget[row.step];
    if (typeof limit === "number" && row.clicks < limit) {
      log(
        `[flow] UNDER BUDGET ${row.step}: ${row.clicks}/${limit} - tighten flowBudget.json`,
      );
    }
  }
  log("[flow] panel moves between non-battle steps (limit 4 px)");
  for (const move of panelMoves) {
    const fromText = move.fromBox
      ? `(${move.fromBox.x},${move.fromBox.y})`
      : "(missing)";
    const toText = move.toBox ? `(${move.toBox.x},${move.toBox.y})` : "(missing)";
    const delta =
      move.dx === null || move.dy === null
        ? "missing box"
        : `dx=${move.dx}, dy=${move.dy}`;
    log(
      `[flow] ${move.from}${fromText} -> ${move.to}${toText}: ${delta}${move.violation ? "  VIOLATION" : ""}`,
    );
  }

  for (const step of FLOW_STEPS) {
    const clicks = counts[step] ?? 0;
    const limit = budget[step];
    expect(typeof limit, `flowBudget.json is missing a numeric budget for ${step}`).toBe("number");
    expect(
      clicks,
      `click budget exceeded for ${step}: ${clicks} > ${limit} (see frontend/e2e/flowBudget.json)`,
    ).toBeLessThanOrEqual(limit);
  }

  if (options.checkPanelPosition === true) {
    assertPanelPosition({ steps, counts, panelMoves, panelViolations });
  }
  return { steps, counts, panelMoves, panelViolations };
}
