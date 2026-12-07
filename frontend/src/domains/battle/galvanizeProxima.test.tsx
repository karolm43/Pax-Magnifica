import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, render, renderHook } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleLogEntry, BattleSide, BattleUnit, BattleView } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { flareStandard, GALVANIZE_FACTION, galvanizeEmblem, rallyOf } from "./galvanizeFx";
import { LANCE_MS, LOCK_MS, ProximaVolley } from "./ProximaVolley";
import { PROXIMA_LABEL, proximaOf, useVolley, type Bolt, type ShipView, type Volley } from "./useBattleFx";

/**
 * T-0147: Galvanize (the white iron standard on galvanized units, flaring as they roll) and Proxima
 * Targeting VI (gold targeting lines from orbit, also onto the Bastion's own ground forces; galvanized
 * units' wards take the cancelled hits).
 */

const proximaCss = readFileSync(resolve(__dirname, "ProximaVolley.module.css"), "utf8");
const galvanizeCss = readFileSync(resolve(__dirname, "galvanizeFx.module.css"), "utf8");

const proximaEntry = (label: string, dice: number[], kept: number): BattleLogEntry =>
  ({
    round: 1,
    phase: "BOMBARDMENT",
    label,
    rolls: { bastion: [{ baseType: "", asyncId: "", name: label, hitsOn: 8, modifier: 0, dice, hits: kept }], sol: [] },
    hits: { bastion: kept, sol: 0 },
    losses: {},
    sustained: {},
    retreat: null,
  }) as BattleLogEntry;

describe("proximaOf - which log entry is a Proxima roll", () => {
  it("reads the roll at the opponent and the identical roll at the Bastion's own forces", () => {
    expect(proximaOf(proximaEntry(PROXIMA_LABEL, [9, 2, 8], 2))).toEqual({ own: false, cancelled: 0 });
    // Two dice hit (8, 10), one hit was kept: a galvanized unit cancelled the other.
    expect(proximaOf(proximaEntry(`${PROXIMA_LABEL} (own forces)`, [8, 10, 3], 1))).toEqual({
      own: true,
      cancelled: 1,
    });
  });

  it("is null for every other entry: Harrow, any bombardment, a combat round", () => {
    const harrow = { ...proximaEntry("Harrow", [9], 1) };
    expect(proximaOf(harrow)).toBeNull();
    expect(proximaOf({ ...proximaEntry(PROXIMA_LABEL, [9], 1), phase: "COMBAT" })).toBeNull();
    expect(proximaOf({ ...proximaEntry(PROXIMA_LABEL, [9], 1), label: undefined })).toBeNull();
  });

  it("reads the engine's target and cancelled hits, so a hit doubler does not hide the cancel", () => {
    // T-0156: one die hits, X-89 doubles it to 2, one galvanized unit cancels 1. The dice math
    // (rolled - kept) would say 0; the engine's fact says 1.
    const doubled = {
      ...proximaEntry(`${PROXIMA_LABEL} (own forces)`, [8, 3, 1], 1),
      target: "own" as const,
      cancelled: 1,
    };
    expect(proximaOf(doubled)).toEqual({ own: true, cancelled: 1 });
    // The engine's target wins over the label guess (the own roll's label may be absent).
    const unlabelled = {
      ...proximaEntry(PROXIMA_LABEL, [9], 1),
      target: "own" as const,
      cancelled: 0,
    };
    expect(proximaOf(unlabelled)).toEqual({ own: true, cancelled: 0 });
  });

  it("an old save's target player id is not an engine fact - the label still decides", () => {
    // Old saves held the target player id, which is truthy but says nothing about own/enemy.
    const own = {
      ...proximaEntry(`${PROXIMA_LABEL} (own forces)`, [8, 10, 3], 1),
      target: "p1",
      cancelled: null,
    };
    expect(proximaOf(own)).toEqual({ own: true, cancelled: 1 });
    const enemy = { ...proximaEntry(PROXIMA_LABEL, [9, 2, 8], 2), target: "p2" };
    expect(proximaOf(enemy)).toEqual({ own: false, cancelled: 0 });
  });
});

describe("useVolley - the roll at the Bastion's own forces follows the first one", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  const view = (log: BattleLogEntry[]): BattleView =>
    ({ attacker: { faction: "bastion" }, defender: { faction: "sol" }, round: 1, log, sideRolls: {} }) as unknown as BattleView;

  it("marks both volleys as Proxima and plays the own-forces roll after the first", () => {
    const { result, rerender } = renderHook(({ v }) => useVolley(v), { initialProps: { v: view([]) } });
    rerender({
      v: view([
        proximaEntry(PROXIMA_LABEL, [9, 2, 8], 2),
        proximaEntry(`${PROXIMA_LABEL} (own forces)`, [8, 1, 1], 0),
      ]),
    });
    expect(result.current).toHaveLength(1);
    expect(result.current[0].proxima).toEqual({ own: false, cancelled: 0 });
    act(() => {
      vi.advanceTimersByTime(6000);
    });
    const own = result.current.find((v) => v.proxima?.own);
    expect(own?.proxima).toEqual({ own: true, cancelled: 1 });
  });
});

