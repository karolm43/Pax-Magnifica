import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProductionPanelBody, TacticalProductionStep } from "./ProductionPanelBody";
import type { ProductionBody, ProductionUnit } from "./useProduction";
import { selectTopPayment, usePaymentBridgeStore } from "@/state/paymentBridge";

const mocks = vi.hoisted(() => ({
  view: null as unknown as ProductionBody,
  state: { tacticalStep: "PRODUCTION", activeSystem: "101" } as Record<string, unknown>,
  canAct: (_id: string | null | undefined): boolean => true,
  produce: vi.fn(async (..._args: unknown[]) => {}),
  next: vi.fn(async (..._args: unknown[]) => {}),
  skip: vi.fn(async (..._args: unknown[]) => {}),
  notice: null as { text: string; kind: "error" | "info" } | null,
  clearNotice: vi.fn(),
  invalidate: vi.fn(async () => {}),
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g1" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: mocks.invalidate }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.state }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ produce: mocks.produce, tacticalNextStep: mocks.next }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    tiles: {},
    playerData: [{ faction: "sol", color: "red", discordId: "p1" }],
  }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useCanActAs: () => (id: string | null | undefined) => mocks.canAct(id),
}));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", colorAlias: "blue", rgb: "0 0 255" }),
}));
vi.mock("@/state/appStore", () => ({
  useAppStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({ notice: mocks.notice, clearNotice: mocks.clearNotice }),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/domains/map/components/FleetPoolWarning", () => ({ FleetPoolWarning: () => null }));
vi.mock("@/domains/offers/CommoditiesSwitch", () => ({
  CommoditiesSwitch: ({
    available,
    checked,
    onChange,
  }: {
    available: number;
    checked: boolean;
    onChange: (next: boolean) => void;
  }) => (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label="Pay with commodities"
      disabled={available <= 0}
      onClick={() => onChange(!checked)}
    >
      Pay with commodities
    </button>
  ),
}));
vi.mock("@/shared/ui/AutoButton/AutoButton", () => ({
  AutoButton: ({
    onClick,
    pressed,
    disabled,
  }: {
    onClick?: () => void;
    pressed?: boolean;
    disabled?: boolean;
  }) => (
    <button type="button" aria-pressed={pressed} disabled={disabled} onClick={onClick}>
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
    isExhausted,
  }: {
    planetId: string;
    picked?: boolean;
    onPick?: () => void;
    isExhausted?: boolean;
  }) => (
    <button
      type="button"
      aria-label={`Planet ${planetId}`}
      aria-pressed={picked === true}
      disabled={isExhausted === true || !onPick}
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

const unit = (over: Partial<ProductionUnit>): ProductionUnit => ({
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

function makeView(over: Partial<ProductionBody> = {}): ProductionBody {
  return {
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
    units: [unit({}), unit({ baseType: "cruiser", asyncId: "ca", name: "Cruiser", cost: 2 })],
    ...over,
  };
}

const finishButtons = () =>
  screen.queryAllByRole("button", {
    name: /^(Produce|Skip production|Finish production|End action|Finish action)/,
  });

beforeEach(() => {
  usePaymentBridgeStore.setState({ stack: [] });
  mocks.view = makeView();
  mocks.state = { tacticalStep: "PRODUCTION", activeSystem: "101" };
  mocks.canAct = () => true;
  mocks.notice = null;
  vi.clearAllMocks();
});
afterEach(() => {
  vi.restoreAllMocks();
});

describe("production battery copied into the action panel (migrated T-0565 checks)", () => {
  it("expands the default production frame to the hand without resizing minimized windows", () => {
    const frame = readFileSync(resolve(__dirname,
      "../game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css"), "utf8");
    const rule = frame.match(/\.window\[data-production\]:not\(\[data-minimized\]\)\s*\{([^}]*)\}/)?.[1];
    // T-0740: the whole action column (`--slot-h`, windowSlots.css); its max-height caps it.
    expect(rule).toMatch(/height:\s*var\(--slot-h, 840px\)/);
    const slots = readFileSync(resolve(__dirname, "../../styles/windowSlots.css"), "utf8");
    expect(slots).toMatch(/--slot-h:\s*calc\(var\(--slot-bottom\) - var\(--slot-top\)\)/);
    expect(slots).toMatch(/\[data-window-slot="action"\],\s*\[data-window-slot="response"\]\s*\{[^}]*max-height:\s*calc\(var\(--slot-h\)/);
  });

  it("keeps the unit card layout and the readable planet tile floor", () => {
    const css = readFileSync(resolve(__dirname, "ProductionPanelBody.module.css"), "utf-8").replace(
      /\/\*[\s\S]*?\*\//g,
      "",
    );
    const block = (selector: string) => {
      const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      return css.match(new RegExp(`(?:^|\\n)${escaped}\\s*\\{([^}]*)\\}`))?.[1] ?? "";
    };
    const areas = block(".unitCard").match(/grid-template-areas:([^;]*);/)?.[1] ?? "";
    expect(areas.replace(/\s+/g, " ").trim()).toBe('"sprite name name" "sprite info step" "why why why"');
    expect(block(".units")).toMatch(/grid-template-columns:\s*repeat\(auto-fill/);
    const tileCss = readFileSync(
      resolve(__dirname, "../player/components/PlanetCard/PlanetCard.module.css"),
      "utf-8",
    );
    const tileMin = tileCss.match(/\.mainStack\s*\{[^}]*min-width:\s*(\d+)px/)?.[1];
    expect(tileMin).toBeDefined();
    expect(block(".planetSlot")).toMatch(new RegExp(`min-width:\\s*${tileMin}px`));
    expect(block(".hint")).toMatch(/color:\s*var\(--ds-ink\)/);
  });
});

describe("ProductionPanelBody - one finish control", () => {
  it("keeps trade spending ahead of the unit list and the scroll cue outside the catalogue", () => {
    render(<ProductionPanelBody view={mocks.view} />);
    const plan = screen.getByRole("region", { name: "Production planning" });
    const spend = screen.getByRole("button", { name: "Spend more trade goods" });
    const units = screen.getByRole("region", { name: "Units" });
    expect(spend.compareDocumentPosition(units) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // The rules text comes after the units, so the first ship is in view without scrolling (T-0867).
    const rules = screen.getByText(/Pay with ready planets and trade goods/);
    expect(units.compareDocumentPosition(rules) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const breakdown = screen.getByRole("region", { name: "Production capacity" });
    const funds = screen.getByRole("region", { name: "Funds" });
    expect(units.compareDocumentPosition(funds) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(funds.compareDocumentPosition(breakdown) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    Object.defineProperties(plan, {
      clientHeight: { value: 250 },
      scrollHeight: { value: 650 },
      scrollTop: { value: 0, writable: true },
    });
    fireEvent.scroll(plan);
    const cue = screen.getByRole("button", { name: /More below/i });
    expect(plan).not.toContainElement(cue);
    fireEvent.scroll(plan, { target: { scrollTop: 400 } });
    expect(screen.queryByRole("button", { name: /More below/i })).toBeNull();
  });

  it("shows one finish control in tactical production (End action; then Produce and end action) and no second Finish/End action now", () => {
    render(<ProductionPanelBody view={mocks.view} />);
    const plan = screen.getByRole("region", { name: "Production planning" });
    expect(plan).toContainElement(screen.getByRole("region", { name: "Production capacity" }));
    expect(plan).toContainElement(screen.getByRole("region", { name: "Order" }));
    expect(plan).not.toContainElement(screen.getByRole("button", { name: "End action" }));
    expect(finishButtons()).toHaveLength(1);
    expect(screen.queryByRole("button", { name: "Finish action" })).toBeNull();
    expect(screen.queryByRole("button", { name: "End action now" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Produce$/ })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    const finish = screen.getByRole("button", {
      name: /^Produce 1 for 2 and end action$/,
    });
    expect(finish).toBeEnabled();
    expect(finishButtons()).toHaveLength(1);
    expect(screen.queryByRole("button", { name: "Finish action" })).toBeNull();
  });

  it("produces the order and ends the tactical action in one click (StrictMode-safe)", async () => {
    render(
      <StrictMode>
        <ProductionPanelBody view={mocks.view} />
      </StrictMode>,
    );
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    fireEvent.click(
      screen.getByRole("button", { name: /^Produce 1 for 2 and end action$/ }),
    );
    await waitFor(() => expect(mocks.produce).toHaveBeenCalledTimes(1));
    expect(mocks.produce).toHaveBeenCalledWith(
      "sol",
      [{ baseType: "carrier", count: 1, zone: "space", sources: [] }],
      { planets: ["jord"], tradeGoods: 0, commoditiesAsTradeGoods: false },
      false,
      {},
      false,
      false,
      [],
    );
    await waitFor(() => expect(mocks.next).toHaveBeenCalledTimes(1));
    expect(mocks.skip).not.toHaveBeenCalled();
    // The order is cleared, so the same control is back to End action.
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "End action" })).toBeInTheDocument(),
    );
  });

  it("ends the tactical action without producing when nothing is queued", async () => {
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "End action" }));
    await waitFor(() => expect(mocks.next).toHaveBeenCalledTimes(1));
    expect(mocks.produce).not.toHaveBeenCalled();
  });

  it("a same-tick double click on the finish control posts once (busy ref guard)", async () => {
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    const finish = screen.getByRole("button", {
      name: /^Produce 1 for 2 and end action$/,
    });
    // Two clicks before React flushes the busy state: the synchronous ref guard stops the 2nd.
    act(() => {
      finish.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      finish.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await waitFor(() => expect(mocks.produce).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(mocks.next).toHaveBeenCalledTimes(1));
    expect(mocks.produce).toHaveBeenCalledTimes(1);
    expect(mocks.next).toHaveBeenCalledTimes(1);
  });

  it("a granted production uses one control: Skip production when empty, Produce when queued (the grant closes itself)", async () => {
    mocks.view = makeView({
      grant: { source: "Freelancers", units: 1, influenceAsResources: true },
    });
    const { rerender } = render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "Skip production" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Finish production" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Skip production" }));
    await waitFor(() => expect(mocks.skip).toHaveBeenCalledTimes(1));
    expect(mocks.next).not.toHaveBeenCalled();

    mocks.skip.mockClear();
    rerender(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    const finish = screen.getByRole("button", { name: /^Produce 1 for 2$/ });
    fireEvent.click(finish);
    await waitFor(() => expect(mocks.produce).toHaveBeenCalledTimes(1));
    expect(mocks.skip).not.toHaveBeenCalled();
    expect(mocks.next).not.toHaveBeenCalled();
  });

  it("a standalone strategy-card production: Produce then the same control finishes the production use", async () => {
    mocks.view = makeView({ standalone: true });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "Finish production" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    const produce = screen.getByRole("button", { name: /^Produce 1 for 2$/ });
    fireEvent.click(produce);
    await waitFor(() => expect(mocks.produce).toHaveBeenCalledTimes(1));
    expect(mocks.next).not.toHaveBeenCalled();
    expect(mocks.skip).not.toHaveBeenCalled();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Finish production" })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Finish production" }));
    await waitFor(() => expect(mocks.skip).toHaveBeenCalledTimes(1));
  });
});

describe("ProductionPanelBody - payment selection in one place", () => {
  it("picks planets by toggle, Auto resets the manual pick and the spend follows the cart", async () => {
    mocks.view = makeView({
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
        {
          planet: "lisis",
          name: "Lisis",
          position: "102",
          resources: 2,
          influence: 2,
          payValue: 2,
          planetType: "cultural",
          exhausted: false,
          inActiveSystem: false,
        },
      ],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    // Auto picks the planet that loses the least: Lisis (2) exactly covers the carrier's 2,
    // Jord (4) would lose 2 surplus.
    expect(screen.getByRole("button", { name: "Planet lisis" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "Planet jord" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    // Toggling a planet overrides Auto; clicking Auto returns to the automatic pick.
    fireEvent.click(screen.getByRole("button", { name: "Planet lisis" }));
    expect(screen.getByRole("button", { name: "Planet lisis" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    fireEvent.click(screen.getByRole("button", { name: "Planet jord" }));
    expect(screen.getByRole("button", { name: "Planet jord" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    fireEvent.click(screen.getByRole("button", { name: "Auto" }));
    expect(screen.getByRole("button", { name: "Planet lisis" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    fireEvent.click(screen.getByRole("button", { name: /^Produce 1 for 2 and end action$/ }));
    await waitFor(() => expect(mocks.produce).toHaveBeenCalledTimes(1));
    expect(mocks.produce.mock.calls[0]?.[2]).toEqual({
      planets: ["lisis"],
      tradeGoods: 0,
      commoditiesAsTradeGoods: false,
    });
  });

  it("an exhausted planet is not pickable and its card says so", () => {
    mocks.view = makeView({
      planets: [
        {
          planet: "jord",
          name: "Jord",
          position: "101",
          resources: 4,
          influence: 2,
          payValue: 4,
          planetType: "cultural",
          exhausted: true,
          inActiveSystem: true,
        },
      ],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "Planet jord" })).toBeDisabled();
  });

  it("registers its ready planets, picks and toggle with the hand-dock payment bridge (T-0589)", async () => {
    mocks.view = makeView({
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
        {
          planet: "darien",
          name: "Darien",
          position: "101",
          resources: 4,
          influence: 1,
          payValue: 4,
          planetType: "hazardous",
          exhausted: true,
          inActiveSystem: true,
        },
      ],
    });
    render(<ProductionPanelBody view={mocks.view} />);

    const top = selectTopPayment(usePaymentBridgeStore.getState());
    expect(top?.pickable).toEqual(["jord"]);
    expect(top?.picked).toEqual([]);

    // The hand dock calls this toggle: the production payment and its planet card follow.
    act(() => top?.toggle("jord"));
    expect(screen.getByRole("button", { name: "Planet jord" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await waitFor(() =>
      expect(selectTopPayment(usePaymentBridgeStore.getState())?.picked).toEqual(["jord"]),
    );

    act(() => selectTopPayment(usePaymentBridgeStore.getState())?.toggle("jord"));
    await waitFor(() =>
      expect(selectTopPayment(usePaymentBridgeStore.getState())?.picked).toEqual([]),
    );
    expect(screen.getByRole("button", { name: "Planet jord" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("toggles a ready planet dropped from the hand on the Funds area (T-0589)", async () => {
    mocks.view = makeView({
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
        {
          planet: "darien",
          name: "Darien",
          position: "101",
          resources: 4,
          influence: 1,
          payValue: 4,
          planetType: "hazardous",
          exhausted: true,
          inActiveSystem: true,
        },
      ],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    const funds = screen.getByRole("region", { name: "Funds" });
    const transfer = (id: string) => ({
      getData: (type: string) => (type === "text/x-planet" ? id : ""),
      dropEffect: "",
      effectAllowed: "",
    });
    const jord = () => screen.getByRole("button", { name: "Planet jord" });
    expect(jord()).toHaveAttribute("aria-pressed", "false");

    fireEvent.dragOver(funds, { dataTransfer: transfer("jord") });
    fireEvent.drop(funds, { dataTransfer: transfer("jord") });
    expect(jord()).toHaveAttribute("aria-pressed", "true");
    await waitFor(() =>
      expect(selectTopPayment(usePaymentBridgeStore.getState())?.picked).toEqual(["jord"]),
    );

    // An exhausted planet is not pickable, so dropping it changes nothing.
    fireEvent.drop(funds, { dataTransfer: transfer("darien") });
    expect(jord()).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Planet darien" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });
});

describe("T-0805 - production prices and limits units like the server", () => {
  const flagshipUnit = unit({ baseType: "flagship", asyncId: "fs", name: "Flagship", cost: 8 });
  const carrierUnit = unit({ baseType: "carrier", asyncId: "cv", name: "Carrier", cost: 2 });
  const jord = (payValue: number) => ({
    planet: "jord",
    name: "Jord",
    position: "101",
    resources: payValue,
    influence: 2,
    payValue,
    planetType: "cultural",
    exhausted: false,
    inActiveSystem: true,
  });

  it("Sling Relay grant doubles the shown cost", () => {
    mocks.view = makeView({
      grant: {
        source: "Sling Relay",
        units: 1,
        influenceAsResources: false,
        shipsOnly: true,
        costMultiplier: 2,
      },
      limit: 1,
      remaining: 1,
      planets: [jord(4)],
      units: [carrierUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    expect(screen.getByRole("button", { name: /^Produce 1 for 4$/ })).toBeInTheDocument();
  });

  it("Umbat grant disables a unit above the cost cap", () => {
    mocks.view = makeView({
      grant: { source: "Umbat", units: 2, influenceAsResources: false, maxUnitCost: 4 },
      limit: 2,
      remaining: 2,
      planets: [jord(20)],
      units: [carrierUnit, flagshipUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "More Carrier" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "More Flagship" })).toBeDisabled();
    expect(screen.getByText(/Umbat produces only units that cost 4 or less/)).toBeInTheDocument();
  });

  it("Splicer type limit disables the second copy", () => {
    mocks.view = makeView({
      grant: {
        source: "Crimson Subatomic Splicer",
        units: 2,
        influenceAsResources: false,
        shipsOnly: true,
        allowedTypes: ["carrier"],
        typeLimits: { carrier: 1 },
      },
      limit: 2,
      remaining: 2,
      planets: [jord(20)],
      units: [carrierUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    const more = screen.getByRole("button", { name: "More Carrier" });
    expect(more).toBeDisabled();
    expect(more.getAttribute("title")).toMatch(/at most 1 carrier/);
  });

  it("a free flagship with 2 resources can be added (Navarch Feng)", () => {
    mocks.view = makeView({
      planets: [jord(2)],
      tradeGoods: 0,
      units: [flagshipUnit],
      freeTypes: [{ baseType: "flagship", name: "Navarch Feng" }],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    const more = screen.getByRole("button", { name: "More Flagship" });
    expect(more).toBeEnabled();
    fireEvent.click(more);
    expect(
      screen.getByRole("button", { name: /^Produce 1 for 0 and end action$/ }),
    ).toBeInTheDocument();
  });

  it("Sarween discount lets the second cruiser in with funds 3", () => {
    mocks.view = makeView({
      planets: [jord(3)],
      tradeGoods: 0,
      costReduction: 1,
      units: [
        carrierUnit,
        unit({ baseType: "cruiser", asyncId: "ca", name: "Cruiser", cost: 2 }),
      ],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Cruiser" }));
    const more = screen.getByRole("button", { name: "More Cruiser" });
    expect(more).toBeEnabled();
    fireEvent.click(more);
    expect(
      screen.getByRole("button", { name: /^Produce 2 for 3 and end action$/ }),
    ).toBeInTheDocument();
  });

  it("commodities used as funds let a unit be added", () => {
    mocks.view = makeView({
      planets: [],
      tradeGoods: 0,
      commodities: 2,
      units: [carrierUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "More Carrier" })).toBeDisabled();
    fireEvent.click(screen.getByRole("switch", { name: "Pay with commodities" }));
    expect(screen.getByRole("button", { name: "More Carrier" })).toBeEnabled();
  });

  const destroyerUnit = unit({
    baseType: "destroyer",
    asyncId: "dd",
    name: "Destroyer",
    cost: 3,
  });

  it("AIDA toggle on an empty cart makes the first unit affordable", () => {
    mocks.view = makeView({
      planets: [jord(2)],
      tradeGoods: 0,
      units: [destroyerUnit],
      aida: { ready: true, discount: 1 },
    });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "More Destroyer" })).toBeDisabled();
    fireEvent.click(
      screen.getByRole("button", { name: "Exhaust AI Development Algorithm (-1 cost)" }),
    );
    expect(screen.getByRole("button", { name: "More Destroyer" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "More Destroyer" }));
    expect(
      screen.getByRole("button", { name: /^Produce 1 for 2 and end action$/ }),
    ).toBeInTheDocument();
  });

  it("Sarween exhaust toggle on an empty cart makes the first unit affordable", () => {
    mocks.view = makeView({
      planets: [jord(2)],
      tradeGoods: 0,
      units: [destroyerUnit],
      sarween: { ready: true, discount: 1 },
    });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "More Destroyer" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Exhaust Sarween Tools (-1 cost)" }));
    expect(screen.getByRole("button", { name: "More Destroyer" })).toBeEnabled();
  });

  it("Tungstantus commander TG counts for the first unit on an empty cart", () => {
    mocks.view = makeView({
      planets: [jord(2)],
      tradeGoods: 0,
      commanderTradeGood: "Tungstantus",
      units: [destroyerUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "More Destroyer" })).toBeEnabled();
  });

  it("Harrugh Gefhara free-cost view lets a unit be added with no funds", () => {
    mocks.view = makeView({
      planets: [],
      tradeGoods: 0,
      freeCost: true,
      units: [carrierUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    expect(screen.getByRole("button", { name: "More Carrier" })).toBeEnabled();
  });

  it("Dirzuga override shows its source instead of an orphan discount", () => {
    mocks.view = makeView({
      grant: { source: "Dirzuga Rophal", units: 1, influenceAsResources: false, costOverride: 1 },
      limit: 1,
      remaining: 1,
      planets: [jord(4)],
      units: [carrierUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    expect(screen.getByRole("button", { name: /^Produce 1 for 1$/ })).toBeInTheDocument();
    expect(
      screen.getByRole("status", { name: "Cost discounts" }),
    ).toHaveTextContent("Dirzuga Rophal");
  });

  it("Integrated Economy capacity headroom counts the printed cost of all orders", () => {
    mocks.view = makeView({
      grant: { source: "Integrated Economy", units: 1, influenceAsResources: false, maxCost: 2 },
      limit: 2,
      remaining: 2,
      planets: [jord(4)],
      captured: [{ baseType: "carrier", owner: "p2", count: 1, faction: "sol", color: "red" }],
      units: [carrierUnit],
    });
    render(<ProductionPanelBody view={mocks.view} />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    fireEvent.click(screen.getByRole("button", { name: "Return one more captured Carrier" }));
    expect(
      screen.getByRole("progressbar", { name: "Order cost 2 of 2" }),
    ).toBeInTheDocument();
  });
});

describe("TacticalProductionStep - seat gate", () => {
  it("renders the body for the producing seat and a waiting note for another seat", () => {
    mocks.canAct = (id) => id === "p1";
    const { rerender } = render(<TacticalProductionStep />);
    expect(screen.getByRole("button", { name: "End action" })).toBeInTheDocument();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).not.toBeNull();

    mocks.canAct = () => false;
    rerender(<TacticalProductionStep />);
    expect(screen.getByText("Waiting for the producing player…")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "End action" })).toBeNull();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  it("shows a loading note until the production view is active", () => {
    mocks.view = { active: false } as unknown as ProductionBody;
    render(<TacticalProductionStep />);
    expect(screen.getByText("Loading production…")).toBeInTheDocument();
    expect(finishButtons()).toHaveLength(0);
  });

  it("resets the body when a grant turns into a tactical production at the same position (key carries the grant flag)", () => {
    mocks.view = makeView({
      grant: { source: "Freelancers", units: 1, influenceAsResources: true },
    });
    const { rerender } = render(<TacticalProductionStep />);
    fireEvent.click(screen.getByRole("button", { name: "More Carrier" }));
    expect(screen.getByRole("button", { name: /^Produce 1 for 2$/ })).toBeInTheDocument();

    mocks.view = makeView({ grant: null });
    rerender(<TacticalProductionStep />);
    expect(screen.getByRole("button", { name: "End action" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Produce 1 for 2/ })).toBeNull();
  });
});
