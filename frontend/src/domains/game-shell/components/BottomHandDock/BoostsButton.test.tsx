import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import type { BoostsData } from "@/api/useBoosts";
import { useAppStore } from "@/state/appStore";
import { BoostsButton } from "./BoostsButton";

const request = vi.fn(async () => {});
const withdraw = vi.fn(async () => {});
let data: BoostsData;

vi.mock("@/api/useBoosts", () => ({
  useBoosts: () => ({ data }),
  useBoostActions: () => ({ request, withdraw, configure: vi.fn(), watch: vi.fn() }),
}));
vi.mock("@/shared/ui/PlayerTag", () => ({
  PlayerTag: ({ playerId }: { playerId: string }) => <span>{playerId}</span>,
}));
vi.mock("@/domains/player/components/Leader/LeaderChip", () => ({
  LeaderChip: ({ id }: { id: string }) => <span data-testid="leader-chip">{id}</span>,
}));

const me = { discordId: "p2", tg: 5, commodities: 1 } as PlayerData;
const row = {
  id: "bo1", owner: "p1", source: "leaders:saaragent", name: "Captain Mendosa", text: "",
  kind: "Agent", mode: "ask" as const, price: null, free: false, payable: true, pending: null,
};

describe("BoostsButton (RULES.md 54.15)", () => {
  beforeEach(() => {
    request.mockClear();
    withdraw.mockClear();
    data = { available: [], outgoing: [], owned: [], watch: null };
  });

  it("stays visible but greyed out when nothing can be asked for", () => {
    render(<BoostsButton player={me} />);
    const button = screen.getByRole("button", { name: "Boosts: 0 available" });
    expect(button.getAttribute("aria-disabled")).toBe("true");
    fireEvent.click(button);
    expect(screen.queryByRole("complementary", { name: "Available boosts" })).toBeNull();
  });

  it("asks the owner, for free by default", () => {
    data = { ...data, available: [row] };
    render(<BoostsButton player={me} />);
    fireEvent.click(screen.getByRole("button", { name: "Boosts: 1 available" }));
    fireEvent.click(screen.getByRole("button", { name: "Ask for free" }));
    expect(request).toHaveBeenCalledWith("p2", "bo1", 0, 0, 0);
  });

  it("a standing offer: no Auto - the price is typed, then taken", () => {
    data = { ...data, available: [{ ...row, mode: "standing", price: 2 }] };
    render(<BoostsButton player={me} />);
    fireEvent.click(screen.getByRole("button", { name: /Boosts/ }));
    expect(screen.getByText(/standing offer: 2/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Auto" })).toBeNull();
    fireEvent.change(screen.getByRole("textbox", { name: "Trade goods" }), {
      target: { value: "2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Take the offer" }));
    expect(request).toHaveBeenCalledWith("p2", "bo1", 2, 0, 0);
  });

  it("debt tokens even when the two cannot transact", () => {
    data = { ...data, available: [{ ...row, payable: false }] };
    render(<BoostsButton player={me} />);
    fireEvent.click(screen.getByRole("button", { name: /Boosts/ }));
    expect(screen.queryByRole("textbox", { name: "Trade goods" })).toBeNull();
    expect(screen.getByText(/debt tokens are always possible/)).toBeTruthy();
    fireEvent.change(screen.getByRole("textbox", { name: "Debt tokens" }), {
      target: { value: "3" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask, paying 3" }));
    expect(request).toHaveBeenCalledWith("p2", "bo1", 0, 0, 3);
  });

  it("lists ACTION components on request: agent, breakthrough and unit rows", () => {
    // Window-use / ACTION components come as ``w:<owner>:<key>`` rows (Letani Ospha on the
    // Arborec's turn, Visionaria Select, Watcher) - every row is shown, none filtered out.
    const component = (source: string, name: string) => ({
      ...row, id: `w:p1:${source}`, source, name,
    });
    data = {
      ...data,
      available: [
        component("leaders:arborecagent", "Letani Ospha"),
        component("breakthroughs:deepwroughtbt", "Visionaria Select"),
        component("units:empyrean_mech", "Watcher"),
      ],
    };
    render(<BoostsButton player={me} />);
    fireEvent.click(screen.getByRole("button", { name: "Boosts: 3 available" }));
    const list = screen.getByRole("list", { name: "Boosts you can ask for" });
    expect(list.querySelectorAll("li")).toHaveLength(3);
    for (const name of ["Letani Ospha", "Visionaria Select", "Watcher"]) {
      expect(screen.getByText(name)).toBeTruthy();
    }
    // Only the agent row carries a leader chip.
    expect(screen.getAllByTestId("leader-chip").map((el) => el.textContent)).toEqual([
      "arborecagent",
    ]);
    fireEvent.click(screen.getAllByRole("button", { name: "Ask for free" })[0]);
    expect(request).toHaveBeenCalledWith("p2", "w:p1:leaders:arborecagent", 0, 0, 0);
  });

  it("an open request can be withdrawn", () => {
    data = {
      ...data,
      outgoing: [{ offerId: "of9", name: "Captain Mendosa", requester: "p2", owner: "p1",
        tradeGoods: 1, commodities: 0, accepted: false, at: 0 }],
    };
    render(<BoostsButton player={me} />);
    fireEvent.click(screen.getByRole("button", { name: /Boosts/ }));
    fireEvent.click(screen.getByRole("button", { name: "Withdraw" }));
    expect(withdraw).toHaveBeenCalledWith("p2", "of9");
  });
});

describe("Ask for a boost in the portrait menu (T-0889)", () => {
  beforeEach(() => {
    useAppStore.setState({ playerTalk: null });
    data = { available: [row, { ...row, id: "bo2", owner: "p3", name: "Viscount Unlenn" }], outgoing: [], owned: [], watch: null };
  });
  const panel = () => within(screen.getByRole("complementary", { name: "Available boosts" }));

  it("opens the panel with that player's boosts only, and the rest is one click away", () => {
    render(<BoostsButton player={me} />);
    act(() => useAppStore.getState().talkTo("p3", "boost"));
    expect(panel().getByText("Viscount Unlenn")).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Available boosts" })).toHaveFocus();
    expect(panel().queryByText("Captain Mendosa")).not.toBeInTheDocument();
    fireEvent.click(panel().getByRole("button", { name: "Show everyone's" }));
    expect(panel().getByText("Captain Mendosa")).toBeInTheDocument();
  });

  it("says so when that player has nothing, and the button then opens everything again", () => {
    render(<BoostsButton player={me} />);
    act(() => useAppStore.getState().talkTo("p4", "boost"));
    expect(panel().getByText(/Nothing to ask for right now/)).toBeInTheDocument();
    fireEvent.click(panel().getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Boosts/ }));
    expect(panel().getByText("Captain Mendosa")).toBeInTheDocument();
  });
});
