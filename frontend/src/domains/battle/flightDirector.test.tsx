import { StrictMode } from "react";
import { act, render, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import { FlightDirector, useFlightDirector, type Entry } from "./flightDirector";
import type { Volley } from "./useBattleFx";
import type { Sides } from "./flightMath";

/** One side of the battle window as `BattleFleet` draws it: ship > hull > thrusters. jsdom has no layout. */
function scene(bases = ["ff", "ca"], align: "left" | "right" = "left", width = 1600) {
  const { container } = render(
    <div data-testid="field">
      <div>
        <div data-testid="formation" data-formation={align}>
          {bases.map((base, i) => (
            <div key={i} data-ship-id={`${base}-${i}`} data-base={base} data-ship-base={base}>
              <span data-hull="">
                {["drive", "bow", "ft", "fb", "at", "ab"].map((jet) => (
                  <span key={jet} data-jet={jet} />
                ))}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>,
  );
  const field = container.querySelector<HTMLElement>("[data-testid=field]")!;
  const formation = container.querySelector<HTMLElement>("[data-testid=formation]")!;
  const size = (el: Element, w: number, h: number, x = 0, y = 0) => {
    const values = { offsetWidth: w, offsetHeight: h, clientWidth: w, clientHeight: h, offsetLeft: x, offsetTop: y };
    for (const [key, value] of Object.entries(values)) Object.defineProperty(el, key, { value, configurable: true });
  };
  const resize = (w: number) => size(field, w, 800);
  resize(width);
  size(formation, 700, 600, 0, 100);
  Object.defineProperty(formation, "offsetParent", { value: field });
  const ships = [...formation.querySelectorAll<HTMLElement>("[data-ship-id]")];
  ships.forEach((ship, i) => {
    size(ship, 60, 50, 480 - i * 150, 300);
    Object.defineProperty(ship, "offsetParent", { value: field });
  });
  return { field, formation, ships, resize };
}
const place = (ship: HTMLElement) => (ship.style.getPropertyValue("translate").match(/-?[\d.]+/g) ?? []).map(Number);
const away = (ship: HTMLElement) => Math.hypot(...place(ship));

function start(bases?: string[], entry: Entry | null = null, width?: number, sunsAt?: Sides<number>) {
  const { field, formation, ships, resize } = scene(bases, "left", width);
  const director = new FlightDirector(sunsAt);
  director.attach(field);
  director.sync("left", formation, entry === null, entry);
  return { director, field, formation, ships, resize };
}

/** Records what the director lays, as the browser's Web Animations would play it. */
type Laid = { el: HTMLElement; frames: Keyframe[]; startTime: number; duration: number; fill: string; off: number };
function record() {
  const laid: Laid[] = [];
  Object.defineProperty(Element.prototype, "animate", {
    configurable: true,
    value(this: HTMLElement, frames: Keyframe[], { duration, fill }: { duration: number; fill: string }) {
      const a = { el: this, frames, startTime: 0, duration, fill, off: Infinity };
      laid.push(a);
      return Object.assign(a, { cancel: () => (a.off = performance.now()) });
    },
  });
  /** The pose of an element at `t`: the numbers of its two neighbouring frames, mixed. */
  const poseOf = (el: HTMLElement, prop: "translate" | "rotate", t: number, until = t) => {
    const a = laid.filter((x) => x.el === el && prop in x.frames[0] && x.startTime <= t && x.off >= until).at(-1);
    // Who does not move within a piece carries the pose in its style.
    if (!a) return el.style.getPropertyValue(prop).match(/-?[\d.]+/g)?.map(Number) ?? null;
    const x = Math.min(a.frames.length - 1, ((t - a.startTime) / a.duration) * (a.frames.length - 1));
    const at = (i: number) => String(a.frames[Math.min(i, a.frames.length - 1)][prop]).match(/-?[\d.]+/g)!.map(Number);
    const i = Math.floor(x);
    return at(i).map((v, k) => v + (at(i + 1)[k] - v) * (x - i));
  };
  return { laid, poseOf };
}

const volley = (id: number): Volley => ({
  id,
  phase: "COMBAT",
  rolls: { left: [], right: [] },
  diceMs: 0,
  bolts: [{ id: "a", from: "left", hit: true, baseType: "ca", shot: 0, delayMs: 1800 }],
});

beforeEach(() => vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "performance"] }));
afterEach(() => {
  vi.useRealTimers();
  Reflect.deleteProperty(Element.prototype, "animate");
});

describe("FlightDirector", () => {
  it("flies its drill, stands in formation, nose to the enemy, during a choice, and flies again afterwards", () => {
    const { director, ships } = start(["ff", "ca", "dn"]);
    const hulls = ships.map((s) => s.querySelector<HTMLElement>("[data-hull]")!);
    const far = ships.map(() => 0);
    const watch = (ms: number) => {
      for (let t = 0; t < ms; t += 200) {
        vi.advanceTimersByTime(200);
        ships.forEach((s, i) => (far[i] = Math.max(far[i], away(s))));
      }
    };
    watch(24_000);
    for (const f of far) expect(f).toBeGreaterThan(2);

    director.setHold("left", true);
    vi.advanceTimersByTime(4000);
    for (let i = 0; i < 20; i += 1) {
      for (const s of ships) expect(away(s)).toBeLessThan(0.5);
      for (const h of hulls) expect(Math.abs(parseFloat(h.style.getPropertyValue("rotate") || "0"))).toBeLessThan(0.5);
      vi.advanceTimersByTime(300);
    }

    director.setHold("left", false);
    far.fill(0);
    watch(24_000);
    for (const f of far) expect(f).toBeGreaterThan(2);
    director.detach();
  });

  it("stops where it is while a ship of the side is hovered", () => {
    const { director, ships } = start(["ff"]);
    vi.advanceTimersByTime(2900);
    director.setHover("left", true);
    vi.advanceTimersByTime(3000);
    const stopped = place(ships[0]);
    vi.advanceTimersByTime(4000);
    place(ships[0]).forEach((v, i) => expect(v).toBeCloseTo(stopped[i], 0));
    director.setHover("left", false);
    vi.advanceTimersByTime(3000);
    expect(Math.hypot(...place(ships[0]).map((v, i) => v - stopped[i]))).toBeGreaterThan(1);
    director.detach();
  });

  it("a war sun on its way is out of the drill and out of the battle until it is there", () => {
    const { director, ships } = start(["dn", "ws"]);
    director.setRide(ships[1], () => ({ f: -80, l: 0 }));
    // Its hull rides (`WarSunArrival.tsx`); the ship itself keeps its slot. Effects find it on its way.
    let far = 0;
    for (let i = 0; i < 100; i += 1) {
      vi.advanceTimersByTime(200);
      far = Math.max(far, away(ships[1]));
    }
    expect(far).toBeLessThan(0.5);
    expect(director.locate(ships[1], 0)!.x).toBeCloseTo(480 - 150 + 30 - 80, 0);

    director.setRide(ships[1], null);
    for (let i = 0; i < 100; i += 1) {
      vi.advanceTimersByTime(200);
      far = Math.max(far, away(ships[1]));
    }
    expect(far).toBeGreaterThan(1);
    director.detach();
  });

  it("the ship only moves, the hull only turns, the flames only burn: nothing is squeezed or tilted", () => {
    const { laid } = record();
    const { director, ships } = start(["ff", "ca", "dn"]);
    vi.advanceTimersByTime(16_000);
    director.launch(volley(1), () => 700);
    vi.advanceTimersByTime(6000);
    director.victory("left");
    vi.advanceTimersByTime(8000);
    expect(laid.length).toBeGreaterThan(40);
    for (const { el, frames } of laid) {
      const keys = [...new Set(frames.flatMap((f) => Object.keys(f)))].sort();
      if (ships.includes(el)) expect(keys).toEqual(["translate"]);
      else if (el.dataset.hull !== undefined) expect(keys).toEqual(["rotate"]);
      else expect([el.dataset.jet !== undefined, keys]).toEqual([true, ["opacity", "scale"]]);
    }
    director.detach();
  });

  it("no jump between two pieces of a flight, whatever happens in between", () => {
    const { poseOf } = record();
    const { director, ships, formation } = start(["ff", "ca", "dn"]);
    const events: Record<number, () => void> = {
      40: () => director.setHover("left", true),
      60: () => director.setHover("left", false),
      150: () => director.gate("left", { x: 200, y: 300 }, performance.now() + 500, performance.now() + 2000, 400),
      260: () => director.launch(volley(7), () => 700),
      300: () => director.setHold("left", true),
      400: () => director.setHold("left", false),
      450: () => director.setSettling(true),
      470: () => director.setSettling(false),
      520: () => director.victory("left"),
      560: () => {
        ships[1].setAttribute("data-dying", "");
        director.sync("left", formation, true);
      },
      570: () => {
        ships[2].setAttribute("data-leaving", "");
        director.sync("left", formation, true);
      },
    };
    const top = { ff: 1300, ca: 420, dn: 420 } as Record<string, number>;
    for (let i = 0; i < 640; i += 1) {
      const t = performance.now();
      const before = ships.map((s) => [poseOf(s, "translate", t), poseOf(s.firstElementChild as HTMLElement, "rotate", t)]);
      events[i]?.();
      vi.advanceTimersByTime(20);
      ships.forEach((s, k) => {
        const base = s.dataset.base!;
        const [a, turn] = before[k];
        // The same moment in the piece that was laid since: the frames meet.
        const b = poseOf(s, "translate", performance.now());
        expect(b, `${base} at ${i}`).not.toBeNull();
        expect(Math.hypot(b![0] - a![0], b![1] - a![1]), `${base} at step ${i}`).toBeLessThan(top[base] * 0.02 + 0.3);
        const now = poseOf(s.firstElementChild as HTMLElement, "rotate", performance.now());
        const off = Math.abs((now?.[0] ?? 0) - (turn?.[0] ?? 0)) % 360;
        expect(Math.min(off, 360 - off), `${base} turns at step ${i}`).toBeLessThan(9);
      });
    }
    director.detach();
  });

  it("a piece shows its first pose also in a frame that is a little older, so no ship is seen in its slot", () => {
    const { laid } = record();
    const of = new Map([["ff-0", { from: 0, land: 2900 }], ["dn-1", { from: 600, land: 5300 }]]);
    const { director, ships } = start(["ff", "dn"], { at: performance.now() + 200, of });
    for (const ship of ships) {
      const first = laid.find((a) => a.el === ship)!;
      expect(first.fill).toBe("both");
      // Beyond the edge of the screen: nobody is seen before it sets out.
      expect(parseFloat(String(first.frames[0].translate))).toBeLessThan(-300);
    }
    director.detach();
  });

  it("a thruster that stays dark gets no animation, a lit one goes from dark to dark in one", () => {
    const { laid } = record();
    const { director, ships } = start(["ca", "dn", "ff"]);
    vi.advanceTimersByTime(40_000);
    const jets = laid.filter((a) => a.el.dataset.jet !== undefined);
    const moves = laid.filter((a) => ships.includes(a.el));
    expect(jets.length).toBeGreaterThan(5);
    // A hull that keeps its angle within a piece is not animated either.
    const turns = laid.filter((a) => a.el.dataset.hull !== undefined);
    expect(turns.length).toBeLessThan(moves.length);
    for (const { frames } of turns) {
      const angles = frames.map((f) => parseFloat(String(f.rotate)));
      expect(Math.max(...angles) - Math.min(...angles)).toBeGreaterThan(0.18);
    }
    // Six thrusters for each piece of path; most of them never fire in it.
    expect(jets.length).toBeLessThan(moves.length * 3);
    for (const { frames, fill, duration } of jets) {
      expect(frames.some((f) => Number(f.opacity) > 0)).toBe(true);
      expect(["backwards", "none"]).toContain(fill);
      if (fill === "none") expect(Number(frames[0].opacity)).toBe(0);
      expect(duration).toBeGreaterThan(0);
    }
    // Never two on one thruster in the same piece.
    const pieces = jets.map((a) => `${ships.indexOf(a.el.closest("[data-ship-id]")!)}${a.el.dataset.jet}@${a.off}`);
    expect(new Set(pieces).size).toBe(pieces.length);
    director.detach();
  });

  it("a ship that stands still has no running animation, and it stands where it stopped", () => {
    const { laid } = record();
    const { director, ships } = start(["ff", "ca", "dn"]);
    vi.advanceTimersByTime(8000);
    director.setHold("left", true);
    vi.advanceTimersByTime(12_000);
    laid.length = 0;
    vi.advanceTimersByTime(5000);
    expect(laid.filter((a) => ships.includes(a.el) || a.el.dataset.hull !== undefined)).toEqual([]);
    for (const s of ships) expect(away(s)).toBeLessThan(0.5);
    director.detach();
  });

  it("every ship has its reserve when the next piece is laid, whatever its seed, on the way in and in the quiet", () => {
    const { laid } = record();
    const bases = Array.from({ length: 60 }, (_, i) => ["ff", "ca", "dn"][i % 3]);
    const now = performance.now();
    const of = new Map(bases.map((base, i) => [`${base}-${i}`, { from: i * 20, land: 3000 + i * 37 }]));
    const { director, formation, ships } = start(bases, { at: now, of });
    vi.advanceTimersByTime(6000);
    director.sync("left", formation, true);
    vi.advanceTimersByTime(20_000);
    // A piece goes when the next one is laid, also when that one is no animation.
    const moves = laid.filter((a) => ships.includes(a.el) && a.off < Infinity);
    expect(new Set(moves.map((a) => a.el)).size).toBe(60);
    expect(Math.min(...moves.map((a) => a.startTime + a.duration - a.off))).toBeGreaterThanOrEqual(800);
    director.detach();
  });

  it("after an event that starts everybody at once the next pieces are not all laid in the same tick", () => {
    const { laid } = record();
    const { director, ships } = start(["ff", "ff", "ca", "ca", "dn", "dn", "dn", "dn"]);
    laid.length = 0;
    vi.advanceTimersByTime(2400);
    const ticks = new Map<number, number>();
    for (const a of laid.filter((x) => ships.includes(x.el))) ticks.set(a.startTime, (ticks.get(a.startTime) ?? 0) + 1);
    expect(ticks.size).toBeGreaterThan(3);
    expect(Math.max(...ticks.values())).toBeLessThan(ships.length / 2 + 1);
    director.detach();
  });

  it("a window that changes its size in the middle of a scene: the ships fly on with the thrust of the new one", () => {
    /** How far the ships have run three seconds after the retreat was called. */
    const flee = (from: number, to: number) => {
      const { director, formation, ships, resize } = start(["ca", "dn"], null, from);
      const enemy = scene([], "right", from).formation;
      director.setHold("left", true);
      director.sync("right", enemy, true);
      vi.advanceTimersByTime(3000);
      if (to !== from) {
        resize(to);
        // The other side reads the new field first.
        director.sync("right", enemy, true);
        director.sync("left", formation, true);
        vi.advanceTimersByTime(3000);
      }
      for (const s of ships) s.setAttribute("data-leaving", "");
      director.sync("left", formation, true);
      vi.advanceTimersByTime(3000);
      const way = ships.map((s) => director.locate(s, 0)!.x);
      director.detach();
      return way.map((x, i) => 510 - i * 150 - x);
    };
    const [resized, small, large] = [flee(2400, 1400), flee(1400, 1400), flee(2400, 2400)];
    small.forEach((way, i) => {
      expect(Math.abs(resized[i] - way), `ship ${i}`).toBeLessThan(way * 0.06);
      expect(large[i]).toBeGreaterThan(way * 1.3);
    });
  });

  it("plans a volley once, however often the effect runs (StrictMode)", () => {
    const { director } = start(["ca"]);
    const enemy = scene(["dn"], "right");
    director.sync("right", enemy.formation, true);
    const shots = director.launch(volley(9), () => 700);
    expect(shots).toHaveLength(1);
    expect(director.launch(volley(9), () => 700)).toBe(shots);
    director.detach();
  });

  it("leaves nothing behind when it is switched off", () => {
    const { director, ships } = start();
    vi.advanceTimersByTime(5000);
    director.detach();
    for (const ship of ships) {
      for (const el of [ship, ...ship.querySelectorAll<HTMLElement>("*")]) {
        for (const p of ["translate", "rotate", "scale", "opacity"]) expect(el.style.getPropertyValue(p)).toBe("");
      }
    }
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe("useFlightDirector", () => {
  const settings = useSettingsStore.getState().settings;
  const set = (change: Partial<typeof settings>) =>
    act(() => useSettingsStore.setState({ settings: { ...settings, ...change } }));
  afterEach(() => {
    vi.unstubAllGlobals();
    set({});
  });
  const flies = () => {
    const field = document.createElement("div");
    const { result, unmount } = renderHook(() => useFlightDirector(field));
    const on = result.current !== null;
    unmount();
    return on;
  };

  it("flies only with full faction animations", () => {
    set({ factionFx: "full" });
    expect(flies()).toBe(true);
    set({ factionFx: "short" });
    expect(flies()).toBe(false);
    set({ factionFx: "off" });
    expect(flies()).toBe(false);
  });

  it("no manoeuvres with reduced motion", () => {
    vi.stubGlobal("matchMedia", () => ({
      matches: true,
      addEventListener: () => {},
      removeEventListener: () => {},
    }));
    expect(flies()).toBe(false);
  });

  it("StrictMode mounts twice, but only one director keeps its timer", () => {
    set({ factionFx: "full" });
    const field = document.createElement("div");
    const { result, unmount } = renderHook(() => useFlightDirector(field), { wrapper: StrictMode });
    expect(result.current).not.toBeNull();
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
});
