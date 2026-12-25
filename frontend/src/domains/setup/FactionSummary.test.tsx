import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import {
  setVariantData,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import {
  FactionSummary,
  officialFactionCatalog,
  type FactionCatalog,
} from "./FactionSummary";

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

/** The library mounts the preview this way: it owns the open component detail. */
function summaryUi(
  client: QueryClient,
  options: { pax: boolean; keepDetailsOpen: boolean },
) {
  return (
    <QueryClientProvider client={client}>
      <FactionSummary faction={SOL} {...options} />
    </QueryClientProvider>
  );
}

/** A PAX-only agent listed by the PAX version of the Sol faction record. */
const PAX_ONLY_PAYLOAD: VariantPayload = {
  variants: [PAX_CONTENT_SET],
  badges: {},
  entries: {
    factions: { sol: { leaders: ["solagent", "paxagent"] } },
    leaders: {
      paxagent: {
        id: "paxagent",
        faction: "sol",
        type: "agent",
        name: "PAX Only Agent",
        abilityWindow: "At the start of your turn:",
        abilityText: "PAX only ability.",
      },
    },
  },
  decks: {},
};

afterEach(() => setVariantData(null));

describe("FactionSummary with texts (T-0882)", () => {
  const faction: FactionInfo = {
    ...SOL,
    abilities: ["orbital_drop"],
    faction_tech: ["so2"],
  };
  const catalog: FactionCatalog = {
    ...officialFactionCatalog,
    getAbility: () => ({
      id: "orbital_drop",
      name: "Orbital Drop",
      faction: "sol",
      source: "base",
      permanentEffect: "Always so.",
      window: "ACTION:",
      windowEffect: "Drop two infantry.",
    }),
    getTech: (id) => {
      const tech = officialFactionCatalog.getTech(id);
      return tech && { ...tech, name: "Spec Ops", text: "Roll and come back." };
    },
  };
  const show = (withTexts?: boolean) =>
    render(
      <QueryClientProvider client={new QueryClient()}>
        <FactionSummary faction={faction} catalog={catalog} withTexts={withTexts} />
      </QueryClientProvider>,
    );

  it("prints the rules beside the chips and leaves the name to the scene", () => {
    show(true);
    expect(screen.getByText(/Always so\.\s+ACTION: Drop two infantry\./)).toBeVisible();
    expect(screen.getByText("Roll and come back.")).toBeVisible();
    expect(screen.queryByText("Federation of Sol")).toBeNull();
    expect(screen.getByText("Complexity: Low")).toBeVisible();
    // The chip still opens the full card.
    fireEvent.click(screen.getByRole("button", { name: /Orbital Drop/ }));
    expect(screen.getAllByText("Drop two infantry.")).toHaveLength(1);
  });

  it("by default shows the name and no rules text", () => {
    show();
    expect(screen.getByText("Federation of Sol")).toBeVisible();
    expect(screen.getByRole("button", { name: /Orbital Drop/ })).toBeVisible();
    expect(screen.queryByText(/Drop two infantry/)).toBeNull();
    expect(screen.queryByText("Roll and come back.")).toBeNull();
  });
});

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

  it("keeps an open component detail across a content-set change and re-renders it", async () => {
    setVariantData(PAX_PAYLOAD);
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      summaryUi(client, { pax: true, keepDetailsOpen: true }),
    );

    fireEvent.click(screen.getByRole("button", { name: /PAX Agent/ }));
    expect(await screen.findByText("PAX agent ability.")).toBeVisible();

    // The PAX switch: the same component, the other content set.
    setVariantData(null);
    rerender(summaryUi(client, { pax: false, keepDetailsOpen: true }));

    // The detail stayed open and now reads the official text of the same leader.
    expect(await screen.findByText(/You may exhaust this card/)).toBeVisible();
    expect(screen.queryByText("PAX agent ability.")).toBeNull();
  });

  it("keeps the panel open with a note when the component is not in the other set", async () => {
    setVariantData(PAX_ONLY_PAYLOAD);
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      summaryUi(client, { pax: true, keepDetailsOpen: true }),
    );

    fireEvent.click(screen.getByRole("button", { name: /PAX Only Agent/ }));
    expect(await screen.findByText("PAX only ability.")).toBeVisible();

    setVariantData(null);
    rerender(summaryUi(client, { pax: false, keepDetailsOpen: true }));

    // The chip is gone; the panel stays with the identity it was opened on.
    expect(screen.getByText("PAX Only Agent")).toBeVisible();
    expect(screen.getByText("Not in this content set.")).toBeVisible();
    expect(screen.queryByText("PAX only ability.")).toBeNull();
  });
});

