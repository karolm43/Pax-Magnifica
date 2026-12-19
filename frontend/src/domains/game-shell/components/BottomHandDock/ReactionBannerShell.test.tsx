/*
 * One top slot for the reaction banners (T-0434, WINDOWS_REVIEW N8/N10): while a held play and a
 * reaction pause are both live, ONE frame holds both rows (held play first) - never two banners
 * painted over each other - and the frame tells decision windows how much of the top it takes.
 */
import { act, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { StrictMode } from "react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { HeldPlayData, ReactionPauseData } from "@/entities/data/types";
import { AppModal } from "@/shared/ui/AppModal";
import { HeldPlayBanner } from "./HeldPlayBanner";
import { ReactionPauseBanner } from "./ReactionPauseBanner";
import { BANNER_SLOT_VAR, ReactionBannerStack, clockOwner } from "./ReactionBannerShell";

const stateRef: {
  current: { heldPlay: HeldPlayData | null; reactionPause: ReactionPauseData | null; queuedPlays: [] };
} = { current: { heldPlay: null, reactionPause: null, queuedPlays: [] } };

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: stateRef.current }),
}));
vi.mock("@/api/useActionCard", () => ({
  postReactionPause: vi.fn(),
  postHeld: vi.fn(),
  postReactionPrefs: () => Promise.resolve(),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [] }),
}));
vi.mock("@/shared/ui/PlayerTag", () => ({
  PlayerTag: ({ playerId }: { playerId: string }) => <span>{playerId}</span>,
}));

const pause: ReactionPauseData = {
  key: "3|economy.commodities_replenished|when|{}",
  label: "When commodities are replenished",
  event: "economy.commodities_replenished",
  subject: null,
  subjectColor: null,
  openedAt: 100,
  pauseSeconds: 10,
  eligible: ["p2"],
  passed: [],
};

const held: HeldPlayData = {
  playerId: "p1",
  cardId: "maneuvering_jets",
  cardName: "Maneuvering Jets",
  text: "Cancel 1 hit produced by Space Cannon.",
  openedAt: 100,
  holdSeconds: 15,
  eligible: ["p2"],
  passed: [],
};

/** The dock's wiring (BottomHandDock): the same label rule and both banners inside the stack. */
function Dock() {
  const { heldPlay, reactionPause } = stateRef.current;
  const label =
    heldPlay && reactionPause
      ? "Sabotage and reaction windows"
      : heldPlay
        ? "Sabotage window"
        : "Reaction window";
  return (
    <MemoryRouter>
      <ReactionBannerStack live={Boolean(heldPlay || reactionPause)} label={label}>
        <HeldPlayBanner viewerId="p2" onNeedHand={() => undefined} />
        <ReactionPauseBanner viewerId="p2" onNeedHand={() => undefined} />
      </ReactionBannerStack>
    </MemoryRouter>
  );
}

const frames = () => document.querySelectorAll("[data-reaction-banner]");

beforeEach(() => {
  stateRef.current = { heldPlay: null, reactionPause: null, queuedPlays: [] };
  document.documentElement.style.removeProperty(BANNER_SLOT_VAR);
});

