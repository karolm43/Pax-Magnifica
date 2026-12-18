import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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

it("defaults to a rail at 1440, then remembers an explicit fold across resizes", async () => {
  render(<FloatingMapToolbar gameId="g" rightOffset="16px" />);
  const events = screen.getByRole("button", { name: "Events" });
  const resize = (width: number) => {
    vi.stubGlobal("innerWidth", width);
    fireEvent(window, new Event("resize"));
  };
  try {
    resize(1366);
    expect(events).toHaveAttribute("aria-expanded", "false");
    resize(1440);
    await waitFor(() =>
      expect(screen.getByRole("complementary", { name: "Activity & History" })).toBeVisible(),
    );
    fireEvent.click(events);
    resize(1920);
    expect(events).toHaveAttribute("aria-expanded", "false");
  } finally {
    vi.unstubAllGlobals();
    localStorage.removeItem("ti4_activity_rail");
  }
});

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
    // 100vh is divided by --ui-scale (T-0703): layout viewport height, like --hud-action-top.
    expect(shared).toMatch(
      /--hand-chip-bottom:\s*max\(16px,\s*calc\(calc\(100vh \/ var\(--ui-scale\)\) - var\(--hud-action-top, calc\(100vh \/ var\(--ui-scale\)\)\) \+ 12px\)\)/,
    );
    expect(read("../TurnControls/TurnControls.tsx")).toMatch(/useHudMetric\(actionDrag\.el,\s*"--hud-action-top"/);
    expect(rule(css, ".hand")).toMatch(/bottom:\s*var\(--hand-chip-bottom\)/);
    expect(rule(css, ".hand")).not.toMatch(/bottom:\s*16px/);
  });

  it("opens the hand panel above the chip wherever the chip stands", () => {
    const panel = rule(read("./FloatingMapToolbar.module.css"), ".handPanel");
    // Bottom edge: just above the chip (chip ~48px + 6px gap); top edge: below the top bar,
    // raised only to cap the derived height at 520px. No height/max-height is declared at all -
    // the panel stretches between the edges, so no calc can go negative and drop to `none`.
    expect(panel).toMatch(/--hand-panel-bottom:[\s\S]*calc\(var\(--hand-chip-bottom\) \+ 54px\)/);
    expect(panel).toMatch(/bottom:\s*var\(--hand-panel-bottom\)/);
    expect(panel).toMatch(
      /top:\s*max\(\s*calc\(var\(--map-viewport-top\) \+ 8px\),\s*calc\(calc\(100vh \/ var\(--ui-scale\)\) - var\(--hand-panel-bottom\) - 520px\)\s*\)/,
    );
    expect(panel).not.toMatch(/(^|\n)\s*height:/);
    expect(panel).not.toMatch(/max-height:/);
  });

  it("tall turn panel: the panel anchors to the top bar and extends down over the chip (attempt 2)", () => {
    // A tall turn panel lifts the chip to within ~120px of the top bar: there is no usable room
    // ABOVE the chip. The bottom edge is then capped by the room under the top bar (120px of
    // panel below it), so the panel takes its decided placement - anchored under the top bar,
    // extending down over the chip - instead of a negative max-height collapsing to `none` while
    // a height floor pushed its top off-screen (the attempt-1 bug). Above that threshold the
    // panel simply opens short above the chip and never covers it.
    const panel = rule(read("./FloatingMapToolbar.module.css"), ".handPanel");
    expect(panel).toMatch(
      /--hand-panel-bottom:\s*max\(\s*8px,\s*min\(\s*calc\(var\(--hand-chip-bottom\) \+ 54px\),\s*calc\(calc\(100vh \/ var\(--ui-scale\)\) - var\(--map-viewport-top\) - 128px\)\s*\)\s*\)/,
    );
    // Every edge calc is clamped: bottom >= 8px (never below the viewport), top >= top bar + 8px.
    expect(panel).toMatch(/max\(\s*8px,/);
    expect(panel).not.toMatch(/calc\(calc\(100vh \/ var\(--ui-scale\)\) - var\(--map-viewport-top\) - var\(--hand-chip-bottom\) - 62px\)/);
    expect(panel).not.toMatch(/max\(140px,/);
  });
});
