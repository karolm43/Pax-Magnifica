import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setTableView } from "@/domains/navigation/tableNav";
import { useAppStore } from "@/state/appStore";
import { TacticalActionWindow } from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow";
import { setTacticalSlot } from "@/domains/game-shell/components/TacticalActionWindow/useTacticalRun";
import { ProductionOverlay } from "./ProductionOverlay";
import type { ProductionBody, ProductionUnit } from "./useProduction";

/*
 * T-0641 attempt 2 + T-0877 - combined-seat tests (the T-0640 gap): mount the action panel
 * (TacticalActionWindow, docked in the right column as on the desktop) and the production host
 * (ProductionOverlay) together:
 * (a) grant owner B during A's PRODUCTION: A's panel waits; the backend refuses to end or
 *     leave the action while a foreign grant is open (`src/core/tactical.py:296`), so A has no
 *     finish/End action now control; B sees the single production scene.
 * (b) own grant during own PRODUCTION: served once, in the scene (the docked panel's production
 *     step steps aside, `inScene`); no second body in the panel.
 * (c) host without a seat paying a foreign grant during PRODUCTION: pays inside the same scene,
 *     no second body.
 */

const mocks = vi.hoisted(() => ({
  state: {} as Record<string, unknown>,
  view: null as unknown as ProductionBody,
  players: [
    { faction: "sol", color: "red", discordId: "p1" },
    { faction: "hacan", color: "blue", discordId: "p2" },
    { faction: "letnev", color: "green", discordId: "p3" },
  ],
  me: {
    network: true,
    player_id: "p1",
    host: false,
    spectator: false,
  } as {
    network: boolean;
    player_id: string | null;
    host: boolean;
    spectator?: boolean;
  },
  desk: { color: "red", discordId: "p1", faction: "sol" } as
    | { color: string; discordId: string; faction: string }
    | undefined,
  produce: vi.fn(async (..._args: unknown[]) => {}),
  next: vi.fn(async (..._args: unknown[]) => {}),
  endTactical: vi.fn(async (..._args: unknown[]) => {}),
  skip: vi.fn(async (..._args: unknown[]) => {}),
  invalidate: vi.fn(async () => {}),
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g1" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: mocks.invalidate }),
  // TacticalActionWindow reads the invasion view (simple-invasion panel, T-0857).
  useQuery: () => ({ data: null }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.state }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({
    produce: mocks.produce,
    tacticalNextStep: mocks.next,
    endTactical: mocks.endTactical,
    battleStart: vi.fn(async () => {}),
    undoMove: vi.fn(async () => {}),
  }),
  useMoveRange: () => ({
    data: { active: null, sources: {} },
    isFetching: false,
  }),
  useSpaceCannon: () => ({ data: null }),
}));
vi.mock("@/domains/movement/useFlightPlan", () => ({
  useFlightPlan: () => ({
    ships: 0,
    cargo: 0,
    systems: 0,
    blocker: null,
    fly: vi.fn(async () => {}),
    discard: vi.fn(),
  }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ tiles: {}, playerData: mocks.players }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: mocks.me }),
  useCanActAs: () => (playerId: string | null | undefined) => {
    if (!mocks.me.network) return true;
    if (mocks.me.host && !mocks.me.player_id) return true;
    return !!playerId && mocks.me.player_id === playerId;
  },
}));
vi.mock("@/domains/network/useIsSpectator", () => ({
  useIsSpectator: () => mocks.me.spectator === true,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mocks.desk,
}));
vi.mock("@/domains/game-shell/components/MovementStepPanel", () => ({
  MovementStepPanel: () => null,
}));
vi.mock("@/domains/game-shell/components/SpaceCannonStepPanel", () => ({
  SpaceCannonStepPanel: () => null,
}));
vi.mock("@/domains/invasion/InvasionPanelBody", () => ({
  InvasionPanelBody: () => null,
}));
vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => (key: string) => ({
    name: key === "hacan" ? "Hacan" : "Sol",
    colorAlias: key === "hacan" ? "blue" : "red",
    rgb: key === "hacan" ? "0 0 255" : "255 0 0",
  }),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/domains/map/components/FleetPoolWarning", () => ({ FleetPoolWarning: () => null }));
