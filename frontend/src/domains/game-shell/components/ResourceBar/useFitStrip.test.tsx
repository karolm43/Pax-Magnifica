import { act, render } from "@testing-library/react";
import { useRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { STRIP_DROPS, useFitStrip } from "./fitStrip";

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

/** The room the strip has, and how often it was measured. */
let room = 780;
let reads = 0;

/** The strip: 260 px of fixed items, 100 px for every group still shown. */
function Strip({ label }: { label: string }) {
  const slot = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  useFitStrip(slot, bar, true);
  return (
    <div
      ref={(el) => {
        if (el) Object.defineProperty(el, "clientWidth", { configurable: true, get: () => room });
        slot.current = el;
      }}
    >
      <div
        ref={(el) => {
          if (el) {
            Object.defineProperty(el, "offsetWidth", {
              configurable: true,
              get: () => {
                reads += 1;
                const hidden = (el.dataset.hide ?? "").split(" ").filter(Boolean);
                return 260 + 100 * (STRIP_DROPS.length - hidden.length);
              },
            });
          }
          bar.current = el;
        }}
        data-label={label}
      />
    </div>
  );
}

const frame = () => act(() => new Promise((resolve) => requestAnimationFrame(() => resolve(null))));
const hidden = () => document.querySelector<HTMLElement>("[data-label]")?.dataset.hide;

beforeEach(() => {
  observers.length = 0;
  reads = 0;
  room = 780;
  vi.stubGlobal("ResizeObserver", FakeResizeObserver);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("useFitStrip", () => {
  it("fits on mount and on a real change of the room, not on every render", async () => {
    const { rerender } = render(<Strip label="one" />);
    // 260 + 6 x 100 = 860 > 780: Optimal goes; 760 fits.
    expect(hidden()).toBe("optimal");
    const fitted = reads;

    // A new render with the same numbers does not measure the page again.
    rerender(<Strip label="two" />);
    await frame();
    expect(reads).toBe(fitted);

    // The room grows: the observer reports it and the strip gives every group back.
    room = 2000;
    observers.forEach((callback) => callback([], {} as ResizeObserver));
    await frame();
    expect(reads).toBeGreaterThan(fitted);
    expect(hidden()).toBe("");
  });
});
