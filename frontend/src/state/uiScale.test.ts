import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import {
  applyUiScale,
  clampUiScaleSlider,
  computeAutoScale,
  effectiveScale,
  layoutBreakpointAttributeNames,
  layoutThresholdKey,
  matchesLayoutBreakpoint,
  resolveUiScaleSlider,
  syncLayoutBreakpoints,
  uiScaleFor,
  useLayoutBreakpoint,
  useUiScale,
} from "./uiScale";

function clearLayoutAttributes(): void {
  const root = document.documentElement;
  for (const attr of Array.from(root.attributes)) {
    if (attr.name.startsWith("data-lw-") || attr.name.startsWith("data-lh-")) {
      root.removeAttribute(attr.name);
    }
  }
}

// Reference window 1920x1080 (user decision 2026-12-18, T-0703; gentler
// growth above 1080p in T-0706: auto = 1 + 0.25 x (r - 1) for r > 1).
describe("computeAutoScale", () => {
  it("scales 2560x1440 by ~1.083, gently above 1080p (height and width agree)", () => {
    expect(computeAutoScale(2560, 1440)).toBeCloseTo(1.083, 3);
  });

  it("is 1.0 at the 1920x1080 reference", () => {
    expect(computeAutoScale(1920, 1080)).toBe(1);
  });

  it("floors at 0.85 on a small laptop (1280x720)", () => {
    expect(computeAutoScale(1366, 768)).toBe(0.85);
    expect(computeAutoScale(1280, 720)).toBe(0.85);
    expect(computeAutoScale(800, 600)).toBe(0.85);
  });

  it("caps at 2.0 on a huge window (10000x6000)", () => {
    expect(computeAutoScale(10000, 6000)).toBe(2);
  });

  it("is 1.25 on 3840x2160 (4K grows gently too, not the 2.0 cap)", () => {
    expect(computeAutoScale(3840, 2160)).toBe(1.25);
  });

  it("is governed by the smaller ratio (ultrawide 3440x1440 follows height)", () => {
    expect(computeAutoScale(3440, 1440)).toBeCloseTo(1.083, 3);
  });

  it("falls back to 1 for a degenerate window", () => {
    expect(computeAutoScale(0, 1080)).toBe(1);
    expect(computeAutoScale(1920, 0)).toBe(1);
  });
});

describe("clampUiScaleSlider / resolveUiScaleSlider", () => {
  it("passes the 0.75-1.50 ladder through", () => {
    expect(clampUiScaleSlider(0.75)).toBe(0.75);
    expect(clampUiScaleSlider(1)).toBe(1);
    expect(clampUiScaleSlider(1.25)).toBe(1.25);
    expect(clampUiScaleSlider(1.5)).toBe(1.5);
  });

  it("clamps outside values and snaps to 0.05 steps", () => {
    expect(clampUiScaleSlider(0.1)).toBe(0.75);
    expect(clampUiScaleSlider(9)).toBe(1.5);
    expect(clampUiScaleSlider(1.13)).toBe(1.15);
  });

  it("loads missing or invalid stored values as 100%", () => {
    expect(resolveUiScaleSlider(undefined)).toBe(1);
    expect(resolveUiScaleSlider(null)).toBe(1);
    expect(resolveUiScaleSlider("150")).toBe(1);
    expect(resolveUiScaleSlider(Number.NaN)).toBe(1);
  });
});

describe("effectiveScale", () => {
  it("multiplies the automatic factor by the slider", () => {
    expect(effectiveScale(4 / 3, 1)).toBeCloseTo(4 / 3, 10);
    expect(effectiveScale(4 / 3, 1.5)).toBeCloseTo(2, 10);
    expect(effectiveScale(0.85, 0.75)).toBeCloseTo(0.6375, 10);
  });
});

