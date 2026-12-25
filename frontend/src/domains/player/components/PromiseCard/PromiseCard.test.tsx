// T-0889 (R47 47.9): the promise card in the holder's and the giver's panel, and what a third player gets.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { PlayerData, PromiseData } from "@/entities/data/types";
import { PlayerDeckRow } from "../deck/PlayerDeckRow";
import { PaxHoldings } from "../PlayerCardShared/PaxHoldings";

const actions = vi.hoisted(() => ({
  closePromise: vi.fn(() => Promise.resolve()),
  revealPromise: vi.fn(() => Promise.resolve()),
}));
const table = vi.hoisted(() => ({ promises: [] as PromiseData[], me: "p2" as string | null }));
vi.mock("@/api/useDeals", () => ({
  useDealRecords: () => ({ promises: table.promises, proposals: [] }),
  useDealActions: () => actions,
}));
// A spectator (`me` null) still gets a seat from `useViewerSeat`: the one the board is turned to.
vi.mock("@/domains/network/useIsSpectator", () => ({ useIsSpectator: () => table.me === null }));
vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => ({ discordId: table.me ?? "p2" }) }));
const PLAYERS = [
  { discordId: "p1", color: "red", faction: "sol", displayName: "Ann" },
  { discordId: "p2", color: "blue", faction: "hacan", displayName: "Bob" },
  { discordId: "p3", color: "green", faction: "xxcha", displayName: "Cy" },
] as unknown as PlayerData[];
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ playerData: PLAYERS }), useGameContext: () => undefined }));

const promise = (patch: Partial<PromiseData> = {}): PromiseData => ({
  id: 1, giver: "p1", holder: "p2", private: false, state: "open", text: "No attack this round", tg: 2, commodities: 0,
  paid: {}, revealed: false, hidden: false, ...patch,
});
/** The panel of one player, as every player's panel draws it. */
const panel = (seat: number) => render(<PaxHoldings player={PLAYERS[seat]} players={PLAYERS} />);
const openCard = () => {
  fireEvent.click(screen.getByRole("button", { name: /^Promise from/ }));
  return within(screen.getByRole("dialog", { name: "Promise" }));
};

beforeEach(() => {
  vi.clearAllMocks();
  table.me = "p2";
  table.promises = [promise()];
});

describe("promise card", () => {
  it("also lies in the player areas under the board", () => {
    const seat = {
      ...PLAYERS[1], abilities: [], unitsOwned: [], unitCounts: {}, leaders: [], leaderIDs: [], techs: [], exhaustedTechs: [],
      notResearchedFactionTechs: [], planets: [], exhaustedPlanets: [], exhaustedPlanetAbilities: [], secretsScored: {},
      knownUnscoredSecrets: {}, relics: [], fragments: [], neighbors: [], unfollowedSCs: [], scs: [], exhaustedSCs: [], totalVps: 0,
    } as unknown as PlayerData;
    render(<PlayerDeckRow player={seat} objectiveColumns={1} techColumns={4} hasBreakthroughs={false} vpsToWin={10} />);
    expect(within(screen.getByRole("group", { name: "Promises" })).getByText("No attack this round")).toBeInTheDocument();
  });

  it("lies in the holder's panel, says Not binding, and the holder ends it", () => {
    panel(1);
    const card = screen.getByRole("group", { name: "Promises" });
    expect(within(card).getByText("Not binding")).toBeInTheDocument();
    const details = openCard();
    expect(details.getByText(/Owes 2 trade goods/)).toBeInTheDocument();
    fireEvent.click(details.getByRole("button", { name: "Kept" }));
    expect(actions.closePromise).toHaveBeenCalledWith("p2", 1, "kept");
    // The first request is still on its way: a second answer is not sent.
    fireEvent.click(details.getByRole("button", { name: "Broken" }));
    expect(actions.closePromise).toHaveBeenCalledTimes(1);
  });

  it("the giver sees in their own panel what they promised and to whom, and cannot end it", () => {
    table.me = "p1";
    panel(0);
    const given = within(screen.getByRole("group", { name: "Promises you gave" }));
    expect(given.getByText("Bob")).toBeInTheDocument();
    expect(given.getByText("No attack this round")).toBeInTheDocument();
    expect(openCard().queryByRole("button")).not.toBeInTheDocument();
  });

  it("only the giver's own screen lists what they gave", () => {
    panel(0);
    expect(screen.queryByRole("group", { name: /Promises/ })).not.toBeInTheDocument();
  });

  it("a public promise is read in full by a third player, without the buttons", () => {
    table.me = "p3";
    panel(1);
    const details = openCard();
    expect(details.getByText("No attack this round")).toBeInTheDocument();
    expect(details.queryByRole("button")).not.toBeInTheDocument();
  });

  it("a private promise of two others is only a private deal", () => {
    table.me = "p3";
    table.promises = [promise({ private: true, hidden: true, text: "", tg: 0 })];
    panel(1);
    expect(screen.getByText("Private deal")).toBeInTheDocument();
    const details = openCard();
    expect(details.getByText(/only the two of them know the terms/)).toBeInTheDocument();
    expect(details.queryByText(/Owes/)).not.toBeInTheDocument();
  });

  it("a revealed one shows a third player the text and does not call it unknown", () => {
    table.me = "p3";
    table.promises = [promise({ private: true, hidden: true, state: "broken", revealed: true, tg: 0 })];
    panel(1);
    const details = openCard();
    expect(details.getByText("No attack this round")).toBeInTheDocument();
    expect(details.getByText(/showed the text to everyone, not the amounts/)).toBeInTheDocument();
    expect(details.queryByText(/only the two of them know/)).not.toBeInTheDocument();
  });

  it("a spectator reads a public promise, not a private one, and can end neither", () => {
    table.me = null;
    table.promises = [promise(), promise({ id: 2, private: true, hidden: true, text: "", tg: 0 }), promise({ id: 3, giver: "p2", holder: "p1" })];
    panel(1);
    // Not taken for the holder: nothing "you gave" either.
    expect(screen.getAllByRole("group", { name: /^Promises/ })).toHaveLength(1);
    expect(screen.getByRole("button", { name: /Private deal/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /No attack this round/ }));
    expect(within(screen.getByRole("dialog", { name: "Promise" })).queryByRole("button")).not.toBeInTheDocument();
  });

  it("the holder of a broken private promise can show its text, once", () => {
    table.promises = [promise({ private: true, state: "broken" })];
    const { unmount } = panel(1);
    fireEvent.click(openCard().getByRole("button", { name: "Show the text to everyone" }));
    expect(actions.revealPromise).toHaveBeenCalledWith("p2", 1);
    unmount();

    table.promises = [promise({ private: true, state: "broken", revealed: true })];
    panel(1);
    expect(openCard().queryByRole("button")).not.toBeInTheDocument();
  });

  it("an undone promise leaves the panel, also with its card open", () => {
    const view = panel(1);
    openCard();
    table.promises = [];
    view.rerender(<PaxHoldings player={{ ...PLAYERS[1] }} players={PLAYERS} />);
    expect(screen.queryByRole("group", { name: "Promises" })).not.toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "Promise" })).not.toBeInTheDocument();
  });
});
