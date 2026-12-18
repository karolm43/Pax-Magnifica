import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useState } from "react";
import { HAND_DOCK_CLEAR, useHandDockClear } from "./useHandDockClear";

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

/** The dock as the browser lays it out: open = 101 px tall, folded = 49 px (1366 x 768). */
const OPEN_TOP = 768 - 101;
const FOLDED_TOP = 768 - 49;

function Probe({
  open,
  top,
  hidden,
  rect,
}: {
  open: boolean;
  top?: number;
  hidden?: boolean;
  rect?: DOMRect;
}) {
  const [node, setNode] = useState<HTMLElement | null>(null);
  useHandDockClear(node, open);
  return (
    <div
      ref={(next) => {
        if (next) {
          next.getBoundingClientRect = () =>
            (rect ??
              (hidden
              ? {
                  top: 0,
                  left: 0,
                  width: 0,
                  height: 0,
                  right: 0,
                  bottom: 0,
                  x: 0,
                  y: 0,
                  toJSON: () => ({}),
                }
              : {
                  top: top ?? (next.hasAttribute("data-open") ? OPEN_TOP : FOLDED_TOP),
                  left: 0,
                  width: 560,
                  height: 0,
                  right: 560,
                  bottom: 768,
                  x: 0,
                  y: 0,
                  toJSON: () => ({}),
                }));
        }
        setNode(next);
      }}
      data-open={open || undefined}
    />
  );
}

const clear = () => document.documentElement.style.getPropertyValue(HAND_DOCK_CLEAR);

beforeEach(() => {
  observers.length = 0;
  vi.stubGlobal("ResizeObserver", FakeResizeObserver);
  document.documentElement.style.removeProperty(HAND_DOCK_CLEAR);
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.documentElement.style.removeProperty(HAND_DOCK_CLEAR);
  document.documentElement.style.removeProperty("--ui-scale");
});

describe("useHandDockClear", () => {
  it("publishes the height of the dock in the commit that lays it out", () => {
    const { rerender, unmount } = render(<Probe open={false} />);
    expect(clear()).toBe("49px");

    // Opened: the panels above it must move in this same commit - an observer report would be a
    // frame late, and a panel anchored to the variable would move into the place the dock left.
    rerender(<Probe open />);
    expect(clear()).toBe("101px");

    rerender(<Probe open={false} />);
    expect(clear()).toBe("49px");

    unmount();
    expect(clear()).toBe("");
  });

  it("publishes a tab-switch height in the same commit, before any observer report (T-0520)", () => {
    // Same `open`, taller dock (another tab / the hand-limit row): the layout effect of THAT commit
    // must publish, not the ResizeObserver a frame later, or the windows above the dock are laid
    // out against the old height for one frame.
    const { rerender } = render(<Probe open top={768 - 101} />);
    expect(clear()).toBe("101px");
    rerender(<Probe open top={768 - 140} />);
    expect(clear()).toBe("140px");
    rerender(<Probe open top={768 - 88} />);
    expect(clear()).toBe("88px");
  });

  // T-0703 attempt 3: at --ui-scale 1.5 the published height is layout px.
  // Client top 667 of a 768 viewport -> layout height 512 - 667/1.5 = 67px
  // (the unconverted client value would be 101px).
  it("publishes layout px under a UI scale", () => {
    document.documentElement.style.setProperty("--ui-scale", "1.5");
    render(<Probe open />);
    expect(clear()).toBe("67px");
  });

  it("clears 0 when the dock is hidden and re-measures when it becomes visible (T-0708)", () => {
    // Player tab open: the map panel (hidden) keeps the dock mounted with an all-zero rect.
    const { rerender } = render(<Probe open hidden />);
    expect(clear()).toBe("0px");

    // Back on the map tab: the dock is laid out again; re-measure to its real height.
    rerender(<Probe open />);
    expect(clear()).toBe("101px");

    // Hidden again and shown folded.
    rerender(<Probe open={false} hidden />);
    expect(clear()).toBe("0px");
    rerender(<Probe open={false} />);
    expect(clear()).toBe("49px");
  });

  it("re-measures a re-shown dock when the resize observer reports it (T-0708)", () => {
    // A tab switch does not re-render the dock: the observer report is the signal that it is back.
    const rect = {
      top: OPEN_TOP,
      left: 0,
      width: 560,
      height: 101,
      right: 560,
      bottom: 768,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    } as DOMRect;
    render(<Probe open rect={rect} />);
    expect(clear()).toBe("101px");

    // Ancestor hidden: the box collapses to zero and the observer reports it.
    Object.assign(rect, { top: 0, left: 0, width: 0, height: 0, right: 0, bottom: 0 });
    observers.forEach((callback) => callback([], {} as ResizeObserver));
    expect(clear()).toBe("0px");

    // Back on the map tab, no React commit: observer reports the laid-out box again.
    Object.assign(rect, {
      top: OPEN_TOP,
      left: 0,
      width: 560,
      height: 101,
      right: 560,
      bottom: 768,
    });
    observers.forEach((callback) => callback([], {} as ResizeObserver));
    expect(clear()).toBe("101px");
  });

  it("keeps the value true when the dock changes size without a commit", () => {
    // A longer name / another tab / a font: the dock is 120 px tall, no hook re-renders.
    const { rerender } = render(<Probe open top={768 - 120} />);
    expect(clear()).toBe("120px");
    rerender(<Probe open top={768 - 120} />);
    expect(clear()).toBe("120px");

    // The observer reports the new height; a value that did not change is not written again.
    const write = vi.spyOn(document.documentElement.style, "setProperty");
    observers.forEach((callback) => callback([], {} as ResizeObserver));
    expect(write).not.toHaveBeenCalled();
    write.mockRestore();
  });
});
