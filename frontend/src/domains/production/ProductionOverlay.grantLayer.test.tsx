import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { AppModal, useFloatingStack } from "@/shared/ui/AppModal";
import type { ProductionBody } from "./useProduction";

/*
 * T-0440: a production granted during combat (Crimson Subatomic Splicer after a ship is
 * destroyed) must show its production window ON TOP of the battle window for the grant owner,
 * with the battle still mounted underneath. The window is the normal production dialog carrying
 * the `data-grant-window` layer hook (--z-grant-window in zIndexVariables.css); the normal
 * PRODUCTION step keeps the base --z-overlay-window.
 */

const state = vi.hoisted(() => ({ combat: true, canAct: true }));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g1" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn() }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () =>
    state.combat
      ? {
          data: {
            productionGrant: { source: "Crimson Subatomic Splicer" },
            tacticalStep: "COMBAT_ASSIGN_HITS",
            activeCombat: { kind: "space" },
          },
        }
      : { data: { productionGrant: null, tacticalStep: "PRODUCTION" } },
}));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ produce: vi.fn(), tacticalNextStep: vi.fn() }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ tiles: {}, playerData: [] }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useCanActAs: () => () => state.canAct,
}));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", colorAlias: "blue", rgb: "0 0 255" }),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/domains/map/components/FleetPoolWarning", () => ({ FleetPoolWarning: () => null }));
vi.mock("@/domains/offers/CommoditiesSwitch", () => ({ CommoditiesSwitch: () => null }));
vi.mock("@/shared/ui/AutoButton/AutoButton", () => ({ AutoButton: () => null }));
vi.mock("./TradeConvoysPrompt", () => ({ TradeConvoysPrompt: () => null }));
vi.mock("./IntegratedEconomy", () => ({ IntegratedEconomySection: () => null }));

vi.mock("./useProduction", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./useProduction")>();
  return {
    ...actual,
    useProductionView: () => ({
      data: {
        active: true,
        grant: state.combat
          ? { source: "Crimson Subatomic Splicer", units: 2, influenceAsResources: false }
          : null,
        position: "000",
        playerId: "p1",
        faction: null,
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
      } satisfies ProductionBody,
    }),
    skipProductionGrant: vi.fn(),
  };
});

const { ProductionOverlay } = await import("./ProductionOverlay");

beforeEach(() => {
  state.combat = true;
  state.canAct = true;
  useAppStore.setState({ productionHidden: true });
});
afterEach(() => {
  act(() => useFloatingStack.setState({ order: [] }));
});

describe("production granted by a card", () => {
  it("shows the production dialog above a mounted battle dialog for the grant owner", async () => {
    render(
      <>
        <div role="dialog" aria-label="Battle" />
        <ProductionOverlay />
      </>,
    );
    const production = await screen.findByRole("dialog", { name: /Production in/ });
    // The layer hook that puts it over the battle (--z-grant-window in zIndexVariables.css).
    expect(production).toHaveAttribute("data-grant-window");
    // The battle window is still mounted underneath - not replaced by the production window.
    // (It is inert and hidden from the accessibility tree while the modal production window is
    // open, so it is checked in the DOM rather than by role.)
    expect(document.querySelector('[role="dialog"][aria-label="Battle"]')).not.toBeNull();
    // ...and the production window is the topmost dialog in DOM order.
    const dialogs = document.querySelectorAll('[role="dialog"]');
    expect(dialogs.item(dialogs.length - 1)).toBe(production);
  });

  it("keeps the normal PRODUCTION step on the base overlay layer", async () => {
    state.combat = false;
    useAppStore.setState({ productionHidden: false });
    render(<ProductionOverlay />);
    const production = await screen.findByRole("dialog", { name: /Production in/ });
    expect(production).not.toHaveAttribute("data-grant-window");
  });

  it("keeps the hidden-grant reopen pill above the battle too", async () => {
    render(<ProductionOverlay />);
    await screen.findByRole("dialog", { name: /Production in/ });
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    const pill = await screen.findByRole("button", { name: "Open production" });
    // Nothing else reopens production during a combat step - the pill must stay on top: it
    // lives in the pill tray, whose layer (--z-minimized-pill) is above the battle window
    // (order guarded by styles/zIndexVariables.test.ts).
    expect(screen.getByRole("group", { name: "Minimized windows" })).toContainElement(pill);
    expect(screen.queryByRole("dialog", { name: /Production in/ })).toBeNull();
  });

  it("the Open production pill shares the pill tray with a minimized window (T-0457)", async () => {
    state.combat = false;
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
    const production = await screen.findByRole("button", { name: "Open production" });
    const tray = screen.getByRole("group", { name: "Minimized windows" });
    // One row: both pills are visible side by side, neither covers the other.
    expect(tray).toContainElement(production);
    expect(within(tray).getByRole("button", { name: "Fleet pool exceeded" })).toBeInTheDocument();
    expect(screen.getAllByRole("group", { name: "Minimized windows" })).toHaveLength(1);
  });

  it("does not show the grant window to a player who cannot act for it", async () => {
    state.canAct = false;
    render(<ProductionOverlay />);
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: /Production in/ })).toBeNull(),
    );
    expect(screen.queryByRole("button", { name: "Open production" })).toBeNull();
  });
});
