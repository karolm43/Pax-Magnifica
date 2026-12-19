import { createElement, useRef } from "react";
import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useScrollToReplayHighlight } from "./useScrollToReplayHighlight";

vi.mock("@/state/useGameContext", () => ({
  useMapReplay: () => ({ active: true, focusPosition: "42", key: 0 }),
}));

function Harness() {
  const ref = useRef<HTMLDivElement>(null);
  useScrollToReplayHighlight(ref);
  return createElement(
    "div",
    { ref, "data-testid": "container" },
    createElement(
      "div",
      { id: "tile-42" },
      createElement("div", { "data-map-tile-visual": "true", "data-testid": "visual" }),
    ),
  );
}

const rect = (left: number, top: number, width: number, height: number) =>
  ({
    left,
    top,
    width,
    height,
    right: left + width,
    bottom: top + height,
    x: left,
    y: top,
    toJSON: () => ({}),
  }) as DOMRect;

let frames: FrameRequestCallback[] = [];

beforeEach(() => {
  frames = [];
  vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
    frames.push(cb);
    return 1;
  });
  vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => {});
});

afterEach(() => {
  document.body.innerHTML = "";
  document.documentElement.style.removeProperty("--ui-scale");
  vi.restoreAllMocks();
});

type LayoutBox = { left: number; top: number; width: number; height: number };

function setup({
  railWidth,
  scale = 1,
  target = { left: 1800, top: 600, width: 100, height: 100 },
}: {
  railWidth: number | null;
  scale?: number;
  target?: LayoutBox;
}) {
  document.documentElement.style.setProperty("--ui-scale", String(scale));
  const { getByTestId } = render(createElement(Harness));
  const container = getByTestId("container");
  const visual = getByTestId("visual");
  // All mock rects are client px, scaled from the layout-px boxes.
  container.getBoundingClientRect = () => rect(0, 0, 1900 * scale, 1000 * scale);
  visual.getBoundingClientRect = () =>
    rect(
      target.left * scale,
      target.top * scale,
      target.width * scale,
      target.height * scale,
    );
  const scrollTo = vi.fn();
  container.scrollTo = scrollTo as unknown as typeof container.scrollTo;
  if (railWidth !== null) {
    const rail = document.createElement("div");
    rail.setAttribute("data-activity-rail", "");
    rail.getBoundingClientRect = () =>
      rect((1900 - railWidth) * scale, 0, railWidth * scale, 1000 * scale);
    document.body.appendChild(rail);
  }
  act(() => {
    for (const frame of frames) frame(0);
  });
  return { scrollTo };
}

describe("useScrollToReplayHighlight map band (T-0762)", () => {
  it.each([
    { scale: 0.85, label: "0.85 UI scale" },
    { scale: 1.25, label: "1.25 UI scale" },
    { scale: 1, label: "unit UI scale" },
  ])(
    "centres the highlight in the map band left of the Activity rail at $label",
    ({ scale }) => {
      const { scrollTo } = setup({ railWidth: 380, scale });
      expect(scrollTo).toHaveBeenCalledTimes(1);
      const options = scrollTo.mock.calls[0][0] as ScrollToOptions;
      // Highlight centre x=1850; band centre (1900 - 380) / 2 = 760.
      expect(options.left).toBeCloseTo(1850 - 760, 5);
      // Vertical unchanged: tile centre y=650, viewport centre 500.
      expect(options.top).toBeCloseTo(150, 5);
    },
  );

  it("keeps the full viewport centre when no Activity rail is present", () => {
    const { scrollTo } = setup({ railWidth: null });
    expect(scrollTo).toHaveBeenCalledTimes(1);
    const options = scrollTo.mock.calls[0][0] as ScrollToOptions;
    // Full viewport centre 950; highlight centre x=1850.
    expect(options.left).toBeCloseTo(900, 5);
    expect(options.top).toBeCloseTo(150, 5);
  });

  it("scrolls a highlight lying under the Activity rail into the map band", () => {
    // x=1600..1700 is inside the full viewport but under the 380px rail (band width 1520).
    const { scrollTo } = setup({
      railWidth: 380,
      target: { left: 1600, top: 600, width: 100, height: 100 },
    });
    expect(scrollTo).toHaveBeenCalledTimes(1);
    const options = scrollTo.mock.calls[0][0] as ScrollToOptions;
    // Highlight centre x=1650; band centre 760.
    expect(options.left).toBeCloseTo(890, 5);
    expect(options.top).toBeCloseTo(150, 5);
  });

  it("clamps the scroll target to the start of the map", () => {
    const { scrollTo } = setup({
      railWidth: 380,
      target: { left: 50, top: 600, width: 100, height: 100 },
    });
    expect(scrollTo).toHaveBeenCalledTimes(1);
    const options = scrollTo.mock.calls[0][0] as ScrollToOptions;
    expect(options.left).toBe(0);
  });
});
