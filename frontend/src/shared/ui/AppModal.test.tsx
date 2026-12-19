/*
 * Decision windows never stack and never cover the top bar (T-0435, WINDOWS_REVIEW N2/N11):
 * the newest floating window is the one shown, an older minimizable one waits as its pill, and a
 * floating frame starts below `--map-viewport-top`. It is top-aligned, bound to the free space
 * above the hand dock and scrolls its body with a "More below" cue (T-0495, finding C / N11).
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppModal, useFloatingStack } from "./AppModal";
import { DecisionFrame } from "./DecisionFrame";
import { WINDOW_SLOT_DECISION_CLASS } from "@/shared/layout/windowSlots";

const dsCss = readFileSync(resolve(__dirname, "../../ds/ds.module.css"), "utf8");
const slotsCss = readFileSync(resolve(__dirname, "../../styles/windowSlots.css"), "utf8");

/** The decision slot's frame rule (`.window-slot-decision { ... }`). */
function decisionRule(): string {
  const start = slotsCss.indexOf(`.${WINDOW_SLOT_DECISION_CLASS} {`);
  expect(start).toBeGreaterThanOrEqual(0);
  return slotsCss.slice(start, slotsCss.indexOf("}", start));
}

/** Local state of a window's content (like Construction's `pick`): must survive waiting. */
function Picker() {
  const [pick, setPick] = useState<string | null>(null);
  return (
    <button type="button" onClick={() => setPick("Mecatol Rex")}>
      {pick ? `Picked ${pick}` : "Pick a planet"}
    </button>
  );
}

function Pair({ second }: { second: boolean }) {
  return (
    <>
      <AppModal floating opened minimizable onClose={() => undefined} title="Construction - primary">
        <Picker />
      </AppModal>
      <AppModal floating opened={second} minimizable onClose={() => undefined} title="Fleet pool exceeded">
        second
      </AppModal>
    </>
  );
}

afterEach(() => {
  // Unmounting drops every window; this only guards against a test that failed half-way.
  act(() => useFloatingStack.setState({ order: [] }));
});