// Plan decision 69 (user, 2026-12-23): no large scale in a small window.
describe("uiScaleFor", () => {
  const at = (width: number, height: number, stored = 1.5, phone = false) => uiScaleFor(stored, { width, height }, phone);

  it.each([
    [1280, 720, 1.15],
    [1366, 768, 1.25],
    [1600, 900, 1.45],
    [1920, 1080, 1.5],
    [2560, 1440, 1.5],
    [3840, 2160, 1.5],
    [1024, 600, 1],
  ])("%ix%i: the slider ends at %f", (width, height, max) => {
    expect(at(width, height)).toMatchObject({ max, slider: max });
  });

  it("keeps the layout at 1280x720 or more above 100%, and one more step would break that", () => {
    for (let width = 1090; width <= 2600; width += 7) {
      const height = Math.round((width * 9) / 16);
      const { auto, max, effective } = at(width, height);
      if (max > 1) expect(Math.min(width / 1280, height / 720) / effective).toBeGreaterThan(0.99999);
      if (max < 1.5) expect(Math.min(width / 1280, height / 720) / (auto * (max + 0.05))).toBeLessThan(1);
    }
  });

  it.each([[1920, 1080], [1808, 1017], [1760, 990], [1648, 927]])("%ix%i: rounding does not take the step that leaves exactly 1280x720", (width, height) => {
    expect(at(width, height).max).toBe(1.5);
    expect(width / at(width, height).effective).toBeCloseTo(1280, 6);
  });

  it("leaves a smaller choice and the phone layout alone", () => {
    expect(at(1366, 768, 0.8).slider).toBe(0.8);
    expect(at(1366, 768, 1.2).slider).toBe(1.2);
    expect(at(412, 915, 1.5, true)).toMatchObject({ max: 1.5, slider: 1.5 });
  });
});

