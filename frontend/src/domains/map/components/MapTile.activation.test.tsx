import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Tile } from "@/entities/game/types";
import { useAppStore } from "@/state/appStore";
import { ActivationConfirm } from "./ActivationConfirm";
import { MapTile } from "./MapTile";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  gameData: {} as Record<string, unknown>,
  player: {} as Record<string, unknown>,
  activateSystem: vi.fn<(position: string) => Promise<void>>(),
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));
vi.mock("@/api/usePlayerData", () => ({
  usePlayerData: () => ({ data: undefined }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ activateSystem: mocks.activateSystem }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => mocks.gameData,
  useGameContext: () => mocks.gameData,
  useMapReplay: () => ({ active: false, changedPositions: new Set(), key: 0 }),
  useColorOverrides: () => ({
    colorOverrides: {},
    setColorOverride: () => {},
    clearColorOverride: () => {},
  }),
}));
vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => mocks.player }));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mocks.player,
}));
vi.mock("@/domains/map/useTemporarySupernovas", () => ({
  useTemporarySupernova: () => false,
  useSupernovaIgnition: () => null,
}));
vi.mock("@/domains/game-shell/components/KeyMoments/heroBoardFx", () => ({
  useHeroFx: (select: (state: Record<string, unknown>) => unknown) =>
    select({ covers: {}, heldSupernovas: {}, run: null }),
}));

const tile = (over: Partial<Tile> = {}): Tile =>
  ({
    controlledBy: undefined,
    position: "NE3c",
    systemId: "23",
    tokens: [],
    unitsByFaction: {},
    planets: {},
    hasAnomaly: false,
    hasTechSkips: false,
    hasAttachments: false,
    properties: { x: 0, y: 0 },
    highestProduction: 0,
    commandCounters: [],
    entityPlacements: [],
    ...over,
  }) as Tile;

function renderTile(mapTile: Tile) {
  return render(
    <>
      <MapTile mapTile={mapTile} />
      <ActivationConfirm gameId="g1" />
    </>,
  );
}

const hexPath = () =>
  document.querySelector<SVGPathElement>(".system-hex-target path")!;
const dialog = () => screen.queryByRole("dialog", { name: "Activate system" });
const flush = () => act(async () => { await Promise.resolve(); });
const clickTile = () =>
  fireEvent.click(hexPath(), { clientX: 120, clientY: 140 });

describe("MapTile activation confirmation", () => {
  beforeEach(() => {
    mocks.gameState = { phase: "action", activeTurnPlayer: "red", activeSystem: null };
    mocks.player = { faction: "sol", color: "red", active: true, passed: false, tacticalCC: 3 };
    mocks.gameData = {
      playerData: [
        { faction: "sol", color: "red", active: true, passed: false, tacticalCC: 3 },
      ],
      tiles: { NE3c: tile() },
      tilesWithPds: new Set(),
      pdsByTile: {},
      boardTurns: 0,
    };
    mocks.activateSystem.mockResolvedValue(undefined);
    useAppStore.setState({
      activationAsk: null,
      activateMode: false,
      activateRequest: null,
      notice: null,
    });
  });
  afterEach(() => {
    act(() => {
      useAppStore.getState().cancelActivationAsk();
      useAppStore.setState({ activationAsk: null, notice: null, activateMode: false });
    });
    vi.clearAllMocks();
  });

  it("click -> bubble -> Activate calls activateSystem once", async () => {
    renderTile(tile());
    clickTile();
    const box = dialog();
    expect(box).not.toBeNull();
    expect(box).toHaveTextContent("Saudor (NE3c)");
    expect(screen.getByRole("img", { name: "Costs 1 tactic token: 3 to 2" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Activate" }));
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(dialog()).toBeNull();
  });

  it("click -> bubble -> a press outside calls nothing", async () => {
    renderTile(tile());
    clickTile();
    expect(dialog()).not.toBeNull();
    fireEvent.pointerDown(document.body);
    await flush();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    expect(dialog()).toBeNull();
  });

  it("tile menu 'Activate system' asks; Activate calls activateSystem once", async () => {
    // My own token: the tile is not a direct target, so a click opens the menu.
    mocks.gameData = {
      ...mocks.gameData,
      tiles: { NE3c: tile({ commandCounters: ["sol"] }) },
    };
    renderTile(tile({ commandCounters: ["sol"] }));
    clickTile();
    fireEvent.click(screen.getByRole("menuitem", { name: /Activate system/ }));
    expect(dialog()).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Activate" }));
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
  });

  it("tile menu 'Activate system' asks; Escape calls nothing", async () => {
    mocks.gameData = {
      ...mocks.gameData,
      tiles: { NE3c: tile({ commandCounters: ["sol"] }) },
    };
    renderTile(tile({ commandCounters: ["sol"] }));
    clickTile();
    fireEvent.click(screen.getByRole("menuitem", { name: /Activate system/ }));
    expect(dialog()).not.toBeNull();
    fireEvent.keyDown(window, { key: "Escape" });
    await flush();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("unmounting the requesting tile cancels its pending ask; a stale confirm never posts", async () => {
    const { unmount } = render(<MapTile mapTile={tile()} />);
    clickTile();
    expect(useAppStore.getState().activationAsk).not.toBeNull();
    unmount();
    expect(useAppStore.getState().activationAsk).toBeNull();
    await act(async () => {
      useAppStore.getState().answerActivation(true);
      await Promise.resolve();
    });
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("activate-mode click on an illegal target shows a reason and no bubble", () => {
    mocks.gameData = {
      ...mocks.gameData,
      tiles: { NE3c: tile({ commandCounters: ["sol"] }) },
    };
    act(() => useAppStore.getState().toggleActivateMode());
    renderTile(tile({ commandCounters: ["sol"] }));
    clickTile();
    expect(dialog()).toBeNull();
    expect(useAppStore.getState().activationAsk).toBeNull();
    expect(useAppStore.getState().notice?.text).toBe(
      "This system already has your command token.",
    );
  });
});
