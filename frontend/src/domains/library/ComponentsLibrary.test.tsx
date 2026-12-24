import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FetchJsonError } from "@/api/fetchJson";
import { useContentSetVariantData } from "@/api/useContentSetVariantData";
import type { FactionInfo } from "@/api/useNewGame";
import { PAX_CONTENT_SET, PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import {
  setVariantData,
  variantEntry,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { ComponentsLibrary } from "./ComponentsLibrary";
import type { LabEntry } from "./labApi";

/** The card lab calls the library makes; `vi.mock` below swaps the real module for these. */
const lab = vi.hoisted(() => ({
  fetchLabIndex: vi.fn(),
  loadLab: vi.fn(),
  openLabGame: vi.fn(),
}));

vi.mock("./labApi", () => ({
  fetchLabIndex: lab.fetchLabIndex,
  loadLab: lab.loadLab,
  openLabGame: lab.openLabGame,
}));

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
    abilities: ["versatile", "orbital_drop"],
    faction_tech: [],
    leaders: ["solagent", "solcommander"],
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

function renderLibrary(onClose: () => void = () => undefined) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <ComponentsLibrary opened onClose={onClose} />
    </QueryClientProvider>,
  );
}

const paxChip = () => screen.getByRole("button", { name: PAX_VERSION_LABEL });

