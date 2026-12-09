/**
 * Table scenes of the trailer v2 (T-0251), each on the presentation table (`table.ts`) and played
 * through the real routes:
 *
 * - 26 Stellar Converter: the relic in hand (God-Mode), a dreadnought next to a Letnev world, then
 *   `POST /relic/play` with a planet the engine itself offers (`GET /relic/stellarconverter/inputs`).
 * - 27 Galactic Council: AGENDA phase through `/phase/skip` (ACTION -> STATUS -> AGENDA, as
 *   `tests/test_flows_agenda.py`), the agenda deck set to a For/Against law, then the speaker reveals
 *   it and the table votes one by one (`/agenda/reveal`, `/agenda/vote`).
 * - 29 Victory: the Muaat seat reaches 10 victory points (God-Mode), the engine ends the game
 *   (`game_end.apply_victory`) and the victory screen opens.
 */
import type { Api, GameState } from "../live/api";
import { declineAll, MECATOL, prepareTable, type Board, type Table } from "./table";

type Json = Record<string, unknown>;

/** Non-home systems next to Mecatol Rex with planets, most planets first. */
function ring(board: Board): string[] {
  return board
    .neighbours(MECATOL)
    .filter((position) => !board.homes.has(position) && !board.taken.has(position))
    .sort((a, b) => board.planets(b).length - board.planets(a).length || a.localeCompare(b));
}

// ------------------------------------------------------------------------------ 26 converter

export type ConverterScene = { table: Table; seat: string; planet: string; focus: string };

export async function prepareConverter(api: Api): Promise<ConverterScene> {
  let seat = "";
  let target = "";
  let wanted = "";
  const table = await prepareTable(api, "The Embers of Muaat", (board) => {
    seat = board.table.seat["The Embers of Muaat"];
    const enemy = board.table.seat["The Barony of Letnev"];
    board.extras.delete(seat);
    target = ring(board)[0];
    board.ground(target, enemy);
    board.fleet(target, enemy, { cruiser: 1, destroyer: 1 });
    const source = board
      .neighbours(target)
      .filter((p) => p !== MECATOL && !board.homes.has(p) && !board.taken.has(p))[0];
    if (!source) throw new Error("no system next to the converter's target");
    board.fleet(source, seat, { warsun: 1, dreadnought: 2, carrier: 1, cruiser: 2, fighter: 3 });
    const player = board.state.players[seat] as Json;
    player.relics = [...((player.relics as string[] | undefined) ?? []), "stellarconverter"];
    wanted = board.planets(target)[0] ?? "";
  });
  const inputs = await api.get<{ inputs: { options?: { value: string }[] }[] }>(
    `/relic/stellarconverter/inputs?player_id=${encodeURIComponent(seat)}`,
  );
  const offered = inputs.inputs[0]?.options?.map((option) => option.value) ?? [];
  const planet = offered.includes(wanted) ? wanted : offered[0];
  if (!planet) throw new Error("Stellar Converter offers no planet");
  return { table, seat, planet, focus: target };
}

export async function playConverter(api: Api, scene: ConverterScene): Promise<void> {
  await api.post("/relic/play", {
    player_id: scene.seat,
    relic_id: "stellarconverter",
    params: { planet: scene.planet },
  });
}

// ------------------------------------------------------------------------------ 27 council

type RawState = GameState & {
  phase?: string;
  speaker_id?: string;
  decks?: Json;
  agenda?: { vote_order?: string[] } | null;
};

/** For/Against laws for the reveal, first is drawn (ids of `assets/data/agendas`). */
const COUNCIL_DECK = ["mutiny", "grant_reallocation"];

export async function prepareCouncil(api: Api): Promise<{ table: Table; speaker: string }> {
  const table = await prepareTable(api, "The Embers of Muaat", () => undefined);
  await api.post("/god-mode/patch", { custodians_removed: true });
  for (let i = 0; i < 3; i += 1) {
    const phase = (await api.get<{ state: RawState }>("/state")).state.phase;
    if (phase === "AGENDA") break;
    await api.post("/phase/skip");
  }
  const raw = (await api.get<{ state: RawState }>("/state")).state;
  if (raw.phase !== "AGENDA") throw new Error(`council: phase is ${raw.phase}, not AGENDA`);
  raw.decks = { ...(raw.decks ?? {}), agenda_deck: COUNCIL_DECK, agenda_deck_seeded: true };
  await api.put("/state", raw);
  return { table, speaker: String(raw.speaker_id ?? "") };
}

