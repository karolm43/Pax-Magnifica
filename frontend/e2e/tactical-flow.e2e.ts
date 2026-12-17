/*
 * T-0638: one full tactical action played as a human in the real UI - click budget per
 * step, action-panel position after each step and one screenshot per step.
 *
 * The scenario starts from a board built through the backend (fixed map string + God-Mode
 * state PUT): my Sol fleet (2 carriers + dreadnought + 4 ground forces) one system away
 * from a Hacan system with a ship, a PDS on Horizon and 2 infantry on El'Nath; my space
 * dock sits on Luthien VI in the active system for the Production step. The RNG seed is
 * fixed so combat is deterministic, leaders are locked and there are no action cards, so
 * no reaction offer blocks the flow. Quick reaction windows stay on.
 *
 * `npm run e2e:flow` runs this spec; Playwright starts its own backend :8100 and frontend
 * :5273 (never :8000/:5173 or `saves/`). Shots go to `fuzz_reports/flow/` (git-ignored).
 *
 * The click baseline lives in `e2e/flowBudget.json`; T-0639..T-0641 lower it. A change
 * that raises a step's count needs a user decision (docs/UI_DECISIONS.md (g)).
 */
import { mkdirSync, readFileSync } from "node:fs";
import type { Locator, Page } from "@playwright/test";
import { expect, test } from "./fixtures";
import {
  clickStep,
  clickStepAt,
  extraShot,
  finishFlow,
  readTrailStep,
  startFlow,
  stepShot,
  type FlowStep,
} from "./flowBudget";

const MAP_STRING =
  "110 72 77 26 27 34 50 69 76 31 35 37 78 62 75 67 38 65 0 28 79 0 48 64 0 44 29 0 25 47 0 39 49 0 41 40";
const SEED = 12345;

type RawPlayer = {
  tactical_cc: number;
  fleet_cc: number;
  strategic_cc: number;
  passed: boolean;
  took_action_this_turn: boolean;
  actions_this_turn: number;
  strategy_cards: number[];
  exhausted_strategy_cards: number[];
  technologies: string[];
  exhausted_planets: string[];
  exhausted_technologies: string[];
  controlled_planets: string[];
  leader_states: Record<string, string>;
};

type RawState = {
  phase: string;
  active_player_id: string | null;
  speaker_id: string | null;
  round_number: number;
  active_system: string | null;
  tactical_step: string | null;
  turn_active_system: string | null;
  rng_seed: number;
  rng_counter: number;
  players: Record<string, RawPlayer>;
  systems: Record<string, unknown>;
};

type BattleSnapshot = {
  active: boolean;
  step: string | null;
  announcing: string | null;
  assigning: string | null;
  sideRolls?: Record<string, unknown>;
  attacker?: { faction: string };
  defender?: { faction: string };
};

