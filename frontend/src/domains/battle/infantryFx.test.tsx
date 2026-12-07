import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { EntityStack } from "@/entities/positioning";
import type { GameData } from "@/entities/game/types";
import { infantryLookOf, resolveFactionUnit } from "@/shared/ui/Unit/factionUnit";
import { battleScaleOf } from "@/shared/ui/Unit/engines";
import { UnitStack } from "@/domains/map/components/UnitStack";
import unitStackCss from "@/domains/map/components/UnitStack.module.css";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { VolleyLayer, infantryOrigin, legionMuffle } from "./BattleVolley";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const battleCss = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");
const mapCss = readFileSync(
  resolve(__dirname, "../map/components/UnitStack.module.css"),
  "utf8",
);

/**
 * T-0141 (rule U1, motion only): Letani Warrior (Arborec), Crimson Legionnaire (Mahact) and Spec
 * Ops (Sol), version I and II, each get their own shot, entrance and II aura in the ground battle.
 */

const LOOKS = [
  { faction: "arborec", look: "letani", ii: "arborec_infantry2" },
  { faction: "mahact", look: "legion", ii: "mahact_infantry2" },
  { faction: "sol", look: "specops", ii: "sol_infantry2" },
] as const;

describe("faction infantry resolves I vs II", () => {
  it.each(LOOKS)("$faction: I without the upgrade, II with it", ({ faction, look, ii }) => {
    const one = resolveFactionUnit("gf", faction, { unitsOwned: [`${faction}_infantry`] });
    const two = resolveFactionUnit("gf", faction, { unitsOwned: [ii] });
    expect(infantryLookOf(one)).toBe(`${look}:1`);
    expect(infantryLookOf(two)).toBe(`${look}:2`);
    expect(battleScaleOf(two)).toBeGreaterThan(battleScaleOf(one));
  });

  it("leaves generic infantry and other faction units without a look", () => {
    expect(infantryLookOf(resolveFactionUnit("gf", "letnev", { unitsOwned: ["infantry"] }))).toBeNull();
    expect(infantryLookOf(resolveFactionUnit("dn", "l1z1x", null))).toBeNull();
  });
});

const bolt = (n: number): Bolt => ({
  id: `v1-left-${n}`,
  from: "left",
  hit: true,
  baseType: "infantry",
  shot: n,
  delayMs: 100 + n * 50,
});

const volley = (bolts: Bolt[]): Volley => ({
  id: 1,
  phase: "COMBAT",
  bolts,
  rolls: { left: [], right: [] },
  diceMs: 0,
});

function drawVolley(inf: string | undefined) {
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref} data-field>
          <div data-formation="left" />
          <div data-formation="right" />
          <div data-ship-side="left" data-ship-base="infantry" data-base="gf" data-inf={inf} />
          <div data-ship-side="right" data-ship-base="infantry" data-base="gf" />
        </div>
        {ready && (
          <VolleyLayer volley={volley([bolt(0), bolt(1), bolt(2)])} fieldRef={ref} ground flight={null} />
        )}
      </div>
    );
  }
  return render(<Harness />).container;
}

