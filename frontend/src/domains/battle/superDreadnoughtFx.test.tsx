import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { ENGINES, FACTION_MOTION } from "@/shared/ui/Unit/engines";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { VolleyLayer, relayOrigin, sdnOf, shotKind } from "./BattleVolley";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const battleCss = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");

/**
 * T-0137 (rule U1 pilot): an L1Z1X dreadnought in the battle window is marked `data-sdn` with its
 * version, and its dice fly as red plasma battery bolts (`data-sdn` on beam, muzzle and impact,
 * never a missile). A plain dreadnought keeps the old mix of plasma and missiles.
 * T-0138 (rule U1 "Final how": motion only): longer red engines per version, II's optical array
 * glow, and an entrance sweep when the fleet arrives (II twice); the sprite stays plain. Only for
 * the Super Dreadnought, and stopped under reduced motion.
 */

const bolt = (n: number): Bolt => ({
  id: `v1-left-${n}`,
  from: "left",
  hit: true,
  baseType: "dreadnought",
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

function drawVolley(sdn: string | undefined) {
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref} data-field>
          <div data-formation="left" />
          <div data-formation="right" />
          <div data-ship-side="left" data-ship-base="dreadnought" data-base="dn" data-sdn={sdn} />
          <div data-ship-side="right" data-ship-base="cruiser" data-base="ca" />
        </div>
        {ready && (
          <VolleyLayer volley={volley([bolt(0), bolt(1), bolt(2)])} fieldRef={ref} ground={false} flight={null} />
        )}
      </div>
    );
  }
  return render(<Harness />).container;
}

describe("Super Dreadnought salvo", () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  afterEach(() => vi.restoreAllMocks());

  it("fires plasma battery bolts tagged with the version, never missiles", () => {
    for (const level of ["1", "2"]) {
      const field = drawVolley(level);
      const beams = [...field.querySelectorAll("[data-kind]")];
      expect(beams).toHaveLength(3);
      expect(beams.every((b) => b.getAttribute("data-kind") === "plasma")).toBe(true);
      expect(beams.every((b) => b.getAttribute("data-sdn") === level)).toBe(true);
      expect(field.querySelectorAll(`[data-sdn="${level}"]`).length).toBeGreaterThan(3);
    }
  });

  it("leaves a plain dreadnought with its missile on the odd die", () => {
    const field = drawVolley(undefined);
    const kinds = [...field.querySelectorAll("[data-kind]")].map((b) => b.getAttribute("data-kind"));
    expect(kinds).toContain("missile");
    expect(field.querySelector("[data-sdn]")).toBeNull();
  });

  it("II fires every second bolt from a relay eye beside the hull; I only from the hull", () => {
    for (const level of ["1", "2"]) {
      const field = drawVolley(level);
      const relays = field.querySelectorAll("[data-relay]");
      // bolts 0, 1, 2: only bolt 1 is a relay shot on II.
      expect(relays).toHaveLength(level === "2" ? 1 : 0);
    }
  });

  it("puts the relay point off the hull, on alternating flanks, a little behind", () => {
    const from = { x: 0, y: 0 };
    const to = { x: 100, y: 0 };
    expect(relayOrigin(from, to, 60, 0, "2")).toEqual({ x: 0, y: 0, relay: false });
    expect(relayOrigin(from, to, 60, 1, "1")).toEqual({ x: 0, y: 0, relay: false });
    const a = relayOrigin(from, to, 60, 1, "2");
    const b = relayOrigin(from, to, 60, 3, "2");
    expect(a.relay).toBe(true);
    expect(Math.abs(a.y)).toBeCloseTo(51);
    expect(Math.sign(a.y)).toBe(-Math.sign(b.y));
    expect(a.x).toBeLessThan(0);
  });

  it("reads the level from the ship and maps it to plasma", () => {
    const el = document.createElement("div");
    expect(sdnOf(el)).toBeUndefined();
    el.setAttribute("data-sdn", "2");
    expect(sdnOf(el)).toBe("2");
    expect(shotKind({ afb: false, sun: false, sdn: "1" }, 0)).toBe("plasma");
    expect(shotKind({ afb: false, sun: false }, 0)).toBe("laser");
  });
});

