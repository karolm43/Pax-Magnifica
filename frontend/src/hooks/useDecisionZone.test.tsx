import { afterEach, describe, expect, it } from "vitest";
import { act, render, renderHook } from "@testing-library/react";
import {
  PHASE_WINDOW,
  PHASE_WINDOW_SELECTOR,
  boxesOverlap,
  decisionZoneOverlaps,
  useDomPresence,
} from "./useDecisionZone";

const box = (left: number, top: number, right: number, bottom: number) => ({ left, top, right, bottom });

/** jsdom nie liczy układu - prostokąt elementu podajemy ręcznie. */
function placeAt(el: HTMLElement, r: ReturnType<typeof box>) {
  el.getBoundingClientRect = () =>
    ({ ...r, x: r.left, y: r.top, width: r.right - r.left, height: r.bottom - r.top, toJSON: () => r }) as DOMRect;
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("boxesOverlap", () => {
  it("wspólna część = nachodzą", () => {
    expect(boxesOverlap(box(0, 0, 100, 100), box(50, 50, 150, 150))).toBe(true);
  });

  it("styk krawędzi to jeszcze nie zasłonięcie", () => {
    expect(boxesOverlap(box(0, 0, 100, 100), box(100, 0, 200, 100))).toBe(false);
  });
});

describe("decisionZoneOverlaps", () => {
  it("wykrywa okno decyzji pod prostokątem, pomija elementy wewnątrz `ignore`", () => {
    const zone = document.createElement("section");
    zone.setAttribute("data-decision-zone", "");
    placeAt(zone, box(100, 500, 600, 800));
    document.body.append(zone);
    expect(decisionZoneOverlaps(box(0, 700, 1000, 900))).toBe(true);
    expect(decisionZoneOverlaps(box(0, 0, 1000, 400))).toBe(false);
    expect(decisionZoneOverlaps(box(0, 700, 1000, 900), document.body)).toBe(false);
  });

  it("niewyrenderowane okno (zerowy rozmiar) się nie liczy", () => {
    const zone = document.createElement("div");
    zone.setAttribute("data-decision-zone", "");
    document.body.append(zone);
    expect(decisionZoneOverlaps(box(0, 0, 1000, 1000))).toBe(false);
  });
});

describe("useDomPresence", () => {
  it("śledzi otwarcie i zamknięcie okna fazy", async () => {
    const { result } = renderHook(() => useDomPresence(PHASE_WINDOW_SELECTOR));
    expect(result.current).toBe(false);
    let unmount = () => {};
    // MutationObserver zgłasza zmiany w mikrozadaniu - act czeka na obietnicę.
    await act(() => {
      unmount = render(<aside {...PHASE_WINDOW} aria-label="Status phase" />).unmount;
      return Promise.resolve();
    });
    expect(result.current).toBe(true);
    await act(() => {
      unmount();
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
  });

  it.each(["data-reaction-window", "data-row"])("sees %s change on an element that stays (T-0909)", async (name) => {
    const frame = document.body.appendChild(document.createElement("section"));
    const { result } = renderHook(() => useDomPresence(`[${name}="awaited"]`));
    for (const value of ["awaited", ""]) {
      await act(() => {
        frame.setAttribute(name, value);
        return Promise.resolve();
      });
      expect(result.current).toBe(value === "awaited");
    }
  });

  it("śledzi zmianę samych flag selektora (data-collapsed / data-tutorial-id, T-0520 attempt 2)", async () => {
    // The strategy slot's selector keys on three attributes of the table root. Collapsing the
    // table (or moving its tutorial id) changes ONLY those attributes - no node is mounted or
    // removed - so the observer's attributeFilter must name them or the slot never re-checks.
    const SELECTOR = '[data-decision-zone][data-tutorial-id="strategy-cards"]:not([data-collapsed])';
    const table = document.createElement("div");
    table.setAttribute("data-decision-zone", "");
    table.setAttribute("data-tutorial-id", "strategy-cards");
    document.body.append(table);
    const { result } = renderHook(() => useDomPresence(SELECTOR));
    expect(result.current).toBe(true);

    // Minimised: the flag alone flips presence off, then back on when expanded again.
    await act(() => {
      table.setAttribute("data-collapsed", "true");
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
    await act(() => {
      table.removeAttribute("data-collapsed");
      return Promise.resolve();
    });
    expect(result.current).toBe(true);

    // The tutorial id moving away flips it off as well.
    await act(() => {
      table.setAttribute("data-tutorial-id", "elsewhere");
      return Promise.resolve();
    });
    expect(result.current).toBe(false);
  });
});
