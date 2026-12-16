/**
 * Public reference pages (T-0480): each shareable route renders its heading,
 * `/library/<section>/<id>` preselects the section content, selection syncs
 * back to the URL, and Back honours `?from=game` like the rules browser.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  MemoryRouter,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { CodexPage } from "./CodexPage";
import { LibraryPage } from "./LibraryPage";
import { NewsPage } from "./NewsPage";
import { RoundPage } from "./RoundPage";

/** No card lab in these tests: the index request stays pending (as in the library tests). */
vi.mock("@/domains/library/labApi", () => ({
  fetchLabIndex: vi.fn(() => new Promise<never>(() => undefined)),
  loadLab: vi.fn(),
  openLabGame: vi.fn(),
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

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

function mockFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.href
            : input.url;
      if (url.endsWith("/factions")) return json(FACTIONS);
      return json({});
    }),
  );
}

/**
 * Test-only navigation to the same deck section with a different `:id`, so a
 * test can change the URL id while the deck section stays mounted.
 */
function RouteChanger() {
  const navigate = useNavigate();
  return (
    <button
      type="button"
      onClick={() => navigate("/library/action/zz-no-match")}
    >
      Switch deck id
    </button>
  );
}

/** Shows the current URL, so tests can assert selection-to-URL sync. */
function LocationProbe() {
  const { pathname, search } = useLocation();
  return <output data-testid="current-path">{`${pathname}${search}`}</output>;
}

function renderAt(path: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <LocationProbe />
        <RouteChanger />
        <Routes>
          <Route path="/" element={<h1>Home</h1>} />
          <Route path="/game" element={<h1>Game table</h1>} />
          <Route path="/codex" element={<CodexPage />} />
          <Route path="/codex/:faction" element={<CodexPage />} />
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/library/:section" element={<LibraryPage />} />
          <Route path="/library/:section/:id" element={<LibraryPage />} />
          <Route path="/round" element={<RoundPage />} />
          <Route path="/news" element={<NewsPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  useSettingsStore.getState().updateSettings({ paxDefault: false });
  mockFetch();
});

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
});

