import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ActionCardOption } from "@/api/useActionCard";
import { DeclineRow } from "./DecisionTiles";

/**
 * T-0437 (docs/audit/2026-12-09/WINDOWS_REVIEW.md N3): in the Harrow "Extra die" pick the third,
 * dashed tile looked empty because the battle column cut it. It is the real "No extra die" option
 * (`src/core/hooks/factions/l1z1x.py` harrow_inputs), drawn as a compact decline tile that always
 * carries its label.
 */
const css = readFileSync(resolve(__dirname, "DecisionFields.module.css"), "utf8");

function rule(selector: string): string {
  const start = css.lastIndexOf(`\n${selector} {`);
  expect(start, `${selector} rule exists`).toBeGreaterThanOrEqual(0);
  return css.slice(start, css.indexOf("}", start));
}

const NO_EXTRA: ActionCardOption = { id: "none", label: "No extra die", value: "none" } as ActionCardOption;

describe("DeclineRow (T-0437, N3)", () => {
  it("draws the decline as a labelled, pressable tile, not an empty placeholder", () => {
    const onPick = vi.fn();
    render(<DeclineRow options={[NO_EXTRA]} isSelected={() => false} disabled={false} onPick={onPick} />);
    const tile = screen.getByRole("button", { name: /No extra die/ });
    expect(tile).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(tile);
    expect(onPick).toHaveBeenCalledWith("none");
  });

  it("renders nothing when there is no decline option", () => {
    const { container } = render(
      <DeclineRow options={[]} isSelected={() => false} disabled={false} onPick={() => {}} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("keeps the decline tile compact next to the 56 px option tiles", () => {
    expect(rule(".tile")).toMatch(/min-height:\s*56px/);
    expect(rule(".declineRow .tile")).toMatch(/min-height:\s*40px/);
  });
});
