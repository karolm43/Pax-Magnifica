import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { parsePlanetsFromCoords } from "@/entities/positioning/coordinateUtils";
import { HERO_BOARD_FX } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { BoardShadows } from "./HeroBoardFxLayer";
import { FLOCK_MAX, Mark, flockKeys, flockOrbit } from "./HeroFxMarks";
import { LEGION_MAX, SHADOW, legionSpots, takenBoxes } from "./legionSpots";
import { RIM, glassRim } from "./saarGlassRim";

/** T-0133: Argent, Letnev and Saar heroes redrawn (the Ral Nel one is in `RalNelFxMarks.test`). */

const unit = (entityId: string, count = 1) => ({ entityId, entityType: "unit" as const, count });

const tile = (
  position: string,
  x: number,
  space: Record<string, ReturnType<typeof unit>[]> = {},
  systemId = "19",
  planets: Tile["planets"] = {},
): Tile =>
  ({
    position,
    systemId,
    unitsByFaction: space,
    planets,
    entityPlacements: [],
    properties: { x, y: 200 },
  }) as unknown as Tile;

const units = (container: HTMLElement) =>
  [...container.querySelectorAll("[data-unit]:not([data-ghost])")].map((el) => el.getAttribute("data-unit"));

describe("Argent hero - a flock settling on the command token (Mirik Aun Sissiri)", () => {
  const owner = { faction: "argent", color: "red" };

  it("draws exactly the ships the card moved, each with one smooth tail, and a token to settle on", () => {
    const { container } = render(
      <svg>
        <Mark
          mark="flock"
          tile={tile("105", 100)}
          index={0}
          owner={owner}
          heroShips={{ carrier: 1, destroyer: 2, fighter: 2 }}
        />
      </svg>,
    );
    expect(units(container)).toEqual(flockKeys({ carrier: 1, destroyer: 2, fighter: 2 }));
    expect(units(container)).toHaveLength(5);
    expect(container.querySelectorAll("[data-token]")).toHaveLength(1);
    // One tail per ship, a closed filled shape that travels with it (no spiral line left behind).
    const tails = [...container.querySelectorAll("[data-tail]")];
    expect(tails).toHaveLength(5);
    expect(tails.every((t) => /Z$/.test(t.getAttribute("d") ?? ""))).toBe(true);
    expect(container.querySelector('[class*="Wake"]')).toBeNull();
    // The DNA helix is gone: no strands, no climbing chevrons.
    expect(container.querySelector('[class*="strand"]')).toBeNull();
    expect(container.querySelector('[class*="chevron"]')).toBeNull();
  });

  it("never draws more ships than moved, and thins a big fleet out to the cap", () => {
    expect(flockKeys({ destroyer: 1 })).toHaveLength(1);
    expect(flockKeys({ fighter: 30, carrier: 6 })).toHaveLength(FLOCK_MAX);
    expect(flockKeys({})).toEqual([]);
  });

  it("each ship swirls in from outside the system and ends on the ring round the token", () => {
    const four = [0, 1, 2, 3].map((i) => flockOrbit(i, 4));
    expect(four.every((o) => o.outer > 190 && o.slotR === 62)).toBe(true);
    expect(new Set(four.map((o) => o.slot)).size).toBe(4);
    // A lone ship settles on the token itself; the numbers are fixed (no randomness).
    expect(flockOrbit(0, 1).slotR).toBe(0);
    expect(flockOrbit(2, 5)).toEqual(flockOrbit(2, 5));
  });

  it("flies no stand-in shadows over the board", () => {
    expect(HERO_BOARD_FX.argenthero.mark).toBe("flock");
    expect(HERO_BOARD_FX.argenthero.shadows).toBeUndefined();
  });
});

