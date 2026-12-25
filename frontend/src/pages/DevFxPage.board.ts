/**
 * The board excerpt of `/dev/fx`: seven real systems with real units, built by the same
 * `buildGameContext` the game uses, so every animation plays over the map a player sees.
 * No backend game is needed - the document is made here.
 *
 *            101 home
 *     106 Mecatol   102 asteroids
 *            000 stage
 *     105 empty     103 wormhole
 *            104 rival home
 */
import type {
  EntityData,
  FactionUnits,
  PlayerData,
  PlayerDataResponse,
  TileUnitData,
} from "@/entities/data/types";
import { planets } from "@/entities/data/planets";
import { buildGameContext } from "@/entities/game/buildGameContext";
import { getPlanetsByTileId } from "@/entities/lookup/planets";
import type { GameData } from "@/entities/game/types";

export const OWNER_COLOR = "blue";
export const RIVAL_COLOR = "red";

/** Where things are on the excerpt (map positions). */
export const SPOT = {
  stage: "000",
  home: "101",
  asteroids: "102",
  wormhole: "103",
  rivalHome: "104",
  empty: "105",
  mecatol: "106",
} as const;

/** What stands in the middle: the situation in which the component resolves. */
export type FxScene = {
  resolution?: "defense" | "swap" | "icon" | "parasite" | "seethe" | "nano";
  benediction?: boolean;
  avernus?: boolean;
  /** System in the middle (default: a two-planet system, one planet each). */
  stage?: string;
  /** System at the owner's home (default: the faction's own). */
  home?: string;
  /** Planets of the middle system that are already destroyed (Stellar Converter). */
  destroyed?: string[];
};

const DEFAULT_STAGE = "37";

/** The faction's home system, from the planet data; a faction without one gets Sol's. */
export function homeSystemOf(faction: string): string {
  return planets.find((p) => p.factionHomeworld === faction && p.tileId)?.tileId ?? "01";
}

/** The rival is a faction with a plain home, and never the owner itself. */
export function rivalOf(owner: string): string {
  return owner === "sol" ? "hacan" : "sol";
}

const unit = (entityId: string, count: number): EntityData => ({ entityId, entityType: "unit", count });

function player(faction: string, color: string): PlayerData {
  return {
    discordId: faction,
    userName: faction,
    displayName: faction,
    flexibleDisplayName: faction,
    faction,
    color,
    active: false,
    planets: [],
    exhaustedPlanets: [],
    unitsOwned: [],
    techs: [],
    leaders: [],
    unitCounts: {},
    // Only what the map layers read; the rest of the player sheet never renders here.
  } as unknown as PlayerData;
}

function system(
  systemId: string,
  space: FactionUnits,
  ground: { owner: string; units: EntityData[] }[],
  destroyed: string[] = [],
): TileUnitData {
  const alive = getPlanetsByTileId(systemId).filter((p) => !destroyed.includes(p.id));
  return {
    space,
    planets: Object.fromEntries(
      alive.map((planet, i) => {
        const force = ground.length > 0 ? ground[Math.min(i, ground.length - 1)] : undefined;
        return [
          planet.id,
          {
            controlledBy: force?.owner ?? null,
            // The last force holds the remaining planets, but its units stand on one of them.
            entities: force && i < ground.length ? { [force.owner]: force.units } : {},
            commodities: null,
            planetaryShield: false,
            resources: planet.resources,
            influence: planet.influence,
          },
        ];
      }),
    ),
    ccs: [],
    anomaly: false,
    production: {},
    pds: null,
    destroyedPlanets: destroyed,
  };
}