/** Voters in the engine's vote order, each with every planet it controls. */
export async function councilVoters(api: Api): Promise<{ id: string; planets: string[] }[]> {
  const raw = (await api.get<{ state: RawState }>("/state")).state;
  const order = raw.agenda?.vote_order ?? Object.keys(raw.players);
  return order.map((id) => ({
    id,
    planets: ((raw.players[id] as Json).controlled_planets as string[] | undefined) ?? [],
  }));
}

// ------------------------------------------------------------------------------ 25 orchestra

/**
 * The Firmament with one plot in play carrying a rival's token (as `_with_plot` in
 * `tests/factions/test_flows_firmament.py`), then Puppets of the Blade flips it to the Obsidian and
 * fires The Blade's Orchestra (`obsidian_fx` / `obsidian_orchestra`).
 */
export async function prepareOrchestra(api: Api): Promise<{ table: Table; seat: string; focus: string }> {
  let seat = "";
  let focus = "";
  const table = await prepareTable(api, "The Firmament", (board) => {
    seat = board.table.seat["The Firmament"];
    const rival = board.table.seat["The Embers of Muaat"];
    const player = board.state.players[seat] as Json & { private?: Json };
    const hidden = (player.private ?? {});
    hidden.plot_hand = ((hidden.plot_hand as string[] | undefined) ?? []).filter((p) => p !== "assail");
    hidden.plot_identities = { "1": "assail" };
    player.private = hidden;
    player.plots = [{ identifier: 1, tokens: [rival], plot: null }];
    focus = board.home(seat);
  });
  return { table, seat, focus };
}

export async function playPuppets(api: Api, seat: string): Promise<void> {
  await api.post("/faction-component/play", {
    player_id: seat,
    kind: "ability",
    component_id: "puppetsoftheblade",
    params: {},
  });
}

// ------------------------------------------------------------------------------ 16 battle

export type BattleScene = {
  table: Table;
  attacker: string;
  defender: string;
  from: string;
  to: string;
  faction: string;
  /** Set once the engine reports an active combat. */
  started?: boolean;
};

/** Full fleets, 8 non-fighter ships a side (the fleet pool), next to each other on the ring. */
export async function prepareBattle(api: Api): Promise<BattleScene> {
  let attacker = "";
  let defender = "";
  let from = "";
  let to = "";
  const table = await prepareTable(api, "The Embers of Muaat", (board) => {
    attacker = board.table.seat["The Embers of Muaat"];
    defender = board.table.seat["The Barony of Letnev"];
    to = ring(board)[0];
    board.fleet(to, defender, { dreadnought: 3, carrier: 1, cruiser: 2, destroyer: 2, fighter: 3 });
    from = board
      .neighbours(to)
      .filter((p) => p !== MECATOL && !board.homes.has(p) && !board.taken.has(p))[0];
    if (!from) throw new Error("no staging system next to the battle");
    board.fleet(from, attacker, { warsun: 1, dreadnought: 3, cruiser: 2, destroyer: 2, fighter: 4 });
  });
  const state = await api.state();
  const faction = String(state.players[attacker].faction ?? "");
  return { table, attacker, defender, from, to, faction, started: false };
}

/** The attack: activation, the whole fleet flies in (the movement animation), on to space combat. */
export async function launchAttack(api: Api, scene: BattleScene): Promise<void> {
  await api.post("/tactical/activate", { position: scene.to });
  await declineAll(api, scene.table);
  await api.post("/tactical/move", {
    faction: scene.faction,
    fromPosition: scene.from,
    ships: [
      { baseType: "warsun", count: 1 },
      { baseType: "dreadnought", count: 3 },
      { baseType: "cruiser", count: 2 },
      { baseType: "destroyer", count: 2 },
    ],
    cargo: [{ baseType: "fighter", count: 4 }],
    route: [scene.from, scene.to],
  });
}

type BattleView = {
  active?: boolean;
  step?: string | null;
  assigning?: string;
  required?: Record<string, number>;
  attacker?: BattleSide;
  defender?: BattleSide;
};
type BattleSide = { faction: string; units: { baseType: string; count: number; damaged?: number; sustainable?: number }[] };