describe("faction infantry salvo", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  afterEach(() => vi.restoreAllMocks());

  it("Letani fires thorn bursts; Legionnaire and Spec Ops one round per die", () => {
    const beams = (inf?: string) => drawVolley(inf).querySelectorAll("[data-kind='tracer']");
    expect(beams(undefined)).toHaveLength(9); // plain infantry: bursts of 3
    expect(beams("letani:1")).toHaveLength(9);
    expect(beams("legion:1")).toHaveLength(3);
    expect(beams("specops:2")).toHaveLength(3);
  });

  it("tags beam, muzzle and impact with the look; a plain trooper gets none", () => {
    const field = drawVolley("legion:2");
    expect(field.querySelectorAll('[data-kind][data-inf="legion:2"]')).toHaveLength(3);
    // 3 beams + 3 muzzles + 3 impacts (the shooter itself excluded).
    expect(field.querySelectorAll('[data-inf="legion:2"]:not([data-ship-side])')).toHaveLength(9);
    expect(drawVolley(undefined).querySelector("[data-inf]")).toBeNull();
  });

  it("II of Letani and Spec Ops fires every second round off the trooper; I and Legionnaire never", () => {
    const relays = (inf: string) => drawVolley(inf).querySelectorAll("[data-relay]").length;
    expect(relays("letani:2")).toBeGreaterThan(0);
    expect(relays("specops:2")).toBe(1);
    expect(relays("letani:1")).toBe(0);
    expect(relays("specops:1")).toBe(0);
    expect(relays("legion:2")).toBe(0);
  });

  it("puts the Letani sprout behind and below, the Spec Ops flanker beside", () => {
    const from = { x: 0, y: 0 };
    const to = { x: 100, y: 0 };
    expect(infantryOrigin(from, to, 60, 0, "letani:2").relay).toBe(false);
    expect(infantryOrigin(from, to, 60, 1, "legion:2").relay).toBe(false);
    const sprout = infantryOrigin(from, to, 60, 1, "letani:2");
    expect(sprout.x).toBeCloseTo(-57);
    expect(Math.abs(sprout.y)).toBeLessThan(Math.abs(sprout.x));
    const flanker = infantryOrigin(from, to, 60, 1, "specops:2");
    const other = infantryOrigin(from, to, 60, 3, "specops:2");
    expect(Math.abs(flanker.y)).toBeCloseTo(57);
    expect(Math.sign(flanker.y)).toBe(-Math.sign(other.y));
  });
});

