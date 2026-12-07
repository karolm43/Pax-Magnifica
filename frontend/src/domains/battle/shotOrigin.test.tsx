import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HULL_REACH, VolleyLayer, onHull, originOf, type OriginLook } from "./BattleVolley";
import styles from "./BattleOverlay.module.css";
import type { Bolt, Volley } from "./useBattleFx";

/**
 * T-0169 (geometry audit T-0167): every battle shot starts on the unit that fires it. The off-hull
 * (relay) points of the U1 looks are pulled onto the shooter's own hull (`onHull`), and the Hybrid
 * Crystal Fighter II no longer fires from beside its target, in the other half of the window.
 */

type Box = { x: number; y: number; w: number; h: number };

/** Slot sizes measured in `/dev/units` (`[data-ship-side]` boxes, fx-geometry raw samples). */
const LOOKS: { name: string; look: OriginLook; w: number; h: number }[] = [
  { name: "Super Dreadnought II", look: { sdn: "2" }, w: 95, h: 96 },
  { name: "Saturn Engine II", look: { ca: "se:2" }, w: 75, h: 73 },
  { name: "Saturn Engine I", look: { ca: "se:1" }, w: 75, h: 73 },
  { name: "Advanced Carrier II", look: { cv: "2" }, w: 87, h: 81 },
  { name: "Hybrid Crystal Fighter II", look: { hcf: "2" }, w: 28, h: 34 },
  { name: "Hel-Titan II", look: { pd: "ht:2" }, w: 60, h: 64 },
  { name: "Strike Wing Alpha II", look: { dd: "swa:2" }, w: 40, h: 46 },
  { name: "Strike Wing Alpha I", look: { dd: "swa:1" }, w: 40, h: 46 },
  { name: "Linkship II", look: { dd: "link:2" }, w: 40, h: 46 },
  { name: "Letani Warrior II", look: { inf: "letani:2" }, w: 32, h: 45 },
  { name: "Letani Warrior I", look: { inf: "letani:1" }, w: 32, h: 45 },
  { name: "Spec Ops II", look: { inf: "specops:2" }, w: 32, h: 45 },
  { name: "plain destroyer", look: {}, w: 64, h: 63 },
];

/** Both sides: the left fleet fires right, the right fleet fires left, at targets above and below. */
const SIDES = [
  { side: "left", centre: { x: 300, y: 300 }, targets: [{ x: 1250, y: 120 }, { x: 1250, y: 300 }, { x: 1250, y: 620 }] },
  { side: "right", centre: { x: 1250, y: 400 }, targets: [{ x: 300, y: 100 }, { x: 300, y: 400 }, { x: 300, y: 700 }] },
];

/** The hull edge a shot leaves from (`VolleyLayer`: 0.42 of the slot's smaller side, towards the target). */
function edge(centre: { x: number; y: number }, to: { x: number; y: number }, size: number) {
  const len = Math.hypot(to.x - centre.x, to.y - centre.y) || 1;
  return { x: centre.x + ((to.x - centre.x) / len) * size * 0.42, y: centre.y + ((to.y - centre.y) / len) * size * 0.42 };
}

function inside(point: { x: number; y: number }, box: Box) {
  return (
    point.x >= box.x - box.w / 2 - 0.01 &&
    point.x <= box.x + box.w / 2 + 0.01 &&
    point.y >= box.y - box.h / 2 - 0.01 &&
    point.y <= box.y + box.h / 2 + 0.01
  );
}

describe("shot origin on the shooter's hull (T-0169)", () => {
  it("onHull keeps a point on the hull and pulls an outside one onto the hull ellipse", () => {
    const c = { x: 100, y: 100 };
    expect(onHull(c, { x: 110, y: 105 }, 80, 80)).toEqual({ x: 110, y: 105 });
    const pulled = onHull(c, { x: 100, y: 200 }, 80, 80);
    expect(pulled.x).toBeCloseTo(100);
    expect(pulled.y).toBeCloseTo(100 + 80 * HULL_REACH.y);
    // The direction is kept: a flank point stays on the flank.
    const flank = onHull(c, { x: 260, y: 160 }, 80, 80);
    expect(Math.sign(flank.x - c.x)).toBe(1);
    expect(Math.sign(flank.y - c.y)).toBe(1);
    // Unknown size (no layout): the point is kept.
    expect(onHull(c, { x: 500, y: 500 }, 0, 0)).toEqual({ x: 500, y: 500 });
  });

  for (const { name, look, w, h } of LOOKS) {
    it(`${name}: every shot, both sides, starts inside the shooter's box`, () => {
      for (const { centre, targets } of SIDES) {
        const box = { ...centre, w, h };
        for (const to of targets) {
          for (let shot = 0; shot < 8; shot += 1) {
            const from = originOf(edge(centre, to, Math.min(w, h)), to, Math.min(w, h), shot, look, box);
            expect(inside(from, box), `${name} shot ${shot} to ${to.x},${to.y}: ${from.x},${from.y}`).toBe(true);
          }
        }
      }
    });
  }

  it("still marks the relay shots, so their looks (eye, hatch, arc, sprout...) play on the hull", () => {
    const centre = { x: 300, y: 300 };
    const to = { x: 1200, y: 300 };
    const box = { ...centre, w: 95, h: 96 };
    expect(originOf(edge(centre, to, 95), to, 95, 1, { sdn: "2" }, box).relay).toBe(true);
    expect(originOf(edge(centre, to, 95), to, 95, 0, { sdn: "2" }, box).relay).toBe(false);
  });

  it("leaves the deliberate far points alone: Exile breach, Corsair blind spot, ram, slag rain", () => {
    const centre = { x: 300, y: 300 };
    const to = { x: 1200, y: 300 };
    const box = { ...centre, w: 75, h: 73 };
    for (const look of [{ dd: "exile:2" }, { ca: "corsair" }, { exo: "2" }, { proto: "2" }] as OriginLook[]) {
      const from = originOf(edge(centre, to, 73), to, 73, 1, look, box);
      expect(from.relay).toBe(true);
      expect(inside(from, box)).toBe(false);
    }
  });
});

