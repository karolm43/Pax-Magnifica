import { useState } from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useAppStore, type MapPick } from "@/state/appStore";
import { IntegratedEconomySection } from "./IntegratedEconomy";
import { adjacentItems, trimMarks, type AdjacentMark } from "./integratedEconomyMath";
import type { CartLine } from "./productionMath";
import type { ProductionBody, ProductionUnit } from "./useProduction";

// PAX Integrated Economy (R67 §67.8): units produced in the home system may go to adjacent
// systems that contain your units. The systems (and the planet of a ground force) are picked on
// the map - the test drives the same `appStore.mapPick` entry the map clicks.

const unit = (over: Partial<ProductionUnit>): ProductionUnit => ({
  baseType: "cruiser",
  asyncId: "ca",
  name: "Cruiser",
  cost: 2,
  unitsPerCost: 1,
  placement: "space",
  reinforcements: 8,
  onBoard: 0,
  ...over,
});

const cruiser = unit({});
const infantry = unit({
  baseType: "infantry",
  asyncId: "gf",
  name: "Infantry",
  cost: 1,
  unitsPerCost: 2,
  placement: "planet",
  reinforcements: null,
});

const view = (over: Partial<ProductionBody> = {}): ProductionBody => ({
  active: true,
  grant: null,
  position: "000",
  playerId: "p1",
  faction: "sol",
  limit: 6,
  used: 0,
  remaining: 6,
  usedByType: {},
  blockaded: false,
  producers: [],
  groundZones: ["jord"],
  planets: [],
  tradeGoods: 0,
  units: [cruiser, infantry],
  integratedEconomy: {
    allowance: 2,
    placed: 0,
    // 102 holds the player's units but no planet of theirs - nothing to land a ground force on.
    destinations: [
      { position: "101", planets: ["wellon"] },
      { position: "102", planets: [] },
    ],
  },
  ...over,
});

const shipLine: CartLine[] = [{ baseType: "cruiser", zone: "space", count: 1 }];
const groundLine: CartLine[] = [{ baseType: "infantry", zone: "jord", count: 1 }];

/** The window owns the marks; the section only edits them (trimmed against the order). */
function Harness({ base, cart }: { base: ProductionBody; cart: CartLine[] }) {
  const [raw, setRaw] = useState<AdjacentMark[]>([]);
  // The window trims the marks against what this order has left (allowance minus earlier sends).
  const room = Math.max(
    0,
    (base.integratedEconomy?.allowance ?? 0) - (base.integratedEconomy?.placed ?? 0),
  );
  return (
    <IntegratedEconomySection
      view={base}
      cart={cart}
      marks={trimMarks(raw, cart, room)}
      onChange={setRaw}
      systemName={(position) => `System ${position}`}
      planetName={(planet) => `Planet ${planet}`}
    />
  );
}

const renderSection = (base: ProductionBody, cart: CartLine[]) =>
  render(<Harness base={base} cart={cart} />);

const pick = (): MapPick | null => useAppStore.getState().mapPick;

const section = () => screen.getByRole("group", { name: "Integrated Economy" });

describe("Integrated Economy - only when the engine allows it", () => {
  afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

  it("shows the allowance in a home-system PAX production", () => {
    renderSection(view({ integratedEconomy: { allowance: 1, placed: 0, destinations: [{ position: "101", planets: ["wellon"] }] } }), shipLine);
    expect(section()).toHaveTextContent(
      /Integrated Economy: up to 1 units may go to adjacent systems/,
    );
  });

  it("renders nothing in an official game or outside the home system (allowance 0)", () => {
    renderSection(view({ integratedEconomy: { allowance: 0, placed: 0, destinations: [] } }), shipLine);
    expect(screen.queryByRole("group", { name: "Integrated Economy" })).toBeNull();
  });

  it("renders nothing when the view has no integratedEconomy at all", () => {
    renderSection(view({ integratedEconomy: undefined }), shipLine);
    expect(screen.queryByRole("group", { name: "Integrated Economy" })).toBeNull();
  });
});

