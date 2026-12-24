import { createElement } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { useDraggablePanel } from "./useDraggablePanel";
import {
  readSlotPosition,
  resetAllWindowPositions,
  slotStorageKey,
  type WindowSlotId,
} from "@/shared/layout/windowSlots";

function Panel({ slot }: { slot: WindowSlotId }) {
  const drag = useDraggablePanel(slot);
  return createElement(
    "div",
    {
      "data-testid": "panel",
      "data-draggable-panel": "",
      "data-moved": drag.isMoved ? "true" : "false",
      ref: drag.ref,
      style: drag.style,
    },
    createElement(
      "div",
      { "data-testid": "handle", onPointerDown: drag.onHandlePointerDown },
      "Handle",
    ),
  );
}

function dragPanelBy(handle: HTMLElement, from: [number, number], to: [number, number]) {
  fireEvent.pointerDown(handle, { button: 0, clientX: from[0], clientY: from[1] });
  fireEvent.pointerMove(window, { clientX: to[0], clientY: to[1] });
  fireEvent.pointerUp(window);
}

beforeAll(() => {
  // jsdom has no PointerEvent - without it the event loses the cursor coordinates.
  window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
});
beforeEach(() => {
  localStorage.clear();
});
afterEach(() => {
  // Leave other suites a clean store (this test writes the shared slot keys).
  localStorage.clear();
});

describe("useDraggablePanel window slot (T-0738)", () => {
  it("a moved panel returns to its default style after resetAllWindowPositions without remount", () => {
    render(createElement(Panel, { slot: "action" }));
    const panel = screen.getByTestId("panel");
    dragPanelBy(screen.getByTestId("handle"), [10, 10], [130, 90]);

    expect(panel.style.position).toBe("fixed");
    expect(parseFloat(panel.style.left)).toBe(120);
    // The saved place stays the saved number...
    expect(parseFloat(panel.style.top)).toBe(80);
    // ...but the window never lies over the top bar and the tokens hanging below it (T-0877):
    // a margin lifts it under --map-viewport-top (the tray edge on the map).
    expect(panel.style.marginTop).toBe("max(0px, calc(var(--map-viewport-top, 0px) - 80px))");
    expect(panel).toHaveAttribute("data-moved", "true");
    expect(readSlotPosition("action")).toEqual({ x: 120, y: 80 });

    const sameElement = panel;
    act(() => resetAllWindowPositions());

    // Default CSS place again, same element (no remount), and the slot key is gone.
    expect(screen.getByTestId("panel")).toBe(sameElement);
    expect(panel.style.position).toBe("");
    expect(panel.style.left).toBe("");
    expect(panel).toHaveAttribute("data-moved", "false");
    expect(localStorage.getItem(slotStorageKey("action"))).toBeNull();
  });

  it("the slot remembers the place for the next panel of that slot", () => {
    const first = render(createElement(Panel, { slot: "chat" }));
    dragPanelBy(screen.getByTestId("handle"), [20, 20], [140, 100]);
    expect(localStorage.getItem(slotStorageKey("chat"))).not.toBeNull();
    first.unmount();

    render(createElement(Panel, { slot: "chat" }));
    const panel = screen.getByTestId("panel");
    expect(panel.style.position).toBe("fixed");
    expect(parseFloat(panel.style.left)).toBe(120);
    expect(parseFloat(panel.style.top)).toBe(80);
    expect(panel).toHaveAttribute("data-moved", "true");
  });
});
