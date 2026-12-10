/**
 * /dev/units - motion of the faction units (rule U1 "Final how", pilot T-0137, rework T-0138) for
 * stills. Production components only: `MapTile` over the `/dev/fx` board excerpt, `Unit` +
 * `FlightEngines` for a ship in flight, `BattleFleet` + `VolleyLayer` inside the battle window's CSS.
 *
 *   ?view=map&zoom=1|0.4                   the map at rest, version I and II side by side (plain sprites)
 *   ?view=flight&at=<ms>                   the same map with a Sol dreadnought and the Super Dreadnought
 *                                          launching on a flight replay (history burn), frozen at <ms>
 *   ?view=battle&version=1|2&side=left|right&at=<ms>[&entry=1]
 *                                          L1Z1X vs Sol, an L1Z1X dreadnought salvo frozen at <ms>;
 *                                          `entry=1` plays the fleet arrival (the Super Dreadnought entrance)
 *   ?view=ground&unit=letani|legion|specops|all&version=1|2&at=<ms>[&entry=1]
 *                                          U1 faction infantry (T-0141) in a ground battle vs plain
 *                                          infantry; `all` stacks the three looks
 *   ?view=destroyer&unit=swa|exile|link|all&version=1|2&at=<ms>[&entry=1][&afb=1]
 *                                          U1 faction destroyers (T-0142) vs plain Letnev destroyers
 *   ?view=ddflight&at=<ms>                 map flight replay: plain destroyer + each look I and II
 *   ?view=dock&unit=ffac|tear|helios|all&version=1|2&at=<ms>
 *                                          U1 space docks (T-0143): the production moment (plain dock
 *                                          first with `all`); a cruiser and fighters appear at 600 ms
 *   ?view=dockflight&at=<ms>               Floating Factory I and II flying east and north-west
 *   ?view=cruiser&unit=se|corsair|all&version=1|2&at=<ms>[&entry=1][&side=right]
 *                                          U1 cruisers (T-0144) vs plain Letnev cruisers; the Corsair
 *                                          has one version (`version` is ignored for it); `side=right`
 *                                          puts a single unit's fleet on the right (T-0170)
 *   ?view=titan&version=1|2&at=<ms>[&entry=1]
 *                                          Hel-Titans (T-0144) defending a ground battle and firing
 *   ?view=all144&version=1|2&at=<ms>[&entry=1]
 *                                          Saturn Engine, Corsair and Hel-Titan stacked
 *   ?view=caflight&at=<ms>                 map flight: plain cruiser, Saturn Engine I/II, Corsair
 *   ?view=cannon&at=<ms>                   map Space Cannon: plain PDS, Hel-Titan I, Hel-Titan II
 *                                          (bolts from 2600 ms)
 *   ?view=heavy&unit=exo|pws|all&version=1|2&at=<ms>[&entry=1]
 *                                          U1 heavy ships (T-0145) vs plain Letnev dreadnoughts + war sun;
 *                                          the war sun entrance runs 10 s (it emerges at 3.4-8.2 s)
 *   ?view=all145&version=1|2&at=<ms>[&entry=1]
 *                                          Exotrireme vs Prototype War Sun (both fire), and below the
 *                                          Super Dreadnought vs plain ships, to compare the three
 *   ?view=heavyflight&at=<ms>              map: plain dreadnought + Exotrireme I/II flight engines, and the
 *                                          war sun gates (plain, Prototype War Sun I, II)
 *   ?view=heavyrest                        map at rest: Exotrireme I/II, Prototype War Sun I/II stacks
 *   ?view=cvhcf&unit=cv|hcf|all&version=1|2&at=<ms>[&entry=1]
 *                                          U1 carrier and fighter (T-0146): Advanced Carriers / Hybrid
 *                                          Crystal Fighters vs plain Letnev carriers + fighters
 *   ?view=all146&version=1|2&at=<ms>[&entry=1]
 *                                          Advanced Carriers vs Hybrid Crystal Fighters (both fire), and
 *                                          below plain carriers + fighters firing, to compare
 *   ?view=cfflight&at=<ms>                 map: plain carrier + Advanced Carrier I/II flight engines, and
 *                                          fighter groups flying alone (plain, crystal I, crystal II)
 *   ?view=cfrest                           map at rest: Advanced Carrier I/II, crystal fighter I/II badges
 *   ?view=death                            unit death (T-0166): a space row (fighter, cruiser, dreadnought)
 *                                          and a ground row (infantry, mech) stand alive for ~1 s, then die
 *                                          in the battle window's flash; Replay plays it again
 *   ?view=death&unit=pws                   war sun death (T-0174): Prototype War Sun I left, II right
 *   ?view=relic[&entry=1]                  PAX relic plumbing (T-0177): the Tyrant's Lament on both sides
 *                                          of a battle (salvo or entrance) and the map at rest with the
 *                                          Tyrant in space and the Plenary Orbital on a planet; the owner
 *                                          is black (`blk`), to prove the relics do not read as a player
 *
 * `data-frozen` on the page root tells a screenshot script the frame is ready. The "Replay" chip
 * remounts the preview with fresh arrival keys, so the entrance and the salvo play again.
 *
 * Every preview at once, each playing on a loop while on screen, is `/dev/units/wall` (T-0171): it
 * renders this page's `UnitPreview` per row, so a wall row is not a second copy of an animation.
 */
