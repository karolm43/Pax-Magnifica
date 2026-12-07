import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import {
  BreachMark,
  CRACKS,
  FLAMES,
  FragmentMark,
  SEVER_MOUTH,
  SEVER_SHEAR,
  SHARDS,
  SeverMark,
  tearPath,
} from "./CrimsonFxMarks";

const tile = (position: string, x: number): Tile =>
  ({
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x, y: 200 },
  }) as unknown as Tile;

describe("Crimson Rebellion board marks (RULES.md 62.28)", () => {
  it("Fragment Reality: the mirror shards and the phantom fleet", () => {
    const { container } = render(<svg><FragmentMark tile={tile("102", 100)} /></svg>);
    expect(container.querySelectorAll("[data-shard]")).toHaveLength(SHARDS.length);
    expect(container.querySelectorAll("[data-phantom]")).toHaveLength(5);
    expect(SHARDS.some((s) => s.ship)).toBe(true);
  });

  it("a breach: real token sprites, a flip shows both sides in order", () => {
    const tokens = (stage: Parameters<typeof BreachMark>[0]["stage"], active: boolean) => {
      const { container } = render(
        <svg><BreachMark tile={tile("102", 100)} stage={stage} active={active} /></svg>,
      );
      return [...container.querySelectorAll("image")].map((i) => i.getAttribute("data-token"));
    };
    expect(tokens("breachopen", false)).toEqual(["inactive"]);
    expect(tokens("breachopen", true)).toEqual(["active"]);
    expect(tokens("breachignite", true)).toEqual(["inactive", "active"]);
    expect(tokens("breachquiet", false)).toEqual(["active", "inactive"]);
    expect(tokens("breachseal", true)).toEqual(["active"]);
    const open = render(
      <svg><BreachMark tile={tile("102", 100)} stage="breachopen" active={false} /></svg>,
    ).container;
    expect(open.querySelector("image")?.getAttribute("href")).toMatch(/token_breachInactive/);
    expect(open.querySelectorAll("path")).toHaveLength(CRACKS.length + 1);
    const blaze = render(
      <svg><BreachMark tile={tile("102", 100)} stage="breachignite" active /></svg>,
    ).container;
    expect(blaze.querySelectorAll("path")).toHaveLength(FLAMES.length + 1);
    expect(tearPath(168, 26).startsWith("M 0 -84")).toBe(true);
  });

  it("Sever leaves its token", () => {
    const cut = render(<svg><SeverMark tile={tile("102", 0)} /></svg>).container;
    expect(cut.querySelector("image")?.getAttribute("href")).toMatch(/token_severed/);
  });

  it("Sever (T-0135): a crimson shear arc cuts the wormhole mouth in two lips, no straight blade", () => {
    const cut = render(<svg><SeverMark tile={tile("102", 0)} /></svg>).container;
    // No straight blade (the Obsidian's): the cut is an arc, and no <line> is drawn at all.
    expect(cut.querySelector("line")).toBeNull();
    const shear = cut.querySelector('[data-part="shear"]')!.getAttribute("d")!;
    expect(shear).toMatch(/^M [-\d.]+ [-\d.]+ A /);
    // The arc's circle runs through the middle of the mouth, so it cuts it in two.
    const { centre, r } = SEVER_SHEAR;
    expect(Math.abs(Math.hypot(centre[0], centre[1]) - r)).toBeLessThan(1);
    // ...and it starts and ends outside the mouth on both sides.
    const [start, finish] = [SEVER_SHEAR.from, SEVER_SHEAR.to].map((deg) => {
      const a = (deg * Math.PI) / 180;
      return Math.hypot(centre[0] + Math.cos(a) * r, centre[1] + Math.sin(a) * r);
    });
    expect(start).toBeGreaterThan(SEVER_MOUTH.r);
    expect(finish).toBeGreaterThan(SEVER_MOUTH.r);
    // Two lips, each clipped to its side of the cut, drifting apart along the cut's normal.
    const lips = [...cut.querySelectorAll<SVGElement>('[data-part="lip"]')];
    expect(lips).toHaveLength(2);
    const clips = lips.map((l) => l.getAttribute("clip-path"));
    expect(new Set(clips).size).toBe(2);
    for (const clip of clips) expect(cut.querySelector(`clipPath#${/#([^)]+)/.exec(clip!)![1]}`)).not.toBeNull();
    const drift = lips.map((l) => parseFloat(l.style.getPropertyValue("--dy")));
    expect(Math.sign(drift[0])).toBe(-Math.sign(drift[1]));
    // No white-hot light (tone rule): no gradient glow, no flash disc.
    expect(cut.querySelector('[fill^="url(#fxCrimson"]')).toBeNull();
  });
});
