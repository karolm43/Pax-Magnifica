/*
 * The strategy primary dock joins the floating window stack (T-0456): a newer decision window
 * (fleet pool) opens in front, the dock waits concealed with its picks kept and is named in the
 * front window's header; the Decisions column yields to the dock like to any other window.
 */
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppModal, useFloatingStack } from "@/shared/ui/AppModal";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { DecisionColumn } from "@/domains/offers/DecisionColumn";
import { PromptDock } from "./PromptDock";

const DOCK = "Construction - place a structure";

/** Local state of the dock's content (Construction's planet pick): must survive waiting. */
function Picker() {
  const [pick, setPick] = useState<string | null>(null);
  return (
    <button type="button" onClick={() => setPick("Mecatol Rex")}>
      {pick ? `Picked ${pick}` : "Pick a planet"}
    </button>
  );
}

function Screen({ fleetPool }: { fleetPool: boolean }) {
  return (
    <>
      <PromptDock label={DOCK}>
        <Picker />
      </PromptDock>
      <AppModal floating opened={fleetPool} minimizable onClose={() => undefined} title="Fleet pool exceeded">
        pick ships
      </AppModal>
    </>
  );
}

afterEach(() => {
  act(() => useFloatingStack.setState({ order: [] }));
});

describe("PromptDock in the floating window stack (T-0456)", () => {
  it("waits behind a newer window with its picks kept, then comes back", () => {
    const view = render(<Screen fleetPool={false} />);
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Pick a planet" }));

    act(() => view.rerender(<Screen fleetPool />));
    const front = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    // The dock is concealed (not unmounted) and never paints over the front window.
    expect(screen.queryByRole("dialog", { name: DOCK })).toBeNull();
    expect(screen.getByText("Picked Mecatol Rex")).not.toBeVisible();
    // Named twice: the front window's header handle and the dock's own pill.
    expect(within(front).getByRole("button", { name: `Show waiting window: ${DOCK}` })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: DOCK })).toBeInTheDocument();

    act(() => view.rerender(<Screen fleetPool={false} />));
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Picked Mecatol Rex" })).toBeVisible();
    expect(screen.queryByRole("button", { name: DOCK })).toBeNull();
  });

  it("the front window's handle brings the dock to the front, and the dock names the window behind", () => {
    render(<Screen fleetPool />);
    const front = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    fireEvent.click(within(front).getByRole("button", { name: `Show waiting window: ${DOCK}` }));
    const dock = screen.getByRole("dialog", { name: DOCK });
    expect(screen.queryByRole("dialog", { name: "Fleet pool exceeded" })).toBeNull();
    expect(
      within(dock).getByRole("button", { name: "Show waiting window: Fleet pool exceeded" }),
    ).toBeInTheDocument();
  });

  it("minimizing the dock leaves the stack; restoring its pill brings it back in front", () => {
    render(<PromptDock label={DOCK}>body</PromptDock>);
    fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
    expect(screen.queryByRole("dialog", { name: DOCK })).toBeNull();
    expect(useFloatingStack.getState().order).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: DOCK }));
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    expect(useFloatingStack.getState().order.map((e) => e.label)).toEqual([DOCK]);
  });

  it("minimizing the dock keeps its picks and releases the Decisions column (T-0457)", async () => {
    function WithColumn() {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
            optional={null}
            onMinimize={() => {}}
          />
          <PromptDock label={DOCK}>
            <Picker />
          </PromptDock>
        </>
      );
    }
    render(<WithColumn />);
    fireEvent.click(screen.getByRole("button", { name: "Pick a planet" }));
    const region = screen.getByRole("region", { name: "Decisions" });
    await act(async () => {
      await Promise.resolve();
    });
    expect(region).toHaveAttribute("data-collapsed");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
      await Promise.resolve();
    });
    // Concealed, not unmounted; a minimized dock is no window the column must yield to.
    expect(screen.queryByRole("dialog", { name: DOCK })).toBeNull();
    expect(screen.getByText("Picked Mecatol Rex")).not.toBeVisible();
    expect(region).not.toHaveAttribute("data-collapsed");
    // Its pill joins the shared tray; restoring brings the dock back with the pick.
    const tray = screen.getByRole("group", { name: "Minimized windows" });
    await act(async () => {
      fireEvent.click(within(tray).getByRole("button", { name: DOCK }));
      await Promise.resolve();
    });
    expect(screen.getByRole("button", { name: "Picked Mecatol Rex" })).toBeVisible();
  });

  it("a minimized dock ignores Enter and Esc (T-0457)", () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    render(
      <PromptDock label={DOCK}>
        <DecisionFrame ariaLabel="Decision: Construction" title="Construction" onUse={onUse} onSkip={onSkip} />
      </PromptDock>,
    );
    // Shown: the dock's frame answers its keys.
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
    // Minimized: still mounted (picks kept), but a decision the player cannot see never answers.
    fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it("the Decisions column collapses to its bar while the dock is open", async () => {
    function WithColumn({ dock }: { dock: boolean }) {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
            optional={null}
            onMinimize={() => {}}
          />
          {dock ? <PromptDock label={DOCK}>body</PromptDock> : null}
        </>
      );
    }
    const view = render(<WithColumn dock={false} />);
    const region = screen.getByRole("region", { name: "Decisions" });
    expect(region).not.toHaveAttribute("data-collapsed");
    await act(async () => {
      view.rerender(<WithColumn dock />);
      await Promise.resolve();
    });
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    expect(region).toHaveAttribute("data-collapsed");
    expect(screen.queryByRole("group", { name: "Decision: A" })).toBeNull();
  });
});
