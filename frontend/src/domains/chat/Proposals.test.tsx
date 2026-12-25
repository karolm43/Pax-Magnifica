// T-0889 (R47 47.9): proposals in the chat - write, answer, change, and what is left after an Undo.
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ChatMessage } from "@/api/useBoardEditor";
import type { ProposalData } from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { ChatPanel } from "./ChatPanel";

const actions = vi.hoisted(() => ({
  createProposal: vi.fn(() => Promise.resolve()),
  changeProposal: vi.fn(() => Promise.resolve()),
  agreeProposal: vi.fn(() => Promise.resolve()),
  declineProposal: vi.fn(() => Promise.resolve()),
}));
const table = vi.hoisted(() => ({ messages: [] as ChatMessage[], proposals: [] as ProposalData[], tables: [] as { opener: string; partner: string }[],
  me: "p1" as string | null, faction: "hacan", fragments: [] as { id: string; name: string }[],
}));
vi.mock("@/api/useDeals", () => ({
  useDealActions: () => actions,
  useDealRecords: () => ({ promises: [], proposals: table.proposals, tables: table.tables }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ sendChat: vi.fn() }),
  useActivityFeed: () => ({ data: { players: {} } }),
  useChat: () => ({ data: table.messages }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network: true, player_id: table.me } }),
}));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({ data: { promissoryNotes: ["red_cf"] } }),
}));
vi.mock("@/hooks/useFactionColors", () => ({
  useFactionColors: () => ({ red: { faction: "sol", color: "red" }, blue: { faction: "hacan", color: "blue" } }),
}));
vi.mock("@/state/useGameContext", () => {
  const game = () => ({
    playerData: [
      { discordId: "p1", color: "red", faction: "sol", displayName: "Ann", relicFragmentCards: table.fragments },
      { discordId: "p2", color: "blue", faction: table.faction, displayName: "Bob" },
      { discordId: "p3", color: "green", faction: "xxcha", displayName: "Cy" },
    ],
  });
  return { useGameData: game, useGameContext: game };
});

const TERMS = { text: "My vote", tg: 1, commodities: 0 };
/** Bob gives Ann 2 trade goods and a promise for her Ceasefire. */
const proposal = (patch: Partial<ProposalData> = {}): ProposalData => ({
  id: 7, author: "p2", recipient: "p1", private: false, state: "open", replaces: null,
  give: { components: { trade_goods: 2 }, promises: [TERMS] },
  get: { components: { promissory_note: "red_cf" }, promises: [] },
  ...patch,
});
const announce = (p: ProposalData, params: ChatMessage["params"] = p): ChatMessage => ({
  seq: p.id, sender: p.author, to: p.private ? p.recipient : null, whisper: p.private, text: "Proposal", at: 0,
  kind: "proposal", params,
});
const chat = () => <StrictMode><MemoryRouter><ChatPanel /></MemoryRouter></StrictMode>;
const card = () => within(screen.getByRole("group", { name: "Proposal 7" }));

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  useAppStore.setState({ chatOpen: true, playerTalk: null, transactionOpen: false });
  table.me = "p1";
  table.faction = "hacan";
  table.fragments = [];
  table.tables = [];
  table.proposals = [proposal()];
  table.messages = [announce(proposal())];
});

