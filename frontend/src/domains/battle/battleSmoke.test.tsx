import { render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BattleSmoke } from "./BattleSmoke";

/**
 * T-0052: the smoke layer is mounted in the commit that inserts every beam of a volley. Reading
 * `clientWidth` there forced one more layout of the whole battle page (~30 ms in a 25 v 25 roll,
 * measured), so the size now comes from the volley's own single measurement.
 */

const gradient = { addColorStop: vi.fn() };

function fakeContext() {
  return {
    setTransform: vi.fn(),
    clearRect: vi.fn(),
    drawImage: vi.fn(),
    beginPath: vi.fn(),
    arc: vi.fn(),
    fill: vi.fn(),
    createRadialGradient: vi.fn(() => gradient),
    globalAlpha: 1,
    fillStyle: "",
  };
}

let layoutReads = 0;

afterEach(() => {
  vi.restoreAllMocks();
  delete (HTMLCanvasElement.prototype as unknown as Record<string, unknown>).clientWidth;
  delete (HTMLCanvasElement.prototype as unknown as Record<string, unknown>).clientHeight;
  layoutReads = 0;
});

function spyOnLayout() {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(
    () => fakeContext() as unknown as CanvasRenderingContext2D,
  );
  // Any layout read of the canvas - what the old code did twice - is counted here.
  for (const side of ["clientWidth", "clientHeight"] as const) {
    Object.defineProperty(HTMLCanvasElement.prototype, side, {
      configurable: true,
      get() {
        layoutReads += 1;
        return 10;
      },
    });
  }
}

const trail = { from: { x: 0, y: 0 }, bend: { x: 10, y: 10 }, to: { x: 20, y: 20 }, delayMs: 0 };

describe("BattleSmoke", () => {
  it("sizes the canvas from the size it is given, without reading the layout", () => {
    spyOnLayout();
    const { container } = render(
      <BattleSmoke trails={[trail]} flightMs={1300} size={{ width: 800, height: 400 }} />,
    );
    const canvas = container.querySelector("canvas");
    expect(canvas).not.toBeNull();
    expect(canvas!.width).toBe(Math.round(800 * (window.devicePixelRatio || 1)));
    expect(canvas!.height).toBe(Math.round(400 * (window.devicePixelRatio || 1)));
    expect(layoutReads).toBe(0);
  });

  it("stays empty and measures nothing when there is nothing to smoke", () => {
    spyOnLayout();
    const { container } = render(
      <BattleSmoke trails={[]} flightMs={1300} size={{ width: 800, height: 400 }} />,
    );
    expect(container.querySelector("canvas")!.width).toBe(300); // jsdom default, untouched
    expect(layoutReads).toBe(0);
  });
});
