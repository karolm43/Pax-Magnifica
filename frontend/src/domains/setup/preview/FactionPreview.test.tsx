/**
 * Router-free `FactionPreview` (T-0525), queried by ARIA role and rendered
 * WITHOUT a router (that is the point of the extraction):
 * - lore, voices, the leaders strip (once) and the summary render for a faction;
 * - header/footer slots render caller-owned content around the composition.
 * - a PAX variant payload passes through (header, leaders and summary agree).
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { sayVoice } from "@/shared/audio/voices";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import {
  setVariantData,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { FactionPreview } from "./FactionPreview";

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
  uiUrl: (file: string) => `/static/extra/sfx/ui/${file}`,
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
const ALL = [HACAN, SOL];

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

function renderPreview(props: Partial<Parameters<typeof FactionPreview>[0]> = {}) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  // No router on purpose: FactionPreview must render without one.
  return render(
    <QueryClientProvider client={client}>
      <FactionPreview factionId="hacan" factions={ALL} {...props} />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.mocked(sayVoice).mockClear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
});

describe("FactionPreview", () => {
  it("renders lore, voices, leaders once and the summary for a faction", async () => {
    renderPreview({
      headerSlot: <p>Header slot content</p>,
      footerSlot: <p>Footer slot content</p>,
    });

    expect(screen.getByRole("heading", { name: "The Emirates of Hacan" })).toBeVisible();
    expect(screen.getByText(/no price too great for the Hacan/)).toBeVisible();
    expect(screen.getByText("Header slot content")).toBeVisible();
    expect(screen.getByText("Footer slot content")).toBeVisible();

    // Lore (real long-form text under its own heading).
    expect(screen.getByRole("heading", { name: "Lore" })).toBeVisible();
    expect(await screen.findByText(/Soon the Hacan became masters of trade/)).toBeVisible();

    // Voices strip (the mocked manifest has battle + joke clips for hacan).
    expect(await screen.findByRole("button", { name: /battle voice clip/i })).toBeVisible();
    expect(screen.getByRole("button", { name: /joke voice clip/i })).toBeVisible();

    // Leaders appear once: the strip art, and no duplicated summary chips.
    // Each strip entry IS the chip (T-0600): a button opening the leader detail.
    for (const name of ["Carth of Golden Sands", "Gila the Silvertongue", "Harrugh Gefhara"]) {
      expect(screen.getAllByRole("img", { name })).toHaveLength(1);
      expect(screen.getByRole("button", { name: new RegExp(name) })).toBeVisible();
    }

    // Summary content.
    const abilities = screen.getByRole("region", { name: /abilities/i });
    expect(abilities).toHaveTextContent("Arbiters");
    expect(abilities).toHaveTextContent("Guild Ships");
  });

  // T-0540: the preview reads top-down abilities/summary -> leaders -> lore ->
  // voices (header slot first) in BOTH layouts, and in the scene the faction
  // quote sits above the portrait, inside the portrait column itself.
  it.each(["page", "scene"] as const)(
    "orders summary -> leaders -> lore -> voices in the %s layout (T-0540)",
    async (layout) => {
      renderPreview({
        layout,
        headerSlot: <p>Header slot content</p>,
      });

      const summaryRegion = screen.getByRole("region", { name: /abilities/i });
      const leadersRegion = screen.getByRole("region", { name: "Leaders" });
      const loreRegion = screen.getByRole("region", { name: "Lore" });
      const voicesRegion = await screen.findByRole("region", { name: "Voices" });
      const headerSlot = screen.getByText("Header slot content");

      const before = (a: Node, b: Node) =>
        expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      before(headerSlot, summaryRegion);
      before(summaryRegion, leadersRegion);
      before(leadersRegion, loreRegion);
      before(loreRegion, voicesRegion);
    },
  );

  it("puts the quote above the portrait in the portrait column (scene, T-0540)", () => {
    const { container } = renderPreview({ layout: "scene" });

    const heading = screen.getByRole("heading", { name: "The Emirates of Hacan" });
    const portrait = container.querySelector('img[src^="/faction_portraits/"]');
    expect(portrait).not.toBeNull();

    // Quote block precedes the portrait in the column...
    expect(
      heading.compareDocumentPosition(portrait!) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    // ...and shares a column container with it that does not hold the side
    // column's summary (the portrait column, not the whole preview root).
    let column: Element | null = heading.parentElement;
    while (column && !column.contains(portrait)) column = column.parentElement;
    expect(column).not.toBeNull();
    expect(
      column!.contains(screen.getByRole("region", { name: /abilities/i })),
    ).toBe(false);
  });

  it("passes a PAX variant payload through to header, leaders and summary", async () => {
    setVariantData(PAX_PAYLOAD);
    renderPreview({ factionId: "sol", factions: [SOL_SOURCE], pax: true });

    expect(
      await screen.findByRole("heading", { name: "Federation of Sol (PAX)" }),
    ).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Federation of Sol" })).toBeNull();
    // Summary applies the same payload (its own complexity line).
    expect(screen.getByText("Complexity: PAX Medium")).toBeVisible();
    // Leaders strip follows the PAX leader list and the PAX leader name.
    expect(screen.getByRole("img", { name: "PAX Agent" })).toBeVisible();
    expect(screen.queryByRole("img", { name: "Evelyn DeLouis" })).toBeNull();
  });

  // T-0600: a leader chip in the strip opens the shared leader detail card
  // (`LeaderDetailsCard`, as `LeaderChip` shows in game) in BOTH variants —
  // page (lobby preview) and scene (Codex page / preview modal).
  it.each(["page", "scene"] as const)(
    "opens the leader detail on clicking a leader chip (%s layout, T-0600)",
    async (layout) => {
      renderPreview({ layout });

      fireEvent.click(
        screen.getByRole("button", { name: /Carth of Golden Sands/ }),
      );

      // Hacan agent's detail: title meta + ability text from LeaderDetailsCard.
      expect(await screen.findByText("Tripartite Governor")).toBeVisible();
      expect(
        screen.getByText(/gain 2 commodities or replenish another player/),
      ).toBeVisible();
    },
  );

  it("renders nothing for an unknown faction id", () => {
    renderPreview({ factionId: "no-such-faction", factions: ALL });
    expect(screen.queryByRole("heading", { name: "The Emirates of Hacan" })).toBeNull();
    expect(screen.queryByRole("region", { name: /abilities/i })).toBeNull();
  });
});