describe("layout breakpoint attributes (T-0714)", () => {
  const attrs = (width: number, height: number) =>
    new Set(layoutBreakpointAttributeNames(width, height));

  afterEach(() => {
    clearLayoutAttributes();
    Object.defineProperty(window, "innerWidth", { value: 1024, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 768, configurable: true });
  });

  it("maps decimal em thresholds to attribute keys with underscores", () => {
    expect(layoutThresholdKey(1400)).toBe("1400");
    expect(layoutThresholdKey(767.84)).toBe("767_84");
    expect(layoutThresholdKey(767.9)).toBe("767_9");
    expect(layoutThresholdKey(991.84)).toBe("991_84");
  });

  it("keeps the inclusive and strict bounds distinct", () => {
    const exact = attrs(1400, 900);
    expect(exact.has("data-lw-max-1400")).toBe(true);
    expect(exact.has("data-lw-min-1400")).toBe(true);
    expect(exact.has("data-lw-lt-1400")).toBe(false);
    expect(exact.has("data-lw-gt-1400")).toBe(false);
    expect(exact.has("data-lh-max-900")).toBe(true);
    expect(exact.has("data-lh-min-900")).toBe(true);
    expect(exact.has("data-lh-gt-900")).toBe(false);
    expect(exact.has("data-lh-lt-900")).toBe(false);

    const above = attrs(1400.01, 899.99);
    expect(above.has("data-lw-max-1400")).toBe(false);
    expect(above.has("data-lw-gt-1400")).toBe(true);
    expect(above.has("data-lh-max-900")).toBe(true);
    expect(above.has("data-lh-lt-900")).toBe(true);

    // `(1100px < width <= 1366px)` needs the strict lower bound.
    expect(attrs(1100, 900).has("data-lw-gt-1100")).toBe(false);
    expect(attrs(1100.5, 900).has("data-lw-gt-1100")).toBe(true);
    expect(attrs(1366, 900).has("data-lw-max-1366")).toBe(true);
  });

  it("1920x1080 at 100% is the wide layout (1920 x 1080 layout px)", () => {
    const scale = effectiveScale(computeAutoScale(1920, 1080), 1);
    expect(scale).toBe(1);
    const a = attrs(1920 / scale, 1080 / scale);
    expect(a.has("data-lw-min-1750")).toBe(true);
    expect(a.has("data-lw-max-1750")).toBe(false);
    expect(a.has("data-lw-gt-1400")).toBe(true);
    expect(a.has("data-lw-max-1400")).toBe(false);
    expect(a.has("data-lh-max-1250")).toBe(true);
    expect(a.has("data-lh-max-900")).toBe(false);
  });

  it("2560x1440 at auto 1.083 gives a 2363 x 1329 layout", () => {
    const scale = effectiveScale(computeAutoScale(2560, 1440), 1);
    expect(scale).toBeCloseTo(1.083, 3);
    const a = attrs(2560 / scale, 1440 / scale);
    expect(a.has("data-lw-max-1750")).toBe(false);
    expect(a.has("data-lw-min-1750")).toBe(true);
    expect(a.has("data-lh-max-1250")).toBe(false);
    expect(a.has("data-lh-min-1250")).toBe(true);
  });

  it("1920x1080 at slider 150% lays out as 1280x720", () => {
    const scale = effectiveScale(computeAutoScale(1920, 1080), 1.5);
    expect(scale).toBe(1.5);
    const a = attrs(1920 / scale, 1080 / scale);
    expect(a.has("data-lw-max-1400")).toBe(true);
    expect(a.has("data-lw-max-1280")).toBe(true);
    expect(a.has("data-lw-min-1280")).toBe(true);
    expect(a.has("data-lw-gt-1280")).toBe(false);
    expect(a.has("data-lw-max-1100")).toBe(false);
    expect(a.has("data-lh-max-860")).toBe(true);
    expect(a.has("data-lh-max-800")).toBe(true);
    expect(a.has("data-lh-max-660")).toBe(false);
  });

  it("1366x768 at auto 0.85 lays out as 1607 x 903.5", () => {
    const scale = effectiveScale(computeAutoScale(1366, 768), 1);
    expect(scale).toBe(0.85);
    const a = attrs(1366 / scale, 768 / scale);
    expect(a.has("data-lw-max-1600")).toBe(false);
    expect(a.has("data-lw-min-1600")).toBe(true);
    expect(a.has("data-lw-max-1500")).toBe(false);
    expect(a.has("data-lh-max-900")).toBe(false);
    expect(a.has("data-lh-min-900")).toBe(true);
    expect(a.has("data-lh-max-940")).toBe(true);
  });

  it("writes and replaces attributes on <html> from the layout viewport", () => {
    const root = document.documentElement;
    Object.defineProperty(window, "innerWidth", { value: 1920, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 1080, configurable: true });

    applyUiScale(1);
    expect(root.hasAttribute("data-lw-min-1750")).toBe(true);
    expect(root.hasAttribute("data-lw-max-1750")).toBe(false);

    applyUiScale(1.5);
    expect(root.hasAttribute("data-lw-max-1400")).toBe(true);
    expect(root.hasAttribute("data-lw-min-1750")).toBe(false);
    expect(root.hasAttribute("data-lw-max-1280")).toBe(true);

    // Resize inside the floor/cap keeps the scale but moves the attributes.
    Object.defineProperty(window, "innerWidth", { value: 1366, configurable: true });
    syncLayoutBreakpoints(1);
    expect(root.hasAttribute("data-lw-max-1400")).toBe(true);
    expect(root.hasAttribute("data-lw-max-1280")).toBe(false);
  });
});

