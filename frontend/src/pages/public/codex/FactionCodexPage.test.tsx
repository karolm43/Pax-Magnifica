/**
 * Faction Codex pages (T-0481), queried by ARIA role:
 * - `/codex/hacan` shows the faction-name heading, its quote, an Abilities
 *   region (real ability names from the lookup) and leader portraits with
 *   alt text, plus prev/next navigation in the gallery order.
 * - The Voices strip plays through the mocked `sayVoice` on click only.
 * - A faction stubbed without lore renders without the Lore block.
 * - "Try it" appears only where the lab index has a save for the faction.
 * - The gallery filters (search, expansion, complexity) narrow the cards.
 * - With PAX on (menu), gallery, header, leaders strip and summary all show
 *   the PAX variant; from a running game the game's own content set governs
 *   and the menu content-set payload is never fetched.
 * - The Keleres family collapses to one gallery card and one prev/next slot.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes, useLocation, useParams } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { fetchLabIndex, loadLab, openLabGame } from "@/domains/library/labApi";
import { factions as dsFactions } from "@/entities/data/dsCodex";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import {
  setVariantData,
  variantEntry,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { sayVoice } from "@/shared/audio/voices";
import dsClasses from "@/ds/ds.module.css";
import { CodexPage } from "../CodexPage";
import { CodexGallery } from "./CodexGallery";
import { FactionCodexPage } from "./FactionCodexPage";

vi.mock("@/shared/audio/voices", () => ({
  hasVoice: vi.fn(() => true),
  sayVoice: vi.fn(() => true),
  sayTransmission: vi.fn(() => true),
  loadVoices: vi.fn(() => Promise.resolve()),
  voiceCategory: (file: string) => {
    const key = file.replace(/\.[^.]+$/, "").toLowerCase().replace(/[^a-z]/g, "");
    return /^special[a-z]?$/.test(key) ? "special" : key;
  },
  buildVoiceBank: vi.fn((voices: Record<string, string[]>) => {
    const bank: Record<string, Record<string, string[]>> = {};
    for (const [faction, list] of Object.entries(voices)) {
      bank[faction] = {};
      for (const file of list) {
        const key = file.replace(/\.[^.]+$/, "").toLowerCase().replace(/[^a-z]/g, "");
        const category = /^special[a-z]?$/.test(key) ? "special" : key;
        (bank[faction][category] ??= []).push(file);
      }
    }
    return bank;
  }),
}));

vi.mock("@/shared/audio/audioManifest", () => ({
  audioManifest: vi.fn(() =>
    Promise.resolve({
      voices: {
        hacan: ["battle-1.mp3", "battle-2.mp3", "joke1.mp3"],
        sol: [],
      },
      transmissions: [],
      music: {},
      ui: [],
    }),
  ),
  voiceUrl: (faction: string, file: string) => `/static/voices/${faction}/${file}`,
  transmissionUrl: (file: string) => `/static/voices/transmissions/${file}`,
  musicUrl: (mood: string, file: string) => `/static/music/${mood}/${file}`,
}));

vi.mock("@/domains/library/labApi", () => ({
  fetchLabIndex: vi.fn(() => Promise.resolve({})),
  loadLab: vi.fn(() => Promise.resolve({ seat: "p1", content: null })),
  openLabGame: vi.fn(),
}));

function makeFaction(overrides: Partial<FactionInfo>): FactionInfo {
  return {
    id: "hacan",
    name: "The Emirates of Hacan",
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
    leaders: [],
    units: [],
    promissory_notes: [],
    commodities: 6,
    complexity: "Low",
    breakthrough: null,
    starting_units: [],
    ...overrides,
  };
}

const HACAN = makeFaction({
  abilities: ["arbiters", "guild_ships"],
  leaders: ["hacanagent", "hacancommander", "hacanhero"],
  units: ["hacan_flagship", "hacan_mech"],
});
const SOL = makeFaction({
  id: "sol",
  name: "Federation of Sol",
  complexity: "Medium",
  commodities: 4,
});
const ARBOREC = makeFaction({
  id: "arborec",
  name: "The Arborec",
  source: "pok",
  complexity: "High",
  commodities: 3,
});
const ALL = [HACAN, SOL, ARBOREC];

const FIRMAMENT = makeFaction({
  id: "firmament",
  name: "The Firmament",
  source: "thunders_edge",
  leaders: ["firmamentagent", "firmamentcommander", "firmamenthero"],
});
const OBSIDIAN = makeFaction({
  id: "obsidian",
  name: "The Obsidian",
  source: "thunders_edge",
  leaders: ["obsidianagent", "obsidiancommander", "obsidianhero"],
});

const KELERESM = makeFaction({
  id: "keleresm",
  name: "The Council Keleres - Mentak",
  source: "codex3",
  complexity: "Medium",
});
const KELERESX = makeFaction({
  id: "keleresx",
  name: "The Council Keleres - Xxcha",
  source: "codex3",
  complexity: "Medium",
});
const KELERESA = makeFaction({
  id: "keleresa",
  name: "The Council Keleres - Argent",
  source: "codex3",
  complexity: "Medium",
});
const KELERES_ALL = [KELERESM, KELERESX, KELERESA, SOL, HACAN];

function renderCodex(
  faction: FactionInfo,
  factions: readonly FactionInfo[] = ALL,
  pax = false,
) {
  // `FactionSummary` reads its derived-faction preview through React Query.
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/codex/${faction.id}`]}>
        <FactionCodexPage faction={faction} factions={factions} pax={pax} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** Renders the current route as text so navigation is observable by ARIA role. */