const bolt = (n: number, hit: boolean): Bolt => ({
  id: `v1-left-${n}`,
  from: "left",
  hit,
  baseType: "",
  shot: n,
  delayMs: 1000 + n * 150,
});

function drawProxima(own: boolean, cancelled: number, galvanized: boolean) {
  const volley: Volley = {
    id: 1,
    phase: "BOMBARDMENT",
    bolts: [bolt(0, true), bolt(1, true), bolt(2, false)],
    rolls: { left: [], right: [] },
    diceMs: 0,
    proxima: { own, cancelled },
  };
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref}>
          <div data-ship-side="left" data-ship-base="infantry" data-own="" data-galvanized={galvanized || undefined} />
          <div data-ship-side="right" data-ship-base="infantry" data-foe="" />
        </div>
        {ready && <ProximaVolley volley={volley} fieldRef={ref} />}
      </div>
    );
  }
  return render(<Harness />).container;
}

describe("ProximaVolley", () => {
  it("one targeting line, crescent reticle and lance per die", () => {
    const layer = drawProxima(false, 0, false).querySelector("[data-proxima]")!;
    expect(layer.getAttribute("data-proxima")).toBe("foe");
    expect(layer.querySelectorAll("[data-outcome]").length).toBeGreaterThanOrEqual(3);
    expect(layer.querySelectorAll('[data-outcome="ward"]')).toHaveLength(0);
  });

  it("each cancelled hit ends on a galvanized unit's ward; misses stay misses", () => {
    const layer = drawProxima(true, 1, true).querySelector("[data-proxima]")!;
    expect(layer.getAttribute("data-proxima")).toBe("own");
    const outcomes = [...layer.querySelectorAll(":scope > [data-outcome]")].map((el) => el.getAttribute("data-outcome"));
    expect(outcomes).toEqual(["ward", "hit", "miss"]);
  });

  it("no galvanized unit present: no ward, whatever the log says", () => {
    const layer = drawProxima(true, 1, false).querySelector("[data-proxima]")!;
    expect(layer.querySelectorAll('[data-outcome="ward"]')).toHaveLength(0);
  });

  it("the line locks before its lance falls, and the layer goes under reduced motion", () => {
    expect(LOCK_MS).toBeGreaterThan(LANCE_MS);
    expect(proximaCss).toMatch(/prefers-reduced-motion: reduce\)\s*\{\s*\.layer\s*\{\s*display: none/);
  });
});

const row = (galvanized: number): BattleUnit =>
  ({
    baseType: "infantry",
    asyncId: "gf",
    name: "Infantry",
    count: 1,
    damaged: 0,
    galvanized,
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

function drawFleet(galvanized: boolean, kind: "ground" | "space" = "ground") {
  const ground = kind === "ground";
  const unit = ground
    ? row(galvanized ? 1 : 0)
    : ({ ...row(galvanized ? 1 : 0), baseType: "cruiser", asyncId: "ca", name: "Cruiser" } as BattleUnit);
  const data = { playerData: [{ faction: "bastion", color: "yellow", unitsOwned: [] }] } as unknown as GameData;
  const side: BattleSide = { faction: "bastion", playerId: "bastion", role: "defender", units: [unit], unitCount: 1, totalDice: 1, expectedHits: 0.3, hp: 1 };
  const view: ShipView = {
    ship: { id: `${unit.asyncId}-0`, baseType: unit.baseType, asyncId: unit.asyncId, name: unit.name, damaged: false, canSustain: false, unit, galvanized },
    dying: false,
    dieDelay: 0,
    leaving: false,
    justSustained: false,
  };
  return render(
    <GameDataContext.Provider value={data}>
      <BattleFleet
        side={side}
        views={[view]}
        align="right"
        name="Bastion"
        colorAlias="yellow"
        maxHp={1}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0147-${kind}-${galvanized}`}
        kind={kind}
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("Galvanize in the battle window", () => {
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

  it("a galvanized unit carries the white iron standard; a plain one does not", () => {
    const galvanized = drawFleet(true);
    expect(galvanized.querySelector("[data-galvanized]")).not.toBeNull();
    expect(galvanized.querySelectorAll("[data-galv-standard]")).toHaveLength(1);
    const plain = drawFleet(false);
    expect(plain.querySelector("[data-galvanized]")).toBeNull();
    expect(plain.querySelector("[data-galv-standard]")).toBeNull();
  });

  it("T-0155: a galvanized ship in space combat carries the standard too", () => {
    const ship = drawFleet(true, "space");
    expect(ship.querySelector('[data-galvanized][data-ship-base="cruiser"]')).not.toBeNull();
    expect(ship.querySelectorAll("[data-galv-standard]")).toHaveLength(1);
    expect(drawFleet(false, "space").querySelector("[data-galv-standard]")).toBeNull();
  });

  it("T-0155: the standard reads at battle size - it rises over the sprite, clear of the HP pips", () => {
    // Height ~ one slot (clamped), pennant half a slot wide; anchored above the pips row.
    expect(galvanizeCss).toMatch(/--gs: clamp\(52px, var\(--slot, 60px\), 130px\)/);
    expect(galvanizeCss).toMatch(/height: calc\(var\(--gs\) \* 0\.95\)/);
    expect(galvanizeCss).toMatch(/width: calc\(var\(--gs\) \* 0\.58\)/);
    expect(galvanizeCss).toMatch(/bottom: 30%/);
  });

  it("T-0155 follow-up: the pennant carries the Last Bastion emblem, swaying with the cloth, never mirrored", () => {
    // The owner of the ability: te_abilities.json "galvanize" -> faction "bastion".
    expect(GALVANIZE_FACTION).toBe("bastion");
    expect(galvanizeEmblem()).toMatch(/^url\(".*\/factions\/bastion\.png"\)$/);
    const fleet = drawFleet(true);
    const emblem = fleet.querySelector<HTMLElement>("[data-galv-standard] [data-galv-emblem]");
    expect(emblem).not.toBeNull();
    expect(emblem!.style.getPropertyValue("--galv-emblem")).toBe(galvanizeEmblem());
    expect(drawFleet(false).querySelector("[data-galv-emblem]")).toBeNull();
    // Shares the pennant's box and sway; the image is counter-scaled by --dir and sits before the notch.
    expect(galvanizeCss).toMatch(/\.standard::after,\s*\.emblem\s*\{[^}]*animation: galvSway 5\.6s/);
    expect(galvanizeCss).toMatch(/\.emblem::after\s*\{[^}]*background: var\(--galv-emblem\)[^}]*transform: scaleX\(var\(--dir, 1\)\)/);
    expect(galvanizeCss).toMatch(/@media \(prefers-reduced-motion: reduce\)[\s\S]*\.emblem\s*\{\s*animation: none/);
  });

  it("T-0155: the flare is skipped under reduced motion", () => {
    const unit = document.createElement("div");
    const standard = document.createElement("span");
    standard.setAttribute("data-galv-standard", "");
    unit.append(standard);
    const animate = vi.fn();
    (standard as unknown as { animate: unknown }).animate = animate;
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("reduce") }));
    flareStandard(unit, 0);
    expect(animate).not.toHaveBeenCalled();
    vi.stubGlobal("matchMedia", () => ({ matches: false }));
    flareStandard(unit, 0);
    expect(animate).toHaveBeenCalledTimes(1);
  });

  it("the standard flares for the galvanized units whose type fires, when their side opens fire", () => {
    const field = document.createElement("div");
    field.innerHTML = `
      <div data-ship-side="left" data-ship-base="cruiser" data-galvanized="true" id="a"></div>
      <div data-ship-side="left" data-ship-base="cruiser" id="b"></div>
      <div data-ship-side="left" data-ship-base="carrier" data-galvanized="true" id="c"></div>
      <div data-ship-side="right" data-ship-base="cruiser" data-galvanized="true" id="d"></div>`;
    const volley: Volley = {
      id: 7,
      phase: "COMBAT",
      bolts: [
        { id: "1", from: "left", hit: true, baseType: "cruiser", shot: 0, delayMs: 900 },
        { id: "2", from: "left", hit: false, baseType: "cruiser", shot: 1, delayMs: 700 },
      ],
      rolls: { left: [], right: [] },
      diceMs: 0,
    };
    expect(rallyOf(volley, field).map((r) => [r.unit.id, r.delayMs])).toEqual([["a", 700]]);
    // A Proxima roll is the tech's own BOMBARDMENT, not a unit's roll.
    expect(rallyOf({ ...volley, proxima: { own: false, cancelled: 0 } }, field)).toEqual([]);
  });

  it("the pennant's sway stops under reduced motion", () => {
    expect(galvanizeCss).toMatch(/prefers-reduced-motion: reduce\)\s*\{\s*\.standard::after\s*\{\s*animation: none/);
  });
});