describe("Integrated Economy - systems are picked on the map", () => {
  afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

  it("sends a produced ship to a destination system, and back", () => {
    renderSection(view(), shipLine);
    fireEvent.click(screen.getByRole("button", { name: /Send 1× Cruiser next door/ }));
    // A ship may go to any destination system; the highlight offers exactly those.
    expect(pick()?.systems).toEqual(["101", "102"]);

    act(() => pick()?.onPick("101", "system"));
    expect(within(section()).getByText(/System 101/)).toBeInTheDocument();
    expect(within(section()).getByText(/· space/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Return Cruiser to System 000" }));
    expect(within(section()).queryByText(/System 101/)).toBeNull();
  });

  it("lands a ground force on a planet you control in the destination system", () => {
    renderSection(view(), groundLine);
    fireEvent.click(screen.getByRole("button", { name: /Send 1× Infantry next door/ }));
    // 102 has no planet of the player's: a ground force cannot land there, so it is not offered.
    expect(pick()?.systems).toEqual(["101"]);

    act(() => pick()?.onPick("101", "system"));
    expect(pick()?.planets).toEqual(["wellon"]);
    expect(within(section()).queryByText(/System 101/)).toBeNull();

    act(() => pick()?.onPick("wellon", "planet"));
    expect(within(section()).getByText(/System 101/)).toBeInTheDocument();
    expect(within(section()).getByText(/Planet wellon/)).toBeInTheDocument();
  });
});

describe("Integrated Economy - never more than the allowance", () => {
  afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

  it("marks at most the allowance and cannot step past it", () => {
    const base = view({ integratedEconomy: { allowance: 1, placed: 0, destinations: [{ position: "101", planets: ["wellon"] }] } });
    renderSection(base, [{ baseType: "cruiser", zone: "space", count: 2 }]);
    fireEvent.click(screen.getByRole("button", { name: /Send 2× Cruiser next door/ }));
    act(() => pick()?.onPick("101", "system"));
    expect(within(section()).getByText("1×")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Send one more Cruiser next door" }),
    ).toBeDisabled();
  });

  it("once the allowance is used, a new line offers no adjacent destination", () => {
    const base = view({
      integratedEconomy: { allowance: 1, placed: 0, destinations: [{ position: "101", planets: ["wellon"] }] },
    });
    renderSection(base, [
      { baseType: "cruiser", zone: "space", count: 1 },
      { baseType: "infantry", zone: "jord", count: 1 },
    ]);
    fireEvent.click(screen.getByRole("button", { name: /Send 1× Cruiser next door/ }));
    act(() => pick()?.onPick("101", "system"));

    const infantry = screen.getByRole("button", { name: /Send 1× Infantry next door/ });
    expect(infantry).toBeDisabled();
    expect(
      within(section()).getByText("All 1 unit(s) already sent next door"),
    ).toBeInTheDocument();
    fireEvent.click(infantry);
    expect(pick()).toBeNull();
  });

  it("allows stepping a marked line down to one unit", () => {
    renderSection(view({ integratedEconomy: { allowance: 2, placed: 0, destinations: [{ position: "101", planets: [] }] } }), [
      { baseType: "cruiser", zone: "space", count: 2 },
    ]);
    fireEvent.click(screen.getByRole("button", { name: /Send 2× Cruiser next door/ }));
    act(() => pick()?.onPick("101", "system"));
    expect(within(section()).getByText("2×")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Send one fewer Cruiser next door" }));
    expect(within(section()).getByText("1×")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Send one fewer Cruiser next door" }),
    ).toBeDisabled();
  });

  it("a mark of a unit taken out of the order disappears (trimmed against the cart)", () => {
    const marks: AdjacentMark[] = [
      { baseType: "cruiser", lineZone: "space", position: "101", planet: null, count: 2 },
    ];
    expect(trimMarks(marks, [], 5)).toEqual([]);
    expect(trimMarks(marks, [{ baseType: "cruiser", zone: "space", count: 1 }], 5)[0].count).toBe(1);
    expect(trimMarks(marks, [{ baseType: "cruiser", zone: "space", count: 2 }], 1)[0].count).toBe(1);
  });
});

describe("Integrated Economy - earlier sends of the same PRODUCTION use", () => {
  afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

  it("a spent allowance leaves no adjacent line in the next order", () => {
    // T-0231: an earlier produce order of this use sent the whole allowance next door.
    const base = view({
      integratedEconomy: {
        allowance: 1,
        placed: 1,
        destinations: [{ position: "101", planets: ["wellon"] }],
      },
    });
    renderSection(base, shipLine);

    expect(
      screen.getByRole("button", { name: /Send 1× Cruiser next door/ }),
    ).toBeDisabled();
    expect(
      within(section()).getByText("All 1 unit(s) already sent next door"),
    ).toBeInTheDocument();
    expect(
      within(section()).getByRole("status", { name: "1 of 1 sent next door, 0 left" }),
    ).toBeInTheDocument();
  });

  it("offers only the room an earlier send left (allowance - placed)", () => {
    const base = view({
      integratedEconomy: {
        allowance: 2,
        placed: 1,
        destinations: [{ position: "101", planets: [] }],
      },
    });
    renderSection(base, [{ baseType: "cruiser", zone: "space", count: 2 }]);
    fireEvent.click(screen.getByRole("button", { name: /Send 2× Cruiser next door/ }));
    act(() => pick()?.onPick("101", "system"));

    expect(within(section()).getByText("1×")).toBeInTheDocument();
    expect(within(section()).getByText(/· 1 stays home/)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Send one more Cruiser next door" }),
    ).toBeDisabled();
    expect(
      within(section()).getByRole("status", { name: "2 of 2 sent next door, 0 left" }),
    ).toBeInTheDocument();
  });
});

describe("Integrated Economy - request body", () => {
  it("sends exactly the keys of POST /tactical/produce adjacent", () => {
    expect(
      adjacentItems([
        { baseType: "cruiser", lineZone: "space", position: "101", planet: null, count: 1 },
        { baseType: "infantry", lineZone: "jord", position: "102", planet: "wellon", count: 1 },
      ]),
    ).toEqual([
      { position: "101", baseType: "cruiser", count: 1 },
      { position: "102", baseType: "infantry", count: 1, zone: "wellon" },
    ]);
  });
});
