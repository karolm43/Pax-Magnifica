import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { destroyerLookOf, infantryLookOf, resolveFactionUnit } from "@/shared/ui/Unit/factionUnit";
import { battleScaleOf, engineLengthFactor } from "@/shared/ui/Unit/engines";
import { FlightEngines } from "@/domains/map/components/UnitStack/FlightEngines";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { VolleyLayer, destroyerOrigin, shotKind } from "./BattleVolley";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const battleCss = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");
const mapCss = readFileSync(resolve(__dirname, "../map/components/UnitStack.module.css"), "utf8");
const flightCss = readFileSync(
  resolve(__dirname, "../map/components/UnitStack/FlightEngines.module.css"),
  "utf8",
);

/**
 * T-0142 (rule U1, motion only): Strike Wing Alpha (Argent), Exile (Crimson) and Linkship (Ral
 * Nel), version I and II, each get their own engines, shot, entrance and II aura.
 */

const LOOKS = [
  { faction: "argent", look: "swa" },
  { faction: "crimson", look: "exile" },
  { faction: "ralnel", look: "link" },
] as const;

describe("faction destroyers resolve I vs II", () => {
  it.each(LOOKS)("$faction: I without the upgrade, II with it", ({ faction, look }) => {
    const one = resolveFactionUnit("dd", faction, { unitsOwned: [`${faction}_destroyer`] });
    const two = resolveFactionUnit("dd", faction, { unitsOwned: [`${faction}_destroyer2`] });
    expect(destroyerLookOf(one)).toBe(`${look}:1`);
    expect(destroyerLookOf(two)).toBe(`${look}:2`);
    expect(battleScaleOf(two)).toBeGreaterThan(battleScaleOf(one));
  });

  it("gives each a different drive: Exile baffled (shorter), Linkship longest", () => {
    const len = (f: string) => engineLengthFactor(resolveFactionUnit("dd", f, { unitsOwned: [`${f}_destroyer`] }));
    expect(len("crimson")).toBeLessThan(1);
    expect(len("ralnel")).toBeGreaterThan(len("argent"));
  });

  it("leaves plain destroyers and other faction units without a look", () => {
    expect(destroyerLookOf(resolveFactionUnit("dd", "letnev", { unitsOwned: ["destroyer"] }))).toBeNull();
    expect(destroyerLookOf(resolveFactionUnit("gf", "sol", { unitsOwned: ["sol_infantry"] }))).toBeNull();
    expect(infantryLookOf(resolveFactionUnit("dd", "argent", { unitsOwned: ["argent_destroyer"] }))).toBeNull();
  });
});

const bolt = (n: number): Bolt => ({
  id: `v1-left-${n}`,
  from: "left",
  hit: true,
  baseType: "destroyer",
  shot: n,
  delayMs: 100 + n * 50,
});

function drawVolley(dd: string | undefined) {
  const volley: Volley = {
    id: 1,
    phase: "COMBAT",
    bolts: [bolt(0), bolt(1), bolt(2), bolt(3)],
    rolls: { left: [], right: [] },
    diceMs: 0,
  };
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref} data-field>
          <div data-formation="left" />
          <div data-formation="right" />
          <div data-ship-side="left" data-ship-base="destroyer" data-base="dd" data-dd={dd} />
          <div data-ship-side="right" data-ship-base="destroyer" data-base="dd" />
        </div>
        {ready && <VolleyLayer volley={volley} fieldRef={ref} ground={false} flight={null} />}
      </div>
    );
  }
  return render(<Harness />).container;
}

