import { render, screen } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { VolleyLayer, sdnOf, shotKind } from "./BattleVolley";
import type { Bolt, ShipView, Volley } from "./useBattleFx";

/**
 * T-0137 (rule U1 pilot): an L1Z1X dreadnought in the battle window is marked `data-sdn` with its
 * version, and its dice fly as red plasma battery bolts (`data-sdn` on beam, muzzle and impact,
 * never a missile). A plain dreadnought keeps the old mix of plasma and missiles.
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
        entryKey={`t-0137-${faction}`}
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  );
}

/** The battle-field ship that shows the unit called `name` (the roster icon is not a ship). */
function shipOf(name: string) {
  const ship = screen
    .getAllByRole("img", { name })
    .map((img) => img.closest("[data-ship-id]"))
    .find(Boolean);
  expect(ship).toBeTruthy();
  return ship!;
}

describe("Super Dreadnought in the battle window", () => {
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

  it("marks the L1Z1X dreadnought with its version and draws the hull hardware", () => {
    drawFleet("l1z1x", ["l1z1x_dreadnought2"], "red");
    const ship = shipOf("l1z1x dn");
    expect(ship.getAttribute("data-sdn")).toBe("2");
    expect(ship.querySelector("[data-hardware]")?.getAttribute("data-hardware")).toBe(
      "super-dreadnought-2",
    );
  });

  it("uses version I before Super Dreadnought II", () => {
    drawFleet("l1z1x", ["l1z1x_dreadnought"], "red");
    expect(shipOf("l1z1x dn").getAttribute("data-sdn")).toBe("1");
  });

  it("keeps another faction's dreadnought plain", () => {
    drawFleet("sol", ["dreadnought2"], "blu");
    const ship = shipOf("sol dn");
    expect(ship.hasAttribute("data-sdn")).toBe(false);
    expect(ship.querySelector("[data-hardware]")).toBeNull();
  });
});
