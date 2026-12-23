import { afterEach, describe, expect, it, vi } from "vitest";
import {
  activityRailWidth,
  mapBand,
} from "@/state/activityRail";
import { focusSearchHit } from "@/domains/search/searchHits";
import { boardGeometry } from "./PannableMapView";

function activityWidthFor(layoutWidth: number): number {
  return Math.min(380, Math.max(340, 0.19 * layoutWidth));
}

describe("mapBand", () => {
  it("uses the full map area when Activity is closed", () => {
    expect(mapBand(2364, 0)).toEqual({
      left: 0,
      right: 2364,
      width: 2364,
      centre: 1182,
    });
  });

  it("ends the band at the Activity glass when it is open", () => {
    expect(mapBand(2364, 380)).toEqual({
      left: 0,
      right: 1984,
      width: 1984,
      centre: 992,
    });
  });

  it("does not go negative when the band is narrower than the rail", () => {
    expect(mapBand(300, 380).width).toBe(0);
  });
});

describe("boardGeometry axis", () => {
  it("stands the axis on the middle of the window, after the travel to its left", () => {
    const geom = boardGeometry(
      {
        width: 2565,
        height: 2500,
        bleed: { top: 0, right: 0, bottom: 0, left: 0 },
        bounds: { left: 200, right: 2625, top: 100, bottom: 2400 },
      },
      2965,
      0.75,
      undefined,
      1400,
    );
    // The farther side: 2965 - 1400 = 1565 unscaled, 1173.75 at this zoom.
    expect(geom.travel).toContain("1173.75px");
    expect(geom.margins.marginLeft).toBe(`calc(var(--vw-ui) / 2 - 1050px + ${geom.travel})`);
  });
});

const rect = (left: number, top: number, width: number, height: number) =>
  ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect;

describe("activityRailWidth", () => {
  afterEach(() => {
    document.body.innerHTML = "";
    document.documentElement.style.removeProperty("--ui-scale");
  });

  it.each([
    { scale: 0.85, railLayout: 340 },
    { scale: 1.25, railLayout: 380 },
  ])(
    "reads the glass in layout px at --ui-scale $scale",
    ({ scale, railLayout }) => {
      document.documentElement.style.setProperty("--ui-scale", String(scale));
      document.body.innerHTML = `<div data-activity-rail></div>`;
      const rail = document.querySelector<HTMLElement>("[data-activity-rail]")!;
      rail.getBoundingClientRect = () => rect(0, 0, railLayout * scale, 1000 * scale);
      expect(activityRailWidth()).toBeCloseTo(railLayout, 5);
    },
  );

  it("is zero under a fullscreen overlay (CSS zeroes --activity-w)", () => {
    document.body.innerHTML = `<div data-activity-rail></div><div data-fullscreen-overlay></div>`;
    const rail = document.querySelector<HTMLElement>("[data-activity-rail]")!;
    rail.getBoundingClientRect = () => rect(0, 0, 456, 1250);
    expect(activityRailWidth()).toBe(0);
  });
});

describe("focusSearchHit in the map band", () => {
  afterEach(() => {
    document.body.innerHTML = "";
    document.documentElement.style.removeProperty("--ui-scale");
    vi.restoreAllMocks();
  });

  function setup({
    railWidth,
    scale = 1,
    layoutWidth = 1920,
    layoutHeight = 1000,
  }: {
    railWidth: number | null;
    scale?: number;
    layoutWidth?: number;
    layoutHeight?: number;
  }) {
    document.documentElement.style.setProperty("--ui-scale", String(scale));
    document.body.innerHTML = `
      ${railWidth === null ? "" : "<div data-activity-rail></div>"}
      <div data-table-scroller>
        <div data-search-key="planet:jord" data-search-scope="map"></div>
      </div>`;
    const scroller = document.querySelector<HTMLElement>("[data-table-scroller]")!;
    const hit = document.querySelector<HTMLElement>("[data-search-scope]")!;
    const rail = document.querySelector<HTMLElement>("[data-activity-rail]");
    // Everything below is in client px: scaled from the layout-px boxes.
    const mapRect = rect(0, 0, layoutWidth * scale, layoutHeight * scale);
    scroller.getBoundingClientRect = () => mapRect;
    hit.getBoundingClientRect = () =>
      rect(1000 * scale, 500 * scale, 100 * scale, 100 * scale);
    if (rail && railWidth !== null) {
      rail.getBoundingClientRect = () =>
        rect((layoutWidth - railWidth) * scale, 0, railWidth * scale, layoutHeight * scale);
    }
    const scrollTo = vi.fn();
    scroller.scrollTo = scrollTo as unknown as typeof scroller.scrollTo;
    return { scroller, hit, scrollTo };
  }

  const SCALED_CASES = [
    { name: "0.85 UI scale (1366)", scale: 0.85, layoutWidth: 1366 / 0.85 },
    { name: "1.25 slider UI scale", scale: 1.25, layoutWidth: 1920 },
  ];

  it.each(SCALED_CASES)(
    "centres a planet in layout px from client rects at $name",
    ({ scale, layoutWidth }) => {
      const railWidth = activityWidthFor(layoutWidth);
      const { hit, scrollTo } = setup({ railWidth, scale, layoutWidth });
      focusSearchHit(hit);
      expect(scrollTo).toHaveBeenCalledTimes(1);
      const options = scrollTo.mock.calls[0][0] as ScrollToOptions;
      // hit centre 1050; band centre (layoutWidth - railWidth) / 2.
      expect(options.left).toBeCloseTo(1050 - (layoutWidth - railWidth) / 2, 5);
      expect(options.top).toBeCloseTo(50, 5);
    },
  );

  it("centres a planet left of the open Activity glass", () => {
    const railWidth = activityWidthFor(1920);
    const { hit, scrollTo } = setup({ railWidth });
    focusSearchHit(hit);
    expect(scrollTo).toHaveBeenCalledTimes(1);
    const options = scrollTo.mock.calls[0][0] as ScrollToOptions;
    // hit centre 1050; band centre (1920 - 364.8) / 2 = 777.6.
    expect(options.left).toBeCloseTo(272.4, 5);
    expect(options.top).toBeCloseTo(50, 5);
  });

  it("centres in the full map area when Activity is closed", () => {
    const { hit, scrollTo } = setup({ railWidth: null });
    focusSearchHit(hit);
    const options = scrollTo.mock.calls[0][0] as ScrollToOptions;
    // Full area centre 960; hit centre 1050.
    expect(options.left).toBeCloseTo(90, 5);
  });
});