function CurrentRoute() {
  const location = useLocation();
  return (
    <span role="status" aria-label="Current route">
      {location.pathname}
      {location.search}
    </span>
  );
}

/** Routed faction page backed by the static test list (T-0683 nav/exit tests). */
function RoutedFactionCodex({ factions = ALL }: { factions?: readonly FactionInfo[] }) {
  const { faction: factionParam } = useParams<{ faction: string }>();
  const faction =
    factions.find((candidate) => candidate.id === factionParam) ?? factions[0];
  return <FactionCodexPage faction={faction} factions={factions} pax={false} />;
}

/** Interactive codex routes: `/codex` gallery marker and `/codex/:faction` page. */
function renderInteractiveCodex(path = "/codex/hacan", chrome?: ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        {chrome}
        <CurrentRoute />
        <Routes>
          <Route path="/codex" element={<h1>Faction gallery</h1>} />
          <Route path="/codex/:faction" element={<RoutedFactionCodex />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** Renders the real `CodexPage` routed, so the content-set wiring is exercised end to end. */
function renderCodexRoute(path: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/codex" element={<CodexPage />} />
          <Route path="/codex/:faction" element={<CodexPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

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

/** PAX payload: renames Sol, changes its complexity and leader list, renames its agent. */
const PAX_PAYLOAD: VariantPayload = {
  variants: [PAX_CONTENT_SET],
  badges: {},
  entries: {
    factions: {
      sol: {
        id: "sol",
        name: "Federation of Sol (PAX)",
        complexity: "PAX Medium",
        leaders: ["solagent"],
      },
    },
    leaders: { solagent: { id: "solagent", name: "PAX Agent" } },
  },
  decks: {},
};

const SOL_SOURCE = makeFaction({
  id: "sol",
  name: "Federation of Sol",
  complexity: "Low",
  leaders: ["solagent", "solcommander"],
});

/** Stubs fetch for the codex routes; returns every requested URL, in order. */
function mockCodexFetch(factions: readonly FactionInfo[]) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = urlOf(input);
      calls.push(url);
      if (url.endsWith("/factions")) return json(factions);
      if (url.includes("/api/public/variant-data/")) return json(PAX_PAYLOAD);
      if (url.includes("/web-data")) return json({ cardPool: { variants: [] } });
      return json({});
    }),
  );
  return calls;
}

function renderGallery(factions: readonly FactionInfo[] = ALL) {
  return render(
    <MemoryRouter initialEntries={["/codex"]}>
      <CodexGallery factions={factions} />
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
  useSettingsStore.getState().updateSettings({ paxDefault: false });
});

beforeEach(() => {
  // The shared portrait/lore layers measure boxes with ResizeObserver (jsdom has none).
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.mocked(fetchLabIndex).mockResolvedValue({});
  vi.mocked(loadLab).mockResolvedValue({ seat: "p1", content: null });
  vi.mocked(openLabGame).mockClear();
  vi.mocked(sayVoice).mockClear();
});

