/**
 * Fixture for shot 20 - Muaat's Nova Seed played in a real game (T-0250).
 *
 * A fresh six-seat game (the trailer's factions) is set up through the real routes:
 * `/game/new` -> `/setup/skip` -> `/god-mode/patch` for the presentation situation. The patch is
 * allowed here (a fixture, not bot logic); the hero itself is then USED through the normal routes
 * (`/tactical/activate` -> `/tactical/move` -> `/offers/accept`), so the real Activity entry fires
 * the real key moment.
 *
 * Situation: Muaat's war sun sits on Mecatol Rex with an escort and a second, heavy Muaat fleet
 * waits next to the target; a Letnev fleet with ground forces holds the neighbour with the most
 * planets. The war sun moves there and the hero turns that system into a supernova. Every seat
 * also keeps fleets in two of its neighbouring systems and ground forces on some planets, so the
 * board reads as a real game, not an empty setup. The target is always adjacent to Mecatol Rex,
 * so the board's own camera can centre it.
 */
import type { Api, GameState, MapView, Offer, SystemState } from "../live/api";
import { seatName } from "./names";

/** The trailer's factions (`docs/trailer/SCENARIUSZ.md`); the first seat is the human Muaat. */
const FACTIONS = [
  "The Embers of Muaat",
  "The Barony of Letnev",
  "The Mahact Gene-Sorcerers",
  "The Ghosts of Creuss",
  "The L1Z1X Mindnet",
  "The Firmament",
] as const;

const MUAAT_HERO = "muaathero";
/** Mecatol Rex's position in the map layout; the war sun starts on the throne and flies out. */
const MECATOL = "000";
/** Fleet pool for every seat: the limit is per system, and the fixture puts 5-8 ships per system. */
const FLEET_POOL = 8;

/** Ships a remote seat keeps in one of its neighbouring systems. */
const REMOTE_FLEET = { carrier: 1, cruiser: 1, destroyer: 1, fighter: 2 };
/** The Muaat fleet that waits next to the target: war sun + two dreadnoughts + escorts. */
const BIG_MUAAT_FLEET = { warsun: 1, dreadnought: 2, carrier: 1, cruiser: 2, destroyer: 2, fighter: 4 };
/** The war sun that flies from Mecatol into the target. */
const MOVER_FLEET = { warsun: 1, cruiser: 2, destroyer: 2, fighter: 2 };
/** The Letnev fleet in the target system; the supernova destroys all of it. */
const TARGET_FLEET = { carrier: 1, destroyer: 2, cruiser: 2, fighter: 3 };

export type NovaSeedGame = {
  /** Every seat, so reaction windows can be settled for the whole table. */
  playerIds: string[];
  muaat: string;
  muaatFaction: string;
  enemy: string;
  /** System the war sun leaves (Mecatol Rex). */
  start: string;
  /** System with the enemy fleet that becomes the supernova. */
  target: string;
};

