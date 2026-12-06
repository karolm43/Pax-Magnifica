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

export function DevUnitHardwarePage() {
  const themeClass = usePageThemeClass();
  const [params] = useSearchParams();
  const view = params.get("view") ?? "battle";
  const entry = params.get("entry") === "1";
  const version = params.get("version") === "1" ? 1 : 2;
  const zoom = Number(params.get("zoom") ?? "1") || 1;
  const side = params.get("side") === "right" ? "right" : "left";
  const at = params.get("at");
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
  }, [at, view, version, side, zoom, entry]);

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
    </div>
  );
}
