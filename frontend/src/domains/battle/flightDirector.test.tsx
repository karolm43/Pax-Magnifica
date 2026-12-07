import { act, render, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import { burnOf, depthOf, FlightDirector, useFlightDirector } from "./flightDirector";

/** jsdom has no layout and no Web Animations: the director then writes the pose of the moment. */
function scene(bases = ["ff", "ca"]) {
  const { container } = render(
    <div data-testid="field">
      <div>
        <div data-testid="formation" data-formation="left">
          {bases.map((base) => (
            <div key={base} data-ship-id={`${base}-0`} data-base={base} data-ship-base={base}>
              <span />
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
    for (const [key, value] of Object.entries(values)) Object.defineProperty(el, key, { value });
  };
  size(field, 1600, 800);
  size(formation, 700, 600, 0, 100);
  Object.defineProperty(formation, "offsetParent", { value: field });
  const ships = [...formation.querySelectorAll<HTMLElement>("[data-ship-id]")];
  ships.forEach((ship, i) => {
    size(ship, 60, 50, 400 - i * 200, 300);
    Object.defineProperty(ship, "offsetParent", { value: field });
  });
  return { field, formation, ships };
}
const places = (ships: HTMLElement[]) => ships.map((s) => s.style.getPropertyValue("translate"));
const HOME = "0.0px 0.0px";

describe("FlightDirector", () => {
  beforeEach(() => vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "performance"] }));
  afterEach(() => vi.useRealTimers());

  const start = (bases?: string[]) => {
    const { field, formation, ships } = scene(bases);
    const director = new FlightDirector();
    director.attach(field);
    director.sync("left", formation, true);
    return { director, formation, ships };
  };

  it("patrols, stands still in formation during a choice and patrols again afterwards", () => {
    const { director, ships } = start();
    vi.advanceTimersByTime(6000);
    const flying = places(ships);
    expect(flying.every((p) => p !== HOME)).toBe(true);

    director.setHold("left", true);
    vi.advanceTimersByTime(600);
    for (let i = 0; i < 20; i += 1) {
      expect(places(ships)).toEqual([HOME, HOME]);
      vi.advanceTimersByTime(300);
    }

    director.setHold("left", false);
    vi.advanceTimersByTime(6000);
    expect(places(ships).every((p) => p !== HOME)).toBe(true);
    director.detach();
  });

  it("stops where it is while a ship of the side is hovered", () => {
    const { director, ships } = start();
    vi.advanceTimersByTime(5000);
    director.setHover("left", true);
    vi.advanceTimersByTime(2000);
    const stopped = places(ships);
    vi.advanceTimersByTime(4000);
    expect(places(ships)).toEqual(stopped);
    director.setHover("left", false);
    vi.advanceTimersByTime(4000);
    expect(places(ships)).not.toEqual(stopped);
    director.detach();
  });

  it("keeps a war sun in its wormhole until its own formation has emerged", () => {
    // T-0160: the ordinary ships manoeuvre at `data-entered`; the war sun waits for `data-emerged`
    // (its 10 s emergence), so the two gates are tested apart.
    const { director, formation, ships } = start(["dn", "ws"]);
    vi.advanceTimersByTime(6000);
    const [dn, ws] = places(ships);
    expect(dn).not.toBe(HOME);
    expect(ws).toBe(HOME); // no `data-emerged`: still inside the wormhole, no patrol

    formation.setAttribute("data-emerged", "");
    vi.advanceTimersByTime(6000);
    expect(places(ships)[1]).not.toBe(HOME);
    director.detach();
  });

  it("only moves a ship and scales it evenly: no turn, no squeeze, and nothing on the hull", () => {
    const laid: { el: Element; frames: Keyframe[] }[] = [];
    const animate = vi.fn(function (this: Element, frames: Keyframe[]) {
      laid.push({ el: this, frames });
      return { startTime: 0, cancel: () => {} } as unknown as Animation;
    });
    Object.defineProperty(Element.prototype, "animate", { value: animate, configurable: true });
    try {
      const { director, ships } = start();
      vi.advanceTimersByTime(12_000);
      director.victory("left");
      vi.advanceTimersByTime(8000);
      expect(laid.length).toBeGreaterThan(20);
      for (const { el, frames } of laid) {
        expect(ships).toContain(el);
        for (const frame of frames) {
          expect(Object.keys(frame).sort()).toEqual(["scale", "translate"]);
          expect(String(frame.scale)).toMatch(/^[\d.]+$/);
          expect(Number(frame.scale)).toBeGreaterThan(0.93);
          expect(Number(frame.scale)).toBeLessThan(1.08);
        }
      }
      director.detach();
    } finally {
      Reflect.deleteProperty(Element.prototype, "animate");
    }
  });

  it("the plume is long in a dash, short and dim in a fall-back, weak when damaged", () => {
    const [go, rest, back] = [700, 0, -700].map((vf) => burnOf(vf, 0, false));
    expect(go.opacity).toBe(1);
    expect(go.length).toBeGreaterThan(rest.length * 3);
    expect(back.opacity).toBeLessThan(rest.opacity);
    expect(back.length).toBeLessThan(rest.length);
    expect(burnOf(700, 0, true).opacity).toBeLessThan(0.5);
    expect([depthOf(5000), depthOf(0), depthOf(-5000)]).toEqual([1.07, 1, 0.95]);
  });

  it("leaves nothing behind when it is switched off", () => {
    const { director, ships } = start();
    vi.advanceTimersByTime(5000);
    director.detach();
    expect(places(ships)).toEqual(["", ""]);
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
});