describe("faction codex page", () => {
  it("shows the name heading, quote, Abilities region and leader portraits on /codex/hacan", async () => {
    renderCodex(HACAN);

    expect(
      screen.getByRole("heading", { name: "The Emirates of Hacan" }),
    ).toBeVisible();
    expect(screen.getByText(/no price too great for the Hacan/)).toBeVisible();

    const abilities = screen.getByRole("region", { name: /abilities/i });
    expect(abilities).toHaveTextContent("Arbiters");
    expect(abilities).toHaveTextContent("Guild Ships");
    expect(
      within(abilities).getByRole("heading", { level: 2, name: "Abilities, technology & game start" }),
    ).toBeVisible();

    // Leader art at page size, alt text = the leader's real name from the lookup.
    expect(screen.getByRole("img", { name: "Carth of Golden Sands" })).toBeVisible();
    expect(screen.getByRole("img", { name: "Gila the Silvertongue" })).toBeVisible();
    expect(screen.getByRole("img", { name: "Harrugh Gefhara" })).toBeVisible();
    // Leaders appear once: the summary's leader chips are hidden on this page
    // (hideLeaders), so the only button carrying a leader's name is the strip
    // entry itself (T-0600: it opens the leader detail) — no duplicate chip.
    for (const name of ["Carth of Golden Sands", "Gila the Silvertongue", "Harrugh Gefhara"]) {
      expect(screen.getAllByRole("img", { name })).toHaveLength(1);
      expect(screen.getAllByRole("button", { name: new RegExp(name) })).toHaveLength(1);
    }

    // Prev/next walk the collapsed gallery order (by label), wrapping at the ends:
    // Federation of Sol < The Arborec < The Emirates of Hacan.
    expect(screen.getByRole("link", { name: "Previous faction: The Arborec" })).toHaveAttribute(
      "href",
      "/codex/arborec",
    );
    expect(screen.getByRole("link", { name: "Next faction: Federation of Sol" })).toHaveAttribute(
      "href",
      "/codex/sol",
    );

    // The real hacan lore is long-form text under its own heading.
    expect(screen.getByRole("heading", { name: "Lore" })).toBeVisible();
    expect(await screen.findByText(/unfathomable fortunes were made by the increasingly powerful trading clans/)).toBeVisible();

    // T-0540 reading order: abilities/summary -> leaders -> lore -> voices.
    const before = (a: Node, b: Node) =>
      expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    before(abilities, screen.getByRole("region", { name: "Leaders" }));
    before(screen.getByRole("region", { name: "Leaders" }), screen.getByRole("region", { name: "Lore" }));
    before(
      screen.getByRole("region", { name: "Lore" }),
      await screen.findByRole("region", { name: "Voices" }),
    );
  });

  it("plays a voice clip through sayVoice when its button is clicked", async () => {
    const user = userEvent.setup();
    renderCodex(HACAN);

    const battle = await screen.findByRole("button", { name: /battle voice clip/i });
    expect(screen.getByRole("button", { name: /joke voice clip/i })).toBeVisible();
    // No special clips in the mock manifest: no such button.
    expect(screen.queryByRole("button", { name: /special voice clip/i })).toBeNull();

    await user.click(battle);
    expect(sayVoice).toHaveBeenCalledWith("hacan", "battle");
  });

  it("renders without the lore block for a faction stubbed without lore", async () => {
    const stub = makeFaction({ id: "testfaction", name: "Test Faction" });
    renderCodex(stub, [stub]);

    expect(
      await screen.findByRole("heading", { name: "Test Faction" }),
    ).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Lore" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Lore" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Voices" })).toBeNull();
    // A single-entry list has no neighbours to navigate to.
    expect(screen.queryByRole("navigation", { name: "Faction navigation" })).toBeNull();
  });

  it("shows Try it only where the lab has a save, and loads it on click", async () => {
    const user = userEvent.setup();
    vi.mocked(fetchLabIndex).mockResolvedValue({
      "abilities:arbiters": [
        { file: "arbiters.json", test: "t", seat: "p1", content: null, name: "Arbiters" },
      ],
    });
    renderCodex(HACAN);

    const tryIt = await screen.findByRole("button", { name: /try it/i });
    // The codex button keeps its pre-sharing size (sm); the library default is xs.
    expect(tryIt).toHaveClass(dsClasses.btn_sm);
    expect(tryIt).not.toHaveClass(dsClasses.btn_xs);
    await user.click(tryIt);
    await waitFor(() => expect(loadLab).toHaveBeenCalledWith("abilities:arbiters"));
    expect(openLabGame).toHaveBeenCalledWith("p1");
  });

  it("shows derived Obsidian leaders exactly once in the Firmament preview", async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = urlOf(input);
        if (url.endsWith("/bot/factions/obsidian")) return json(OBSIDIAN);
        return json({});
      }),
    );
    renderCodex(FIRMAMENT, [FIRMAMENT]);

    // Base faction: its leaders fill the strip, once each.
    expect(screen.getByRole("img", { name: "Myru Vos" })).toBeVisible();
    expect(screen.queryByRole("img", { name: "Vos Hollow" })).toBeNull();

    await user.click(screen.getByRole("button", { name: "View Obsidian" }));

    // Derived preview: the strip follows the derived faction, so Obsidian's
    // leaders appear (in the strip) exactly once - not zero times.
    expect(await screen.findByRole("img", { name: "Vos Hollow" })).toBeVisible();
    expect(screen.getAllByRole("img", { name: "Vos Hollow" })).toHaveLength(1);
    expect(screen.getAllByRole("img", { name: "Aroz Hollow" })).toHaveLength(1);
    expect(screen.getAllByRole("img", { name: "Sharsiss Hollow" })).toHaveLength(1);
    // The summary hides its leader chips in the preview too (no duplicates):
    // the only matching button is the strip entry itself (T-0600), exactly
    // once. And the base faction's leaders leave the strip while previewing.
    expect(screen.getAllByRole("button", { name: /Vos Hollow/ })).toHaveLength(1);
    expect(screen.getAllByRole("button", { name: /Aroz Hollow/ })).toHaveLength(1);
    expect(screen.queryByRole("img", { name: "Myru Vos" })).toBeNull();

    // Back to the base faction: its leaders are the strip again, once each.
    await user.click(screen.getByRole("button", { name: /Back to The Firmament/ }));
    expect(screen.getByRole("img", { name: "Myru Vos" })).toBeVisible();
    expect(screen.queryByRole("img", { name: "Vos Hollow" })).toBeNull();
  });

  it("shows no Try it when the lab index has no save for this faction", async () => {
    renderCodex(HACAN);
    // Let the lab effect settle: the button must stay absent, not just not-yet-rendered.
    await waitFor(() => expect(fetchLabIndex).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: /try it/i })).toBeNull();
  });
});