describe("faction destroyer salvo", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  afterEach(() => vi.restoreAllMocks());

  it("tags beam, muzzle and impact with the look; a plain destroyer gets none", () => {
    const field = drawVolley("exile:1");
    expect(field.querySelectorAll('[data-kind="plasma"][data-dd="exile:1"]')).toHaveLength(4);
    // 4 beams + 4 muzzles + 4 impacts (the shooter excluded).
    expect(field.querySelectorAll('[data-dd="exile:1"]:not([data-ship-side])')).toHaveLength(12);
    expect(drawVolley(undefined).querySelector("[data-dd]")).toBeNull();
  });

  it("II fires every second shot off the hull; I never", () => {
    const relays = (dd: string) => drawVolley(dd).querySelectorAll("[data-relay]").length;
    for (const look of ["swa", "exile", "link"]) {
      expect(relays(`${look}:2`)).toBe(2);
      expect(relays(`${look}:1`)).toBe(0);
    }
  });

  it("every die is the unit's own round (never the generic laser)", () => {
    expect(shotKind({ afb: false, sun: false, dd: "link:1" }, 0)).toBe("plasma");
    expect(shotKind({ afb: true, sun: false, dd: "swa:2" }, 0)).toBe("flak");
  });

  it("puts the wingman ahead and beside, the Exile breach near the target, the Linkship battery behind", () => {
    const from = { x: 0, y: 0 };
    const to = { x: 400, y: 0 };
    expect(destroyerOrigin(from, to, 60, 0, "swa:2").relay).toBe(false);
    expect(destroyerOrigin(from, to, 60, 1, "swa:1").relay).toBe(false);
    const wing = destroyerOrigin(from, to, 60, 1, "swa:2");
    expect(wing.x).toBeCloseTo(27);
    expect(Math.abs(wing.y)).toBeCloseTo(48);
    const breach = destroyerOrigin(from, to, 60, 1, "exile:2");
    expect(breach.x).toBeGreaterThan(200);
    const battery = destroyerOrigin(from, to, 60, 3, "link:2");
    expect(battery.x).toBeCloseTo(-90);
    expect(Math.sign(destroyerOrigin(from, to, 60, 1, "link:2").y)).toBe(-Math.sign(battery.y));
  });
});

