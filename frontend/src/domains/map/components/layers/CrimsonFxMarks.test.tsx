import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import {
  ASHES,
  BreachMark,
  CLAWS,
  CRACKS,
  FLAMES,
  FragmentMark,
  MirrorSwapMark,
  SHARDS,
  SeverMark,
  SunderedMark,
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

  it("the swap crosses both ways, Sundered rakes, Sever leaves its token", () => {
    const swap = render(
      <svg><MirrorSwapMark a={tile("101", 0)} b={tile("103", 400)} /></svg>,
    ).container;
    expect(swap.querySelectorAll("[data-echo]")).toHaveLength(6);
    expect(swap.querySelectorAll("line")).toHaveLength(1);
    const claws = render(<svg><SunderedMark tile={tile("tr", 0)} /></svg>).container;
    expect(claws.querySelectorAll("path")).toHaveLength(CLAWS.length);
    expect(claws.querySelectorAll("circle")).toHaveLength(ASHES.length + 1);
    const cut = render(<svg><SeverMark tile={tile("102", 0)} /></svg>).container;
    expect(cut.querySelector("image")?.getAttribute("href")).toMatch(/token_severed/);
  });
});