describe("proposal in the chat", () => {
  it("shows both sides from the reader's seat and opens the filled-in transaction on Agree", async () => {
    render(chat());
    expect(within(card().getByRole("region", { name: "Bob gives" })).getByText("2 trade goods")).toBeInTheDocument();
    expect(card().getByRole("region", { name: "Bob gives" })).toHaveTextContent("My vote (owes 1 trade good) Not binding");
    expect(card().getByRole("region", { name: "You give" })).toHaveTextContent(/Ceasefire/);
    fireEvent.click(card().getByRole("button", { name: "Agree" }));
    fireEvent.click(card().getByRole("button", { name: "Agree" }));
    await waitFor(() => expect(useAppStore.getState().playerTalk).toEqual({ partner: "p2", topic: "trade" }));
    expect(useAppStore.getState().transactionOpen).toBe(true);
    expect(actions.agreeProposal).toHaveBeenCalledTimes(1);
    expect(actions.agreeProposal).toHaveBeenCalledWith("p1", 7);
  });

  it("Agree on promises alone opens no transaction", async () => {
    table.proposals = [proposal({ give: { components: {}, promises: [TERMS] }, get: { components: {}, promises: [] } })];
    render(chat());
    fireEvent.click(card().getByRole("button", { name: "Agree" }));
    await waitFor(() => expect(card().getByRole("button", { name: "Agree" })).toBeEnabled());
    expect(useAppStore.getState().transactionOpen).toBe(false);
  });

  it("a refused Agree says why and leaves the proposal open", async () => {
    actions.agreeProposal.mockRejectedValueOnce(new Error("This proposal is not possible now. It stays open."));
    render(chat());
    fireEvent.click(card().getByRole("button", { name: "Agree" }));
    expect(await card().findByRole("status")).toHaveTextContent("not possible now");
    expect(card().getByText("Open")).toBeInTheDocument();
    expect(card().getByRole("button", { name: "Agree" })).toBeEnabled();
    expect(useAppStore.getState().transactionOpen).toBe(false);
  });

  it("Change swaps the sides and keeps everything already written", async () => {
    render(chat());
    fireEvent.click(card().getByRole("button", { name: "Change" }));
    const theirs = within(screen.getByRole("dialog", { name: /Change the proposal from Bob/ }));
    fireEvent.click(within(theirs.getByRole("region", { name: "Bob gives" })).getByRole("button", { name: "More Trade goods" }));
    fireEvent.click(theirs.getByRole("button", { name: "Send the proposal" }));
    expect(actions.changeProposal).toHaveBeenCalledWith("p1", 7, {
      give: { components: { promissory_note: "red_cf" }, promises: [] },
      get: { components: { trade_goods: 3 }, promises: [TERMS] },
      private: false,
    });
    await waitFor(() => expect(screen.queryByRole("button", { name: "Send the proposal" })).not.toBeInTheDocument());
  });

  it("Change sends nothing that the form does not show, on either side", () => {
    const hidden = { relic_fragments: ["crf1"], planets: ["jord"], relics: ["shard"], action_cards: ["sabo1"], captured_units: ["cruiser"], secret_objectives: ["uf"] };
    table.proposals = [proposal({
      // Bob asks for a note in his own colour back: it is no note Ann could own, but it stands in her column.
      give: { components: { trade_goods: 1, promissory_note: "green_cf", ...hidden }, promises: [] },
      get: { components: { commodities: 2, promissory_note: "blue_ta", ...hidden }, promises: [] },
    })];
    render(chat());
    fireEvent.click(card().getByRole("button", { name: "Change" }));
    const form = within(screen.getByRole("dialog", { name: /Change the proposal/ }));
    expect(form.getByText(/They are not taken over/)).toBeInTheDocument();
    // My note is shown, so it can be taken out.
    fireEvent.click(within(form.getByRole("region", { name: "I give" })).getByRole("button", { name: /Remove from deal: .*Trade Agreement/ }));
    fireEvent.click(form.getByRole("button", { name: "Send the proposal" }));
    expect(actions.changeProposal).toHaveBeenCalledWith("p1", 7, {
      give: { components: { commodities: 2 }, promises: [] }, get: { components: { trade_goods: 1 }, promises: [] }, private: false,
    });
  });

  it("a fragment I no longer hold is not sent", () => {
    table.fragments = [{ id: "crf1", name: "Cultural Relic Fragment" }];
    const view = render(chat());
    fireEvent.click(card().getByRole("button", { name: "Change" }));
    fireEvent.click(screen.getByRole("button", { name: "Cultural Relic Fragment" }));
    table.fragments = [];
    view.rerender(chat());
    fireEvent.click(screen.getByRole("button", { name: "Send the proposal" }));
    expect(actions.changeProposal).toHaveBeenCalledWith("p1", 7, expect.objectContaining({
      give: { components: { promissory_note: "red_cf" }, promises: [] },
    }));
  });

  it.each([
    ["taken back", "declined", /declined/], ["undone", null, /no longer open/],
  ] as const)("a Change being written stops when the proposal is %s", (_how, state, text) => {
    const view = render(chat());
    fireEvent.click(card().getByRole("button", { name: "Change" }));
    const form = within(screen.getByRole("dialog", { name: /Change the proposal/ }));
    expect(form.getByRole("button", { name: "Send the proposal" })).toBeEnabled();
    table.proposals = state ? [proposal({ state })] : [];
    view.rerender(chat());
    expect(form.getByText(/cannot change this proposal any more/)).toHaveTextContent(text);
    fireEvent.click(form.getByRole("button", { name: "Send the proposal" }));
    expect(actions.changeProposal).not.toHaveBeenCalled();
  });

  it("the author gets to the filled-in transaction from the agreed proposal, while its table is open", () => {
    table.me = "p2";
    table.proposals = [proposal({ state: "agreed" })];
    table.tables = [{ opener: "p2", partner: "p1" }];
    const view = render(chat());
    // Nothing opens by itself.
    expect(useAppStore.getState().transactionOpen).toBe(false);
    fireEvent.click(card().getByRole("button", { name: "Open the transaction" }));
    expect(useAppStore.getState()).toMatchObject({ playerTalk: { partner: "p1", topic: "trade" }, transactionOpen: true });
    table.tables = [];
    view.rerender(chat());
    act(() => useAppStore.getState().endTalk());
    expect(card().queryByRole("button", { name: "Open the transaction" })).not.toBeInTheDocument();
  });

  it("a spectator reads a public proposal and has no answers, no form and no way to the table", () => {
    table.me = null;
    table.proposals = [proposal(), proposal({ id: 8, state: "agreed" })];
    table.messages = [announce(proposal()), announce(proposal({ id: 8 }))];
    table.tables = [{ opener: "p2", partner: "p1" }];
    render(chat());
    expect(card().getByRole("region", { name: "Ann gives" })).toBeInTheDocument();
    for (const id of [7, 8]) {
      const names = within(screen.getByRole("group", { name: `Proposal ${id}` })).queryAllByRole("button").map((b) => b.textContent);
      expect(names.filter((name) => /Agree|Decline|Change|Take it back|Open the transaction/.test(name ?? ""))).toEqual([]);
    }
    expect(screen.queryByRole("button", { name: "Propose a deal" })).not.toBeInTheDocument();
  });

  it.each([
    ["agreed", "Agreed"], ["declined", "Declined"], ["changed", "Replaced by another proposal"],
  ] as const)("a proposal that was %s has no answers", (state, text) => {
    table.proposals = [proposal({ state })];
    render(chat());
    expect(card().getByText(text)).toBeInTheDocument();
    expect(card().queryByRole("button", { name: /Agree|Decline|Change|Take it back/ })).not.toBeInTheDocument();
  });

  it("the author waits or takes it back", () => {
    table.me = "p2";
    render(chat());
    expect(card().getByText(/waiting for Ann/)).toBeInTheDocument();
    expect(card().queryByRole("button", { name: "Agree" })).not.toBeInTheDocument();
    fireEvent.click(card().getByRole("button", { name: "Take it back" }));
    expect(actions.declineProposal).toHaveBeenCalledWith("p2", 7);
  });

  it("an Undo by the other side closes it on the open panel", () => {
    const view = render(chat());
    expect(card().getByRole("button", { name: "Agree" })).toBeInTheDocument();
    table.proposals = [];
    view.rerender(chat());
    act(() => useAppStore.getState().setChatOpen(false));
    act(() => useAppStore.getState().setChatOpen(true));
    expect(card().getByText("No longer open")).toBeInTheDocument();
    expect(card().queryByRole("button", { name: "Agree" })).not.toBeInTheDocument();
  });

  it("an open proposal whose message is gone can still be answered", () => {
    table.messages = [];
    render(chat());
    const list = within(screen.getByRole("list", { name: "Open proposals" }));
    fireEvent.click(list.getByRole("button", { name: "Decline" }));
    expect(actions.declineProposal).toHaveBeenCalledWith("p1", 7);
  });

  it("a private proposal of two others shows no terms and no answers", () => {
    table.me = "p3";
    const secret = proposal({ private: true, give: undefined, get: undefined });
    table.proposals = [secret];
    table.messages = [{ ...announce(secret, { id: 7 }), text: null }];
    const { container } = render(chat());
    expect(card().getByText("Private deal")).toBeInTheDocument();
    expect(card().queryByRole("button")).not.toBeInTheDocument();
    expect(container.ownerDocument.body).not.toHaveTextContent(/My vote|Ceasefire|trade good/);
  });
});

