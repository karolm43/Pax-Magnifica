import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { units } from "@/entities/data/units";
import { GameDataContext } from "@/state/GameContextProvider";
import type { GameData } from "@/entities/game/types";
import { Unit } from "@/shared/ui/Unit";
import { resolveUnitHardware, superDreadnoughtLevel } from "./unitHardware";
import hardwareCss from "./unitHardware.css?raw";

/**
 * T-0137 (rule U1 pilot): the L1Z1X dreadnought carries Super Dreadnought hull hardware, I or II by
 * the owner's owned units (`unitsOwned`, II once `sdn2` is researched); every other dreadnought and
 * every other L1Z1X unit stays plain.
 */

const byId = (id: string) => units.find((u) => u.id === id);

function inGame(players: { faction: string; unitsOwned: string[] }[], node: React.ReactNode) {
  const data = { playerData: players } as unknown as GameData;
  return render(<GameDataContext.Provider value={data}>{node}</GameDataContext.Provider>);
}

/** The hardware layer drawn on the unit called `name` (null = plain unit). */
function hardwareOf(name: string): string | null {
  const unit = screen.getByRole("img", { name });
  // The <Unit> wrapper holds the sprite and every layer drawn on it.
  return unit.parentElement!.querySelector("[data-hardware]")?.getAttribute("data-hardware") ?? null;
}

describe("superDreadnoughtLevel", () => {
  it("reads I and II from the unit data, generic dreadnoughts get nothing", () => {
    expect(superDreadnoughtLevel(byId("l1z1x_dreadnought"))).toBe(1);
    expect(superDreadnoughtLevel(byId("l1z1x_dreadnought2"))).toBe(2);
    expect(superDreadnoughtLevel(byId("dreadnought"))).toBeNull();
    expect(superDreadnoughtLevel(byId("dreadnought2"))).toBeNull();
    expect(superDreadnoughtLevel(undefined)).toBeNull();
  });
});

describe("resolveUnitHardware", () => {
  it("picks the version from the owner's owned dreadnought", () => {
    expect(resolveUnitHardware("dn", "l1z1x", { unitsOwned: ["l1z1x_dreadnought", "cruiser"] }))
      .toEqual({ kind: "super-dreadnought", level: 1 });
    expect(resolveUnitHardware("dn", "l1z1x", { unitsOwned: ["l1z1x_dreadnought2"] }))
      .toEqual({ kind: "super-dreadnought", level: 2 });
    // Nekro who assimilated Super Dreadnought II owns the L1Z1X unit itself.
    expect(resolveUnitHardware("dn", "nekro", { unitsOwned: ["l1z1x_dreadnought2"] }))
      .toEqual({ kind: "super-dreadnought", level: 2 });
  });

  it("leaves other dreadnoughts and other unit types plain", () => {
    expect(resolveUnitHardware("dn", "sol", { unitsOwned: ["dreadnought2"] })).toBeNull();
    expect(resolveUnitHardware("dn", "sol", undefined)).toBeNull();
    expect(resolveUnitHardware("ca", "l1z1x", { unitsOwned: ["l1z1x_dreadnought2", "cruiser"] }))
      .toBeNull();
  });

  it("assumes version I for an L1Z1X dreadnought outside a game", () => {
    expect(resolveUnitHardware("dn", "l1z1x", undefined)).toEqual({
      kind: "super-dreadnought",
      level: 1,
    });
  });
});

describe("<Unit> hull hardware", () => {
  it("draws II for an L1Z1X player who researched Super Dreadnought II", () => {
    inGame(
      [{ faction: "l1z1x", unitsOwned: ["l1z1x_dreadnought2"] }],
      <Unit unitType="dn" colorAlias="red" faction="l1z1x" scaleSprite />,
    );
    expect(hardwareOf("l1z1x dn")).toBe("super-dreadnought-2");
  });

  it("draws I before the upgrade", () => {
    inGame(
      [{ faction: "l1z1x", unitsOwned: ["l1z1x_dreadnought"] }],
      <Unit unitType="dn" colorAlias="red" faction="l1z1x" scaleSprite />,
    );
    expect(hardwareOf("l1z1x dn")).toBe("super-dreadnought-1");
  });

  it("keeps another faction's dreadnought and the L1Z1X cruiser plain", () => {
    inGame(
      [
        { faction: "l1z1x", unitsOwned: ["l1z1x_dreadnought2", "cruiser"] },
        { faction: "sol", unitsOwned: ["dreadnought2"] },
      ],
      <>
        <Unit unitType="dn" colorAlias="blu" faction="sol" scaleSprite />
        <Unit unitType="ca" colorAlias="red" faction="l1z1x" scaleSprite />
      </>,
    );
    expect(hardwareOf("sol dn")).toBeNull();
    expect(hardwareOf("l1z1x ca")).toBeNull();
  });

  it("lets the caller switch the hardware off", () => {
    inGame(
      [{ faction: "l1z1x", unitsOwned: ["l1z1x_dreadnought2"] }],
      <Unit unitType="dn" colorAlias="red" faction="l1z1x" hardware={null} scaleSprite />,
    );
    expect(hardwareOf("l1z1x dn")).toBeNull();
  });

  it("is static: the hull layer has no animation, so reduced motion needs no override", () => {
    expect(hardwareCss).not.toMatch(/animation|transition|@keyframes/);
  });
});
