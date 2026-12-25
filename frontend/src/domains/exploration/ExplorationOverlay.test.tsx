/*
 * Render-level shell test (T-0529 attempt 2): the exploration dialog itself carries the shared
 * scene shell - the `sceneShell` class and `--scene-z` layer on the dialog, with the panel as
 * its measured child - not just the source wiring the layout test greps for. The hooks around
 * the window are mocked; everything inside ExplorationWindow is real.
 *
 * T-0929: a person draws each planet by hand, sees the resolved cards as cards with their
 * fate, and closes with one Done.
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import shellStyles from "@/ds/FullscreenWindow.module.css";
import styles from "./ExplorationOverlay.module.css";
import type { ExplorationView, ExploreLogItem } from "./useExploration";

const mocks = vi.hoisted(() => ({
  view: null as unknown,
  draw: vi.fn(),
  choose: vi.fn(),
  resolve: vi.fn(),
  finish: vi.fn(),
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: () => Promise.resolve() }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { activeExploration: { system: "000" }, productionGrant: null } }),
}));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ tiles: {} }) }));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", rgb: "1 2 3" }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({ useCanActAsFaction: () => () => true }));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/entities/lookup/planets", () => ({
  getPlanetData: (id: string) =>
    ({
      atlas: { name: "Atlas" },
      corneeq: { name: "Corneeq" },
      lodor: { name: "Lodor" },
    })[id],
}));
vi.mock("./useExploration", () => ({
  useExploration: () => ({ data: mocks.view }),
  useExplorationActions: () => ({
    draw: mocks.draw,
    choose: mocks.choose,
    resolve: mocks.resolve,
    finish: mocks.finish,
  }),
}));

import { ExplorationOverlay } from "./ExplorationOverlay";

const CARD = {
  cardId: "abandonedkeel1",
  name: "Abandoned Keel",
  deck: "industrial",
  resolution: "Instant",
  text: "Gain 2 trade goods.",
  flavorText: "",
};

const HAZARD = {
  cardId: "hrf7",
  name: "Hazardous Relic Fragment",
  deck: "hazardous",
  resolution: "Fragment",
  text: "This card enters your play area.",
  flavorText: "",
};

const ATTACH = {
  cardId: "propulsion",
  name: "Propulsion Research Facility",
  deck: "industrial",
  resolution: "Attach",
  text: "Attach to the planet.",
  flavorText: "",
};

const entry = (
  planet: string,
  card: typeof HAZARD,
  fate: ExploreLogItem["fate"],
  summary = "",
): ExploreLogItem => ({ planet, deck: card.deck, card, summary, fate });

const view = (over: Partial<ExplorationView> = {}): ExplorationView => ({
  active: true,
  player: "sol",
  position: "000",
  queue: [],
  current: null,
  log: [],
  done: false,
  ...over,
});

beforeEach(() => {
  mocks.view = view();
  mocks.draw.mockReset().mockResolvedValue(undefined);
  mocks.choose.mockReset().mockResolvedValue(undefined);
  mocks.resolve.mockReset().mockResolvedValue(undefined);
  mocks.finish.mockReset().mockResolvedValue(undefined);
});

describe("ExplorationOverlay on the scene shell", () => {
  it("renders the dialog with the shell class, scene layer, markers and panel child", () => {
    mocks.view = view({
      current: {
        planet: "lodor",
        card: CARD,
        options: [{ id: "gain", label: "Gain 2 trade goods", enabled: true, reason: "", params: [] }],
      },
    });
    render(<ExplorationOverlay />);
    const dialog = screen.getByRole("dialog", { name: "Exploration of 000" });
    expect(dialog.className.split(" ")).toContain(shellStyles.sceneShell);
    expect(dialog.style.getPropertyValue("--scene-z")).toBe("var(--z-exploration-overlay)");
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");
    expect(dialog).toHaveAttribute("data-blocking-scene");
    expect(dialog.firstElementChild?.className.split(" ")).toContain(styles.panel);
    expect(screen.getByText("Abandoned Keel")).toBeTruthy();
  });

  it("heads the panel with the shared scene heading: title, explorer and Hide (T-0775)", () => {
    mocks.view = view({
      current: {
        planet: "lodor",
        card: CARD,
        options: [{ id: "gain", label: "Gain 2 trade goods", enabled: true, reason: "", params: [] }],
      },
    });
    render(<ExplorationOverlay />);
    const panel = screen.getByRole("dialog", { name: "Exploration of 000" }).firstElementChild!;
    const header = panel.firstElementChild as HTMLElement;
    expect(header.tagName).toBe("HEADER");
    expect(header).toHaveAttribute("data-scene-heading");
    expect(header.className.split(" ")).toContain(styles.head);
    expect(header.textContent).toContain("Exploration");
    expect(header.querySelector("small")?.textContent).toBe("000");
    expect(within(header).getByTitle("Exploring player").textContent).toContain("Sol");

    fireEvent.click(within(header).getByRole("button", { name: "Hide" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Exploration - show" })).toBeTruthy();
  });

  it("asks for a Draw per planet (deck names on several traits) and sends the draw", async () => {
    mocks.view = view({
      queue: [
        { planet: "atlas", traits: ["hazardous"], extraDraw: false },
        { planet: "corneeq", traits: ["cultural", "industrial"], extraDraw: false },
      ],
    });
    render(<ExplorationOverlay />);
    const buttons = screen.getAllByRole("button", { name: /^Draw/ });
    expect(buttons).toHaveLength(3);
    expect(screen.getByRole("group", { name: "Draw Cultural" })).toBeTruthy();
    expect(screen.getByRole("group", { name: "Draw Industrial" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Draw" }));
    await waitFor(() => expect(mocks.draw).toHaveBeenCalledWith("atlas", undefined, false));
    const industrial = screen.getByRole("group", { name: "Draw Industrial" });
    await waitFor(() =>
      expect(within(industrial).getByRole("button")).toBeEnabled(),
    );
    fireEvent.click(within(industrial).getByRole("button"));
    await waitFor(() =>
      expect(mocks.draw).toHaveBeenCalledWith("corneeq", "industrial", false),
    );
  });

  it("shows the same card for two planets as two resolved entries", () => {
    mocks.view = view({
      log: [
        entry("atlas", HAZARD, "kept", "Placed face-up in the play area."),
        entry("lodor", HAZARD, "kept", "Placed face-up in the play area."),
      ],
    });
    render(<ExplorationOverlay />);
    expect(screen.getAllByText("Hazardous Relic Fragment")).toHaveLength(2);
    expect(screen.getAllByText("Kept: Hazardous Relic Fragment")).toHaveLength(2);
    expect(screen.getByText("Atlas")).toBeTruthy();
    expect(screen.getByText("Lodor")).toBeTruthy();
  });

  it("shows the resolved cards as cards with what became of them, then Draw for the next planet", async () => {
    mocks.view = view({
      queue: [{ planet: "corneeq", traits: ["cultural"], extraDraw: false }],
      log: [
        entry("atlas", HAZARD, "kept", "Placed face-up in the play area."),
        entry("lodor", ATTACH, "attached", "Attached to the planet."),
      ],
    });
    render(<ExplorationOverlay />);
    expect(screen.getByText("Hazardous Relic Fragment")).toBeTruthy();
    expect(screen.getByText("Kept: Hazardous Relic Fragment")).toBeTruthy();
    expect(screen.getByText("Propulsion Research Facility")).toBeTruthy();
    expect(screen.getByText("Attached to Lodor")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Draw" }));
    await waitFor(() =>
      expect(mocks.draw).toHaveBeenCalledWith("corneeq", undefined, false),
    );
  });

  it("shows one Done after the last card and closes with it", async () => {
    mocks.view = view({
      log: [
        entry("atlas", HAZARD, "kept", "Placed face-up in the play area."),
        entry("lodor", ATTACH, "attached", "Attached to the planet."),
      ],
      done: true,
    });
    render(<ExplorationOverlay />);
    expect(screen.getByText("Hazardous Relic Fragment")).toBeTruthy();
    expect(screen.getByText("Propulsion Research Facility")).toBeTruthy();
    expect(screen.queryAllByRole("button", { name: /^Draw/ })).toHaveLength(0);
    const done = screen.getByRole("button", { name: "Done" });
    expect(screen.getAllByRole("button", { name: "Done" })).toHaveLength(1);
    fireEvent.click(done);
    await waitFor(() => expect(mocks.finish).toHaveBeenCalledTimes(1));
  });
});