const ddUnit = (): BattleUnit =>
  ({
    baseType: "destroyer",
    asyncId: "dd",
    name: "Destroyer",
    count: 1,
    damaged: 0,
    hitsOn: 8,
    baseHitsOn: 8,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: 1,
    expectedHits: 0.3,
    sustain: false,
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

const view = (): ShipView => ({
  ship: { id: "destroyer-0", baseType: "destroyer", asyncId: "dd", name: "Destroyer", damaged: false, canSustain: false, unit: ddUnit() },
  dying: false,
  dieDelay: 0,
  leaving: false,
  justSustained: false,
});

function drawFleet(faction: string, unitsOwned: string[]) {
  const data = { playerData: [{ faction, color: "red", unitsOwned }] } as unknown as GameData;
  const side: BattleSide = { faction, playerId: faction, role: "attacker", units: [ddUnit()], unitCount: 1, totalDice: 1, expectedHits: 0.3, hp: 1 };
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
        entryKey={`t-0142-${faction}-${unitsOwned.join()}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("faction destroyers in the battle window and the map flight", () => {
  beforeEach(() => {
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

  it.each(LOOKS)("$faction destroyer carries its look and its fx span, I and II", ({ faction, look }) => {
    for (const [owned, level] of [[`${faction}_destroyer`, 1], [`${faction}_destroyer2`, 2]] as const) {
      const c = drawFleet(faction, [owned]);
      const ship = c.querySelector("[data-ship-id]") as HTMLElement;
      expect(ship.getAttribute("data-dd")).toBe(`${look}:${level}`);
      expect(c.querySelector(`[data-dd-fx="${look}:${level}"]`)).not.toBeNull();
      expect(ship.style.getPropertyValue("--sdn-scale")).toBe(level === 2 ? "1.1" : "1.04");
    }
  });

  it("a plain destroyer has neither", () => {
    const c = drawFleet("letnev", ["destroyer"]);
    expect(c.querySelector("[data-dd]")).toBeNull();
    expect(c.querySelector("[data-dd-fx]")).toBeNull();
  });

  it("the flight engines carry the look and a launch accent only for these units", () => {
    const fly = (f: string, owned: string) =>
      render(
        <FlightEngines unitType="dd" colorAlias="red" x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("dd", f, { unitsOwned: [owned] })} />,
      ).container;
    const c = fly("ralnel", "ralnel_destroyer2");
    expect(c.querySelector('[data-dd="link:2"]')).not.toBeNull();
    expect(c.querySelector("[data-sdn-ignite]")).not.toBeNull();
    const plain = fly("letnev", "destroyer");
    expect(plain.querySelector("[data-dd]")).toBeNull();
    expect(plain.querySelector("[data-sdn-ignite]")).toBeNull();
  });

  it("the Exile's baffled drive is the shortest destroyer flame, shorter still on II", () => {
    // T-0219: engines.ts `crimson_destroyer` (0.6 / 0.45) pinned through the drawn flame, not the
    // table. The nozzle's height is the destroyer's own (5 px * 2); its width is the flame length.
    const flameWidth = (faction: string, owned: string) => {
      const c = render(
        <FlightEngines unitType="dd" colorAlias="red" x={0} y={0} zIndex={1} factionUnit={resolveFactionUnit("dd", faction, { unitsOwned: [owned] })} />,
      ).container;
      const engines = c.firstElementChild as HTMLElement;
      const nozzle = Array.from(engines.children).find(
        (child) => (child as HTMLElement).style.height === "10px",
      ) as HTMLElement | undefined;
      expect(nozzle).toBeDefined();
      return parseFloat(nozzle?.style.width ?? "");
    };
    const plain = flameWidth("letnev", "destroyer");
    const one = flameWidth("crimson", "crimson_destroyer");
    const two = flameWidth("crimson", "crimson_destroyer2");
    // "baffled exhaust ports" (cardLore.ts): both versions burn shorter than a plain destroyer,
    // and II is shorter than I - the only destroyer whose drive shrinks with the upgrade.
    expect(one / plain).toBeCloseTo(0.6);
    expect(two / plain).toBeCloseTo(0.45);
    expect(two).toBeLessThan(one);
  });
});

describe("faction destroyer CSS", () => {
  it("has engines, a shot, an entrance and a II aura per look, flight and map halos", () => {
    for (const look of ["swa", "exile", "link"]) {
      expect(battleCss).toContain(`.ship[data-dd^="${look}"]:not([data-damaged]) .engine`);
      expect(battleCss).toContain(`.beam[data-dd^="${look}"] .beamCore`);
      expect(battleCss).toContain(`.muzzle[data-relay][data-dd="${look}:2"]`);
      expect(battleCss).toContain(`.ddFx[data-dd-fx^="${look}"]::before`);
      expect(flightCss).toContain(`.engines[data-dd^="${look}"] .flame`);
    }
    expect(battleCss).toContain('.ddFx[data-dd-fx="swa:2"]::after');
    expect(battleCss).toContain('.ship[data-dd="exile:2"]:not([data-dying]) .shipSprite');
    expect(battleCss).toContain('.ddFx[data-dd-fx="link:2"]::after');
    for (const id of ["argent", "crimson", "ralnel"]) {
      expect(mapCss).toContain(`[data-faction-unit="${id}_destroyer:2"]`);
      expect(mapCss).not.toContain(`[data-faction-unit="${id}_destroyer:1"]`);
    }
  });

  it("stops the new motion under reduced motion", () => {
    const blocks = battleCss.split("@media (prefers-reduced-motion: reduce)").slice(1);
    const last = blocks[blocks.length - 1];
    expect(last).toMatch(/\.ddFx::before,\s*\.ddFx::after,\s*\.ship\[data-dd\] \.shipSprite :global\(\.unit-sprite\)\s*\{\s*animation: none;/);
    expect(last).toMatch(/\.ddFx::before\s*\{\s*display: none;/);
    expect(flightCss).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.engines,/);
  });
});