async function createScenario(page: Page): Promise<void> {
  const created = await page.request.post("/bot/game/new", {
    data: {
      players: [
        {
          player_id: "p1",
          faction_id: "sol",
          name: "Tester",
          color: "red",
          control_type: "HUMAN",
        },
        {
          player_id: "p2",
          faction_id: "hacan",
          name: "Botty",
          color: "blue",
          control_type: "BOT",
          difficulty: "EASY",
        },
      ],
      map_string: MAP_STRING,
      seed: 7,
      speaker_index: 0,
      quick_reaction_windows: true,
      reaction_window_seconds: 2,
    },
  });
  expect(created.ok(), await created.text()).toBe(true);
  const skipped = await page.request.post("/bot/setup/skip");
  expect(skipped.ok(), await skipped.text()).toBe(true);

  const stateResponse = await page.request.get("/bot/state");
  expect(stateResponse.ok()).toBe(true);
  const body = (await stateResponse.json()) as { state: RawState };
  const state = body.state;

  state.phase = "ACTION";
  state.active_player_id = "p1";
  state.speaker_id = "p1";
  state.round_number = 1;
  state.active_system = null;
  state.tactical_step = null;
  state.turn_active_system = null;
  state.rng_seed = SEED;
  state.rng_counter = 0;

  for (const playerId of ["p1", "p2"]) {
    const player = state.players[playerId];
    player.tactical_cc = 3;
    player.fleet_cc = 3;
    player.strategic_cc = 2;
    player.passed = false;
    player.took_action_this_turn = false;
    player.actions_this_turn = 0;
    player.strategy_cards = [];
    player.exhausted_strategy_cards = [];
    player.technologies = [];
    player.exhausted_planets = [];
    player.exhausted_technologies = [];
  }
  const sol = state.players["p1"];
  const hacan = state.players["p2"];
  sol.controlled_planets = ["luthieniv", "lisis"];
  // No leader offers during the flow (agents would open reaction windows at combat start).
  sol.leader_states = { solagent: "locked", solcommander: "locked", solhero: "locked" };
  hacan.controlled_planets = ["horizon", "elnath"];
  hacan.leader_states = {
    hacanagent: "locked",
    hacancommander: "locked",
    hacanhero: "locked",
  };

  // Active system 101 = tile 110 (Horizon, El'Nath, Luthien VI); source 102 = tile 72
  // (Lisis, Velnor). Positions 101 and 102 are adjacent.
  state.systems["101"] = {
    position: "101",
    system_id: "110",
    space_units: { p2: { carrier: 1 } },
    planet_units: {
      horizon: { p2: { pds: 1 } },
      elnath: { p2: { infantry: 2 } },
      luthieniv: { p1: { spacedock: 1 } },
    },
    planet_owners: { horizon: "p2", elnath: "p2", luthieniv: "p1" },
    command_tokens: [],
  };
  state.systems["102"] = {
    position: "102",
    system_id: "72",
    space_units: { p1: { carrier: 2, dreadnought: 1 } },
    planet_units: { lisis: { p1: { infantry: 4 } } },
    planet_owners: { lisis: "p1" },
    command_tokens: [],
  };

  const saved = await page.request.put("/bot/state", { data: state });
  expect(saved.ok(), await saved.text()).toBe(true);
}

async function battleSnapshot(page: Page): Promise<BattleSnapshot> {
  const response = await page.request.get("/bot/tactical/battle");
  return (await response.json()) as BattleSnapshot;
}

function rolledCount(snapshot: BattleSnapshot): number {
  return Object.keys(snapshot.sideRolls ?? {}).length;
}

const factionNames = new Map<string, string>();

async function factionDisplayName(page: Page, faction: string): Promise<string> {
  const cached = factionNames.get(faction);
  if (cached) return cached;
  const response = await page.request.get(`/bot/factions/${encodeURIComponent(faction)}`);
  expect(response.ok(), await response.text()).toBe(true);
  const body = (await response.json()) as { name: string };
  factionNames.set(faction, body.name);
  return body.name;
}

/** Bottom edge of the real top chrome: site header + map tab strip. */
async function topChromeBottom(page: Page): Promise<number> {
  return page.evaluate(() => {
    const parts = [
      // Scope to the site top bar inside #root (the battle dialog is portaled outside #root).
      document.querySelector("#root header"),
      document.querySelector('main [role="tablist"]'),
    ];
    const bottoms = parts
      .filter((element): element is HTMLElement => element instanceof HTMLElement)
      .map((element) => element.getBoundingClientRect())
      .filter((rect) => rect.width > 0 && rect.height > 0)
      .map((rect) => rect.bottom);
    if (bottoms.length === 0) throw new Error("top chrome not found");
    return Math.max(...bottoms);
  });
}

/**
 * T-0662: the battle scene sits directly under the top chrome and the hand dock stays visible and
 * clickable over the scene (its centre is not covered by the battle dialog).
 */
