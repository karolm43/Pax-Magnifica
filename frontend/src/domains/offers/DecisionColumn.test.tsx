import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Popover } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { DecisionColumn } from "./DecisionColumn";

/** A row source with nothing to show (no invite, no open window): renders nothing. */
function Nothing() {
  return null;
}

describe("DecisionColumn (DecisionCenter layout)", () => {
  it("nothing pending: no column at all (no idle box, nothing for screen readers)", () => {
    render(<DecisionColumn required={<Nothing />} optional={<Nothing />} onMinimize={() => {}} />);
    expect(screen.queryByRole("region", { name: "Decisions" })).toBeNull();
    expect(screen.queryByText(/Nothing to decide/)).toBeNull();
    expect(screen.queryByRole("button", { name: /Minimize decisions/ })).toBeNull();
  });

  it("required decisions are expanded above the optional section", () => {
    render(
      <DecisionColumn
        required={<DecisionFrame ariaLabel="Decision: Assault Cannon" title="Assault Cannon" required onUse={() => {}} useLabel="Confirm" />}
        optional={
          <DecisionFrame
            ariaLabel="Available now: Sardakk hero"
            title="Sardakk hero"
            text="After you move ships into a system, you may do something."
            onUse={() => {}}
            useLabel="Use Sardakk hero"
            shortcuts={false}
            collapsible
          />
        }
      />,
    );
    expect(screen.getByRole("region", { name: "Decisions" })).toBeInTheDocument();
    const required = screen.getByRole("group", { name: "Required decisions" });
    const optional = screen.getByRole("region", { name: "Optional decisions" });
    expect(required.compareDocumentPosition(optional) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // Required: full frame with its button.
    expect(screen.getByRole("button", { name: /^Confirm/ })).toBeInTheDocument();
    // Optional: a collapsed row until clicked.
    expect(screen.queryByRole("button", { name: "Use Sardakk hero" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show details: Sardakk hero" }));
    expect(screen.getByRole("button", { name: "Use Sardakk hero" })).toBeInTheDocument();
  });

  it("only optional prompts: no empty required box; the section collapses from its heading", () => {
    render(
      <DecisionColumn
        required={<Nothing />}
        optional={
          <>
            <DecisionFrame ariaLabel="Available now: A" title="A" collapsible />
            <DecisionFrame ariaLabel="Available now: B" title="B" collapsible />
          </>
        }
      />,
    );
    expect(screen.queryByRole("group", { name: "Required decisions" })).toBeNull();
    const head = screen.getByRole("button", { name: /Optional/ });
    expect(head).toHaveTextContent("2");
    expect(head).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("group", { name: "Available now: A" })).toBeInTheDocument();
    fireEvent.click(head);
    expect(head).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("group", { name: "Available now: A" })).toBeNull();
  });

  it("collapses to its bar while another window is open; the bar shows it on demand (T-0435)", async () => {
    function Screen({ fleetPool }: { fleetPool: boolean }) {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
            optional={<DecisionFrame ariaLabel="Available now: B" title="B" collapsible />}
            onMinimize={() => {}}
          />
          <AppModal floating opened={fleetPool} onClose={() => {}} title="Fleet pool exceeded">
            pick ships
          </AppModal>
        </>
      );
    }
    const view = render(<Screen fleetPool={false} />);
    const region = screen.getByRole("region", { name: "Decisions" });
    expect(region).not.toHaveAttribute("data-collapsed");
    expect(screen.getByRole("group", { name: "Decision: A" })).toBeInTheDocument();

    // MutationObserver callbacks are microtasks: the async act lets them run.
    await act(async () => {
      view.rerender(<Screen fleetPool />);
      await Promise.resolve();
    });
    expect(screen.getByRole("dialog", { name: "Fleet pool exceeded" })).toBeInTheDocument();
    expect(region).toHaveAttribute("data-collapsed");
    expect(screen.queryByRole("group", { name: "Decision: A" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Minimize decisions/ })).toBeNull();
    const show = screen.getByRole("button", { name: "Show decisions (2 waiting)" });
    expect(show).toHaveAttribute("aria-expanded", "false");

    // Expanding by click still works while the other window stays open.
    fireEvent.click(show);
    expect(region).not.toHaveAttribute("data-collapsed");
    expect(screen.getByRole("group", { name: "Decision: A" })).toBeInTheDocument();

    // The other window closes, then opens again: the column yields again.
    await act(async () => {
      view.rerender(<Screen fleetPool={false} />);
      await Promise.resolve();
    });
    expect(region).not.toHaveAttribute("data-collapsed");
    await act(async () => {
      view.rerender(<Screen fleetPool />);
      await Promise.resolve();
    });
    expect(region).toHaveAttribute("data-collapsed");
  });

  it("collapsed: Enter / Esc do not answer the offer the player cannot see (T-0435 review 1)", async () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    function Screen({ fleetPool }: { fleetPool: boolean }) {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={onUse} onSkip={onSkip} />}
            optional={<Nothing />}
          />
          <AppModal
            floating
            opened={fleetPool}
            onClose={() => {}}
            closeOnEscape={false}
            withCloseButton={false}
            title="Fleet pool exceeded"
          >
            pick ships
          </AppModal>
        </>
      );
    }
    const view = render(<Screen fleetPool />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("region", { name: "Decisions" })).toHaveAttribute("data-collapsed");
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).not.toHaveBeenCalled();
    expect(onSkip).not.toHaveBeenCalled();
    // The other window closes: the offer is shown again and its keys work again.
    await act(async () => {
      view.rerender(<Screen fleetPool={false} />);
      await Promise.resolve();
    });
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it("an open ds Popover or its own decision frames do not collapse it", async () => {
    render(
      <>
        <DecisionColumn
          required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
          optional={<Nothing />}
        />
        <Popover opened>
          <Popover.Target>
            <button type="button">Help</button>
          </Popover.Target>
          <Popover.Dropdown>
            <p>How fleet pools work</p>
          </Popover.Dropdown>
        </Popover>
      </>,
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByText("How fleet pools work")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Decisions" })).not.toHaveAttribute("data-collapsed");
  });

  it("docked in the battle window: the decisions without a bar to drag or minimize", () => {
    render(
      <DecisionColumn
        docked
        required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
        optional={<Nothing />}
        onMinimize={() => {}}
      />,
    );
    expect(screen.getByRole("region", { name: "Decisions" })).toHaveAttribute("data-docked");
    expect(screen.getByRole("group", { name: "Decision: A" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Minimize decisions/ })).toBeNull();
  });
});
