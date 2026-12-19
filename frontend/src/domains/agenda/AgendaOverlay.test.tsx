/*
 * The Galactic Council window (RULES.md 51): every step of the agenda phase is rendered through
 * the public export, queried by role and driven by its control - as the acting player and as a
 * waiting one. The client computes no result, it shows what the backend sends.
 */
import { fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { AgendaOverlay } from "./AgendaOverlay";
import styles from "./AgendaOverlay.module.css";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import {
  actAs,
  mocks,
  renderWindow,
  resetAgendaWindow,
  settle,
  show,
  voter,
} from "./agendaOverlayHarness";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));
vi.mock("@/api/usePlayerData", () => ({
  usePlayerData: () => ({ data: mocks.webData }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => mocks.api,
  useActivityFeed: () => ({ data: mocks.feed }),
}));
vi.mock("@/api/useActionCard", () => ({
  postReactionPrefs: (actor: string, change: unknown) =>
    mocks.postReactionPrefs(actor, change),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useCanActAs: () => (id: string | null | undefined) =>
    id != null && mocks.actingAs.has(id),
  useNetworkMe: () => ({ data: { network: false, host: true, player_id: null } }),
  useIsHost: () => true,
}));
vi.mock("@/domains/game-shell/components/TurnControls/TransactionModal", () => ({
  TransactionModal: () => <div role="dialog" aria-label="Transaction" />,
}));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({
  CircularFactionIcon: () => null,
}));

const window = () => renderWindow(<AgendaOverlay />);
const css = readFileSync(resolve(__dirname, "AgendaOverlay.module.css"), "utf8");

beforeEach(resetAgendaWindow);

