// T-0889: the other player's portrait opens one menu; the own one still goes to the player area.
import { StrictMode } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { Seats } from "./Seats";

const nav = vi.hoisted(() => ({ jumpToArea: vi.fn(), jumpToSeatOnBoard: vi.fn() }));
const table = vi.hoisted(() => ({ spectator: false, players: [] as Record<string, unknown>[] }));
const givePromise = vi.hoisted(() => vi.fn(() => Promise.resolve()));

vi.mock("@/domains/navigation/tableNav", () => nav);
vi.mock("@/domains/network/useIsSpectator", () => ({ useIsSpectator: () => table.spectator }));
vi.mock("@/api/useDeals", () => ({ useDealActions: () => ({ givePromise }) }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: { phase: "action" } }) }));
vi.mock("@/shared/ui/StrategyCardPicker/useStrategyPicker", () => ({ useStrategyPicker: () => ({ allPicked: true, pickOrder: [] }) }));
vi.mock("@/domains/tutorial/CoachSection", () => ({ CoachSection: () => null }));
vi.mock("./TableStatus", () => ({ TableStatus: () => null }));
const PLAYERS = [
  { discordId: "p1", color: "red", faction: "sol", scs: [1] },
  { discordId: "p2", color: "blue", faction: "hacan", scs: [2] },
];
vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => PLAYERS[0] }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ playerData: table.players }), useGameContext: () => undefined }));

const show = () => render(<StrictMode><MemoryRouter><Seats /></MemoryRouter></StrictMode>);
const portrait = (name: RegExp) => screen.getByRole("button", { name });
const talk = () => useAppStore.getState().playerTalk;

beforeEach(() => {
  vi.clearAllMocks();
  table.spectator = false;
  table.players = PLAYERS;
  useAppStore.setState({ playerTalk: null, chatOpen: false, transactionOpen: false });
});