describe("Letnev hero - ranks of shadows behind the real fleet (Darktalon Treilla)", () => {
  const owner = { faction: "letnev", color: "red" };

  it("two ranks of shadows for each real non-fighter ship, each the sprite of its ship", () => {
    const here = tile("105", 100, { letnev: [unit("dn"), unit("ca"), unit("ff", 3)] });
    const { container } = render(
      <svg>
        <Mark mark="legion" tile={here} index={0} owner={owner} />
      </svg>,
    );
    const shadows = [...container.querySelectorAll("[data-shadow]")];
    expect(shadows).toHaveLength(4);
    expect(shadows.map((s) => s.getAttribute("data-rank"))).toEqual(["0", "0", "1", "1"]);
    // The shadows repeat the real ships, never a fighter.
    expect(units(container)).toEqual(["dn", "ca", "dn", "ca"]);
    // No reticle, and no pool of darkness over the whole system.
    expect(container.querySelector('[class*="reticle"]')).toBeNull();
    expect(container.querySelector("ellipse")).toBeNull();
  });

  it("no ships of the owner - no shadows; a big fleet stays restrained", () => {
    expect(legionSpots(tile("105", 100), [])).toEqual([]);
    const big = legionSpots(tile("105", 100), ["dn", "dn", "dn", "dn", "ca", "ca"]);
    expect(big.length).toBeLessThanOrEqual(LEGION_MAX);
  });

  it("stands only in free space: never on a planet, its name or a unit stack", () => {
    const systemId = "19";
    const here = tile("105", 100, {}, systemId);
    const stack = { entityId: "dn", entityType: "unit", count: 2, faction: "letnev", x: 240, y: 90 };
    const crowded = { ...here, entityPlacements: [stack] } as unknown as Tile;
    const spots = legionSpots(crowded, ["dn", "ca"]);
    expect(spots.length).toBeGreaterThan(0);
    const half = SHADOW.size / 2;
    for (const s of spots) {
      const x = s.x + TILE_WIDTH / 2;
      const y = s.y + TILE_HEIGHT / 2;
      for (const p of parsePlanetsFromCoords(systemId)) {
        const clear = Math.abs(x - p.x) >= p.radius + half || Math.abs(y - p.y) >= p.radius + half;
        expect(clear).toBe(true);
      }
      expect(Math.abs(x - stack.x) > half || Math.abs(y - stack.y) > half).toBe(true);
    }
    // Two shadows never stand on each other.
    spots.forEach((a, i) =>
      spots.slice(i + 1).forEach((b) => expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThanOrEqual(SHADOW.size)),
    );
  });

  it("keeps the shadows that cross the board", () => {
    expect(HERO_BOARD_FX.letnevhero.mark).toBe("legion");
    expect(HERO_BOARD_FX.letnevhero.shadows?.length).toBeGreaterThan(0);
  });

  it("draws the board-wide shadows as ship sprites, never the rectangular placeholder", () => {
    // The player colour is a name ("blue"); without its alias every shadow fell back to
    // /placeholder.svg, which brightness(0) and scale 6 turned into black rectangles (trailer, T-0247).
    const shadows = HERO_BOARD_FX.letnevhero.shadows ?? [];
    const { container } = render(<BoardShadows units={shadows} color="blue" faction="letnev" />);
    expect(container.querySelectorAll("[data-board-shadow]")).toHaveLength(shadows.length);
    expect(container.querySelectorAll("[data-board-shadow] .unit-sprite")).toHaveLength(shadows.length);
    expect(container.querySelector('img[src*="placeholder"]')).toBeNull();
  });
});

