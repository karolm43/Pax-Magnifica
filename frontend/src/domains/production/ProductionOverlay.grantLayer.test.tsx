import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { selectTopPayment, usePaymentBridgeStore } from "@/state/paymentBridge";
import { AppModal, useFloatingStack } from "@/shared/ui/AppModal";
import frameStyles from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css";
import type { ProductionBody } from "./useProduction";
import overlayStyles from "./ProductionOverlay.module.css";

/*
 * T-0641: a production granted by a card/ability runs in the same action-panel frame as the
 * tactical PRODUCTION step, at the same anchor. The grant frame carries `data-grant-window`
 * (--z-grant-window 3180); the battle is a FullscreenWindow in #ds-portal-root (3500) and stays
 * mounted and visible above it (T-0569 re-check), so this panel never covers the battle. Tactical
 * production lives inside TacticalActionWindow, so this host stays out of its way while the
 * action panel owns the step. Only the producing seat sees it - foreign grants (another player's
 * turn) show on the grant owner's client, not on the turn player's or Speaker's.
 */

const mocks = vi.hoisted(() => {
  const players = [
    { faction: "sol", color: "red", discordId: "p1" },
    { faction: "hacan", color: "blue", discordId: "p2" },
    { faction: "letnev", color: "green", discordId: "p3" },
  ];
  return {
    state: {} as Record<string, unknown>,
    view: null as unknown as ProductionBody,
    players,
    me: {
      network: true,
      player_id: "p1",
      host: false,
      spectator: false,
    } as {
      network: boolean;
      player_id: string | null;
      host: boolean | null;
      spectator?: boolean;
    },
    desk: { color: "red", discordId: "p1", faction: "sol" } as
      | { color: string; discordId: string; faction: string }
      | undefined,
  };
});

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g1" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn(async () => {}) }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.state }),
}));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ produce: vi.fn(async () => {}), tacticalNextStep: vi.fn(async () => {}) }),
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
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", colorAlias: "blue", rgb: "0 0 255" }),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/domains/map/components/FleetPoolWarning", () => ({ FleetPoolWarning: () => null }));
vi.mock("@/domains/offers/CommoditiesSwitch", () => ({ CommoditiesSwitch: () => null }));
vi.mock("@/shared/ui/AutoButton/AutoButton", () => ({ AutoButton: () => null }));
vi.mock("@/shared/ui/Unit", () => ({ Unit: () => null }));
vi.mock("@/domains/player/components/PlanetCard", () => ({ PlanetCard: () => null }));
vi.mock("./TradeConvoysPrompt", () => ({ TradeConvoysPrompt: () => null }));
vi.mock("./IntegratedEconomy", () => ({ IntegratedEconomySection: () => null }));

vi.mock("./useProduction", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./useProduction")>();
  return {
    ...actual,
    useProductionView: () => ({ data: mocks.view }),
    skipProductionGrant: vi.fn(),
  };
});

const { ProductionOverlay } = await import("./ProductionOverlay");

const makeView = (over: Partial<ProductionBody> = {}): ProductionBody => ({
  active: true,
  grant: { source: "Crimson Subatomic Splicer", units: 2, influenceAsResources: false },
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
  ...over,
});

const baseState = (over: Record<string, unknown> = {}) => ({
  productionGrant: { source: "Crimson Subatomic Splicer", system: "101" },
  tacticalStep: "COMBAT_ASSIGN_HITS",
  activeSystem: "101",
  activeTurnPlayer: "red",
  activePlayer: "red",
  activeCombat: { kind: "space" },
  ...over,
});

const productionFrame = () =>
  screen.queryByRole("complementary", { name: /Production in/ });

beforeEach(() => {
  usePaymentBridgeStore.setState({ stack: [] });
  mocks.state = baseState();
  mocks.view = makeView();
  mocks.me = { network: true, player_id: "p1", host: false, spectator: false };
  mocks.desk = { color: "red", discordId: "p1", faction: "sol" };
  useAppStore.setState({ productionHidden: true });
});
afterEach(() => {
  act(() => useFloatingStack.setState({ order: [] }));
});

