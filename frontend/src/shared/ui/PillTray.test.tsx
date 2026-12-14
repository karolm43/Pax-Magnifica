/*
 * Minimized window pills never sit on top of each other (T-0457): every pill the player has not
 * dragged lines up in one shared tray, and a dragged pill stores its own position under its own
 * key, so it moves alone.
 */
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { AppModal, useFloatingStack } from "./AppModal";
import { focusFirstFocusable, pillStorageKey } from "./PillTray";

function TwoMinimized() {
  return (
    <>
      <AppModal floating opened minimizable onClose={() => undefined} title="Construction - primary">
        a
      </AppModal>
      <AppModal floating opened minimizable onClose={() => undefined} title="Fleet pool exceeded">
        b
      </AppModal>
    </>
  );
}

function minimize(name: string) {
  const dialog = screen.getByRole("dialog", { name });
  fireEvent.click(within(dialog).getByRole("button", { name: "Minimize to see the board" }));
}

beforeAll(() => {
  // jsdom has no PointerEvent - without it the event loses the cursor coordinates.
  window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
});
beforeEach(() => localStorage.clear());
afterEach(() => {
  act(() => useFloatingStack.setState({ order: [] }));
});

describe("pill tray (T-0457)", () => {
  it("two minimized windows show two pills side by side in one tray", () => {
    render(<TwoMinimized />);
    minimize("Fleet pool exceeded");
    minimize("Construction - primary");
    const trays = screen.getAllByRole("group", { name: "Minimized windows" });
    expect(trays).toHaveLength(1);
    const pills = within(trays[0]).getAllByRole("button");
    expect(pills.map((p) => p.textContent)).toEqual(["Fleet pool exceeded", "Construction - primary"]);
    // Neither pill is pinned to the shared default spot by itself: the tray lays them out.
    for (const pill of pills) expect(pill.style.position).toBe("");
  });

  it("dragging one pill stores only its own key and leaves the other in the tray", () => {
    render(<TwoMinimized />);
    minimize("Fleet pool exceeded");
    minimize("Construction - primary");
    const dragged = screen.getByRole("button", { name: "Fleet pool exceeded" });
    fireEvent.pointerDown(dragged, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);

    expect(localStorage.getItem(pillStorageKey("Fleet pool exceeded"))).not.toBeNull();
    expect(localStorage.getItem(pillStorageKey("Construction - primary"))).toBeNull();
    expect(localStorage.getItem("minimizedPill.pos.v1")).toBeNull();

    const tray = screen.getByRole("group", { name: "Minimized windows" });
    const moved = screen.getByRole("button", { name: "Fleet pool exceeded" });
    expect(tray).not.toContainElement(moved);
    expect(moved.style.position).toBe("fixed");
    expect(within(tray).getByRole("button", { name: "Construction - primary" })).toBeInTheDocument();
  });

  it("a stored position belongs to its window only", () => {
    localStorage.setItem(pillStorageKey("Fleet pool exceeded"), JSON.stringify({ x: 40, y: 50 }));
    render(<TwoMinimized />);
    minimize("Fleet pool exceeded");
    minimize("Construction - primary");
    const tray = screen.getByRole("group", { name: "Minimized windows" });
    expect(tray).not.toContainElement(screen.getByRole("button", { name: "Fleet pool exceeded" }));
    expect(within(tray).getByRole("button", { name: "Construction - primary" })).toBeInTheDocument();
  });

  it("two windows with the same label keep their own pill keys", () => {
    function SameLabel() {
      return (
        <>
          <AppModal floating opened minimizable="Fleet pool" onClose={() => undefined} title="A">
            a
          </AppModal>
          <AppModal floating opened minimizable="Fleet pool" onClose={() => undefined} title="B">
            b
          </AppModal>
        </>
      );
    }
    render(<SameLabel />);
    minimize("B");
    minimize("A");
    const [first, second] = within(
      screen.getByRole("group", { name: "Minimized windows" }),
    ).getAllByRole("button", { name: "Fleet pool" });
    fireEvent.pointerDown(second, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);
    // The dragged pill stores under its own key (`base` or `base#2`) - exactly one is written -
    // and the other pill stays in the tray.
    const stored = [pillStorageKey("Fleet pool"), `${pillStorageKey("Fleet pool")}#2`].filter(
      (key) => localStorage.getItem(key) !== null,
    );
    expect(stored).toHaveLength(1);
    expect(screen.getByRole("group", { name: "Minimized windows" })).toContainElement(first);
    // Restore the other window and minimize it again: its fresh pill must not pick up the
    // dragged pill's stored spot (a shared key would put it right on top of the dragged one).
    fireEvent.click(first);
    // Only the restored window is shown; the dragged one stays minimized.
    const shown = screen.getByRole("dialog");
    fireEvent.click(within(shown).getByRole("button", { name: "Minimize to see the board" }));
    const tray = screen.getByRole("group", { name: "Minimized windows" });
    expect(within(tray).getByRole("button", { name: "Fleet pool" })).toBeInTheDocument();
  });

  it("windows whose title is not text do not share one key", () => {
    function NoTextTitle() {
      return (
        <>
          <AppModal floating opened minimizable onClose={() => undefined} title={<b>One</b>}>
            a
          </AppModal>
          <AppModal floating opened minimizable onClose={() => undefined} title={<b>Two</b>}>
            b
          </AppModal>
        </>
      );
    }
    render(<NoTextTitle />);
    // "One" waits behind "Two" as its pill; drag it out.
    const waiting = screen.getByRole("button", { name: "One" });
    fireEvent.pointerDown(waiting, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);
    // The key comes from the title's text, not a shared "Window" fallback...
    expect(localStorage.getItem(pillStorageKey("One"))).not.toBeNull();
    expect(localStorage.getItem(pillStorageKey("Window"))).toBeNull();
    // ...so "Two", minimized after "One"'s pill is gone, never picks up the spot "One" was dragged to.
    minimize("Two");
    const tray = screen.getByRole("group", { name: "Minimized windows" });
    expect(within(tray).getByRole("button", { name: "Two" })).toBeInTheDocument();
  });

  it("dragging the last pill out of the tray leaves no empty tray", () => {
    render(
      <AppModal floating opened minimizable onClose={() => undefined} title="Fleet pool exceeded">
        b
      </AppModal>,
    );
    minimize("Fleet pool exceeded");
    const pill = screen.getByRole("button", { name: "Fleet pool exceeded" });
    fireEvent.pointerDown(pill, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);
    expect(screen.getByRole("button", { name: "Fleet pool exceeded" }).style.position).toBe("fixed");
    expect(screen.queryByRole("group", { name: "Minimized windows" })).toBeNull();
  });

  it("focusFirstFocusable focuses the first enabled control and skips disabled/hidden ones (T-0515)", () => {
    render(
      <div role="group" aria-label="Window">
        <button type="button" disabled>
          Disabled first
        </button>
        <input type="hidden" />
        <button type="button">Real first</button>
        <button type="button">Later</button>
      </div>,
    );
    const container = screen.getByRole("group", { name: "Window" });
    expect(focusFirstFocusable(container)).toBe(true);
    expect(screen.getByRole("button", { name: "Real first" })).toBe(document.activeElement);
  });

  it("focusFirstFocusable reports false when there is nothing to focus (T-0515)", () => {
    render(<div role="group" aria-label="Empty window">just text</div>);
    expect(focusFirstFocusable(screen.getByRole("group", { name: "Empty window" }))).toBe(false);
    expect(document.activeElement).toBe(document.body);
  });

  it("the tray goes away with the last pill", () => {
    const view = render(
      <AppModal floating opened minimizable onClose={() => undefined} title="Fleet pool exceeded">
        b
      </AppModal>,
    );
    minimize("Fleet pool exceeded");
    expect(screen.getByRole("group", { name: "Minimized windows" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Fleet pool exceeded" }));
    expect(screen.queryByRole("group", { name: "Minimized windows" })).toBeNull();
    view.unmount();
    expect(document.querySelector("[data-pill-tray]")).toBeNull();
  });
});