vi.mock("@/domains/offers/CommoditiesSwitch", () => ({ CommoditiesSwitch: () => null }));
vi.mock("@/shared/ui/AutoButton/AutoButton", () => ({
  AutoButton: ({ onClick }: { onClick?: () => void }) => (
    <button type="button" onClick={onClick}>
      Auto
    </button>
  ),
}));
vi.mock("@/shared/ui/Unit", () => ({ Unit: () => null }));
vi.mock("@/domains/player/components/PlanetCard", () => ({
  PlanetCard: ({
    planetId,
    picked,
    onPick,
  }: {
    planetId: string;
    picked?: boolean;
    onPick?: () => void;
  }) => (
    <button
      type="button"
      aria-label={`Planet ${planetId}`}
      aria-pressed={picked === true}
      onClick={onPick}
    >
      {planetId}
    </button>
  ),
}));
vi.mock("./TradeConvoysPrompt", () => ({ TradeConvoysPrompt: () => null }));
vi.mock("./IntegratedEconomy", () => ({ IntegratedEconomySection: () => null }));

vi.mock("./useProduction", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./useProduction")>();
  return {
    ...actual,
    useProductionView: () => ({ data: mocks.view }),
    skipProductionGrant: () => mocks.skip(),
  };
});

const unit = (over: Partial<ProductionUnit> = {}): ProductionUnit => ({
  baseType: "carrier",
  asyncId: "cv",
  name: "Carrier",
  cost: 2,
  unitsPerCost: 1,
  placement: "space",
  reinforcements: 4,
  onBoard: 0,
  ...over,
});

const makeView = (over: Partial<ProductionBody> = {}): ProductionBody => ({
  active: true,
  grant: null,
  position: "101",
  playerId: "p1",
  faction: "sol",
  limit: 3,
  used: 0,
  remaining: 3,
  usedByType: {},
  blockaded: false,
  producers: [
    {
      zone: "space",
      baseType: "spacedock",
      asyncId: "sd",
      kind: "unit",
      name: "Space Dock",
      count: 1,
      value: 3,
      perUnit: 3,
      forbids: [],
    },
  ],
  groundZones: [],
  planets: [
    {
      planet: "jord",
      name: "Jord",
      position: "101",
      resources: 4,
      influence: 2,
      payValue: 4,
      planetType: "cultural",
      exhausted: false,
      inActiveSystem: true,
    },
  ],
  tradeGoods: 0,
  units: [unit()],
  ...over,
});

const baseState = (over: Record<string, unknown> = {}) => ({
  activeSystem: "101",
  activeTurnPlayer: "red",
  activePlayer: "red",
  speaker: "red",
  tacticalStep: "PRODUCTION",
  tacticalMoved: false,
  activeCombat: null,
  activeInvasion: null,
  invasionResolved: false,
  reactionPause: null,
  heldPlay: null,
  pendingOffers: [],
  pendingWindow: null,
  activeExploration: null,
  productionGrant: null,
  ...over,
});

/** The right column the docked desktop panel lives in (T-0867/T-0877). */
let column: HTMLElement;
const dockedPanel = () => column.querySelector<HTMLElement>("[data-docked]");
const productionScene = () => screen.queryByRole("dialog", { name: /Production in/ });
const both = () => (
  <>
    <TacticalActionWindow docked />
    <ProductionOverlay />
  </>
);

beforeEach(() => {
  act(() => setTableView("board"));
  column = document.body.appendChild(document.createElement("div"));
  act(() => setTacticalSlot(column));
  mocks.state = baseState();
  mocks.view = makeView();
  mocks.me = { network: true, player_id: "p1", host: false, spectator: false };
  mocks.desk = { color: "red", discordId: "p1", faction: "sol" };
  useAppStore.setState({ productionHidden: true });
  vi.clearAllMocks();
});
afterEach(() => {
  act(() => setTacticalSlot(null));
  column.remove();
  act(() => setTableView("board"));
});