describe("faction codex exits and pinned navigation (T-0683)", () => {
  it("returns to the gallery on a click outside the scene, keeping return context", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex("/codex/hacan?from=game&game=local");

    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/hacan?from=game&game=local",
    );

    await user.click(document.body);

    expect(await screen.findByRole("heading", { name: "Faction gallery" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex?from=game&game=local",
    );
  });

  it("keeps the page open on a click inside the scene side panel", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex();

    await user.click(
      screen.getByRole("region", { name: /abilities and faction components/i }),
    );

    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/hacan",
    );
  });

  it("keeps the page open on a click inside an opened component detail popover", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex();

    await user.click(screen.getByRole("button", { name: /Carth of Golden Sands/ }));
    const detail = await screen.findByText("Tripartite Governor");
    await user.click(detail);

    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/hacan",
    );
  });

  it("keeps the page open on a click on the top bar", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex("/codex/hacan", <header>Faction Codex</header>);

    await user.click(screen.getByText("Faction Codex"));

    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/hacan",
    );
  });

  it("returns to the gallery on Escape", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex();

    await user.keyboard("{Escape}");

    expect(await screen.findByRole("heading", { name: "Faction gallery" })).toBeVisible();
  });

  it("Escape closes an open component popover without leaving the faction page", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex();

    await user.click(screen.getByRole("button", { name: /Carth of Golden Sands/ }));
    expect(await screen.findByText("Tripartite Governor")).toBeVisible();

    await user.keyboard("{Escape}");

    await waitFor(() => expect(screen.queryByText("Tripartite Governor")).toBeNull());
    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/hacan",
    );
  });

  it("moves to the next / previous faction with ArrowRight / ArrowLeft", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex();

    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();

    await user.keyboard("{ArrowRight}");
    expect(await screen.findByRole("heading", { name: "Federation of Sol" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent("/codex/sol");

    await user.keyboard("{ArrowLeft}");
    expect(await screen.findByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/hacan",
    );

    await user.keyboard("{ArrowLeft}");
    expect(await screen.findByRole("heading", { name: "The Arborec" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/arborec",
    );
  });

  it("does not navigate with arrow keys while a component detail popover is open", async () => {
    const user = userEvent.setup();
    renderInteractiveCodex();

    await user.click(screen.getByRole("button", { name: /Carth of Golden Sands/ }));
    expect(await screen.findByText("Tripartite Governor")).toBeVisible();

    await user.keyboard("{ArrowRight}");

    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
      "/codex/hacan",
    );
  });

  it("does not navigate with arrow keys inside a horizontally scrollable strip", () => {
    renderInteractiveCodex();
    const strip = document.createElement("div");
    strip.style.overflowX = "auto";
    const item = document.createElement("button");
    item.textContent = "Strip item";
    strip.appendChild(item);
    document.body.appendChild(strip);
    Object.defineProperty(strip, "scrollWidth", { configurable: true, value: 800 });
    Object.defineProperty(strip, "clientWidth", { configurable: true, value: 400 });
    try {
      item.focus();
      fireEvent.keyDown(item, { key: "ArrowRight" });
      expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
        "/codex/hacan",
      );
    } finally {
      strip.remove();
    }
  });

  it("does not navigate with arrow keys while focus is in a text field", () => {
    renderInteractiveCodex();
    const input = document.createElement("input");
    document.body.appendChild(input);
    try {
      input.focus();
      fireEvent.keyDown(input, { key: "ArrowRight" });
      expect(screen.getByRole("status", { name: "Current route" })).toHaveTextContent(
        "/codex/hacan",
      );
    } finally {
      input.remove();
    }
  });

  it("renders prev/next once, pinned above the scroll container", () => {
    renderInteractiveCodex();

    const nav = screen.getByRole("navigation", { name: "Faction navigation" });
    expect(
      screen.getAllByRole("link", { name: "Previous faction: The Arborec" }),
    ).toHaveLength(1);
    expect(
      screen.getAllByRole("link", { name: "Next faction: Federation of Sol" }),
    ).toHaveLength(1);

    const summary = screen.getByRole("region", {
      name: /abilities and faction components/i,
    });
    const scrollContainer = summary.parentElement;
    expect(scrollContainer).not.toBeNull();
    expect(scrollContainer!.contains(nav)).toBe(false);
    expect(
      nav.compareDocumentPosition(summary) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });
});

describe("codex gallery filters", () => {
  it("narrows the cards by search, expansion and complexity", async () => {
    const user = userEvent.setup();
    renderGallery();

    expect(screen.getByRole("link", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByRole("link", { name: "Federation of Sol" })).toBeVisible();
    expect(screen.getByRole("link", { name: "The Arborec" })).toBeVisible();

    const search = screen.getByLabelText("Search factions");
    await user.type(search, "sol");
    expect(screen.getByRole("link", { name: "Federation of Sol" })).toBeVisible();
    expect(screen.queryByRole("link", { name: "The Emirates of Hacan" })).toBeNull();
    expect(screen.queryByRole("link", { name: "The Arborec" })).toBeNull();

    await user.clear(search);
    await user.click(screen.getByRole("button", { name: "Prophecy of Kings" }));
    expect(screen.getByRole("link", { name: "The Arborec" })).toBeVisible();
    expect(screen.queryByRole("link", { name: "The Emirates of Hacan" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Federation of Sol" })).toBeNull();

    await user.click(screen.getByRole("button", { name: "All expansions" }));
    await user.click(screen.getByRole("button", { name: "Low" }));
    expect(screen.getByRole("link", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.queryByRole("link", { name: "The Arborec" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Federation of Sol" })).toBeNull();
  });

  it("shows an empty state when no faction matches", async () => {
    const user = userEvent.setup();
    renderGallery();
    await user.type(screen.getByLabelText("Search factions"), "zz-no-match");
    expect(screen.getByText("No factions match the current filters.")).toBeVisible();
    expect(screen.queryByRole("link", { name: /Federation of Sol/ })).toBeNull();
  });

  it("words the empty state differently when no filter is set", () => {
    renderGallery([]);
    expect(screen.getByText("No factions are available yet.")).toBeVisible();
    expect(screen.queryByText("No factions match the current filters.")).toBeNull();
  });

  it("collapses the Keleres family to one card linking its first variant", () => {
    renderGallery(KELERES_ALL);
    expect(screen.getByRole("link", { name: "The Council Keleres" })).toHaveAttribute(
      "href",
      "/codex/keleresm",
    );
    expect(screen.queryByRole("link", { name: /Mentak/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Xxcha/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Argent/ })).toBeNull();
  });
});

describe("keleres family page", () => {
  it("takes one prev/next slot for the whole family and switches variants in the summary", () => {
    renderCodex(KELERESX, KELERES_ALL);

    expect(
      screen.getByRole("heading", { name: "The Council Keleres - Xxcha" }),
    ).toBeVisible();

    // Collapsed order by label: Federation of Sol < The Council Keleres < The Emirates of Hacan.
    expect(screen.getByRole("link", { name: "Previous faction: Federation of Sol" })).toHaveAttribute(
      "href",
      "/codex/sol",
    );
    expect(
      screen.getByRole("link", { name: "Next faction: The Emirates of Hacan" }),
    ).toHaveAttribute("href", "/codex/hacan");

    // The summary's variant switch shows all three, with the current one pressed.
    expect(screen.getByRole("button", { name: "Mentak" })).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "Xxcha" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Argent" })).toHaveAttribute("aria-pressed", "false");
  });
});

describe("codex Discordant Stars (PAX only)", () => {
  it("PAX off: no Discordant Stars group and no page for a DS URL", async () => {
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex");

    expect(
      await screen.findByRole("link", { name: "Federation of Sol" }),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: "Discordant Stars" })).toBeNull();
    expect(screen.queryByRole("link", { name: /Tnelis Syndicate/i })).toBeNull();
  });

  it("PAX off: a direct DS URL shows the not-found state", async () => {
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex/tnelis");

    expect(await screen.findByText(/No codex entry for/)).toBeVisible();
    expect(screen.getByText(/tnelis/)).toBeVisible();
  });

  it("PAX on: the gallery shows a Discordant Stars group with 34 factions", async () => {
    const user = userEvent.setup();
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    mockCodexFetch([]);
    renderCodexRoute("/codex");

    const chip = await screen.findByRole("button", { name: "Discordant Stars" });
    await user.click(chip);

    const list = await screen.findByRole("list", { name: "Factions" });
    expect(within(list).getAllByRole("link")).toHaveLength(34);
    expect(Object.keys(dsFactions)).toHaveLength(34);
    expect(
      within(list).getByRole("link", { name: dsFactions.tnelis.name }),
    ).toHaveAttribute("href", "/codex/tnelis");
  });

  it("PAX on: a DS page shows its components, Blue Reverie text and no Try it", async () => {
    const user = userEvent.setup();
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    vi.mocked(fetchLabIndex).mockClear();
    vi.mocked(fetchLabIndex).mockResolvedValue({
      "units:tnelis_mech": [
        { file: "tnelis_mech.json", test: "t", seat: "p1", content: null, name: "Daedalon" },
      ],
    });
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex/tnelis");

    expect(
      await screen.findByRole("heading", { name: dsFactions.tnelis.name }),
    ).toBeVisible();

    const summary = screen.getByRole("region", { name: /abilities and faction components/i });
    for (const text of [
      "Plausible Deniability",
      "Information Brokers",
      "Stealth Corps",
      "Blockade Runner II",
      "Daedalon Flight System",
      "Hidden Hardpoints",
      "Plots Within Plots",
      "Principia Aneris",
      "Daedalon",
    ]) {
      expect(summary).toHaveTextContent(text);
    }

    // Leaders strip resolves the DS leader records and their emoji portraits.
    expect(screen.getByRole("img", { name: "Davish S'Norri" })).toHaveAttribute(
      "src",
      "/static/emojis/leaders/ds/TnelisAgent.png",
    );
    expect(screen.getByRole("img", { name: "Fillipo Rois" })).toBeVisible();
    expect(screen.getByRole("img", { name: "Turra Sveyar" })).toBeVisible();

    // The mech is the Blue Reverie rework (Daedalon text).
    await user.click(screen.getByRole("button", { name: /Daedalon$/ }));
    expect(
      await screen.findByText(/After you move 1 or more destroyers into a non-home system/),
    ).toBeVisible();

    // Display only: no lab save lookup and no "Try it" button.
    expect(fetchLabIndex).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /try it/i })).toBeNull();
  });

  /** A DS page's component detail card shows the DS faction icon (same component as official). */
  function factionIconImg() {
    return screen
      .getAllByRole("img")
      .find((img) => img.getAttribute("src") === "/static/factions/tnelis.png");
  }

  it.each([
    ["faction tech", /Daedalon Flight System/],
    ["promissory note", /Plots Within Plots/],
    ["breakthrough", /Hidden Hardpoints/],
  ])("PAX on: a DS page shows the faction icon on the %s card", async (_kind, name) => {
    const user = userEvent.setup();
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex/tnelis");

    expect(
      await screen.findByRole("heading", { name: dsFactions.tnelis.name }),
    ).toBeVisible();
    await user.click(await screen.findByRole("button", { name }));
    expect(factionIconImg()).toBeDefined();
  });

  it("PAX on: a DS home planet card shows the faction icon", async () => {
    const user = userEvent.setup();
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex/tnelis");

    expect(
      await screen.findByRole("heading", { name: dsFactions.tnelis.name }),
    ).toBeVisible();
    await user.click(screen.getByRole("button", { name: /Discordia/ }));
    // The faction-homeworld flag is decorative (alt=""), so locate it in the
    // opened planet dossier by its type line, then check its image source.
    const typeLine = await screen.findByText("Faction homeworld");
    let node: HTMLElement | null = typeLine;
    let planetIcon: HTMLImageElement | null = null;
    while (node && node !== document.body) {
      const found = node.querySelector<HTMLImageElement>(
        'img[src="/static/factions/tnelis.png"]',
      );
      if (found) {
        planetIcon = found;
        break;
      }
      node = node.parentElement;
    }
    expect(planetIcon).not.toBeNull();
  });

  it("PAX on: Edyn shows the Blue Reverie starting-tech sentence and its Sigil token", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex/edyn");

    expect(
      await screen.findByRole("heading", { name: dsFactions.edyn.name }),
    ).toBeVisible();
    expect(
      screen.getByText("Choose any 2 technologies that have different colors and no prerequisites."),
    ).toBeVisible();
    const summary = screen.getByRole("region", { name: /abilities and faction components/i });
    expect(summary).toHaveTextContent("Sigil token");
  });
});

describe("codex PAX content set", () => {
  it("shows the PAX variant consistently in the gallery with PAX on from the menu", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex");

    expect(
      await screen.findByRole("link", { name: "Federation of Sol (PAX)" }),
    ).toBeVisible();
    expect(screen.queryByRole("link", { name: "Federation of Sol" })).toBeNull();
  });

  it("shows the PAX variant consistently in header, leaders strip and summary", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex/sol");

    // Header (FactionHeader over the stage).
    expect(
      await screen.findByRole("heading", { name: "Federation of Sol (PAX)" }),
    ).toBeVisible();
    // Summary applies the same payload (its own complexity line).
    expect(screen.getByText("Complexity: PAX Medium")).toBeVisible();
    // Leaders strip follows the PAX leader list and the PAX leader name.
    expect(screen.getByRole("img", { name: "PAX Agent" })).toBeVisible();
    expect(screen.queryByRole("img", { name: "Evelyn DeLouis" })).toBeNull();
  });

  it("leaves a running game's content set alone when opened from the game", async () => {
    // Menu default is PAX, and a stale PAX payload sits in the singleton (e.g. from
    // the setup wizard): the game view must not keep or fetch it.
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    setVariantData(PAX_PAYLOAD);
    const calls = mockCodexFetch([SOL_SOURCE]);
    renderCodexRoute("/codex/sol?from=game&game=local");

    expect(
      await screen.findByRole("heading", { name: "Federation of Sol" }),
    ).toBeVisible();
    await waitFor(() => expect(variantEntry("factions", "sol")).toBeUndefined());
    expect(screen.queryByText(/Federation of Sol \(PAX\)/)).toBeNull();
    expect(calls.some((url) => url.includes("/web-data"))).toBe(true);
    expect(calls.some((url) => url.includes("/api/public/variant-data/"))).toBe(false);
    expect(calls.some((url) => url.includes("/public/game/local/variant-data"))).toBe(false);
  });

  it("waits for the running PAX game document before deciding a DS URL is not found", async () => {
    let resolveFactions!: (response: Response) => void;
    const factions = new Promise<Response>((resolve) => {
      resolveFactions = resolve;
    });
    let resolveWebData!: (response: Response) => void;
    const webData = new Promise<Response>((resolve) => {
      resolveWebData = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = urlOf(input);
        if (url.endsWith("/factions")) return factions;
        if (url.includes("/web-data")) return webData;
        if (url.includes("/variant-data")) return json(PAX_PAYLOAD);
        return json({});
      }),
    );
    renderCodexRoute("/codex/tnelis?from=game&game=local");

    // The game document (and with it the PAX flag) is still loading: no false not-found.
    expect(await screen.findByText(/Loading the codex entry for/)).toBeVisible();
    await act(async () => {
      resolveFactions(await json([SOL_SOURCE]));
    });
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(screen.getByText(/Loading the codex entry for/)).toBeVisible();
    expect(screen.queryByText(/No codex entry for/)).toBeNull();

    await act(async () => {
      resolveWebData(await json({ cardPool: { variants: [PAX_CONTENT_SET] } }));
    });
    expect(
      await screen.findByRole("heading", { name: dsFactions.tnelis.name }),
    ).toBeVisible();
  });

  it("waits for the running PAX game document before showing the DS gallery group", async () => {
    let resolveFactions!: (response: Response) => void;
    const factions = new Promise<Response>((resolve) => {
      resolveFactions = resolve;
    });
    let resolveWebData!: (response: Response) => void;
    const webData = new Promise<Response>((resolve) => {
      resolveWebData = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = urlOf(input);
        if (url.endsWith("/factions")) return factions;
        if (url.includes("/web-data")) return webData;
        if (url.includes("/variant-data")) return json(PAX_PAYLOAD);
        return json({});
      }),
    );
    renderCodexRoute("/codex?from=game&game=local");

    expect(await screen.findByText(/Loading the codex/)).toBeVisible();
    await act(async () => {
      resolveFactions(await json([SOL_SOURCE]));
    });
    await new Promise((resolve) => setTimeout(resolve, 10));
    // Still waiting on the game document: the gallery (without DS) must not flash.
    expect(screen.getByText(/Loading the codex/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Discordant Stars" })).toBeNull();

    await act(async () => {
      resolveWebData(await json({ cardPool: { variants: [PAX_CONTENT_SET] } }));
    });
    expect(
      await screen.findByRole("button", { name: "Discordant Stars" }),
    ).toBeVisible();
  });

  it("shows the PAX variant from a running PAX game (from-game, positive)", async () => {
    // PAX-positive counterpart of the test above: the game's own document
    // says the content set is PAX (cardPool.variants), and its variant
    // payload — fetched from the game, not the menu endpoint — governs.
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = urlOf(input);
        calls.push(url);
        if (url.endsWith("/factions")) return json([SOL_SOURCE]);
        if (url.includes("/variant-data")) return json(PAX_PAYLOAD);
        if (url.includes("/web-data")) return json({ cardPool: { variants: [PAX_CONTENT_SET] } });
        return json({});
      }),
    );
    renderCodexRoute("/codex/sol?from=game&game=local");

    expect(
      await screen.findByRole("heading", { name: "Federation of Sol (PAX)" }),
    ).toBeVisible();
    expect(screen.getByText("Complexity: PAX Medium")).toBeVisible();
    expect(screen.getByRole("img", { name: "PAX Agent" })).toBeVisible();
    expect(screen.queryByRole("img", { name: "Evelyn DeLouis" })).toBeNull();
    await waitFor(() =>
      expect(calls.some((url) => url.includes("/public/game/local/variant-data"))).toBe(true),
    );
    expect(calls.some((url) => url.includes("/api/public/variant-data/"))).toBe(false);
  });
});
