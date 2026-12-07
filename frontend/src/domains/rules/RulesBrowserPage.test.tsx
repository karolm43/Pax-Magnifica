/**
 * Rules browser with PAX 1.0 rulings (T-0188): the content set comes from the running game
 * on `?from=game&game=…` and from the PAX chip in the main menu, and in-page navigation keeps
 * the game so the page never reverts to the official rulings mid-browse.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import {
  setVariantData,
  variantEntry,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { RulesBrowserPage } from "./RulesBrowserPage";

const GAME_ID = "abc";

const INDEX = {
  groups: [
    {
      group: "rules",
      label: "Rules",
      entries: [{ slug: "R_movement", title: "Movement", group: "rules" }],
    },
    {
      group: "factions",
      label: "Factions",
      entries: [{ slug: "F_nekro", title: "Nekro Virus", group: "factions" }],
    },
    {
      group: "components",
      label: "Components",
      entries: [{ slug: "C_relics", title: "Relics", group: "components" }],
    },
  ],
};

const OFFICIAL_TOPIC = {
  slug: "C_relics",
  title: "Relics",
  group: "components",
  markdown: "# Relics\n\n## Dominus Orb\n\n- Official point.\n",
  is_empty_note: false,
  pax_headings: [],
};

const PAX_TOPIC = {
  slug: "C_relics",
  title: "Relics",
  group: "components",
  markdown:
    "# Relics\n\n## Dominus Orb\n\n" +
    "- PAX point with a [Nekro](https://www.tirules2.com/F_nekro) link.\n",
  is_empty_note: false,
  pax_headings: [
    { heading: "Dominus Orb", category: "relics", id: "absol_dominusorb" },
  ],
};

const PAX_PAYLOAD: VariantPayload = {
  variants: [PAX_CONTENT_SET],
  badges: {},
  entries: { relics: { absol_dominusorb: { alias: "absol_dominusorb" } } },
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

/** Backend stand-in: rules endpoints, the game document and both variant payloads. */
function mockFetch() {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = urlOf(input);
    if (url.includes("/web-data")) {
      return json({ cardPool: { variants: [PAX_CONTENT_SET] } });
    }
    if (url.includes("/variant-data")) return json(PAX_PAYLOAD);
    if (url.includes("/bot/rules/C_relics")) {
      return json(url.includes(`content_set=${PAX_CONTENT_SET}`) ? PAX_TOPIC : OFFICIAL_TOPIC);
    }
    if (url.includes("/bot/rules")) return json(INDEX);
    return json({});
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function requested(fetchMock: ReturnType<typeof mockFetch>): string[] {
  return fetchMock.mock.calls.map(([input]) => urlOf(input));
}

function renderRules(entry: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/rules" element={<RulesBrowserPage />} />
          <Route path="/rules/:slug" element={<RulesBrowserPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const paxChip = () => screen.getByRole("button", { name: "PAX 1.0" });
const cardMark = () => screen.queryByRole("img", { name: "Changed by PAX" });

beforeEach(() => {
  useSettingsStore.getState().updateSettings({ paxDefault: false });
  // jsdom has no matchMedia; the page only needs a non-matching list.
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  }));
  // jsdom has no Element.scrollTo; `MarkdownView` resets the scroll on topic change.
  Element.prototype.scrollTo = () => undefined;
});

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
});

describe("RulesBrowserPage content set", () => {
  it("reads the running game's content set and its variant data", async () => {
    const fetchMock = mockFetch();
    renderRules(`/rules/C_relics?from=game&game=${GAME_ID}`);

    // The game document resolves after the first paint, so the content swaps to PAX.
    await waitFor(() => expect(screen.getByText(/PAX point/)).toBeVisible());
    expect(cardMark()).toBeVisible();
    // Cold load: the screen fetched the game's variant data itself.
    await waitFor(() => expect(variantEntry("relics", "absol_dominusorb")).toBeDefined());
    expect(requested(fetchMock).some((url) => url.includes("/web-data"))).toBe(true);
    expect(
      requested(fetchMock).some((url) => url.includes(`content_set=${PAX_CONTENT_SET}`)),
    ).toBe(true);
  });

  it("credits the PAX rulings next to the dump attribution", async () => {
    mockFetch();
    renderRules(`/rules/C_relics?from=game&game=${GAME_ID}`);

    await waitFor(() =>
      expect(
        screen.getByText(/Custodian Engine's own PAX 1\.0 rulings/),
      ).toBeVisible(),
    );
  });

  it("starts official in the menu and follows the PAX chip both ways", async () => {
    mockFetch();
    renderRules("/rules/C_relics");

    // Official start: the dump text, no mark, no variant payload.
    expect(await screen.findByText(/Official point/)).toBeVisible();
    expect(paxChip()).toHaveAttribute("aria-pressed", "false");
    expect(cardMark()).toBeNull();
    expect(variantEntry("relics", "absol_dominusorb")).toBeUndefined();

    const user = userEvent.setup();
    await user.click(paxChip());

    // PAX on: the merged topic, the mark and the variant payload for the popovers.
    expect(await screen.findByText(/PAX point/)).toBeVisible();
    expect(paxChip()).toHaveAttribute("aria-pressed", "true");
    expect(cardMark()).toBeVisible();
    await waitFor(() => expect(variantEntry("relics", "absol_dominusorb")).toBeDefined());

    await user.click(paxChip());

    // PAX off: back to the dump and the payload is cleared.
    expect(await screen.findByText(/Official point/)).toBeVisible();
    expect(cardMark()).toBeNull();
    await waitFor(() => expect(variantEntry("relics", "absol_dominusorb")).toBeUndefined());
  });

  it("keeps the game in the index links", async () => {
    mockFetch();
    renderRules(`/rules?from=game&game=${GAME_ID}`);

    const link = await screen.findByRole("link", { name: "Relics" });
    expect(link).toHaveAttribute(
      "href",
      `/rules/C_relics?from=game&game=${GAME_ID}`,
    );
  });

  it("keeps the game in an in-topic link", async () => {
    mockFetch();
    renderRules(`/rules/C_relics?from=game&game=${GAME_ID}`);

    await waitFor(() =>
      expect(screen.getByRole("link", { name: /Nekro/ })).toHaveAttribute(
        "href",
        `/rules/F_nekro?from=game&game=${GAME_ID}`,
      ),
    );
  });
});
