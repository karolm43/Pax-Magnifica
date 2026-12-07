import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleSide, BattleUnit } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { GameDataContext } from "@/state/GameContextProvider";
import { BattleFleet } from "./BattleFleet";
import styles from "./BattleOverlay.module.css";
import {
  EMERGE_CLEAR_MS,
  EMERGE_CURVE,
  EMERGE_HIDDEN,
  EMERGE_LAND_MS,
  EMERGE_SLIDE_STOPS,
  cubicBezierAt,
} from "./fleetEntry";
import type { ShipView } from "./useBattleFx";

// T-0168: the war sun emergence (plain and Prototype War Sun I/II) - no hard-edged clip, and every
// Prototype War Sun part on the sprite in every frame.
const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

const CURVE = "10s cubic-bezier(0.3, 0.1, 0.2, 1) both";

function keyframes(name: string): Array<[string, string]> {
  const at = css.indexOf(`@keyframes ${name} {`);
  expect(at, name).toBeGreaterThan(-1);
  let depth = 0;
  let end = css.indexOf("{", at);
  for (let i = end; i < css.length; i += 1) {
    if (css[i] === "{") depth += 1;
    else if (css[i] === "}" && --depth === 0) {
      end = i;
      break;
    }
  }
  const body = css.slice(css.indexOf("{", at) + 1, end);
  return [...body.matchAll(/([\d%,\s]+)\{([^}]*)\}/g)].map(([, stops, decl]) => [stops.replace(/\s+/g, ""), decl]);
}

/** Every rule body for an exact selector (comma lists split), outside keyframes. */
function bodiesOf(selector: string): string[] {
  const out: string[] = [];
  for (const [, prelude, body] of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (prelude.split(",").map((s) => s.replace(/\s+/g, " ").trim()).includes(selector)) out.push(body);
  }
  return out;
}

/** Stops at which a keyframe sets `property`, e.g. ["0%,34%", "82%", "100%"]. */
const stopsSetting = (name: string, property: string) =>
  keyframes(name)
    .filter(([, decl]) => new RegExp(`(^|[;\\s])${property}\\s*:`).test(decl))
    .flatMap(([stops]) => stops.split(","));