async function expectSceneUnderChromeAndDock(page: Page, dialog: Locator): Promise<void> {
  // CSS selector: the battle dialog is a modal Dialog, which marks the rest of the page
  // aria-hidden, so a role query would not see the dock even though it is visible and clickable.
  const dock = page.locator('section[aria-label="Your hand"]');
  await expect(dock).toBeVisible();
  const dockBox = await dock.boundingBox();
  expect(dockBox, "hand dock has a layout box").not.toBeNull();
  const hit = await page.evaluate(
    ({ x, y }: { x: number; y: number }) => {
      const top = document.elementFromPoint(x, y);
      const dockEl = document.querySelector('section[aria-label="Your hand"]');
      return {
        inDock: !!top && !!dockEl && (dockEl === top || dockEl.contains(top)),
        covering: top
          ? `${top.tagName.toLowerCase()}${top.className ? `.${String(top.className)}` : ""}`
          : "nothing",
      };
    },
    {
      x: dockBox!.x + dockBox!.width / 2,
      y: dockBox!.y + dockBox!.height / 2,
    },
  );
  expect(hit.inDock, `hand dock centre is covered by ${hit.covering}`).toBe(true);

  const dialogBox = await dialog.boundingBox();
  expect(dialogBox, "battle dialog has a layout box").not.toBeNull();
  const chromeBottom = await topChromeBottom(page);
  expect(
    Math.abs(dialogBox!.y - chromeBottom),
    `battle top ${dialogBox!.y}px vs top chrome bottom ${chromeBottom}px`,
  ).toBeLessThanOrEqual(1);
}

/** Waits until the top-bar trail shows `label` (the view and game state refresh in turn). */
async function waitForTrail(page: Page, label: string): Promise<void> {
  await expect
    .poll(
      async () => {
        const trail = await readTrailStep(page);
        const separator = trail.indexOf(":");
        return separator >= 0 ? trail.slice(separator + 1) : trail;
      },
      { timeout: 15_000 },
    )
    .toBe(label);
}

/** Plays the battle window that is currently open (space or ground) in the real UI. */
async function playBattle(
  page: Page,
  kind: "Space" | "Ground",
  step: FlowStep,
): Promise<void> {
  const dialog = page.getByRole("dialog", { name: new RegExp(`^${kind} combat:`) });
  await expect(dialog).toBeVisible({ timeout: 20_000 });
  // Wait for the first control of the opening step (stand-and-fight or the roll buttons).
  await expect(
    dialog.getByRole("button", { name: /^(Stand and fight|Roll)$/ }).first(),
  ).toBeVisible({ timeout: 20_000 });
  await expectSceneUnderChromeAndDock(page, dialog);
  await stepShot(page, step);

  for (let guard = 0; guard < 30; guard++) {
    const before = await battleSnapshot(page);
    if (!before.active || before.step === "DONE") {
      break;
    }
    if (before.step === "TRIGGERS") {
      await expect
        .poll(async () => (await battleSnapshot(page)).step, { timeout: 15_000 })
        .not.toBe("TRIGGERS");
      continue;
    }
    if (before.step === "ANNOUNCE") {
      await clickStep(
        page,
        step,
        dialog.getByRole("button", { name: "Stand and fight", exact: true }),
      );
      await expect
        .poll(async () => (await battleSnapshot(page)).step, { timeout: 15_000 })
        .not.toBe("ANNOUNCE");
      continue;
    }
    if (before.step === "ROLL") {
      const rolledBefore = rolledCount(before);
      const sides = [before.attacker?.faction, before.defender?.faction].filter(
        (faction): faction is string => faction !== undefined,
      );
      const rolled = new Set(Object.keys(before.sideRolls ?? {}));
      const nextSide = sides.find((faction) => !rolled.has(faction));
      if (!nextSide) throw new Error("ROLL step has no unrolled side left");
      const sideName = await factionDisplayName(page, nextSide);
      const sideRegion = dialog.getByRole("region", { name: `${sideName}: combat roll` });
      await clickStep(
        page,
        step,
        sideRegion.getByRole("button", { name: "Roll", exact: true }),
      );
      await expect
        .poll(
          async () => {
            const after = await battleSnapshot(page);
            return after.step !== "ROLL" || rolledCount(after) > rolledBefore;
          },
          { timeout: 15_000 },
        )
        .toBe(true);
      continue;
    }
    if (before.step === "ASSIGN") {
      if (!before.assigning) throw new Error("ASSIGN step without an assigning side");
      const assignName = await factionDisplayName(page, before.assigning);
      const assignGroup = dialog.getByRole("group", { name: "Assign hits" });
      // Wait for the UI to show THIS side's assignment (a previous side's group may still
      // be on screen while the query refreshes).
      await expect(assignGroup).toContainText(assignName, { timeout: 15_000 });
      const autoButton = assignGroup.getByRole("button", { name: "Auto", exact: true });
      await expect(autoButton).toBeEnabled();
      await clickStep(page, step, autoButton);
      const confirm = assignGroup.getByRole("button", { name: "Confirm losses", exact: true });
      await expect(confirm).toBeEnabled();
      await clickStep(page, step, confirm);
      await expect
        .poll(
          async () => {
            const after = await battleSnapshot(page);
            return after.step !== "ASSIGN" || after.assigning !== before.assigning;
          },
          { timeout: 15_000 },
        )
        .toBe(true);
      continue;
    }
    throw new Error(`Unexpected battle step in the flow: ${before.step ?? "null"}`);
  }

  await expect
    .poll(async () => (await battleSnapshot(page)).step, { timeout: 15_000 })
    .toBe("DONE");
  await clickStep(
    page,
    step,
    dialog.getByRole("button", { name: "Close battle", exact: true }),
  );
  await expect(dialog).toBeHidden({ timeout: 15_000 });
}

