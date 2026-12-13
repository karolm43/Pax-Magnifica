import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { FloatingMapToolbar } from "./FloatingMapToolbar";

vi.mock("@/domains/game-shell/components/ActivityPanel", () => ({
  EventsHub: () => null,
  useActivityUnread: () => 0,
}));
vi.mock("@/domains/game-shell/components/SecretHand", () => ({ SecretHand: () => null }));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({
    data: { actionCards: [1, 2], secretObjectives: [1], promissoryNotes: [1, 2, 3] },
    isLoading: false,
    error: null,
  }),
}));
vi.mock("@/domains/game-shell/components/SecretHand/useSecretHandAccess", () => ({
  useSecretHandAccess: () => ({ canViewSecretHand: true }),
}));
vi.mock("@/domains/chronicle", () => ({ ChronicleBook: () => null, ChronicleButton: () => null }));
vi.mock("@/shared/audio/AudioSettingsButton", () => ({ AudioSettingsButton: () => null }));

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

/** The body of the first CSS rule whose selector list is exactly `selector`. */
function rule(css: string, selector: string): string {
  const escaped = selector.replace(/[.[\]()]/g, "\\$&");
  // Starts after the previous rule's `}` (or a comment's `*/`), so `.b` never matches inside `.a,\n.b`.
  return new RegExp(`(?:^|\\}|\\*/)\\s*${escaped}\\s*\\{([^}]*)\\}`).exec(css)?.[1] ?? "";
}

describe("the 'Your cards' chip clears the turn panel (PT-05)", () => {
  it("renders at the right offset the shell passes", () => {
    render(<FloatingMapToolbar gameId="g" rightOffset="16px" />);
    const chip = screen.getByRole("button", { name: "Your cards" });
    expect(chip).toHaveStyle({ right: "16px" });
    expect(chip).toHaveTextContent("2 actions · 1 secrets · 3 notes");
  });

  it("stands above the turn panel's published top edge, not on the bottom corner", () => {
    const css = read("./FloatingMapToolbar.module.css");
    const shared = rule(css, ".hand,\n.handPanel");
    // The turn panel (TurnControls .actionZone) publishes its top edge as --hud-action-top.
    expect(shared).toMatch(
      /--hand-chip-bottom:\s*max\(16px,\s*calc\(100vh - var\(--hud-action-top, 100vh\) \+ 12px\)\)/,
    );
    expect(read("../TurnControls/TurnControls.tsx")).toMatch(/useHudMetric\(actionDrag\.el,\s*"--hud-action-top"/);
    expect(rule(css, ".hand")).toMatch(/bottom:\s*var\(--hand-chip-bottom\)/);
    expect(rule(css, ".hand")).not.toMatch(/bottom:\s*16px/);
  });

  it("opens the hand panel above the chip wherever the chip stands", () => {
    const panel = rule(read("./FloatingMapToolbar.module.css"), ".handPanel");
    expect(panel).toMatch(/bottom:\s*calc\(var\(--hand-chip-bottom\) \+ 54px\)/);
    // Its height shrinks with the room left under the top bar (floor 240 px).
    expect(panel).toMatch(/max\(240px,\s*calc\(100vh - var\(--map-viewport-top\) - var\(--hand-chip-bottom\)/);
  });
});
