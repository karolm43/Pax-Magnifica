import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import {
  setVariantData,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { FactionSummary } from "./FactionSummary";

const SOL: FactionInfo = {
  id: "sol",
  name: "Federation of Sol",
  source: "base",
  home_system: null,
  home_planets: [],
  starting_fleet: null,
  preferred_colours: [],
  starting_tech_options: [],
  starting_tech_amount: 0,
  starting_tech: [],
  abilities: [],
  faction_tech: [],
  leaders: ["solagent"],
  units: [],
  promissory_notes: [],
  commodities: 4,
  complexity: "Low",
  breakthrough: null,
  starting_units: [],
};

const PAX_PAYLOAD: VariantPayload = {
  variants: [PAX_CONTENT_SET],
  badges: {},
  entries: {
    leaders: {
      solagent: {
        id: "solagent",
        name: "PAX Agent",
        abilityText: "PAX agent ability.",
      },
    },
  },
  decks: {},
};

function renderSummary(pax: boolean) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <FactionSummary faction={SOL} pax={pax} />
    </QueryClientProvider>,
  );
}

afterEach(() => setVariantData(null));

describe("FactionSummary in a PAX setup", () => {
  it("shows the PAX leader text and the mark", async () => {
    setVariantData(PAX_PAYLOAD);
    renderSummary(true);

    // T-0183: the changed leader is marked on its chip already, before any click.
    expect(screen.getAllByRole("img", { name: "Changed by PAX" })).toHaveLength(1);

    const chip = screen.getByRole("button", { name: /PAX Agent/ });
    fireEvent.click(chip);

    expect(await screen.findByText("PAX agent ability.")).toBeVisible();
    // The details card carries its own mark next to the title.
    expect(screen.getAllByRole("img", { name: "Changed by PAX" })).toHaveLength(2);
  });

  it("keeps the official leader text without marks when PAX is off", () => {
    renderSummary(false);

    expect(
      screen.getByRole("button", { name: /Evelyn DeLouis/ }),
    ).toBeVisible();
    expect(screen.queryByText("PAX agent ability.")).toBeNull();
    expect(screen.queryByRole("img", { name: "Changed by PAX" })).toBeNull();
  });
});
