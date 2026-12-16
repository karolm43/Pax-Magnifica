/**
 * Rules browser with PAX 1.0 rulings (T-0188, T-0195): the content set comes from the running
 * game on `?from=game&game=…` and from the local PAX default in the main menu. There is no
 * separate PAX tab: a PAX-only topic sits in its normal group with the gold seal.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PAX_CONTENT_SET, PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import {
  setVariantData,
  variantEntry,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { RulesBrowserPage } from "./RulesBrowserPage";

const GAME_ID = "abc";

const BASE_GROUPS = [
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
];

const INDEX = { groups: BASE_GROUPS };

// PAX-only component topic: same group as the other component topics, marked with the seal.
const PAX_INDEX = {
  groups: BASE_GROUPS.map((group) =>
    group.group === "components"
      ? {
          ...group,
          entries: [
            { slug: "C_leaders", title: "Leaders", group: "components", pax_only: true },
            ...group.entries,
          ],
        }
      : group,
  ),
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
    if (url.includes("/bot/rules/R_movement")) {
      return json({ ...OFFICIAL_TOPIC, slug: "R_movement", title: "Movement" });
    }
    if (url.includes("/bot/rules/C_relics")) {
      return json(url.includes(`content_set=${PAX_CONTENT_SET}`) ? PAX_TOPIC : OFFICIAL_TOPIC);
    }
    if (url.includes("/bot/rules")) {
      return json(url.includes("content_set=") ? PAX_INDEX : INDEX);
    }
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

const headingMark = () => screen.queryByRole("img", { name: `${PAX_VERSION_LABEL} ruling` });
const paxTab = () => screen.queryByRole("button", { name: PAX_VERSION_LABEL });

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
    expect(headingMark()).toBeVisible();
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
        screen.getByText(
          `Sections marked with the PAX symbol are Custodian Engine's own ${PAX_VERSION_LABEL} rulings.`,
        ),
      ).toBeVisible(),
    );
  });

  it("has no PAX tab and marks a PAX-only topic inside its group", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true });
    const fetchMock = mockFetch();
    renderRules("/rules");
    expect(await screen.findByRole("link", { name: "Rules" })).toHaveAttribute("aria-current", "page");
    await waitFor(() => expect(requested(fetchMock).some(url => url.includes("/bot/rules/R_movement"))).toBe(true));

    const leaders = await screen.findByRole("link", { name: /Leaders/ });
    expect(leaders).toBeVisible();
    expect(
      leaders.querySelector(`[role='img'][aria-label='${PAX_VERSION_LABEL} rulings']`),
    ).not.toBeNull();
    expect(paxTab()).toBeNull();
  });

  it("starts official in the menu when the local PAX default is off", async () => {
    const fetchMock = mockFetch();
    renderRules("/rules/C_relics");

    expect(await screen.findByText(/Official point/)).toBeVisible();
    expect(headingMark()).toBeNull();
    expect(screen.queryByRole("link", { name: /Leaders/ })).toBeNull();
    expect(paxTab()).toBeNull();
    expect(requested(fetchMock).some((url) => url.includes("content_set="))).toBe(false);
    expect(variantEntry("relics", "absol_dominusorb")).toBeUndefined();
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

  it("a 404 topic fetch shows the missing-topic alert, not the generic read error", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = urlOf(input);
      if (url.includes("/bot/rules/R_missing")) {
        // `fetchJson` throws FetchJsonError: player text without the code, status on the error.
        return Promise.resolve(
          new Response('{"detail":"No such topic."}', {
            status: 404,
            statusText: "Not Found",
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/bot/rules")) {
        return json(url.includes("content_set=") ? PAX_INDEX : INDEX);
      }
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    renderRules("/rules/R_missing");

    // The ds Alert exposes role="alert" without an accessible name; assert by role + text.
    const alert = await screen.findByRole("alert");
    expect(alert).toBeVisible();
    expect(alert).toHaveTextContent("Topic not found");
    expect(alert).not.toHaveTextContent("Content load error");
    // The index stays available next to the alert (Req 3.6/6.3).
    expect(await screen.findByRole("link", { name: "Movement" })).toBeVisible();
  });

  it("keeps the game in an in-topic link", async () => {
    mockFetch();
    renderRules(`/rules/C_relics?from=game&game=${GAME_ID}`);

    await waitFor(() =>
      // The index link is "Nekro Virus"; the in-topic link is exactly "Nekro".
      expect(screen.getByRole("link", { name: "Nekro" })).toHaveAttribute(
        "href",
        `/rules/F_nekro?from=game&game=${GAME_ID}`,
      ),
    );
  });
});
