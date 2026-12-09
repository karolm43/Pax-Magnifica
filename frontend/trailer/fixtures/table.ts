/**
 * The trailer's presentation table (T-0251): a six-seat game with the trailer's factions, built
 * through the real routes (`/game/new` -> `/setup/skip`) and dressed with one God-Mode patch so the
 * board reads as a game in progress. A fixture, not bot logic: the patch only places pieces; every
 * hero is then USED through the normal routes, so the real Activity entry fires the real moment.
 *
 * `prepareTable` gives the shot a {@link Board} to place its own situation first; afterwards every
 * seat without a role in the shot gets a fleet at home and in two neighbouring systems, with ground
 * forces on their planets.
 */
import type { Api, GameState, MapView, SystemState } from "../live/api";
import { seatName } from "./names";

export const TRAILER_FACTIONS = [
  "The Embers of Muaat",
  "The Barony of Letnev",
  "The Mahact Gene-Sorcerers",
  "The Ghosts of Creuss",
  "The L1Z1X Mindnet",
  "The Firmament",
] as const;

export type TrailerFaction = (typeof TRAILER_FACTIONS)[number];

export const MECATOL = "000";
const FLEET_POOL = 8;
const REMOTE_FLEET = { carrier: 1, cruiser: 1, destroyer: 1, fighter: 2 };

export type Ships = Record<string, number>;

export type Table = {
  playerIds: string[];
  /** Seat id by faction name. */
  seat: Record<TrailerFaction, string>;
  /** Faction id (as the engine names it) by seat id. */
  factionId: Record<string, string>;
};

/** Placement helpers handed to the shot before the patch is sent. */
export type Board = {
  table: Table;
  state: GameState;
  homes: Set<string>;
  /** Home position of a seat (the slot on the ring; Creuss's is the gate). */
  home(seat: string): string;
  neighbours(position: string): string[];
  planets(position: string): string[];
  systemId(position: string): string;
  /** Positions the shot used; the dressing of the other seats avoids them. */
  taken: Set<string>;
  fleet(position: string, seat: string, ships: Ships): void;
  ground(position: string, seat: string, index?: number): void;
  unlockHero(seat: string, hero: string): void;
  /** Seats that only dress the board (no role in the shot). */
  extras: Set<string>;
};

export type TableOptions = {
  /**
   * Every seat is a bot (shot 41): the server's bot loop (`e2e_server.py --bots`) plays the
   * table on its own from the dressed board on.
   */
  bots?: boolean;
};