/** The web-data document of the excerpt (also answers `useGameState` inside the map layers). */
export function fxDocument(owner: string, scene: FxScene = {}): PlayerDataResponse {
  const rival = rivalOf(owner);
  const ids: Record<string, string> = {
    [SPOT.stage]: scene.stage ?? DEFAULT_STAGE,
    [SPOT.home]: scene.home ?? homeSystemOf(owner),
    [SPOT.asteroids]: "44",
    [SPOT.wormhole]: "26",
    [SPOT.rivalHome]: homeSystemOf(rival),
    [SPOT.empty]: "46",
    [SPOT.mecatol]: "18",
  };
  const tileUnitData: Record<string, TileUnitData> = {
    [SPOT.stage]: system(
      ids[SPOT.stage],
      { [owner]: [unit("fs", 1), unit("dn", 1), unit("ca", 1), unit("ff", 2)] },
      [
        { owner, units: [unit("gf", 2), unit("mf", 1)] },
        { owner: rival, units: [unit("gf", 2), unit("pd", 1)] },
      ],
      scene.destroyed,
    ),
    [SPOT.home]: system(ids[SPOT.home], { [owner]: [unit("dn", 1), unit("cv", 1)] }, [
      { owner, units: [unit("sd", 1), unit("pd", 1), unit("gf", 2)] },
    ]),
    [SPOT.asteroids]: system(ids[SPOT.asteroids], { [owner]: [unit("dd", 2)] }, []),
    [SPOT.wormhole]: system(ids[SPOT.wormhole], { [rival]: [unit("ca", 1)] }, [
      { owner: rival, units: [unit("gf", 1)] },
    ]),
    [SPOT.rivalHome]: system(ids[SPOT.rivalHome], { [rival]: [unit("dn", 1), unit("cv", 1)] }, [
      { owner: rival, units: [unit("sd", 1), unit("gf", 3)] },
    ]),
    [SPOT.empty]: system(ids[SPOT.empty], {}, []),
    [SPOT.mecatol]: system(ids[SPOT.mecatol], {}, [{ owner, units: [unit("gf", 2)] }]),
  };
  if (scene.benediction) {
    tileUnitData[SPOT.stage].space[rival] = [unit("dn", 1), unit("cv", 1), unit("ca", 2)];
    tileUnitData[SPOT.wormhole].space = {};
  }
  if (scene.avernus) {
    tileUnitData[SPOT.empty].space[owner] = [{ entityType: "token", entityId: "avernus", count: 1 }];
  }
  // The map under a board effect already shows the resolved move.
  switch (scene.resolution) {
    case "defense":
      tileUnitData[SPOT.stage] = system(ids[SPOT.stage], {}, [
        { owner, units: [unit("pd", 2)] }, { owner, units: [unit("mf", 2)] },
      ]);
      break;
    case "swap":
      tileUnitData[SPOT.home].space[owner] = [unit("dd", 1), unit("cv", 1)];
      tileUnitData[SPOT.asteroids].space[owner] = [unit("dn", 1), unit("dd", 1)];
      break;
    case "icon":
      tileUnitData[SPOT.mecatol].space[owner] = [unit("dn", 1), unit("dd", 2)];
      tileUnitData[SPOT.mecatol].ccs = [owner];
      break;
    case "parasite":
    case "seethe":
      tileUnitData[SPOT.stage] = system(ids[SPOT.stage], {}, [
        { owner, units: [unit("gf", 2)] },
        { owner: rival, units: scene.resolution === "seethe" ? [] : [unit("gf", 1), unit("pd", 1)] },
      ]);
      break;
    case "nano":
      tileUnitData[SPOT.mecatol] = system(ids[SPOT.mecatol], {}, [{ owner, units: [unit("gf", 2), unit("pd", 1)] }]);
  }
  return {
    gameName: "dev-fx",
    ringCount: 3,
    gameRound: 1,
    vpsToWin: 10,
    playerData: [player(owner, OWNER_COLOR), player(rival, RIVAL_COLOR)],
    tilePositions: Object.entries(ids).map(([position, id]) => `${position}:${id}`),
    tileUnitData,
    statTilePositions: {},
    lawsInPlay: [],
    strategyCards: [],
    gameState: { phase: "action", activeSystem: SPOT.stage },
    // Objectives, card pool and expeditions are never read by the map layers.
  } as unknown as PlayerDataResponse;
}

export function fxBoard(document: PlayerDataResponse): GameData {
  return buildGameContext(document, false);
}
