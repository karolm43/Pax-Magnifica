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
 *
 * `data-frozen` on the page root tells a screenshot script the frame is ready.
 */
import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { useSearchParams } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import { DEFAULT_GAME_ID } from "@/config";
import { BattleFleet } from "@/domains/battle/BattleFleet";
import { BATTLE_BACKGROUND, VolleyLayer } from "@/domains/battle/BattleVolley";
import { setBattleMuted } from "@/domains/battle/battleSound";
import type { Bolt, ShipView, Volley } from "@/domains/battle/useBattleFx";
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
import { SPOT, fxBoard, fxDocument } from "./DevFxPage.board";

const L1Z1X_COLOR = "red";
const SOL_COLOR = "blue";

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

function boardOf(version: 1 | 2) {
  const document = hardwareDocument(version);
  const client = new QueryClient({
    defaultOptions: { queries: { enabled: false, staleTime: Infinity, gcTime: Infinity } },
  });
  client.setQueryData(["playerData", DEFAULT_GAME_ID], document);
  return { board: fxBoard(document), client };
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

function MapPanel({ version, zoom, flight = false }: { version: 1 | 2; zoom: number; flight?: boolean }) {
  const { board, client } = useMemo(() => boardOf(version), [version]);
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
            Super Dreadnought {version === 1 ? "I" : "II"} (L1Z1X, red) next to a Sol dreadnought (blue) -
            map {Math.round(zoom * 100)} %{flight ? ", flight replay" : ""}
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
  return { side, views };
}

const rgbOf = (color: string) => {
  const c = resolvePrimaryRgb(color);
  return c ? `${c.red} ${c.green} ${c.blue}` : "200 200 200";
};

function BattleView({
  version,
  l1z1xSide,
  entry,
}: {
  version: 1 | 2;
  l1z1xSide: "left" | "right";
  /** Play the fleet arrival (and the Super Dreadnought entrance) instead of a salvo. */
  entry: boolean;
}) {
  const { board } = useMemo(() => boardOf(version), [version]);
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
  const bolts: Bolt[] = [0, 1, 2, 3].map((n) => ({
    id: `sdn-${n}`,
    from: l1z1xSide,
    hit: n !== 2,
    baseType: "dreadnought",
    shot: n,
    delayMs: n * 160,
  }));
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
      <div
        className={battleStyles.overlay}
        data-kind="space"
        style={{ "--left-rgb": rgbOf(left.color), "--right-rgb": rgbOf(right.color), animation: "none" } as CSSProperties}
      >
        <div className={battleStyles.backdrop} style={{ backgroundImage: `url("${BATTLE_BACKGROUND.space}")` }} />
        <div className={battleStyles.stars} />
        <div className={battleStyles.field} ref={fieldRef}>
          <BattleFleet {...fleetProps} side={left.side} views={left.views} align="left" name={left.side.faction} colorAlias={getColorAlias(left.color)} entryKey="dev-units-left" />
          <div style={{ alignSelf: "center", textAlign: "center", ...caption }}>
            Super Dreadnought {version === 1 ? "I" : "II"} {entry ? "entrance" : "salvo"}
            <br />
            L1Z1X on the {l1z1xSide}
          </div>
          <BattleFleet {...fleetProps} side={right.side} views={right.views} align="right" name={right.side.faction} colorAlias={getColorAlias(right.color)} entryKey="dev-units-right" />
          {ready && !entry && <VolleyLayer volley={volley} fieldRef={fieldRef} ground={false} flight={null} />}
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
  return { side, views };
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
  const bolts: Bolt[] = [0, 1, 2, 3].map((n) => ({
    id: `${look}-${n}`,
    from: "left",
    hit: n !== 2,
    baseType: "infantry",
    shot: n,
    delayMs: n * 160,
  }));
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
            <BattleFleet {...fleetProps} side={left.side} views={left.views} align="left" name={u.faction} colorAlias={getColorAlias(u.color)} entryKey={`dev-${look}-left`} />
            <div style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              {u.name} {version === 1 ? "I" : "II"} {entry ? "entrance" : "salvo"}
            </div>
            <BattleFleet {...fleetProps} side={right.side} views={right.views} align="right" name="letnev" colorAlias={getColorAlias("purple")} entryKey={`dev-${look}-right`} />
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
    return { side: s, views };
  };
  const left = side(u.faction, `${u.name} ${version === 1 ? "I" : "II"}`, false);
  const right = side("letnev", "Destroyer", afb);
  const bolts: Bolt[] = [0, 1, 2, 3].map((n) => ({
    id: `${look}-${n}`,
    from: "left",
    hit: n !== 2,
    baseType: "destroyer",
    shot: n,
    delayMs: n * 160,
  }));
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
            <BattleFleet {...fleetProps} side={left.side} views={left.views} align="left" name={u.faction} colorAlias={getColorAlias(u.color)} entryKey={`dev-dd-${look}-left`} />
            <div style={{ alignSelf: "center", textAlign: "center", ...caption }}>
              {u.name} {version === 1 ? "I" : "II"} {entry ? "entrance" : afb ? "anti-fighter barrage" : "salvo"}
            </div>
            <BattleFleet {...fleetProps} side={right.side} views={right.views} align="right" name="letnev" colorAlias={getColorAlias("purple")} entryKey={`dev-dd-${look}-right`} />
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
  const unit: InfantryKey | "all" = unitParam in INFANTRY ? (unitParam as InfantryKey) : "all";
  const ddUnit: DestroyerKey | "all" = unitParam in DESTROYERS ? (unitParam as DestroyerKey) : "all";
  const afb = params.get("afb") === "1";
  const rootRef = useRef<HTMLDivElement>(null);
  const [frozen, setFrozen] = useState(false);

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
  }, [at, view, version, side, zoom, entry, unit, afb]);

  return (
    <div
      ref={rootRef}
      className={themeClass}
      data-frozen={frozen || undefined}
      style={{ minHeight: "100vh", background: "#0b0f17" }}
    >
      {(view === "map" || view === "flight") && (
        <div style={{ display: "flex", gap: 16, padding: 16 }}>
          <MapPanel version={1} zoom={zoom} flight={view === "flight"} />
          <MapPanel version={2} zoom={zoom} flight={view === "flight"} />
        </div>
      )}
      {view === "battle" && <BattleView version={version} l1z1xSide={side} entry={entry} />}
      {view === "ground" &&
        (unit === "all" ? (
          (Object.keys(INFANTRY) as InfantryKey[]).map((look) => (
            <GroundBattle key={look} look={look} version={version} entry={entry} height="33.3vh" />
          ))
        ) : (
          <GroundBattle look={unit} version={version} entry={entry} height="100vh" />
        ))}
      {view === "destroyer" &&
        (ddUnit === "all" ? (
          (Object.keys(DESTROYERS) as DestroyerKey[]).map((look) => (
            <DestroyerBattle key={look} look={look} version={version} entry={entry} afb={afb} height="33.3vh" />
          ))
        ) : (
          <DestroyerBattle look={ddUnit} version={version} entry={entry} afb={afb} height="100vh" />
        ))}
      {view === "ddflight" && <DestroyerFlight />}
    </div>
  );
}
