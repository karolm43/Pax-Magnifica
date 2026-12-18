import { afterEach, describe, expect, it, vi } from "vitest";
import {
  activityRailWidth,
  fitBoardScrollLeft,
  fitBoardWidth,
  mapBand,
} from "@/state/activityRail";
import { computeAutoScale } from "@/state/uiScale";
import { focusSearchHit } from "@/domains/search/searchHits";
import { boardGeometry } from "./PannableMapView";

const CLEARANCE = 20;
const PAINTED_WIDTH = 2425;
const ZOOM_LADDER = [0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 0.85, 0.9, 1, 1.2, 1.4, 1.6, 1.8, 2];

/** The largest ladder step that fits `target`, like `handleZoomFitToWidth`. */
function ladderZoom(target: number): number {
  return [...ZOOM_LADDER].reverse().find((step) => step <= target) ?? ZOOM_LADDER[0];
}

function activityWidthFor(layoutWidth: number): number {
  return Math.min(380, Math.max(340, 0.19 * layoutWidth));
}

const SCREENS = [
  { name: "2560x1440", physicalWidth: 2560, physicalHeight: 1440 },
  { name: "1920x1080", physicalWidth: 1920, physicalHeight: 1080 },
  { name: "1366x768", physicalWidth: 1366, physicalHeight: 768 },
].map((screen) => {
  const scale = computeAutoScale(screen.physicalWidth, screen.physicalHeight);
  const layoutWidth = screen.physicalWidth / scale;
  return {
    ...screen,
    scale,
    layoutWidth,
    activityWidth: activityWidthFor(layoutWidth),
  };
});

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

describe("fit board in the band beside Activity", () => {
  it("uses the T-0706 scales (~1.083 at 2560x1440, 0.85 at 1366x768)", () => {
    expect(SCREENS[0].scale).toBeCloseTo(1.083, 3);
    expect(SCREENS[1].scale).toBe(1);
    expect(SCREENS[2].scale).toBeCloseTo(0.85, 3);
  });

  it.each(SCREENS)(
    "leaves no part of the fitted board under the glass at $name",
    ({ layoutWidth, activityWidth }) => {
      const withoutActivity = mapBand(layoutWidth, 0);
      const withActivity = mapBand(layoutWidth, activityWidth);
      expect(withActivity.width).toBeCloseTo(layoutWidth - activityWidth, 5);

      const fitWidth = fitBoardWidth(withActivity, CLEARANCE);
      const zoom = ladderZoom(fitWidth / PAINTED_WIDTH);
      const boardWidth = PAINTED_WIDTH * zoom;
      const boardLeft = withActivity.centre - boardWidth / 2;
      const boardRight = boardLeft + boardWidth;

      expect(fitWidth).toBeCloseTo(withoutActivity.width - activityWidth - 2 * CLEARANCE, 5);
      expect(boardWidth).toBeLessThanOrEqual(fitWidth);
      expect(boardLeft).toBeGreaterThanOrEqual(CLEARANCE - 1e-9);
      expect(boardRight).toBeLessThanOrEqual(withActivity.right - CLEARANCE + 1e-9);
      // The glass starts at the right edge of the band.
      expect(boardRight).toBeLessThanOrEqual(layoutWidth - activityWidth + 1e-9);
      // A fitted board is centred by margin, so no scroll correction is needed.
      expect(fitBoardScrollLeft(withActivity, PAINTED_WIDTH, zoom, CLEARANCE)).toBe(0);
      // Without subtracting Activity the fit takes a larger zoom step and runs under the glass.
      const unbandedZoom = ladderZoom(fitBoardWidth(withoutActivity, CLEARANCE) / PAINTED_WIDTH);
      expect(unbandedZoom).toBeGreaterThan(zoom);
    },
  );
});

describe("boardGeometry activity inset", () => {
  it("centres the painted bounds in the band left of Activity", () => {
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
      380,
    );
    expect(geom.margins.marginLeft).toBe(
      "max(-130px, calc((100% - 380px - 2118.75px) / 2))",
    );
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
