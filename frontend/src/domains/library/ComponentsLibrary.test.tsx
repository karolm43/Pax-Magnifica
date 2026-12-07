import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useContentSetVariantData } from "@/api/useContentSetVariantData";
import type { FactionInfo } from "@/api/useNewGame";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import {
  setVariantData,
  variantEntry,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { ComponentsLibrary } from "./ComponentsLibrary";

const FACTIONS: FactionInfo[] = [
  {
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
  },
];

const PAX_PAYLOAD: VariantPayload = {
  variants: [PAX_CONTENT_SET],
  badges: {},
  entries: {
    factions: { sol: { id: "sol", name: "Federation of Sol (PAX)" } },
    leaders: { solagent: { id: "solagent", name: "PAX Agent" } },
    units: { fighter: { id: "fighter", name: "PAX Fighter I" } },
  },
  decks: {},
};

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

function mockFetch(payload: VariantPayload = PAX_PAYLOAD) {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = urlOf(input);
    if (url.endsWith("/factions")) return json(FACTIONS);
    if (url.includes("/public/variant-data/")) return json(payload);
    return json({});
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderLibrary() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <ComponentsLibrary opened onClose={() => undefined} />
    </QueryClientProvider>,
  );
}

const paxChip = () => screen.getByRole("button", { name: "PAX 1.0" });

beforeEach(() => {
  useSettingsStore.getState().updateSettings({ paxDefault: false });
});

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
});

describe("ComponentsLibrary PAX switch", () => {
  it("starts with the menu's PAX default", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    mockFetch();
    renderLibrary();

    expect(paxChip()).toHaveAttribute("aria-pressed", "true");
    expect(
      await screen.findByRole("option", { name: /Federation of Sol/ }),
    ).toBeVisible();
    expect(
      screen.getByRole("option", { name: /Federation of Sol \(PAX\)/ }),
    ).toBeVisible();
  });

  it("shows PAX cards and marks after switching PAX on", async () => {
    mockFetch();
    renderLibrary();
    expect(paxChip()).toHaveAttribute("aria-pressed", "false");
    await screen.findByRole("option", { name: /Federation of Sol/ });

    const user = userEvent.setup();
    await user.click(paxChip());
    expect(
      await screen.findByRole("option", { name: /Federation of Sol \(PAX\)/ }),
    ).toBeVisible();

    await user.click(screen.getByRole("button", { name: /^Units/ }));
    expect(screen.getByText("PAX Fighter I")).toBeVisible();
    expect(screen.getAllByRole("img", { name: "Changed by PAX" }).length).toBeGreaterThan(0);
  });

  it("keeps the selected faction and an open component detail across the PAX toggle", async () => {
    mockFetch({
      ...PAX_PAYLOAD,
      entries: {
        ...PAX_PAYLOAD.entries,
        leaders: {
          ...PAX_PAYLOAD.entries.leaders,
          solagent: {
            id: "solagent",
            name: "PAX Agent",
            abilityText: "PAX agent ability.",
          },
        },
      },
    });
    renderLibrary();
    const user = userEvent.setup();

    await user.click(
      await screen.findByRole("option", { name: /Federation of Sol/ }),
    );
    await user.click(screen.getByRole("button", { name: /Evelyn DeLouis/ }));
    expect(screen.getByText(/You may exhaust this card/)).toBeVisible();

    await user.click(paxChip());

    // Same component, other content set: the detail is still open and now shows PAX text.
    expect(await screen.findByText("PAX agent ability.")).toBeVisible();
    // The faction panel that holds it stayed open too (the old code unmounted it while loading).
    expect(screen.getByText("Complexity: Low")).toBeVisible();
  });

  it("keeps the official cards without marks when PAX is off", async () => {
    const fetchMock = mockFetch();
    renderLibrary();

    await screen.findByRole("option", { name: /Federation of Sol/ });
    expect(screen.queryByText("PAX Fighter I")).toBeNull();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /^Units/ }));
    expect(screen.getByText("Fighter I")).toBeVisible();
    expect(screen.queryByRole("img", { name: "Changed by PAX" })).toBeNull();
    expect(
      fetchMock.mock.calls.map(([url]) => urlOf(url)).some((url) =>
        url.includes("/public/variant-data/"),
      ),
    ).toBe(false);
  });
});

/**
 * Stands in for the start screen: `SetupWizard` owns the content-set hook there and the library
 * is mounted next to it, closed most of the time.
 */
function StartScreenHarness({
  wizardPax,
  libraryOpen,
}: {
  wizardPax: boolean;
  libraryOpen: boolean;
}) {
  useContentSetVariantData(wizardPax);
  return <ComponentsLibrary opened={libraryOpen} onClose={() => undefined} />;
}

function startScreenUi(client: QueryClient, libraryOpen: boolean) {
  return (
    <QueryClientProvider client={client}>
      <StartScreenHarness wizardPax libraryOpen={libraryOpen} />
    </QueryClientProvider>
  );
}

describe("ComponentsLibrary PAX scope on the start screen", () => {
  it("a closed library never clears the wizard's PAX payload", async () => {
    mockFetch();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(startScreenUi(client, false));

    await waitFor(() =>
      expect(variantEntry("units", "fighter")).toBeDefined(),
    );
    rerender(startScreenUi(client, false));
    expect(variantEntry("units", "fighter")).toBeDefined();

    // Opening the library (menu default = official) applies the official content set...
    rerender(startScreenUi(client, true));
    await waitFor(() =>
      expect(variantEntry("units", "fighter")).toBeUndefined(),
    );
    expect(paxChip()).toHaveAttribute("aria-pressed", "false");

    // ...and closing it lets the wizard's still-active hook re-apply PAX on the next render.
    rerender(startScreenUi(client, false));
    await waitFor(() =>
      expect(variantEntry("units", "fighter")).toBeDefined(),
    );
  });

  it("re-reads paxDefault on every open", () => {
    mockFetch();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { rerender } = render(
      <QueryClientProvider client={client}>
        <ComponentsLibrary opened={false} onClose={() => undefined} />
      </QueryClientProvider>,
    );
    expect(screen.queryByRole("button", { name: "PAX 1.0" })).toBeNull();

    rerender(
      <QueryClientProvider client={client}>
        <ComponentsLibrary opened onClose={() => undefined} />
      </QueryClientProvider>,
    );
    expect(paxChip()).toHaveAttribute("aria-pressed", "false");

    rerender(
      <QueryClientProvider client={client}>
        <ComponentsLibrary opened={false} onClose={() => undefined} />
      </QueryClientProvider>,
    );
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    rerender(
      <QueryClientProvider client={client}>
        <ComponentsLibrary opened onClose={() => undefined} />
      </QueryClientProvider>,
    );
    expect(paxChip()).toHaveAttribute("aria-pressed", "true");
  });
});
