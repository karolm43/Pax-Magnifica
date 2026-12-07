import { render } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { playBattleSound } from "./battleSound";
import { VolleyLayer, unitShotSound } from "./BattleVolley";
import type { Bolt, Volley } from "./useBattleFx";

vi.mock("./battleSound", () => ({ playBattleSound: vi.fn() }));

/**
 * T-0159: the Hybrid Crystal Fighter (I and II) and the Advanced Carrier II drop pod get their own
 * shot sounds out of the existing samples; every other shooter keeps the generic kind -> sound map.
 */

const bolt = (n: number, baseType: string): Bolt => ({
  id: `v1-right-${n}`,
  from: "right",
  hit: true,
  baseType,
  shot: n,
  delayMs: 10 + n * 10,
});

function drawVolley(attr: { cv?: string; hcf?: string }, base: { ship: string; async: string }) {
  const volley: Volley = {
    id: 1,
    phase: "COMBAT",
    bolts: [0, 1, 2, 3].map((n) => bolt(n, base.ship)),
    rolls: { left: [], right: [] },
    diceMs: 0,
  };
  function Harness() {
    const ref = useRef<HTMLDivElement>(null);
    const [ready, setReady] = useState(false);
    useEffect(() => setReady(true), []);
    return (
      <div>
        <div ref={ref} data-field>
          <div data-formation="left" />
          <div data-formation="right" />
          <div
            data-ship-side="right"
            data-ship-base={base.ship}
            data-base={base.async}
            data-cv={attr.cv}
            data-hcf={attr.hcf}
          />
          <div data-ship-side="left" data-ship-base="dreadnought" data-base="dn" />
        </div>
        {ready && <VolleyLayer volley={volley} fieldRef={ref} ground={false} flight={null} />}
      </div>
    );
  }
  render(<Harness />);
}

const calls = () => vi.mocked(playBattleSound).mock.calls;
const named = (name: string) => calls().filter(([n]) => n === name);

const FF = { ship: "fighter", async: "ff" };
const CV = { ship: "carrier", async: "cv" };

describe("U1 shot sounds", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.mocked(playBattleSound).mockClear();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    (Element.prototype as unknown as { animate: unknown }).animate = vi.fn(() => ({}) as Animation);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    delete (Element.prototype as unknown as { animate?: unknown }).animate;
  });

  it("maps only the crystal fighter and the carrier II pod to their own sample", () => {
    // Hybrid Crystal Fighter I and II: a light, glassy laser, quieter than a capital ship.
    expect(unitShotSound({ hcf: "1" })).toEqual({ name: "laser", gain: 0.45, rate: 1.3 });
    expect(unitShotSound({ hcf: "2" })).toEqual({ name: "laser", gain: 0.45, rate: 1.3 });
    // The II's off-hull shots are the same crystal sliver, not a pod.
    expect(unitShotSound({ hcf: "2", relay: true })).toEqual({ name: "laser", gain: 0.45, rate: 1.3 });
    // Only the II's off-hull drop pod is a pod; the I assault boat and the on-hull II boat are not.
    expect(unitShotSound({ cv: "2", relay: true })).toEqual({ name: "dropPod", gain: 0.4 });
    expect(unitShotSound({ cv: "2" })).toBeNull();
    expect(unitShotSound({ cv: "1", relay: true })).toBeNull();
    expect(unitShotSound({})).toBeNull();
  });

  it("plays the crystal fighter's laser at gain 0.45 / rate 1.3 for every die", () => {
    drawVolley({ hcf: "1" }, FF);
    vi.advanceTimersByTime(200);
    const shots = named("laser");
    expect(shots).toHaveLength(4);
    for (const [, opts] of shots) expect(opts).toMatchObject({ gain: 0.45, rate: 1.3 });
    // Never the shared heavy plasma of the other ships.
    expect(named("plasma")).toHaveLength(0);
  });

  it("plays a dropPod on each Advanced Carrier II pod and a flak on each of its two bursts", () => {
    drawVolley({ cv: "2" }, CV);
    // Launches at 10/20/30/40 ms; shots 1 and 3 are the pods. The other two are assault boats.
    vi.advanceTimersByTime(50);
    expect(named("dropPod")).toHaveLength(2);
    for (const [, opts] of named("dropPod")) expect(opts).toMatchObject({ gain: 0.4 });
    expect(named("plasma")).toHaveLength(2);
    // Each pod crosses two gun bursts: delay + 0.36 s and + 0.56 s (as drawn by T-0146).
    expect(named("flak")).toHaveLength(0);
    vi.advanceTimersByTime(350);
    expect(named("flak")).toHaveLength(2);
    vi.advanceTimersByTime(200);
    expect(named("flak")).toHaveLength(4);
    for (const [, opts] of named("flak")) expect(opts).toMatchObject({ gain: 0.25 });
  });

  it("keeps the Advanced Carrier I assault boat on the old sound", () => {
    drawVolley({ cv: "1" }, CV);
    vi.advanceTimersByTime(50);
    expect(named("plasma")).toHaveLength(4);
    expect(named("dropPod")).toHaveLength(0);
    vi.advanceTimersByTime(600);
    expect(named("flak")).toHaveLength(0);
  });

  it("keeps a plain fighter on the old listen", () => {
    drawVolley({}, FF);
    vi.advanceTimersByTime(200);
    expect(named("dropPod")).toHaveLength(0);
    expect(named("flak")).toHaveLength(0);
    // The generic mapping: every third die is a laser, the rest plasma, both at the plain gain.
    const launches = calls()
      .filter(([n]) => n === "laser" || n === "plasma")
      .map(([n]) => n);
    expect(launches).toEqual(["laser", "plasma", "plasma", "laser"]);
    for (const [, opts] of named("laser")) expect(opts).toMatchObject({ gain: 0.55 });
    expect(named("laser").every(([, opts]) => !(opts && "rate" in opts))).toBe(true);
  });
});