describe("Saar hero - the dock relay and the vitrified ring (Gurno Aggero)", () => {
  const owner = { faction: "saar", color: "brown" };

  it("the lance comes from the neighbouring dock", () => {
    const target = tile("105", 100);
    const dock = tile("106", 400, { saar: [unit("sd")] });
    const { container } = render(
      <svg>
        <Mark mark="relay" tile={target} index={0} owner={owner} neighbors={[tile("107", 700), dock]} />
      </svg>,
    );
    expect(container.querySelector("[data-lance]")?.getAttribute("d")).toBe("M 300 0 L 0 0");
  });

  it("aims at the planet the dock stands on", () => {
    const target = tile("105", 100);
    const planets = { wellon: { unitsByFaction: { saar: [unit("sd")] } } } as unknown as Tile["planets"];
    const dock = tile("106", 400, {}, "19", planets);
    const wellon = parsePlanetsFromCoords("19").find((p) => p.name === "wellon");
    expect(wellon).toBeDefined();
    const { container } = render(
      <svg>
        <Mark mark="relay" tile={target} index={0} owner={owner} neighbors={[dock]} />
      </svg>,
    );
    const dx = Math.round(300 + wellon!.x - TILE_WIDTH / 2);
    const dy = Math.round(wellon!.y - TILE_HEIGHT / 2);
    expect(container.querySelector("[data-lance]")?.getAttribute("d")).toBe(`M ${dx} ${dy} L 0 0`);
  });

  it("without a dock near the lance falls from above; the glass is a thin band along the rim", () => {
    const empty = tile("105", 100, {}, "46");
    const { container } = render(
      <svg>
        <Mark mark="relay" tile={empty} index={0} owner={owner} />
      </svg>,
    );
    expect(container.querySelector("[data-lance]")?.getAttribute("d")).toBe("M 0 -260 L 0 0");
    // An empty system: the rim glasses all round except at the system number, the pieces sharing
    // their corners (one band of rock, a single gap where the number is).
    const rim = glassRim(empty);
    expect(container.querySelectorAll("[data-crust] [data-plate]")).toHaveLength(rim.length);
    expect(rim.length).toBeGreaterThanOrEqual(48);
    expect(rim.length).toBeLessThan(60);
    const corners = (d: string) => d.replace(/[MZ]/g, "").split(" L ").map((p) => p.trim());
    const joined = rim.filter((piece, k) => {
      const next = rim[(k + 1) % rim.length];
      return corners(piece.d)[1] === corners(next.d)[0] && corners(piece.d)[2] === corners(next.d)[3];
    });
    expect(joined.length).toBe(rim.length - 1);
    // Thin and hugging the edge: every corner lies near the hex rim, none in the middle.
    const radii = rim.flatMap((p) => corners(p.d).map((c) => Math.hypot(...c.split(" ").map(Number))));
    // (the middle of a hex side is cos 30 deg of its corner radius away, minus the rock's wobble)
    expect(Math.min(...radii)).toBeGreaterThan(RIM.inner * 0.8);
    expect(Math.max(...radii)).toBeLessThan(TILE_WIDTH / 2);
    // Few cracks and glints; no flying shards, no blast ring.
    expect(rim.filter((p) => p.crack).length).toBeLessThanOrEqual(8);
    expect(container.querySelectorAll("[data-glint]").length).toBeLessThanOrEqual(5);
    expect(container.querySelector("[data-facet]")).toBeNull();
    expect(container.querySelector('[class*="shock"]')).toBeNull();
  });

  it("the glass never lies on a planet, its name and values or the system number; it passes under stacks", () => {
    const plain = tile("105", 100, {}, "19");
    const stack = { entityId: "dn", entityType: "unit", count: 1, faction: "x", x: 300, y: 150 };
    const busy = { ...plain, entityPlacements: [stack] } as unknown as Tile;
    const rim = glassRim(busy);
    // A unit stack on the rim takes nothing away from the band: the same pieces, only those under
    // the stack are marked to be drawn faint.
    const free = glassRim(plain);
    expect(rim.map((p) => p.d)).toEqual(free.map((p) => p.d));
    expect(free.some((p) => p.under)).toBe(false);
    expect(rim.some((p) => p.under)).toBe(true);
    const { container } = render(
      <svg>
        <Mark mark="relay" tile={busy} index={0} owner={owner} />
      </svg>,
    );
    expect(container.querySelectorAll("[data-under]").length).toBe(rim.filter((p) => p.under).length);
    const taken = takenBoxes(busy, { planetDiscs: false, stacks: false });
    const discs = parsePlanetsFromCoords("19");
    expect(rim.length).toBeGreaterThan(0);
    expect(rim.length).toBeLessThan(60);
    for (const piece of rim) {
      const pts = piece.d.replace(/[MZ]/g, "").split(" L ").map((p) => p.trim().split(" ").map(Number));
      for (const p of discs) {
        for (const [x, y] of pts) {
          expect(Math.hypot(x + TILE_WIDTH / 2 - p.x, y + TILE_HEIGHT / 2 - p.y)).toBeGreaterThanOrEqual(p.radius);
        }
      }
      const xs = pts.map(([x]) => x + TILE_WIDTH / 2);
      const ys = pts.map(([, y]) => y + TILE_HEIGHT / 2);
      const box = { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
      for (const b of taken) {
        const apart = box.right <= b.left || box.left >= b.right || box.bottom <= b.top || box.top >= b.bottom;
        expect(apart).toBe(true);
      }
    }
  });

  it("fires the relay before the rock cracks: the lance sound comes before the impact", () => {
    const sounds = HERO_BOARD_FX.saarhero.sounds ?? [];
    expect(HERO_BOARD_FX.saarhero.mark).toBe("relay");
    expect(sounds.every((s) => s.at < HERO_BOARD_FX.saarhero.ms)).toBe(true);
    expect(sounds[0].name).toBe("missile");
  });
});
