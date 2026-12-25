/* T-0479: the saga cover — ready state (chapter, standings, moments, Continue → load),
 * loading placeholder (no invitation flash), load-in-flight + loadError, and the
 * empty invitation (Play / Training). Queried by ARIA role throughout. */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { getLeaderById } from "@/entities/lookup/leaders";
import SagaCard from "./SagaCard";
import type { LastSaga, SagaPlayer, UseLastSagaResult } from "./useLastSaga";

const player = (p: SagaPlayer): SagaPlayer => p;

const ANN = player({ id: "p1", name: "Ann", factionId: "sol", color: "blue", victoryPoints: 4, isBot: false });
const BOB = player({ id: "p2", name: "Bob", factionId: "hacan", color: "red", victoryPoints: 7, isBot: false });
const BOTTY = player({ id: "p3", name: "Botty", factionId: "letnev", color: "green", victoryPoints: 7, isBot: true });

const SAGA: LastSaga = {
  saveName: "game-new.db",
  round: 4,
  phase: "action",
  vpsToWin: 10,
  you: ANN,
  standings: [BOB, BOTTY, ANN],
  chapterTitle: "Round 4",
  opener: { text: "The Rim holds its breath.", author: "An old Spacer, retired" },
  moments: [
    { kind: "hero", seq: 3, player: "p1", leaderId: "solhero" },
    { kind: "custodians", seq: 2, player: "p2" },
    { kind: "breakthrough", seq: 1, player: "p2", breakthroughId: "hacanbt" },
  ],
  load: () => {},
};

const FACTION = (id: string, name: string, leaders: string[]): FactionInfo => ({
  id,
  name,
  source: "base",
  home_system: null,
  home_planets: [],
  starting_fleet: null,
  preferred_colours: [],
  starting_tech_options: [],
  starting_tech_amount: 0,
  starting_tech: [],
  abilities: [],
  faction_tech: [],
  leaders,
  units: [],
  promissory_notes: [],
  commodities: 0,
  complexity: null,
  breakthrough: null,
  starting_units: [],
});

const FACTIONS: FactionInfo[] = [
  FACTION("sol", "The Federation of Sol", ["solhero"]),
  FACTION("hacan", "The Emirates of Hacan", []),
  FACTION("letnev", "The Barony of Letnev", []),
];

function readyResult(overrides: Partial<UseLastSagaResult> = {}, saga: LastSaga = SAGA): UseLastSagaResult {
  return {
    status: "ready",
    saga,
    loading: null,
    loadError: null,
    load: saga.load,
    ...overrides,
  };
}

function renderCard(result: UseLastSagaResult) {
  const handlers = { onPlay: vi.fn(), onTraining: vi.fn(), onAllSaves: vi.fn() };
  render(<SagaCard result={result} factions={FACTIONS} {...handlers} />);
  return handlers;
}

