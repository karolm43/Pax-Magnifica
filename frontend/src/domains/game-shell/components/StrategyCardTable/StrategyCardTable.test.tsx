import { act, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { StrategyCardTable } from "./StrategyCardTable";
import { useDiceGate } from "@/domains/dice/diceGate";

const card = (initiative: number, name: string, pickedBy: string | null) => ({
  initiative,
  id: `pok${initiative}${name.toLowerCase()}`,
  name,
  primary_texts: [],
  secondary_texts: [],
  colour_hex_code: null,
  trade_goods: 0,
  picked_by: pickedBy,
  exhausted: false,
});

const mockState = {
  players: [
    { discordId: "p-red", color: "red", faction: "sol", displayName: "Federation of Sol", scs: [1] },
    { discordId: "p-blue", color: "blue", faction: "hacan", displayName: "Emirates of Hacan", scs: [] as number[] },
  ],
  canActAsPlayerId: "p-red" as string | null,
};

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: {
      phase: "strategy",
      activePlayer: "blue",
      speaker: "red",
      seatingOrder: ["red", "blue"],
      strategyPickCount: 1,
    },
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useStrategyCards: () => ({
    data: [card(1, "Leadership", "p-red"), card(2, "Diplomacy", null)],
  }),
  useBoardEditor: () => ({ pickStrategyCard: vi.fn(), nextPhase: vi.fn(), skipPhase: vi.fn(), setSpeaker: vi.fn() }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: mockState.players,
  }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useCanActAs: () => (playerId: string | null | undefined) =>
    mockState.canActAsPlayerId === null || mockState.canActAsPlayerId === playerId,
  // `useIsSpectator` reads the identity through here; these tests are never a spectator.
  useNetworkMe: () => ({ data: { network: false, spectator: false } }),
}));

describe("StrategyCardTable - kto wybrał jaką kartę", () => {
  it("keeps the pick out of reach until a blocking scene ends", () => {
    render(<MemoryRouter><StrategyCardTable /></MemoryRouter>);
    const table = screen.getByRole("region", { name: "Strategy Cards on the table" });
    act(() => useDiceGate.getState().setScene(true));
    try {
      expect(table).not.toBeVisible();
      expect(table).not.toHaveAttribute("data-decision-zone");
    } finally {
      act(() => useDiceGate.getState().setScene(false));
    }
    expect(table).toBeVisible();
    expect(table).toHaveAttribute("data-decision-zone");
  });

  it("baner właściciela u góry karty i kolejka wyboru w nagłówku", () => {
    vi.useFakeTimers();
    render(
      <MemoryRouter>
        <StrategyCardTable />
      </MemoryRouter>,
    );
    act(() => {
      vi.advanceTimersByTime(600); // karty wchodzą po banerze
    });
    vi.useRealTimers();

    const fan = screen.getByRole("list", { name: "Strategy cards" });
    expect(fan).toHaveAttribute("data-layout", "fan");
    expect(fan.parentElement?.style.getPropertyValue("--fan-count")).toBe(
      String(within(fan).getAllByRole("listitem").length),
    );

    // Karta wybrana: plakietka frakcji nad nią; wolna karta - bez banera.
    const picked = screen.getByRole("img", { name: "Leadership" }).closest("button");
    expect(picked).toHaveAttribute("data-picked");
    expect(within(picked as HTMLElement).getByText("Federation of Sol")).toBeInTheDocument();
    const free = screen.getByRole("img", { name: "Diplomacy" }).closest("button");
    expect(within(free as HTMLElement).queryByText("Federation of Sol")).toBeNull();

    const order = screen.getByRole("list", { name: "Pick order" });
    const seats = within(order).getAllByRole("listitem");
    expect(seats.map((s) => s.textContent)).toEqual([
      expect.stringContaining("Federation of SolSpeaker1 Leadership"),
      expect.stringContaining("picking"),
    ]);
    expect(seats[1]).toHaveAttribute("data-now");

    // Mówca = korona + słowo „Speaker” na jego chipie (bez osobnego wiersza
    // „Now picking / Speaker”).
    expect(within(seats[0]).getByText("Speaker")).toBeInTheDocument();
    expect(within(seats[1]).queryByText("Speaker")).toBeNull();
    expect(screen.queryByText("Now picking:")).toBeNull();
  });

  it("is a decision window the Decisions column yields to; minimized it is only a bar (T-0496 H)", () => {
    render(
      <MemoryRouter>
        <StrategyCardTable />
      </MemoryRouter>,
    );
    const table = screen.getByRole("region", { name: "Strategy Cards on the table" });
    expect(table).toHaveAttribute("data-decision-zone");
    expect(table).not.toHaveAttribute("data-collapsed");
    act(() => {
      screen.getByRole("button", { name: "Collapse strategy cards" }).click();
    });
    expect(table).toHaveAttribute("data-collapsed");
  });

  it("announces the Action Phase by itself once all cards are picked (no Next phase button)", () => {
    mockState.players = [
      { discordId: "p-red", color: "red", faction: "sol", displayName: "Federation of Sol", scs: [1] },
      { discordId: "p-blue", color: "blue", faction: "hacan", displayName: "Emirates of Hacan", scs: [2] },
    ];
    mockState.canActAsPlayerId = "p-red";

    const { rerender } = render(
      <MemoryRouter>
        <StrategyCardTable />
      </MemoryRouter>,
    );

    expect(screen.queryByRole("button", { name: "Next phase" })).toBeNull();
    expect(screen.getByText(/the Action Phase begins/i)).toBeInTheDocument();

    mockState.canActAsPlayerId = "p-blue";
    rerender(
      <MemoryRouter>
        <StrategyCardTable />
      </MemoryRouter>,
    );

    expect(screen.queryByRole("button", { name: "Next phase" })).toBeNull();
    expect(screen.getByText(/the Action Phase begins/i)).toBeInTheDocument();
  });
});
