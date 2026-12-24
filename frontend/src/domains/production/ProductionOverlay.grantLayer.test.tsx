import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { selectTopPayment, usePaymentBridgeStore } from "@/state/paymentBridge";
import { AppModal, useFloatingStack } from "@/shared/ui/AppModal";
import frameStyles from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css";
import type { ProductionBody } from "./useProduction";
import overlayStyles from "./ProductionOverlay.module.css";

/*
 * T-0641 + T-0877: production - tactical or granted by a card/ability - is one large scene
 * (`role="dialog"`, `data-grant-window` on --z-grant-window), the same body in both cases. It
 * stays below the battle scene layer and keeps the hand (`data-keeps-hand`), so a grant during
 * combat never covers the battle (T-0569 re-check) and the hand pays for the order. Hide steps
 * aside to the shared pill tray and back. Only the producing seat sees it - foreign grants
 * (another player's turn) show on the grant owner's client, not on the turn player's or Speaker's.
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
vi.mock("./IntegratedEconomy", () => ({
  // Stand-in for the map pick: flips the scene's picking flag the way the real section does
  // when its map destination pick starts/ends (buttons only in the scene, which passes onMapPick).
  IntegratedEconomySection: ({ onMapPick }: { onMapPick?: (picking: boolean) => void }) =>
    onMapPick ? (
      <>
        <button type="button" onClick={() => onMapPick(true)}>
          Mock map pick
        </button>
        <button type="button" onClick={() => onMapPick(false)}>
          Mock map pick done
        </button>
      </>
    ) : null,
}));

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

const productionScene = () => screen.queryByRole("dialog", { name: /Production in/ });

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

describe("granted production as the large scene (T-0641, T-0877)", () => {
  it("mounts the scene alongside a battle dialog without replacing it for the grant owner", async () => {
    const { container } = render(
      <>
        <div role="dialog" aria-label="Battle" />
        <ProductionOverlay />
      </>,
    );
    const production = await screen.findByRole("dialog", { name: /Production in/ });
    // The grant layer token (--z-grant-window 2950 in zIndexVariables.css, in #root); the battle
    // is a hand-keeping FullscreenWindow in #ds-scene-portal-root (--z-scene-portal 3000) above
    // it, so production never covers the battle (T-0569 re-check).
    expect(production).toHaveAttribute("data-grant-window");
    expect(production).toHaveAttribute("data-production");
    expect(production).toHaveAttribute("data-covering-window");
    // The hand stays usable over the scene to pay for the order (one hand everywhere, T-0877).
    expect(production).toHaveAttribute("data-keeps-hand");
    expect(production.className.split(" ")).toContain(overlayStyles.overlay);
    expect(production.className.split(" ")).toContain(overlayStyles.scene);
    expect(production.className.split(" ")).not.toContain(frameStyles.window);
    // The battle window is still mounted underneath - not replaced by production.
    expect(document.querySelector('[role="dialog"][aria-label="Battle"]')).not.toBeNull();
    // ...and the production scene is the last mounted surface.
    expect(container.lastElementChild).toBe(production);
  });

  it("opens as the same large scene for the tactical PRODUCTION step (no grant)", async () => {
    mocks.state = baseState({
      productionGrant: null,
      tacticalStep: "PRODUCTION",
      activeSystem: "101",
      activeCombat: null,
    });
    mocks.view = makeView({ grant: null });
    render(<ProductionOverlay />);
    const scene = await screen.findByRole("dialog", { name: /Production in/ });
    expect(scene).toHaveAttribute("data-keeps-hand");
    // One finish control in the one body (nothing queued in a tactical step: "End action").
    expect(
      within(scene).getAllByRole("button", { name: /^(Skip production|Produce \d+ for|End action$)/ }),
    ).toHaveLength(1);
    expect(within(scene).getByRole("button", { name: "End action" })).toBeEnabled();
  });

  it("shows exactly one production scene when a grant is open during the tactical PRODUCTION step", async () => {
    mocks.state = baseState({
      tacticalStep: "PRODUCTION",
      activeSystem: "101",
      activeCombat: null,
    });
    render(<ProductionOverlay />);
    await screen.findByRole("dialog", { name: /Production in/ });
    expect(screen.getAllByRole("dialog", { name: /Production in/ })).toHaveLength(1);
    expect(
      screen.getAllByRole("button", { name: /^(Skip production|Produce \d+ for)/ }),
    ).toHaveLength(1);
  });

  it("hides to the pill tray: Hide -> Open production, and the pill is the only way back", async () => {
    render(
      <>
        <div role="dialog" aria-label="Battle" />
        <ProductionOverlay />
      </>,
    );
    await screen.findByRole("dialog", { name: /Production in/ });
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    const pill = await screen.findByRole("button", { name: "Open production" });
    // Nothing else reopens production during a combat step - the pill must stay on top: it
    // lives in the pill tray, whose layer (--z-minimized-pill) is above the battle window
    // (order guarded by styles/zIndexVariables.test.ts).
    expect(screen.getByRole("group", { name: "Minimized windows" })).toContainElement(pill);
    expect(productionScene()).toBeNull();
    expect(document.querySelector('[role="dialog"][aria-label="Battle"]')).not.toBeNull();
  });

  it("marks its visible frame as the covering window and drops the marker when hidden (T-0569)", async () => {
    render(<ProductionOverlay />);
    const frame = await screen.findByRole("dialog", { name: /Production in/ });
    expect(frame).toHaveAttribute("data-covering-window");
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    await screen.findByRole("button", { name: "Open production" });
    expect(document.querySelector("[data-covering-window]")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Open production" }));
    expect(await screen.findByRole("dialog", { name: /Production in/ })).toHaveAttribute(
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
    await screen.findByRole("dialog", { name: /Production in/ });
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
    await waitFor(() => expect(productionScene()).toBeNull());
    expect(screen.queryByRole("button", { name: "Open production" })).toBeNull();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  it("registers the grant payment for the grant owner seat and clears it on unmount", async () => {
    const { unmount } = render(<ProductionOverlay />);
    await screen.findByRole("dialog", { name: /Production in/ });
    expect(selectTopPayment(usePaymentBridgeStore.getState())).not.toBeNull();
    unmount();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  const jordView = () =>
    makeView({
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
      units: [
        {
          baseType: "carrier",
          asyncId: "cv",
          name: "Carrier",
          cost: 2,
          unitsPerCost: 1,
          placement: "space",
          reinforcements: 4,
          onBoard: 0,
        },
      ],
    });
  const topPicked = () => selectTopPayment(usePaymentBridgeStore.getState())?.picked;

  it("while hidden registers no payment (the hand pays nothing); reopening brings the queue, picked planets and entry back", async () => {
    mocks.view = jordView();
    render(<ProductionOverlay />);
    const scene = await screen.findByRole("dialog", { name: /Production in/ });
    // Pick Jord the way the hand dock does - through the bridge toggle - then queue a unit.
    act(() => selectTopPayment(usePaymentBridgeStore.getState())?.toggle("jord"));
    await waitFor(() => expect(topPicked()).toEqual(["jord"]));
    fireEvent.click(within(scene).getByRole("button", { name: "More Carrier" }));
    expect(within(scene).getByRole("button", { name: /^Produce 1 for 2$/ })).toBeInTheDocument();

    fireEvent.click(within(scene).getByRole("button", { name: "Hide" }));
    await screen.findByRole("button", { name: "Open production" });
    // Away: no entry, so the hand dock's payment is gone (its tab switch unwinds - the dock's
    // own tests) and a planet click there toggles nothing.
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
    expect(productionScene()).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Open production" }));
    const back = await screen.findByRole("dialog", { name: /Production in/ });
    expect(topPicked()).toEqual(["jord"]);
    expect(within(back).getByRole("button", { name: /^Produce 1 for 2$/ })).toBeInTheDocument();

    act(() => selectTopPayment(usePaymentBridgeStore.getState())?.toggle("jord"));
    await waitFor(() => expect(topPicked()).toEqual([]));
  });

  it("during an Integrated Economy map pick registers no payment; ending the pick brings it back", async () => {
    mocks.view = jordView();
    render(<ProductionOverlay />);
    const scene = await screen.findByRole("dialog", { name: /Production in/ });
    act(() => selectTopPayment(usePaymentBridgeStore.getState())?.toggle("jord"));
    await waitFor(() => expect(topPicked()).toEqual(["jord"]));

    fireEvent.click(within(scene).getByRole("button", { name: "Mock map pick" }));
    await waitFor(() => expect(productionScene()).toBeNull());
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();

    // The pick ends on the map (the stand-in flips the flag back); the hidden scene's buttons
    // are out of the a11y tree, so reach the stand-in's second button in the DOM.
    const done = Array.from(scene.querySelectorAll("button")).find(
      (b) => b.textContent === "Mock map pick done",
    );
    expect(done).toBeTruthy();
    fireEvent.click(done!);
    await screen.findByRole("dialog", { name: /Production in/ });
    expect(topPicked()).toEqual(["jord"]);
  });

  it("when another window hides production (AgendaOverlay), the pill does not take focus", async () => {
    render(<ProductionOverlay />);
    const scene = await screen.findByRole("dialog", { name: /Production in/ });
    const hide = within(scene).getByRole("button", { name: "Hide" });
    hide.focus();
    expect(hide).toHaveFocus();

    // The Council pill in AgendaOverlay hides production programmatically, not by pressing Hide.
    act(() => useAppStore.setState({ productionHidden: true }));
    const pill = await screen.findByRole("button", { name: "Open production" });
    expect(pill).not.toHaveFocus();
  });

  it("moves keyboard focus Hide -> pill -> scene, and back to the invoker when production ends", async () => {
    mocks.view = { ...makeView(), active: false } as unknown as ProductionBody;
    mocks.state = baseState({ productionGrant: null, tacticalStep: "ACTION", activeCombat: null });
    const tree = () => (
      <>
        <button type="button">Invoker</button>
        <ProductionOverlay />
      </>
    );
    const { rerender, unmount } = render(tree());
    const invoker = screen.getByRole("button", { name: "Invoker" });
    invoker.focus();
    expect(invoker).toHaveFocus();

    mocks.view = makeView();
    mocks.state = baseState();
    rerender(tree());
    const scene = await screen.findByRole("dialog", { name: /Production in/ });
    await waitFor(() => expect(scene).toHaveFocus());

    const hide = within(scene).getByRole("button", { name: "Hide" });
    hide.focus();
    fireEvent.click(hide);
    const pill = await screen.findByRole("button", { name: "Open production" });
    await waitFor(() => expect(pill).toHaveFocus());

    pill.focus();
    fireEvent.click(pill);
    await waitFor(() =>
      expect(screen.getByRole("dialog", { name: /Production in/ })).toHaveFocus(),
    );

    // Production ends: the scene unmounts while the invoker (in the panel) stays.
    mocks.view = { ...makeView(), active: false } as unknown as ProductionBody;
    mocks.state = baseState({ productionGrant: null, tacticalStep: "PRODUCTION", activeCombat: null });
    rerender(tree());
    await waitFor(() => expect(invoker).toHaveFocus());
    unmount();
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
    expect(await screen.findByRole("dialog", { name: /Production in/ })).toBeVisible();

    // The turn player (p1) does not get the grant frame - it is not their production.
    mocks.me = { network: true, player_id: "p1", host: false, spectator: false };
    mocks.desk = { color: "red", discordId: "p1", faction: "sol" };
    rerender(<ProductionOverlay />);
    await waitFor(() => expect(productionScene()).toBeNull());

    // The Speaker (p3) has no production control for another player's grant either.
    mocks.me = { network: true, player_id: "p3", host: false, spectator: false };
    mocks.desk = { color: "green", discordId: "p3", faction: "letnev" };
    rerender(<ProductionOverlay />);
    await waitFor(() => expect(productionScene()).toBeNull());
  });

  it("a spectator sees nothing even when the grant belongs to the turn seat", async () => {
    mocks.me = { network: true, player_id: null, host: true, spectator: true };
    mocks.desk = undefined;
    render(<ProductionOverlay />);
    await waitFor(() => expect(productionScene()).toBeNull());
    expect(screen.queryByRole("button", { name: "Open production" })).toBeNull();
  });
});