describe("ReactionBannerStack (T-0434)", () => {
  it("both windows live: one region with two status rows, the held play first", () => {
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    render(<Dock />);
    const regions = screen.getAllByRole("region", { name: "Sabotage and reaction windows" });
    expect(regions).toHaveLength(1);
    expect(frames()).toHaveLength(1);
    const rows = within(regions[0]).getAllByRole("status");
    expect(rows).toHaveLength(2);
    const sabotage = screen.getByRole("status", { name: "Sabotage window" });
    const reaction = screen.getByRole("status", { name: "Reaction window" });
    expect(sabotage).toHaveTextContent("Maneuvering Jets");
    expect(reaction).toHaveTextContent("When commodities are replenished");
    // Rows portal in mount order; `order` puts the held play above the pause.
    expect(sabotage.style.order).toBe("0");
    expect(reaction.style.order).toBe("1");
    // Each row keeps its own Pass (two windows, two answers).
    expect(within(sabotage).getByRole("button", { name: "Pass" })).toBeTruthy();
    expect(within(reaction).getByRole("button", { name: "Pass" })).toBeTruthy();
  });

  it("one window live: the frame carries that window's name (sweep marker selector)", () => {
    stateRef.current = { heldPlay: null, reactionPause: pause, queuedPlays: [] };
    render(<Dock />);
    expect(frames()).toHaveLength(1);
    expect(frames()[0]).toHaveAttribute("aria-label", "Reaction window");
    expect(screen.getAllByRole("status", { name: "Reaction window" })).toHaveLength(1);
    expect(screen.queryByRole("status", { name: "Sabotage window" })).toBeNull();
  });

  it("nothing live: no frame at all (no empty box, no [data-reaction-banner] for body:has rules)", () => {
    render(<Dock />);
    expect(frames()).toHaveLength(0);
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("a second window joining keeps the first row mounted (no timer reset)", () => {
    stateRef.current = { heldPlay: null, reactionPause: pause, queuedPlays: [] };
    const view = render(<Dock />);
    const before = screen.getByRole("status", { name: "Reaction window" });
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    view.rerender(<Dock />);
    expect(frames()).toHaveLength(1);
    expect(screen.getByRole("status", { name: "Reaction window" })).toBe(before);
  });

  // T-0703 attempt 3: at --ui-scale 1.5 the published slot is layout px
  // (client bottom 180 -> 120px; the unconverted client value would be 180px).
  it("publishes --banner-slot-h in layout px under a UI scale", () => {
    document.documentElement.style.setProperty("--ui-scale", "1.5");
    try {
      stateRef.current = { heldPlay: null, reactionPause: pause, queuedPlays: [] };
      render(<Dock />);
      const frame = frames()[0];
      Object.defineProperty(frame, "getBoundingClientRect", {
        value: () => ({ bottom: 180 }),
        configurable: true,
      });
      void act(() => window.dispatchEvent(new Event("resize")));
      expect(document.documentElement.style.getPropertyValue(BANNER_SLOT_VAR)).toBe("120px");
    } finally {
      document.documentElement.style.removeProperty("--ui-scale");
    }
  });

  it("a floating frame publishes --banner-slot-h and clears it when the window closes", () => {
    stateRef.current = { heldPlay: null, reactionPause: pause, queuedPlays: [] };
    const view = render(<Dock />);
    const root = document.documentElement.style;
    expect(root.getPropertyValue(BANNER_SLOT_VAR)).toMatch(/^\d+px$/);
    stateRef.current = { heldPlay: null, reactionPause: null, queuedPlays: [] };
    act(() => view.rerender(<Dock />));
    expect(root.getPropertyValue(BANNER_SLOT_VAR)).toBe("");
  });
});

describe("one block, one clock (T-0563, AG-16)", () => {
  it("both windows live: one timer, in the row of the window that ends first", () => {
    // The pause (10 s) ends before the held play (15 s).
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    render(<Dock />);
    const timers = screen.getAllByLabelText("Seconds left");
    expect(timers).toHaveLength(1);
    expect(timers[0]).toHaveTextContent("10s");
    const reaction = screen.getByRole("status", { name: "Reaction window" });
    expect(within(reaction).getByLabelText("Seconds left")).toBe(timers[0]);
    // One "What just happened" for the block, not one per row.
    expect(screen.getAllByRole("button", { name: "What just happened" })).toHaveLength(1);
  });

  it("the held play ending first carries the clock instead", () => {
    stateRef.current = {
      heldPlay: { ...held, holdSeconds: 5 },
      reactionPause: pause,
      queuedPlays: [],
    };
    render(<Dock />);
    const timers = screen.getAllByLabelText("Seconds left");
    expect(timers).toHaveLength(1);
    const sabotage = screen.getByRole("status", { name: "Sabotage window" });
    expect(within(sabotage).getByLabelText("Seconds left")).toHaveTextContent("5s");
  });

  it("StrictMode keeps one timer, and the remaining window gets it back when the other closes", () => {
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    const view = render(
      <StrictMode>
        <Dock />
      </StrictMode>,
    );
    expect(screen.getAllByLabelText("Seconds left")).toHaveLength(1);
    stateRef.current = { heldPlay: held, reactionPause: null, queuedPlays: [] };
    act(() =>
      view.rerender(
        <StrictMode>
          <Dock />
        </StrictMode>,
      ),
    );
    const sabotage = screen.getByRole("status", { name: "Sabotage window" });
    expect(within(sabotage).getByLabelText("Seconds left")).toHaveTextContent("15s");
    expect(screen.getAllByRole("button", { name: "What just happened" })).toHaveLength(1);
  });

  it("the tie rule is sticky: on equal values the clock stays in the row that has it", () => {
    // No previous owner: the held play (order 0) takes the tie.
    expect(clockOwner({ 0: 7, 1: 7 }, null)).toBe(0);
    // The pause row has the clock; the held play catches up to the same value - no hop.
    expect(clockOwner({ 0: 7, 1: 7 }, 1)).toBe(1);
    expect(clockOwner({ 1: 7, 0: 7 }, 1)).toBe(1);
    // A strictly earlier end still moves it.
    expect(clockOwner({ 0: 6, 1: 7 }, 1)).toBe(0);
    expect(clockOwner({}, 1)).toBeNull();
  });

  it("equal clocks in the DOM: the clock stays in its row when the other window catches up", () => {
    stateRef.current = { heldPlay: { ...held, holdSeconds: 12 }, reactionPause: pause, queuedPlays: [] };
    const view = render(<Dock />);
    const reaction = screen.getByRole("status", { name: "Reaction window" });
    expect(within(reaction).getByLabelText("Seconds left")).toHaveTextContent("10s");
    // A new held window (new key) opening at the same 10 s as the pause.
    stateRef.current = {
      heldPlay: { ...held, holdSeconds: 10, openedAt: 101 },
      reactionPause: pause,
      queuedPlays: [],
    };
    act(() => view.rerender(<Dock />));
    const sabotage = screen.getByRole("status", { name: "Sabotage window" });
    expect(sabotage).toBeTruthy();
    expect(screen.getAllByLabelText("Seconds left")).toHaveLength(1);
    expect(within(reaction).getByLabelText("Seconds left")).toHaveTextContent("10s");
  });

  it("both live: the held card keeps its name but its rules text gives way; alone it shows", () => {
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    const view = render(<Dock />);
    const sabotage = screen.getByRole("status", { name: "Sabotage window" });
    // Off screen but not out of the a11y tree: the rules text is the heading's description.
    const heading = within(sabotage).getByRole("heading", {
      name: /Maneuvering Jets/,
      description: "Cancel 1 hit produced by Space Cannon.",
    });
    expect(heading).toHaveAccessibleDescription("Cancel 1 hit produced by Space Cannon.");
    // Described by a real node (not only the mouse tooltip `title`), hidden from the layout.
    const rules = screen.getByText("Cancel 1 hit produced by Space Cannon.");
    expect(rules.id).not.toBe("");
    expect(heading).toHaveAttribute("aria-describedby", rules.id);
    expect(rules).not.toBeVisible();
    stateRef.current = { heldPlay: held, reactionPause: null, queuedPlays: [] };
    act(() => view.rerender(<Dock />));
    expect(screen.getByText("Cancel 1 hit produced by Space Cannon.")).toBeVisible();
    // Alone, the text is on screen, so the heading carries no duplicate description.
    expect(screen.getByRole("heading", { name: /Maneuvering Jets/ })).not.toHaveAccessibleDescription();
  });

  it("every row names its window with a heading", () => {
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    render(<Dock />);
    const sabotage = screen.getByRole("status", { name: "Sabotage window" });
    const reaction = screen.getByRole("status", { name: "Reaction window" });
    expect(within(sabotage).getByRole("heading", { name: /Sabotage window.*Maneuvering Jets/ })).toBeTruthy();
    expect(
      within(reaction).getByRole("heading", { name: /Reaction window: When commodities are replenished/ }),
    ).toBeTruthy();
  });
});

describe("readable text column (T-0563, SC-01)", () => {
  const css = readFileSync(resolve(__dirname, "HeldPlayBanner.module.css"), "utf-8");
  const rule = (selector: string) => {
    const start = css.indexOf(`\n${selector} {`);
    expect(start).toBeGreaterThanOrEqual(0);
    return css.slice(start, css.indexOf("}", start));
  };

  it("the text column asks for a readable basis and minimum, never a 0 basis", () => {
    const text = rule(".text");
    expect(text).toMatch(/flex:\s*1 1 240px/);
    expect(text).toMatch(/min-width:\s*min\(240px, 100%\)/);
  });

  it("the frame, the rows and the side wrap, so buttons go under the text instead of squeezing it", () => {
    expect(rule(".banner")).toMatch(/flex-wrap:\s*wrap/);
    expect(rule(".row")).toMatch(/flex-wrap:\s*wrap/);
    const side = rule(".side");
    expect(side).toMatch(/flex-wrap:\s*wrap/);
    expect(side).toMatch(/max-width:\s*100%/);
  });

  it("the floating surface is opaque and the two-row stack never wraps sideways", () => {
    expect(rule(".banner")).toMatch(/background:[^;]*var\(--ds-ground-2/);
    expect(rule(".banner")).not.toMatch(/background:\s*rgba?\([^)]*0\.\d+\)\s*;/);
    expect(rule(".banner[data-stack]")).toMatch(/flex-wrap:\s*nowrap/);
  });

  it("a long card title stays in the text column, the buttons in the side", () => {
    stateRef.current = {
      heldPlay: { ...held, cardName: "The University of Jol-Nar Archive Requisition Protocol" },
      reactionPause: null,
      queuedPlays: [],
    };
    render(<Dock />);
    const heading = screen.getByRole("heading", { name: /University of Jol-Nar/ });
    const pass = screen.getByRole("button", { name: "Pass" });
    expect(heading.parentElement?.className).toMatch(/text/);
    expect(pass.parentElement?.className).toMatch(/side/);
    expect(heading.parentElement?.contains(pass)).toBe(false);
  });
});

describe("AppModal under the top slot (T-0434 step 4)", () => {
  it("a centred window's frame starts below --banner-slot-h", () => {
    render(
      <AppModal opened onClose={() => undefined} title="Secondary">
        body
      </AppModal>,
    );
    const dialog = screen.getByRole("dialog", { name: "Secondary" });
    const inner = dialog.parentElement as HTMLElement;
    expect(inner.style.paddingTop).toContain("--banner-slot-h");
  });

  it("a full-screen window keeps its own frame", () => {
    render(
      <AppModal opened fullScreen onClose={() => undefined} title="Battle">
        body
      </AppModal>,
    );
    const dialog = screen.getByRole("dialog", { name: "Battle" });
    expect((dialog.parentElement as HTMLElement).style.paddingTop).not.toContain("--banner-slot-h");
  });
});

describe("Council strip keeps names and statuses apart (T-0713, N1)", () => {
  const css = readFileSync(resolve(__dirname, "HeldPlayBanner.module.css"), "utf-8");

  it("the two-row stack in the Council row keeps a column gap between heading and status", () => {
    // The stack's 1 px gap used to win over the in-row 16 px column gap:
    // "Imperial RiderWaiting for reactions...".
    // Scoped away from the Sabotage grid (a visible card text), which keeps its own gap.
    const selector =
      ".banner[data-in-row][data-stack]:has(> .row + .row) .text:not(:has(> span:not([hidden])))";
    const start = css.indexOf(`\n${selector} {`);
    expect(start).toBeGreaterThanOrEqual(0);
    const body = css.slice(start, css.indexOf("}", start));
    const gap = /gap:\s*(\d+)px\s+(\d+)px/.exec(body);
    expect(gap).not.toBeNull();
    expect(Number(gap?.[2])).toBeGreaterThanOrEqual(12);
  });

  it("the Sabotage grid in the Council row keeps its 20 px column gap", () => {
    const selector = ".banner[data-in-row] .text:has(> span:not([hidden]))";
    const start = css.indexOf(`\n${selector} {`);
    expect(start).toBeGreaterThanOrEqual(0);
    expect(css.slice(start, css.indexOf("}", start))).toMatch(/gap:\s*0 20px/);
    // No later rule for every stacked in-row .text may override it.
    expect(css).not.toMatch(/\n\.banner\[data-in-row\]\[data-stack\]:has\(> \.row \+ \.row\) \.text \{/);
  });
});