/** Creates the game and the presentation situation. Returns everything the shot needs. */
export async function prepareNovaSeedGame(api: Api): Promise<NovaSeedGame> {
  const factions = await api.factions();
  const idByName = new Map(factions.map((faction) => [faction.name, faction.id]));
  const seats = FACTIONS.map((name, index) => {
    const factionId = idByName.get(name);
    if (!factionId) throw new Error(`unknown faction ${name}`);
    return { faction_id: factionId, control_type: "HUMAN", name: seatName(index) };
  });

  await api.post("/game/new", {
    players: seats,
    seed: 2026,
    // Two-second reaction windows: the fixture is a presentation, nobody reacts, and the
    // capture must not wait 20 s on a window.
    reaction_window_seconds: 2,
    quick_reaction_windows: true,
  });
  await api.post("/setup/skip");

  const state = await api.state();
  const playerIds = Object.keys(state.players);
  const muaatFactionId = idByName.get(FACTIONS[0]);
  const enemyFactionId = idByName.get(FACTIONS[1]);
  if (!muaatFactionId || !enemyFactionId) throw new Error("the trailer's factions are missing");
  const muaat = findPlayer(state, muaatFactionId);
  const enemy = findPlayer(state, enemyFactionId);
  const muaatFaction = state.players[muaat].faction ?? FACTIONS[0];

  const map = await api.get<MapView>("/map");
  const tileByPosition = new Map(map.tiles.map((tile) => [tile.position, tile]));
  const homes = new Set(
    Object.values(state.players)
      .map((player) => player.home_position)
      .filter((position): position is string => typeof position === "string"),
  );
  const neighboursOf = (position: string): string[] =>
    map.edges
      .filter((edge) => edge.kind === "adjacent" && (edge.a === position || edge.b === position))
      .map((edge) => (edge.a === position ? edge.b : edge.a));

  const target = neighboursOf(MECATOL)
    .filter((position) => (tileByPosition.get(position)?.planets.length ?? 0) > 0)
    .filter((position) => !homes.has(position))
    // Most planets first, then the first position: stable for a seeded map.
    .sort(
      (a, b) =>
        (tileByPosition.get(b)?.planets.length ?? 0) -
          (tileByPosition.get(a)?.planets.length ?? 0) || a.localeCompare(b),
    )[0];
  if (!target) throw new Error("no non-home planet system next to Mecatol Rex");

  const patchState: GameState = structuredClone(state);
  for (const playerId of playerIds) {
    patchState.players[playerId].strategy_cards = [1, 2, 3, 4, 5, 6, 7, 8];
    patchState.players[playerId].fleet_cc = FLEET_POOL;
  }
  patchState.players[muaat].leader_states = {
    ...(patchState.players[muaat].leader_states ?? {}),
    [MUAAT_HERO]: "unlocked",
  };
  patchState.players[muaat].tactical_cc = 4;
  patchState.players[muaat].trade_goods = 12;

  const system = (position: string): SystemState => {
    const existing = patchState.systems[position];
    if (existing) return existing;
    const created: SystemState = {
      position,
      system_id: tileByPosition.get(position)?.system_id ?? "",
      space_units: {},
      planet_units: {},
      planet_owners: {},
      added_planets: [],
    };
    patchState.systems[position] = created;
    return created;
  };
  const putFleet = (position: string, playerId: string, ships: Record<string, number>): void => {
    const current = system(position);
    current.space_units = {
      ...(current.space_units ?? {}),
      [playerId]: { ...((current.space_units ?? {})[playerId] ?? {}), ...ships },
    };
  };
  const putGround = (
    position: string,
    playerId: string,
    planet: string,
    units: Record<string, number>,
  ): void => {
    const current = system(position);
    const byPlanet = current.planet_units ?? {};
    current.planet_units = {
      ...byPlanet,
      [planet]: { ...(byPlanet[planet] ?? {}), [playerId]: units },
    };
    current.planet_owners = { ...(current.planet_owners ?? {}), [planet]: playerId };
  };
  const groundOn = (position: string, playerId: string, index = 0): void => {
    const planet = tileByPosition.get(position)?.planets[index];
    if (!planet) return;
    putGround(position, playerId, planet, { infantry: 2, mech: 1 });
    const second = tileByPosition.get(position)?.planets[index + 1];
    if (second) putGround(position, playerId, second, { pds: 1 });
  };

  // The mover and its escort, and the Letnev fleet + ground it flies into.
  putFleet(MECATOL, muaat, MOVER_FLEET);
  const targetSystem = system(target);
  targetSystem.space_units = {
    ...(targetSystem.space_units ?? {}),
    [enemy]: { ...(targetSystem.space_units ?? {})[enemy], ...TARGET_FLEET },
  };
  groundOn(target, enemy);

  // A heavy Muaat fleet in a neighbour of the target (not the throne, not a home).
  const bigFleetSystem = neighboursOf(target)
    .filter((position) => position !== MECATOL && !homes.has(position))
    .sort(
      (a, b) =>
        (tileByPosition.get(b)?.planets.length ?? 0) -
          (tileByPosition.get(a)?.planets.length ?? 0) || a.localeCompare(b),
    )[0];
  if (bigFleetSystem) {
    putFleet(bigFleetSystem, muaat, BIG_MUAAT_FLEET);
    groundOn(bigFleetSystem, muaat);
  }

  // Every other seat holds two neighbouring systems, with ground on their planets.
  const taken = new Set<string>([MECATOL, target, bigFleetSystem ?? ""]);
  for (const playerId of playerIds) {
    if (playerId === muaat || playerId === enemy) continue;
    const home = String(patchState.players[playerId].home_position ?? "");
    if (!home) continue;
    putFleet(home, playerId, { cruiser: 1, destroyer: 1, fighter: 2 });
    const spots = neighboursOf(home)
      .filter((position) => position !== MECATOL && position !== target)
      .filter((position) => !homes.has(position))
      .filter((position) => !taken.has(position))
      .slice(0, 2);
    for (const spot of spots) {
      taken.add(spot);
      putFleet(spot, playerId, REMOTE_FLEET);
      groundOn(spot, playerId);
    }
  }

  await api.post("/god-mode/patch", {
    players: patchState.players,
    systems: patchState.systems,
    phase: "ACTION",
    active_player_id: muaat,
    rng_seed: 7,
  });

  return { playerIds, muaat, muaatFaction, enemy, start: MECATOL, target };
}

