import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { toResearchOptions } from "./techModel";
import { ReplacedResearchOverlay } from "./ReplacedResearchOverlay";

function view(over: Record<string, unknown> = {}) {
  return toResearchOptions({
    tree: [],
    cost: 4,
    planets: { p1: 4 },
    trade_goods: 0,
    trade_good_value: 1,
    replaced: { name: "Propagation", tokens: 3 },
    ...over,
  });
}

describe("ReplacedResearchOverlay (Propagation, RULES.md 62.24)", () => {
  it("shows the tokens, the reason and the payment in a floating modal - never the technology tree", () => {
    const onResearch = vi.fn();
    render(
      <ReplacedResearchOverlay
        options={view()}
        title="Technology"
        subtitle="Secondary · 1 strategy token"
        busy={false}
        onResearch={onResearch}
      />,
    );
    const dialog = screen.getByRole("dialog", { name: "Technology research" });
    expect(dialog).toBeTruthy();
    expect(dialog.hasAttribute("data-floating")).toBe(true);
    expect(screen.getByRole("heading", { name: "Gain 3 command tokens" })).toBeTruthy();
    expect(screen.getAllByText("Cost 4 resources")).toHaveLength(1);
    expect(screen.getByText(/Propagation:/)).toBeTruthy();
    expect(screen.queryByRole("region", { name: "Technology tree" })).toBeNull();
    expect(screen.getByRole("button", { name: "Auto" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Gain 3 command tokens/ }));
    expect(onResearch).toHaveBeenCalledWith({ planets: ["p1"], trade_goods: 0 });
  });

  it("says Free once and states nothing is gained with no tokens in reinforcements", () => {
    const onResearch = vi.fn();
    render(
      <ReplacedResearchOverlay
        options={view({
          cost: 0,
          planets: {},
          replaced: { name: "Propagation", tokens: 0 },
        })}
        title="Technology"
        subtitle="Primary"
        busy={false}
        onResearch={onResearch}
      />,
    );
    expect(screen.getAllByText("Free")).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "Nothing is gained" })).toBeTruthy();
    expect(screen.getByText(/no command tokens are left in your reinforcements/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Continue/ }));
    expect(onResearch).toHaveBeenCalledWith({ planets: [], trade_goods: 0 });
  });

  it("shows Doctor Sucaban and Aello discounts, and sends the used discount", () => {
    const onResearch = vi.fn();
    render(
      <ReplacedResearchOverlay
        options={view({
          discount: 2,
          cost_discounts: [{ player: "p2", faction: "jolnar", name: "Aello" }],
        })}
        title="Technology"
        subtitle="Secondary · 1 strategy token"
        busy={false}
        onResearch={onResearch}
      />,
    );
    expect(screen.getByText(/Doctor Sucaban: cost reduced by/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Aello/ }));
    expect(screen.getAllByText("Cost 3 resources")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: /Gain 3 command tokens/ }));
    expect(onResearch).toHaveBeenCalledWith({
      planets: ["p1"],
      trade_goods: 0,
      discounts: ["p2"],
    });
  });

  it("restores the picked planet when Back returns to the first answer", () => {
    const onResearch = vi.fn();
    render(
      <ReplacedResearchOverlay
        options={view({ cost: 4, planets: { p1: 4, p2: 4 } })}
        initial={{ planets: ["p2"], trade_goods: 0 }}
        title="Technology"
        subtitle="Primary"
        busy={false}
        onResearch={onResearch}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Gain 3 command tokens/ }));
    expect(onResearch).toHaveBeenCalledWith({ planets: ["p2"], trade_goods: 0 });
  });

  it("names the second research as 'more' for the primary's paid step and offers Finish without it", () => {
    const onDecline = vi.fn();
    render(
      <ReplacedResearchOverlay
        options={view({ cost: 6, planets: { p1: 4, p2: 2 } })}
        more
        title="Technology"
        subtitle="Primary · second research"
        busy={false}
        declineLabel="Finish without it"
        onDecline={onDecline}
        onResearch={() => {}}
      />,
    );
    expect(screen.getAllByText(/6 resources/)).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "Gain 3 more for 6 resources" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Gain 3 more command tokens/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Finish without it/ }));
    expect(onDecline).toHaveBeenCalledTimes(1);
  });
});
