import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { StrategyCardPicker } from "./StrategyCardPicker";

/*
 * One picker, two layouts. These tests pin the behaviour that used to drift
 * between the card table and the GameStatePanel: Checks & Balances recipient,
 * shared card buttons, and clearly labelled Speaker chips.
 */

const mocks = vi.hoisted(() => ({
  pickStrategyCard: vi.fn(),
  setSpeaker: vi.fn(),
  nextPhase: vi.fn(),
  skipPhase: vi.fn(),
}));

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
  game: {
    phase: "strategy",
    activePlayer: "blue" as string | null,
    speaker: "red" as string | null,
    seatingOrder: ["red", "blue"],
    strategyPickCount: 1 as number | null,
    strategyGivesCards: true,
  },
  players: [
    {
      discordId: "p-red",
      color: "red",
      faction: "sol",
      displayName: "Federation of Sol",
      scs: [] as number[],
    },
    {
      discordId: "p-blue",
      color: "blue",
      faction: "hacan",
      displayName: "Emirates of Hacan",
      scs: [] as number[],
    },
  ],
};

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mockState.game }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useStrategyCards: () => ({
    data: [card(1, "Leadership", null), card(2, "Diplomacy", null)],
  }),
  useBoardEditor: () => ({
    pickStrategyCard: mocks.pickStrategyCard,
    nextPhase: mocks.nextPhase,
    skipPhase: mocks.skipPhase,
    setSpeaker: mocks.setSpeaker,
  }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: mockState.players }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useCanActAs: () => () => true,
}));

function resetState() {
  mockState.game.strategyGivesCards = true;
  mockState.game.activePlayer = "blue";
  mockState.players[0].scs = [];
  mockState.players[1].scs = [];
  vi.clearAllMocks();
}

function renderPicker(layout: "fan" | "panel") {
  if (layout === "fan") {
    // The fan mounts its cards after the banner.
    vi.useFakeTimers();
  }
  const view = render(
    <MemoryRouter>
      <StrategyCardPicker layout={layout} />
    </MemoryRouter>,
  );
  if (layout === "fan") {
    act(() => {
      vi.advanceTimersByTime(600);
    });
    vi.useRealTimers();
  }
  return view;
}

describe("StrategyCardPicker — one picker, two layouts", () => {
  beforeEach(() => {
    resetState();
  });

  it.each(["panel", "fan"] as const)(
    "offers the Checks and Balances recipient in the %s layout",
    (layout) => {
      renderPicker(layout);

      const group = screen.getByRole("group", {
        name: /Checks and Balances: give the chosen card to/i,
      });
      // The picker (blue/Hacan) cannot receive the card; red/Sol can.
      expect(
        within(group).queryByRole("button", { name: /Emirates of Hacan/ }),
      ).toBeNull();
      const sol = within(group).getByRole("button", {
        name: /Federation of Sol/,
      });

      fireEvent.click(sol);
      expect(sol).toHaveAttribute("aria-pressed", "true");

      const cards = screen.getByRole("list", { name: "Strategy cards" });
      fireEvent.click(within(cards).getAllByRole("listitem")[0]);

      expect(mocks.pickStrategyCard).toHaveBeenCalledWith("p-blue", 1, "p-red");
    },
  );

  it.each(["panel", "fan"] as const)(
    "does not offer the recipient row without Checks and Balances (%s)",
    (layout) => {
      mockState.game.strategyGivesCards = false;
      renderPicker(layout);

      expect(
        screen.queryByRole("group", { name: /Checks and Balances/i }),
      ).toBeNull();
    },
  );

  it("labels every Speaker chip with its player and the current Speaker", () => {
    renderPicker("panel");

    const group = screen.getByRole("group", {
      name: /Speaker — starts the strategy card pick/i,
    });
    const current = within(group).getByRole("button", {
      name: "Set the Speaker: Federation of Sol (current Speaker)",
    });
    expect(current).toHaveAttribute("aria-pressed", "true");

    const other = within(group).getByRole("button", {
      name: "Set the Speaker: Emirates of Hacan",
    });
    expect(other).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(other);
    expect(mocks.setSpeaker).toHaveBeenCalledWith("p-blue");
  });

  it("shows the Speaker marker (crown + word) on the pick-order chip", () => {
    renderPicker("fan");

    const order = screen.getByRole("list", { name: "Pick order" });
    const seats = within(order).getAllByRole("listitem");
    expect(within(seats[0]).getByText("Speaker")).toBeInTheDocument();
    expect(within(seats[1]).queryByText("Speaker")).toBeNull();
  });

  it("does not send a pick when nobody is up to choose", () => {
    mockState.game.activePlayer = null;
    renderPicker("panel");

    const cards = screen.getByRole("list", { name: "Strategy cards" });
    fireEvent.click(within(cards).getAllByRole("listitem")[0]);

    expect(mocks.pickStrategyCard).not.toHaveBeenCalled();
  });
});
