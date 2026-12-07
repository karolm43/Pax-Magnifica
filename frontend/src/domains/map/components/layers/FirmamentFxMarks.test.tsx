import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import {
  OBSIDIAN_BOARD_FX,
  ORCHESTRA_BEATS,
} from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import {
  COIL_PATH,
  CoilMark,
  EternityMark,
  OrchestraMark,
  FACETS,
  plotLayout,
} from "./FirmamentFxMarks";

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const css = readFileSync(resolve(__dirname, "FirmamentFx.module.css"), "utf8");
/** The body of one `@keyframes` block. */
const keyframes = (name: string) => {
  const start = css.indexOf(`@keyframes ${name} {`);
  expect(start, name).toBeGreaterThanOrEqual(0);
  return css.slice(start, css.indexOf("\n}", start));
};
/** A beat (ms) as the per cent of the Orchestra's clock the keyframes use. */
const pct = (ms: number) => `${Number(((ms / OBSIDIAN_BOARD_FX.orchestra.ms) * 100).toFixed(2))}%`;

const tile = (position: string, x: number): Tile =>
  ({
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x, y: 200 },
  }) as unknown as Tile;

describe("Firmament / Obsidian board marks (RULES.md 62.30)", () => {
  it("Sharsiss: a serpent with a head winds round the planet, a sword pins the plot card", () => {
    const { container } = render(
      <svg>
        <CoilMark tile={tile("105", 100)} index={0} />
        <CoilMark tile={tile("106", 500)} index={1} />
      </svg>,
    );
    // The head travels the very line the body is revealed along.
    const reveal = container.querySelector("mask path")!;
    expect(reveal.getAttribute("d")).toBe(COIL_PATH);
    expect(container.querySelectorAll("[data-head]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-dagger]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-card]")).toHaveLength(2);
    // Two homes at once: each body uses its own mask.
    const ids = [...container.querySelectorAll("mask")].map((m) => m.id);
    expect(new Set(ids).size).toBe(2);
    // The planet in the middle stays free of the body.
    const radii = COIL_PATH.slice(2).split(" L ").map((p) => Math.hypot(...(p.split(" ").map(Number) as [number, number])));
    expect(Math.min(...radii)).toBeGreaterThan(80);
  });

  it("The Blade's Orchestra: the home turns, one card per revealed plot, one string and one cut per puppet", () => {
    const { container } = render(
      <svg>
        <OrchestraMark home={tile("104", 0)} puppets={[tile("105", 300), tile("106", 600)]} plots={3} />
      </svg>,
    );
    expect(container.querySelectorAll("[data-slab]")).toHaveLength(1);
    expect(container.querySelectorAll("[data-plot]")).toHaveLength(3);
    expect(container.querySelectorAll("[data-string]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-cut]")).toHaveLength(2);
    // The old generic parts are gone: no crack lines, no puppeteer cross-bars.
    expect(container.querySelectorAll("line, rect[height='8']")).toHaveLength(0);
    const none = render(
      <svg>
        <OrchestraMark home={tile("104", 0)} puppets={[]} />
      </svg>,
    );
    expect(none.container.querySelectorAll("[data-string], [data-cut], [data-plot]")).toHaveLength(0);
  });

  it("The Blade's Orchestra: every cut falls on the same beat, however many puppets", () => {
    const puppets = [1, 2, 3, 4, 5].map((i) => tile(`20${i}`, i * 300));
    const { container } = render(
      <svg>
        <OrchestraMark home={tile("104", 0)} puppets={puppets} plots={1} />
      </svg>,
    );
    const cuts = [...container.querySelectorAll("[data-cut]")];
    expect(cuts).toHaveLength(puppets.length);
    // No per-puppet delay anywhere in a cut or a string: one class, one clock.
    for (const el of container.querySelectorAll("[data-cut], [data-cut] *, [data-string], [data-string] *")) {
      expect(el.getAttribute("style")).toBeNull();
    }
    const cutClasses = new Set(cuts.map((c) => c.lastElementChild?.getAttribute("class")));
    expect(cutClasses.size).toBe(1);
    // The cut keyframes start at the cut beat, the strings snap taut just before it.
    expect(keyframes("cut")).toContain(`0%, ${pct(ORCHESTRA_BEATS.cut)}`);
    expect(keyframes("stringTaut")).toContain(`0%, ${pct(ORCHESTRA_BEATS.taut)}`);
    expect(css.slice(css.indexOf(".cut {"), css.indexOf("@keyframes cut"))).not.toMatch(/delay|var\(--i\)|--lag/);
  });

  it("The Blade's Orchestra: beats in order - the tile turns, lands, the plots turn, the cut falls", () => {
    const { turn, land, plots, taut, cut } = ORCHESTRA_BEATS;
    expect(turn).toBeLessThan(land);
    expect(land).toBeLessThan(plots);
    expect(plots + 800 + 600).toBeLessThan(cut); // the last card is face up before the cut
    expect(taut).toBeLessThan(cut);
    expect(cut).toBeLessThan(OBSIDIAN_BOARD_FX.orchestra.ms);
    // The slab is edge-on (and the faces swap) on the turn beat, flat again on the landing.
    expect(keyframes("slabTurn")).toContain(`${pct(turn)} { scale: 0.02 1`);
    expect(keyframes("slabTurn")).toContain(`${pct(land)}, 100% { scale: 1 1`);
    expect(keyframes("faceBack")).toContain(`${pct(turn)}, 100% { opacity: 1`);
    expect(keyframes("plotTurn")).toContain(`0%, ${pct(plots)}`);
  });

  it("The Blade's Orchestra: plot cards keep a fixed layout and turn within 800 ms", () => {
    expect(plotLayout(0)).toEqual([]);
    expect(plotLayout(1)).toEqual([{ x: 0, y: -24, tilt: 0, lag: 0 }]);
    const six = plotLayout(6);
    expect(six).toEqual(plotLayout(6));
    expect(six.map((c) => c.lag)).toEqual([...six.map((c) => c.lag)].sort((a, b) => a - b));
    expect(six[5].lag).toBeLessThanOrEqual(800);
    expect(plotLayout(3).map((c) => c.lag)).toEqual([0, 200, 400]);
    // The row never grows wider than the home tile.
    expect(Math.abs(six[0].x) + Math.abs(six[5].x)).toBeLessThanOrEqual(300);
  });

  it("The Blade's Orchestra: reduced motion jumps every part to its final frame", () => {
    const reduced = css.slice(css.indexOf("@media (prefers-reduced-motion: reduce)"));
    for (const part of [
      "slab", "slabShadow", "slabLift", "slabTurn", "faceFront", "faceBack", "landRing", "rim",
      "plot", "plotTurn", "plotBack", "plotFace", "stringSlack", "stringTaut", "cut", "wound",
    ]) {
      expect(reduced, part).toMatch(new RegExp(`\\.${part}[,\\s]`));
    }
    expect(reduced).toContain("animation-delay: 0ms");
  });

  it("Sharsiss Hollow cracks an obsidian shell", () => {
    const eternity = render(
      <svg>
        <EternityMark tile={tile("104", 100)} index={1} />
      </svg>,
    );
    expect(FACETS).toHaveLength(18);
    expect(eternity.container.querySelectorAll("[data-facet]")).toHaveLength(FACETS.length);
  });

  it("Sharsiss Hollow ignites the planets its owner controls, not a rival's", () => {
    const shared = {
      ...tile("101", 100),
      systemId: "37",
      planets: { arinam: { controlledBy: "obsidian" }, meer: { controlledBy: "sol" } },
    } as unknown as Tile;
    const { container } = render(
      <svg>
        <EternityMark tile={shared} index={0} owner={{ faction: "obsidian", color: "blue" }} />
      </svg>,
    );
    const lit = [...container.querySelectorAll("[data-planet]")].map((el) => el.getAttribute("data-planet"));
    expect(lit).toEqual(["arinam"]);
  });
});