describe("T-0168 war sun emergence: soft reveal, parts on the sprite", () => {
  it("reveals the war sun through a feathered mask, never a hard-edged clip", () => {
    for (const name of ["emergeLeft", "emergeRight", "emergeSlide"]) {
      expect(keyframes(name).some(([, decl]) => /clip-path/.test(decl)), name).toBe(false);
    }
    const emerge = bodiesOf('.formation:not([data-emerged]) .ship[data-base="ws"] .emerge').join(";");
    expect(emerge).toMatch(/mask-image: linear-gradient\(90deg, var\(--emerge-mask\)\)/);
    // Padding gives the glow room inside the mask box; the margin cancels it, so the sprite stays put.
    expect(emerge).toMatch(/padding: var\(--emerge-pad\)/);
    expect(emerge).toMatch(/margin: calc\(var\(--emerge-pad\) \* -1\)/);
    // A feathered edge: the two gradient stops are apart.
    for (const side of ["left", "right"]) {
      const body = bodiesOf(`.formation:not([data-emerged]) .ship[data-side="${side}"][data-base="ws"] .emerge`).join(";");
      const [a, b] = [...body.matchAll(/(\d+)%/g)].map((m) => Number(m[1]));
      expect(b - a, side).toBeGreaterThanOrEqual(2);
    }
  });

  it("keeps the mask edge on the slit: 92 % hidden at the start, 10 % at the 82 % stop, none at the end", () => {
    // B = 1.7 slot (0.35 slot of padding on each side); edge at B x (1 - p).
    const p = (name: string, stop: string) => {
      const decl = keyframes(name).find(([stops]) => stops.split(",").includes(stop))?.[1] ?? "";
      return Number(/(?:^|[;\s])mask-position:\s*([\d.]+)%/.exec(decl)?.[1]);
    };
    const edgeLeft = (q: number) => 1.7 * (1 - q / 100) - 0.35; // sprite fraction hidden from the left
    expect(edgeLeft(p("emergeLeft", "0%"))).toBeCloseTo(0.92, 2);
    expect(edgeLeft(p("emergeLeft", "82%"))).toBeCloseTo(0.1, 2);
    expect(edgeLeft(p("emergeLeft", "100%"))).toBeLessThanOrEqual(-0.35);
    const hiddenRight = (q: number) => 1 - (1.7 * (1 - q / 100) - 0.35);
    expect(hiddenRight(p("emergeRight", "0%"))).toBeCloseTo(0.92, 2);
    expect(hiddenRight(p("emergeRight", "82%"))).toBeCloseTo(0.1, 2);
    expect(hiddenRight(p("emergeRight", "100%"))).toBeLessThanOrEqual(-0.35);
  });

  it("at rest (reduced motion, death mid-emergence) the mask leaves the whole sprite visible", () => {
    const left = bodiesOf('.formation:not([data-emerged]) .ship[data-side="left"][data-base="ws"] .emerge').join(";");
    const right = bodiesOf('.formation:not([data-emerged]) .ship[data-side="right"][data-base="ws"] .emerge').join(";");
    expect(left).toMatch(/(^|[;\s])mask-position: 100% 0/);
    expect(right).toMatch(/(^|[;\s])mask-position: 0% 0/);
  });

  it("the corona and the entrance host ride the emergence on the sprite's own curve and clock", () => {
    expect(stopsSetting("emergeSlide", "translate")).toEqual(stopsSetting("emergeLeft", "translate"));
    expect(stopsSetting("emergeSlide", "translate")).toEqual(stopsSetting("emergeRight", "translate"));
    // ∓0.8 slot by `--dir` (-1 left, 1 right), as `emergeLeft/Right`.
    expect(keyframes("emergeSlide")[0][1]).toMatch(/translate: calc\(var\(--slot\) \* 0\.8 \* var\(--dir, -1\)\) 0/);
    expect(keyframes("emergeLeft")[0][1]).toMatch(/translate: calc\(var\(--slot\) \* -0\.8\) 0/);
    expect(keyframes("emergeRight")[0][1]).toMatch(/translate: calc\(var\(--slot\) \* 0\.8\) 0/);
    expect(bodiesOf('.formation:not([data-emerged]) .ship[data-side="left"][data-base="ws"] .emerge').join(";")).toContain(`emergeLeft ${CURVE}`);
    expect(bodiesOf(".formation:not([data-emerged]) .ship[data-proto] .corona").join(";")).toContain(`emergeSlide ${CURVE}`);
    expect(bodiesOf('.formation:not([data-emerged]) .ship[data-base="ws"] .pwsFx').join(";")).toContain(`emergeSlide ${CURVE}`);
  });

  it("derives the clear moment from the emergence keyframes: half the sprite out of the forge", () => {
    // The constants mirror the CSS: slide stops, curve, mask edge at those stops.
    expect(stopsSetting("emergeLeft", "translate")).toEqual(["0%", "34%", "82%", "100%"]);
    expect(EMERGE_SLIDE_STOPS).toEqual([0.34, 0.82]);
    expect(CURVE).toBe(`10s cubic-bezier(${EMERGE_CURVE.join(", ")}) both`);
    expect(EMERGE_HIDDEN).toEqual([0.92, 0.1]);
    expect(cubicBezierAt(0, EMERGE_CURVE)).toBeCloseTo(0, 6);
    expect(cubicBezierAt(1, EMERGE_CURVE)).toBeCloseTo(1, 6);
    // At the clear moment the eased mask edge is at half the sprite.
    const [from, to] = EMERGE_SLIDE_STOPS;
    const eased = cubicBezierAt((EMERGE_CLEAR_MS / 10_000 - from) / (to - from), EMERGE_CURVE);
    expect(EMERGE_HIDDEN[0] - eased * (EMERGE_HIDDEN[0] - EMERGE_HIDDEN[1])).toBeCloseTo(0.5, 3);
    // After the old 3.3-3.5 s break-out, inside the slide, well before the landing.
    expect(EMERGE_CLEAR_MS).toBeGreaterThan(4500);
    expect(EMERGE_CLEAR_MS).toBeLessThan(EMERGE_LAND_MS);
    const cssClear = Number(/--emerge-clear: ([\d.]+)s;/.exec(css)?.[1]) * 1000;
    expect(Math.abs(cssClear - EMERGE_CLEAR_MS)).toBeLessThan(10);
  });

  it("corona (and its II ring), II gantry/slag and I glare start at the clear moment and end inside 10 s", () => {
    const tracks: Array<[string, string, number]> = [
      [".formation:not([data-emerged]) .ship[data-proto] .corona", "coronaIn", 0],
      ['.formation:not([data-emerged]) .pwsFx[data-pws-fx="2"]::before', "pwsGantry", 0],
      ['.formation:not([data-emerged]) .pwsFx[data-pws-fx="2"]::after', "pwsSlagFall", 200],
      ['.formation:not([data-emerged]) .pwsFx[data-pws-fx="1"]::before', "pwsGlare", 200],
    ];
    const cssClear = Number(/--emerge-clear: ([\d.]+)s;/.exec(css)?.[1]) * 1000;
    for (const [selector, name, after] of tracks) {
      const body = bodiesOf(selector).join(";");
      const m = new RegExp(`${name} ([\\d.]+)s [\\w-]+ (var\\(--emerge-clear\\)|calc\\(var\\(--emerge-clear\\) \\+ ([\\d.]+)s\\)) both`).exec(body);
      expect(m, name).not.toBeNull();
      const delay = cssClear + Number(m![3] ?? 0) * 1000;
      expect(delay - cssClear, name).toBe(after);
      expect(delay + Number(m![1]) * 1000, name).toBeLessThanOrEqual(10_000);
    }
    // The II containment ring lives inside the corona and fades in with it.
    expect(keyframes("coronaIn").map(([stops]) => stops)).toEqual(["0%", "100%"]);
  });

  it("stops the ride under reduced motion and when the war sun dies mid-emergence", () => {
    const reduced = css.slice(css.lastIndexOf("@media (prefers-reduced-motion"));
    expect(reduced).toMatch(/\.formation:not\(\[data-emerged\]\) \.ship\[data-base="ws"\] \.pwsFx\s*\{\s*animation: none/);
    expect(bodiesOf('.formation:not([data-emerged]) .ship[data-dying][data-base="ws"] .pwsFx').join(";")).toMatch(/animation: none/);
    expect(bodiesOf(".formation:not([data-emerged]) .ship[data-dying][data-proto] .corona").join(";")).toMatch(/coronaCollapse/);
  });
});

const unit = {
  baseType: "warsun",
  asyncId: "ws",
  name: "warsun",
  count: 1,
  damaged: 0,
  hitsOn: 3,
  baseHitsOn: 3,
  modifier: 0,
  dicePerUnit: 3,
  totalDice: 3,
  expectedHits: 2,
  sustain: true,
  sustainable: 1,
  afbHitsOn: null,
  afbDice: 0,
} as BattleUnit;

/** Box of a 100 px slot at x 0; the emergence layer and everything in it sits `shift` px off it. */
function stubBoxes(shift: number) {
  const emergeClass = styles.emerge;
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    const inEmerge = this.classList.contains(emergeClass) || this.closest(`.${emergeClass}`) !== null;
    const x = inEmerge ? shift : 0;
    return { left: x, top: 0, width: 100, height: 100, right: x + 100, bottom: 100, x, y: 0, toJSON: () => ({}) } as DOMRect;
  });
}