beforeEach(() => {
  useSettingsStore.getState().updateSettings({ paxDefault: false });
  // No card lab unless a test says otherwise: the library must look exactly as it always has.
  // The promise stays pending, so a test that never looks at the lab does not update state
  // after it has finished (the library mounts the index request on open).
  lab.fetchLabIndex
    .mockReset()
    .mockReturnValue(new Promise<Record<string, LabEntry[]>>(() => undefined));
  lab.loadLab.mockReset();
  lab.openLabGame.mockReset();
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

  it("marks the generic technologies and unit upgrades changed by PAX, and only those", async () => {
    mockFetch({
      ...PAX_PAYLOAD,
      entries: {
        technologies: {
          st: { alias: "st", name: "Transit Diodes (PAX)", text: "PAX text." },
          inf2: { alias: "inf2", name: "Infantry II (PAX)", text: "PAX text." },
        },
      },
    });
    renderLibrary();
    const user = userEvent.setup();
    await user.click(paxChip());
    await user.click(screen.getByRole("button", { name: /^Technologies/ }));

    const marks = [await screen.findByText("Transit Diodes (PAX)"), screen.getByText("Infantry II (PAX)")].map((title) =>
      within(title).getByRole("img", { name: "Changed by PAX" }),
    );
    expect(screen.getByText("Neural Motivator")).toBeVisible();
    expect(screen.getAllByRole("img", { name: "Changed by PAX" })).toEqual(marks);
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
    expect(screen.queryByRole("button", { name: PAX_VERSION_LABEL })).toBeNull();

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

/** A save of one action card, in the lab index shape (`"<category>:<id>"` -> saves). */
const FLANK_SPEED_SAVE: LabEntry = {
  file: "action_cards__fs1__test_flank_speed.db",
  test: "tests/factions/test_flows_sol.py::test_flank_speed",
  seat: "p1",
  content: "official",
  name: "action_cards__fs1__test_flank_speed-0badf00d",
};

/** Opens the library on a deck section (the faction list is the default one). */
async function openDeck(name: RegExp) {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name }));
  return user;
}

function card(name: string): HTMLElement {
  const article = screen.getByText(name).closest("article");
  if (!article) throw new Error(`no card article around ${name}`);
  return article;
}

describe("ComponentsLibrary card lab", () => {
  it("shows Try it only where a save exists, loads that save and opens the game as its seat", async () => {
    lab.fetchLabIndex.mockResolvedValue({ "action_cards:fs1": [FLANK_SPEED_SAVE] });
    lab.loadLab.mockResolvedValue({ seat: "p1", content: "official" });
    const onClose = vi.fn();
    renderLibrary(onClose);

    const user = await openDeck(/^Action cards/);
    await screen.findByText("Flank Speed");

    // Indexed key: the button; a card without a save keeps just the quiet hint.
    const tryIt = within(card("Flank Speed")).getByRole("button", {
      name: /try it/i,
    });
    expect(within(card("Ancient Burial Sites")).queryByRole("button", { name: /try it/i })).toBeNull();
    expect(within(card("Ancient Burial Sites")).getByText("No scenario yet")).toBeVisible();

    await user.click(tryIt);

    await waitFor(() => expect(lab.loadLab).toHaveBeenCalledWith("action_cards:fs1"));
    expect(lab.openLabGame).toHaveBeenCalledWith("p1");
    expect(onClose).toHaveBeenCalled();
    // The window closes first, then the table opens.
    expect(onClose.mock.invocationCallOrder[0]).toBeLessThan(
      lab.openLabGame.mock.invocationCallOrder[0],
    );
  });

  it("changes nothing when the lab has no saves", async () => {
    lab.fetchLabIndex.mockResolvedValue({});
    renderLibrary();
    await openDeck(/^Action cards/);
    await screen.findByText("Flank Speed");

    expect(screen.queryByRole("button", { name: /try it/i })).toBeNull();
    expect(screen.queryByText("No scenario yet")).toBeNull();
  });

  it("changes nothing when the index cannot be read (no lab folder, no server)", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    // What `fetchJson` throws today: player text with the status kept off the message.
    lab.fetchLabIndex.mockRejectedValue(
      new FetchJsonError("The server does not know that action - refresh the page.", 404),
    );
    renderLibrary();
    await openDeck(/^Action cards/);
    await screen.findByText("Flank Speed");

    expect(screen.queryByRole("button", { name: /try it/i })).toBeNull();
    expect(screen.queryByText("No scenario yet")).toBeNull();
    expect(warn).toHaveBeenCalledWith(
      "Card lab index unavailable:",
      expect.any(Error),
    );
    warn.mockRestore();
  });

  it("shows the hint only in a deck the lab covers (a faction-only lab adds no noise)", async () => {
    // The built lab holds faction components only: deck cards get neither a button nor a hint.
    lab.fetchLabIndex.mockResolvedValue({
      "abilities:ambush": [{ ...FLANK_SPEED_SAVE, file: "abilities__ambush.db" }],
    });
    renderLibrary();
    await openDeck(/^Action cards/);
    await screen.findByText("Flank Speed");

    expect(screen.queryByRole("button", { name: /try it/i })).toBeNull();
    expect(screen.queryByText("No scenario yet")).toBeNull();
  });

  it("shows the server's message when the save cannot be loaded, and stays in the library", async () => {
    lab.fetchLabIndex.mockResolvedValue({ "action_cards:fs1": [FLANK_SPEED_SAVE] });
    lab.loadLab.mockRejectedValue(
      new Error(
        "The card lab replaces the whole game file and its seats, so it is disabled in a network game; load it on the host's local server instead.",
      ),
    );
    const onClose = vi.fn();
    renderLibrary(onClose);
    const user = await openDeck(/^Action cards/);
    await screen.findByText("Flank Speed");

    await user.click(
      within(card("Flank Speed")).getByRole("button", { name: /try it/i }),
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/disabled in a network game/i);
    expect(screen.getByText("Cannot open that scenario")).toBeVisible();
    expect(onClose).not.toHaveBeenCalled();
    expect(lab.openLabGame).not.toHaveBeenCalled();
    // The library is still usable: the button is no longer busy, the section is still open.
    expect(
      within(card("Flank Speed")).getByRole("button", { name: /try it/i }),
    ).toBeEnabled();
  });

  it("clears the previous error when another card is tried", async () => {
    lab.fetchLabIndex.mockResolvedValue({ "action_cards:fs1": [FLANK_SPEED_SAVE] });
    lab.loadLab.mockRejectedValueOnce(new Error("No lab save for 'action_cards:fs1'."));
    lab.loadLab.mockResolvedValueOnce({ seat: "p1", content: "official" });
    renderLibrary();
    const user = await openDeck(/^Action cards/);
    await screen.findByText("Flank Speed");

    await user.click(
      within(card("Flank Speed")).getByRole("button", { name: /try it/i }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(/no lab save/i);

    await user.click(
      within(card("Flank Speed")).getByRole("button", { name: /try it/i }),
    );
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(lab.openLabGame).toHaveBeenCalledWith("p1");
  });
});

/** A faction chip's `PaxTagged` wrapper, marked with its `category:id` identity. */
function factionChip(category: string, id: string): HTMLElement {
  const chip = document.querySelector(`[data-detail="${category}:${id}"]`);
  if (!chip) throw new Error(`no faction chip for ${category}:${id}`);
  return chip as HTMLElement;
}

describe("ComponentsLibrary faction card lab", () => {
  it("shows Try it only on faction components with a save and loads that save", async () => {
    lab.fetchLabIndex.mockResolvedValue({
      "abilities:versatile": [
        { ...FLANK_SPEED_SAVE, file: "abilities__versatile.db" },
      ],
      "leaders:solagent": [
        { ...FLANK_SPEED_SAVE, file: "leaders__solagent.db" },
      ],
    });
    lab.loadLab.mockResolvedValue({ seat: "p1", content: "official" });
    mockFetch();
    const onClose = vi.fn();
    renderLibrary(onClose);

    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("option", { name: /Federation of Sol/ }),
    );
    await screen.findByRole("button", { name: /Versatile/ });

    // The lab has a save for one ability and one leader: their chips get the button...
    expect(
      within(factionChip("abilities", "versatile")).getByRole("button", {
        name: /try it/i,
      }),
    ).toBeVisible();
    expect(
      within(factionChip("leaders", "solagent")).getByRole("button", {
        name: /try it/i,
      }),
    ).toBeVisible();
    // ...their neighbours in the same rows have no save and no button.
    expect(
      within(factionChip("abilities", "orbital_drop")).queryByRole("button", {
        name: /try it/i,
      }),
    ).toBeNull();
    expect(
      within(factionChip("leaders", "solcommander")).queryByRole("button", {
        name: /try it/i,
      }),
    ).toBeNull();

    await user.click(
      within(factionChip("abilities", "versatile")).getByRole("button", {
        name: /try it/i,
      }),
    );

    await waitFor(() =>
      expect(lab.loadLab).toHaveBeenCalledWith("abilities:versatile"),
    );
    expect(lab.openLabGame).toHaveBeenCalledWith("p1");
    expect(onClose).toHaveBeenCalled();
  });

  it("shows no Try it on faction components when the lab has no saves", async () => {
    lab.fetchLabIndex.mockResolvedValue({});
    mockFetch();
    renderLibrary();

    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("option", { name: /Federation of Sol/ }),
    );
    expect(
      await screen.findByRole("button", { name: /Versatile/ }),
    ).toBeVisible();

    expect(screen.queryByRole("button", { name: /try it/i })).toBeNull();
    expect(screen.queryByText("No scenario yet")).toBeNull();
  });
});