describe("VolleyLayer draws the shot on the shooter (T-0169)", () => {
  /** Field boxes by `data-rect` (x, y, w, h of the top-left corner), everything else 0. */
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    (Element.prototype as unknown as { animate: unknown }).animate = vi.fn(() => ({}) as Animation);
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
      const raw = this.getAttribute("data-rect");
      const [x, y, w, h] = raw ? raw.split(",").map(Number) : [0, 0, 0, 0];
      return { x, y, left: x, top: y, width: w, height: h, right: x + w, bottom: y + h, toJSON: () => ({}) } as DOMRect;
    });
  });
  afterEach(() => {
    vi.restoreAllMocks();
    delete (Element.prototype as unknown as { animate?: unknown }).animate;
  });

  const bolt = (n: number, from: "left" | "right", baseType: string): Bolt => ({
    id: `v1-${from}-${n}`,
    from,
    hit: true,
    baseType,
    shot: n,
    delayMs: 100 + n * 50,
  });

  function draw(attrs: Record<string, string>, from: "left" | "right", base: string, async: string, w: number, h: number) {
    const shooter: Box = from === "left" ? { x: 300, y: 300, w, h } : { x: 1250, y: 300, w, h };
    const target: Box = from === "left" ? { x: 1250, y: 120, w: 87, h: 81 } : { x: 300, y: 120, w: 87, h: 81 };
    const rect = (b: Box) => `${b.x - b.w / 2},${b.y - b.h / 2},${b.w},${b.h}`;
    const volley: Volley = {
      id: 1,
      phase: "COMBAT",
      bolts: [0, 1, 2, 3].map((n) => bolt(n, from, base)),
      rolls: { left: [], right: [] },
      diceMs: 0,
    };
    const enemy = from === "left" ? "right" : "left";
    function Harness() {
      const ref = useRef<HTMLDivElement>(null);
      const [ready, setReady] = useState(false);
      useEffect(() => setReady(true), []);
      return (
        <div>
          <div ref={ref} data-field data-rect="0,0,1600,900">
            <div data-formation="left" />
            <div data-formation="right" />
            <div data-ship-side={from} data-ship-base={base} data-base={async} data-rect={rect(shooter)} {...attrs} />
            <div data-ship-side={enemy} data-ship-base="carrier" data-base="cv" data-rect={rect(target)} />
          </div>
          {ready && <VolleyLayer volley={volley} fieldRef={ref} ground={false} flight={null} />}
        </div>
      );
    }
    const { container } = render(<Harness />);
    return { container, shooter };
  }

  const CASES: { name: string; attrs: Record<string, string>; base: string; async: string; w: number; h: number }[] = [
    { name: "Hybrid Crystal Fighter II", attrs: { "data-hcf": "2" }, base: "fighter", async: "ff", w: 28, h: 34 },
    { name: "Saturn Engine II", attrs: { "data-ca": "se:2" }, base: "cruiser", async: "ca", w: 75, h: 73 },
    { name: "Advanced Carrier II", attrs: { "data-cv": "2" }, base: "carrier", async: "cv", w: 87, h: 81 },
    { name: "Super Dreadnought II", attrs: { "data-sdn": "2" }, base: "dreadnought", async: "dn", w: 95, h: 96 },
  ];

  for (const c of CASES) {
    for (const side of ["left", "right"] as const) {
      it(`${c.name} (${side}): every beam and muzzle, relay ones included, starts in the shooter's box`, () => {
        const { container, shooter } = draw(c.attrs, side, c.base, c.async, c.w, c.h);
        const starts = [...container.querySelectorAll<HTMLElement>(`.${styles.beam}, .${styles.muzzle}`)];
        expect(starts.length).toBeGreaterThanOrEqual(8);
        expect(container.querySelectorAll("[data-relay]")).toHaveLength(2);
        for (const el of starts) {
          const point = { x: Number.parseFloat(el.style.left), y: Number.parseFloat(el.style.top) };
          expect(inside(point, shooter), `${el.className} at ${point.x},${point.y}`).toBe(true);
        }
      });
    }
  }
});