describe("T-0168 --ex: measured on the sprite, not the emergence offset", () => {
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
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it.each(["left", "right"] as const)("a war sun mounted mid-emergence (%s side) puts its parts on the sprite", (align) => {
    stubBoxes(align === "left" ? -93 : 93);
    const side: BattleSide = { faction: "muaat", playerId: "muaat", role: "defender", units: [unit], unitCount: 1, totalDice: 3, expectedHits: 2, hp: 2 };
    const view: ShipView = {
      ship: { id: "warsun-0", baseType: "warsun", asyncId: "ws", name: "warsun", damaged: false, canSustain: true, unit },
      dying: false,
      dieDelay: 0,
      leaving: false,
      justSustained: false,
    };
    const data = { playerData: [{ faction: "muaat", color: "red", unitsOwned: ["muaat_warsun2"] }] } as unknown as GameData;
    const { container } = render(
      <GameDataContext.Provider value={data}>
        <BattleFleet
          side={side}
          views={[view]}
          align={align}
          name="muaat"
          colorAlias="red"
          maxHp={2}
          isWinner={false}
          skipEntry={false}
          retreat={null}
          assigning={false}
          marks={{}}
          onToggle={() => {}}
          entryKey={`t-0168-${align}`}
          kind="space"
          flight={null}
          hold={false}
        />
      </GameDataContext.Provider>,
    );
    const hull = container.querySelector(`.${styles.hull}`) as HTMLElement;
    expect(hull.querySelector("[data-pws-fx]")).not.toBeNull();
    // The 93 px emergence offset cancels out: `.pwsFx` (and the engines) sit on the sprite, not 93 px off it.
    expect(hull.style.getPropertyValue("--ex")).toBe("0.0px");
    expect(hull.style.getPropertyValue("--ey")).toBe("0.0px");
  });
});
