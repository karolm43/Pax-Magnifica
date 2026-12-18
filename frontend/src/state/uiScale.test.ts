import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import {
  clampUiScaleSlider,
  computeAutoScale,
  effectiveScale,
  resolveUiScaleSlider,
  useUiScale,
} from "./uiScale";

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

describe("useUiScale", () => {
  afterEach(() => {
    document.documentElement.style.zoom = "";
    document.documentElement.style.removeProperty("--ui-scale");
  });

  it("applies zoom and --ui-scale from the auto factor x slider", () => {
    // jsdom window is 1024x768: auto floors at 0.85, slider 1.5 -> 1.275.
    const { result } = renderHook(() => useUiScale(1.5));
    expect(result.current).toBeCloseTo(1.275, 10);
    expect(document.documentElement.style.zoom).toBe("1.275");
    expect(document.documentElement.style.getPropertyValue("--ui-scale")).toBe("1.275");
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
});