function findPlayer(state: GameState, factionId: string): string {
  const found = Object.entries(state.players).find(([, player]) => player.faction === factionId)?.[0];
  if (!found) throw new Error(`no seat for ${factionId}`);
  return found;
}

/** Declines every `may` offer of the table (except `except`), so the engine can move on. */
export async function declineAllOffers(
  api: Api,
  game: NovaSeedGame,
  except: string | null = null,
): Promise<void> {
  for (let round = 0; round < 30; round += 1) {
    let declined = false;
    for (const playerId of game.playerIds) {
      if (playerId === except) continue;
      for (const offer of await api.offers(playerId)) {
        if (offer.mandatory) continue;
        await api.post("/offers/decline", { actor_id: playerId, offer_id: offer.id });
        declined = true;
      }
    }
    if (!declined) return;
  }
}

/** Activation opens "after you activate" windows for the other seats; settle them before shot 20. */
export async function activateTarget(api: Api, game: NovaSeedGame): Promise<void> {
  await api.post("/tactical/activate", { position: game.target });
  await new Promise((resolve) => setTimeout(resolve, 200));
  await declineAllOffers(api, game);
}

/** The real move that arms Nova Seed: the war sun leaves Mecatol and enters the enemy system. */
export async function moveWarSun(api: Api, game: NovaSeedGame): Promise<void> {
  await api.post("/tactical/move", {
    faction: game.muaatFaction,
    fromPosition: game.start,
    ships: [{ baseType: "warsun", count: 1 }],
    cargo: [],
    route: [game.start, game.target],
  });
}

/** Waits for Muaat's Nova Seed decision; other seats' reactions in the queue are declined. */
export async function waitForNovaSeed(
  api: Api,
  game: NovaSeedGame,
  timeoutMs = 15_000,
): Promise<Offer> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const offer = (await api.offers(game.muaat)).find(
      (row) => row.name.includes("Nova Seed") || row.label.includes("Nova Seed"),
    );
    if (offer) return offer;
    await declineAllOffers(api, game, game.muaat);
    await new Promise((resolve) => setTimeout(resolve, 150));
  }
  throw new Error("Nova Seed offer never appeared");
}

/** The hero resolves the tactical action early; end it so the board effect plays on a clean map. */
export async function endTacticalAction(api: Api, game: NovaSeedGame): Promise<void> {
  await declineAllOffers(api, game, game.muaat);
  await api.post("/tactical/end");
}