describe("public page routes", () => {
  it("renders the codex shell, with the faction named on /codex/:faction", () => {
    renderAt("/codex");
    expect(screen.getByRole("heading", { name: "Faction Codex" })).toBeVisible();
  });

  it("renders the codex shell for a faction path", () => {
    renderAt("/codex/hacan");
    expect(screen.getByRole("heading", { name: "Faction Codex" })).toBeVisible();
    expect(screen.getByRole("paragraph")).toHaveTextContent(/hacan/);
  });

  it("renders what's new", () => {
    renderAt("/news");
    expect(screen.getByRole("heading", { name: "What's new" })).toBeVisible();
  });

  it("renders the round guide: the round chapter, then the phase chapters in order", () => {
    renderAt("/round");
    expect(screen.getByRole("heading", { name: "How a round works" })).toBeVisible();
    const headings = screen
      .getAllByRole("heading", { level: 2 })
      .map((heading) => heading.textContent);
    expect(headings).toEqual([
      "A game round",
      "Strategy phase",
      "Action phase",
      "Tactical action",
      "Strategy Cards & secondaries",
      "Combat",
      "Status phase",
      "Agenda phase",
    ]);
  });

  it("renders the library page with the same content as the modal", async () => {
    renderAt("/library");
    expect(
      screen.getByRole("heading", { name: "Components library" }),
    ).toBeVisible();
    expect(
      await screen.findByRole("option", { name: /Federation of Sol/ }),
    ).toBeVisible();
    expect(screen.getByRole("button", { name: PAX_VERSION_LABEL })).toBeVisible();
  });

  it("preselects the faction named by /library/factions/:id", async () => {
    renderAt("/library/factions/sol");
    const option = await screen.findByRole("option", {
      name: /Federation of Sol/,
    });
    await waitFor(() => expect(option).toHaveAttribute("aria-selected", "true"));
    expect(screen.getByText("Complexity: Low")).toBeVisible();
  });

  it("preselects a deck card named by /library/:section/:id (alias search)", async () => {
    renderAt("/library/action/fs1");
    expect(await screen.findByText("Flank Speed")).toBeVisible();
    expect(screen.queryByText("Ancient Burial Sites")).toBeNull();
  });

  it("accepts the plural section spelling of the shareable example (/library/relics/...)", async () => {
    renderAt("/library/relics");
    expect(
      await screen.findByRole("heading", { name: "Relics" }),
    ).toBeVisible();
  });

  it("syncs section and faction selection back to the URL", async () => {
    renderAt("/library");
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("option", { name: /Federation of Sol/ }),
    );
    await waitFor(() =>
      expect(screen.getByTestId("current-path")).toHaveTextContent(
        "/library/factions/sol",
      ),
    );

    await user.click(screen.getByRole("button", { name: /^Units/ }));
    await waitFor(() =>
      expect(screen.getByTestId("current-path")).toHaveTextContent("/library/units"),
    );
  });

  // Attempt 2 SHOULD_FIX: a `:id` is only meaningful inside its own section.
  it("does not carry a deck :id into Factions when switching sections", async () => {
    renderAt("/library/action/fs1");
    const user = userEvent.setup();
    expect(await screen.findByText("Flank Speed")).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Factions" }));

    await waitFor(() =>
      expect(screen.getByTestId("current-path")).toHaveTextContent("/library/factions"),
    );
    expect(screen.getByTestId("current-path")).not.toHaveTextContent("fs1");
    const sol = await screen.findByRole("option", { name: /Federation of Sol/ });
    // The first faction opens by default, without inheriting the deck id.
    expect(sol).toHaveAttribute("aria-selected", "true");
  });

  it("keeps the :id when re-clicking the section already open", async () => {
    renderAt("/library/action/fs1");
    const user = userEvent.setup();
    expect(await screen.findByText("Flank Speed")).toBeVisible();

    await user.click(screen.getByRole("button", { name: /^Action cards/ }));

    expect(screen.getByTestId("current-path")).toHaveTextContent("/library/action/fs1");
    expect(screen.getByText("Flank Speed")).toBeVisible();
  });

  it("updates the deck search when the :id changes in the same section", async () => {
    renderAt("/library/action/fs1");
    const user = userEvent.setup();
    expect(await screen.findByText("Flank Speed")).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Switch deck id" }));

    expect(
      await screen.findByText(/No cards match “zz no match”/),
    ).toBeVisible();
    expect(screen.queryByText("Flank Speed")).toBeNull();
  });

  it("clears the :id from the URL when the user edits the deck search", async () => {
    renderAt("/library/action/fs1");
    const user = userEvent.setup();
    expect(await screen.findByText("Flank Speed")).toBeVisible();

    const search = screen.getByRole("textbox", { name: "Search action cards" });
    await user.clear(search);
    await user.type(search, "Flank");

    await waitFor(() =>
      expect(screen.getByTestId("current-path")).toHaveTextContent("/library/action"),
    );
    expect(screen.getByTestId("current-path")).not.toHaveTextContent("fs1");
    // The typed query survives the URL cleanup and still filters the deck.
    expect(search).toHaveValue("Flank");
    expect(screen.getByText("Flank Speed")).toBeVisible();
    expect(screen.queryByText("Ancient Burial Sites")).toBeNull();
  });

  it("falls back to Factions for an unknown :section, without crashing", async () => {
    renderAt("/library/nonsense");
    expect(
      await screen.findByRole("option", { name: /Federation of Sol/ }),
    ).toBeVisible();
  });

  it("selects no faction for an unknown :id in Factions", async () => {
    renderAt("/library/factions/nope");
    const sol = await screen.findByRole("option", { name: /Federation of Sol/ });
    expect(sol).toHaveAttribute("aria-selected", "false");
  });

  it("shows the deck empty state for an unknown :id (no crash)", async () => {
    renderAt("/library/action/zzzz");
    expect(await screen.findByText(/No cards match “zzzz”/)).toBeVisible();
  });

  it("renders the codex shell for an unknown :faction", () => {
    renderAt("/codex/nope");
    expect(screen.getByRole("heading", { name: "Faction Codex" })).toBeVisible();
    expect(screen.getByRole("paragraph")).toHaveTextContent(/nope/);
  });

  it("Back with ?from=game returns to the game table", async () => {
    renderAt("/news?from=game&game=local");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Back to game" }));
    expect(
      await screen.findByRole("heading", { name: "Game table" }),
    ).toBeVisible();
  });

  it("Back without the game context returns to the main menu", async () => {
    renderAt("/news");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Main menu" }));
    expect(await screen.findByRole("heading", { name: "Home" })).toBeVisible();
  });
});