describe("writing a proposal", () => {
  it("I give / they give, with a promise, private", () => {
    table.messages = [];
    table.proposals = [];
    render(chat());
    fireEvent.click(screen.getByRole("button", { name: "Propose a deal" }));
    const send = screen.getByRole("button", { name: "Send the proposal" });
    fireEvent.click(within(screen.getByRole("group", { name: "Propose to" })).getByRole("button", { name: /Bob/ }));
    expect(send).toBeDisabled();
    const mine = within(screen.getByRole("region", { name: "I give" }));
    fireEvent.click(mine.getByRole("button", { name: "Add a promise" }));
    // A promise that says nothing is not sent.
    expect(send).toBeDisabled();
    fireEvent.click(mine.getByRole("button", { name: "A vote" }));
    const theirs = within(screen.getByRole("region", { name: "Bob gives" }));
    fireEvent.click(theirs.getByRole("button", { name: /Add to deal: .*Ceasefire/ }));
    fireEvent.click(screen.getByRole("radio", { name: "Private" }));
    fireEvent.click(send);
    expect(actions.createProposal).toHaveBeenCalledWith("p1", "p2", {
      give: { components: {}, promises: [{ text: "I will vote the way you ask on the next agenda.", tg: 0, commodities: 0 }] },
      get: { components: { promissory_note: "blue_cf" }, promises: [] },
      private: true,
    });
  });

  it("follows the player chosen in the chat until one is picked in the form", () => {
    render(chat());
    fireEvent.click(screen.getByRole("button", { name: "Whisper to Bob" }));
    fireEvent.click(screen.getByRole("button", { name: "Propose a deal" }));
    expect(screen.getByRole("dialog", { name: "Propose a deal to Bob" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Whisper to Cy" }));
    expect(screen.getByRole("dialog", { name: "Propose a deal to Cy" })).toBeInTheDocument();
    fireEvent.click(within(screen.getByRole("group", { name: "Propose to" })).getByRole("button", { name: /Bob/ }));
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    expect(screen.getByRole("dialog", { name: "Propose a deal to Bob" })).toBeInTheDocument();
  });

  it("another game loaded in place forgets the whisper target and the draft", () => {
    const view = render(chat());
    fireEvent.click(screen.getByRole("button", { name: "Whisper to Bob" }));
    fireEvent.click(screen.getByRole("button", { name: "Propose a deal" }));
    table.faction = "letnev";
    view.rerender(chat());
    expect(screen.getByRole("button", { name: "All" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("minimizing the chat keeps the draft", () => {
    render(chat());
    fireEvent.click(screen.getByRole("button", { name: "Propose a deal" }));
    act(() => useAppStore.getState().setChatOpen(false));
    expect(screen.getByRole("button", { name: "Send the proposal" })).toBeInTheDocument();
  });
});

describe("Message from the portrait menu", () => {
  it("opens the chat as a whisper to that player, and the choice can be changed after", () => {
    useAppStore.setState({ chatOpen: false });
    render(chat());
    act(() => useAppStore.getState().talkTo("p2", "message"));
    expect(screen.getByRole("button", { name: "Whisper to Bob" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("textbox", { name: "Message" })).toHaveFocus();
    expect(useAppStore.getState().playerTalk).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    expect(screen.getByRole("button", { name: "All" })).toHaveAttribute("aria-pressed", "true");
  });
});