describe("useLayoutBreakpoint (T-0714)", () => {
  afterEach(() => {
    document.documentElement.style.zoom = "";
    document.documentElement.style.removeProperty("--ui-scale");
    clearLayoutAttributes();
    Object.defineProperty(window, "innerWidth", { value: 1024, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 768, configurable: true });
  });

  it("uses the same inclusive/exclusive boundary rules as the CSS attributes", () => {
    expect(matchesLayoutBreakpoint(720, "max", 720)).toBe(true);
    expect(matchesLayoutBreakpoint(720, "min", 720)).toBe(true);
    expect(matchesLayoutBreakpoint(720, "lt", 720)).toBe(false);
    expect(matchesLayoutBreakpoint(720, "gt", 720)).toBe(false);
    expect(matchesLayoutBreakpoint(721, "max", 720)).toBe(false);
    expect(matchesLayoutBreakpoint(721, "gt", 720)).toBe(true);
  });

  it("follows the layout width at the current UI scale and updates on UI_SCALE_EVENT", () => {
    Object.defineProperty(window, "innerWidth", { value: 900, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 768, configurable: true });
    const { result } = renderHook(() => useLayoutBreakpoint("max", 720));
    expect(result.current).toBe(false); // 900 layout px at scale 1
    act(() => applyUiScale(1.5));
    expect(result.current).toBe(true); // 900 / 1.5 = 600 layout px <= 720
    act(() => applyUiScale(1));
    expect(result.current).toBe(false);
  });

  it("updates on window resize and supports the height axis", () => {
    Object.defineProperty(window, "innerWidth", { value: 720, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 800, configurable: true });
    const widthHook = renderHook(() => useLayoutBreakpoint("max", 720));
    const heightHook = renderHook(() => useLayoutBreakpoint("max", 720, "height"));
    expect(widthHook.result.current).toBe(true);
    expect(heightHook.result.current).toBe(false);

    Object.defineProperty(window, "innerWidth", { value: 721, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 720, configurable: true });
    void act(() => window.dispatchEvent(new Event("resize")));
    expect(widthHook.result.current).toBe(false);
    expect(heightHook.result.current).toBe(true);
  });
});

describe("useUiScale", () => {
  afterEach(() => {
    document.documentElement.style.zoom = "";
    document.documentElement.style.removeProperty("--ui-scale");
    clearLayoutAttributes();
    Object.defineProperty(window, "innerWidth", { value: 1024, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 768, configurable: true });
  });

  it("applies zoom and --ui-scale from the auto factor x slider", () => {
    Object.defineProperty(window, "innerWidth", { value: 3840, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 2160, configurable: true });
    const { result } = renderHook(() => useUiScale(1.5));
    expect(result.current).toBe(1.875);
    expect(document.documentElement.style.zoom).toBe("1.875");
    expect(document.documentElement.style.getPropertyValue("--ui-scale")).toBe("1.875");
  });

  it("a stored 150% gives way in a small window and comes back in a bigger one", () => {
    const resize = (width: number, height: number) => {
      Object.defineProperty(window, "innerWidth", { value: width, configurable: true });
      Object.defineProperty(window, "innerHeight", { value: height, configurable: true });
      void act(() => window.dispatchEvent(new Event("resize")));
    };
    const { result } = renderHook(() => useUiScale(1.5));
    resize(1920, 1080);
    expect(result.current).toBe(1.5);
    resize(1366, 768);
    expect(result.current).toBeCloseTo(0.85 * 1.25, 10);
    resize(1920, 1080);
    expect(result.current).toBe(1.5);
  });

  it("recomputes the automatic factor on resize", () => {
    const { result } = renderHook(() => useUiScale(1));
    expect(result.current).toBeCloseTo(0.85, 10);
    Object.defineProperty(window, "innerWidth", { value: 3840, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 2160, configurable: true });
    void act(() => window.dispatchEvent(new Event("resize")));
    expect(result.current).toBe(1.25);
    expect(document.documentElement.style.getPropertyValue("--ui-scale")).toBe("1.25");
  });

  it("moves the layout breakpoint attributes on resize inside the scale floor", () => {
    const root = document.documentElement;
    const { result } = renderHook(() => useUiScale(1));
    expect(result.current).toBeCloseTo(0.85, 10);
    // 1024 / 0.85 = 1204.7 layout px: not <= 1200.
    expect(root.hasAttribute("data-lw-max-1200")).toBe(false);
    Object.defineProperty(window, "innerWidth", { value: 900, configurable: true });
    Object.defineProperty(window, "innerHeight", { value: 600, configurable: true });
    void act(() => window.dispatchEvent(new Event("resize")));
    expect(result.current).toBeCloseTo(0.85, 10);
    // 900 / 0.85 = 1058.8 layout px: <= 1100, not <= 1000.
    expect(root.hasAttribute("data-lw-max-1100")).toBe(true);
    expect(root.hasAttribute("data-lw-max-1000")).toBe(false);
  });
});