export async function prepareTable(
  api: Api,
  active: TrailerFaction,
  place: (board: Board) => void,
  options: TableOptions = {},
): Promise<Table> {
  const factions = await api.factions();
  const idByName = new Map(factions.map((faction) => [faction.name, faction.id]));
  const difficulty = options.bots ? await botDifficulty(api) : null;
  const seats = TRAILER_FACTIONS.map((name, index) => {
    const factionId = idByName.get(name);
    if (!factionId) throw new Error(`unknown faction ${name}`);
    return difficulty
      ? { faction_id: factionId, control_type: "BOT", difficulty, name: seatName(index) }
      : { faction_id: factionId, control_type: "HUMAN", name: seatName(index) };
  });
  await api.post("/game/new", {
    players: seats,
    seed: 2026,
    reaction_window_seconds: 2,
    quick_reaction_windows: true,
  });
  await api.post("/setup/skip");

  const state = await api.state();
  const playerIds = Object.keys(state.players);
  const seat = {} as Record<TrailerFaction, string>;
  const factionId: Record<string, string> = {};
  for (const name of TRAILER_FACTIONS) {
    const id = idByName.get(name) ?? "";
    const found = Object.entries(state.players).find(([, player]) => player.faction === id)?.[0];
    if (!found) throw new Error(`no seat for ${name}`);
    seat[name] = found;
    factionId[found] = id;
  }
  const table: Table = { playerIds, seat, factionId };

  const map = await api.get<MapView>("/map");
  const tileByPosition = new Map(map.tiles.map((tile) => [tile.position, tile]));
  const patch: GameState = structuredClone(state);
  const homes = new Set(
    Object.values(state.players)
      .map((player) => player.home_position)
      .filter((position): position is string => typeof position === "string"),
  );
  for (const id of playerIds) {
    patch.players[id].strategy_cards = [1, 2, 3, 4, 5, 6, 7, 8];
    patch.players[id].fleet_cc = FLEET_POOL;
    patch.players[id].tactical_cc = 4;
    patch.players[id].trade_goods = 12;
  }

  const system = (position: string): SystemState => {
    const existing = patch.systems[position];
    if (existing) return existing;
    const created: SystemState = {
      position,
      system_id: tileByPosition.get(position)?.system_id ?? "",
      space_units: {},
      planet_units: {},
      planet_owners: {},
      added_planets: [],
    };
    patch.systems[position] = created;
    return created;
  };
  const planets = (position: string): string[] => tileByPosition.get(position)?.planets ?? [];
  const board: Board = {
    table,
    state: patch,
    homes,
    taken: new Set([MECATOL]),
    extras: new Set(playerIds),
    home: (id) => String(patch.players[id].home_position ?? ""),
    neighbours: (position) =>
      map.edges
        .filter((edge) => edge.kind === "adjacent" && (edge.a === position || edge.b === position))
        .map((edge) => (edge.a === position ? edge.b : edge.a))
        .sort(),
    planets,
    systemId: (position) => String(system(position).system_id ?? ""),
    fleet(position, id, ships) {
      const current = system(position);
      current.space_units = {
        ...(current.space_units ?? {}),
        [id]: { ...((current.space_units ?? {})[id] ?? {}), ...ships },
      };
      this.taken.add(position);
    },
    ground(position, id, index = 0) {
      const current = system(position);
      const put = (planet: string, units: Ships): void => {
        current.planet_units = {
          ...(current.planet_units ?? {}),
          [planet]: { ...((current.planet_units ?? {})[planet] ?? {}), [id]: units },
        };
        current.planet_owners = { ...(current.planet_owners ?? {}), [planet]: id };
      };
      const list = planets(position);
      if (list[index]) put(list[index], { infantry: 2, mech: 1 });
      if (list[index + 1]) put(list[index + 1], { pds: 1 });
      this.taken.add(position);
    },
    unlockHero(id, hero) {
      patch.players[id].leader_states = {
        ...(patch.players[id].leader_states ?? {}),
        [hero]: "unlocked",
      };
    },
  };

  place(board);

  // Dress the board: every extra seat holds its home and two neighbours.
  for (const id of playerIds) {
    if (!board.extras.has(id)) continue;
    const home = board.home(id);
    if (!home) continue;
    board.fleet(home, id, { cruiser: 1, destroyer: 1, fighter: 2 });
    const spots = board
      .neighbours(home)
      .filter((position) => !homes.has(position) && !board.taken.has(position))
      .slice(0, 2);
    for (const spot of spots) {
      board.fleet(spot, id, REMOTE_FLEET);
      board.ground(spot, id);
    }
  }

  await api.post("/god-mode/patch", {
    players: patch.players,
    systems: patch.systems,
    phase: "ACTION",
    active_player_id: seat[active],
    rng_seed: 7,
  });
  return table;
}

/** The hardest difficulty the engine offers (`/engine/config`, the list the wizard shows). */
async function botDifficulty(api: Api): Promise<string> {
  const config = await api.get<{ valid_difficulties?: string[] }>("/engine/config");
  const levels = config.valid_difficulties ?? [];
  // `assets/config/engine_config.json`: EASY / NORMAL / HARD (every live seat plays greedy).
  const preferred = ["HARD", "NORMAL"].find((level) => levels.includes(level));
  const level = preferred ?? levels[levels.length - 1];
  if (!level) throw new Error("the engine offers no bot difficulty");
  return level;
}

/** Declines every optional offer of the table (except `except`'s), so the engine moves on. */
export async function declineAll(api: Api, table: Table, except: string | null = null): Promise<void> {
  for (let round = 0; round < 30; round += 1) {
    let declined = false;
    for (const id of table.playerIds) {
      if (id === except) continue;
      for (const offer of await api.offers(id)) {
        if (offer.mandatory) continue;
        await api.post("/offers/decline", { actor_id: id, offer_id: offer.id });
        declined = true;
      }
    }
    if (!declined) return;
  }
}

/** Plays a hero through the real faction-component route. */
export async function useHero(
  api: Api,
  seat: string,
  hero: string,
  params: Record<string, unknown> = {},
): Promise<void> {
  await api.post("/faction-component/play", {
    player_id: seat,
    kind: "leader",
    component_id: hero,
    params,
  });
}