const gfUnit = (): BattleUnit =>
  ({
    baseType: "infantry",
    asyncId: "gf",
    name: "Infantry",
    count: 1,
    damaged: 0,
    hitsOn: 7,
    baseHitsOn: 7,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: 1,
    expectedHits: 0.4,
    sustain: false,
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

const view = (): ShipView => ({
  ship: {
    id: "infantry-0",
    baseType: "infantry",
    asyncId: "gf",
    name: "Infantry",
    damaged: false,
    canSustain: false,
    unit: gfUnit(),
  },
  dying: false,
  dieDelay: 0,
  leaving: false,
  justSustained: false,
});

function drawFleet(faction: string, unitsOwned: string[]) {
  const data = { playerData: [{ faction, color: "red", unitsOwned }] } as unknown as GameData;
  const side: BattleSide = {
    faction,
    playerId: faction,
    role: "attacker",
    units: [gfUnit()],
    unitCount: 1,
    totalDice: 1,
    expectedHits: 0.4,
    hp: 1,
  };
  return render(
    <GameDataContext.Provider value={data}>
      <BattleFleet
        side={side}
        views={[view()]}
        align="left"
        name={faction}
        colorAlias="red"
        maxHp={1}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0141-${faction}-${unitsOwned.join()}`}
        kind="ground"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("faction infantry in the battle window", () => {
  beforeEach(() => {
    // jsdom has no ResizeObserver; the formation box measures once and stays put.
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it.each(LOOKS)("$faction trooper carries its look and its fx span, I and II", ({ faction, look, ii }) => {
    for (const [owned, level] of [[`${faction}_infantry`, 1], [ii, 2]] as const) {
      const c = drawFleet(faction, [owned]);
      const ship = c.querySelector("[data-ship-id]") as HTMLElement;
      expect(ship.getAttribute("data-inf")).toBe(`${look}:${level}`);
      expect(c.querySelector(`[data-inf-fx="${look}:${level}"]`)).not.toBeNull();
      expect(ship.style.getPropertyValue("--sdn-scale")).toBe(level === 2 ? "1.1" : "1.04");
    }
  });

  it("a plain trooper has neither", () => {
    const c = drawFleet("letnev", ["infantry"]);
    expect(c.querySelector("[data-inf]")).toBeNull();
    expect(c.querySelector("[data-inf-fx]")).toBeNull();
  });
});

describe("Crimson Legionnaire sound", () => {
  it("is muffled (much quieter, lower), II a touch louder than I; others untouched", () => {
    const one = legionMuffle("legion:1")!;
    const two = legionMuffle("legion:2")!;
    expect(one.gain).toBeLessThan(0.45 / 2); // plain rifle burst plays at 0.45
    expect(one.rate).toBeLessThan(1);
    expect(two.gain).toBeGreaterThan(one.gain);
    expect(legionMuffle("letani:2")).toBeNull();
    expect(legionMuffle(undefined)).toBeNull();
  });
});

describe("faction infantry CSS", () => {
  it("has an entrance, a II aura and a shot per look", () => {
    for (const look of ["letani", "legion", "specops"]) {
      expect(battleCss).toContain(`.infFx[data-inf-fx^="${look}"]::before`);
      expect(battleCss).toContain(`.infFx[data-inf-fx="${look}:2"]::after`);
      expect(battleCss).toContain(`[data-inf^="${look}"]`);
    }
  });

  it("puts the II halo on the infantry badge, static (T-0159)", () => {
    // Infantry render as a count badge, so the halo hangs on `.badgeContainer` (the Naalu fighter
    // II halo pattern) - the old `.stackWrapper` rules never matched.
    for (const unitId of ["arborec_infantry", "mahact_infantry", "sol_infantry"]) {
      const selector = `.badgeContainer[data-faction-unit="${unitId}:2"]`;
      expect(mapCss).toContain(selector);
      const body = mapCss.slice(
        mapCss.indexOf(selector),
        mapCss.indexOf("}", mapCss.indexOf(selector)),
      );
      expect(body).toContain("filter: drop-shadow(");
      expect(body).not.toContain("animation");
    }
    expect(mapCss).not.toContain('.stackWrapper[data-faction-unit="arborec_infantry:2"]');
    expect(mapCss).not.toContain('.stackWrapper[data-faction-unit="mahact_infantry:2"]');
    expect(mapCss).not.toContain('.stackWrapper[data-faction-unit="sol_infantry:2"]');
  });

  it("renders each infantry II at rest with the halo attribute on its badge", () => {
    for (const [faction, owned] of [
      ["arborec", "arborec_infantry2"],
      ["mahact", "mahact_infantry2"],
      ["sol", "sol_infantry2"],
    ] as const) {
      const stack = {
        entityId: "gf",
        entityType: "unit",
        count: 2,
        faction,
        x: 100,
        y: 100,
      } as EntityStack;
      const data = {
        playerData: [{ faction, color: "green", unitsOwned: [owned] }],
      } as unknown as GameData;
      const client = new QueryClient({ defaultOptions: { queries: { enabled: false } } });
      const c = render(
        <QueryClientProvider client={client}>
          <GameDataContext.Provider value={data}>
            <UnitStack stack={stack} stackKey={`gf-${faction}`} colorAlias="green" />
          </GameDataContext.Provider>
        </QueryClientProvider>,
      ).container;
      const badge = c.querySelector<HTMLElement>(`[data-faction-unit="${faction}_infantry:2"]`);
      expect(badge).not.toBeNull();
      // The halo selector hangs on exactly this element's class.
      expect(badge?.classList.contains(unitStackCss.badgeContainer)).toBe(true);
    }
  });

  it("stops the new motion under reduced motion", () => {
    const blocks = battleCss.split("@media (prefers-reduced-motion: reduce)").slice(1);
    const last = blocks[blocks.length - 1];
    expect(last).toMatch(/\.infFx::before,\s*\.infFx::after\s*\{\s*animation: none;/);
    expect(last).toMatch(/\.infFx::before\s*\{\s*display: none;/);
  });
});
