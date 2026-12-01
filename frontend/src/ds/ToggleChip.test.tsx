import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ToggleChip } from "./forms";

describe("ToggleChip", () => {
  it("is a pressed-state button that reports the next value Switch-style", () => {
    const onChange = vi.fn<(event: { currentTarget: { checked: boolean } }) => void>();
    const { rerender } = render(<ToggleChip checked={false} onChange={onChange} label="Use Imperator" />);
    const chip = screen.getByRole("button", { name: "Use Imperator" });
    expect(chip).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(chip);
    expect(onChange.mock.calls[0][0].currentTarget.checked).toBe(true);
    rerender(<ToggleChip checked onChange={onChange} label="Use Imperator" />);
    expect(screen.getByRole("button", { name: /Use Imperator/ })).toHaveAttribute("aria-pressed", "true");
  });

  it("does nothing while disabled", () => {
    const onChange = vi.fn();
    render(<ToggleChip checked={false} onChange={onChange} label="X" disabled />);
    fireEvent.click(screen.getByRole("button", { name: "X" }));
    expect(onChange).not.toHaveBeenCalled();
  });
});
