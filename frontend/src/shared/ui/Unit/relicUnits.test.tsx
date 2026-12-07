/**
 * PAX relic units on the map and in the battle window (T-0177): `tyrantslament` and
 * `plenaryorbital` share ONE neutral sprite sheet, but they belong to a player - the `colorAlias`
 * is the owner's, and `Unit` marks the root with `data-relic` and draws a plain ring in the owner's
 * colour (`--owner-rgb`). Every other unit must stay exactly as it was.
 */
import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { Unit } from "@/shared/ui/Unit";
import { RELIC_UNITS, getUnitSprite, isRelicUnit } from "./unitSprites";

const RELICS = ["plenaryorbital", "tyrantslament"] as const;

describe("relic sprite colour (T-0177)", () => {
  it("has one source of truth with exactly the two relics", () => {
    expect([...RELIC_UNITS].sort()).toEqual([...RELICS]);
    for (const id of RELICS) expect(isRelicUnit(id)).toBe(true);
    for (const plain of ["dn", "ws", "fs", "sd", "gf"]) expect(isRelicUnit(plain)).toBe(false);
  });

  it("keeps the owner's colorAlias while the art stays the shared sheet", () => {
    for (const id of RELICS) {
      const sprite = getUnitSprite("blk", id);
      expect(sprite, id).toBeDefined();
      // The hull is faction-neutral: one shared sheet for every owner.
      expect(sprite!.image, id).toContain("/units/sheets/shared");
      // ...but the alias is the owner's, not "shared": it drives the ring and the side tint.
      expect(sprite!.color, id).toBe("blk");
    }
    // A plain unit still draws its own colour's sheet.
    const dreadnought = getUnitSprite("blk", "dn");
    expect(dreadnought?.color).toBe("blk");
    expect(dreadnought?.image).toContain("/units/sheets/blk");
  });
});

describe("Unit of a relic (T-0177)", () => {
  const root = (container: HTMLElement) => container.firstElementChild as HTMLElement;

  it("marks the root, sets the owner colour and draws the ring for both relics", () => {
    for (const id of RELICS) {
      const { container, unmount } = render(<Unit unitType={id} colorAlias="blk" />);
      const el = root(container);
      expect(el.dataset.relic, id).toBe(id);
      // `blk` = rgb(50, 50, 50): the ring is the owner's colour, not a stand-in.
      expect(el.style.getPropertyValue("--owner-rgb"), id).toBe("50 50 50");
      expect(el.querySelector("[data-relic-ring]"), id).not.toBeNull();
      unmount();
    }
  });

  it("reads the owner's own colour, not the sprite's", () => {
    const { container } = render(<Unit unitType="tyrantslament" colorAlias="gld" />);
    const el = root(container);
    expect(el.style.getPropertyValue("--owner-rgb")).toBe("255 100 1");
    expect(el.querySelector("[data-relic-ring]")).not.toBeNull();
  });

  it("leaves every normal unit unchanged", () => {
    for (const unitType of ["dn", "ws", "gf"]) {
      const { container, unmount } = render(<Unit unitType={unitType} colorAlias="blk" />);
      const el = root(container);
      expect(el.dataset.relic, unitType).toBeUndefined();
      expect(el.style.getPropertyValue("--owner-rgb"), unitType).toBe("");
      expect(el.querySelector("[data-relic-ring]"), unitType).toBeNull();
      unmount();
    }
  });
});
