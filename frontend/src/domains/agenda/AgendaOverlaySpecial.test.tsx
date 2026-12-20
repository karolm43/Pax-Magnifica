/*
 * Every special case of the agenda window: Covert Legislation, Executive Order, Representative
 * Government, Genetic Recombination, Predictive Intelligence, Xander, riders and their order,
 * Miscount Disclosed, an unresolvable agenda, a manual outcome, trade from the council, the
 * pass buttons and the hide / return pill. Each keeps its control and API call.
 */
import { StrictMode } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { pillStorageKey } from "@/shared/ui/PillTray";
import { useAgendaMapPick } from "./AgendaMapPick";
import { AgendaOverlay } from "./AgendaOverlay";
import {
  actAs,
  mocks,
  renderWindow,
  resetAgendaWindow,
  settle,
  show,
  voter,
} from "./agendaOverlayHarness";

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

beforeEach(resetAgendaWindow);

describe("AgendaOverlay - the special cases of the agenda phase", () => {
  it("Covert Legislation shows the hidden agenda to the voter", () => {
    show({ covert: true });
    mocks.gameState.agendaCovertCard = {
      id: "absol_abolishment",
      name: "Hidden Law",
      type: "Law",
      target: "For/Against",
      text1: "Secret text.",
      text2: null,
    };
    actAs("p2");
    window();
    expect(screen.getByText(/Covert Legislation: you vote on the outcomes/)).toBeTruthy();
    expect(screen.getByText("Hidden · only you see it")).toBeTruthy();
    expect(screen.getByText("Hidden Law")).toBeTruthy();
  });

  it("Miscount Disclosed votes again on the named law", async () => {
    show({ step: "RESOLVED", resolvedOutcome: "for", revoteLaw: "abolishment" });
    actAs("p1");
    window();
    expect(screen.getByText(/Miscount Disclosed/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Vote on Judicial Abolishment/ }));
    await settle();
    expect(mocks.api.agendaContinue).toHaveBeenCalledWith("p1");
  });

  it("an Elect Planet agenda is chosen on the map only", () => {
    show({
      kind: "planet",
      outcomes: ["mr", "jord"],
      voters: { p2: voter({ planets: [{ planet: "mr", influence: 6, exhausted: false }] }) },
    });
    actAs("p2");
    window();
    const outcomes = screen.getByRole("list", { name: "Outcomes" });
    expect(within(outcomes).getByRole("button", { name: "Mecatol Rex 0" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Choose a planet on the map" }));
    expect(useAgendaMapPick.getState().picking).toBe(true);
  });

  it("a manual agenda takes its outcome from the text field", async () => {
    show({ kind: "manual", outcomes: [], voters: { p2: voter() } });
    actAs("p2");
    window();
    fireEvent.change(screen.getByRole("textbox", { name: "Outcome in your own words" }), {
      target: { value: "Peace" },
    });
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    fireEvent.click(screen.getByRole("button", { name: "Cast 6 votes: Peace" }));
    await settle();
    expect(mocks.api.agendaVote).toHaveBeenCalledWith("p2", "Peace", ["mr"], false, 0, false);
  });

  it("a manual tiebreak confirms the described outcome", async () => {
    show({ step: "TIEBREAK", kind: "manual", outcomes: [] });
    actAs("p1");
    window();
    fireEvent.change(screen.getByRole("textbox", { name: "Outcome in your own words" }), {
      target: { value: "Peace" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Resolve as chosen" }));
    await settle();
    expect(mocks.api.agendaDecide).toHaveBeenCalledWith("p1", "Peace");
  });

  it("riders are public and the successful chooser orders them", async () => {
    show({
      predictions: [
        {
          playerId: "p2",
          card: "abs",
          cardName: "Ancient Burial Sites",
          outcome: "for",
          outcomeLabel: "For",
        },
      ],
    });
    actAs("p2");
    window();
    expect(screen.getByText("Riders")).toBeTruthy();
    expect(screen.getAllByText("Ancient Burial Sites").length).toBeGreaterThan(0);

    show({
      step: "RESOLVED",
      resolvedOutcome: "for",
      riderChoice: { player: "p1", cards: [{ card: "abs", cardName: "Ancient Burial Sites" }] },
    });
    actAs("p1");
    window();
    const group = screen.getByRole("group", { name: "Resolve riders in order" });
    fireEvent.click(within(group).getByRole("button", { name: "Ancient Burial Sites" }));
    await settle();
    expect(mocks.api.agendaRiderOrder).toHaveBeenCalledWith("p1", "abs");

    actAs("p3");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent(
      "Waiting for Sol to order their riders.",
    );
  });

  it("an unresolvable agenda is discarded by the speaker", async () => {
    show({ unresolvable: true });
    actAs("p1");
    window();
    fireEvent.click(screen.getByRole("button", { name: "Discard and reveal another" }));
    await settle();
    expect(mocks.api.agendaDiscard).toHaveBeenCalledWith("p1");

    actAs("p2");
    window();
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent(
      "Waiting for Sol to discard the unresolvable agenda.",
    );
  });

  it("Genetic Recombination binds the vote and forbids abstaining", () => {
    show({ voters: { p2: voter({ requiredOutcome: "for" }) } });
    actAs("p2");
    window();
    expect(screen.getByRole("note")).toHaveTextContent(
      "Genetic Recombination: cast at least 1 vote for For (no abstaining).",
    );
    expect(screen.getByRole("button", { name: "Abstain" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /^Against\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    const cast = screen.getByRole("button", { name: "Cast 6 votes: Against" });
    expect(cast).toBeDisabled();
    expect(cast).toHaveAccessibleDescription("You must vote for For.");
  });

  it("Representative Government casts exactly one vote without planets", () => {
    show({ voters: { p2: voter({ singleVote: true }) } });
    actAs("p2");
    window();
    expect(screen.getByText(/Representative Government: you cast exactly/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Cast 1 vote" })).toBeTruthy();
  });

  it("Executive Order spends trade goods as votes and returns to the action phase", async () => {
    show({ executive: "p1", voters: { p2: voter({ tradeGoodsVotes: 3 }) } });
    actAs("p2");
    window();
    expect(screen.getByText(/Executive Order: your planets give votes/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    fireEvent.click(
      screen.getByRole("button", { name: "More Trade goods spent as votes (Executive Order)" }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Cast 7 votes: For" }));
    await settle();
    expect(mocks.api.agendaVote).toHaveBeenCalledWith("p2", "for", ["mr"], false, 1, false);

    show({ step: "RESOLVED", resolvedOutcome: "for", executive: "p1" });
    actAs("p1");
    window();
    const seats = within(screen.getByRole("list", { name: "Voting order" })).getAllByRole("listitem");
    expect(seats.some((seat) => seat.textContent?.includes("Acting speaker"))).toBe(true);
    expect(screen.getByRole("button", { name: /Back to the action phase/ })).toBeTruthy();
  });

  it("Xander lends commodities as trade goods", async () => {
    show({ voters: { p2: voter({ commoditiesVotes: 2 }) } });
    actAs("p2");
    window();
    expect(
      screen.queryByRole("button", { name: "More Trade goods spent as votes (Executive Order)" }),
    ).toBeNull();
    fireEvent.click(
      screen.getByRole("button", {
        name: /Xander Alexin Victori III: spend up to 2 commodities/,
      }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "More Trade goods spent as votes (Executive Order)" }),
    );
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    fireEvent.click(screen.getByRole("button", { name: "Cast 7 votes: For" }));
    await settle();
    expect(mocks.api.agendaVote).toHaveBeenCalledWith("p2", "for", ["mr"], false, 1, true);
  });

  it("Predictive Intelligence needs an ordinary vote before it can be switched on", () => {
    show({ voters: { p2: voter({ predictive: { owned: true, ready: true, votes: 3 } }) } });
    actAs("p2");
    window();
    const pi = screen.getByRole("button", {
      name: /Predictive Intelligence: \+3 votes.*needs an ordinary vote/,
    });
    expect(pi).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    expect(pi).toBeEnabled();
    expect(screen.queryByRole("button", { name: /needs an ordinary vote/ })).toBeNull();
    fireEvent.click(pi);
    expect(pi).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Cast 9 votes" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(pi).toBeDisabled();
    expect(pi).toHaveAttribute("aria-pressed", "false");
    expect(
      screen.getByRole("button", {
        name: /Predictive Intelligence: \+3 votes.*needs an ordinary vote/,
      }),
    ).toBeDisabled();
  });

  it("Predictive Intelligence adds its votes once the player opts in", async () => {
    show({ voters: { p2: voter({ predictive: { owned: true, ready: true, votes: 3 } }) } });
    actAs("p2");
    window();
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    fireEvent.click(screen.getByRole("button", { name: /Predictive Intelligence: \+3 votes/ }));
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "Cast 9 votes: For" }));
    await settle();
    expect(mocks.api.agendaVote).toHaveBeenCalledWith("p2", "for", ["mr"], true, 0, false);
  });

  it("the PAX Predictive Intelligence says the card is exhausted now", () => {
    show({
      voters: {
        p2: voter({
          predictive: { owned: true, ready: true, votes: 2, exhaustUpFront: true },
        }),
      },
    });
    actAs("p2");
    window();
    expect(
      screen.getByRole("button", { name: /exhausted now; readies if the outcome wins/ }),
    ).toBeTruthy();
    expect(screen.getByRole("button", { name: /\+2 votes/ })).toBeTruthy();
  });

  it("trade from the council opens the transaction table", () => {
    show();
    actAs("p2");
    window();
    fireEvent.click(screen.getByRole("button", { name: "Transaction" }));
    expect(screen.getByRole("dialog", { name: "Transaction" })).toBeTruthy();
  });

  it("No whens / No afters pass on reactions to this agenda", async () => {
    show();
    actAs("p2");
    window();
    fireEvent.click(screen.getByRole("button", { name: "No whens" }));
    await settle();
    expect(mocks.postReactionPrefs).toHaveBeenCalledWith("p2", {
      declare: { agenda_when: "agenda" },
    });

    show({ step: "REVEAL", card: null, outcomes: [], currentVoter: null });
    window();
    expect(screen.queryByRole("button", { name: "No whens" })).toBeNull();
  });

  it("shows No whens / No afters to a waiting player too", () => {
    show();
    actAs("p1");
    window();
    expect(screen.getByRole("button", { name: "No whens" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "No afters" })).toBeEnabled();
  });

  it("takes the planet picked on the map back into the ballot", () => {
    show({ kind: "planet", outcomes: ["mr", "jord"], voters: { p2: voter() } });
    actAs("p2");
    useAgendaMapPick.setState({ picking: false, picked: "mr" });
    window();
    expect(screen.getByRole("button", { name: "Choose another planet on the map" })).toBeTruthy();
    expect(useAgendaMapPick.getState().picked).toBeNull();
  });

  it("disables the rider order while a reaction window is open", () => {
    show(
      {
        step: "RESOLVED",
        resolvedOutcome: "for",
        riderChoice: {
          player: "p1",
          cards: [{ card: "abs", cardName: "Ancient Burial Sites" }],
        },
      },
      {
        reactionPause: {
          key: "agenda:2",
          label: "After an agenda is revealed",
          event: "agenda_revealed",
          subject: null,
          subjectColor: null,
          openedAt: 1_000,
          pauseSeconds: 20,
          eligible: ["p1"],
          passed: [],
        },
      },
    );
    actAs("p1");
    window();
    const group = screen.getByRole("group", { name: "Resolve riders in order" });
    expect(within(group).getByRole("button", { name: "Ancient Burial Sites" })).toBeDisabled();
    expect(group).toHaveTextContent(/choose the rider order when the window closes/);
    expect(screen.getByRole("status", { name: "Council status" })).toHaveTextContent(
      "Reaction window: After an agenda is revealed - the rider order waits for it to close.",
    );
  });

  it("the help names the trade-good exception and the end of the phase", () => {
    show({ voters: { p2: voter({ tradeGoodsVotes: 3 }) } });
    actAs("p2");
    window();
    fireEvent.click(screen.getByRole("button", { name: "Help: Voting in the Galactic Council" }));
    expect(screen.getByText(/except Executive Order/)).toBeTruthy();

    show({ step: "COMPLETE", card: null, outcomes: [] });
    actAs("p1");
    window();
    fireEvent.click(screen.getByRole("button", { name: "Help: Voting in the Galactic Council" }));
    expect(screen.getByText(/a new round begins with the strategy phase/)).toBeTruthy();
  });

  it("Show board hides the window behind the return pill", () => {
    show();
    actAs("p2");
    window();
    fireEvent.click(screen.getByRole("button", { name: "Show board" }));
    expect(useAppStore.getState().agendaHidden).toBe(true);
    expect(
      screen.queryByRole("dialog", { name: "Galactic Council - agenda phase" }),
    ).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Open Galactic Council/ }));
    expect(useAppStore.getState().agendaHidden).toBe(false);
    expect(screen.getByRole("dialog", { name: "Galactic Council - agenda phase" })).toBeTruthy();
  });
});

describe("AgendaOverlay - the Council waiting pill under a production panel (T-0569)", () => {
  let marker: HTMLDivElement | null = null;

  beforeAll(() => {
    // jsdom has no PointerEvent - without it a drag loses the cursor coordinates. (The local
    // `window()` helper shadows the global in this file.)
    globalThis.window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
  });

  afterEach(() => {
    marker?.remove();
    marker = null;
    localStorage.clear();
    useAppStore.setState({ productionHidden: true, agendaHidden: false });
  });

  function coverWithProduction() {
    marker = document.createElement("div");
    marker.setAttribute("data-covering-window", "");
    document.body.append(marker);
  }

  it("shows 'Council waiting' only while covered; the click hides production and shows the Council", async () => {
    show();
    actAs("p2");
    useAppStore.setState({ productionHidden: false, agendaHidden: false });
    coverWithProduction();
    window();

    expect(
      screen.queryByRole("dialog", { name: "Galactic Council - agenda phase" }),
    ).toBeNull();
    const pill = await screen.findByRole("button", { name: "Council waiting" });

    fireEvent.click(pill);
    expect(useAppStore.getState().productionHidden).toBe(true);
    expect(useAppStore.getState().agendaHidden).toBe(false);

    // Hiding the production panel drops its marker: the Council returns, the waiting pill leaves.
    marker!.remove();
    marker = null;
    expect(
      await screen.findByRole("dialog", { name: "Galactic Council - agenda phase" }),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Council waiting" })).toBeNull();
  });

  it("shows no waiting pill when no production panel covers the Council", () => {
    show();
    actAs("p2");
    window();
    expect(screen.getByRole("dialog", { name: "Galactic Council - agenda phase" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Council waiting" })).toBeNull();
  });

  it("StrictMode double mount keeps one Council waiting pill and one pill key (no #2)", async () => {
    show();
    actAs("p2");
    useAppStore.setState({ productionHidden: false, agendaHidden: false });
    coverWithProduction();
    cleanup();
    render(
      <StrictMode>
        <MemoryRouter>
          <AgendaOverlay />
        </MemoryRouter>
      </StrictMode>,
    );

    const pills = await screen.findAllByRole("button", { name: "Council waiting" });
    expect(pills).toHaveLength(1);

    // Drag it out: the stored spot uses the base key, never a second "#2" claim.
    fireEvent.pointerDown(pills[0], { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(globalThis.window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(globalThis.window);
    await waitFor(() =>
      expect(localStorage.getItem(pillStorageKey("Galactic Council"))).not.toBeNull(),
    );
    expect(localStorage.getItem(`${pillStorageKey("Galactic Council")}#2`)).toBeNull();
    expect(screen.getAllByRole("button", { name: "Council waiting" })).toHaveLength(1);
  });
});
