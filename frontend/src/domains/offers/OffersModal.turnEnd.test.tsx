/*
 * T-0881: a decision of the held end-of-turn window says that the turn is ending, why the tactical
 * panel is gone, and it waits for the ships on the map to land.
 */
import { StrictMode } from "react";
import { render, renderHook, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const offer = (id: string, player_id: string, name: string) =>
  ({ id, player_id, owner_id: player_id, name, label: name, text: "", source: "planets:x", mandatory: false, inputs: [] });
const TURN_END = { windowType: "REACTION", context: { event: "turn", moment: "end" } };
const entry = (seq: number, action: string, facts: object[] = []) => ({ seq, activity: { action, facts } });
const finished = { type: "tactical_finished", player_id: "p1", value: "not_moved", detail: "SPACE_COMBAT,INVASION,PRODUCTION" };

const m = vi.hoisted(() => ({ window: null as object | null, offers: [] as object[], arriving: false, turn: "red", players: undefined as object[] | undefined, entries: [] as object[], seq: 9 }));

vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { pendingOffers: ["x"], pendingWindow: m.window, activeTurnPlayer: m.turn } }),
}));
vi.mock("@/api/useOffers", () => ({
  useOffers: () => ({ data: m.offers, refetch: vi.fn() }),
  useOfferActions: () => ({ accept: vi.fn(), decline: vi.fn() }),
}));
vi.mock("@/api/boardQueries", async (original) => ({
  ...(await original<typeof import("@/api/boardQueries")>()),
  useActivityFeed: () => ({ data: { entries: m.entries, current_seq: m.seq } }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => m.players && { playerData: m.players },
  useShipsArriving: () => m.arriving,
}));

const { OfferCard, useDecisionOffers } = await import("./OffersModal");

function Desk({ seat }: { seat: string }) {
  const { first, queued } = useDecisionOffers(seat);
  return first && <OfferCard offer={first} queued={queued} />;
}
const desk = (seat = "p1") => <StrictMode><Desk seat={seat} /></StrictMode>;

beforeEach(() => {
  Object.assign(m, {
    window: TURN_END, arriving: false, turn: "red", seq: 9,
    players: [
      { discordId: "p1", color: "red", faction: "sol", displayName: "The Federation of Sol" },
      { discordId: "p2", color: "blue", faction: "hacan", displayName: "The Emirates of Hacan" },
    ],
    offers: [offer("a", "p1", "The Atrament")],
    entries: [entry(1, "tactical.activate"), entry(2, "tactical.end", [finished])],
  });
});

describe("a decision at the end of the turn", () => {
  it("is headed End of your turn and says that the action is over", () => {
    render(desk());
    expect(screen.getByText("End of your turn")).toBeInTheDocument();
    expect(screen.getByText("Tactical action finished. No ships moved. No battle, invasion or production.")).toBeInTheDocument();
  });

  it("counts the effects that wait behind it", () => {
    m.offers = [offer("a", "p1", "The Atrament"), offer("b", "p1", "B"), offer("c", "p1", "C")];
    render(desk());
    expect(screen.getByText("End of your turn \u00b7 2 more effects waiting")).toBeInTheDocument();
  });

  it("names the turn's player to somebody who answers in it", () => {
    m.offers = [offer("a", "p2", "Reaction")];
    render(desk("p2"));
    expect(screen.getByText("End of The Federation of Sol's turn")).toBeInTheDocument();
  });

  it("does not call it anybody's turn while the players are loading", () => {
    m.players = undefined;
    m.offers = [offer("a", "p2", "Reaction")];
    render(desk("p2"));
    expect(screen.getByText("End of turn")).toBeInTheDocument();
    expect(screen.queryByText(/End of your turn/)).toBeNull();
  });

  it("does not repeat an older action after a pass, nor an undone one", () => {
    m.entries = [entry(2, "tactical.end", [finished]), entry(3, "turn.pass")];
    const { unmount } = render(desk());
    expect(screen.queryByText(/Tactical action finished/)).toBeNull();
    unmount();
    m.entries = [entry(1, "tactical.activate"), entry(2, "tactical.end", [finished])];
    m.seq = 1;
    render(desk());
    expect(screen.queryByText(/Tactical action finished/)).toBeNull();
  });

  it("any other decision keeps its look", () => {
    m.window = { windowType: "REACTION", context: { event: "combat", moment: "start" } };
    render(desk());
    expect(screen.getByRole("group", { name: "Decision: The Atrament" })).toBeInTheDocument();
    expect(screen.queryByText(/End of/)).toBeNull();
  });
});

describe("the ships land first", () => {
  it("opens after the flight, and a later flight does not close it", () => {
    m.arriving = true;
    const { rerender } = render(desk());
    expect(screen.queryByText("End of your turn")).toBeNull();
    m.arriving = false;
    rerender(desk());
    expect(screen.getByText("End of your turn")).toBeInTheDocument();
    m.arriving = true;
    rerender(desk());
    expect(screen.getByText("End of your turn")).toBeInTheDocument();
  });

  it("a second end of a turn right after the first waits for its own ships", () => {
    m.offers = [offer("a", "p1", "The Atrament")];
    const { rerender } = render(desk());
    expect(screen.getByText("End of your turn")).toBeInTheDocument();
    Object.assign(m, { turn: "blue", arriving: true });
    rerender(desk());
    expect(screen.queryByText(/^End of/)).toBeNull();
    m.arriving = false;
    rerender(desk());
    expect(screen.getByText("End of The Emirates of Hacan's turn")).toBeInTheDocument();
  });

  it("holds no decision outside the end of the turn", () => {
    m.arriving = true;
    m.window = null;
    const { result } = renderHook(() => useDecisionOffers("p1"));
    expect(result.current).toMatchObject({ landing: false, first: { id: "a" } });
  });
});
