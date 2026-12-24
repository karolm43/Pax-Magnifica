import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setTableView } from "@/domains/navigation/tableNav";
import { TacticalActionWindow } from "./TacticalActionWindow";
import { setTacticalSlot } from "./useTacticalRun";

const mocks = vi.hoisted(() => ({
  step: "MOVEMENT" as string | null,
  pending: null as { target: string } | null,
  spectator: false,
  combat: false,
  deskColor: "red" as string,
  moved: false,
  reactionPause: null as { label: string } | null,
  heldPlay: null as { label: string } | null,
  pendingOffers: [] as { id: string; playerId: string; mandatory: boolean; label: string }[],
  pendingWindow: null as { windowType: string } | null,
  activeInvasion: null as { phase: string } | null,
  invasionView: null as { simple: boolean; source: string } | null,
  invasionBegin: vi.fn(async () => {}),
  invasionResolved: false,
  rangeSources: { "102": ["carrier"] } as Record<string, string[]>,
  rangeActive: "101" as string | null,
  rangeFetching: false,
  stagedShips: 0,
  undoMove: vi.fn(async () => {}),
  endTactical: vi.fn(async () => {}),
  tacticalNextStep: vi.fn(async () => {}),
  produce: vi.fn(async () => {}),
  fly: vi.fn(async () => {}),
  discard: vi.fn(),
  setProductionHidden: vi.fn(),
  setBattleHidden: vi.fn(),
  toggleActivateMode: vi.fn(),
}));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn(async () => {}) }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: {
      activeSystem: "101",
      activeTurnPlayer: "red",
      tacticalStep: mocks.step,
      activeCombat: mocks.combat ? { id: "c1" } : null,
      tacticalMoved: mocks.moved,
      reactionPause: mocks.reactionPause,
      heldPlay: mocks.heldPlay,
      pendingOffers: mocks.pendingOffers,
      pendingWindow: mocks.pendingWindow,
      activeInvasion: mocks.activeInvasion,
      invasionResolved: mocks.invasionResolved,
    },
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useSpaceCannon: () => ({
    data: { isOpen: true, queue: ["winnu"], responded: [], current: "winnu", pending: mocks.pending },
  }),
  useMoveRange: () => ({
    data: mocks.rangeFetching ? undefined : { active: mocks.rangeActive, sources: mocks.rangeSources },
    isFetching: mocks.rangeFetching,
  }),
  useBoardEditor: () => ({
    tacticalNextStep: mocks.tacticalNextStep,
    endTactical: mocks.endTactical,
    battleStart: vi.fn(),
    undoMove: mocks.undoMove,
    produce: mocks.produce,
  }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    tiles: {},
    playerData: [{ color: "red", faction: "sol", discordId: "p1", techs: [] }],
  }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network: true, spectator: mocks.spectator } }),
  useCanActAs: () => () => true,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => ({ faction: "sol", color: mocks.deskColor }),
}));
vi.mock("@/state/appStore", () => ({
  useAppStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({
      activateMode: false,
      toggleActivateMode: mocks.toggleActivateMode,
      setBattleHidden: mocks.setBattleHidden,
      setProductionHidden: mocks.setProductionHidden,
      productionHidden: false,
      battleHidden: false,
      gravityDrive: false,
      tempesta: false,
      imperator: false,
      setSpectator: vi.fn(),
    }),
}));
vi.mock("@/domains/movement/useFlightPlan", () => ({
  useFlightPlan: () => ({
    ships: mocks.stagedShips,
    cargo: 0,
    systems: mocks.stagedShips,
    blocker: null,
    fly: mocks.fly,
    discard: mocks.discard,
  }),
}));
vi.mock("../MovementStepPanel", () => ({
  MovementStepPanel: () => <div>Movement controls</div>,
}));
vi.mock("../SpaceCannonStepPanel", () => ({
  SpaceCannonStepPanel: () => <div>Space Cannon controls</div>,
}));
vi.mock("@/domains/invasion/InvasionPanelBody", () => ({
  InvasionPanelBody: () => <div>Invasion controls</div>,
}));
vi.mock("@/domains/invasion/useInvasion", async (importOriginal) => {
  // Keep the real `isSimpleTacticalInvasion` helper under test (T-0857 Attempt 3).
  const actual =
    await importOriginal<typeof import("@/domains/invasion/useInvasion")>();
  return {
    ...actual,
    useInvasion: () => ({ data: mocks.invasionView }),
    useInvasionActions: () => ({ begin: mocks.invasionBegin }),
  };
});
vi.mock("@/domains/production/useProduction", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/domains/production/useProduction")>();
  return {
    ...actual,
    useProductionView: () => ({
      data: {
        active: true,
        grant: null,
        position: "101",
        playerId: "p1",
        faction: "sol",
        limit: 2,
        used: 0,
        remaining: 2,
        usedByType: {},
        blockaded: false,
        producers: [],
        groundZones: [],
        planets: [],
        tradeGoods: 0,
        units: [],
      },
    }),
    skipProductionGrant: vi.fn(),
  };
});
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/domains/offers/CommoditiesSwitch", () => ({ CommoditiesSwitch: () => null }));
vi.mock("@/shared/ui/AutoButton/AutoButton", () => ({ AutoButton: () => null }));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/shared/ui/Unit", () => ({ Unit: () => null }));
vi.mock("@/domains/map/components/FleetPoolWarning", () => ({ FleetPoolWarning: () => null }));
vi.mock("@/domains/player/components/PlanetCard", () => ({ PlanetCard: () => null }));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", colorAlias: "blue", rgb: "0 0 255" }),
}));
vi.mock("@/domains/production/TradeConvoysPrompt", () => ({ TradeConvoysPrompt: () => null }));
vi.mock("@/domains/production/IntegratedEconomy", () => ({
  IntegratedEconomySection: () => null,
}));
vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));

