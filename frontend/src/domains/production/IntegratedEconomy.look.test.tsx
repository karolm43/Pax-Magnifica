import { useState } from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useAppStore, type MapPick } from "@/state/appStore";
import { IntegratedEconomySection } from "./IntegratedEconomy";
import { trimMarks, type AdjacentMark } from "./integratedEconomyMath";
import type { CartLine } from "./productionMath";
import type { ProductionBody, ProductionUnit } from "./useProduction";

/*
 * T-0218: the look of the PAX Integrated Economy section. The allowance reads as "N of M" with
 * the remaining count, every cart line is one list row (unit chip, destination, controls), the
 * row waiting for a map click says so and can be cancelled, and a ground force with nowhere to
 * land says why in the row itself.
 */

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
  units: [unit({}), infantry],
  integratedEconomy: {
    allowance: 2,
    placed: 0,
    destinations: [{ position: "101", planets: ["wellon"] }],
  },
  ...over,
});

function Harness({ base, cart }: { base: ProductionBody; cart: CartLine[] }) {
  const [raw, setRaw] = useState<AdjacentMark[]>([]);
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

const pick = (): MapPick | null => useAppStore.getState().mapPick;
const section = () => screen.getByRole("group", { name: "Integrated Economy" });

describe("Integrated Economy look (T-0218)", () => {
  afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

  it("shows the allowance as N of M with the remaining count, and the PAX seal", () => {
    render(<Harness base={view()} cart={[{ baseType: "cruiser", zone: "space", count: 2 }]} />);
    expect(within(section()).getByRole("img", { name: "PAX technology" })).toBeInTheDocument();
    expect(
      within(section()).getByRole("status", { name: "0 of 2 sent next door, 2 left" }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Send 2× Cruiser next door/ }));
    act(() => pick()?.onPick("101", "system"));
    expect(
      within(section()).getByRole("status", { name: "2 of 2 sent next door, 0 left" }),
    ).toBeInTheDocument();
  });

  it("lists one row per cart line with its own destination and controls", () => {
    render(
      <Harness
        base={view()}
        cart={[
          { baseType: "cruiser", zone: "space", count: 1 },
          { baseType: "infantry", zone: "jord", count: 1 },
        ]}
      />,
    );
    const rows = within(section()).getAllByRole("listitem");
    expect(rows).toHaveLength(2);

    fireEvent.click(within(rows[0]).getByRole("button", { name: /Send 1× Cruiser next door/ }));
    act(() => pick()?.onPick("101", "system"));
    const marked = within(section()).getAllByRole("listitem")[0];
    expect(within(marked).getByText(/System 101 · space/)).toBeInTheDocument();
    expect(
      within(marked).getByRole("button", { name: "Return Cruiser to System 000" }),
    ).toBeInTheDocument();
    // The other row is untouched: it still offers its own send.
    const other = within(section()).getAllByRole("listitem")[1];
    expect(
      within(other).getByRole("button", { name: /Send 1× Infantry next door/ }),
    ).toBeEnabled();
  });

  it("shows which unit waits for a map click, and the wait can be cancelled", () => {
    render(<Harness base={view()} cart={[{ baseType: "infantry", zone: "jord", count: 1 }]} />);
    fireEvent.click(screen.getByRole("button", { name: /Send 1× Infantry next door/ }));
    const row = within(section()).getByRole("listitem");
    expect(within(row).getByRole("status")).toHaveTextContent(
      "Click a highlighted system on the map.",
    );
    act(() => pick()?.onPick("101", "system"));
    expect(within(row).getByRole("status")).toHaveTextContent(
      "Click a highlighted planet you control there on the map.",
    );

    fireEvent.click(
      within(row).getByRole("button", { name: "Stop choosing a destination for Infantry" }),
    );
    expect(pick()).toBeNull();
    expect(
      within(section()).getByRole("button", { name: /Send 1× Infantry next door/ }),
    ).toBeInTheDocument();
  });

  it("a ground force with no planet of yours next door says why in its row", () => {
    render(
      <Harness
        base={view({
          integratedEconomy: { allowance: 1, placed: 0, destinations: [{ position: "102", planets: [] }] },
        })}
        cart={[{ baseType: "infantry", zone: "jord", count: 1 }]}
      />,
    );
    const row = within(section()).getByRole("listitem");
    expect(within(row).getByText("No adjacent planet of yours to land on")).toBeInTheDocument();
    expect(within(row).getByRole("button", { name: /Send 1× Infantry next door/ })).toBeDisabled();
  });
});
