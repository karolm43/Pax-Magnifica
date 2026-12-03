import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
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