const dnUnit = (count: number): BattleUnit =>
  ({
    baseType: "dreadnought",
    asyncId: "dn",
    name: "Dreadnought",
    count,
    damaged: 0,
    hitsOn: 5,
    baseHitsOn: 5,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: count,
    expectedHits: 0.6,
    sustain: true,
    sustainable: count,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function side(faction: string): BattleSide {
  return {
    faction,
    playerId: faction,
    role: "attacker",
    units: [dnUnit(1)],
    unitCount: 1,
    totalDice: 1,
    expectedHits: 0.6,
    hp: 2,
  };
}

function view(): ShipView {
  return {
    ship: {
      id: "dreadnought-0",
      baseType: "dreadnought",
      asyncId: "dn",
      name: "Dreadnought",
      damaged: false,
      canSustain: true,
      unit: dnUnit(1),
    },
    dying: false,
    dieDelay: 0,
    leaving: false,
    justSustained: false,
  };
}

function drawFleet(faction: string, unitsOwned: string[], colorAlias: string) {
  const data = { playerData: [{ faction, color: colorAlias, unitsOwned }] } as unknown as GameData;
  return render(
    <GameDataContext.Provider value={data}>
      <BattleFleet
        side={side(faction)}
        views={[view()]}
        align="left"
        name={faction}
        colorAlias={colorAlias}
        maxHp={2}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey={`t-0138-${faction}-${unitsOwned.join()}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  );
}

/** Flame length factor (`--el`) of the ship's engines. */
const engineLengthOf = (ship: Element) =>
  Number((ship.querySelector("[style*='--el']") as HTMLElement).style.getPropertyValue("--el"));

/** The battle-field ship that shows the unit called `name` (the roster icon is not a ship). */
function shipOf(name: string) {
  const ship = screen
    .getAllByRole("img", { name })
    .map((img) => img.closest("[data-ship-id]"))
    .find(Boolean);
  expect(ship).toBeTruthy();
  return ship!;
}

/** Rules of the reduced-motion blocks of the battle stylesheet. */
const reducedMotionCss = () =>
  [...battleCss.matchAll(/@media \(prefers-reduced-motion: reduce\) \{([\s\S]*?)\n\}/g)]
    .map((m) => m[1])
    .join("\n");

describe("Super Dreadnought motion in the battle window", () => {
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

  it("II: version mark, longer engines, bow glow and a double entrance sweep; plain sprite", () => {
    drawFleet("l1z1x", ["l1z1x_dreadnought2"], "red");
    const ship = shipOf("l1z1x dn");
    expect(ship.getAttribute("data-sdn")).toBe("2");
    expect(ship.getAttribute("data-faction-unit")).toBe("l1z1x_dreadnought:2");
    expect(engineLengthOf(ship)).toBeCloseTo(ENGINES.dn.length * FACTION_MOTION.l1z1x_dreadnought.engine[2]);
    expect(ship.querySelector("[data-sdn-array]")).not.toBeNull();
    expect(ship.querySelector("[data-sdn-aura]")).not.toBeNull();
    expect(ship.querySelectorAll("[data-sweep]")).toHaveLength(2);
    expect((ship as HTMLElement).style.getPropertyValue("--sdn-scale")).toBe(
      String(FACTION_MOTION.l1z1x_dreadnought.battleScale[2]),
    );
    expect(screen.getAllByRole("img", { name: "l1z1x dn" }).every((s) => s.childElementCount === 0)).toBe(true);
  });

  it("I: shorter engines than II, one sweep, no glow", () => {
    drawFleet("l1z1x", ["l1z1x_dreadnought"], "red");
    const ship = shipOf("l1z1x dn");
    expect(ship.getAttribute("data-sdn")).toBe("1");
    expect(engineLengthOf(ship)).toBeCloseTo(ENGINES.dn.length * FACTION_MOTION.l1z1x_dreadnought.engine[1]);
    expect(ship.querySelectorAll("[data-sweep]")).toHaveLength(1);
    expect(ship.querySelector("[data-sdn-array], [data-sdn-aura]")).toBeNull();
    const scale = FACTION_MOTION.l1z1x_dreadnought.battleScale;
    expect((ship as HTMLElement).style.getPropertyValue("--sdn-scale")).toBe(String(scale[1]));
    expect(scale[2]).toBeGreaterThan(scale[1]);
    expect(scale[1]).toBeGreaterThan(1);
  });

  it("keeps another faction's dreadnought plain", () => {
    drawFleet("sol", ["dreadnought2"], "blu");
    const ship = shipOf("sol dn");
    expect(ship.hasAttribute("data-sdn")).toBe(false);
    expect(ship.hasAttribute("data-faction-unit")).toBe(false);
    expect(engineLengthOf(ship)).toBe(ENGINES.dn.length);
    expect(ship.querySelector("[data-sweep], [data-sdn-array], [data-sdn-aura]")).toBeNull();
    expect((ship as HTMLElement).style.getPropertyValue("--sdn-scale")).toBe("");
  });

  it("scales only the battle-field hull, not the battle unit table", () => {
    // The size step is a CSS rule on the ship's sprite inside `.shipSprite`; the roster draws <Unit> elsewhere.
    expect(battleCss).toMatch(/\.ship\[data-sdn\] \.shipSprite :global\(\.unit-sprite\) \{\s*scale: var\(--sdn-scale, 1\);/);
  });

  it("plays the entrance only while the fleet arrives, in under a second", () => {
    expect(battleCss).toMatch(
      /\.formation:not\(\[data-entered\]\) \.sdnArrive \{\s*animation: sdnSweep 0\.62s/,
    );
    expect(battleCss).toMatch(
      /\.formation:not\(\[data-entered\]\) \.ship\[data-sdn\]:not\(\[data-damaged\]\) \.engine \{\s*animation: sdnIgnite 0\.65s/,
    );
    // Last piece (ignition) starts 0.15 s after the first sweep and lasts 0.65 s: 0.8 s in all.
    expect(battleCss).toMatch(/\.sdnArrive \{[^}]*opacity: 0;/);
  });

  it("stops the engine flicker, the glow and the entrance under reduced motion", () => {
    expect(battleCss).toMatch(/\.ship\[data-sdn\]:not\(\[data-damaged\]\) \.engine \{[^}]*animation: sdnEngineFlicker/);
    expect(battleCss).toMatch(/\.sdnArray \{[^}]*animation: sdnArrayGlow/);
    expect(reducedMotionCss()).toMatch(
      /\.engine,\s*\.sdnArray,\s*\.sdnArrive,\s*\.sdnAura,[\s\S]*animation: none/,
    );
    // The relay eye lives in the volley layer, which reduced motion hides as a whole.
    expect(reducedMotionCss()).toMatch(/\.volleyLayer \{\s*display: none;/);
  });
});
