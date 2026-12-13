/*
 * PlayerChip / colour names (T-0489, PT-12): a player chip never shows the raw colour id
 * ("LGY" / "GRN"). When the chip already shows the player/faction name, the colour caption
 * is dropped; with no name at all, the chip falls back to the colour display name.
 * `colorLabel` resolves any case/spelling of a colour to its display name.
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { colorLabel } from "@/domains/setup/playerColors";
import { PlayerChip } from "./PlayerChip";
import type { PromptPlayer } from "./strategyPrompt";

const named: PromptPlayer = {
  discordId: "p1",
  color: "LGY",
  faction: "sol",
  displayName: "Aurelia",
};

const nameless: PromptPlayer = { discordId: "p2", color: "GRN" };

describe("PlayerChip colour names (PT-12)", () => {
  it("named player: shows the name, no raw colour id and no colour caption", () => {
    render(<PlayerChip player={named} />);
    expect(screen.getByRole("button")).toBeTruthy();
    expect(screen.getByText("Aurelia")).toBeTruthy();
    expect(screen.queryByText("LGY")).toBeNull();
    expect(screen.queryByText("Light Gray")).toBeNull();
  });

  it("nameless player: falls back to the colour display name, never the id", () => {
    render(<PlayerChip player={nameless} />);
    expect(screen.getByText("Green")).toBeTruthy();
    expect(screen.queryByText("GRN")).toBeNull();
  });
});

describe("colorLabel (PT-12)", () => {
  it("is case-insensitive and accepts aliases and names", () => {
    expect(colorLabel("LGY")).toBe("Light Gray");
    expect(colorLabel("lgy")).toBe("Light Gray");
    expect(colorLabel("lightgray")).toBe("Light Gray");
    expect(colorLabel("GRN")).toBe("Green");
    expect(colorLabel("green")).toBe("Green");
    expect(colorLabel("unknown-colour")).toBe("unknown-colour");
  });
});