describe("FactionSummary hideLeaders", () => {
  it("hides the Leaders section when hideLeaders is set, and shows it by default", () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <FactionSummary faction={SOL} hideLeaders />
      </QueryClientProvider>,
    );
    // No leader chip and no Leaders heading section.
    expect(screen.queryByRole("button", { name: /Evelyn DeLouis/ })).toBeNull();
    expect(screen.queryByText("Leaders")).toBeNull();

    // Default (no prop): the leader chip is there.
    rerender(
      <QueryClientProvider client={client}>
        <FactionSummary faction={SOL} />
      </QueryClientProvider>,
    );
    expect(screen.getByRole("button", { name: /Evelyn DeLouis/ })).toBeVisible();
    expect(within(document.body).getByText("Leaders")).toBeVisible();
  });
});

describe("FactionSummary without a component action", () => {
  it("renders no Try it button (the setup wizard adds none)", () => {
    renderSummary(false);

    expect(
      screen.getByRole("button", { name: /Evelyn DeLouis/ }),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: /try it/i })).toBeNull();
  });
});

describe("FactionSummary DS catalog isolation (T-0677)", () => {
  it("an official faction never resolves DS ids through the default catalog", () => {
    const MIXED: FactionInfo = {
      ...SOL,
      id: "sol",
      abilities: ["oracle_ai"],
      faction_tech: ["dstneldd"],
      leaders: ["tnelisagent"],
      units: ["tnelis_mech"],
      promissory_notes: ["dspntnel"],
      breakthrough: "tnelisbt",
      home_planets: ["discordia"],
    };
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <FactionSummary faction={MIXED} />
      </QueryClientProvider>,
    );

    // Every DS id stays unresolved: none of its names or texts render.
    expect(screen.queryByRole("button", { name: /Oracle AI/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Daedalon Flight System/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Davish S'Norri/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Daedalon/ })).toBeNull();
    expect(screen.queryByText("Hidden Hardpoints")).toBeNull();
    expect(screen.queryByText("Plots Within Plots")).toBeNull();
    // The unresolved DS planet keeps the raw-id fallback and "?" values (not the
    // DS record's name/values), so an accidental DS resolution fails this leg.
    expect(screen.queryByText("Discordia")).toBeNull();
    expect(screen.getByText("discordia")).toBeVisible();
    expect(screen.getAllByText("?")).toHaveLength(2);
  });
});

describe("FactionSummary faction component lore (T-0678)", () => {
  it("the sleeper chip popover shows the sleeper lore", async () => {
    const TITANS: FactionInfo = { ...SOL, id: "titans", name: "The Titans of Ul" };
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <FactionSummary faction={TITANS} />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: /Sleeper tokens/ }));

    expect(
      await screen.findByText(/Half-buried in moss and stone/),
    ).toBeVisible();
  });
});

describe("FactionSummary starting technologies (T-0595)", () => {
  it("shows a tech-choosing faction's options read-only for the start of the game", () => {
    const WINNU: FactionInfo = {
      ...SOL,
      id: "winnu",
      name: "The House Winnu",
      starting_tech_amount: 1,
      starting_tech_options: ["amd", "gd"],
    };
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <FactionSummary faction={WINNU} />
      </QueryClientProvider>,
    );

    expect(
      screen.getByText(/chooses 1 of these technologies at the start of the game/i),
    ).toBeVisible();
    expect(screen.getByText("Antimass Deflectors")).toBeVisible();
    expect(screen.getByText("Gravity Drive")).toBeVisible();
    expect(screen.queryByRole("button", { name: /^Pick / })).toBeNull();
  });
});