describe("production panel + grant host together (network seats)", () => {
  it("(a) grant owner B during A's PRODUCTION: A's panel waits without finish/End action now; B gets the single grant frame", async () => {
    mocks.state = baseState({
      productionGrant: { source: "Freelancers", system: "101" },
    });
    mocks.view = makeView({
      playerId: "p2",
      faction: "hacan",
      grant: { source: "Freelancers", units: 1, influenceAsResources: true },
      limit: 1,
      remaining: 1,
    });

    // A (turn player): the panel owns the PRODUCTION step; the view belongs to B, so it waits.
    // Ending/leaving the action is illegal while a foreign grant is open (backend:
    // src/core/tactical.py:296 in _check_can_leave, called by end_action/next_step).
    mocks.me = { network: true, player_id: "p1", host: false, spectator: false };
    mocks.desk = { color: "red", discordId: "p1", faction: "sol" };
    const { rerender } = render(both());
    const panel = dockedPanel();
    expect(panel).toBeInTheDocument();
    expect(within(panel!).getByText("Waiting for the producing player…")).toBeInTheDocument();
    expect(within(panel!).queryByRole("button", { name: "End action now" })).toBeNull();
    expect(within(panel!).queryByRole("button", { name: "Finish action" })).toBeNull();
    expect(productionScene()).toBeNull();

    // B (grant owner, not the turn player): sees only the production scene, no docked panel.
    mocks.me = { network: true, player_id: "p2", host: false, spectator: false };
    mocks.desk = { color: "blue", discordId: "p2", faction: "hacan" };
    rerender(both());
    const grant = await screen.findByRole("dialog", { name: /Production in/ });
    expect(dockedPanel()).toBeNull();
    expect(
      within(grant).getAllByRole("button", { name: /^(Skip production|Produce \d+ for)/ }),
    ).toHaveLength(1);
    expect(within(grant).getByRole("button", { name: "Skip production" })).toBeEnabled();
  });

  it("(b) own grant during own PRODUCTION is served once, in the scene (the docked panel steps aside)", async () => {
    mocks.state = baseState({
      productionGrant: { source: "Freelancers", system: "101" },
    });
    mocks.view = makeView({
      playerId: "p1",
      faction: "sol",
      grant: { source: "Freelancers", units: 1, influenceAsResources: true },
      limit: 1,
      remaining: 1,
    });
    mocks.me = { network: true, player_id: "p1", host: false, spectator: false };
    mocks.desk = { color: "red", discordId: "p1", faction: "sol" };
    render(both());
    const scene = await screen.findByRole("dialog", { name: /Production in/ });
    // The docked panel is there, but the production body is not in it (inScene): one body total.
    const panel = dockedPanel();
    expect(panel).toBeInTheDocument();
    expect(within(panel!).queryByRole("button", { name: /^(Skip production|Produce \d+ for)/ })).toBeNull();
    expect(screen.getAllByRole("dialog", { name: /Production in/ })).toHaveLength(1);
    expect(
      within(scene).getAllByRole("button", { name: /^(Skip production|Produce \d+ for)/ }),
    ).toHaveLength(1);
    expect(within(scene).getByRole("button", { name: "Skip production" })).toBeEnabled();
    expect(within(scene).getByText(/Granted production/)).toBeInTheDocument();
  });

  it("(c) host without a seat pays a foreign grant inside the scene during PRODUCTION, no second body", async () => {
    mocks.state = baseState({
      productionGrant: { source: "Freelancers", system: "101" },
    });
    mocks.view = makeView({
      playerId: "p2",
      faction: "hacan",
      grant: { source: "Freelancers", units: 1, influenceAsResources: true },
      limit: 1,
      remaining: 1,
    });
    mocks.me = { network: true, player_id: null, host: true, spectator: false };
    // useDeskPlayer falls back to the turn player's seat for a seatless host.
    mocks.desk = { color: "red", discordId: "p1", faction: "sol" };
    render(both());
    const scene = await screen.findByRole("dialog", { name: /Production in/ });
    const panel = dockedPanel();
    expect(panel).toBeInTheDocument();
    expect(within(panel!).queryByRole("button", { name: "More Carrier" })).toBeNull();
    expect(screen.getAllByRole("dialog", { name: /Production in/ })).toHaveLength(1);

    fireEvent.click(within(scene).getByRole("button", { name: "More Carrier" }));
    fireEvent.click(within(scene).getByRole("button", { name: /^Produce 1 for 2$/ }));
    await waitFor(() => expect(mocks.produce).toHaveBeenCalledTimes(1));
    expect(mocks.produce).toHaveBeenCalledWith(
      "hacan",
      [{ baseType: "carrier", count: 1, zone: "space", sources: [] }],
      { planets: ["jord"], tradeGoods: 0, commoditiesAsTradeGoods: false },
      false,
      {},
      false,
      false,
      [],
    );
    expect(mocks.next).not.toHaveBeenCalled();
    expect(mocks.skip).not.toHaveBeenCalled();
  });
});
