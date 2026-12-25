/*
 * Shared backend-built tactical board for the e2e specs (tactical-flow.e2e.ts, popover-scale.e2e.ts):
 * fixed map string + God-Mode state PUT — my Sol fleet (2 carriers + dreadnought + 4 ground
 * forces) one system away from a Hacan system with a ship, a PDS on Horizon and 2 infantry on
 * El'Nath; my space dock sits on Luthien VI in the active system. The RNG seed is fixed so
 * combat is deterministic, leaders are locked and there are no action cards, so no reaction
 * offer blocks the flow. Quick reaction windows stay on.
 */
import type { Page } from "@playwright/test";
import { expect, resetServer } from "./fixtures";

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

/** Builds the scenario board through the backend (one human Sol, one easy Hacan bot). */
export async function createScenario(page: Page): Promise<void> {
  await resetServer(page);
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

/** Board scale in this browser (same walk as e2e/network-game.e2e.ts). */
export async function boardZoom(page: Page): Promise<number> {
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
 * `onClick` defaults to a plain mouse click; tactical-flow passes its budgeted click.
 */
export async function clickTileAt(
  page: Page,
  position: string,
  onClick: (x: number, y: number) => Promise<void> = async (x, y) => {
    await page.mouse.click(x, y);
  },
): Promise<void> {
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
      await onClick(x, y);
      return;
    }
  }
  throw new Error(`No clickable map target found inside tile ${position}`);
}

/** Waits for an optional setup overlay; absence is the normal path on a direct /game arrival. */
async function clickSetupIfShown(
  locator: ReturnType<Page["getByRole"]>,
  timeout: number,
): Promise<void> {
  try {
    await locator.waitFor({ state: "visible", timeout });
  } catch {
    return;
  }
  await locator.click();
}

/** Dismisses the intro Skip and the faction briefing when a fresh /game load shows them. */
export async function dismissStartOverlays(page: Page): Promise<void> {
  await clickSetupIfShown(page.getByRole("button", { name: "Skip", exact: true }), 2_500);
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