describe("granted production in the action panel frame (T-0641)", () => {
  it("mounts the same frame alongside a battle dialog without replacing it for the grant owner", async () => {
    const { container } = render(
      <>
        <div role="dialog" aria-label="Battle" />
        <ProductionOverlay />
      </>,
    );
    const production = await screen.findByRole("complementary", { name: /Production in/ });
    // The grant layer token (--z-grant-window in zIndexVariables.css); the battle lives in
    // #ds-portal-root (3500) above it, so production never covers the battle (T-0569 re-check).
    expect(production).toHaveAttribute("data-grant-window");
    expect(production).toHaveAttribute("data-production");
    // The same action-panel frame component (one .window class, same anchor rules).
    expect(production.className.split(" ")).toContain(frameStyles.window);
    expect(production.className.split(" ")).toContain(overlayStyles.overlay);
    // The battle window is still mounted underneath - not replaced by production.
    expect(document.querySelector('[role="dialog"][aria-label="Battle"]')).not.toBeNull();
    // ...and the production frame is the last mounted surface.
    expect(container.lastElementChild).toBe(production);
  });

  it("stays out of the tactical PRODUCTION step: the action panel owns it", async () => {
    mocks.state = baseState({
      productionGrant: null,
      tacticalStep: "PRODUCTION",
      activeSystem: "101",
    });
    render(<ProductionOverlay />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(productionFrame()).toBeNull();
  });

  it("stays out of the action panel's way during a tactical production even with a grant open", async () => {
    mocks.state = baseState({
      tacticalStep: "PRODUCTION",
      activeSystem: "101",
      activeCombat: null,
    });
    render(<ProductionOverlay />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(productionFrame()).toBeNull();
  });

  it("hides to the pill tray: Hide -> Open production, and the pill is the only way back", async () => {
    render(
      <>
        <div role="dialog" aria-label="Battle" />
        <ProductionOverlay />
      </>,
    );
    await screen.findByRole("complementary", { name: /Production in/ });
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    const pill = await screen.findByRole("button", { name: "Open production" });
    // Nothing else reopens production during a combat step - the pill must stay on top: it
    // lives in the pill tray, whose layer (--z-minimized-pill) is above the battle window
    // (order guarded by styles/zIndexVariables.test.ts).
    expect(screen.getByRole("group", { name: "Minimized windows" })).toContainElement(pill);
    expect(productionFrame()).toBeNull();
    expect(document.querySelector('[role="dialog"][aria-label="Battle"]')).not.toBeNull();
  });

  it("marks its visible frame as the covering window and drops the marker when hidden (T-0569)", async () => {
    render(<ProductionOverlay />);
    const frame = await screen.findByRole("complementary", { name: /Production in/ });
    expect(frame).toHaveAttribute("data-covering-window");
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    await screen.findByRole("button", { name: "Open production" });
    expect(document.querySelector("[data-covering-window]")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Open production" }));
    expect(await screen.findByRole("complementary", { name: /Production in/ })).toHaveAttribute(
      "data-covering-window",
    );
  });

  it("shares the pill tray with a minimized window (T-0457)", async () => {
    render(
      <>
        <AppModal floating opened minimizable onClose={() => undefined} title="Fleet pool exceeded">
          pool
        </AppModal>
        <ProductionOverlay />
      </>,
    );
    const fleet = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    fireEvent.click(within(fleet).getByRole("button", { name: "Minimize to see the board" }));
    await screen.findByRole("complementary", { name: /Production in/ });
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    const production = await screen.findByRole("button", { name: "Open production" });
    const tray = screen.getByRole("group", { name: "Minimized windows" });
    // One row: both pills are visible side by side, neither covers the other.
    expect(tray).toContainElement(production);
    expect(within(tray).getByRole("button", { name: "Fleet pool exceeded" })).toBeInTheDocument();
    expect(screen.getAllByRole("group", { name: "Minimized windows" })).toHaveLength(1);
  });

  it("does not show the grant frame to a player who cannot act for it", async () => {
    mocks.me = { network: true, player_id: "p3", host: false, spectator: false };
    mocks.desk = { color: "green", discordId: "p3", faction: "letnev" };
    render(<ProductionOverlay />);
    await waitFor(() => expect(productionFrame()).toBeNull());
    expect(screen.queryByRole("button", { name: "Open production" })).toBeNull();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  it("registers the grant payment for the grant owner seat and clears it on unmount", async () => {
    const { unmount } = render(<ProductionOverlay />);
    await screen.findByRole("complementary", { name: /Production in/ });
    expect(selectTopPayment(usePaymentBridgeStore.getState())).not.toBeNull();
    unmount();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });
});

describe("granted production network seats", () => {
  it("a foreign production grant shows only on the grant owner's seat", async () => {
    // Another player's production (the free grant targets p2) while p1 is the turn player:
    // production belongs to p2's seat.
    mocks.view = makeView({ playerId: "p2", faction: "hacan" });
    mocks.state = baseState({
      tacticalStep: "ACTION",
      activeCombat: null,
      activeTurnPlayer: "red",
      activePlayer: "red",
    });
    // p2 (not the turn player) sees the granted production frame.
    mocks.me = { network: true, player_id: "p2", host: false, spectator: false };
    mocks.desk = { color: "blue", discordId: "p2", faction: "hacan" };
    const { rerender } = render(<ProductionOverlay />);
    expect(await screen.findByRole("complementary", { name: /Production in/ })).toBeVisible();

    // The turn player (p1) does not get the grant frame - it is not their production.
    mocks.me = { network: true, player_id: "p1", host: false, spectator: false };
    mocks.desk = { color: "red", discordId: "p1", faction: "sol" };
    rerender(<ProductionOverlay />);
    await waitFor(() => expect(productionFrame()).toBeNull());

    // The Speaker (p3) has no production control for another player's grant either.
    mocks.me = { network: true, player_id: "p3", host: false, spectator: false };
    mocks.desk = { color: "green", discordId: "p3", faction: "letnev" };
    rerender(<ProductionOverlay />);
    await waitFor(() => expect(productionFrame()).toBeNull());
  });

  it("a spectator sees nothing even when the grant belongs to the turn seat", async () => {
    mocks.me = { network: true, player_id: null, host: true, spectator: true };
    mocks.desk = undefined;
    render(<ProductionOverlay />);
    await waitFor(() => expect(productionFrame()).toBeNull());
    expect(screen.queryByRole("button", { name: "Open production" })).toBeNull();
  });
});