describe("portrait menu", () => {
  it.each([
    ["Message", "message", { chatOpen: true, transactionOpen: false }],
    ["Trade", "trade", { chatOpen: false, transactionOpen: true }],
    ["Promise", "promise", { chatOpen: false, transactionOpen: false }],
    ["Ask for a boost", "boost", { chatOpen: false, transactionOpen: false }],
  ])("%s is one more click and names that player", (item, topic, windows) => {
    show();
    fireEvent.click(portrait(/Hacan/));
    fireEvent.click(screen.getByRole("menuitem", { name: item }));
    expect(talk()).toEqual({ partner: "p2", topic });
    expect(useAppStore.getState()).toMatchObject(windows);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("shows their area from the menu, and their field on the board with Shift", () => {
    show();
    fireEvent.click(portrait(/Hacan/), { shiftKey: true });
    expect(nav.jumpToSeatOnBoard).toHaveBeenCalledWith("hacan");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();

    fireEvent.click(portrait(/Hacan/));
    expect(nav.jumpToArea).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("menuitem", { name: "Show their area" }));
    expect(nav.jumpToArea).toHaveBeenCalledWith("hacan");
  });

  it("the keyboard reaches every entry, and Escape closes it and returns to the portrait", async () => {
    const user = userEvent.setup();
    show();
    portrait(/Hacan/).focus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(screen.getByRole("menuitem", { name: "Message" })).toHaveFocus());
    await user.keyboard("{ArrowDown}{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "Promise" })).toHaveFocus();
    await user.keyboard("{End}{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "Message" })).toHaveFocus();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
    expect(portrait(/Hacan/)).toHaveFocus();
  });

  it("the own portrait goes to the own area", () => {
    show();
    fireEvent.click(portrait(/Sol/));
    expect(nav.jumpToArea).toHaveBeenCalledWith("sol");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("a watcher without a seat has no menu, only the way to the areas", () => {
    table.spectator = true;
    show();
    fireEvent.click(portrait(/Hacan/));
    expect(nav.jumpToArea).toHaveBeenCalledWith("hacan");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});

describe("who has which menu", () => {
  it("a bot can be asked for a trade or a boost, not for what it never answers", () => {
    table.players = [PLAYERS[0], { ...PLAYERS[1], controlType: "BOT" }];
    show();
    fireEvent.click(portrait(/Hacan/));
    expect(screen.getAllByRole("menuitem").map((item) => item.textContent)).toEqual(["Trade", "Ask for a boost", "Show their area"]);
  });

  it("a player who is out of the game has no menu", () => {
    table.players = [PLAYERS[0], { ...PLAYERS[1], eliminated: true }];
    show();
    fireEvent.click(portrait(/Hacan/));
    expect(nav.jumpToArea).toHaveBeenCalledWith("hacan");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});

describe("the wish ends with the game", () => {
  const openForm = () => {
    fireEvent.click(portrait(/Hacan/));
    fireEvent.click(screen.getByRole("menuitem", { name: "Promise" }));
  };

  it("leaving the game forgets it", () => {
    const { unmount } = show();
    openForm();
    unmount();
    expect(talk()).toBeNull();
  });

  it("another game loaded in place closes the form; a player who drops out does not", () => {
    table.players = [...PLAYERS, { discordId: "p3", color: "green", faction: "letnev" }];
    const view = show();
    openForm();
    const again = () => view.rerender(<StrictMode><MemoryRouter><Seats /></MemoryRouter></StrictMode>);
    table.players = PLAYERS;
    again();
    expect(screen.getByRole("dialog", { name: /^Promise to/ })).toBeInTheDocument();
    table.players = [PLAYERS[0], { discordId: "p2", color: "blue", faction: "xxcha" }];
    again();
    expect(screen.queryByRole("dialog", { name: /^Promise to/ })).not.toBeInTheDocument();
    expect(talk()).toBeNull();
  });
});

describe("promise form", () => {
  it("asked for again, it comes back from its pill with what was written", () => {
    show();
    const ask = () => {
      fireEvent.click(portrait(/Hacan/));
      fireEvent.click(screen.getByRole("menuitem", { name: "Promise" }));
    };
    ask();
    fireEvent.change(screen.getByRole("textbox", { name: "Promise text" }), { target: { value: "My vote" } });
    fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
    expect(screen.queryByRole("textbox", { name: "Promise text" })).not.toBeInTheDocument();
    ask();
    expect(screen.getByRole("textbox", { name: "Promise text" })).toHaveValue("My vote");
  });

  it("a ready-made text can be edited, debt added, and it is public by default", async () => {
    show();
    fireEvent.click(portrait(/Hacan/));
    fireEvent.click(screen.getByRole("menuitem", { name: "Promise" }));
    expect(screen.getByText(/does not enforce it/)).toBeInTheDocument();
    const give = screen.getByRole("button", { name: "Give the promise" });
    expect(give).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "No attack" }));
    const text = screen.getByRole<HTMLTextAreaElement>("textbox", { name: "Promise text" });
    fireEvent.change(text, { target: { value: `${text.value} Really.` } });
    fireEvent.click(screen.getByRole("button", { name: "More Owed trade goods" }));
    // Two fast clicks give one promise.
    fireEvent.click(give);
    fireEvent.click(give);
    expect(givePromise).toHaveBeenCalledTimes(1);
    expect(givePromise).toHaveBeenCalledWith(
      "p1", "p2", { text: "I will not attack you this round. Really.", tg: 1, commodities: 0 }, false,
    );
    await waitFor(() => expect(talk()).toBeNull());
  });

  it("a refused promise keeps the form and what was written", async () => {
    givePromise.mockRejectedValueOnce(new Error("no"));
    show();
    fireEvent.click(portrait(/Hacan/));
    fireEvent.click(screen.getByRole("menuitem", { name: "Promise" }));
    fireEvent.change(screen.getByRole("textbox", { name: "Promise text" }), { target: { value: "My vote" } });
    fireEvent.click(screen.getByRole("radio", { name: "Private" }));
    fireEvent.click(screen.getByRole("button", { name: "Give the promise" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Give the promise" })).toBeEnabled());
    expect(givePromise).toHaveBeenCalledWith("p1", "p2", { text: "My vote", tg: 0, commodities: 0 }, true);
    expect(screen.getByRole("textbox", { name: "Promise text" })).toHaveValue("My vote");
  });
});