const tacticalWindow = () => screen.queryByRole("complementary", { name: "Tactical action" });

function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

describe("TacticalActionWindow over the player areas", () => {
  beforeEach(() => {
    mocks.step = "MOVEMENT";
    mocks.pending = null;
    mocks.spectator = false;
    mocks.combat = false;
    mocks.deskColor = "red";
    mocks.moved = false;
    mocks.reactionPause = null;
    mocks.heldPlay = null;
    mocks.pendingOffers = [];
    mocks.pendingWindow = null;
    mocks.activeInvasion = null;
    mocks.invasionView = null;
    mocks.invasionResolved = false;
    mocks.rangeSources = { "102": ["carrier"] };
    mocks.rangeActive = "101";
    mocks.rangeFetching = false;
    mocks.stagedShips = 0;
    vi.clearAllMocks();
  });
  afterEach(() => act(() => setTableView("board")));

  it("folds to a tab with the current step, with the clean view hiding it too", () => {
    render(<TacticalActionWindow />);
    expect(tacticalWindow()).toHaveAttribute("data-chrome");
    act(() => setTableView("areas"));
    expect(tacticalWindow()).toBeNull();
    const tab = screen.getByRole("button", { name: "Tactical action" });
    expect(tab).toHaveTextContent("Movement · 101");
    expect(tab).not.toHaveTextContent("1/5");
    act(() => setTableView("board"));
    expect(tacticalWindow()).toBeInTheDocument();
  });

  it("on the desktop waits for the right column, so the automatic next step is sent once", async () => {
    mocks.step = "SPACE_COMBAT";
    render(<TacticalActionWindow docked />);
    expect(tacticalWindow()).toBeNull();
    expect(mocks.tacticalNextStep).not.toHaveBeenCalled();
    const column = document.body.appendChild(document.createElement("div"));
    act(() => setTacticalSlot(column));
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    expect(column).not.toBeEmptyDOMElement();
    act(() => setTacticalSlot(null));
    column.remove();
  });

  it("shows no stepper and titles the box with the current step (StrictMode-safe)", () => {
    render(
      <StrictMode>
        <TacticalActionWindow />
      </StrictMode>,
    );
    const win = tacticalWindow();
    expect(win).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Tactical action steps" })).toBeNull();
    expect(
      within(win!).getByRole("heading", { name: "Movement · 101" }),
    ).toBeInTheDocument();
    expect(within(win!).getByText("Movement controls")).toBeInTheDocument();
    // The window title carries the system; the panel header does not repeat it.
    expect(within(win!).queryByText("101", { exact: true })).toBeNull();
  });

  it("minimizes to one title and an Open button", () => {
    render(<TacticalActionWindow />);
    const win = tacticalWindow()!;
    fireEvent.click(within(win).getByRole("button", { name: "Map" }));
    expect(within(win).getAllByText("Movement · 101")).toHaveLength(1);
    expect(
      within(win).getByRole("heading", { name: "Movement · 101" }),
    ).toBeInTheDocument();
    expect(within(win).getByRole("button", { name: "Open" })).toBeInTheDocument();
  });

  it("hides the action panel while the space combat battle scene is open", () => {
    mocks.step = "SPACE_COMBAT";
    mocks.combat = true;
    render(<TacticalActionWindow />);
    expect(tacticalWindow()).toBeNull();
    expect(screen.queryByRole("heading", { name: "Space combat · 101" })).toBeNull();
  });

  it("lets the production body own its step: one finish control, no footer Finish action or End action now", () => {
    mocks.step = "PRODUCTION";
    render(<TacticalActionWindow />);
    const win = tacticalWindow()!;
    expect(within(win).getByRole("button", { name: "End action" })).toBeInTheDocument();
    expect(within(win).queryByRole("button", { name: "Finish action" })).toBeNull();
    expect(within(win).queryByRole("button", { name: "End action now" })).toBeNull();
    expect(within(win).queryByRole("button", { name: /^Produce \d+ for/ })).toBeNull();
  });

  it("hides the action panel completely while the invasion or battle scene is open and returns when the scene ends", () => {
    mocks.step = "INVASION";
    mocks.activeInvasion = { phase: "COMMIT" };
    // Non-simple: the fullscreen scene opens, so the panel must hide.
    mocks.invasionView = { simple: false, source: "" };
    const { rerender } = render(<TacticalActionWindow />);
    expect(tacticalWindow()).toBeNull();
    // No fold pill either, even in the areas table view.
    act(() => setTableView("areas"));
    expect(screen.queryByRole("button", { name: "Tactical action" })).toBeNull();
    act(() => setTableView("board"));
    expect(screen.queryByText("Invasion controls")).toBeNull();

    // Ground combat battle scene is open: the panel stays hidden.
    mocks.activeInvasion = { phase: "GROUND_COMBAT" };
    mocks.combat = true;
    rerender(<TacticalActionWindow />);
    expect(tacticalWindow()).toBeNull();

    // The scene ended (invasion resolved): the panel returns in its fixed place at INVASION.
    mocks.activeInvasion = null;
    mocks.combat = false;
    mocks.invasionResolved = true;
    rerender(<TacticalActionWindow />);
    const win = tacticalWindow();
    expect(win).toBeInTheDocument();
    expect(
      within(win!).getByText(/Invasion resolved for this action/),
    ).toBeInTheDocument();
    expect(
      within(win!).getByRole("button", { name: "Next step" }),
    ).toBeInTheDocument();
  });

  it("keeps the action panel with the landing body for a simple invasion (no fullscreen scene)", async () => {
    mocks.step = "INVASION";
    mocks.activeInvasion = { phase: "COMMIT" };
    mocks.invasionView = { simple: true, source: "" };
    const { rerender } = render(<TacticalActionWindow />);
    const win = tacticalWindow();
    expect(win).toBeInTheDocument();
    expect(within(win!).getByText("Invasion controls")).toBeInTheDocument();

    // The invasion closed (resolved): the panel auto-advances by itself - no
    // "Next step" click and no "Finish invasion" click on the way to production.
    // The cached invasion view still says `simple` (stale query cache after close).
    mocks.activeInvasion = null;
    mocks.invasionResolved = true;
    rerender(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    expect(screen.queryByText("Invasion controls")).toBeNull();

    // The backend answered with the production step.
    await act(async () => {
      mocks.step = "PRODUCTION";
      rerender(<TacticalActionWindow />);
      await Promise.resolve();
    });
    expect(
      within(tacticalWindow()!).getByRole("button", { name: "End action" }),
    ).toBeInTheDocument();
    expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1);
  });

  it("in the docked quick landing, the disabled End action now carries its reason as a wrapper tooltip and aria-describedby", async () => {
    mocks.step = "INVASION";
    mocks.activeInvasion = { phase: "COMMIT" };
    mocks.invasionView = { simple: true, source: "" };
    const column = document.body.appendChild(document.createElement("div"));
    act(() => setTacticalSlot(column));
    try {
      render(<TacticalActionWindow docked />);
      await waitFor(() => expect(column).not.toBeEmptyDOMElement());
      const end = within(column).getByRole("button", { name: "End action now" });
      expect(end).toBeDisabled();
      // And the callout line itself is suppressed in the docked quick landing (no lock paragraph).
      expect(
        Array.from(column.querySelectorAll("p")).some((p) => p.className.includes("lock")),
      ).toBe(false);
      // The callout line is suppressed in the docked quick landing, so the lock reason rides on
      // the wrapper span's tooltip (a disabled button itself takes no hover title)...
      const wrapper = end.parentElement!;
      expect(wrapper).toHaveAttribute("title", "The invasion is in progress. Finish or skip it first.");
      // ...and in the a11y tree as the button's description.
      const describedBy = end.getAttribute("aria-describedby");
      expect(describedBy).toBeTruthy();
      expect(document.getElementById(describedBy!)).toHaveTextContent(
        "The invasion is in progress. Finish or skip it first.",
      );
    } finally {
      act(() => setTacticalSlot(null));
      column.remove();
    }
  });

  it("does not mount the landing body from a stale cached simple view when no invasion is active", () => {
    mocks.step = "INVASION";
    mocks.activeInvasion = null;
    mocks.invasionResolved = false;
    // Stale react-query cache of a just-closed simple invasion.
    mocks.invasionView = { simple: true, source: "" };
    render(<TacticalActionWindow />);
    const win = tacticalWindow();
    expect(win).toBeInTheDocument();
    expect(screen.queryByText("Invasion controls")).toBeNull();
  });

  it("follows the step in the title, and falls back to the system before a step is known", () => {
    mocks.step = "SPACE_CANNON";
    const { unmount } = render(<TacticalActionWindow />);
    expect(
      within(tacticalWindow()!).getByRole("heading", { name: "Space Cannon · 101" }),
    ).toBeInTheDocument();
    unmount();

    mocks.step = "INVASION";
    const second = render(<TacticalActionWindow />);
    expect(
      within(tacticalWindow()!).getByRole("heading", { name: "Invasion · 101" }),
    ).toBeInTheDocument();
    second.unmount();

    mocks.step = null;
    render(<TacticalActionWindow />);
    expect(
      within(tacticalWindow()!).getByRole("heading", { name: "101" }),
    ).toBeInTheDocument();
  });

  it("keeps Undo, End action now and the primary button wired", async () => {
    render(<TacticalActionWindow />);
    const win = tacticalWindow()!;

    const undo = within(win).getByRole("button", { name: "Undo activation" });
    fireEvent.click(undo);
    await waitFor(() => expect(mocks.undoMove).toHaveBeenCalledTimes(1));
    expect(mocks.discard).toHaveBeenCalled();
    await waitFor(() => expect(undo).not.toBeDisabled());

    const primary = within(win).getByRole("button", { name: "Continue without moving" });
    fireEvent.click(primary);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(primary).not.toBeDisabled());

    const end = within(win).getByRole("button", { name: "End action now" });
    fireEvent.click(end);
    await waitFor(() => expect(mocks.endTactical).toHaveBeenCalledTimes(1));
  });

  it.each([
    ["Undo activation", mocks.undoMove],
    ["Continue without moving", mocks.tacticalNextStep],
    ["End action now", mocks.endTactical],
  ])("a refused %s keeps the flight plan, an accepted one drops it", async (name, call) => {
    call.mockClear();
    mocks.discard.mockClear();
    call.mockRejectedValueOnce(new Error("422"));
    render(<TacticalActionWindow />);
    const button = screen.getByRole("button", { name });
    fireEvent.click(button);
    await waitFor(() => expect(call).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(button).not.toBeDisabled());
    expect(mocks.discard).not.toHaveBeenCalled();
    fireEvent.click(button);
    await waitFor(() => expect(mocks.discard).toHaveBeenCalledTimes(1));
  });

  it("never renders for a spectator, even when the desk player is the turn player", () => {
    mocks.spectator = true;
    render(<TacticalActionWindow />);
    expect(tacticalWindow()).toBeNull();
    expect(screen.queryByText("Movement controls")).toBeNull();
    expect(screen.queryByRole("button", { name: /Undo|End action now/ })).toBeNull();
  });

  it("after the move batch the next-step action fires once (StrictMode), hides Next step and disables Undo/End while it runs", async () => {
    mocks.moved = true;
    const next = deferred();
    mocks.tacticalNextStep.mockImplementationOnce(() => next.promise);
    render(
      <StrictMode>
        <TacticalActionWindow />
      </StrictMode>,
    );
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    const win = tacticalWindow()!;
    expect(within(win).queryByRole("button", { name: "Next step" })).toBeNull();
    // Busy coordination: Undo and End action wait while the auto advance is in flight.
    await waitFor(() =>
      expect(within(win).getByRole("button", { name: "Undo movement" })).toBeDisabled(),
    );
    expect(within(win).getByRole("button", { name: "End action now" })).toBeDisabled();

    await act(async () => {
      mocks.step = "SPACE_CANNON";
      next.resolve();
      await Promise.resolve();
    });
    expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1);
  });

  it("skips movement by itself when no ship can reach the system", async () => {
    mocks.rangeSources = {};
    const next = deferred();
    mocks.tacticalNextStep.mockImplementationOnce(() => next.promise);
    render(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    const win = tacticalWindow()!;
    expect(
      within(win).queryByRole("button", { name: /(without moving|Next step)$/ }),
    ).toBeNull();
    await act(async () => {
      mocks.step = "SPACE_CANNON";
      next.resolve();
      await Promise.resolve();
    });
    expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1);
  });

  it("sends no next step for a range that answers for another state (Undo activation)", async () => {
    mocks.rangeSources = {};
    mocks.rangeActive = null;
    render(<TacticalActionWindow />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.tacticalNextStep).not.toHaveBeenCalled();
  });

  it("a press begun on Fly cannot end on the button that skips movement", () => {
    mocks.stagedShips = 1;
    const { rerender } = render(<TacticalActionWindow />);
    const fly = screen.getByRole("button", { name: "Fly 1 ship from 1 system" });
    mocks.stagedShips = 0;
    rerender(<TacticalActionWindow />);
    expect(fly).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue without moving" })).toBeInTheDocument();
  });

  it("does not advance while a reaction pause is open, then continues when it closes", async () => {
    mocks.moved = true;
    mocks.reactionPause = { label: "Ships moved" };
    const { rerender } = render(<TacticalActionWindow />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.tacticalNextStep).not.toHaveBeenCalled();
    const win = tacticalWindow()!;
    expect(within(win).getByRole("button", { name: "Next step" })).toBeDisabled();
    expect(within(win).getAllByText(/Players may react now/).length).toBeGreaterThan(0);

    const next = deferred();
    mocks.tacticalNextStep.mockImplementationOnce(() => next.promise);
    mocks.reactionPause = null;
    rerender(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    expect(within(tacticalWindow()!).queryByRole("button", { name: "Next step" })).toBeNull();
    await act(async () => {
      mocks.step = "SPACE_CANNON";
      next.resolve();
      await Promise.resolve();
    });
  });

  it("does not advance while the player's own offer is open", async () => {
    mocks.moved = true;
    // The offer addresses the seat's player_id (`discordId` in playerData).
    mocks.pendingOffers = [
      { id: "offer-1", playerId: "p1", mandatory: false, label: "Pick a ship" },
    ];
    const { rerender } = render(<TacticalActionWindow />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.tacticalNextStep).not.toHaveBeenCalled();

    mocks.pendingOffers = [];
    rerender(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    await waitFor(() => {
      expect(within(tacticalWindow()!).getByRole("button", { name: "Next step" })).toBeEnabled();
    });
  });

  it("after the space combat ended continues without a Next step button; in battle it waits", async () => {
    mocks.step = "SPACE_COMBAT";
    mocks.combat = true;
    const { rerender } = render(<TacticalActionWindow />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.tacticalNextStep).not.toHaveBeenCalled();
    expect(tacticalWindow()).toBeNull();

    const next = deferred();
    mocks.tacticalNextStep.mockImplementationOnce(() => next.promise);
    mocks.combat = false;
    rerender(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    expect(within(tacticalWindow()!).queryByRole("button", { name: "Next step" })).toBeNull();
    await act(async () => {
      mocks.step = "INVASION";
      next.resolve();
      await Promise.resolve();
    });
  });

  it("shows the manual Next step button again when the auto advance rejects", async () => {
    mocks.moved = true;
    mocks.tacticalNextStep.mockRejectedValueOnce(new Error("422"));
    render(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    await waitFor(() => {
      expect(within(tacticalWindow()!).getByRole("button", { name: "Next step" })).toBeEnabled();
    });
    fireEvent.click(within(tacticalWindow()!).getByRole("button", { name: "Next step" }));
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(2));
  });

  it("shows the manual Next step button again when the advance resolved but the step did not change", async () => {
    mocks.moved = true;
    render(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    await waitFor(() => {
      expect(within(tacticalWindow()!).getByRole("button", { name: "Next step" })).toBeEnabled();
    });
    // No automatic retry loop: still one automatic call.
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10));
    });
    expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1);
  });

  it("does not strand the step when a window opens and closes on the same step", async () => {
    mocks.moved = true;
    const { rerender } = render(<TacticalActionWindow />);
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(1));
    await waitFor(() => {
      expect(within(tacticalWindow()!).getByRole("button", { name: "Next step" })).toBeEnabled();
    });

    // The backend kept the step because a CAPACITY window opened.
    mocks.pendingWindow = { windowType: "CAPACITY" };
    rerender(<TacticalActionWindow />);
    await waitFor(() => {
      expect(within(tacticalWindow()!).getByRole("button", { name: "Next step" })).toBeDisabled();
    });

    // The window closed: the manual fallback is still there (no dead end).
    mocks.pendingWindow = null;
    rerender(<TacticalActionWindow />);
    await waitFor(() => {
      expect(within(tacticalWindow()!).getByRole("button", { name: "Next step" })).toBeEnabled();
    });
    fireEvent.click(within(tacticalWindow()!).getByRole("button", { name: "Next step" }));
    await waitFor(() => expect(mocks.tacticalNextStep).toHaveBeenCalledTimes(2));
  });

  it("never auto-advances for another player's seat", async () => {
    mocks.moved = true;
    mocks.deskColor = "blue";
    render(<TacticalActionWindow />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(tacticalWindow()).toBeNull();
    expect(mocks.tacticalNextStep).not.toHaveBeenCalled();
  });

  it("stays in view while the viewer has Space Cannon hits to assign", () => {
    mocks.step = "SPACE_CANNON";
    mocks.pending = { target: "sol" };
    render(<TacticalActionWindow />);
    act(() => setTableView("areas"));
    expect(tacticalWindow()).toBeInTheDocument();
    expect(tacticalWindow()).not.toHaveAttribute("data-chrome");
    expect(tacticalWindow()).toHaveAttribute("data-needs-viewer");
  });
});

