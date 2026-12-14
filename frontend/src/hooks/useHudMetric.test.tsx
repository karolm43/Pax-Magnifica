import { act, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useHudMetric, type HudMetric } from "./useHudMetric";

type ObserverCallback = ResizeObserverCallback;
const observers: ObserverCallback[] = [];

class FakeResizeObserver {
  constructor(callback: ObserverCallback) {
    observers.push(callback);
  }
  observe() {}
  unobserve() {}
  disconnect() {}
}

const events: string[] = [];
/** The metric of each slot, as the page would lay it out. */
const sizes: Partial<Record<HudMetric, number>> = {};

function Panel({ name }: { name: HudMetric }) {
  const [el] = useState(() => document.createElement("div"));
  el.getBoundingClientRect = () => {
    events.push(`read${name}`);
    const right = sizes[name] ?? 400;
    return { right, bottom: right, left: 0, top: 0, width: 0, height: 0 } as DOMRect;
  };
  useHudMetric(el, name, (rect) => rect.right);
  return null;
}

const value = (name: HudMetric) => document.documentElement.style.getPropertyValue(name);

beforeEach(() => {
  events.length = 0;
  observers.length = 0;
  sizes["--hud-left-w"] = 400;
  sizes["--hud-right-w"] = 1200;
  vi.stubGlobal("ResizeObserver", FakeResizeObserver);
  const set = document.documentElement.style.setProperty.bind(document.documentElement.style);
  vi.spyOn(document.documentElement.style, "setProperty").mockImplementation((name, next) => {
    events.push(`write${name}`);
    set(name, next);
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  for (const name of ["--hud-left-w", "--hud-right-w", "--hud-action-top"] as HudMetric[]) {
    document.documentElement.style.removeProperty(name);
  }
});

describe("useHudMetric", () => {
  it("measures every panel before it writes any of them", async () => {
    render(
      <>
        <Panel name="--hud-left-w" />
        <Panel name="--hud-right-w" />
      </>,
    );
    // One task, one flush: reads of both panels, then both variables.
    await act(async () => {});
    expect(events).toEqual([
      "read--hud-left-w",
      "read--hud-right-w",
      "write--hud-left-w",
      "write--hud-right-w",
    ]);
    expect(value("--hud-left-w")).toBe("400px");
    expect(value("--hud-right-w")).toBe("1200px");
  });

  it("measures again on a real change of size, not on every render", async () => {
    const { rerender } = render(<Panel name="--hud-left-w" />);
    await act(async () => {});
    expect(value("--hud-left-w")).toBe("400px");
    const reads = events.filter((event) => event === "read--hud-left-w").length;

    // A new render with the same size: nothing is read.
    rerender(<Panel name="--hud-left-w" />);
    await act(async () => {});
    expect(events.filter((event) => event === "read--hud-left-w")).toHaveLength(reads);

    // The observer reports the panel growing: one read, one new value.
    sizes["--hud-left-w"] = 520;
    observers.forEach((callback) => callback([], {} as ResizeObserver));
    await act(async () => {});
    expect(events.filter((event) => event === "read--hud-left-w")).toHaveLength(reads + 1);
    expect(value("--hud-left-w")).toBe("520px");
  });

  it("re-measures after a transform-only entrance settles (the 18 px zoneRise, T-0520)", async () => {
    // A mounted panel whose rectangle MOVES without resizing: measured mid-rise its top is 18 px too
    // low, and neither ResizeObserver nor resize fires for a transform - only animationend tells us
    // the final rectangle is in place. The chip above the turn panel used to overlap it by ~6 px.
    function RisingPanel() {
      const [el, setEl] = useState<HTMLElement | null>(null);
      useHudMetric(el, "--hud-action-top", (rect) => rect.top);
      return (
        <div
          ref={(node) => {
            if (node) {
              node.getBoundingClientRect = () =>
                ({ top: sizes["--hud-action-top"] ?? 0, right: 0, bottom: 0, left: 0, width: 0, height: 0 }) as DOMRect;
            }
            setEl(node);
          }}
          data-testid="rising-panel"
        />
      );
    }
    sizes["--hud-action-top"] = 320;
    render(<RisingPanel />);
    await act(async () => {});
    expect(value("--hud-action-top")).toBe("320px");

    // The rise finished (top 18 px higher): no resize happened, the ending animation is the signal.
    sizes["--hud-action-top"] = 302;
    const panel = screen.getByTestId("rising-panel");
    await act(async () => {
      panel.dispatchEvent(new Event("animationend", { bubbles: true }));
      await Promise.resolve(); // let the scheduled microtask flush run
    });
    expect(value("--hud-action-top")).toBe("302px");

    // A transition settling later re-measures the same way.
    sizes["--hud-action-top"] = 290;
    await act(async () => {
      panel.dispatchEvent(new Event("transitionend", { bubbles: true }));
      await Promise.resolve();
    });
    expect(value("--hud-action-top")).toBe("290px");
  });

  it("never publishes a negative size", async () => {
    sizes["--hud-left-w"] = -40;
    render(<Panel name="--hud-left-w" />);
    await act(async () => {});
    expect(value("--hud-left-w")).toBe("0px");
  });
});
