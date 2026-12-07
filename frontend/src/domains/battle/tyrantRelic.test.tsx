/**
 * Tyrant's Lament in the battle window (T-0177): the ship carries `data-relic` and every die it
 * rolls is the `tyrant` shot kind - combat and Anti-Fighter Barrage alike. The round itself, its
 * broadside and the entrance are tested in `tyrantArrival.test.tsx` (T-0179).
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import { shotKind } from "./BattleVolley";
import { tyrantDeath } from "./deaths/TyrantDeath";
import type { ShipView } from "./useBattleFx";

const row = (baseType: string, asyncId: string): BattleUnit =>
  ({
    baseType,
    asyncId,
    name: baseType,
    count: 1,
    damaged: 0,
    hitsOn: 5,
    baseHitsOn: 5,
    modifier: 0,
    dicePerUnit: 1,
    totalDice: 1,
    expectedHits: 0.6,
    sustain: false,
    sustainable: 0,
    afbHitsOn: null,
    afbDice: 0,
  }) as BattleUnit;

function viewOf(unit: BattleUnit, id: string, dying = false): ShipView {
  return {
    ship: { id, baseType: unit.baseType, asyncId: unit.asyncId, name: unit.name, damaged: false, canSustain: false, unit },
    dying,
    dieDelay: 0,
    leaving: false,
    justSustained: false,
  };
}

function draw(units: BattleUnit[], dying = false) {
  const side: BattleSide = {
    faction: "letnev",
    playerId: "letnev",
    role: "defender",
    units,
    unitCount: units.length,
    totalDice: units.length,
    expectedHits: 0.6,
    hp: units.length,
  };
  const data = { playerData: [{ faction: "letnev", color: "black", unitsOwned: ["tyrantslament"] }] } as unknown as GameData;
  return render(
    <GameDataContext.Provider value={data}>
      <BattleFleet
        side={side}
        views={units.map((unit) => viewOf(unit, `${unit.baseType}-0`, dying))}
        align="right"
        name="letnev"
        colorAlias="blk"
        maxHp={units.length}
        isWinner={false}
        skipEntry
        retreat={null}
        assigning={false}
        marks={{}}
        onToggle={() => {}}
        entryKey="t-0177-relic"
        kind="space"
        flight={null}
        hold={false}
      />
    </GameDataContext.Provider>,
  ).container;
}

describe("Tyrant's Lament in the battle window (T-0177)", () => {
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

  it("marks the relic ship with data-relic and leaves the other ships alone", () => {
    const tyrant = row("tyrantslament", "tyrantslament");
    const dreadnought = row("dreadnought", "dn");
    const c = draw([tyrant, dreadnought]);
    const relicShip = c.querySelector<HTMLElement>("[data-ship-id='tyrantslament-0']")!;
    expect(relicShip.dataset.relic).toBe("tyrantslament");
    expect(c.querySelector<HTMLElement>("[data-ship-id='dreadnought-0']")!.dataset.relic).toBeUndefined();
  });

  it("dies with its own tyrant death (T-0180), not the shared fireball and smoke", () => {
    const c = draw([row("tyrantslament", "tyrantslament")], true);
    const relicShip = c.querySelector<HTMLElement>("[data-ship-id='tyrantslament-0']")!;
    expect(relicShip.dataset.death).toBe("tyrant");
    expect(relicShip.className).toContain(tyrantDeath.shipClass);
    expect(c.querySelector("[data-heavy-death='tyrant']")).not.toBeNull();
    expect(c.querySelector("[data-ty-rift]")).not.toBeNull();
    expect(c.querySelector("[data-ty-course]")).not.toBeNull();
    expect(relicShip.innerHTML).not.toMatch(/explosion|deathSmoke/);
  });
});

describe("Tyrant's Lament shot kind (T-0177)", () => {
  it("every die it rolls is the tyrant kind, AFB included", () => {
    for (const n of [0, 1, 3]) {
      expect(shotKind({ afb: false, sun: false, relic: "tyrantslament" }, n)).toBe("tyrant");
    }
    expect(shotKind({ afb: true, sun: false, relic: "tyrantslament" }, 0)).toBe("tyrant");
  });

  it("no other unit gets it - the default round is unchanged", () => {
    expect(shotKind({ afb: false, sun: false }, 0)).toBe("laser");
    expect(shotKind({ afb: false, sun: false }, 1)).toBe("plasma");
    expect(shotKind({ afb: false, sun: false, relic: "plenaryorbital" }, 1)).toBe("plasma");
    expect(shotKind({ afb: false, sun: false, exo: "2" }, 1)).toBe("plasma");
  });
});
