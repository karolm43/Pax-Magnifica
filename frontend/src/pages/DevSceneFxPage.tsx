/**
 * /dev/scene-fx - the effects `/dev/fx` cannot show without a game (T-0147): a battle-window roll
 * drawn by the battle's own layers, and a key-moment scene. No game is needed; the backend only
 * serves the graphics.
 *
 * `?show=` picks the effect:
 * - `galvanize` - a ground combat round: the Bastion's galvanized units carry the white iron standard
 *   and it flares as they roll (`GalvanizeRally` over the real `VolleyLayer`); `galvanize-space` -
 *   the same on galvanized ships in a space combat round (T-0155);
 * - `proxima` (`&roll=own` for the identical roll at the Bastion's own forces) - Proxima Targeting VI
 *   (`ProximaVolley`), one galvanized unit's ward taking a cancelled hit on the own roll;
 * - `alraith` - The Fracture opened by Al'raith Ix Ianovar (`FractureScene` with `via`).
 *
 * `&at=<ms>` freezes every animation of the page at that time (`data-frozen` tells a script it is ready).
 */
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { useSearchParams } from "react-router-dom";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import { BattleFleet } from "@/domains/battle/BattleFleet";
import { BATTLE_BACKGROUND, VolleyLayer } from "@/domains/battle/BattleVolley";
import { GalvanizeRally } from "@/domains/battle/GalvanizeRally";
import { ProximaVolley } from "@/domains/battle/ProximaVolley";
import type { Bolt, ShipView, Volley } from "@/domains/battle/useBattleFx";
import battle from "@/domains/battle/BattleOverlay.module.css";
import { FractureScene } from "@/domains/game-shell/components/KeyMoments/KeyMomentStage";
import stage from "@/domains/game-shell/components/KeyMoments/KeyMomentStage.module.css";
import type { GameData } from "@/entities/game/types";
import { getColorAlias } from "@/entities/lookup/colors";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import { GameDataContext } from "@/state/GameContextProvider";
import { DevBackLink } from "./DevBackLink";

const BASTION = { faction: "bastion", color: "yellow" };
const RIVAL = { faction: "sol", color: "blue" };
const GAME = {
  playerData: [
    { faction: BASTION.faction, color: BASTION.color, unitsOwned: [] },
    { faction: RIVAL.faction, color: RIVAL.color, unitsOwned: [] },
  ],
} as unknown as GameData;

const unitRow = (baseType: string, asyncId: string, count: number, galvanized: number): BattleUnit =>
  ({
    baseType,
    asyncId,
    name: baseType,
    count,
    damaged: 0,
    galvanized,
    hitsOn: 8,
    baseHitsOn: 8,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: count + galvanized,
    expectedHits: 0.3,
    sustain: asyncId === "mf",
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

/** Forces of one side: `galvanized` = one unit of each type carries a token (ground or ships). */
function forces(faction: string, galvanized: boolean, space = false): { side: BattleSide; views: ShipView[] } {
  const g = galvanized ? 1 : 0;
  const units = space
    ? [unitRow("cruiser", "ca", 2, g), unitRow("dreadnought", "dn", 1, g)]
    : [unitRow("infantry", "gf", 3, g), unitRow("mech", "mf", 1, g)];
  const views = units.flatMap((unit) =>
    Array.from({ length: unit.count }, (_, i): ShipView => ({
      ship: {
        id: `${faction}-${unit.asyncId}-${i}`,
        baseType: unit.baseType,
        asyncId: unit.asyncId,
        name: unit.name,
        damaged: false,
        canSustain: unit.sustain,
        unit,
        galvanized: i < (unit.galvanized ?? 0),
      },
      dying: false,
      dieDelay: 0,
      leaving: false,
      justSustained: false,
    })),
  );
  const side: BattleSide = {
    faction,
    playerId: faction,
    role: faction === BASTION.faction ? "attacker" : "defender",
    units,
    unitCount: views.length,
    totalDice: views.length,
    expectedHits: 1,
    hp: views.length + 1,
  };
  return { side, views };
}

const bolt = (n: number, hit: boolean, baseType: string, delayMs: number): Bolt => ({
  id: `dev-left-${n}`,
  from: "left",
  hit,
  baseType,
  shot: n,
  delayMs,
});

function volleyOf(show: string, own: boolean): Volley {
  if (show === "proxima") {
    return {
      id: 1,
      phase: "BOMBARDMENT",
      bolts: [bolt(0, true, "", 900), bolt(1, true, "", 1050), bolt(2, false, "", 1200)],
      rolls: { left: [], right: [] },
      diceMs: 0,
      proxima: { own, cancelled: own ? 1 : 0 },
    };
  }
  return {
    id: 1,
    phase: "COMBAT",
    bolts:
      show === "galvanize-space"
        ? [bolt(0, true, "cruiser", 700), bolt(1, false, "cruiser", 860), bolt(2, true, "dreadnought", 1000)]
        : [bolt(0, true, "infantry", 700), bolt(1, false, "infantry", 860), bolt(2, true, "mech", 1000)],
    rolls: { left: [], right: [] },
    diceMs: 0,
  };
}

function GroundRound({ show, own }: { show: string; own: boolean }) {
  const fieldRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const t = window.setTimeout(() => setReady(true), 400);
    return () => window.clearTimeout(t);
  }, []);
  const space = show === "galvanize-space";
  const left = forces(BASTION.faction, true, space);
  const right = forces(RIVAL.faction, false, space);
  const volley = volleyOf(show, own);
  const fleet = (f: typeof left, align: "left" | "right", color: string) => (
    <BattleFleet
      side={f.side}
      views={f.views}
      align={align}
      name={f.side.faction}
      colorAlias={getColorAlias(color)}
      maxHp={f.side.hp}
      isWinner={false}
      skipEntry
      retreat={null}
      assigning={false}
      marks={{}}
      onToggle={() => {}}
      entryKey={`dev-${align}`}
      kind={space ? "space" : "ground"}
      flight={null}
      hold={false}
    />
  );
  return (
    <GameDataContext.Provider value={GAME}>
      <div
        className={battle.field}
        ref={fieldRef}
        style={{ width: 1280, height: 640, backgroundImage: `url("${BATTLE_BACKGROUND[space ? "space" : "ground"]}")`, backgroundSize: "cover" }}
      >
        {fleet(left, "left", BASTION.color)}
        {fleet(right, "right", RIVAL.color)}
        {ready &&
          (volley.proxima ? (
            <ProximaVolley volley={volley} fieldRef={fieldRef} />
          ) : (
            <VolleyLayer volley={volley} fieldRef={fieldRef} ground={!space} flight={null} />
          ))}
        {ready && <GalvanizeRally volleys={[volley]} fieldRef={fieldRef} />}
      </div>
    </GameDataContext.Provider>
  );
}

