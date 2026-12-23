import { act, fireEvent, render, renderHook, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { soundForClick } from "@/shared/audio/uiSounds";
import { useSettingsStore } from "@/state/appStore";
import { StrategyCardPicker } from "./StrategyCardPicker";
import { useStrategyPicker } from "./useStrategyPicker";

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
// useStrategyPicker reads useIsSpectator (which reads useNetworkMe in prod);
// mock the hook it actually calls: not a spectator, so god-mode/pick gates stay open.
vi.mock("@/domains/network/useIsSpectator", () => ({
  useIsSpectator: () => false,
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

// The desktop screen keeps this hook for the whole game (T-0867).
describe("the Checks and Balances recipient belongs to one pick", () => {
  beforeEach(() => resetState());
  const hook = () => renderHook(() => useStrategyPicker(), { wrapper: MemoryRouter });

  it("is gone after the pick, also when the same player picks again", async () => {
    const { result } = hook();
    act(() => result.current.setRecipient("p-red"));
    expect(result.current.recipient).toBe("p-red");
    await act(() => { result.current.pick(1); return Promise.resolve(); });
    expect(mocks.pickStrategyCard).toHaveBeenLastCalledWith("p-blue", 1, "p-red");
    expect(result.current.recipient).toBeNull();
    await act(() => { result.current.pick(2); return Promise.resolve(); });
    expect(mocks.pickStrategyCard).toHaveBeenLastCalledWith("p-blue", 2, undefined);
  });

  it("does not pass to the next picker or outlive the recipient's place", () => {
    const { result, rerender } = hook();
    act(() => result.current.setRecipient("p-red"));
    mockState.game.activePlayer = "red";
    rerender();
    expect(result.current.recipient).toBeNull();
    mockState.game.activePlayer = "blue";
    mockState.players[0].scs = [4];
    rerender();
    expect(result.current.recipient).toBeNull();
  });
});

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
      fireEvent.click(within(cards).getAllByRole("button")[0]);

      // A single click only selects — the recipient is sent on confirm.
      expect(mocks.pickStrategyCard).not.toHaveBeenCalled();

      fireEvent.click(
        screen.getByRole("button", { name: "Take Leadership" }),
      );

      expect(mocks.pickStrategyCard).toHaveBeenCalledTimes(1);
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

  it("Skip phase is silent on click: the new phase in the feed sounds (T-0894)", () => {
    const { settings } = useSettingsStore.getState();
    useSettingsStore.setState({ settings: { ...settings, skipPhases: true } });
    try {
      renderPicker("fan");
      expect(soundForClick(screen.getByRole("button", { name: "Skip phase" }))).toBeNull();
    } finally {
      act(() => useSettingsStore.setState({ settings }));
    }
  });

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
    const first = within(cards).getAllByRole("button")[0];
    // Not pickable: the real button announces itself disabled.
    expect(first).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(first);

    expect(mocks.pickStrategyCard).not.toHaveBeenCalled();
    expect(first).not.toHaveAttribute("data-selected");
    expect(
      screen.queryByRole("button", { name: /^Take / }),
    ).toBeNull();
  });

  it("replaces the fan instruction with the selected card's confirmation", () => {
    mockState.game.strategyGivesCards = false;
    renderPicker("fan");
    const hint = screen.getByText("Select a card, then confirm your choice.");
    fireEvent.click(screen.getByRole("button", { name: "Leadership", pressed: false }));
    expect(hint).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Take Leadership" })).toBeEnabled();
    expect(mocks.pickStrategyCard).not.toHaveBeenCalled();
  });

  it("selects on a single click without picking, then confirm picks once", () => {
    renderPicker("panel");

    const cards = screen.getByRole("list", { name: "Strategy cards" });
    // Nothing selected yet: both pickable cards are real buttons, unpressed.
    const leadership = within(cards).getByRole("button", {
      name: "Leadership",
      pressed: false,
    });
    expect(
      within(cards).getByRole("button", { name: "Diplomacy", pressed: false }),
    ).toBeInTheDocument();
    fireEvent.click(leadership);

    // Selected (highlighted) but not taken: no request sent yet. The
    // selection is announced via the button's pressed state.
    expect(leadership).toHaveAttribute("data-selected", "true");
    expect(
      within(cards).getByRole("button", { name: "Leadership", pressed: true }),
    ).toBe(leadership);
    expect(
      within(cards).getByRole("button", { name: "Diplomacy", pressed: false }),
    ).toBeInTheDocument();
    expect(mocks.pickStrategyCard).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Take Leadership" }));

    expect(mocks.pickStrategyCard).toHaveBeenCalledTimes(1);
    expect(mocks.pickStrategyCard).toHaveBeenCalledWith(
      "p-blue",
      1,
      undefined,
    );
  });

  it("double-click takes the card at once, exactly once", async () => {
    const user = userEvent.setup();
    renderPicker("panel");

    const cards = screen.getByRole("list", { name: "Strategy cards" });
    await user.dblClick(within(cards).getAllByRole("button")[0]);

    expect(mocks.pickStrategyCard).toHaveBeenCalledTimes(1);
    expect(mocks.pickStrategyCard).toHaveBeenCalledWith(
      "p-blue",
      1,
      undefined,
    );
  });

  it("Esc clears the selection without picking", async () => {
    const user = userEvent.setup();
    renderPicker("panel");

    const cards = screen.getByRole("list", { name: "Strategy cards" });
    const leadership = within(cards).getByRole("button", {
      name: "Leadership",
      pressed: false,
    });
    await user.click(leadership);
    expect(leadership).toHaveAttribute("data-selected", "true");
    expect(
      within(cards).getByRole("button", { name: "Leadership", pressed: true }),
    ).toBe(leadership);

    await user.keyboard("{Escape}");

    expect(leadership).not.toHaveAttribute("data-selected");
    expect(
      within(cards).getByRole("button", { name: "Leadership", pressed: false }),
    ).toBe(leadership);
    expect(
      screen.queryByRole("button", { name: /^Take / }),
    ).toBeNull();
    expect(mocks.pickStrategyCard).not.toHaveBeenCalled();
  });

  it("resets the selection when it is no longer this player's pick", () => {
    const view = renderPicker("panel");

    const cards = screen.getByRole("list", { name: "Strategy cards" });
    const first = within(cards).getAllByRole("button")[0];
    fireEvent.click(first);
    expect(first).toHaveAttribute("data-selected", "true");

    // The pick moves to the other seat (red): the old selection belongs to
    // the previous pick turn and must not carry over.
    mockState.game.activePlayer = "red";
    view.rerender(
      <MemoryRouter>
        <StrategyCardPicker layout="panel" />
      </MemoryRouter>,
    );

    const afterCards = screen.getByRole("list", { name: "Strategy cards" });
    expect(within(afterCards).getAllByRole("button")[0]).not.toHaveAttribute(
      "data-selected",
    );
    expect(
      screen.queryByRole("button", { name: /^Take / }),
    ).toBeNull();
    expect(mocks.pickStrategyCard).not.toHaveBeenCalled();
  });

  /*
   * One press, also while the card's hover details are opening. The card table
   * arms the details only after the first open, which used to swap the rendered
   * wrapper and mount a fresh button before the press finished: the browser
   * dropped the click and the player needed a second one.
   */
  it.each(["panel", "fan"] as const)(
    "selects with one click while the hover details open (%s)",
    async (layout) => {
      const user = userEvent.setup();
      renderPicker(layout);

      const cards = screen.getByRole("list", { name: "Strategy cards" });
      const first = within(cards).getAllByRole("button")[0];

      // A real press starts with the pointer entering the card, which opens the
      // details in the same gesture. The press must not be dropped when the
      // details open (T-0068): the card becomes selected, nothing picked yet.
      await user.click(first);

      expect(first).toHaveAttribute("data-selected", "true");
      expect(mocks.pickStrategyCard).not.toHaveBeenCalled();

      await user.click(
        screen.getByRole("button", { name: "Take Leadership" }),
      );

      expect(mocks.pickStrategyCard).toHaveBeenCalledTimes(1);
      expect(mocks.pickStrategyCard).toHaveBeenCalledWith("p-blue", 1, undefined);
    },
  );

  it.each(["panel", "fan"] as const)(
    "selects with one click when the details are already open (%s)",
    async (layout) => {
      const user = userEvent.setup();
      renderPicker(layout);

      const cards = screen.getByRole("list", { name: "Strategy cards" });
      await user.hover(within(cards).getAllByRole("button")[0]);
      // The details are up: the card's own primary text is rendered in the popover.
      expect(await screen.findByText(/Primary/)).toBeInTheDocument();

      // Re-query by role — the card the player clicks is the one on screen.
      await user.click(within(cards).getAllByRole("button")[0]);

      expect(mocks.pickStrategyCard).not.toHaveBeenCalled();

      await user.click(
        screen.getByRole("button", { name: "Take Leadership" }),
      );

      expect(mocks.pickStrategyCard).toHaveBeenCalledTimes(1);
      expect(mocks.pickStrategyCard).toHaveBeenCalledWith("p-blue", 1, undefined);
    },
  );
});
