import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { useState } from "react";
import { useAppStore } from "@/state/appStore";
import { beforeEach, describe, expect, it, vi } from "vitest";

/*
 * T-0492: the hand dock clears its neighbours.
 *  - PT-07: the hand-limit hint is a row of the dock header (it counts in --hand-dock-clear), not a
 *    floating plate over a decision window's Confirm row.
 *  - PT-08: a fan wider than the dock fades out at the right edge and offers a "+N more" button.
 */

const HAND = Array.from({ length: 10 }, (_, i) => `ac${i}`);

const mockDesk = vi.hoisted(() => ({
  player: {
    discordId: "p1",
    faction: "sol",
    flexibleDisplayName: "Player One",
    techs: [] as string[],
    relics: [] as string[],
    exhaustedRelics: [] as string[],
    frontierCards: [] as string[],
    planets: [] as string[],
    pseudoPlanets: [] as {
      id: string;
      relic: string;
      name: string;
      resources: number;
      influence: number;
      exhausted: boolean;
      spendable: boolean;
    }[],
    exhaustedPlanets: [] as string[],
    exhaustedPlanetAbilities: [] as string[],
  },
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mockDesk.player,
}));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({
    data: { actionCards: HAND, secretObjectives: [], promissoryNotes: [], claimableObjectives: [] },
  }),
}));
const mockHandLimit = vi.hoisted(() => ({ discard: 0, handLimit: 7 }));
vi.mock("@/api/useActionCard", () => ({
  postDiscardExcess: vi.fn(),
  useActionCardPlayability: () => ({ data: {} }),
  useHandLimit: () => ({ data: mockHandLimit }),
}));
vi.mock("@/api/useRelics", () => ({ useRelicPlayability: () => ({ data: undefined }) }));
vi.mock("@/api/useFactionComponents", () => ({
  usePromissoryPlayability: () => ({ data: undefined }),
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: {} }) }));
vi.mock("@/api/fetchJson", () => ({ fetchJson: () => Promise.resolve({ components: [] }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => undefined }));
vi.mock("@/hooks/useFactionColors", () => ({ useFactionColors: () => ({}) }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/domains/navigation/useTableView", () => ({ useTableView: () => "map" }));
vi.mock("@/domains/navigation/cleanView", () => ({ leaveCleanView: () => {} }));
vi.mock("@/shared/audio/uiSounds", () => ({ playUi: () => {} }));
vi.mock("./useDockCovered", () => ({ useDockCovered: () => false }));
vi.mock("./UndoControls", () => ({ UndoControls: () => null }));
vi.mock("./HoldControls", () => ({ HoldControls: () => null }));
vi.mock("./BoostsButton", () => ({ BoostsButton: () => null }));
vi.mock("./SecondaryQueueChip", () => ({ SecondaryQueueChip: () => null }));
vi.mock("./ReactionPauseBanner", () => ({ ReactionPauseBanner: () => null }));
vi.mock("./HeldPlayBanner", () => ({ HeldPlayBanner: () => null }));
vi.mock("./ReactionBannerShell", () => ({ ReactionBannerStack: () => null }));
vi.mock("./ClaimableObjectivesBanner", () => ({ ClaimableObjectivesBanner: () => null }));
vi.mock("./reactionPlayables", () => ({
  reactionPlayables: () => [],
  useDismissedReactionKeys: () => [],
}));
vi.mock("./reactionReady", () => ({ readyReactions: () => [] }));
vi.mock("@/domains/relics/RelicForgePanel", () => ({ RelicForgePanel: () => null }));
vi.mock("@/domains/player/components/Tech", () => ({ Tech: () => null }));
vi.mock("@/domains/game-shell/components/TurnControls/ActionCardPlayModal", () => ({
  ActionCardPlayModal: () => null,
}));
vi.mock("@/domains/game-shell/components/TurnControls/FactionComponentUseModal", () => ({
  FactionComponentUseModal: () => null,
}));
vi.mock("./HandCard", async (importActual) => ({
  ...(await importActual<typeof import("./HandCard")>()),
  HandCard: ({ id }: { id: string }) => <button type="button">{id}</button>,
}));
// The planet card itself has its own tests (`shared/ui/PlanetCard`); here it is a button named
// after the planet, carrying the exhausted state the dock passed to it.
vi.mock("@/domains/player/components/PlanetCard", async () => {
  const { getPlanetData } = await import("@/entities/lookup/planets");
  return {
    PlanetCard: ({
      planetId,
      isExhausted,
      picked,
      onPick,
    }: {
      planetId: string;
      isExhausted?: boolean;
      picked?: boolean;
      onPick?: () => void;
    }) => (
      <button
        type="button"
        aria-label={getPlanetData(planetId)?.name ?? planetId}
        data-exhausted={isExhausted ? "true" : undefined}
        aria-pressed={onPick ? picked === true : undefined}
        onClick={onPick}
      >
        {planetId}
      </button>
    ),
  };
});

import { BottomHandDock, HandFan } from "./BottomHandDock";
import { PaymentTiles, type PaymentPlanet } from "@/domains/offers/PaymentTiles";
import { usePaymentBridgeStore } from "@/state/paymentBridge";

const dockCss = readFileSync(resolve(__dirname, "BottomHandDock.module.css"), "utf-8");
const block = (selector: string) =>
  new RegExp(`${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(dockCss)?.[1] ?? "";

/** Lays the fan out as a browser would: 84 px tiles + 8 px gap in a `width` px strip. */
function layOut(fan: HTMLElement, width: number, scrollLeft = 0) {
  const tiles = Array.from(fan.children) as HTMLElement[];
  tiles.forEach((tile, i) => {
    Object.defineProperty(tile, "offsetLeft", { configurable: true, value: 10 + i * 92 });
    Object.defineProperty(tile, "offsetWidth", { configurable: true, value: 84 });
  });
  Object.defineProperty(fan, "clientWidth", { configurable: true, value: width });
  Object.defineProperty(fan, "scrollWidth", { configurable: true, value: 20 + tiles.length * 92 });
  Object.defineProperty(fan, "scrollLeft", { configurable: true, value: scrollLeft });
  fireEvent.scroll(fan);
}

describe("HandFan: a long hand shows that more cards remain (PT-08)", () => {
  it("adds a right-edge fade and a '+N more' button while tiles remain past the edge", async () => {
    render(
      <HandFan size={10}>
        {HAND.map((id) => (
          <button key={id} type="button">
            {id}
          </button>
        ))}
      </HandFan>,
    );
    const fan = screen.getByRole("tabpanel");
    // Nothing measured yet (jsdom has no layout): no cue for a fan that fits.
    expect(screen.queryByRole("button", { name: /more card/ })).toBeNull();

    // 10 tiles in a 560 px strip: tiles 6-10 end past the edge (6th ends at 10+5*92+84 = 554 -> fits).
    layOut(fan, 560);
    const more = await screen.findByRole("button", { name: "Show 4 more cards" });
    expect(fan.parentElement).toHaveAttribute("data-more");

    const scrollBy = vi.fn();
    fan.scrollBy = scrollBy as unknown as typeof fan.scrollBy;
    fireEvent.click(more);
    expect(scrollBy).toHaveBeenCalledWith(expect.objectContaining({ left: 448 }));

    // Scrolled to the end: the cue and the fade go away.
    layOut(fan, 560, 960 - 560);
    await waitFor(() => expect(screen.queryByRole("button", { name: /more card/ })).toBeNull());
    expect(fan.parentElement).not.toHaveAttribute("data-more");
  });

  it("re-measures on a tab switch with the same tile count, without any scroll (T-0520)", async () => {
    // The old effect depended on the tile COUNT only: switching to a tab whose tiles are wider
    // (same count) kept the previous tab's "+N" until the fan happened to scroll or resize.
    // Lay a fan out WITHOUT a scroll event (layOut would fire one and mask the bug), then commit:
    // in a real browser the new tiles are laid out before that commit's layout effects run.
    function layOutQuiet(fan: HTMLElement, tileW: number, step: number) {
      const tiles = Array.from(fan.children) as HTMLElement[];
      tiles.forEach((tile, i) => {
        Object.defineProperty(tile, "offsetLeft", { configurable: true, value: 10 + i * step });
        Object.defineProperty(tile, "offsetWidth", { configurable: true, value: tileW });
      });
      Object.defineProperty(fan, "clientWidth", { configurable: true, value: 560 });
      Object.defineProperty(fan, "scrollWidth", { configurable: true, value: 20 + tiles.length * step });
      Object.defineProperty(fan, "scrollLeft", { configurable: true, value: 0 });
    }
    const tiles = (prefix: string) =>
      HAND.map((id) => (
        <button key={`${prefix}-${id}`} type="button">
          {id}
        </button>
      ));
    const { rerender } = render(<HandFan size={10}>{tiles("actions")}</HandFan>);
    const fan = screen.getByRole("tabpanel");
    layOutQuiet(fan, 40, 48); // 10 narrow tiles fit the 560 px strip: no cue
    rerender(<HandFan size={10}>{tiles("actions")}</HandFan>);
    expect(screen.queryByRole("button", { name: /more card/ })).toBeNull();

    // The other tab (same count, wider tiles): the switch commit must re-measure on its own.
    rerender(<HandFan size={10}>{tiles("notes")}</HandFan>);
    layOutQuiet(fan, 84, 92);
    rerender(<HandFan size={10}>{tiles("notes")}</HandFan>);
    expect(await screen.findByRole("button", { name: "Show 4 more cards" })).toBeInTheDocument();
  });

  it("the fade and cue are styled on the fan's own frame", () => {
    expect(block(".fanFrame[data-more]::after")).toMatch(/linear-gradient/);
    expect(block(".fanMore")).toMatch(/position:\s*absolute/);
  });
});

describe("the dock header never overlaps when squeezed to ~290px (T-0520 attempt 3)", () => {
  // The <=420px container block (the dock squeezed between both HUD slots at 1280): the header
  // wraps to two rows - tabs, then tools - instead of the tools column overflowing its grid
  // track over the tabs (pause button / boosts+queue counts / undo colliding in the shot).
  const narrow =
    /@container hand-dock \(max-width: 420px\) \{([\s\S]*?)\n\}/.exec(dockCss)?.[1] ?? "";

  it("wraps the header to two rows at <=420px", () => {
    expect(narrow).not.toBe("");
    // One column, two implicit rows: who hidden, tabs row 1, tools row 2.
    expect(narrow).toMatch(/\.bar\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/);
    expect(narrow).toMatch(/\.who\s*\{[^}]*display:\s*none/);
    // Both rows wrap under extreme squeeze instead of spilling over each other.
    expect(narrow).toMatch(/\.tabs\s*\{[^}]*flex-wrap:\s*wrap/);
    expect(narrow).toMatch(/\.tools\s*\{[^}]*flex-wrap:\s*wrap/);
  });

  it("sheds only the low-priority counters, never shrinking text", () => {
    // Relics/techs tab counts and the boosts count go; actions/secrets/notes counts, pause and
    // expand stay (no font-size reduction anywhere in the narrow block).
    expect(narrow).toMatch(/\.tab\[data-hand-tab="relics"\] \.tabCount/);
    expect(narrow).toMatch(/\.tab\[data-hand-tab="techs"\] \.tabCount/);
    expect(narrow).toMatch(/\[data-tone="boost"\][^}]*display:\s*none/);
    expect(narrow).not.toMatch(/font-size/);
    expect(narrow).not.toMatch(/data-hand-tab="(actions|secrets|notes)"/);
  });

  it("the queue chip carries data-tone so its label hides like other tools at <=700px", () => {
    // Without data-tone its "Warfare: queue" label never hid and spilled over the pause button.
    const chip = readFileSync(resolve(__dirname, "SecondaryQueueChip.tsx"), "utf-8");
    expect(chip).toContain('data-tone="queue"');
    expect(dockCss).toMatch(/\.tools :global\(\[data-tone\]\) > span/);
  });
});

function renderDock() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <BottomHandDock />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  usePaymentBridgeStore.setState({ stack: [] });
  mockHandLimit.discard = 0;
  mockDesk.player.planets = [];
  mockDesk.player.pseudoPlanets = [];
  mockDesk.player.exhaustedPlanets = [];
  mockDesk.player.exhaustedPlanetAbilities = [];
});

describe("BottomHandDock: Planets tab and tab filter (T-0588)", () => {
  it("yields to a pick under the expanded hand without changing the saved choice", async () => {
    const map = document.createElement("div");
    map.dataset.tableScroller = "";
    map.innerHTML = '<div id="tile-101" data-map-tile-visual="true"></div>';
    document.body.append(map);
    const box = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      if (this === map.firstChild) return new DOMRect(450, 600, 80, 80);
      if (this.getAttribute("aria-label") === "Your hand") {
        return this.hasAttribute("data-open") ? new DOMRect(350, 560, 500, 208) : new DOMRect(350, 720, 500, 48);
      }
      return new DOMRect();
    });
    try {
      localStorage.setItem("ti4_bottom_hand_dock_open", "true");
      useAppStore.setState({ mapPick: { systems: ["101"], planets: [], onPick: () => {} } });
      renderDock();
      await waitFor(() => expect(screen.getByRole("region", { name: "Your hand" })).not.toHaveAttribute("data-open"));
      expect(document.documentElement.style.getPropertyValue("--hand-dock-clear")).toBe(`${innerHeight - 720}px`);
      expect(localStorage.getItem("ti4_bottom_hand_dock_open")).toBe("true");
    } finally {
      cleanup();
      useAppStore.setState({ mapPick: null });
      box.mockRestore();
      map.remove();
    }
  });

  it("lists a button per controlled planet; an exhausted planet is marked exhausted", () => {
    mockDesk.player.planets = ["jord", "darien"];
    mockDesk.player.exhaustedPlanets = ["darien"];
    renderDock();

    fireEvent.click(screen.getByRole("tab", { name: /^Planets/ }));
    const panel = screen.getByRole("tabpanel", { name: "Planets" });
    expect(within(panel).getByRole("button", { name: "Jord" })).not.toHaveAttribute(
      "data-exhausted",
    );
    expect(within(panel).getByRole("button", { name: "Darien" })).toHaveAttribute(
      "data-exhausted",
      "true",
    );
  });

  it("shows 'No planets yet' when the viewer controls none", () => {
    renderDock();
    fireEvent.click(screen.getByRole("tab", { name: /^Planets/ }));
    expect(screen.getByText("No planets yet")).toBeInTheDocument();
  });

  it("deals planets in a single nowrap row so many planets scroll instead of growing the dock", () => {
    mockDesk.player.planets = ["jord", "darien"];
    renderDock();
    fireEvent.click(screen.getByRole("tab", { name: /^Planets/ }));
    const panel = screen.getByRole("tabpanel", { name: "Planets" });
    const row = panel.firstElementChild as HTMLElement;
    expect(row.getAttribute("style") ?? "").toContain("--ds-wrap: nowrap");
  });

  it("restores all tabs when ti4_hand_tabs is corrupt or names only unknown tabs", () => {
    for (const stored of [
      "{not json",
      JSON.stringify({ tabs: ["no-such-tab"] }),
      JSON.stringify({ tabs: 42 }),
    ]) {
      localStorage.setItem("ti4_hand_tabs", stored);
      renderDock();
      expect(screen.getAllByRole("tab")).toHaveLength(6);
      cleanup();
    }
  });

  it("over the hand limit, an Action-cards tab hidden by the filter is made visible and selected", async () => {
    localStorage.setItem("ti4_hand_tabs", JSON.stringify({ tabs: ["planets"] }));
    mockHandLimit.discard = 3;
    renderDock();

    const actionsTab = await screen.findByRole("tab", { name: /^Action cards/ });
    expect(actionsTab).toHaveAttribute("aria-selected", "true");
    const fan = screen.getByRole("tabpanel");
    expect(within(fan).getByRole("button", { name: "ac0" })).toBeInTheDocument();
  });

  it("Filter unticking Planets hides the tab, keeps at least one on, and persists on remount", () => {
    renderDock();
    expect(screen.getByRole("tab", { name: /^Planets/ })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Filter" }));
    const dialog = screen.getByRole("dialog", { name: "Filter tabs" });
    const planetsChip = within(dialog).getByRole("button", { name: "Planets" });
    expect(planetsChip).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(planetsChip);
    expect(planetsChip).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByRole("tab", { name: /^Planets/ })).toBeNull();

    // Turn every other tab off: the last remaining chip is disabled and stays on.
    for (const label of ["Action cards", "Objectives", "Notes", "Relics"]) {
      fireEvent.click(within(dialog).getByRole("button", { name: label }));
    }
    const techsChip = within(dialog).getByRole("button", { name: "Techs" });
    expect(techsChip).toHaveAttribute("aria-pressed", "true");
    expect(techsChip).toBeDisabled();
    fireEvent.click(techsChip);
    expect(techsChip).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("tab", { name: /^Techs/ })).toBeInTheDocument();

    // Re-render the dock from storage: the hidden Planets tab stays hidden.
    cleanup();
    renderDock();
    expect(screen.queryByRole("tab", { name: /^Planets/ })).toBeNull();
    expect(screen.queryByRole("tab", { name: /^Action cards/ })).toBeNull();
    expect(screen.getByRole("tab", { name: /^Techs/ })).toBeInTheDocument();
  });
});

const JORD_OPTION: PaymentPlanet = {
  id: "jord",
  value: "jord",
  label: "Jord (4)",
  meta: { planet: "jord", value: 4, valueKind: "resources" },
};

function PaymentHarness({
  open,
  planets = [JORD_OPTION],
  initialPicked = [],
  onToggle,
  autoPicked,
}: {
  open: boolean;
  planets?: PaymentPlanet[];
  initialPicked?: string[];
  onToggle?: (id: string) => void;
  /** The window's Auto button picks these planets (like the real cheapest-payment Auto). */
  autoPicked?: string[];
}) {
  const [picked, setPicked] = useState(initialPicked);
  if (!open) return null;
  return (
    <div data-testid="payment-window">
      <PaymentTiles
        unit="resources"
        planets={planets}
        picked={picked}
        onTogglePlanet={(id) => {
          onToggle?.(id);
          setPicked((current) =>
            current.includes(id) ? current.filter((p) => p !== id) : [...current, id],
          );
        }}
        onAuto={autoPicked ? () => setPicked(autoPicked) : undefined}
        tradeGoods={0}
        tradeGoodsMax={0}
        onTradeGoods={() => {}}
      />
    </div>
  );
}

function renderScene(initial: {
  open: boolean;
  planets?: PaymentPlanet[];
  initialPicked?: string[];
  onToggle?: (id: string) => void;
  autoPicked?: string[];
}) {
  const client = new QueryClient();
  const tree = (props: typeof initial) => (
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <BottomHandDock />
        <PaymentHarness {...props} />
      </MemoryRouter>
    </QueryClientProvider>
  );
  const view = render(tree(initial));
  return {
    ...view,
    rerenderPayment: (props: typeof initial) => view.rerender(tree(props)),
  };
}

describe("BottomHandDock: paying with planets from the hand (T-0589)", () => {
  it("switches to Planets on open, toggles pickable cards both ways, and restores the previous tab on close", async () => {
    mockDesk.player.planets = ["jord", "darien"];
    mockDesk.player.exhaustedPlanets = ["darien"];
    const onToggle = vi.fn();
    const { rerenderPayment } = renderScene({ open: false, onToggle });

    // The dock starts on Action cards; remember that tab before the payment opens.
    expect(screen.getByRole("tab", { name: /^Action cards/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    rerenderPayment({ open: true, onToggle });

    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Planets/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    const panel = screen.getByRole("tabpanel", { name: "Planets" });
    const jord = within(panel).getByRole("button", { name: "Jord" });
    const darien = within(panel).getByRole("button", { name: "Darien" });
    expect(jord.closest("[data-pickable]")).not.toBeNull();
    expect(darien.closest("[data-pickable]")).toBeNull();

    // Clicking a pickable planet toggles it in the open payment; the window and the hand stay in sync.
    fireEvent.click(jord);
    expect(onToggle).toHaveBeenCalledWith("jord");
    const window = screen.getByTestId("payment-window");
    const tile = within(window).getByRole("button", { name: /Jord/ });
    await waitFor(() => expect(tile).toHaveAttribute("aria-pressed", "true"));
    expect(
      within(screen.getByRole("tabpanel", { name: "Planets" }))
        .getByRole("button", { name: "Jord" })
        .closest("[data-picked]"),
    ).not.toBeNull();

    // Clicking the window tile toggles it back; the hand card follows.
    fireEvent.click(tile);
    await waitFor(() =>
      expect(
        within(screen.getByRole("tabpanel", { name: "Planets" }))
          .getByRole("button", { name: "Jord" })
          .closest("[data-picked]"),
      ).toBeNull(),
    );
    expect(tile).toHaveAttribute("aria-pressed", "false");
    expect(onToggle).toHaveBeenCalledTimes(2);

    // An exhausted planet is not pickable and its click does not toggle the payment.
    fireEvent.click(darien);
    expect(onToggle).toHaveBeenCalledTimes(2);

    // A pickable planet card is draggable with the planet drag type.
    const setData = vi.fn();
    fireEvent.dragStart(
      within(screen.getByRole("tabpanel", { name: "Planets" }))
        .getByRole("button", { name: "Jord" })
        .closest("[data-pickable]")!,
      { dataTransfer: { setData, effectAllowed: "" } },
    );
    expect(setData).toHaveBeenCalledWith("text/x-planet", "jord");

    // Closing the payment window restores the tab the dock showed before.
    rerenderPayment({ open: false, onToggle });
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Action cards/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
  });

  it("marks hand cards picked when Auto in the payment window picks planets", async () => {
    mockDesk.player.planets = ["jord"];
    const { rerenderPayment } = renderScene({ open: false, autoPicked: ["jord"] });
    rerenderPayment({ open: true, autoPicked: ["jord"] });
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Planets/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    const panel = screen.getByRole("tabpanel", { name: "Planets" });
    expect(
      within(panel).getByRole("button", { name: "Jord" }).closest("[data-picked]"),
    ).toBeNull();

    const window = screen.getByTestId("payment-window");
    fireEvent.click(within(window).getByRole("button", { name: /Auto/ }));

    await waitFor(() =>
      expect(
        within(screen.getByRole("tabpanel", { name: "Planets" }))
          .getByRole("button", { name: "Jord" })
          .closest("[data-picked]"),
      ).not.toBeNull(),
    );
    expect(within(window).getByRole("button", { name: /Jord/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("returns to a non-default previous tab on close, unless the player picked another tab while paying", async () => {
    mockDesk.player.planets = ["jord"];
    const first = renderScene({ open: false });
    fireEvent.click(screen.getByRole("tab", { name: /^Notes/ }));
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Notes/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    first.rerenderPayment({ open: true });
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Planets/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    first.rerenderPayment({ open: false });
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Notes/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    cleanup();

    const second = renderScene({ open: true });
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Planets/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    fireEvent.click(screen.getByRole("tab", { name: /^Objectives/ }));
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Objectives/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    second.rerenderPayment({ open: false });
    await waitFor(() => expect(screen.queryByTestId("payment-window")).toBeNull());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.getByRole("tab", { name: /^Objectives/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  it("counts a tab switch made through the filter popover as a player change while paying", async () => {
    mockDesk.player.planets = ["jord"];
    const view = renderScene({ open: false });
    fireEvent.click(screen.getByRole("tab", { name: /^Notes/ }));
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Notes/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    view.rerenderPayment({ open: true });
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Planets/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    fireEvent.click(screen.getByRole("button", { name: "Filter" }));
    const dialog = screen.getByRole("dialog", { name: "Filter tabs" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Planets" }));
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Action cards/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    view.rerenderPayment({ open: false });
    await waitFor(() => expect(screen.queryByTestId("payment-window")).toBeNull());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.getByRole("tab", { name: /^Action cards/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });
});

describe("BottomHandDock: the hand-limit hint sits in the dock header (PT-07)", () => {
  it("renders the hint as a header row of 'Your hand', above the card fan, not floating", () => {
    mockHandLimit.discard = 3;
    renderDock();
    const dock = screen.getByRole("region", { name: "Your hand" });
    const hint = within(dock).getByRole("status");
    expect(hint).toHaveTextContent("Hand limit 7: drag 3 action cards onto the discard pile.");
    // Between the header bar (tabs) and the fan: part of the dock's own height.
    const tabs = within(dock).getByRole("tablist", { name: "Hand category" });
    const fan = within(dock).getByRole("tabpanel");
    expect(tabs.compareDocumentPosition(hint) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(hint.compareDocumentPosition(fan) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(fan.contains(hint)).toBe(false);
    // In flow, not a plate above the dock over another window's buttons.
    const css = block(".discardBanner");
    expect(css).not.toMatch(/position:\s*absolute|bottom:\s*calc\(100%/);
    // All 10 cards are in the fan.
    expect(within(fan).getAllByRole("button")).toHaveLength(HAND.length);
  });
});

describe("hand under a battle or invasion scene (T-0784)", () => {
  it("spans the scene frame edge to edge instead of an 880 px tray with empty side fields", () => {
    const rule = /:global\(body:has\(\[data-keeps-hand\]\)\) \.dock \{([^}]*)\}/.exec(dockCss)?.[1] ?? "";
    // One shared side inset (ds token) for the dock and both scene frames.
    expect(rule).toMatch(/--dock-w:\s*calc\(100% - 2 \* var\(--ds-scene-side\)\)/);
    expect(rule).toMatch(/left:\s*var\(--ds-scene-side\)/);
    // Restated so `.mobile .dock { width: 100% }` cannot push the dock past the right edge.
    expect(rule).toMatch(/width:\s*var\(--dock-w\)/);
    const read = (path: string) => readFileSync(resolve(__dirname, path), "utf-8");
    expect(read("../../../../ds/tokens.css")).toMatch(/--ds-scene-side:\s*clamp\(/);
    expect(read("../../../battle/BattleOverlay.module.css")).toContain("padding: 8px var(--ds-scene-side)");
    const invasion = read("../../../invasion/InvasionOverlay.module.css");
    expect(invasion).toContain("padding: 8px var(--ds-scene-side)");
    expect(invasion).toMatch(/inset: 8px var\(--ds-scene-side\) /);
  });
});