/**
 * One step of the combat, as the flow harness drives it (`flow_harness.py` `fight`/`assign_auto`).
 * Returns the step taken, or `null` when the combat is over.
 */
export async function battleStep(api: Api, scene: BattleScene): Promise<string | null> {
  const state = (await api.get<{ state: Json }>("/state")).state;
  if (!state.active_combat) {
    if (scene.started) return null; // the combat has ended
    // Before the combat: step on (movement -> space cannon -> space combat), as `to_step` does;
    // entering SPACE_COMBAT starts the combat, by hand only if it did not (`start_space_combat`).
    if (state.tactical_step === "SPACE_COMBAT") await api.post("/tactical/battle/start", {});
    else await api.post("/tactical/step/next");
    await declineAll(api, scene.table);
    return "step";
  }
  scene.started = true;
  const view = await api.get<BattleView>("/tactical/battle");
  if (!view.active || !view.step || view.step === "DONE") return null;
  switch (view.step) {
    case "AFB":
      await api.post("/tactical/battle/afb");
      break;
    case "ROLL":
      await api.post("/tactical/battle/roll");
      break;
    case "ASSIGN":
      await assignAuto(api, view);
      break;
    case "TRIGGERS":
      await declineAll(api, scene.table);
      break;
    case "ANNOUNCE":
      for (const id of [scene.attacker, scene.defender]) {
        await api
          .post("/tactical/battle/announce-retreat", { faction: id, announce: false })
          .catch(() => undefined);
      }
      break;
    default:
      await declineAll(api, scene.table);
  }
  return view.step;
}

async function assignAuto(api: Api, view: BattleView): Promise<void> {
  for (const [faction, need] of Object.entries(view.required ?? {})) {
    if (need <= 0 || faction !== view.assigning) continue;
    const side = view.attacker?.faction === faction ? view.attacker : view.defender;
    if (!side) continue;
    let left = need;
    const sustain: { baseType: string; count: number }[] = [];
    const destroy: { baseType: string; count: number }[] = [];
    const damaged: { baseType: string; count: number }[] = [];
    const fresh: Record<string, number> = {};
    for (const unit of side.units) {
      const take = Math.min(left, unit.sustainable ?? 0);
      if (take) {
        sustain.push({ baseType: unit.baseType, count: take });
        left -= take;
      }
      fresh[unit.baseType] = unit.count - (unit.damaged ?? 0) - take;
    }
    for (const unit of side.units) {
      const take = Math.min(left, fresh[unit.baseType]);
      if (take) {
        destroy.push({ baseType: unit.baseType, count: take });
        left -= take;
      }
    }
    for (const unit of side.units) {
      const take = Math.min(left, unit.damaged ?? 0);
      if (take) {
        damaged.push({ baseType: unit.baseType, count: take });
        left -= take;
      }
    }
    try {
      await api.post("/tactical/battle/assign", { faction, sustain, destroy, destroyDamaged: damaged });
    } catch {
      // Anti-Fighter Barrage hits may land only on fighters: lose fighters first.
      const fighters = side.units.find((unit) => unit.baseType === "fighter")?.count ?? 0;
      await api.post("/tactical/battle/assign", {
        faction,
        sustain: [],
        destroy: [{ baseType: "fighter", count: Math.min(need, fighters) }],
        destroyDamaged: [],
      });
    }
  }
}

// ------------------------------------------------------------------------------ 29 victory

export async function prepareVictory(api: Api): Promise<{ table: Table; winner: string }> {
  const table = await prepareTable(api, "The Embers of Muaat", () => undefined);
  return { table, winner: table.seat["The Embers of Muaat"] };
}

/** Final scores: the winner reaches 10, the rest of the table close behind. */
export async function crownWinner(api: Api, table: Table, winner: string): Promise<void> {
  // The whole state through PUT /state (as `Flow.set_deck`): the round number is not a patch
  // field, and a game won in round 1 reads wrong on the victory screen.
  const raw = (await api.get<{ state: RawState & { round_number?: number } }>("/state")).state;
  raw.round_number = 6;
  const scores = [8, 7, 7, 6, 5];
  let i = 0;
  for (const id of table.playerIds) {
    (raw.players[id] as Json).victory_points = id === winner ? 10 : scores[i++ % scores.length];
  }
  await api.put("/state", raw);
}