import {
  createContext,
  Fragment,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import { useSearchParams } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import { DEFAULT_GAME_ID } from "@/config";
import { BattleFleet } from "@/domains/battle/BattleFleet";
import { BATTLE_BACKGROUND, VolleyLayer } from "@/domains/battle/BattleVolley";
import { setBattleMuted } from "@/domains/battle/battleSound";
import {
  DIE_STAGGER_MS,
  type Bolt,
  type ShipView,
  type Volley,
} from "@/domains/battle/useBattleFx";
import battleStyles from "@/domains/battle/BattleOverlay.module.css";
import { MapTile } from "@/domains/map/components/MapTile";
import type { PlayerDataResponse } from "@/entities/data/types";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { getColorAlias, resolvePrimaryRgb } from "@/entities/lookup/colors";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import { FlightEngines } from "@/domains/map/components/UnitStack/FlightEngines";
import { Unit } from "@/shared/ui/Unit";
import { useFactionUnit } from "@/shared/ui/Unit/useFactionUnit";
import { resolveFactionUnit } from "@/shared/ui/Unit/factionUnit";
import { GameDataContext } from "@/state/GameContextProvider";
import { UnitStack } from "@/domains/map/components/UnitStack";
import { DockThrusters } from "@/domains/map/components/UnitStack/DockThrusters";
import { DockForge } from "@/domains/map/components/layers/DockForge";
import { forgeLookFor, planDockForges } from "@/entities/replay/dockForges";
import type { EntityStack } from "@/entities/positioning";
import type { MapUnitTransition } from "@/entities/replay/types";
import { SPOT, fxBoard, fxDocument } from "./DevFxPage.board";
import { MapFlightEffectMark, MapLaser } from "@/domains/map/components/layers/MapUnitTransitionLayer";
import { buildCannonVolley } from "@/entities/replay/cannonVolley";
import { WarSunGates } from "@/domains/map/components/layers/WarSunGates";
import type { GameData } from "@/entities/game/types";
import { DevBackLink, DevBarButton } from "./DevBackLink";

const L1Z1X_COLOR = "red";
const SOL_COLOR = "blue";

/*
 * T-0158: `BattleFleet` plays a fleet arrival once per `entryKey` for the whole browser tab
 * (the `ENTRY_START` map plus `sessionStorage["battle:arrived"]`). Right for a game, wrong for a
 * preview: with a fixed dev key the entrance is skipped from the second look on, also after a
 * reload. So every mount of this page - and every Replay - gets its own nonce, and a reload gets
 * a new boot id.
 */
const BOOT = Math.random().toString(36).slice(2);
let mountCount = 0;
/** A suffix no other mount of this page in this tab has used (also the wall's, T-0171). */
export const nextMountKey = () => `${BOOT}-${(mountCount += 1)}`;

/**
 * The arrival-key nonce of the current mount of the page. Exported for `/dev/units/wall`
 * (T-0171), which mounts the same preview repeatedly and needs a fresh nonce per replay.
 */
export const EntryNonceContext = createContext("");
/** The `entryKey` of a dev battle: the view's fixed key plus this mount's nonce. */
const useEntryKey = (key: string) => `${useContext(EntryNonceContext)}-${key}`;

const OWNED: Record<1 | 2, string[]> = {
  1: ["l1z1x_dreadnought", "cruiser", "destroyer", "fighter", "infantry", "carrier", "flagship"],
  2: ["l1z1x_dreadnought2", "cruiser", "destroyer", "fighter", "infantry", "carrier", "flagship"],
};

/** The `/dev/fx` excerpt with L1Z1X as the owner and a Sol dreadnought parked in the middle too. */
function hardwareDocument(version: 1 | 2): PlayerDataResponse {
  const doc = fxDocument("l1z1x");
  const players = doc.playerData.map((p) =>
    p.faction === "l1z1x"
      ? { ...p, color: L1Z1X_COLOR, unitsOwned: OWNED[version] }
      : { ...p, color: SOL_COLOR, unitsOwned: ["dreadnought", "cruiser", "carrier"] },
  );
  const stage = doc.tileUnitData[SPOT.stage];
  return {
    ...doc,
    playerData: players,
    tileUnitData: {
      ...doc.tileUnitData,
      [SPOT.stage]: {
        ...stage,
        space: {
          ...stage.space,
          sol: [{ entityId: "dn", entityType: "unit", count: 1 }],
        },
      },
    },
  } as PlayerDataResponse;
}

/** PAX relic preview (T-0177): one owner in `blk` (black), the other in orange. */
const RELIC_OWNER_COLOR = "black";
const RELIC_RIVAL_COLOR = "orange";

/**
 * The `/dev/fx` excerpt of `?view=relic` (T-0177): the Tyrant's Lament stands in the middle system's
 * space and the Plenary Orbital sits on its first planet, both of the black player. The relic sprites
 * are shared (no owner in the art), so the owner ring is the only thing that says whose they are.
 */
function relicDocument(crowd = false): PlayerDataResponse {
  const doc = hardwareDocument(1);
  const stage = doc.tileUnitData[SPOT.stage];
  const [planet] = Object.keys(stage.planets);
  const unit = (entityId: string, count = 1) => ({ entityId, entityType: "unit", count });
  // T-0178 crowd: the black owner's ordinary ships share the space with the Tyrant, and a
  // bloodred rival sits next to them - the relic must still be picked out and its owner named.
  const space = crowd
    ? {
        l1z1x: [unit("tyrantslament"), unit("dn", 2), unit("cv"), unit("ff", 3)],
        sol: [unit("dn", 2), unit("ca")],
      }
    : { l1z1x: [unit("tyrantslament")] };
  const onPlanet = crowd ? [unit("plenaryorbital"), unit("gf", 2), unit("pd")] : [unit("plenaryorbital")];
  return {
    ...doc,
    playerData: doc.playerData.map((p) =>
      p.faction === "l1z1x"
        ? {
            ...p,
            color: RELIC_OWNER_COLOR,
            unitsOwned: ["tyrantslament", "plenaryorbital", "dreadnought", "carrier", "fighter", "infantry", "pds"],
          }
        : { ...p, color: crowd ? RELIC_CROWD_RIVAL_COLOR : RELIC_RIVAL_COLOR },
    ),
    tileUnitData: {
      ...doc.tileUnitData,
      [SPOT.stage]: {
        ...stage,
        space,
        planets: planet
          ? {
              ...stage.planets,
              [planet]: {
                ...stage.planets[planet],
                controlledBy: "l1z1x",
                entities: { l1z1x: onPlanet },
              },
            }
          : stage.planets,
      },
    },
  } as PlayerDataResponse;
}

/** T-0178: the crowded map's rival is dark red, the closest player colour to the relic's ember. */
const RELIC_CROWD_RIVAL_COLOR = "bloodred";

/**
 * T-0178 line-up: ordinary dreadnoughts of the dark player colours (`entities/data/colors.ts`) next
 * to both relics - owner black, and a Tyrant of a bloodred and a white owner. The relics must not
 * read as any of them; the band of the ring names the owner.
 */
const RELIC_LINEUP: { unitType: string; color: string; label: string }[] = [
  { unitType: "dn", color: "blk", label: "black" },
  { unitType: "dn", color: "nm", label: "nightmare" },
  { unitType: "dn", color: "ero", label: "riftset" },
  { unitType: "dn", color: "bld", label: "bloodred" },
  { unitType: "dn", color: "chk", label: "chocolate" },
  { unitType: "dn", color: "nvy", label: "navy" },
  { unitType: "dn", color: "gld", label: "gold" },
  { unitType: "tyrantslament", color: "blk", label: "Tyrant, black" },
  { unitType: "plenaryorbital", color: "blk", label: "Orbital, black" },
  { unitType: "tyrantslament", color: "bld", label: "Tyrant, bloodred" },
  { unitType: "tyrantslament", color: "lgy", label: "Tyrant, white" },
];

function RelicLineup() {
  return (
    <figure style={{ margin: 0, padding: "0 16px" }} data-relic-lineup="">
      <figcaption style={caption}>
        Line-up on map space: dark player dreadnoughts, then the relics (owner in the caption)
      </figcaption>
      <div style={{ display: "flex", gap: 18, alignItems: "flex-end", padding: 16, background: "#0a1430" }}>
        {RELIC_LINEUP.map(({ unitType, color, label }) => (
          <div key={`${unitType}-${color}`} style={{ display: "grid", justifyItems: "center", gap: 8 }}>
            <Unit unitType={unitType} colorAlias={color} />
            <span style={{ ...caption, fontSize: 11 /* font-floor-exempt: dev page, not player UI */ }}>{label}</span>
          </div>
        ))}
      </div>
    </figure>
  );
}

function boardFromDocument(document: PlayerDataResponse) {
  const client = new QueryClient({
    defaultOptions: { queries: { enabled: false, staleTime: Infinity, gcTime: Infinity } },
  });
  client.setQueryData(["playerData", DEFAULT_GAME_ID], document);
  return { board: fxBoard(document), client };
}

function boardOf(version: 1 | 2) {
  return boardFromDocument(hardwareDocument(version));
}

const PANEL = { width: 780, height: 900 };

/** A dreadnought on a flight replay: the stack art and its engines, as `UnitStack` draws them. */
function FlyingDreadnought({ faction, color, x, y }: { faction: string; color: string; x: number; y: number }) {
  const factionUnit = useFactionUnit("dn", faction);
  const colorAlias = getColorAlias(color);
  return (
    <div style={{ position: "absolute", left: x, top: y, zIndex: 900, "--map-flight-duration": "1500ms" } as CSSProperties}>
      <FlightEngines unitType="dn" colorAlias={colorAlias} x={0} y={0} zIndex={1} factionUnit={factionUnit} />
      <Unit unitType="dn" colorAlias={colorAlias} faction={faction} x={0} y={0} zIndex={2} />
    </div>
  );
}

function MapPanel({
  version,
  zoom,
  flight = false,
  document,
  captionText,
}: {
  version: 1 | 2;
  zoom: number;
  flight?: boolean;
  /** Board document to draw instead of the unit preview's `hardwareDocument` (T-0177). */
  document?: PlayerDataResponse;
  /** The figure's caption; the unit preview's own text when absent. */
  captionText?: string;
}) {
  const { board, client } = useMemo(
    () => boardFromDocument(document ?? hardwareDocument(version)),
    [version, document],
  );
  const tiles = Object.values(board.tiles);
  const stage = tiles.find((t) => t.position === SPOT.stage)!;
  // Centre the middle system; zoom is the map scale (1 = 100 %).
  const cx = stage.properties.x + TILE_WIDTH / 2;
  const cy = stage.properties.y + TILE_HEIGHT / 2;
  const transform = `translate(${PANEL.width / 2 - cx * zoom}px, ${PANEL.height / 2 - cy * zoom}px) scale(${zoom})`;
  return (
    <QueryClientProvider client={client}>
      <GameDataContext.Provider value={board}>
        <figure style={{ margin: 0 }}>
          <figcaption style={caption}>
            {captionText ?? (
              <>
                Super Dreadnought {version === 1 ? "I" : "II"} (L1Z1X, red) next to a Sol dreadnought
                (blue) - map {Math.round(zoom * 100)} %{flight ? ", flight replay" : ""}
              </>
            )}
          </figcaption>
          <div style={{ ...PANEL, position: "relative", overflow: "hidden", background: "#05070c" }}>
            <div style={{ position: "absolute", left: 0, top: 0, width: 2000, height: 2000, transformOrigin: "0 0", transform }}>
              {tiles.map((tile) => (
                <MapTile key={`${tile.position}-${tile.systemId}`} mapTile={tile} />
              ))}
              {flight && (
                <>
                  <FlyingDreadnought faction="sol" color={SOL_COLOR} x={cx - 110} y={cy - 40} />
                  <FlyingDreadnought faction="l1z1x" color={L1Z1X_COLOR} x={cx + 50} y={cy - 40} />
                </>
              )}
            </div>
          </div>
        </figure>
      </GameDataContext.Provider>
    </QueryClientProvider>
  );
}

const caption: CSSProperties = { color: "#e5e7eb", font: "600 15px system-ui", padding: "6px 0" };

const unitRow = (baseType: string, asyncId: string, name: string, count: number, hitsOn: number): BattleUnit =>
  ({
    baseType,
    asyncId,
    name,
    count,
    damaged: 0,
    hitsOn,
    baseHitsOn: hitsOn,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: count,
    expectedHits: 0,
    sustain: baseType === "dreadnought",
    sustainable: baseType === "dreadnought" ? count : 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function fleet(faction: string, dnName: string, dnHits: number) {
  const units = [
    unitRow("dreadnought", "dn", dnName, 2, dnHits),
    unitRow("cruiser", "ca", "Cruiser", 1, 7),
    unitRow("destroyer", "dd", "Destroyer", 2, 9),
  ];
  const side: BattleSide = {
    faction,
    playerId: faction,
    role: "attacker",
    units,
    unitCount: 5,
    totalDice: 5,
    expectedHits: 1,
    hp: 7,
  };
  const views: ShipView[] = units.flatMap((u) =>
    Array.from({ length: u.count }, (_, i) => ({
      ship: {
        id: `${u.baseType}-${i}`,
        baseType: u.baseType,
        asyncId: u.asyncId,
        name: u.name,
        damaged: false,
        canSustain: u.sustain,
        unit: u,
      },
      dying: false,
      dieDelay: 0,
      leaving: false,
      justSustained: false,
    })),
  );
  return { side, views, rows: units };
}

/**
 * The salvo of one side: every ship on the field fires once (T-0158). `VolleyLayer` picks the
 * shooter as `shipsOfType[shot % ships]`, so one bolt per ship of each row - with `shot` running
 * over that row - is what makes every showcased ship fire. One bolt in four misses, 160 ms apart.
 */
function salvoBolts(key: string, from: "left" | "right", rows: BattleUnit[], offsetMs = 0): Bolt[] {
  const bolts: Bolt[] = [];
  for (const row of rows) {
    for (let shot = 0; shot < row.count; shot += 1) {
      const n = bolts.length;
      bolts.push({
        id: `${key}-${row.baseType}-${shot}`,
        from,
        hit: n % 4 !== 2,
        baseType: row.baseType,
        shot,
        delayMs: offsetMs + n * 160,
      });
    }
  }
  return bolts;
}

const rgbOf = (color: string) => {
  const c = resolvePrimaryRgb(color);
  return c ? `${c.red} ${c.green} ${c.blue}` : "200 200 200";
};

function BattleView({
  version,
  l1z1xSide,
  entry,
  height = "100vh",
}: {
  version: 1 | 2;
  l1z1xSide: "left" | "right";
  /** Play the fleet arrival (and the Super Dreadnought entrance) instead of a salvo. */
  entry: boolean;
  /** Frame of the battle. The overlay is `position: fixed`, so a transformed box must contain it. */
  height?: string;
}) {
  const { board } = useMemo(() => boardOf(version), [version]);
  const leftKey = useEntryKey("dev-units-left");
  const rightKey = useEntryKey("dev-units-right");
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const l1z1x = fleet("l1z1x", version === 1 ? "Super Dreadnought I" : "Super Dreadnought II", version === 1 ? 5 : 4);
  const sol = fleet("sol", "Dreadnought", 5);
  const left = l1z1xSide === "left" ? { ...l1z1x, color: L1Z1X_COLOR } : { ...sol, color: SOL_COLOR };
  const right = l1z1xSide === "left" ? { ...sol, color: SOL_COLOR } : { ...l1z1x, color: L1Z1X_COLOR };
  const bolts = salvoBolts(`dev-units-${l1z1xSide}`, l1z1xSide, l1z1x.rows);
  const volley: Volley = { id: 1, phase: "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const fleetProps = {
    maxHp: 7,
    isWinner: false,
    skipEntry: !entry,
    retreat: null,
    assigning: false,
    marks: {},
    onToggle: () => {},
    kind: "space" as const,
    flight: null,
    hold: false,
  };
  return (
    <GameDataContext.Provider value={board}>
      {/* Every other battle preview already wraps its fixed overlay this way; this one relied on
          the viewport, which put a second full-screen battle over `/dev/units/wall` (T-0171). */}
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div
          className={battleStyles.overlay}
          data-kind="space"
          style={{ "--left-rgb": rgbOf(left.color), "--right-rgb": rgbOf(right.color), animation: "none" } as CSSProperties}
        >
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...fleetProps} side={left.side} views={left.views} align="left" name={left.side.faction} colorAlias={getColorAlias(left.color)} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              Super Dreadnought {version === 1 ? "I" : "II"} {entry ? "entrance" : "salvo"}
              <br />
              L1Z1X on the {l1z1xSide}
            </div>
            <BattleFleet {...fleetProps} side={right.side} views={right.views} align="right" name={right.side.faction} colorAlias={getColorAlias(right.color)} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground={false} flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/** U1 faction infantry (T-0141): faction, unit ids, colour and the card name. */
const INFANTRY = {
  letani: { faction: "arborec", ids: ["arborec_infantry", "arborec_infantry2"], color: "green", name: "Letani Warrior" },
  legion: { faction: "mahact", ids: ["mahact_infantry", "mahact_infantry2"], color: "orange", name: "Crimson Legionnaire" },
  specops: { faction: "sol", ids: ["sol_infantry", "sol_infantry2"], color: "blue", name: "Spec Ops" },
} as const;

type InfantryKey = keyof typeof INFANTRY;

function infantryFleet(faction: string, name: string, count: number) {
  const unit = unitRow("infantry", "gf", name, count, 7);
  const side: BattleSide = { faction, playerId: faction, role: "attacker", units: [unit], unitCount: count, totalDice: count, expectedHits: 1, hp: count };
  const views: ShipView[] = Array.from({ length: count }, (_, i) => ({
    ship: { id: `infantry-${i}`, baseType: "infantry", asyncId: "gf", name, damaged: false, canSustain: false, unit },
    dying: false,
    dieDelay: 0,
    leaving: false,
    justSustained: false,
  }));
  return { side, views, rows: [unit] };
}

/** One ground battle: the faction infantry (attacker, left, drops in) vs plain Letnev infantry. */
function GroundBattle({ look, version, entry, height }: { look: InfantryKey; version: 1 | 2; entry: boolean; height: string }) {
  const u = INFANTRY[look];
  const data = useMemo(
    () =>
      ({
        playerData: [
          { faction: u.faction, color: u.color, unitsOwned: [u.ids[version - 1]] },
          { faction: "letnev", color: "purple", unitsOwned: ["infantry"] },
        ],
      }) as unknown as GameDataValue,
    [u, version],
  );
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const left = infantryFleet(u.faction, `${u.name} ${version === 1 ? "I" : "II"}`, 3);
  const right = infantryFleet("letnev", "Infantry", 3);
  const leftKey = useEntryKey(`dev-${look}-left`);
  const rightKey = useEntryKey(`dev-${look}-right`);
  const bolts = salvoBolts(`dev-${look}`, "left", left.rows);
  const volley: Volley = { id: 1, phase: "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const fleetProps = {
    maxHp: 3,
    isWinner: false,
    skipEntry: !entry,
    retreat: null,
    assigning: false,
    marks: {},
    onToggle: () => {},
    kind: "ground" as const,
    flight: null,
    hold: false,
  };
  return (
    <GameDataContext.Provider value={data}>
      {/* `transform` makes this box the containing block of the fixed battle overlay. */}
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div
          className={battleStyles.overlay}
          data-kind="ground"
          style={{ "--left-rgb": rgbOf(u.color), "--right-rgb": rgbOf("purple"), animation: "none" } as CSSProperties}
        >
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.ground}")` }} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...fleetProps} side={left.side} views={left.views} align="left" name={u.faction} colorAlias={getColorAlias(u.color)} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              {u.name} {version === 1 ? "I" : "II"} {entry ? "entrance" : "salvo"}
            </div>
            <BattleFleet {...fleetProps} side={right.side} views={right.views} align="right" name="letnev" colorAlias={getColorAlias("purple")} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

type GameDataValue = Parameters<typeof GameDataContext.Provider>[0]["value"];

/** U1 faction destroyers (T-0142): faction, unit ids, a clear player colour and the card name. */
const DESTROYERS = {
  swa: { faction: "argent", ids: ["argent_destroyer", "argent_destroyer2"], color: "orange", name: "Strike Wing Alpha" },
  exile: { faction: "crimson", ids: ["crimson_destroyer", "crimson_destroyer2"], color: "red", name: "Exile" },
  link: { faction: "ralnel", ids: ["ralnel_destroyer", "ralnel_destroyer2"], color: "blue", name: "Linkship" },
} as const;

type DestroyerKey = keyof typeof DESTROYERS;

/** One space battle: three faction destroyers (left) vs three plain Letnev destroyers (purple). */
function DestroyerBattle({ look, version, entry, afb, height }: { look: DestroyerKey; version: 1 | 2; entry: boolean; afb: boolean; height: string }) {
  const u = DESTROYERS[look];
  const data = useMemo(
    () =>
      ({
        playerData: [
          { faction: u.faction, color: u.color, unitsOwned: [u.ids[version - 1], "fighter"] },
          { faction: "letnev", color: "purple", unitsOwned: ["destroyer", "fighter"] },
        ],
      }) as unknown as GameDataValue,
    [u, version],
  );
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const side = (faction: string, name: string, fighters: boolean) => {
    const units = [unitRow("destroyer", "dd", name, 3, 8), ...(fighters ? [unitRow("fighter", "ff", "Fighter", 3, 9)] : [])];
    const views: ShipView[] = units.flatMap((row) =>
      Array.from({ length: row.count }, (_, i) => ({
        ship: { id: `${row.baseType}-${i}`, baseType: row.baseType, asyncId: row.asyncId, name: row.name, damaged: false, canSustain: false, unit: row },
        dying: false,
        dieDelay: 0,
        leaving: false,
        justSustained: false,
      })),
    );
    const s: BattleSide = { faction, playerId: faction, role: "attacker", units, unitCount: views.length, totalDice: 3, expectedHits: 1, hp: views.length };
    return { side: s, views, rows: units };
  };
  const left = side(u.faction, `${u.name} ${version === 1 ? "I" : "II"}`, false);
  const right = side("letnev", "Destroyer", afb);
  const leftKey = useEntryKey(`dev-dd-${look}-left`);
  const rightKey = useEntryKey(`dev-dd-${look}-right`);
  // The faction destroyers barrage the fighters; every destroyer fires (T-0158).
  const bolts = salvoBolts(`dev-dd-${look}`, "left", left.rows);
  const volley: Volley = { id: 1, phase: afb ? "AFB" : "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const fleetProps = {
    maxHp: 3,
    isWinner: false,
    skipEntry: !entry,
    retreat: null,
    assigning: false,
    marks: {},
    onToggle: () => {},
    kind: "space" as const,
    flight: null,
    hold: false,
  };
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div
          className={battleStyles.overlay}
          data-kind="space"
          style={{ "--left-rgb": rgbOf(u.color), "--right-rgb": rgbOf("purple"), animation: "none" } as CSSProperties}
        >
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...fleetProps} side={left.side} views={left.views} align="left" name={u.faction} colorAlias={getColorAlias(u.color)} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              {u.name} {version === 1 ? "I" : "II"} {entry ? "entrance" : afb ? "anti-fighter barrage" : "salvo"}
            </div>
            <BattleFleet {...fleetProps} side={right.side} views={right.views} align="right" name="letnev" colorAlias={getColorAlias("purple")} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground={false} flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/** Map flight replay: a plain destroyer, then each faction destroyer I and II, with production engines. */
function DestroyerFlight() {
  const rows: { label: string; faction: string; color: string; owned: string[] }[] = [
    { label: "Destroyer (plain, Letnev)", faction: "letnev", color: "purple", owned: ["destroyer"] },
    ...(Object.keys(DESTROYERS) as DestroyerKey[]).flatMap((k) =>
      [0, 1].map((v) => ({
        label: `${DESTROYERS[k].name} ${v === 0 ? "I" : "II"}`,
        faction: DESTROYERS[k].faction,
        color: DESTROYERS[k].color,
        owned: [DESTROYERS[k].ids[v]],
      })),
    ),
  ];
  return (
    <div style={{ position: "relative", width: 1100, height: 760, background: "#05070c", "--map-flight-duration": "1500ms" } as CSSProperties}>
      {rows.map((r, i) => {
        const colorAlias = getColorAlias(r.color);
        const x = 160 + (i % 4) * 250;
        const y = 150 + Math.floor(i / 4) * 330;
        return (
          <div key={r.label} style={{ position: "absolute", left: x, top: y }}>
            <span style={{ ...caption, position: "absolute", left: -80, top: -110, width: 220 }}>{r.label}</span>
            <FlightEngines unitType="dd" colorAlias={colorAlias} x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("dd", r.faction, { unitsOwned: r.owned })} />
            <Unit unitType="dd" colorAlias={colorAlias} faction={r.faction} x={0} y={0} zIndex={2} />
          </div>
        );
      })}
    </div>
  );
}

/** U1 faction space docks (T-0143): faction, unit ids, a clear player colour and the card name. */
const DOCKS = {
  ffac: { faction: "saar", ids: ["saar_spacedock", "saar_spacedock2"], color: "orange", name: "Floating Factory" },
  tear: { faction: "cabal", ids: ["cabal_spacedock", "cabal_spacedock2"], color: "red", name: "Dimensional Tear" },
  helios: { faction: "bastion", ids: ["bastion_spacedock", "bastion_spacedock2"], color: "blue", name: '4X41C "Helios"' },
} as const;

type DockKey = keyof typeof DOCKS;

/** Where the produced units appear, relative to the dock (map px). */
const PRODUCED = [
  { entityId: "ca", dx: 64, dy: 6 },
  { entityId: "ff", dx: -58, dy: 30 },
];

/**
 * One production moment through the production path: `planDockForges` over a one-tile board with
 * the dock, then `DockForge` and the produced stacks as `added` map transitions (`UnitStack`).
 * `look=null` = a plain dock (the generic gold pop, no forge).
 */
function DockProduction({ look, version, x, y }: { look: DockKey | null; version: 1 | 2; x: number; y: number }) {
  const d = look ? DOCKS[look] : { faction: "letnev", ids: ["spacedock", "spacedock2"], color: "purple", name: "Space Dock" };
  const dock = { entityId: "sd", entityType: "unit", count: 1, faction: d.faction, x: 0, y: 0 } as EntityStack;
  const data = {
    playerData: [{ faction: d.faction, color: d.color, unitsOwned: [d.ids[version - 1], "cruiser", "fighter"] }],
    tiles: { "000": { properties: { x, y }, entityPlacements: [dock] } },
  } as unknown as GameDataValue;
  const transitions: MapUnitTransition[] = PRODUCED.map((p, i) => ({
    kind: "added",
    stack: { entityId: p.entityId, entityType: "unit", count: p.entityId === "ff" ? 2 : 1, faction: d.faction, x: x + p.dx, y: y + p.dy } as EntityStack,
    toX: x + p.dx,
    toY: y + p.dy,
    locationKey: ["000", "space", d.faction, "unit", p.entityId].join("\u0000"),
    delayMs: 600 + i * 120,
  }));
  const forges = planDockForges(transitions, data as unknown as Parameters<typeof planDockForges>[1]);
  const colorAlias = getColorAlias(d.color);
  return (
    <GameDataContext.Provider value={data}>
      <span style={{ ...caption, position: "absolute", left: x - 120, top: y - 130, width: 240, textAlign: "center" }}>
        {d.name} {version === 1 ? "I" : "II"}
      </span>
      <UnitStack stack={{ ...dock, x, y }} stackKey={`dock-${d.faction}`} colorAlias={colorAlias} />
      {forges.map((forge) => (
        <DockForge key={forge.key} forge={forge} />
      ))}
      {transitions.map((t, i) => (
        <UnitStack key={i} stack={t.stack} stackKey={`made-${i}`} colorAlias={colorAlias} mapTransition={t} dockForge={forgeLookFor(t, forges)} />
      ))}
    </GameDataContext.Provider>
  );
}

/** Production moment: a plain dock, then each faction dock (`unit`) or all three, at one version. */
function DockView({ unit, version }: { unit: DockKey | "all"; version: 1 | 2 }) {
  const looks: (DockKey | null)[] = unit === "all" ? [null, "ffac", "tear", "helios"] : [unit];
  return (
    <div style={{ position: "relative", width: 1200, height: 360, background: "#05070c" }}>
      {looks.map((look, i) => (
        <DockProduction key={look ?? "plain"} look={look} version={version} x={150 + i * 300} y={200} />
      ))}
    </div>
  );
}

/** Floating Factory I and II on a flight replay, flying east and north-west (thrusters trail). */
function DockFlight() {
  const rows = [
    { version: 1 as const, course: 0 },
    { version: 2 as const, course: 0 },
    { version: 1 as const, course: -135 },
    { version: 2 as const, course: -135 },
  ];
  const d = DOCKS.ffac;
  const colorAlias = getColorAlias(d.color);
  return (
    <div style={{ position: "relative", width: 1100, height: 420, background: "#05070c", "--map-flight-duration": "1500ms" } as CSSProperties}>
      {rows.map((r, i) => (
        <div key={i} style={{ position: "absolute", left: 160 + i * 250, top: 220 }}>
          <span style={{ ...caption, position: "absolute", left: -100, top: -150, width: 200, textAlign: "center" }}>
            {d.name} {r.version === 1 ? "I" : "II"} - {r.course === 0 ? "east" : "north-west"}
          </span>
          <DockThrusters colorAlias={colorAlias} x={0} y={0} zIndex={1} courseDeg={r.course} factionUnit={resolveFactionUnit("sd", d.faction, { unitsOwned: [d.ids[r.version - 1]] })} />
          <Unit unitType="sd" colorAlias={colorAlias} faction={d.faction} x={0} y={0} zIndex={2} />
        </div>
      ))}
    </div>
  );
}

/**
 * U1 faction cruisers (T-0144): faction, unit ids, a clear player colour and the card name. The
 * Corsair (Mentak, flipped The Table's Grace) has one version: both entries are `mentak_cruiser3`.
 */
const CRUISERS = {
  se: { faction: "titans", ids: ["titans_cruiser", "titans_cruiser2"], color: "blue", name: "Saturn Engine" },
  corsair: { faction: "mentak", ids: ["mentak_cruiser3", "mentak_cruiser3"], color: "red", name: "Corsair" },
} as const;

type CruiserKey = keyof typeof CRUISERS;

const cruiserName = (look: CruiserKey, version: 1 | 2) =>
  `${CRUISERS[look].name}${look === "corsair" ? "" : version === 1 ? " I" : " II"}`;

/** A row of `count` identical units for a dev battle side. */
function devSide(faction: string, rows: BattleUnit[]) {
  const views: ShipView[] = rows.flatMap((row) =>
    Array.from({ length: row.count }, (_, i) => ({
      ship: { id: `${row.baseType}-${i}`, baseType: row.baseType, asyncId: row.asyncId, name: row.name, damaged: false, canSustain: false, unit: row },
      dying: false,
      dieDelay: 0,
      leaving: false,
      justSustained: false,
    })),
  );
  const side: BattleSide = { faction, playerId: faction, role: "attacker", units: rows, unitCount: views.length, totalDice: views.length, expectedHits: 1, hp: views.length };
  return { side, views, rows };
}

const devFleetProps = (entry: boolean, kind: "space" | "ground") => ({
  maxHp: 3,
  isWinner: false,
  skipEntry: !entry,
  retreat: null,
  assigning: false,
  marks: {},
  onToggle: () => {},
  kind,
  flight: null,
  hold: false,
});

/**
 * One space battle: three faction cruisers vs three plain Letnev cruisers (purple). The faction
 * fleet is on the left unless `side` is "right" (T-0170: both mirrors of the entrance).
 */
function CruiserBattle({
  look,
  version,
  entry,
  height,
  side = "left",
}: {
  look: CruiserKey;
  version: 1 | 2;
  entry: boolean;
  height: string;
  side?: "left" | "right";
}) {
  const u = CRUISERS[look];
  const data = useMemo(
    () =>
      ({
        playerData: [
          { faction: u.faction, color: u.color, unitsOwned: [u.ids[version - 1]] },
          { faction: "letnev", color: "purple", unitsOwned: ["cruiser"] },
        ],
      }) as unknown as GameDataValue,
    [u, version],
  );
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const own = devSide(u.faction, [unitRow("cruiser", "ca", cruiserName(look, version), 3, 7)]);
  const plain = devSide("letnev", [unitRow("cruiser", "ca", "Cruiser", 3, 7)]);
  const ownFleet = { ...own, name: u.faction, color: u.color };
  const plainFleet = { ...plain, name: "letnev", color: "purple" };
  const [left, right] = side === "right" ? [plainFleet, ownFleet] : [ownFleet, plainFleet];
  const leftKey = useEntryKey(`dev-ca-${look}-${side}-left`);
  const rightKey = useEntryKey(`dev-ca-${look}-${side}-right`);
  const bolts = salvoBolts(`dev-ca-${look}`, side, own.rows);
  const volley: Volley = { id: 1, phase: "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const props = devFleetProps(entry, "space");
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div className={battleStyles.overlay} data-kind="space" style={{ "--left-rgb": rgbOf(left.color), "--right-rgb": rgbOf(right.color), animation: "none" } as CSSProperties}>
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...props} side={left.side} views={left.views} align="left" name={left.name} colorAlias={getColorAlias(left.color)} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              {cruiserName(look, version)} {entry ? "entrance" : "salvo"}
            </div>
            <BattleFleet {...props} side={right.side} views={right.views} align="right" name={right.name} colorAlias={getColorAlias(right.color)} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground={false} flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/**
 * One ground battle: Letnev infantry (purple, attacker, drops in on the left) vs two Hel-Titans
 * (Titans PDS fighting as ground forces: defenders, right). The Hel-Titans fire the salvo.
 */
function TitanBattle({ version, entry, height }: { version: 1 | 2; entry: boolean; height: string }) {
  const data = useMemo(
    () =>
      ({
        playerData: [
          { faction: "titans", color: "blue", unitsOwned: [version === 1 ? "titans_pds" : "titans_pds2", "infantry"] },
          { faction: "letnev", color: "purple", unitsOwned: ["infantry"] },
        ],
      }) as unknown as GameDataValue,
    [version],
  );
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const left = devSide("letnev", [unitRow("infantry", "gf", "Infantry", 3, 8)]);
  const right = devSide("titans", [unitRow("pds", "pd", `Hel-Titan ${version === 1 ? "I" : "II"}`, 2, version === 1 ? 7 : 6)]);
  const leftKey = useEntryKey("dev-ht-left");
  const rightKey = useEntryKey("dev-ht-right");
  const bolts = salvoBolts("dev-ht", "right", right.rows);
  const volley: Volley = { id: 1, phase: "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const props = devFleetProps(entry, "ground");
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div className={battleStyles.overlay} data-kind="ground" style={{ "--left-rgb": rgbOf("purple"), "--right-rgb": rgbOf("blue"), animation: "none" } as CSSProperties}>
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.ground}")` }} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...props} side={left.side} views={left.views} align="left" name="letnev" colorAlias={getColorAlias("purple")} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              Hel-Titan {version === 1 ? "I" : "II"} {entry ? "entrance" : "salvo"}
            </div>
            <BattleFleet {...props} side={right.side} views={right.views} align="right" name="titans" colorAlias={getColorAlias("blue")} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/** Map flight replay: a plain cruiser, Saturn Engine I and II and the Corsair, production engines. */
function CruiserFlight() {
  const rows = [
    { label: "Cruiser (plain, Letnev)", faction: "letnev", color: "purple", owned: "cruiser" },
    { label: "Saturn Engine I", faction: "titans", color: "blue", owned: "titans_cruiser" },
    { label: "Saturn Engine II", faction: "titans", color: "blue", owned: "titans_cruiser2" },
    { label: "Corsair", faction: "mentak", color: "red", owned: "mentak_cruiser3" },
  ];
  return (
    <div style={{ position: "relative", width: 1100, height: 400, background: "#05070c", "--map-flight-duration": "1500ms" } as CSSProperties}>
      {rows.map((r, i) => {
        const colorAlias = getColorAlias(r.color);
        return (
          <div key={r.label} style={{ position: "absolute", left: 160 + i * 250, top: 200 }}>
            <span style={{ ...caption, position: "absolute", left: -80, top: -110, width: 220 }}>{r.label}</span>
            <FlightEngines unitType="ca" colorAlias={colorAlias} x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("ca", r.faction, { unitsOwned: [r.owned] })} />
            <Unit unitType="ca" colorAlias={colorAlias} faction={r.faction} x={0} y={0} zIndex={2} />
          </div>
        );
      })}
    </div>
  );
}

/**
 * Space Cannon Offense on the map through the production path (`buildCannonVolley`, `MapLaser`,
 * `MapFlightEffectMark`): a plain PDS (Letnev), Hel-Titan I and Hel-Titan II fire 3 dice (2 hits)
 * from a planet at two Sol cruisers. Bolts leave after the dice lead (`CANNON_DICE_LEAD_MS`).
 */
function CannonView() {
  const panels = [
    { label: "PDS (plain, Letnev)", faction: "letnev", color: "purple", owned: "pds" },
    { label: "Hel-Titan I", faction: "titans", color: "blue", owned: "titans_pds" },
    { label: "Hel-Titan II", faction: "titans", color: "blue", owned: "titans_pds2" },
  ];
  return (
    <div style={{ position: "relative", width: 1200, height: 560, background: "#05070c" }}>
      {panels.map((p, i) => {
        const px = 200 + i * 400;
        const shooter = { x: px, y: 420 };
        const ships = [
          { entityId: "ca", entityType: "unit", count: 1, faction: "sol", x: -60, y: 0 },
          { entityId: "ca", entityType: "unit", count: 1, faction: "sol", x: 60, y: 20 },
        ];
        const data = {
          playerData: [
            { faction: p.faction, color: p.color, unitsOwned: [p.owned] },
            { faction: "sol", color: "green", unitsOwned: ["cruiser"] },
          ],
          tiles: {
            s: { systemId: "dev", properties: { x: shooter.x - TILE_WIDTH / 2, y: shooter.y - TILE_HEIGHT / 2 }, entityPlacements: [] },
            t: { systemId: "dev", properties: { x: px, y: 130 }, entityPlacements: ships },
          },
        } as unknown as GameData;
        const plan = buildCannonVolley(data, {
          kind: "cannon",
          faction: p.faction,
          targetFaction: "sol",
          active: "t",
          shots: [{ position: "s", zone: "dev_planet", dice: 3, hits: 2 }],
        });
        return (
          <div key={p.label}>
            <span style={{ ...caption, position: "absolute", left: px - 120, top: 500, width: 240, textAlign: "center" }}>{p.label}</span>
            <Unit unitType="pd" colorAlias={getColorAlias(p.color)} faction={p.faction} x={shooter.x} y={shooter.y} zIndex={2} />
            {ships.map((s, k) => (
              <Unit key={k} unitType="ca" colorAlias={getColorAlias("green")} faction="sol" x={px + s.x} y={130 + s.y} zIndex={2} />
            ))}
            <div style={{ position: "absolute", inset: 0, zIndex: 5 }}>
              {plan.effects.map((e, k) => (
                <MapFlightEffectMark key={`e${k}`} effect={e} />
              ))}
              {plan.lasers.map((l, k) => (
                <MapLaser key={`l${k}`} laser={l} />
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/**
 * U1 heavy ships (T-0145): faction, unit ids, player colour, card name, base type and dice per unit
 * (`assets/data/units/pok.json`: Exotrireme 1 die @5, Prototype War Sun 3 dice @3).
 */
const HEAVY_SHIPS = {
  exo: { faction: "sardakk", ids: ["sardakk_dreadnought", "sardakk_dreadnought2"], color: "red", name: "Exotrireme", base: "dreadnought", asyncId: "dn", count: 2, hitsOn: 5 },
  pws: { faction: "muaat", ids: ["muaat_warsun", "muaat_warsun2"], color: "orange", name: "Prototype War Sun", base: "warsun", asyncId: "ws", count: 1, hitsOn: 3 },
} as const;

type HeavyKey = keyof typeof HEAVY_SHIPS;

const heavyName = (look: HeavyKey, version: 1 | 2) => `${HEAVY_SHIPS[look].name} ${version === 1 ? "I" : "II"}`;

/**
 * One space battle of U1 heavy ships (T-0145). `left`/`right` = a heavy look or a plain fleet
 * (Letnev dreadnoughts + war sun, purple). A side that fires shoots one bolt per ship (T-0158).
 */
function HeavyBattle({
  left,
  right,
  version,
  entry,
  height,
  title,
}: {
  left: HeavyKey | "plain" | "sdn";
  right: HeavyKey | "plain";
  version: 1 | 2;
  entry: boolean;
  height: string;
  title: string;
}) {
  const sideOf = (look: HeavyKey | "plain" | "sdn") => {
    if (look === "plain") {
      return {
        faction: "letnev",
        color: "purple",
        owned: ["dreadnought", "warsun"],
        rows: [unitRow("dreadnought", "dn", "Dreadnought", 2, 5), unitRow("warsun", "ws", "War Sun", 1, 3)],
      };
    }
    if (look === "sdn") {
      return {
        faction: "l1z1x",
        color: "blue",
        owned: [version === 1 ? "l1z1x_dreadnought" : "l1z1x_dreadnought2"],
        rows: [unitRow("dreadnought", "dn", `Super Dreadnought ${version === 1 ? "I" : "II"}`, 2, 5)],
      };
    }
    const u = HEAVY_SHIPS[look];
    return {
      faction: u.faction,
      color: u.color,
      owned: [u.ids[version - 1]],
      rows: [unitRow(u.base, u.asyncId, heavyName(look, version), u.count, u.hitsOn)],
    };
  };
  const l = sideOf(left);
  const r = sideOf(right);
  const data = {
    playerData: [
      { faction: l.faction, color: l.color, unitsOwned: l.owned },
      { faction: r.faction, color: r.color, unitsOwned: r.owned },
    ],
  } as unknown as GameDataValue;
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const ls = devSide(l.faction, l.rows);
  const rs = devSide(r.faction, r.rows);
  const leftKey = useEntryKey(`dev-heavy-${left}-${right}-left`);
  const rightKey = useEntryKey(`dev-heavy-${left}-${right}-right`);
  // The heavy ships fire; a plain side only fires back when both sides are heavy (all145).
  const bolts = [
    ...(left !== "plain" ? salvoBolts(`l-${left}`, "left", ls.rows) : []),
    ...(right !== "plain" ? salvoBolts(`r-${right}`, "right", rs.rows, 80) : []),
  ];
  const volley: Volley = { id: 1, phase: "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const props = devFleetProps(entry, "space");
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div className={battleStyles.overlay} data-kind="space" style={{ "--left-rgb": rgbOf(l.color), "--right-rgb": rgbOf(r.color), animation: "none" } as CSSProperties}>
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...props} side={ls.side} views={ls.views} align="left" name={l.faction} colorAlias={getColorAlias(l.color)} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              {title} {entry ? "entrance" : "salvo"}
            </div>
            <BattleFleet {...props} side={rs.side} views={rs.views} align="right" name={r.faction} colorAlias={getColorAlias(r.color)} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground={false} flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/**
 * Map flight of the heavy ships (T-0145): a plain dreadnought and Exotrireme I / II with their
 * production engines (history burn), and the war sun gates - plain war sun, Prototype War Sun I and
 * II - through the production `WarSunGates` (each with its own player data).
 */
function HeavyFlight() {
  const ships = [
    { label: "Dreadnought (plain, Letnev)", faction: "letnev", color: "purple", owned: "dreadnought" },
    { label: "Exotrireme I", faction: "sardakk", color: "red", owned: "sardakk_dreadnought" },
    { label: "Exotrireme II", faction: "sardakk", color: "red", owned: "sardakk_dreadnought2" },
  ];
  const gates = [
    { label: "War sun gate (plain, Letnev)", faction: "letnev", color: "purple", owned: "warsun" },
    { label: "Prototype War Sun I gate", faction: "muaat", color: "orange", owned: "muaat_warsun" },
    { label: "Prototype War Sun II gate", faction: "muaat", color: "orange", owned: "muaat_warsun2" },
  ];
  return (
    <div style={{ position: "relative", width: 1100, height: 760, background: "#05070c", "--map-flight-duration": "1500ms" } as CSSProperties}>
      {ships.map((r, i) => {
        const colorAlias = getColorAlias(r.color);
        return (
          <div key={r.label} style={{ position: "absolute", left: 200 + i * 340, top: 200 }}>
            <span style={{ ...caption, position: "absolute", left: -110, top: -130, width: 260 }}>{r.label}</span>
            <FlightEngines unitType="dn" colorAlias={colorAlias} x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("dn", r.faction, { unitsOwned: [r.owned] })} />
            <Unit unitType="dn" colorAlias={colorAlias} faction={r.faction} x={0} y={0} zIndex={2} />
          </div>
        );
      })}
      {gates.map((g, i) => {
        const x = 200 + i * 340;
        const value = { playerData: [{ faction: g.faction, color: g.color, unitsOwned: [g.owned] }] } as unknown as GameDataValue;
        return (
          <GameDataContext.Provider key={g.label} value={value}>
            <span style={{ ...caption, position: "absolute", left: x - 130, top: 690, width: 260, textAlign: "center" }}>{g.label}</span>
            <WarSunGates effects={[{ kind: "gateOut", x, y: 540, delayMs: 0, durationMs: 1600, faction: g.faction }]} replayKey={1} />
            <Unit unitType="ws" colorAlias={getColorAlias(g.color)} faction={g.faction} x={x} y={540} zIndex={150} />
          </GameDataContext.Provider>
        );
      })}
    </div>
  );
}

/** Map at rest (T-0145): plain sprites through `UnitStack`; only the II stacks get a faint halo. */
function HeavyRest() {
  const stacks = [
    { label: "Exotrireme I", faction: "sardakk", color: "red", owned: "sardakk_dreadnought", unit: "dn" },
    { label: "Exotrireme II", faction: "sardakk", color: "red", owned: "sardakk_dreadnought2", unit: "dn" },
    { label: "Prototype War Sun I", faction: "muaat", color: "orange", owned: "muaat_warsun", unit: "ws" },
    { label: "Prototype War Sun II", faction: "muaat", color: "orange", owned: "muaat_warsun2", unit: "ws" },
  ];
  return (
    <div style={{ position: "relative", width: 1100, height: 320, background: "#05070c" }}>
      {stacks.map((s, i) => {
        const x = 150 + i * 260;
        const value = { playerData: [{ faction: s.faction, color: s.color, unitsOwned: [s.owned] }] } as unknown as GameDataValue;
        return (
          <GameDataContext.Provider key={s.label} value={value}>
            <span style={{ ...caption, position: "absolute", left: x - 120, top: 60, width: 240, textAlign: "center" }}>{s.label}</span>
            <UnitStack stack={{ entityId: s.unit, entityType: "unit", count: 1, faction: s.faction, x, y: 190 } as EntityStack} stackKey={`rest-${i}`} colorAlias={getColorAlias(s.color)} />
          </GameDataContext.Provider>
        );
      })}
    </div>
  );
}

/**
 * U1 carrier and fighter (T-0146): faction, unit ids, player colour, card name, base type, the
 * number on the field and the hit value (`assets/data/units/pok.json`: Advanced Carrier @9, Hybrid
 * Crystal Fighter I @8 / II @7).
 */
const CARRIER_FIGHTER = {
  cv: { faction: "sol", ids: ["sol_carrier", "sol_carrier2"], color: "blue", name: "Advanced Carrier", base: "carrier", asyncId: "cv", count: 2, hitsOn: [9, 9] },
  hcf: { faction: "naalu", ids: ["naalu_fighter", "naalu_fighter2"], color: "lightgray", name: "Hybrid Crystal Fighter", base: "fighter", asyncId: "ff", count: 8, hitsOn: [8, 7] },
} as const;

type CarrierFighterKey = keyof typeof CARRIER_FIGHTER;

const cfName = (look: CarrierFighterKey, version: 1 | 2) => `${CARRIER_FIGHTER[look].name} ${version === 1 ? "I" : "II"}`;

/**
 * One space battle of the T-0146 units. `left`/`right` = a look or a plain Letnev fleet (purple,
 * 2 carriers + 6 fighters). A look side always fires; a plain side fires only on the plain-vs-plain
 * comparison row (`plainFires`), with its carriers and its fighters.
 */
function CarrierFighterBattle({
  left,
  right,
  version,
  entry,
  height,
  title,
  plainFires = false,
}: {
  left: CarrierFighterKey | "plain";
  right: CarrierFighterKey | "plain";
  version: 1 | 2;
  entry: boolean;
  height: string;
  title: string;
  plainFires?: boolean;
}) {
  const sideOf = (look: CarrierFighterKey | "plain") => {
    if (look === "plain") {
      const rows = [unitRow("carrier", "cv", "Carrier", 2, 9), unitRow("fighter", "ff", "Fighter", 6, 9)];
      return {
        faction: "letnev",
        color: "purple",
        owned: ["carrier", "fighter"],
        rows,
        fires: plainFires ? rows : [],
      };
    }
    const u = CARRIER_FIGHTER[look];
    const rows = [unitRow(u.base, u.asyncId, cfName(look, version), u.count, u.hitsOn[version - 1])];
    return {
      faction: u.faction,
      color: u.color,
      owned: [u.ids[version - 1]],
      rows,
      fires: rows,
    };
  };
  const l = sideOf(left);
  const r = sideOf(right);
  const data = {
    playerData: [
      { faction: l.faction, color: l.color, unitsOwned: l.owned },
      { faction: r.faction, color: r.color, unitsOwned: r.owned },
    ],
  } as unknown as GameDataValue;
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const ls = devSide(l.faction, l.rows);
  const rs = devSide(r.faction, r.rows);
  const leftKey = useEntryKey(`dev-cf-${left}-${right}-left`);
  const rightKey = useEntryKey(`dev-cf-${left}-${right}-right`);
  const bolts = [...salvoBolts(`l-${left}`, "left", l.fires), ...salvoBolts(`r-${right}`, "right", r.fires, 80)];
  const volley: Volley = { id: 1, phase: "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const props = devFleetProps(entry, "space");
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div className={battleStyles.overlay} data-kind="space" style={{ "--left-rgb": rgbOf(l.color), "--right-rgb": rgbOf(r.color), animation: "none" } as CSSProperties}>
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...props} side={ls.side} views={ls.views} align="left" name={l.faction} colorAlias={getColorAlias(l.color)} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              {title} {entry ? "entrance" : "salvo"}
            </div>
            <BattleFleet {...props} side={rs.side} views={rs.views} align="right" name={r.faction} colorAlias={getColorAlias(r.color)} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground={false} flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/**
 * Map flight of the T-0146 units: a plain carrier and Advanced Carrier I / II with their production
 * engines (history burn); below, fighter groups flying on their own through the production
 * `UnitStack` (a `moved` transition): plain fighters, Hybrid Crystal Fighter I and II.
 */
function CarrierFighterFlight() {
  const ships = [
    { label: "Carrier (plain, Letnev)", faction: "letnev", color: "purple", owned: "carrier" },
    { label: "Advanced Carrier I", faction: "sol", color: "blue", owned: "sol_carrier" },
    { label: "Advanced Carrier II", faction: "sol", color: "blue", owned: "sol_carrier2" },
  ];
  const fighters = [
    { label: "Fighters (plain, Letnev)", faction: "letnev", color: "purple", owned: "fighter" },
    { label: "Hybrid Crystal Fighter I", faction: "naalu", color: "lightgray", owned: "naalu_fighter" },
    { label: "Hybrid Crystal Fighter II", faction: "naalu", color: "lightgray", owned: "naalu_fighter2" },
  ];
  return (
    <div style={{ position: "relative", width: 1100, height: 760, background: "#05070c", "--map-flight-duration": "1500ms" } as CSSProperties}>
      {ships.map((r, i) => {
        const colorAlias = getColorAlias(r.color);
        return (
          <div key={r.label} style={{ position: "absolute", left: 200 + i * 340, top: 200 }}>
            <span style={{ ...caption, position: "absolute", left: -110, top: -130, width: 260 }}>{r.label}</span>
            <FlightEngines unitType="cv" colorAlias={colorAlias} x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("cv", r.faction, { unitsOwned: [r.owned] })} />
            <Unit unitType="cv" colorAlias={colorAlias} faction={r.faction} x={0} y={0} zIndex={2} />
          </div>
        );
      })}
      {fighters.map((f, i) => {
        const x = 260 + i * 340;
        const stack = { entityId: "ff", entityType: "unit", count: 3, faction: f.faction, x, y: 560 } as EntityStack;
        const transition: MapUnitTransition = {
          kind: "moved",
          stack,
          toX: x - 40,
          toY: 520,
          locationKey: ["000", "space", f.faction, "unit", "ff"].join("\u0000"),
          delayMs: 0,
        };
        const value = { playerData: [{ faction: f.faction, color: f.color, unitsOwned: [f.owned] }] } as unknown as GameDataValue;
        return (
          <GameDataContext.Provider key={f.label} value={value}>
            <span style={{ ...caption, position: "absolute", left: x - 130, top: 660, width: 260, textAlign: "center" }}>{f.label}</span>
            <UnitStack stack={stack} stackKey={`cf-fly-${i}`} colorAlias={getColorAlias(f.color)} mapTransition={transition} />
          </GameDataContext.Provider>
        );
      })}
    </div>
  );
}

/** Map at rest (T-0146): plain sprites through `UnitStack`; only the II stacks get a faint halo. */
function CarrierFighterRest() {
  const stacks = [
    { label: "Advanced Carrier I", faction: "sol", color: "blue", owned: "sol_carrier", unit: "cv", count: 1 },
    { label: "Advanced Carrier II", faction: "sol", color: "blue", owned: "sol_carrier2", unit: "cv", count: 1 },
    { label: "Hybrid Crystal Fighter I", faction: "naalu", color: "lightgray", owned: "naalu_fighter", unit: "ff", count: 3 },
    { label: "Hybrid Crystal Fighter II", faction: "naalu", color: "lightgray", owned: "naalu_fighter2", unit: "ff", count: 3 },
  ];
  return (
    <div style={{ position: "relative", width: 1100, height: 320, background: "#05070c" }}>
      {stacks.map((s, i) => {
        const x = 150 + i * 260;
        const value = { playerData: [{ faction: s.faction, color: s.color, unitsOwned: [s.owned] }] } as unknown as GameDataValue;
        return (
          <GameDataContext.Provider key={s.label} value={value}>
            <span style={{ ...caption, position: "absolute", left: x - 120, top: 60, width: 240, textAlign: "center" }}>{s.label}</span>
            <UnitStack stack={{ entityId: s.unit, entityType: "unit", count: s.count, faction: s.faction, x, y: 190 } as EntityStack} stackKey={`cf-rest-${i}`} colorAlias={getColorAlias(s.color)} />
          </GameDataContext.Provider>
        );
      })}
    </div>
  );
}

/** How long the death preview stands alive before its units die (T-0166). */
export const DEATH_ALIVE_MS = 1000;

/**
 * The death preview's own timing (T-0166): the units are mounted alive and, after `DEATH_ALIVE_MS`,
 * every one of them is marked `dying` with the stagger `useDyingShips` gives a destroyed squadron
 * (`DIE_STAGGER_MS`). The look itself is the production one - `BattleFleet` renders the ships,
 * `BattleOverlay.module.css` (T-0165) flashes them out. The wrecks stay in the DOM (the CSS ends at
 * `opacity: 0`), so Replay remounts the view and the whole sequence plays again.
 */
function useDeathPreview(views: ShipView[]): ShipView[] {
  const [dead, setDead] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setDead(true), DEATH_ALIVE_MS);
    return () => window.clearTimeout(timer);
  }, []);
  if (!dead) return views;
  return views.map((view, index) => ({
    ...view,
    dying: true,
    dieDelay: index * DIE_STAGGER_MS,
  }));
}

/**
 * One death row of `/dev/units?view=death` (T-0166): a side stands in the battle window for a
 * moment and then dies. `kind` picks the window's space or ground death layers, the very CSS a real
 * battle runs.
 */
function DeathRow({
  kind,
  faction,
  color,
  label,
  rows,
  height,
}: {
  kind: "space" | "ground";
  faction: string;
  color: string;
  label: string;
  rows: BattleUnit[];
  height: string;
}) {
  const fleet = devSide(faction, rows);
  const views = useDeathPreview(fleet.views);
  const entryKey = useEntryKey(`dev-death-${kind}`);
  useEffect(() => setBattleMuted(true), []);
  return (
    <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
      <div
        className={battleStyles.overlay}
        data-kind={kind}
        style={{ "--left-rgb": rgbOf(color), "--right-rgb": rgbOf(color), animation: "none" } as CSSProperties}
      >
        <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND[kind]}")` }} />
        {kind === "space" && <div className={battleStyles.stars} />}
        <div className={battleStyles.field}>
          <BattleFleet
            {...devFleetProps(false, kind)}
            maxHp={views.length}
            side={fleet.side}
            views={views}
            align="left"
            name={faction}
            colorAlias={getColorAlias(color)}
            entryKey={entryKey}
          />
          <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>{label}</div>
        </div>
      </div>
    </div>
  );
}

/**
 * Heavy deaths (T-0173), both sides: a plain Dreadnought I and a war sun on the left (Letnev), a
 * Super Dreadnought II and a flagship on the right (L1Z1X). The dreadnoughts die in hull blasts and
 * the reactor; the war sun (T-0174) and the flagship (T-0175) die with their own heavy deaths. A
 * Tyrant's Lament on each side (T-0179) replays the fourth heavy death, the fold into warp (T-0180).
 */
function HeavyDeathRow({ height }: { height: string }) {
  const left = devSide("letnev", [
    unitRow("dreadnought", "dn", "Dreadnought I", 1, 5),
    unitRow("warsun", "ws", "War Sun", 1, 3),
    unitRow("tyrantslament", "tyrantslament", "Tyrant's Lament", 1, 5),
  ]);
  const right = devSide("l1z1x", [
    unitRow("dreadnought", "dn", "Super Dreadnought II", 1, 4),
    unitRow("flagship", "fs", "Flagship", 1, 5),
    unitRow("tyrantslament", "tyrantslament", "Tyrant's Lament", 1, 5),
  ]);
  const leftViews = useDeathPreview(left.views);
  const rightViews = useDeathPreview(right.views);
  const leftKey = useEntryKey("dev-death-heavy-left");
  const rightKey = useEntryKey("dev-death-heavy-right");
  useEffect(() => setBattleMuted(true), []);
  const data = {
    playerData: [
      { faction: "letnev", color: "purple", unitsOwned: ["dreadnought", "warsun", "tyrantslament"] },
      { faction: "l1z1x", color: "blue", unitsOwned: ["l1z1x_dreadnought2", "tyrantslament"] },
    ],
  } as unknown as GameDataValue;
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div
          className={battleStyles.overlay}
          data-kind="space"
          style={{ "--left-rgb": rgbOf("purple"), "--right-rgb": rgbOf("blue"), animation: "none" } as CSSProperties}
        >
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field}>
            <BattleFleet
              {...devFleetProps(false, "space")}
              maxHp={leftViews.length}
              side={left.side}
              views={leftViews}
              align="left"
              name="letnev"
              colorAlias={getColorAlias("purple")}
              entryKey={leftKey}
            />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              Dreadnought I + war sun + Tyrant | Super Dreadnought II + flagship + Tyrant
            </div>
            <BattleFleet
              {...devFleetProps(false, "space")}
              maxHp={rightViews.length}
              side={right.side}
              views={rightViews}
              align="right"
              name="l1z1x"
              colorAlias={getColorAlias("blue")}
              entryKey={rightKey}
            />
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/**
 * War sun deaths (T-0174), `?view=death&unit=pws`: a Prototype War Sun I on the left (Muaat) and a
 * Prototype War Sun II on the right (a player owning `muaat_warsun2`, e.g. assimilated), so the
 * corona falter and the death read on both sides. The plain war sun dies in the heavy row above.
 */
function WarSunDeathRow({ height }: { height: string }) {
  const left = devSide("muaat", [unitRow("warsun", "ws", "Prototype War Sun I", 1, 3)]);
  const right = devSide("nekro", [unitRow("warsun", "ws", "Prototype War Sun II", 1, 3)]);
  const leftViews = useDeathPreview(left.views);
  const rightViews = useDeathPreview(right.views);
  const leftKey = useEntryKey("dev-death-ws-left");
  const rightKey = useEntryKey("dev-death-ws-right");
  useEffect(() => setBattleMuted(true), []);
  const data = {
    playerData: [
      { faction: "muaat", color: "orange", unitsOwned: ["muaat_warsun"] },
      { faction: "nekro", color: "red", unitsOwned: ["muaat_warsun2"] },
    ],
  } as unknown as GameDataValue;
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div
          className={battleStyles.overlay}
          data-kind="space"
          style={{ "--left-rgb": rgbOf("orange"), "--right-rgb": rgbOf("red"), animation: "none" } as CSSProperties}
        >
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field}>
            <BattleFleet
              {...devFleetProps(false, "space")}
              maxHp={leftViews.length}
              side={left.side}
              views={leftViews}
              align="left"
              name="muaat"
              colorAlias={getColorAlias("orange")}
              entryKey={leftKey}
            />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              Prototype War Sun I | Prototype War Sun II
            </div>
            <BattleFleet
              {...devFleetProps(false, "space")}
              maxHp={rightViews.length}
              side={right.side}
              views={rightViews}
              align="right"
              name="nekro"
              colorAlias={getColorAlias("red")}
              entryKey={rightKey}
            />
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/**
 * PAX relic (T-0177, T-0179): the Tyrant's Lament fights on BOTH sides of the battle window (left
 * black `blk`, right orange). `entry` plays its drop out of warp; otherwise each fires its three
 * combat dice (Combat 5 x3), which the volley turns into one rippled broadside.
 */
function RelicBattle({ entry, height }: { entry: boolean; height: string }) {
  const rows = [unitRow("tyrantslament", "tyrantslament", "Tyrant's Lament", 1, 5)];
  const left = devSide("l1z1x", rows);
  const right = devSide("sol", rows);
  const leftKey = useEntryKey("dev-relic-left");
  const rightKey = useEntryKey("dev-relic-right");
  const dice = (key: string, from: "left" | "right", offsetMs: number): Bolt[] =>
    [0, 1, 2].map((shot) => ({
      id: `${key}-${shot}`,
      from,
      hit: shot !== 1,
      baseType: "tyrantslament",
      shot,
      delayMs: offsetMs + shot * 160,
    }));
  const bolts = [...dice("dev-relic-l", "left", 0), ...dice("dev-relic-r", "right", 900)];
  const volley: Volley = { id: 1, phase: "COMBAT", bolts, rolls: { left: [], right: [] }, diceMs: 0 };
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setBattleMuted(true);
    setReady(true);
  }, []);
  const data = {
    playerData: [
      { faction: "l1z1x", color: RELIC_OWNER_COLOR, unitsOwned: ["tyrantslament"] },
      { faction: "sol", color: RELIC_RIVAL_COLOR, unitsOwned: ["tyrantslament"] },
    ],
  } as unknown as GameDataValue;
  const props = devFleetProps(entry, "space");
  return (
    <GameDataContext.Provider value={data}>
      <div style={{ position: "relative", height, overflow: "hidden", transform: "translateZ(0)" }}>
        <div className={battleStyles.overlay} data-kind="space" style={{ "--left-rgb": rgbOf(RELIC_OWNER_COLOR), "--right-rgb": rgbOf(RELIC_RIVAL_COLOR), animation: "none" } as CSSProperties}>
          <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
          <div className={battleStyles.stars} />
          <div className={battleStyles.field} ref={fieldRef}>
            <BattleFleet {...props} side={left.side} views={left.views} align="left" name="l1z1x" colorAlias={getColorAlias(RELIC_OWNER_COLOR)} entryKey={leftKey} />
            <div data-caption style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              Tyrant's Lament (owner black) {entry ? "entrance" : "salvo"}
            </div>
            <BattleFleet {...props} side={right.side} views={right.views} align="right" name="sol" colorAlias={getColorAlias(RELIC_RIVAL_COLOR)} entryKey={rightKey} />
            {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground={false} flight={null} />}
          </div>
        </div>
      </div>
    </GameDataContext.Provider>
  );
}

/** PAX relic plumbing (T-0177): the battle row above, the map at rest below (ring in `blk`). */
function RelicView({ entry, height }: { entry: boolean; height: string }) {
  const document = useMemo(() => relicDocument(), []);
  const crowd = useMemo(() => relicDocument(true), []);
  return (
    <>
      <RelicBattle entry={entry} height={height} />
      <RelicLineup />
      <div style={{ display: "flex", gap: 16, padding: 16, flexWrap: "wrap" }}>
        <MapPanel
          version={1}
          zoom={1}
          document={document}
          captionText="Map at rest: the Tyrant's Lament in space and the Plenary Orbital on a planet - owner black (blk), so the ring is the owner's colour"
        />
        <MapPanel
          version={1}
          zoom={1}
          document={crowd}
          captionText="Crowded (T-0178): the Tyrant among the black owner's own ships and a bloodred rival; the Orbital with infantry and a PDS - map 100 %"
        />
        <MapPanel
          version={1}
          zoom={0.55}
          document={crowd}
          captionText="Crowded, map 55 %"
        />
      </div>
    </>
  );
}

/** Unit death (T-0166): a space row, the heavy row (T-0173) and a ground row, dying ~1 s after the mount. */
function DeathView({ height = "50vh" }: { height?: string }) {
  return (
    <>
      <DeathRow
        kind="space"
        faction="sol"
        color="blue"
        label="Fighter, cruiser, dreadnought"
        rows={[
          unitRow("fighter", "ff", "Fighter", 1, 9),
          unitRow("cruiser", "ca", "Cruiser", 1, 7),
          unitRow("dreadnought", "dn", "Dreadnought", 1, 5),
        ]}
        height={height}
      />
      <HeavyDeathRow height={height} />
      <DeathRow
        kind="ground"
        faction="sol"
        color="blue"
        label="Infantry, mech"
        rows={[unitRow("infantry", "gf", "Infantry", 1, 8), unitRow("mech", "mf", "Mech", 1, 6)]}
        height={height}
      />
    </>
  );
}

/*
 * T-0157: the menu at `/dev` needs one entry per preview. This list is that single source of truth
 * and `DevIndexPage.test.tsx` fails when a `view` comparison in this file is missing from it.
 */

/** One `/dev/units` preview: its `?view=` id, a menu label and the extra params the view reads. */
export type UnitView = {
  /** `?view=<id>` */
  id: string;
  /** Short English label for the menu. */
  label: string;
  /** `?version=1|2` picks the card version: I or II. */
  version: boolean;
  /** `?entry=1` plays the fleet arrival (the entrance of a ship). */
  entry: boolean;
  /** `?afb=1` fires the Anti-Fighter Barrage before the round. */
  afb: boolean;
  /** `?unit=` choices; `null` when the view always shows the same units. `all` stacks every look. */
  units: { id: string; label: string }[] | null;
};

/** The looks of one faction table (card names) plus `all`. */
function looksOf(table: Record<string, { name: string }>): { id: string; label: string }[] {
  return [
    ...Object.entries(table).map(([id, look]) => ({ id, label: look.name })),
    { id: "all", label: "All looks" },
  ];
}

function unitView(
  id: string,
  label: string,
  extra: Partial<Pick<UnitView, "version" | "entry" | "afb" | "units">> = {},
): UnitView {
  return { id, label, version: false, entry: false, afb: false, units: null, ...extra };
}

/** Every preview of `/dev/units`, in the order the page documentation lists them. */
export const UNIT_VIEWS: UnitView[] = [
  unitView("map", "Map at rest (I and II)"),
  unitView("flight", "Map flight: Super Dreadnought"),
  unitView("battle", "Space battle: L1Z1X dreadnought salvo", { version: true, entry: true }),
  unitView("ground", "Ground battle: faction infantry", {
    version: true,
    entry: true,
    units: looksOf(INFANTRY),
  }),
  unitView("destroyer", "Space battle: faction destroyers", {
    version: true,
    entry: true,
    afb: true,
    units: looksOf(DESTROYERS),
  }),
  unitView("ddflight", "Map flight: destroyers"),
  unitView("dock", "Space dock production", { version: true, units: looksOf(DOCKS) }),
  unitView("dockflight", "Map flight: Floating Factory"),
  unitView("cruiser", "Space battle: faction cruisers", {
    version: true,
    entry: true,
    units: looksOf(CRUISERS),
  }),
  unitView("titan", "Ground battle: Hel-Titan", { version: true, entry: true }),
  unitView("all144", "Stack: Saturn Engine, Corsair, Hel-Titan", { version: true, entry: true }),
  unitView("caflight", "Map flight: Saturn Engine and Corsair"),
  unitView("cannon", "Map Space Cannon: Hel-Titan"),
  unitView("heavy", "Space battle: heavy ships", {
    version: true,
    entry: true,
    units: looksOf(HEAVY_SHIPS),
  }),
  unitView("all145", "Stack: Exotrireme, Prototype War Sun, Super Dreadnought", {
    version: true,
    entry: true,
  }),
  unitView("heavyflight", "Map flight: Exotrireme and war sun gates"),
  unitView("heavyrest", "Map at rest: heavy ships"),
  unitView("cvhcf", "Space battle: Advanced Carrier, Hybrid Crystal Fighter", {
    version: true,
    entry: true,
    units: looksOf(CARRIER_FIGHTER),
  }),
  unitView("all146", "Stack: Advanced Carrier vs Hybrid Crystal Fighter, plain below", {
    version: true,
    entry: true,
  }),
  unitView("cfflight", "Map flight: Advanced Carrier and crystal fighters"),
  unitView("cfrest", "Map at rest: carrier and fighter"),
  unitView("relic", "PAX relics: Tyrant's Lament, Plenary Orbital", { entry: true }),
  unitView("death", "Unit death: flash and gone"),
];

/**
 * Everything one `/dev/units` preview reads from the query string (T-0171 shares it with the wall).
 * The typed look keys are derived here, exactly as the page always did, so `?unit=` stays one
 * string for both callers.
 */
export type UnitPreviewParams = {
  /** `?view=` */
  viewId: string;
  version: 1 | 2;
  entry: boolean;
  side: "left" | "right";
  zoom: number;
  /** Raw `?unit=`; a view without looks ignores it. */
  unitParam: string;
  afb: boolean;
};

/**
 * One preview of `/dev/units`, picked by its `?view=` id. The wall (`/dev/units/wall`, T-0171)
 * renders this very component per row, so a row is exactly the preview the single page shows and
 * there is no second copy of any animation.
 *
 * `height` is the frame of one battle preview; `stackHeight` overrides the frame of each preview
 * inside a comparison view (`?unit=all` stacks, `all144`-`all146`, the death rows). The page leaves
 * `stackHeight` unset, so its layout is the one it always had.
 */
export function UnitPreview({
  params,
  height = "100vh",
  stackHeight,
}: {
  params: UnitPreviewParams;
  height?: string;
  stackHeight?: string;
}) {
  const view = params.viewId;
  const entry = params.entry;
  const version = params.version;
  const side = params.side;
  const zoom = params.zoom;
  const unitParam = params.unitParam;
  const afb = params.afb;
  const unit: InfantryKey | "all" = unitParam in INFANTRY ? (unitParam as InfantryKey) : "all";
  const ddUnit: DestroyerKey | "all" = unitParam in DESTROYERS ? (unitParam as DestroyerKey) : "all";
  const dockUnit: DockKey | "all" = unitParam in DOCKS ? (unitParam as DockKey) : "all";
  const caUnit: CruiserKey | "all" = unitParam in CRUISERS ? (unitParam as CruiserKey) : "all";
  const heavyUnit: HeavyKey | "all" = unitParam in HEAVY_SHIPS ? (unitParam as HeavyKey) : "all";
  const cfUnit: CarrierFighterKey | "all" =
    unitParam in CARRIER_FIGHTER ? (unitParam as CarrierFighterKey) : "all";
  return (
    <>
      {(view === "map" || view === "flight") && (
        <div style={{ display: "flex", gap: 16, padding: 16 }}>
          <MapPanel version={1} zoom={zoom} flight={view === "flight"} />
          <MapPanel version={2} zoom={zoom} flight={view === "flight"} />
        </div>
      )}
      {view === "battle" && <BattleView version={version} l1z1xSide={side} entry={entry} height={height} />}
      {view === "ground" &&
        (unit === "all" ? (
          (Object.keys(INFANTRY) as InfantryKey[]).map((look) => (
            <GroundBattle key={look} look={look} version={version} entry={entry} height={stackHeight ?? "33.3vh"} />
          ))
        ) : (
          <GroundBattle look={unit} version={version} entry={entry} height={height} />
        ))}
      {view === "destroyer" &&
        (ddUnit === "all" ? (
          (Object.keys(DESTROYERS) as DestroyerKey[]).map((look) => (
            <DestroyerBattle key={look} look={look} version={version} entry={entry} afb={afb} height={stackHeight ?? "33.3vh"} />
          ))
        ) : (
          <DestroyerBattle look={ddUnit} version={version} entry={entry} afb={afb} height={height} />
        ))}
      {view === "ddflight" && <DestroyerFlight />}
      {view === "dock" && <DockView unit={dockUnit} version={version} />}
      {view === "dockflight" && <DockFlight />}
      {view === "cruiser" &&
        (caUnit === "all" ? (
          (Object.keys(CRUISERS) as CruiserKey[]).map((look) => (
            <CruiserBattle key={look} look={look} version={version} entry={entry} height={stackHeight ?? "50vh"} />
          ))
        ) : (
          <CruiserBattle look={caUnit} version={version} entry={entry} height={height} side={side} />
        ))}
      {view === "titan" && <TitanBattle version={version} entry={entry} height={height} />}
      {view === "all144" && (
        <>
          <CruiserBattle look="se" version={version} entry={entry} height={stackHeight ?? "33.3vh"} />
          <CruiserBattle look="corsair" version={version} entry={entry} height={stackHeight ?? "33.3vh"} />
          <TitanBattle version={version} entry={entry} height={stackHeight ?? "33.3vh"} />
        </>
      )}
      {view === "caflight" && <CruiserFlight />}
      {view === "cannon" && <CannonView />}
      {view === "heavy" &&
        (heavyUnit === "all" ? (
          (Object.keys(HEAVY_SHIPS) as HeavyKey[]).map((look) => (
            <HeavyBattle key={look} left={look} right="plain" version={version} entry={entry} height={stackHeight ?? "50vh"} title={heavyName(look, version)} />
          ))
        ) : (
          <HeavyBattle left={heavyUnit} right="plain" version={version} entry={entry} height={height} title={heavyName(heavyUnit, version)} />
        ))}
      {view === "all145" && (
        <>
          <HeavyBattle left="exo" right="pws" version={version} entry={entry} height={stackHeight ?? "50vh"} title={`${heavyName("exo", version)} vs ${heavyName("pws", version)}`} />
          <HeavyBattle left="sdn" right="plain" version={version} entry={entry} height={stackHeight ?? "50vh"} title={`Super Dreadnought ${version === 1 ? "I" : "II"} vs plain dreadnoughts + war sun`} />
        </>
      )}
      {view === "heavyflight" && <HeavyFlight />}
      {view === "heavyrest" && <HeavyRest />}
      {view === "cvhcf" &&
        (cfUnit === "all" ? (
          (Object.keys(CARRIER_FIGHTER) as CarrierFighterKey[]).map((look) => (
            <CarrierFighterBattle key={look} left={look} right="plain" version={version} entry={entry} height={stackHeight ?? "50vh"} title={cfName(look, version)} />
          ))
        ) : (
          <CarrierFighterBattle left={cfUnit} right="plain" version={version} entry={entry} height={height} title={cfName(cfUnit, version)} />
        ))}
      {view === "all146" && (
        <>
          <CarrierFighterBattle left="cv" right="hcf" version={version} entry={entry} height={stackHeight ?? "50vh"} title={`${cfName("cv", version)} vs ${cfName("hcf", version)}`} />
          <CarrierFighterBattle left="plain" right="plain" plainFires version={version} entry={entry} height={stackHeight ?? "50vh"} title="Plain carriers and fighters" />
        </>
      )}
      {view === "cfflight" && <CarrierFighterFlight />}
      {view === "cfrest" && <CarrierFighterRest />}
      {view === "relic" && <RelicView entry={entry} height={height} />}
      {view === "death" && (unitParam === "pws" ? <WarSunDeathRow height={stackHeight ?? height} /> : <DeathView height={stackHeight} />)}
    </>
  );
}

export function DevUnitHardwarePage() {
  const themeClass = usePageThemeClass();
  const [params] = useSearchParams();
  const view = params.get("view") ?? "battle";
  const entry = params.get("entry") === "1";
  const version = params.get("version") === "1" ? 1 : 2;
  const zoom = Number(params.get("zoom") ?? "1") || 1;
  const side = params.get("side") === "right" ? "right" : "left";
  const at = params.get("at");
  const unitParam = params.get("unit") ?? "all";
  const afb = params.get("afb") === "1";
  /**
   * `&clean=1` (T-0247): no dev chrome in the frame - the trailer harness films the page as it
   * is, so the back/replay bar and the captions under the fleets must go.
   */
  const clean = params.get("clean") === "1";
  const rootRef = useRef<HTMLDivElement>(null);
  const [frozen, setFrozen] = useState(false);
  // One nonce per mount (and per Replay): the keyed wrapper below remounts the preview, so the
  // entrance effect of `BattleFleet` runs again with an arrival key the tab has never seen.
  const [nonce, setNonce] = useState(nextMountKey);
  const replay = () => setNonce(nextMountKey());

  // Freeze every animation at `at` ms once the volley is on screen (two frames after mount).
  useEffect(() => {
    let raf = 0;
    let frames = 0;
    const tick = () => {
      frames += 1;
      if (frames < 6) {
        raf = requestAnimationFrame(tick);
        return;
      }
      const root = rootRef.current;
      if (root && at !== null && typeof root.getAnimations === "function") {
        for (const animation of root.getAnimations({ subtree: true })) {
          animation.pause();
          animation.currentTime = Number(at);
        }
      }
      setFrozen(true);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [at, view, version, side, zoom, entry, unitParam, afb, nonce]);

  return (
    <div
      ref={rootRef}
      className={themeClass}
      data-clean={clean || undefined}
      data-frozen={frozen || undefined}
      style={{ minHeight: "100vh", background: "#0b0f17" }}
    >
      {clean && (
        <style>{`
          /* Dev chrome of the page itself (T-0247): the captions under the fleets. */
          [data-caption] { display: none !important; }
          /* The battle window's HUD, dev page only: fleet heads, HP meters, unit tables and the
             name/HP tags over the ships - the trailer shows the ships, beams and the planet alone.
             NOTE: a ship element carries a title too, so the name tag is matched by its class. */
          [data-clean] [data-kind] header,
          [data-clean] [data-kind] [role="meter"],
          [data-clean] [data-kind] [aria-label$="hit points"],
          [data-clean] [data-kind] table,
          [data-clean] [data-kind] [class*="unitTag"] { display: none !important; }
        `}</style>
      )}
      {!clean && <DevBackLink action={<DevBarButton onClick={replay}>⟲ Replay</DevBarButton>} />}
      <EntryNonceContext.Provider value={nonce}>
        {/* A new key remounts the whole preview: the arrival effect and the salvo run again. */}
        <Fragment key={nonce}>
          <UnitPreview params={{ viewId: view, version, entry, side, zoom, unitParam, afb }} />
        </Fragment>
      </EntryNonceContext.Provider>
    </div>
  );
}