describe("AgendaOverlay - the six steps, as the acting player and as a waiting one", () => {
  it("REVEAL: the speaker draws, the table waits", async () => {
    show({ step: "REVEAL", card: null, outcomes: [], currentVoter: null });
    actAs("p1");
    window();
    expect(screen.getByRole("dialog", { name: "Galactic Council - agenda phase" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Reveal agenda 1" }));
    await settle();
    expect(mocks.api.agendaReveal).toHaveBeenCalledWith("p1");

    actAs();
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent("Waiting for Sol to reveal agenda 1.");
    expect(screen.queryByRole("button", { name: "Reveal agenda 1" })).toBeNull();
  });

  it("wraps readable planet faces and toggles only the chosen ready planet", () => {
    show({ voters: { p2: voter() } });
    actAs("p2");
    window();
    const tray = screen.getByRole("group", { name: "Planets to exhaust for votes" });
    const ready = within(tray).getByRole("button", { name: /Mecatol/i });
    expect(ready).toHaveClass(styles.votePlanet);
    expect(css).toMatch(/\.votePlanet\s*\{[^}]*min-width:\s*148px/);
    expect(css).toMatch(/\.planets\s*\{[^}]*flex-wrap:\s*wrap/);
    const spent = within(tray).getByRole("button", { name: /Jord/i });
    expect(spent).toHaveAttribute("aria-disabled", "true");
    expect(spent.tabIndex).toBe(0);
    fireEvent.click(spent);
    expect(spent).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(ready);
    expect(ready).toHaveAttribute("aria-pressed", "true");
    expect(mocks.api.agendaVote).not.toHaveBeenCalled();
  });

  it("VOTE: the voter casts planets as votes, then may abstain", async () => {
    show({ voters: { p2: voter() } });
    actAs("p2");
    window();
    const idle = screen.getByRole("button", { name: "Cast 0 votes" });
    expect(idle).toBeDisabled();
    expect(idle).toHaveAccessibleDescription("Choose an outcome first.");
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    expect(screen.getByRole("button", { name: "Cast 0 votes: For" })).toHaveAccessibleDescription(
      "Exhaust at least one planet to vote.",
    );
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    const cast = screen.getByRole("button", { name: "Cast 6 votes: For" });
    expect(cast).toBeEnabled();
    fireEvent.click(cast);
    await settle();
    expect(mocks.api.agendaVote).toHaveBeenCalledWith("p2", "for", ["mr"], false, 0, false);
    fireEvent.click(screen.getByRole("button", { name: "Abstain" }));
    await settle();
    expect(mocks.api.agendaAbstain).toHaveBeenCalledWith("p2");

    actAs("p1");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent("Waiting for Hacan to vote.");
    expect(screen.queryByRole("button", { name: /^Cast/ })).toBeNull();
  });

  it("VOTE: a relic pseudo-planet (The Triad) votes with its live value", () => {
    show({
      voters: {
        p2: voter({
          planets: [{ planet: "relic:thetriad", influence: 5, exhausted: false }],
          available: 5,
        }),
      },
    });
    actAs("p2");
    window();
    // The card is drawn from the relic data, not a raw id.
    expect(screen.getByText("The Triad")).toBeTruthy();
    expect(screen.queryByText("relic:thetriad")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    expect(screen.getByRole("button", { name: "Cast 5 votes: For" })).toBeEnabled();
  });

  it("VOTE: a vote-only relic (the Syncretone) shows only its influence figure", () => {
    // The Absol Syncretone is not in the (official-only) frontend mirrors; in a PAX
    // game its entry arrives with `/variant-data`, as here (T-0405).
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        relics: {
          absol_syncretone: {
            alias: "absol_syncretone",
            name: "The Syncretone",
            text: "x",
            source: "absol",
          },
        },
      },
      decks: {},
    });
    show({
      voters: {
        p2: voter({
          planets: [
            {
              planet: "relic:absol_syncretone",
              influence: 4,
              exhausted: false,
              spendable: false,
            },
          ],
          available: 4,
        }),
      },
    });
    actAs("p2");
    window();
    const card = screen.getByRole("button", { name: /The Syncretone/ });
    // One figure (influence), not the resources + influence pair of a spendable card.
    expect(within(card).getByText("4")).toBeTruthy();
    expect(within(card).queryByText("0")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    expect(screen.getByRole("button", { name: "Cast 4 votes: For" })).toBeEnabled();
  });

  it("VOTE: a vote waits for the open reaction window instead of failing silently", () => {
    // RULES.md 54.10: the engine refuses votes (HTTP 422) while players may react, so the window
    // must not offer a Cast that cannot land.
    show(
      { voters: { p2: voter() } },
      {
        reactionPause: {
          key: "agenda:1",
          label: "After an agenda is revealed",
          event: "agenda_revealed",
          subject: null,
          subjectColor: null,
          openedAt: 1_000,
          pauseSeconds: 20,
          eligible: ["p2"],
          passed: [],
        },
      },
    );
    actAs("p2");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent(
      "Reaction window: After an agenda is revealed - the vote starts when it closes.",
    );
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    const cast = screen.getByRole("button", { name: "Cast 6 votes: For" });
    expect(cast).toBeDisabled();
    expect(cast).toHaveAccessibleDescription("The vote opens after the reactions.");
    expect(screen.getByRole("button", { name: "Abstain" })).toBeDisabled();

    show({ voters: { p2: voter() } });
    actAs("p2");
    window();
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    expect(screen.getByRole("button", { name: "Cast 6 votes: For" })).toBeEnabled();
  });

  it("names the window with a heading", () => {
    show();
    window();
    expect(screen.getByRole("heading", { level: 2, name: /Galactic Council/ })).toBeTruthy();
  });

  it("shows the engine's refusal and clears it after the next successful vote", async () => {
    show({ voters: { p2: voter() } });
    actAs("p2");
    window();
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    mocks.api.agendaVote.mockRejectedValueOnce(new Error("It is not p2's turn to vote (now: p1)."));
    fireEvent.click(screen.getByRole("button", { name: "Cast 6 votes: For" }));
    await settle();
    expect(screen.getByRole("alert")).toHaveTextContent("It is not p2's turn to vote");
    fireEvent.click(screen.getByRole("button", { name: "Cast 6 votes: For" }));
    await settle();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("COMPLETE: a table with open decisions waits instead of ending", () => {
    show({ step: "COMPLETE", card: null, outcomes: [] }, { canAdvancePhase: false });
    actAs("p1");
    window();
    expect(screen.queryByRole("button", { name: /End agenda phase/ })).toBeNull();
    expect(screen.getByText(/still has open decisions/i)).toBeTruthy();
  });

  it("gives the vote bar the same breakdown as text", () => {
    show({
      votes: {
        p1: { outcome: "for", votes: 6, planets: [] },
        p2: { outcome: "for", votes: 3, planets: [] },
      },
      totals: { for: 9, against: 0 },
    });
    window();
    expect(screen.getByRole("img", { name: "Sol 6, Hacan 3" })).toBeTruthy();
  });

  it("TIEBREAK: the speaker clicks the outcome on the podium", async () => {
    show({ step: "TIEBREAK", tied: ["for", "against"], totals: { for: 3, against: 3 } });
    actAs("p1");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent(
      "Tie for the most votes. You decide which outcome resolves.",
    );
    expect(screen.getByText(/Click the winning outcome/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    await settle();
    expect(mocks.api.agendaDecide).toHaveBeenCalledWith("p1", "for");

    actAs("p2");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent("Waiting for Sol to decide the outcome.");
    expect(screen.getByRole("button", { name: /^For\b/ })).toBeDisabled();
  });

  it("COUNTED: the speaker confirms, the table waits", async () => {
    show({ step: "COUNTED", pendingOutcome: "for" });
    actAs("p1");
    window();
    fireEvent.click(screen.getByRole("button", { name: /Resolve the outcome/ }));
    await settle();
    expect(mocks.api.agendaConfirm).toHaveBeenCalledWith("p1");

    actAs("p2");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent(
      "Waiting for Sol to resolve the outcome.",
    );
  });

  it("RESOLVED: the speaker continues, the table waits", async () => {
    show({ step: "RESOLVED", resolvedOutcome: "for" });
    actAs("p1");
    window();
    fireEvent.click(screen.getByRole("button", { name: /Next agenda/ }));
    await settle();
    expect(mocks.api.agendaContinue).toHaveBeenCalledWith("p1");

    show({ step: "RESOLVED", resolvedOutcome: "for", agendaNumber: 2 });
    actAs("p1");
    window();
    expect(screen.getByRole("button", { name: /Ready planets and finish/ })).toBeTruthy();

    actAs("p2");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent("Waiting for Sol to continue.");
  });

  it("COMPLETE: the phase ends by itself - no button, the table sees the notice", () => {
    show({ step: "COMPLETE", card: null, outcomes: [] });
    actAs("p1");
    window();
    expect(screen.queryByRole("button", { name: /End agenda phase/ })).toBeNull();
    expect(screen.getByText(/Both agendas are resolved and every planet is readied/i)).toBeTruthy();

    actAs("p2");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent(
      "The agenda phase ends by itself — a new round begins.",
    );
  });
});

describe("AgendaOverlay - the chamber shows who votes when and how", () => {
  it("seats the table in voting order, each seat with its vote", () => {
    show({
      votes: { p2: { outcome: "for", votes: 6, planets: ["mr"] } },
      totals: { for: 6, against: 0 },
    });
    actAs("p2");
    window();
    const seats = within(screen.getByRole("list", { name: "Voting order" })).getAllByRole("listitem");
    expect(seats).toHaveLength(2);
    expect(seats[0]).toHaveTextContent("Hacan");
    expect(seats[0]).toHaveTextContent("6 For");
    expect(seats[1]).toHaveTextContent("Speaker · votes last");
  });

  it("marks the seat that votes now", () => {
    show({ voters: { p2: voter() } });
    window();
    const seats = within(screen.getByRole("list", { name: "Voting order" })).getAllByRole("listitem");
    expect(seats[0]).toHaveAttribute("aria-current", "step");
    expect(seats[0]).toHaveTextContent("voting · 6 to spend");
    expect(seats[1]).not.toHaveAttribute("aria-current");
  });

  it("counts, then stamps the result outside the card so the rules keep their space", () => {
    show({ step: "COUNTED", pendingOutcome: "for" });
    window();
    expect(screen.getByRole("img", { name: "Winning outcome" })).toBeTruthy();
    expect(screen.queryByText("Passed")).toBeNull();
    show({ step: "RESOLVED", resolvedOutcome: "for" });
    window();
    const result = screen.getByRole("status", { name: "Agenda result" });
    expect(result).toHaveTextContent("Passed");
    expect(screen.getByRole("article")).not.toContainElement(result);
    expect(result.parentElement).toContainElement(screen.getByRole("region", { name: "Ballot" }));
  });

  it("keeps the whole Council record reachable by keyboard", () => {
    show({
      history: [{ number: 1, agenda: "absol_abolishment", kind: "for_against", outcome: "for" }],
    });
    window();
    const record = screen.getByRole("complementary", { name: "Council record" });
    expect(record).toHaveAttribute("tabindex", "0");
    expect(record).toHaveTextContent("Resolved this phase");
  });

  it("explains the rules behind the help button", () => {
    show();
    window();
    fireEvent.click(screen.getByRole("button", { name: "Help: Voting in the Galactic Council" }));
    expect(screen.getByText(/Trade goods cannot buy votes/)).toBeTruthy();
  });
});

describe("AgendaOverlay - For / Against tallies share one baseline (T-0713, O12)", () => {
  const rule = (selector: string) => {
    const start = css.indexOf(`\n${selector} {`);
    expect(start).toBeGreaterThanOrEqual(0);
    return css.slice(start, css.indexOf("}", start));
  };

  it("a rider tag under one side does not lift that side's label and count", () => {
    // The tags sit in a strip at the bottom, out of the centred flow...
    const tags = rule(".outcomes[data-sides] .outcome > .chips");
    expect(tags).toMatch(/position:\s*absolute/);
    expect(tags).toMatch(/bottom:/);
    // ...and both sides reserve that strip while any side carries a rider, so both centre alike.
    expect(rule(".outcomes[data-sides]:has(> .outcome > .chips) .outcome")).toMatch(
      /padding-bottom:\s*calc\([^;]*var\(--rider-strip\)/,
    );
  });

  it("two riders on one side stay on the one reserved line instead of growing over the count", () => {
    show({
      predictions: [
        { playerId: "p2", card: "abs", cardName: "Ancient Burial Sites", outcome: "for", outcomeLabel: "For" },
        { playerId: "p2", card: "dpr", cardName: "Diplomacy Rider", outcome: "for", outcomeLabel: "For" },
      ],
    });
    window();
    const forSide = within(screen.getByRole("list", { name: "Outcomes" }))
      .getAllByRole("listitem")
      .find((li) => li.getAttribute("data-outcome") === "for");
    expect(forSide).toBeTruthy();
    const tags = within(forSide as HTMLElement).getByLabelText("Riders on this outcome");
    expect(tags.children).toHaveLength(2);
    expect(tags.className).toBe(styles.chips);
    // The strip is one tag line tall and never wraps; long names ellipsize inside the tag.
    const strip = rule(".outcomes[data-sides] .outcome > .chips");
    expect(strip).toMatch(/height:\s*var\(--rider-strip\)/);
    expect(strip).toMatch(/flex-wrap:\s*nowrap/);
    expect(strip).toMatch(/overflow:\s*hidden/);
    expect(rule(".outcomes[data-sides] .outcome > .chips > .chip > :last-child")).toMatch(
      /text-overflow:\s*ellipsis/,
    );
  });
});