/** Board scale in this browser (same walk as e2e/network-game.e2e.ts). */
async function boardZoom(page: Page): Promise<number> {
  return page.locator("#tile-000").evaluate((tile) => {
    for (let node = tile.parentElement; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      const cssZoom = Number.parseFloat(style.zoom);
      if (Number.isFinite(cssZoom) && cssZoom !== 1) return cssZoom;
      const matrix = style.transform.match(/^matrix\(([^)]+)\)$/);
      const scale = matrix ? Number.parseFloat(matrix[1].split(",")[0]) : 1;
      if (Number.isFinite(scale) && scale !== 1) return scale;
    }
    return 1;
  });
}

/**
 * Clicks a point of the system's own hex hit target (or a planet circle above it) - the map
 * click a player makes. `#tile-<position>` has no size (its corner is the tile corner), so we
 * scan a few points inside the hex and pick one whose topmost element is a real map target.
 */
async function clickTile(page: Page, step: FlowStep, position: string): Promise<void> {
  const tile = page.locator(`#tile-${position}`);
  await tile.waitFor({ state: "attached" });
  await expect(tile.locator("[data-planet-circle], .system-hex-target").first()).toBeVisible({
    timeout: 30_000,
  });
  const corner = await tile.evaluate((element) => {
    const rect = element.getBoundingClientRect();
    return { x: rect.left, y: rect.top };
  });
  const zoom = await boardZoom(page);
  const width = 345 * zoom;
  const height = 299 * zoom;
  const offsets: Array<[number, number]> = [
    [0.5, 0.5],
    [0.5, 0.25],
    [0.5, 0.7],
    [0.3, 0.4],
    [0.7, 0.4],
    [0.3, 0.6],
    [0.7, 0.6],
    [0.5, 0.12],
    [0.5, 0.85],
  ];
  for (const [fx, fy] of offsets) {
    const x = corner.x + width * fx;
    const y = corner.y + height * fy;
    const hit = await page.evaluate(
      ({ px, py }: { px: number; py: number }) => {
        const element = document.elementFromPoint(px, py);
        const tileElement = element?.closest("[id^='tile-']");
        const target =
          element?.closest(".system-hex-target") !== null ||
          element?.closest("[data-planet-circle]") !== null;
        return { tileId: tileElement?.id ?? null, target };
      },
      { px: x, py: y },
    );
    if (hit.tileId === `tile-${position}` && hit.target) {
      await clickStepAt(page, step, x, y);
      return;
    }
  }
  throw new Error(`No clickable map target found inside tile ${position}`);
}