function AlraithScene() {
  return (
    <div
      className={stage.stage}
      data-kind="fracture"
      data-via="cabalbt"
      role="status"
      style={{ position: "relative", width: 1280, height: 640 } as CSSProperties}
    >
      <div className={stage.scene}>
        <FractureScene
          moment={{ kind: "fracture", seq: 1, player: "p1", via: "cabalbt" }}
          player={{ faction: "cabal", color: "red", display_name: "Vuil'raith", is_bot: false }}
        />
      </div>
    </div>
  );
}

/*
 * T-0157: the menu at `/dev` needs one entry per scene. This list is that single source of truth
 * and `DevIndexPage.test.tsx` fails when a `show` comparison in this file is missing from it.
 */

/** One `/dev/scene-fx` scene: its `?show=` id, a menu label and whether `?roll=` applies. */
export type SceneView = {
  /** `?show=<id>` */
  id: string;
  /** Short English label for the menu. */
  label: string;
  /** `?roll=own` shows the identical roll at the Bastion's own forces. */
  roll: boolean;
};

/** Every scene of `/dev/scene-fx`, the default (`galvanize`) first. */
export const SCENE_VIEWS: SceneView[] = [
  { id: "galvanize", label: "Galvanize rally: ground round", roll: false },
  { id: "galvanize-space", label: "Galvanize rally: space round", roll: false },
  { id: "proxima", label: "Proxima Targeting VI volley", roll: true },
  { id: "alraith", label: "Al'raith Ix Ianovar: The Fracture", roll: false },
];

export function DevSceneFxPage() {
  const themeClass = usePageThemeClass();
  const [params] = useSearchParams();
  const show = params.get("show") ?? "galvanize";
  const own = params.get("roll") === "own";
  const frozen = Number.parseFloat(params.get("at") ?? "");
  const at = Number.isFinite(frozen) ? Math.max(0, frozen) : null;
  const rootRef = useRef<HTMLDivElement>(null);
  const [frozenAt, setFrozenAt] = useState<number | null>(null);

  // Freeze: every CSS / Web animation of the page, once the volley has started.
  useLayoutEffect(() => {
    if (at === null) return;
    const wait = show === "alraith" ? 50 : 700;
    const timer = window.setTimeout(() => {
      const root = rootRef.current;
      if (!root || typeof root.getAnimations !== "function") return;
      for (const animation of root.getAnimations({ subtree: true })) {
        animation.pause();
        animation.currentTime = at;
      }
      setFrozenAt(at);
    }, wait);
    return () => window.clearTimeout(timer);
  }, [at, show]);

  return (
    <div ref={rootRef} className={themeClass} data-frozen={frozenAt ?? undefined} style={{ padding: 16 }}>
      <DevBackLink />
      <h1 style={{ margin: "0 0 8px", fontSize: 16 }}>Scene fx: {show}{show === "proxima" ? ` (${own ? "own forces" : "opponent"})` : ""}</h1>
      {show === "alraith" ? <AlraithScene /> : <GroundRound show={show} own={own} />}
    </div>
  );
}
