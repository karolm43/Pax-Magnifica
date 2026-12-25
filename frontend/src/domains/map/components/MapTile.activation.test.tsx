import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import type { Tile } from "@/entities/game/types";
import { useAppStore } from "@/state/appStore";
import { ActivationConfirm } from "./ActivationConfirm";
import { MapTile } from "./MapTile";
import { TacticPool } from "./TacticPool";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  gameData: {} as Record<string, unknown>,
  player: {} as Record<string, unknown>,
  spectator: false,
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
vi.mock("@/domains/network/useIsSpectator", () => ({ useIsSpectator: () => mocks.spectator }));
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
const activationMenu = () => screen.queryByRole("menu", { name: "Activate system" });
const flush = () => act(async () => { await Promise.resolve(); });
const clickTile = () =>
  fireEvent.click(hexPath(), { clientX: 120, clientY: 140 });
const askedHighlight = () => document.querySelector("svg[data-asked]");

describe("MapTile activation menu", () => {
  beforeEach(() => {
    mocks.spectator = false;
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
      systemDossier: null,
      mapPicks: [],
      mapPick: null,
      routePick: null,
      moveMode: false,
      moveFrom: null,
      movePair: null,
    });
  });
  afterEach(() => {
    act(() => {
      useAppStore.getState().cancelActivationAsk();
      useAppStore.setState({
        activationAsk: null,
        notice: null,
        activateMode: false,
        activateRequest: null,
        systemDossier: null,
        mapPicks: [],
        mapPick: null,
        routePick: null,
        moveMode: false,
        moveFrom: null,
        movePair: null,
      });
    });
    vi.clearAllMocks();
  });

  it("own turn, legal system: click highlights it and opens the menu with both rows; one click on Activate system activates", async () => {
    renderTile(tile());
    clickTile();
    const menu = activationMenu();
    expect(menu).not.toBeNull();
    expect(menu).toHaveTextContent("Saudor (NE3c)");
    const rows = within(menu!).getAllByRole("menuitem");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveAccessibleName("Activate system");
    expect(rows[1]).toHaveAccessibleName("System details");
    expect(askedHighlight()).not.toBeNull();
    fireEvent.click(rows[0]);
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(activationMenu()).toBeNull();
    expect(askedHighlight()).toBeNull();
  });

  // T-0932: the board of a spectator is turned to a player's seat, here the one whose turn it is.
  it("a spectator gets System details only, and no token to drag, on that player's turn", () => {
    mocks.spectator = true;
    renderTile(tile());
    clickTile();
    expect(activationMenu()).toBeNull();
    expect(screen.getAllByRole("menuitem").map((row) => row.textContent)).toEqual(["System details"]);
    expect(askedHighlight()).toBeNull();

    const pool = (
      <TacticPool player={mocks.player as unknown as PlayerData} faction="sol" colorAlias="red" />
    );
    const { unmount } = render(pool);
    expect(screen.queryByTitle("Drag onto a system to activate it")).toBeNull();
    unmount();
    mocks.spectator = false;
    render(pool);
    expect(screen.getByTitle("Drag onto a system to activate it")).toBeInTheDocument();
  });

  it.each([
    ["Escape", () => fireEvent.keyDown(window, { key: "Escape" })],
    ["a press outside", () => fireEvent.pointerDown(document.body)],
  ])("%s closes the menu, drops the highlight and sends nothing", async (_how, dismiss) => {
    renderTile(tile());
    clickTile();
    expect(activationMenu()).not.toBeNull();
    expect(askedHighlight()).not.toBeNull();
    dismiss();
    await flush();
    expect(activationMenu()).toBeNull();
    expect(askedHighlight()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it.each<[string, () => Tile]>([
    [
      "not my turn",
      () => {
        mocks.gameState = { phase: "action", activeTurnPlayer: "blue", activeSystem: null };
        mocks.player = { ...mocks.player, active: false };
        return tile();
      },
    ],
    [
      "my own token on the system",
      () => {
        const own = tile({ commandCounters: ["sol"] });
        mocks.gameData = { ...mocks.gameData, tiles: { NE3c: own } };
        return own;
      },
    ],
    [
      "the action is used",
      () => {
        mocks.player = { ...mocks.player, actionsLeft: 0 };
        return tile();
      },
    ],
    [
      "a window is open",
      () => {
        mocks.gameState = {
          phase: "action",
          activeTurnPlayer: "red",
          activeSystem: null,
          pendingWindow: {},
        };
        return tile();
      },
    ],
  ])("%s: the menu has only System details, no highlight and no activation", async (_why, arrange) => {
    renderTile(arrange());
    clickTile();
    const menu = screen.getByRole("menu");
    const rows = within(menu).getAllByRole("menuitem");
    expect(rows).toHaveLength(1);
    expect(rows[0]).toHaveAccessibleName("System details");
    expect(screen.queryByRole("menuitem", { name: /Activate/ })).toBeNull();
    expect(activationMenu()).toBeNull();
    expect(useAppStore.getState().activationAsk).toBeNull();
    expect(askedHighlight()).toBeNull();
    fireEvent.click(rows[0]);
    await flush();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    expect(useAppStore.getState().systemDossier).toEqual({
      position: "NE3c",
      systemId: "23",
    });
  });

  it("a double click on Activate system sends one request and the second click does not ask again on the hex below", async () => {
    renderTile(tile());
    clickTile();
    const row = within(activationMenu()!).getByRole("menuitem", {
      name: "Activate system",
    });
    fireEvent.click(row, { detail: 1 });
    fireEvent.click(hexPath(), { clientX: 120, clientY: 140, detail: 2 });
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(activationMenu()).toBeNull();
    expect(useAppStore.getState().activationAsk).toBeNull();
  });

  it("a detail-2 click on the same hex still reaches the map target picker", () => {
    const onPick = vi.fn();
    act(() =>
      useAppStore.getState().putMapPick("test", {
        systems: ["NE3c"],
        planets: [],
        onPick,
      }),
    );
    renderTile(tile());
    fireEvent.click(hexPath(), { clientX: 120, clientY: 140, detail: 2 });
    expect(onPick).toHaveBeenCalledExactlyOnceWith("NE3c", "system");
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("a detail-2 click on the same hex still reaches the route picker", () => {
    const onPick = vi.fn();
    act(() =>
      useAppStore.getState().setRoutePick({
        targets: ["NE3c"],
        selected: ["NE3c"],
        onPick,
      }),
    );
    renderTile(tile());
    fireEvent.click(hexPath(), { clientX: 120, clientY: 140, detail: 2 });
    expect(onPick).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("a detail-2 click on the same hex still reaches move picking and deselects the source", () => {
    act(() => useAppStore.getState().toggleMoveMode());
    renderTile(tile());
    fireEvent.click(hexPath(), { clientX: 120, clientY: 140, detail: 1 });
    expect(useAppStore.getState().moveFrom).toBe("NE3c");
    fireEvent.click(hexPath(), { clientX: 120, clientY: 140, detail: 2 });
    expect(useAppStore.getState().moveFrom).toBeNull();
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("a detail-2 click in activate mode still picks the activation target", () => {
    act(() => useAppStore.getState().toggleActivateMode());
    renderTile(tile());
    fireEvent.click(hexPath(), { clientX: 120, clientY: 140, detail: 2 });
    expect(useAppStore.getState().activationAsk).toBeNull();
    expect(useAppStore.getState().activateRequest).toEqual({
      position: "NE3c",
      x: 120,
      y: 140,
    });
  });

  it("System details in the activation menu closes the ask and opens the dossier without activating", async () => {
    renderTile(tile());
    clickTile();
    expect(activationMenu()).not.toBeNull();
    fireEvent.click(within(activationMenu()!).getByRole("menuitem", { name: "System details" }));
    await flush();
    expect(activationMenu()).toBeNull();
    expect(askedHighlight()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    expect(useAppStore.getState().systemDossier).toEqual({
      position: "NE3c",
      systemId: "23",
    });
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

  it("activate-mode click on an illegal target shows a reason and no menu", () => {
    const own = tile({ commandCounters: ["sol"] });
    mocks.gameData = { ...mocks.gameData, tiles: { NE3c: own } };
    act(() => useAppStore.getState().toggleActivateMode());
    renderTile(own);
    clickTile();
    expect(activationMenu()).toBeNull();
    expect(screen.queryByRole("menu")).toBeNull();
    expect(useAppStore.getState().activationAsk).toBeNull();
    expect(useAppStore.getState().notice?.text).toBe(
      "This system already has your command token.",
    );
  });
});