/** Setup chrome clicks (Skip, briefing Close) are not tactical-flow clicks: no budget step. */
async function setupClick(locator: Locator): Promise<void> {
  await locator.click();
}

/** Waits for an optional setup overlay; absence is the normal path on a direct /game arrival. */
async function clickSetupIfShown(locator: Locator, timeout: number): Promise<void> {
  try {
    await locator.waitFor({ state: "visible", timeout });
  } catch {
    return;
  }
  await setupClick(locator);
}

async function dismissStartOverlays(page: Page): Promise<void> {
  await clickSetupIfShown(
    page.getByRole("button", { name: "Skip", exact: true }),
    2_500,
  );
  await page.waitForFunction(
    () => document.querySelector("[aria-label='Loading']") === null,
    null,
    { timeout: 30_000 },
  );
  const briefing = page.getByRole("dialog", { name: "The Federation of Sol" });
  await clickSetupIfShown(
    briefing.getByRole("button", { name: "Close", exact: true }),
    2_500,
  );
  await expect(briefing).toBeHidden();
}

test("one full tactical action: click budget per step, action panel position, shot per step", async ({
  page,
}) => {
  test.setTimeout(240_000);
  mkdirSync("fuzz_reports/flow", { recursive: true });
  await createScenario(page);
  startFlow(page);

  await page.addInitScript(() => {
    const raw = localStorage.getItem("ti4_settings");
    const current = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    localStorage.setItem(
      "ti4_settings",
      JSON.stringify({ ...current, adminFastMode: true, skipPhases: true }),
    );
    localStorage.setItem("tutorial:tips-off", "1");
  });
  await page.setViewportSize({ width: 1600, height: 900 });
  // On a cold module graph the empty route is not yet a table with no overlays.
  const tableReady = page.waitForResponse(
    (response) => response.url().endsWith("/web-data") && response.ok(),
    { timeout: 90_000 },
  );
  await page.goto("/game");
  await tableReady;
  await dismissStartOverlays(page);
  await expect(page.locator("#tile-101 [data-planet-circle]").first()).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.locator("#tile-102 [data-planet-circle]").first()).toBeVisible({
    timeout: 30_000,
  });

  const panel = page.getByRole("complementary", { name: "Tactical action" });

  // --- ACTIVATION ----------------------------------------------------------------
  await clickTile(page, "ACTIVATION", "101");
  const confirm = page.getByRole("dialog", { name: "Activate system" });
  await expect(confirm).toBeVisible();
  await expect(confirm.getByRole("button", { name: "Activate", exact: true })).toBeEnabled();
  await clickStep(
    page,
    "ACTIVATION",
    confirm.getByRole("button", { name: "Activate", exact: true }),
  );
  await expect(confirm).toBeHidden();
  await expect(panel).toBeVisible();
  await stepShot(page, "ACTIVATION");

  // --- MOVE SHIPS -----------------------------------------------------------------
  await clickTile(page, "MOVE_SHIPS", "102");
  const picker = page.getByRole("group", { name: "Pick units moving from 102" });
  await expect(picker).toBeVisible();
  const carrierCard = picker.getByRole("button", { name: /Carrier.*selected$/ });
  await expect(carrierCard).toBeEnabled();
  await clickStep(page, "MOVE_SHIPS", carrierCard, { modifiers: ["Shift"] });
  const dreadCard = picker.getByRole("button", { name: /Dreadnought.*selected$/ });
  await expect(dreadCard).toBeEnabled();
  await clickStep(page, "MOVE_SHIPS", dreadCard, { modifiers: ["Shift"] });
  const cargoCard = picker.getByRole("button", { name: /Spec Ops.*selected$/ });
  await expect(cargoCard).toBeEnabled();
  await clickStep(page, "MOVE_SHIPS", cargoCard, { modifiers: ["Shift"] });
  await clickStep(page, "MOVE_SHIPS", picker.getByRole("button", { name: /^Add\b/ }));
  await expect(picker).toBeHidden();
  const fly = panel.getByRole("button", { name: /^Fly \d+ ship/ });
  await expect(fly).toBeEnabled();
  await stepShot(page, "MOVE_SHIPS");
  await clickStep(page, "MOVE_SHIPS", fly);

  // --- SPACE CANNON OFFENSE -------------------------------------------------------
  // Movement ends by itself after Fly (T-0639): no "Next step" click.
  const cannonPass = panel.getByRole("button", { name: "Don't fire", exact: true });
  await expect(cannonPass).toBeVisible({ timeout: 15_000 });
  await stepShot(page, "SPACE_CANNON_OFFENSE");
  await clickStep(page, "SPACE_CANNON_OFFENSE", cannonPass);
  const nextAfterCannon = panel.getByRole("button", { name: "Next step", exact: true });
  await expect(nextAfterCannon).toBeEnabled({ timeout: 15_000 });
  await clickStep(page, "SPACE_CANNON_OFFENSE", nextAfterCannon);

  // --- SPACE COMBAT ---------------------------------------------------------------
  await playBattle(page, "Space", "SPACE_COMBAT");
  // Closing the battle continues the action by itself (T-0639): no "Next step" click.

  // --- INVASION: BOMBARDMENT ------------------------------------------------------
  // T-0665: the invasion opens the fullscreen scene on the system's planets; the action
  // panel is hidden while the scene is open.
  const invasion = page.getByRole("dialog", { name: /^Invasion of / });
  await expect(invasion).toBeVisible({ timeout: 20_000 });
  const rollBombard = invasion.getByRole("button", { name: "Roll bombardment" });
  await expect(rollBombard).toBeVisible({ timeout: 15_000 });
  await waitForTrail(page, "Bombardment");
  await stepShot(page, "INVASION_BOMBARDMENT");
  await clickStep(page, "INVASION_BOMBARDMENT", rollBombard);
  const bombardAssign = invasion.getByRole("group", { name: "Bombardment" });
  await expect(bombardAssign).toBeVisible({ timeout: 20_000 });
  await clickStep(
    page,
    "INVASION_BOMBARDMENT",
    bombardAssign.getByRole("button", { name: "Auto", exact: true }),
  );
  const bombardConfirm = bombardAssign.getByRole("button", { name: /^Confirm \d+\/\d+$/ });
  await expect(bombardConfirm).toBeEnabled();
  await clickStep(page, "INVASION_BOMBARDMENT", bombardConfirm);
  // Settled bombardment advances by itself to Commit (T-0640): no "Continue to commit" click.

  // --- INVASION: COMMIT GROUND FORCES --------------------------------------------
  // The landing target is picked on the planet cards inside the scene; the armed unit chip
  // defaults to the only cargo type.
  const horizonCard = invasion.getByRole("article", { name: "Planet Horizon" });
  const elnathCard = invasion.getByRole("article", { name: "Planet El'Nath" });
  const horizonName = horizonCard.getByText("Horizon", { exact: true });
  const elnathName = elnathCard.getByText("El'Nath", { exact: true });
  const unitChips = invasion.getByRole("group", { name: "Unit to land" });
  await expect(unitChips).toBeVisible({ timeout: 15_000 });
  await waitForTrail(page, "Commit ground forces");
  await expect(horizonCard).toBeVisible({ timeout: 15_000 });
  await expect(elnathCard).toBeVisible();
  await clickStep(page, "INVASION_COMMIT", horizonName);
  await clickStep(page, "INVASION_COMMIT", horizonName);
  await clickStep(page, "INVASION_COMMIT", elnathName);
  await clickStep(page, "INVASION_COMMIT", elnathName);
  await stepShot(page, "INVASION_COMMIT");
  const landUnits = invasion.getByRole("button", { name: /^Land \d+ units?$/ });
  await expect(landUnits).toBeEnabled();
  await clickStep(page, "INVASION_COMMIT", landUnits);
  // "Land N units" commits and advances in one click: no "Continue to Space Cannon Defense".

  // --- INVASION: SPACE CANNON DEFENSE --------------------------------------------
  const defensePass = invasion.getByRole("button", { name: "Don't fire", exact: true });
  await expect(defensePass).toBeVisible({ timeout: 15_000 });
  await waitForTrail(page, "Space cannon defense");
  await stepShot(page, "INVASION_SPACE_CANNON_DEFENSE");
  await clickStep(page, "INVASION_SPACE_CANNON_DEFENSE", defensePass);
  // Settled Space Cannon Defense advances by itself to ground combat (T-0640).

  // --- INVASION: GROUND COMBAT ---------------------------------------------------
  const fight = invasion.getByRole("button", { name: "Fight for El'Nath", exact: true });
  await expect(fight).toBeVisible({ timeout: 15_000 });
  await clickStep(page, "INVASION_GROUND_COMBAT", fight);
  await playBattle(page, "Ground", "INVASION_GROUND_COMBAT");
  // Closing the ground battle returns to the invasion scene, which advances to Establish
  // Control by itself.
  await expect(invasion).toBeVisible({ timeout: 15_000 });

  // --- INVASION: ESTABLISH CONTROL ------------------------------------------------
  const finishInvasion = invasion.getByRole("button", { name: "Finish invasion", exact: true });
  await expect(finishInvasion).toBeVisible({ timeout: 15_000 });
  await waitForTrail(page, "Establish control");
  await stepShot(page, "INVASION_ESTABLISH");
  await clickStep(page, "INVASION_ESTABLISH", finishInvasion);
  await expect(invasion).toBeHidden({ timeout: 15_000 });

  // --- INVASION CLOSE (footer Next step) -----------------------------------------
  await expect(panel).toBeVisible({ timeout: 15_000 });
  const nextAfterInvasion = panel.getByRole("button", { name: "Next step", exact: true });
  await expect(nextAfterInvasion).toBeVisible({ timeout: 15_000 });
  await expect(
    panel.getByText(/Invasion resolved for this action/),
  ).toBeVisible({ timeout: 15_000 });
  await waitForTrail(page, "Invasion");
  await stepShot(page, "INVASION_CLOSE");
  await expect(nextAfterInvasion).toBeEnabled();
  await clickStep(page, "INVASION_CLOSE", nextAfterInvasion);

  // --- PRODUCTION -----------------------------------------------------------------
  // T-0641: production lives in the action panel with one finish control that produces the
  // order and ends the action in one click (no fullscreen production dialog, no second click).
  await waitForTrail(page, "Production");
  const moreInfantry = panel.getByRole("button", { name: "More Spec Ops I", exact: true });
  await expect(moreInfantry).toBeEnabled({ timeout: 20_000 });
  await clickStep(page, "PRODUCTION", moreInfantry);
  await stepShot(page, "PRODUCTION");
  const produceAndEnd = panel.getByRole("button", {
    name: /^Produce \d+ for .* and end action$/,
  });
  await expect(produceAndEnd).toBeEnabled();
  await clickStep(page, "PRODUCTION", produceAndEnd);
  await expect(panel).toBeHidden({ timeout: 15_000 });

  // End of action: the tactical window is gone and the state has no active system.
  const finalStateResponse = await page.request.get("/bot/state");
  const finalBody = (await finalStateResponse.json()) as {
    state: { active_system: string | null; tactical_step: string | null };
  };
  expect(finalBody.state.active_system).toBeNull();
  expect(finalBody.state.tactical_step).toBeNull();
  await extraShot(page, "12-action-ended");

  const budget = JSON.parse(readFileSync("e2e/flowBudget.json", "utf8")) as Record<
    string,
    number
  >;
  // T-0640/T-0641: the action panel carries every tactical step (movement, invasion,
  // production), anchored at its top-left corner (it grows down/right between steps); the
  // position assertion covers production too.
  const PANEL_POSITION_FIXME = false;
  const report = finishFlow(page, {
    budgetPath: "e2e/flowBudget.json",
    checkPanelPosition: !PANEL_POSITION_FIXME,
    log: (line) => console.log(line),
  });
  expect(Object.keys(budget).sort()).toEqual(Object.keys(report.counts).sort());
});