describe("SagaCard", () => {
  it("shows the saga cover: chapter heading, opener, standings, moments and Continue", () => {
    const load = vi.fn();
    const handlers = renderCard(readyResult({ load }));

    const card = screen.getByRole("region", { name: "Your saga" });
    expect(within(card).getByRole("heading", { name: "Round 4" })).toBeInTheDocument();
    // The round is shown once (the heading) — the eyebrow carries label + phase only.
    expect(within(card).getByText("Your saga · Action Phase")).toBeInTheDocument();
    expect(within(card).getAllByText(/Round 4/)).toHaveLength(1);
    expect(within(card).getByText(/The Rim holds its breath\./)).toBeInTheDocument();
    expect(within(card).getByText(/An old Spacer, retired/)).toBeInTheDocument();

    const standings = within(card).getByRole("list", { name: "Standings" });
    expect(within(standings).getAllByRole("listitem")).toHaveLength(3);
    expect(within(standings).getByText("Bob")).toBeInTheDocument();
    expect(within(standings).getAllByText("7 / 10 VP")).toHaveLength(2);
    expect(within(standings).getByText(/Ann/)).toBeInTheDocument();
    expect(within(standings).getByText(/· You/)).toBeInTheDocument();
    expect(within(standings).getByText("4 / 10 VP")).toBeInTheDocument();

    const moments = within(card).getByRole("list", { name: "Key moments" });
    expect(within(moments).getAllByRole("listitem")).toHaveLength(3);
    expect(within(moments).getByText(getLeaderById("solhero")!.name)).toBeInTheDocument();
    expect(within(moments).getByText("The Custodians stand down")).toBeInTheDocument();
    expect(within(moments).getByText(/Hero unleashed/i)).toBeInTheDocument();

    fireEvent.click(within(card).getByRole("button", { name: "Continue the saga" }));
    expect(load).toHaveBeenCalledTimes(1);
    expect(handlers.onAllSaves).not.toHaveBeenCalled();
  });

  it("marks the target's ships with Crimson icons on the saga timeline", () => {
    renderCard(readyResult({}, {
      ...SAGA,
      moments: (["sundered", "mirrorswap"] as const).map((boardMark, seq) => ({
        kind: "signature", seq, player: ANN.id, boardMark, ability: `moment:${boardMark}`,
        positions: [], planets: [], units: [], victim: null, lost: null,
      })),
    }));
    const moments = screen.getByRole("list", { name: "Key moments" });
    const icons = within(moments).getAllByRole("img", { hidden: true });
    expect(icons.map(icon => icon.getAttribute("alt"))).toEqual(["crimson", "crimson"]);
  });

  it("keeps the All saves entry point to the load window", () => {
    const handlers = renderCard(readyResult());
    fireEvent.click(screen.getByRole("button", { name: /All saves/ }));
    expect(handlers.onAllSaves).toHaveBeenCalledTimes(1);
  });

  it("disables Continue with a Loading label while the save loads", () => {
    renderCard(readyResult({ loading: "game-new.db" }));
    const button = screen.getByRole("button", { name: "Loading…" });
    expect(button).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Continue the saga" })).toBeNull();
  });

  it("shows the load failure as an alert", () => {
    renderCard(readyResult({ loadError: "The save file is unreadable." }));
    expect(screen.getByRole("alert")).toHaveTextContent("The save file is unreadable.");
  });

  it("renders a quiet placeholder while loading — never the invitation", () => {
    renderCard({ status: "loading", saga: null, loading: null, loadError: null, load: vi.fn() });
    const card = screen.getByRole("region", { name: "Your saga" });
    expect(card).toHaveAttribute("aria-busy", "true");
    expect(within(card).getByText(/Unrolling the scrolls/)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /Your saga has not begun/ })).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("invites a first game when there are no saves: Play and Training buttons", () => {
    const handlers = renderCard({
      status: "empty",
      saga: null,
      loading: null,
      loadError: null,
      load: vi.fn(),
    });
    expect(screen.getByRole("heading", { name: "Your saga has not begun" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Play a new game" }));
    expect(handlers.onPlay).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Start a training game" }));
    expect(handlers.onTraining).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("button", { name: "Continue the saga" })).toBeNull();

    // `empty` also covers "saves exist but none readable" — All saves stays available.
    fireEvent.click(screen.getByRole("button", { name: /All saves/ }));
    expect(handlers.onAllSaves).toHaveBeenCalledTimes(1);
  });

  it("fills the timeline with a single key moment", () => {
    renderCard(
      readyResult({}, { ...SAGA, moments: [{ kind: "custodians", seq: 2, player: "p2" }] }),
    );
    const moments = screen.getByRole("list", { name: "Key moments" });
    expect(within(moments).getAllByRole("listitem")).toHaveLength(1);
    expect(within(moments).getByText("The Custodians stand down")).toBeInTheDocument();
    expect(within(moments).getByText(/Custodians token removed/)).toBeInTheDocument();
  });

  it("falls back to the round heading when the Chronicle tells no chapter title", () => {
    renderCard(readyResult({}, { ...SAGA, chapterTitle: null, opener: null, moments: [] }));
    expect(screen.getByRole("heading", { name: "Round 4" })).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Key moments" })).toBeNull();
  });
});
