import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";
import { hintFor } from "./Named";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
  },
  systemName: (pos) => (pos === "112" ? "Mecatol Rex" : `System ${pos}`),
  systemHint: () => "",
};

const SYSTEM = "112";

function renderHeadline(activity: Activity) {
  const view = describeActivity(activity, ctx);
  render(<h1 data-testid="headline">{view.headline}</h1>);
  return screen.getByTestId("headline");
}

describe("describeActivity — unit names hover with their catalog stats (T-0585)", () => {
  it("a move line keeps its text and wraps each unit name in a Named marker", () => {
    const headline = renderHeadline({
      kind: "tactical",
      action: "tactical.move",
      actor_id: "p1",
      target_id: null,
      subject: "101",
      detail: null,
      round: 3,
      phase: "action",
      facts: [
        { type: "moved", player_id: "p1", value: "cruiser", delta: 2, detail: SYSTEM },
        { type: "moved", player_id: "p1", value: "carrier", delta: 1, detail: SYSTEM },
      ],
    } as unknown as Activity);

    expect(headline).toHaveTextContent(
      "Red moved 2 cruisers, 1 carrier from System 101 to Mecatol Rex",
    );
    const cruisers = screen.getByText("cruisers");
    expect(cruisers.tagName).toBe("I");
    expect(cruisers).toHaveAttribute("tabindex", "0");
    const carrier = screen.getByText("carrier");
    expect(carrier.tagName).toBe("I");
    expect(carrier).toHaveAttribute("tabindex", "0");
  });

  it("hovering a unit name shows cost, combat, move and capacity from static data", async () => {
    const user = userEvent.setup();
    renderHeadline({
      kind: "tactical",
      action: "tactical.move",
      actor_id: "p1",
      target_id: null,
      subject: "101",
      detail: null,
      round: 3,
      phase: "action",
      facts: [
        { type: "moved", player_id: "p1", value: "cruiser", delta: 2, detail: SYSTEM },
        { type: "moved", player_id: "p1", value: "carrier", delta: 1, detail: SYSTEM },
      ],
    } as unknown as Activity);

    await user.hover(screen.getByText("cruisers"));
    expect(await screen.findByText("Cruiser I")).toBeTruthy();
    expect(screen.getByText("Cost: 2")).toBeTruthy();
    expect(screen.getByText("Combat: 7+")).toBeTruthy();
    expect(screen.getByText("Move: 2")).toBeTruthy();
  });

  it("the unit hint reads capacity and abilities from static data, including async ids", () => {
    const carrier = hintFor("unit", "carrier");
    expect(carrier?.name).toBe("Carrier I");
    expect(carrier?.lines).toContain("Cost: 3");
    expect(carrier?.lines).toContain("Combat: 9+");
    expect(carrier?.lines).toContain("Move: 1");
    expect(carrier?.lines).toContain("Capacity: 4");

    const dock = hintFor("unit", "spacedock");
    expect(dock?.lines.join(" ")).toContain("PRODUCTION");

    expect(hintFor("unit", "ca")?.name).toBe("Cruiser I");
    expect(hintFor("unit", "definitely-not-a-unit")).toBeNull();
  });
});
