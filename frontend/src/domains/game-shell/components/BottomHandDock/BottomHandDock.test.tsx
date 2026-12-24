import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { useState, type ReactNode } from "react";
import { buttonClass } from "@/ds/buttonClass";
import { useAppStore } from "@/state/appStore";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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
// Only the sound tests below turn the banner row on (see "BottomHandDock sounds").
const bannerState = vi.hoisted(() => ({ withRow: false }));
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
vi.mock("@/shared/audio/audioEngine", async (original) => ({
  ...(await original<typeof import("@/shared/audio/audioEngine")>()),
  playFile: vi.fn(() => Promise.resolve(true)),
  preloadAudioFiles: vi.fn(() => Promise.resolve()),
}));
vi.mock("./useDockCovered", () => ({ useDockCovered: () => false }));
vi.mock("./UndoControls", () => ({ UndoControls: () => null }));
vi.mock("./HoldControls", () => ({ HoldControls: () => null }));
vi.mock("./BoostsButton", () => ({ BoostsButton: () => null }));
vi.mock("./SecondaryQueueChip", () => ({ SecondaryQueueChip: () => null }));
vi.mock("./ReactionPauseBanner", () => ({
  // Stand-in row buttons with the look of the real ones: one per playable, wired through its onPlay (the dock's callback).
  ReactionPauseBanner: ({
    playables,
  }: {
    playables?: { key: string; label: string; onPlay: () => void }[];
  }) => (
    <>
      {(playables ?? []).map((row) => (
        <button key={row.key} type="button" className={buttonClass("primary", "sm")} onClick={row.onPlay}>
          {row.label}
        </button>
      ))}
    </>
  ),
}));
vi.mock("./HeldPlayBanner", () => ({ HeldPlayBanner: () => null }));
vi.mock("./ReactionBannerShell", () => ({
  ReactionBannerStack: ({ children }: { children?: ReactNode }) => <>{children}</>,
}));
vi.mock("./ClaimableObjectivesBanner", () => ({ ClaimableObjectivesBanner: () => null }));
vi.mock("./reactionPlayables", () => ({
  // One card row through the real onPlayCard callback, only when a test asks for it.
  reactionPlayables: (input: { onPlayCard: (tab: "actions" | "notes", id: string) => void }) =>
    bannerState.withRow
      ? [
          {
            key: "ac0",
            label: "Play Sabotage",
            name: "Sabotage",
            kind: "card" as const,
            id: "ac0",
            tab: "actions" as const,
            onPlay: () => input.onPlayCard("actions", "ac0"),
          },
        ]
      : [],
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
  // The stub stands in for the tile button: a click plays the card (onPlay),
  // a drag start reports the drag (onDragChange) — the wiring under test for sounds.
  HandCard: ({
    id,
    onPlay,
    onDragChange,
  }: {
    id: string;
    onPlay?: () => void;
    onDragChange?: (cardId: string | null) => void;
  }) => (
    <button
      type="button"
      data-sound="confirm"
      onClick={() => onPlay?.()}
      onDragStart={() => onDragChange?.(id)}
    >
      {id}
    </button>
  ),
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

import { playFile } from "@/shared/audio/audioEngine";
import { installUiSounds } from "@/shared/audio/uiSounds";
import { BottomHandDock, HandFan } from "./BottomHandDock";
import { PaymentTiles, type PaymentPlanet } from "@/domains/offers/PaymentTiles";
import { usePaymentBridgeStore } from "@/state/paymentBridge";

const dockCss = readFileSync(resolve(__dirname, "BottomHandDock.module.css"), "utf-8");
const block = (selector: string) =>
  new RegExp(`${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(dockCss)?.[1] ?? "";

/** Simulate the cards at default zoom with the fan's gap and inline padding. */
function layOut(fan: HTMLElement, width: number, scrollLeft = 0) {
  const tiles = Array.from(fan.children) as HTMLElement[];
  const card = 84;
  const gap = 4;
  tiles.forEach((tile, i) => {
    Object.defineProperty(tile, "offsetLeft", { configurable: true, value: 10 + i * (card + gap) });
    Object.defineProperty(tile, "offsetWidth", { configurable: true, value: card });
  });
  Object.defineProperty(fan, "clientWidth", { configurable: true, value: width });
  Object.defineProperty(fan, "scrollWidth", { configurable: true, value: 20 + tiles.length * (card + gap) - gap });
  Object.defineProperty(fan, "scrollLeft", { configurable: true, value: scrollLeft });
  fireEvent.scroll(fan);
}

describe("HandFan: a long hand shows that more cards remain (PT-08)", () => {
  it("reserves the same tray for every tab, including empty hands and planets", () => {
    expect(block(".body")).toMatch(/^\s*height:\s*176px/m);
    expect(block(".body")).toMatch(/overflow-y:\s*auto/);
    expect(block(".body[data-empty]")).not.toMatch(/height:/);
  });

  it("fits planet and tech tiles in the tray", () => {
    const px = (css: string, prop: string) => Number(new RegExp(`${prop}:\\s*(\\d+)px`).exec(css)?.[1]);
    const pad = (css: string) => /padding:\s*(\d+)px \d+px (\d+)px/.exec(css)!.slice(1).map(Number);
    const tray = px(block(".body"), "height");
    const [planetTop, planetBottom] = pad(block(".planetFan"));
    expect(planetTop + 150 + planetBottom).toBeLessThanOrEqual(tray - 4);
    const planetCss = readFileSync(
      resolve(__dirname, "../../../player/components/PlanetCard/PlanetCard.module.css"),
      "utf-8",
    );
    for (const rule of [".mainStack", ".legendaryWrapper"]) {
      const css = new RegExp(`^\\${rule}\\s*\\{([^}]*)\\}`, "m").exec(planetCss)?.[1] ?? "";
      expect(css).toMatch(/height:\s*var\(--planet-card-h, 150px\)/);
    }
    // Techs: three rows of zoomed tiles (~34 px each, measured in the shell at 1366, T-0859) fit.
    const [techTop, techBottom] = /padding:\s*(\d+)px \d+px (\d+)px/.exec(block(".techFan"))!.slice(1).map(Number);
    const techRowGap = Number(/gap:\s*(\d+)px/.exec(block(".techFan"))?.[1]);
    expect(techTop + 3 * 34 + 2 * techRowGap + techBottom).toBeLessThanOrEqual(tray);
  });

  it("the fan tag keeps the game's engraved label typography (T-0859)", () => {
    const baseTag = /^\.cardTag\s*\{([^}]*)\}/m.exec(dockCss)?.[1] ?? "";
    expect(baseTag).toMatch(/font-family:\s*var\(--ds-label-font\)/);
    expect(baseTag).toMatch(/letter-spacing:\s*var\(--ds-label-track\)/);
    expect(baseTag).toMatch(/font-weight:\s*var\(--weight-rail\)/);
    const fanTag = block(".fan .cardTag");
    expect(fanTag).not.toMatch(/(^|[\s;])font:|font-family|letter-spacing/);
    expect(fanTag).toMatch(/font-size:\s*1em/);
  });

  it("wraps slightly enlarged player-panel tech tiles without restyling their buttons", () => {
    expect(block(".techFan")).toMatch(/flex-wrap:\s*wrap/);
    expect(block(".techGroup")).toMatch(/flex-wrap:\s*wrap/);
    expect(block('.techGroup [role="listitem"]')).toMatch(/zoom:\s*1\.1;/);
    expect(dockCss).not.toContain('.techGroup [role="button"]');
  });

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

    // Six cards fit; the seventh ends past the edge.
    layOut(fan, 540);
    const more = await screen.findByRole("button", { name: "Show 4 more cards" });
    expect(fan.parentElement).toHaveAttribute("data-more");

    const scrollBy = vi.fn();
    fan.scrollBy = scrollBy as unknown as typeof fan.scrollBy;
    fireEvent.click(more);
    expect(scrollBy).toHaveBeenCalledWith(expect.objectContaining({ left: 432 }));

    // Scrolled to the end: the cue and the fade go away.
    layOut(fan, 540, fan.scrollWidth - fan.clientWidth);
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
  bannerState.withRow = false;
  usePaymentBridgeStore.setState({ stack: [] });
  mockHandLimit.discard = 0;
  mockDesk.player.planets = [];
  mockDesk.player.pseudoPlanets = [];
  mockDesk.player.exhaustedPlanets = [];
  mockDesk.player.exhaustedPlanetAbilities = [];
});

describe("BottomHandDock: Planets tab (T-0588)", () => {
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

  it("shows all six tabs with a stale ti4_hand_tabs value present and has no Filter button", () => {
    localStorage.setItem("ti4_hand_tabs", JSON.stringify({ tabs: ["planets"] }));
    renderDock();
    expect(screen.getAllByRole("tab")).toHaveLength(6);
    for (const label of ["Planets", "Action cards", "Objectives", "Promissory notes", "Relics", "Technologies"]) {
      expect(screen.getByRole("tab", { name: new RegExp(`^${label}`) })).toBeInTheDocument();
    }
    expect(screen.queryByRole("button", { name: "Filter" })).toBeNull();
    expect(screen.queryByRole("dialog", { name: "Filter tabs" })).toBeNull();
  });

  it("over the hand limit, switches from another tab to the Action cards tab", async () => {
    const tree = () => (
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <BottomHandDock />
        </MemoryRouter>
      </QueryClientProvider>
    );
    const view = render(tree());
    fireEvent.click(screen.getByRole("tab", { name: /^Planets/ }));
    expect(screen.getByRole("tab", { name: /^Planets/ })).toHaveAttribute("aria-selected", "true");

    mockHandLimit.discard = 3;
    view.rerender(tree());

    const actionsTab = await screen.findByRole("tab", { name: /^Action cards/ });
    expect(actionsTab).toHaveAttribute("aria-selected", "true");
    const fan = screen.getByRole("tabpanel");
    expect(within(fan).getByRole("button", { name: "ac0" })).toBeInTheDocument();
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
    fireEvent.click(screen.getByRole("tab", { name: /^Promissory notes/ }));
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Promissory notes/ })).toHaveAttribute(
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
      expect(screen.getByRole("tab", { name: /^Promissory notes/ })).toHaveAttribute(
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

  it("counts a tab switch made in the tab bar as a player change while paying", async () => {
    mockDesk.player.planets = ["jord"];
    const view = renderScene({ open: false });
    fireEvent.click(screen.getByRole("tab", { name: /^Promissory notes/ }));
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Promissory notes/ })).toHaveAttribute(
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
    fireEvent.click(screen.getByRole("tab", { name: /^Action cards/ }));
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

describe("the same hand over a scene as on the map (T-0877, replaces T-0784)", () => {
  it("has one width everywhere: no scene-wide variant in the dock CSS, one --dock-w from the game screen", () => {
    // The old `[data-keeps-hand]` dock rule (full width, player's name hidden) is gone: the hand
    // does not change size, place or content between the map and a scene.
    expect(dockCss).not.toContain("[data-keeps-hand]");
    const read = (path: string) => readFileSync(resolve(__dirname, path), "utf-8");
    const screen = read("../GameScreen/gameScreen.css");
    expect(screen).toMatch(/html\[data-game-screen\] section\[aria-label="Your hand"\] \{[^}]*--dock-w:\s*var\(--hand-w\)/);
    expect(screen).toMatch(/--hand-w:\s*min\(1080px/);
    // The dock module itself centres on --dock-w in both worlds (one rule, no scene branch).
    expect(block(".dock")).toMatch(/width:\s*var\(--dock-w\)/);
    expect(block(".dock")).toMatch(/left:\s*calc\(50% - var\(--dock-w\) \/ 2\)/);
    // The scenes share the one side inset through the shell rule.
    const shell = read("../../../../ds/FullscreenWindow.module.css");
    expect(shell).toContain("padding: 8px var(--ds-scene-side) 0");
  });

  it("starts folded in a battle, opens temporarily without touching the stored choice, and restores it after", async () => {
    // A battle scene is on screen (data-folds-hand, BattleOverlay).
    const battle = document.createElement("div");
    battle.dataset.foldsHand = "";
    document.body.append(battle);
    try {
      // The stored choice is folded; the battle must not rewrite it.
      localStorage.setItem("ti4_bottom_hand_dock_open", "false");
      renderDock();
      const dock = screen.getByRole("region", { name: "Your hand" });
      await waitFor(() => expect(dock).not.toHaveAttribute("data-open"));
      // Same hand, folded to its header: all six tabs are still there.
      expect(within(dock).getAllByRole("tab")).toHaveLength(6);

      // One click opens it for this battle only (peek), the stored choice stays "false".
      fireEvent.click(within(dock).getByRole("button", { name: "Expand hand" }));
      await waitFor(() => expect(dock).toHaveAttribute("data-open"));
      expect(localStorage.getItem("ti4_bottom_hand_dock_open")).toBe("false");

      // The battle ends: the stored folded choice comes back by itself.
      battle.remove();
      await waitFor(() => expect(dock).not.toHaveAttribute("data-open"));
      expect(localStorage.getItem("ti4_bottom_hand_dock_open")).toBe("false");
    } finally {
      battle.remove();
    }
  });

  it("with a stored OPEN hand: folded in the battle, a click peeks, the stored choice stays open, and the battle's end reopens it", async () => {
    const battle = document.createElement("div");
    battle.dataset.foldsHand = "";
    document.body.append(battle);
    try {
      localStorage.setItem("ti4_bottom_hand_dock_open", "true");
      renderDock();
      const dock = screen.getByRole("region", { name: "Your hand" });
      // Folded to its header despite the stored open choice.
      await waitFor(() => expect(dock).not.toHaveAttribute("data-open"));
      expect(within(dock).getAllByRole("tab")).toHaveLength(6);

      // One click peeks it open for this battle only; the stored choice is untouched.
      fireEvent.click(within(dock).getByRole("button", { name: "Expand hand" }));
      await waitFor(() => expect(dock).toHaveAttribute("data-open"));
      expect(localStorage.getItem("ti4_bottom_hand_dock_open")).toBe("true");

      // The battle ends and the hand is open again - now from the stored choice itself: folding
      // it afterwards writes the stored choice, proving peek never replaced it.
      battle.remove();
      await waitFor(() => expect(dock).toHaveAttribute("data-open"));
      fireEvent.click(within(dock).getByRole("button", { name: "Collapse hand" }));
      await waitFor(() => expect(dock).not.toHaveAttribute("data-open"));
      expect(localStorage.getItem("ti4_bottom_hand_dock_open")).toBe("false");
    } finally {
      battle.remove();
    }
  });
});

describe("BottomHandDock sounds (T-0894): one sound per play action", () => {
  const playedFiles = () => vi.mocked(playFile).mock.calls.map((c) => String(c[0]));
  let later = 0;

  beforeEach(() => {
    vi.mocked(playFile).mockClear();
    vi.mocked(playFile).mockResolvedValue(true);
    // Each test one second after the previous: the same sound is not repeated within 60 ms.
    const now = performance.now.bind(performance);
    later += 1000;
    vi.spyOn(performance, "now").mockImplementation(() => now() + later);
  });
  afterEach(() => void vi.restoreAllMocks());

  it("playing by the gold button gives exactly one sound (no drop on top)", () => {
    const off = installUiSounds();
    try {
      renderDock();
      fireEvent.click(screen.getByRole("button", { name: HAND[0] }));
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/confirm.wav"]);
    } finally {
      off();
    }
  });

  it("playing by a banner row button gives exactly one sound (no drop on top)", () => {
    bannerState.withRow = true;
    const off = installUiSounds();
    try {
      renderDock();
      fireEvent.click(screen.getByRole("button", { name: "Play Sabotage" }));
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/confirm.wav"]);
    } finally {
      off();
    }
  });

  it("dragging onto the zone gives exactly the drop sound", () => {
    const off = installUiSounds();
    try {
      renderDock();
      fireEvent.dragStart(screen.getByRole("button", { name: HAND[0] }));
      const zone = screen.getByText(/Drop to/).closest("div")!;
      fireEvent.drop(zone, {
        dataTransfer: { getData: (type: string) => (type === "text/x-actioncard" ? HAND[0] : "") },
      });
      expect(playedFiles()).toEqual(["/static/extra/sfx/ui/drop.wav"]);
    } finally {
      off();
    }
  });
});
