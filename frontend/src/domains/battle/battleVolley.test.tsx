import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { VolleyLayer } from "./BattleVolley";
import type { FlightDirector } from "./flightDirector";
import type { PlannedShot } from "./manoeuvres";
import type { Bolt, Volley } from "./useBattleFx";

/**
 * T-0052 review: a plan shorter than the salvo (a side missing in the flight director) must not
 * swallow the bolts the planner did not place - they are drawn from the DOM, as before. AFB still
 * draws nothing at all when the enemy has no fighters.
 */

const bolt = (n: number): Bolt => ({
  id: `v1-left-${n}`,
  from: "left",
  hit: n % 2 === 0,
  baseType: "destroyer",
  shot: n,
  delayMs: 100 + n * 50,
});

const volley = (bolts: Bolt[], phase: Volley["phase"] = "COMBAT"): Volley => ({
  id: 1,
  phase,
  bolts,
  rolls: { left: [], right: [] },
  diceMs: 0,
});

/** A director that placed only the shots it is given. */
function flightWith(shots: PlannedShot[], els: { shooter: Element; target: Element }) {
  return {
    launch: () => shots,
    element: (key: string) => (key === shots[0]?.shooter ? els.shooter : els.target),
  } as unknown as FlightDirector;
}

/**
 * The battle field first, the volley layer in the next commit - the app mounts them the same way
 * (the layer appears when the roll arrives), and the field ref has to be attached by then.
 */
function draw(v: Volley, flight: FlightDirector | null, enemies = ["destroyer"]) {
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref} data-field>
          <div data-formation="left" />
          <div data-formation="right" />
          <div data-ship-side="left" data-ship-base="destroyer" data-base="destroyer" />
          <div data-ship-side="left" data-ship-base="destroyer" data-base="destroyer" />
          {enemies.map((base) => (
            <div key={base} data-ship-side="right" data-ship-base={base} data-base={base} />
          ))}
        </div>
        {ready && <VolleyLayer volley={v} fieldRef={ref} ground={false} flight={flight} />}
      </div>
    );
  }
  return render(<Harness />).container;
}

describe("VolleyLayer - a plan shorter than the salvo", () => {
  beforeEach(() => {
    // jsdom has no 2D canvas: the smoke layer bails out instead of printing "Not implemented".
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  afterEach(() => vi.restoreAllMocks());

  it("draws every bolt, also the ones the director did not place", () => {
    const bolts = [bolt(0), bolt(1)];

    // No flight director at all: every shot comes from the DOM.
    const allFromDom = draw(volley(bolts), null);
    expect(allFromDom.querySelectorAll("[data-kind]")).toHaveLength(2);

    const shooter = allFromDom.querySelector('[data-ship-side="left"]')!;
    const target = allFromDom.querySelector('[data-ship-side="right"]')!;
    const onlyFirst: PlannedShot = {
      bolt: bolts[0],
      shooter: "left-0",
      target: "right-0",
      from: { x: 10, y: 10 },
      to: { x: 300, y: 40 },
      delayMs: 120,
    };
    // One shot from the plan, the other still drawn from the DOM - none lost.
    const short = draw(volley(bolts), flightWith([onlyFirst], { shooter, target }));
    expect(short.querySelectorAll("[data-kind]")).toHaveLength(2);
  });

  it("a war sun still in its wormhole is not hit while there is another ship", () => {
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
      const x = { ws: 5000, destroyer: 900 }[(this as HTMLElement).dataset.base ?? ""] ?? 0;
      return { left: x, right: x + 60, top: 0, bottom: 60, width: 60, height: 60, x, y: 0, toJSON: () => ({}) } as DOMRect;
    });
    const far = (v: Volley) =>
      [...draw(v, null, ["ws", "destroyer"]).querySelectorAll("*")].some((el) => /\b(49|50)\d\d(\.\d+)?px/.test(el.getAttribute("style") ?? ""));
    const random = vi.spyOn(Math, "random").mockReturnValue(0);
    expect(far(volley([bolt(0)]))).toBe(true);
    expect(far({ ...volley([bolt(0)]), sunless: ["right"] })).toBe(false);
    random.mockRestore();
  });

  it("still draws nothing for AFB without enemy fighters", () => {
    const bolts = [bolt(0), bolt(1)];
    expect(draw(volley(bolts, "AFB"), null).querySelectorAll("[data-kind]")).toHaveLength(0);
  });
});