describe("AppModal stacking (T-0435 step 4)", () => {
  it("a second floating window opens in front; the first waits as its pill, then comes back", () => {
    const view = render(<Pair second={false} />);
    expect(screen.getByRole("dialog", { name: "Construction - primary" })).toBeInTheDocument();
    act(() => view.rerender(<Pair second />));
    expect(screen.getByRole("dialog", { name: "Fleet pool exceeded" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "Construction - primary" })).toBeNull();
    expect(screen.getByRole("button", { name: "Construction - primary" })).toBeInTheDocument();
    // The fleet pool is resolved: the primary window is back by itself.
    act(() => view.rerender(<Pair second={false} />));
    expect(screen.getByRole("dialog", { name: "Construction - primary" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Construction - primary" })).toBeNull();
  });

  it("a waiting window stays mounted: its picks survive a newer window (review 2)", () => {
    const view = render(<Pair second={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Pick a planet" }));
    expect(screen.getByRole("button", { name: "Picked Mecatol Rex" })).toBeInTheDocument();
    act(() => view.rerender(<Pair second />));
    // Concealed, not unmounted: hidden from the accessibility tree, still in the document.
    expect(screen.queryByRole("button", { name: "Picked Mecatol Rex" })).toBeNull();
    expect(screen.getByText("Picked Mecatol Rex")).not.toBeVisible();
    act(() => view.rerender(<Pair second={false} />));
    expect(screen.getByRole("button", { name: "Picked Mecatol Rex" })).toBeVisible();
  });

  it("the front window's header names the window waiting behind it (review 3)", () => {
    render(<Pair second />);
    const front = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    const handle = within(front).getByRole("button", {
      name: "Show waiting window: Construction - primary",
    });
    fireEvent.click(handle);
    expect(screen.getByRole("dialog", { name: "Construction - primary" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "Fleet pool exceeded" })).toBeNull();
    const back = screen.getByRole("dialog", { name: "Construction - primary" });
    expect(
      within(back).getByRole("button", { name: "Show waiting window: Fleet pool exceeded" }),
    ).toBeInTheDocument();
  });

  it("restoring the waiting pill brings that window to the front", () => {
    render(<Pair second />);
    fireEvent.click(screen.getByRole("button", { name: "Construction - primary" }));
    expect(screen.getByRole("dialog", { name: "Construction - primary" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "Fleet pool exceeded" })).toBeNull();
    expect(screen.getByRole("button", { name: "Fleet pool exceeded" })).toBeInTheDocument();
  });

  it("clicking the waiting chip moves focus into the restored window (T-0462)", async () => {
    render(<Pair second />);
    const front = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    fireEvent.click(
      within(front).getByRole("button", { name: "Show waiting window: Construction - primary" }),
    );
    const restored = screen.getByRole("dialog", { name: "Construction - primary" });
    await waitFor(() => expect(restored.contains(document.activeElement)).toBe(true));
    expect(document.activeElement).not.toBe(document.body);
  });

  it("restoring the waiting pill moves focus into the restored window (T-0462)", async () => {
    render(<Pair second />);
    fireEvent.click(screen.getByRole("button", { name: "Construction - primary" }));
    const restored = screen.getByRole("dialog", { name: "Construction - primary" });
    await waitFor(() => expect(restored.contains(document.activeElement)).toBe(true));
    expect(document.activeElement).not.toBe(document.body);
  });

  it("a restore not from a click does not pull focus out of a textbox (T-0462 review)", () => {
    const view = render(
      <>
        <input aria-label="Chat message" />
        <Pair second />
      </>,
    );
    const textbox = screen.getByLabelText("Chat message");
    textbox.focus();
    expect(document.activeElement).toBe(textbox);
    // The front window closes (no chip/pill click): the waiting one becomes front by itself.
    act(() =>
      view.rerender(
        <>
          <input aria-label="Chat message" />
          <Pair second={false} />
        </>,
      ),
    );
    expect(screen.getByRole("dialog", { name: "Construction - primary" })).toBeInTheDocument();
    expect(document.activeElement).toBe(textbox);
  });

  it("minimizing the front window gives the front back to the one below", () => {
    render(<Pair second />);
    const front = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    fireEvent.click(within(front).getByRole("button", { name: "Minimize to see the board" }));
    expect(screen.getByRole("dialog", { name: "Construction - primary" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Fleet pool exceeded" })).toBeInTheDocument();
    // Nothing waits behind it any more (the fleet pool was minimized by the player, not stacked).
    expect(screen.queryByRole("button", { name: /^Show waiting window/ })).toBeNull();
  });

  it("a stacked window's decision frame keeps its keys off while it waits (review 2)", () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    function Stacked({ second }: { second: boolean }) {
      return (
        <>
          <AppModal floating opened minimizable onClose={() => undefined} title="Secondary">
            <DecisionFrame embedded ariaLabel="Decision: Follow" title="Follow" onUse={onUse} onSkip={onSkip} />
          </AppModal>
          <AppModal
            floating
            opened={second}
            minimizable
            closeOnEscape={false}
            onClose={() => undefined}
            title="Fleet pool exceeded"
          >
            pool
          </AppModal>
        </>
      );
    }
    const view = render(<Stacked second />);
    fireEvent.keyDown(window, { key: "Enter" });
    expect(onUse).not.toHaveBeenCalled();
    act(() => view.rerender(<Stacked second={false} />));
    fireEvent.keyDown(window, { key: "Enter" });
    expect(onUse).toHaveBeenCalledTimes(1);
  });
});

describe("AppModal below the top bar (T-0435 step 3)", () => {
  it("a floating frame takes the decision slot: below --map-viewport-top and the banner slot (T-0740)", () => {
    render(
      <AppModal floating opened onClose={() => undefined} title="Politics">
        body
      </AppModal>,
    );
    const inner = screen.getByRole("dialog", { name: "Politics" }).parentElement as HTMLElement;
    expect(inner).toHaveClass(WINDOW_SLOT_DECISION_CLASS);
    // No inline padding may override the slot's place.
    expect(inner.style.paddingTop).toBe("");
    expect(inner.style.paddingBottom).toBe("");
    expect(inner.style.right).toBe("");
    expect(slotsCss).toMatch(
      /--slot-top:\s*calc\(max\(var\(--map-viewport-top, 0px\), var\(--banner-slot-h, 0px\)\) \+ var\(--slot-gap\)\)/,
    );
    expect(decisionRule()).toMatch(/--ds-modal-top:\s*var\(--slot-decision-top\)/);
    expect(decisionRule()).toMatch(/padding:\s*var\(--slot-decision-top\)/);
    // The top never goes above --slot-top: the clock shift is clamped at 0 from below.
    expect(slotsCss).toMatch(/--slot-decision-top:\s*calc\(\s*var\(--slot-top\) \+\s*clamp\(\s*0px,/);
  });

  it("a centred (non-floating) window still clears an open banner", () => {
    render(
      <AppModal opened onClose={() => undefined} title="Settings">
        body
      </AppModal>,
    );
    const inner = screen.getByRole("dialog", { name: "Settings" }).parentElement as HTMLElement;
    expect(inner).not.toHaveClass(WINDOW_SLOT_DECISION_CLASS);
    expect(inner.style.paddingTop).toContain("--banner-slot-h");
  });

  it("centres a floating frame in the free band above the measured dock", () => {
    render(
      <AppModal floating opened onClose={() => undefined} title="Politics">
        body
      </AppModal>,
    );
    const dialog = screen.getByRole("dialog", { name: "Politics" });
    const inner = dialog.parentElement as HTMLElement;
    // The slot pads the frame down to the measured hand; the window is at most that wide.
    expect(decisionRule()).toMatch(/calc\(var\(--hand-dock-clear, var\(--slot-dock-reserve\)\) \+ var\(--slot-gap\)\)/);
    expect(dialog.style.maxWidth).toBe("100%");
    expect(inner.style.alignItems).toBe("center");
    const rule = (name: string) =>
      dsCss.slice(dsCss.indexOf(`:where(.${name})`), dsCss.indexOf("}", dsCss.indexOf(`:where(.${name})`)));
    expect(rule("modalInnerFloating")).toMatch(/align-items:\s*flex-start/);
    const floatingMax = rule("modalFloating");
    expect(floatingMax).toMatch(/max-height:[^;]*var\(--ds-modal-top/);
    expect(floatingMax).toMatch(/max-height:[^;]*var\(--hand-dock-clear/);
    // Both rules are zero-specificity `:where`: the floating bound must come after `.modal`'s own.
    expect(dsCss.indexOf(":where(.modalFloating)")).toBeGreaterThan(dsCss.indexOf(":where(.modal) {"));
    expect(dsCss).toMatch(/:where\(\.modalBody\)\s*\{[^}]*overflow-y:\s*auto[^}]*min-height:\s*0/);
  });

  it("a floating window taller than its space shows the 'More below' cue, which scrolls it on (T-0495)", () => {
    let scrollTop = 0;
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockReturnValue(1200);
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(400);
    vi.spyOn(proto, "scrollTop", "get").mockImplementation(() => scrollTop);
    vi.spyOn(proto, "scrollTop", "set").mockImplementation((value: number) => {
      scrollTop = value;
    });
    try {
      render(
        <AppModal floating opened onClose={() => undefined} title="Politics">
          <p>Put each agenda on the top or the bottom of the deck.</p>
        </AppModal>,
      );
      const dialog = screen.getByRole("dialog", { name: "Politics" });
      fireEvent.click(within(dialog).getByRole("button", { name: "More below" }));
      expect(scrollTop).toBeGreaterThan(0);
      // Scrolled to the end: the cue goes.
      scrollTop = 800;
      fireEvent.scroll(screen.getByText(/Put each agenda/).parentElement as HTMLElement);
      expect(within(dialog).queryByRole("button", { name: "More below" })).toBeNull();
    } finally {
      vi.restoreAllMocks();
    }
  });

  it("a floating window that fits shows no cue", () => {
    render(
      <AppModal floating opened onClose={() => undefined} title="Politics">
        body
      </AppModal>,
    );
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
  });

  it("a modal (non-floating) window keeps its frame", () => {
    render(
      <AppModal opened onClose={() => undefined} title="Settings">
        body
      </AppModal>,
    );
    const inner = screen.getByRole("dialog", { name: "Settings" }).parentElement as HTMLElement;
    expect(inner.style.paddingTop).not.toContain("--map-viewport-top");
  });
});
