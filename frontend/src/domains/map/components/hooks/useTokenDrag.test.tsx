import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useHeldStore } from "@/domains/presence/heldStore";
import type { PlayerData } from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { TacticPool } from "../TacticPool";
import { GLIDE_MS, useTokenLanding } from "./useTokenDrag";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  activateSystem: vi.fn<(position: string) => Promise<void>>(),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [],
    tiles: {
      "101": { position: "101", systemId: "19", commandCounters: [] },
      "102": { position: "102", systemId: "20", commandCounters: ["sol"] },
    },
  }),
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: mocks.gameState }) }));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ activateSystem: mocks.activateSystem }),
}));
vi.mock("@/domains/network/useIsSpectator", () => ({ useIsSpectator: () => false }));
vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => ({ faction: "sol" }) }));

const player = (faction: string) =>
  ({ faction, color: "red", active: true, passed: false, tacticalCC: 3 }) as PlayerData;

function Board({ faction = "sol" }: { faction?: string }) {
  return (
    <>
      <TacticPool player={player(faction)} faction={faction} colorAlias="red" />
      <div id="tile-101" />
      <div id="tile-102" />
    </>
  );
}

let under: Element | null = null;
const pointer = (type: string) =>
  act(() => {
    window.dispatchEvent(
      new MouseEvent(type, { bubbles: true, cancelable: true, clientX: 200, clientY: 200 }),
    );
  });
const over = (id: string | null) => {
  under = id ? document.getElementById(id) : null;
  pointer("pointermove");
};
const pool = () => screen.getByRole("group", { name: /Tactic pool/ });
const tokens = () => pool().querySelectorAll("img[src*='command_token']").length;
const grab = () =>
  fireEvent.mouseDown(screen.getAllByRole("img", { name: /command token/ })[0], {
    button: 0,
    clientX: 10,
    clientY: 10,
  });

describe("useTokenDrag", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    mocks.gameState = { phase: "action", activeTurnPlayer: "red", activeSystem: null };
    mocks.activateSystem.mockResolvedValue(undefined);
    document.elementFromPoint = () => under;
    useAppStore.setState({ activationAsk: null, activateRequest: null, activateMode: false });
  });
  afterEach(() => {
    act(() => useAppStore.getState().answerActivation(false));
    useAppStore.setState({ activationAsk: null });
    vi.useRealTimers();
    vi.clearAllMocks();
  });

  it("takes one token off the pile, asks first, and activates on confirm", async () => {
    render(<Board />);
    expect(tokens()).toBe(3);
    expect(pool()).toHaveAttribute("title", "Drag onto a system to activate it");
    grab();
    over("tile-101");
    expect(useHeldStore.getState()).toMatchObject({
      faction: "sol",
      pieces: [{ kind: "token", id: "tactic", count: 1 }],
    });
    expect(tokens()).toBe(2);
    expect(useAppStore.getState().dragOver).toMatchObject({ position: "101", valid: true });
    pointer("pointerup");
    // Dropped on a legal system: the activation menu is up and nothing is sent yet.
    expect(useAppStore.getState().activationAsk).toEqual({
      position: "101",
      x: 200,
      y: 200,
    });
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    await act(async () => {
      useAppStore.getState().answerActivation(true);
      await Promise.resolve();
    });
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("101");
    await act(() => vi.runAllTimersAsync());
    expect(useHeldStore.getState().pieces).toEqual([]);
    expect(useAppStore.getState().dragOver).toBeNull();
  });

  it("Cancel on the menu sends nothing and glides the token home", async () => {
    render(<Board />);
    grab();
    over("tile-101");
    pointer("pointerup");
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    await act(async () => {
      useAppStore.getState().answerActivation(false);
      await Promise.resolve();
    });
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    expect(useTokenLanding.getState().position).toBeNull();
    act(() => void vi.advanceTimersByTime(GLIDE_MS));
    expect(tokens()).toBe(3);
    expect(useHeldStore.getState().pieces).toEqual([]);
  });

  it("unmounting the pool cancels a pending ask; a later confirm never posts", async () => {
    const { unmount } = render(<Board />);
    grab();
    over("tile-101");
    pointer("pointerup");
    expect(useAppStore.getState().activationAsk).not.toBeNull();
    unmount();
    expect(useAppStore.getState().activationAsk).toBeNull();
    await act(async () => {
      useAppStore.getState().answerActivation(true);
      await Promise.resolve();
    });
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it.each([
    ["a system with my token", "tile-102"],
    ["nothing (off the map)", null],
  ])("dropped on %s it glides back and sends nothing", (_where, id) => {
    render(<Board />);
    grab();
    over(id);
    expect(useAppStore.getState().dragOver?.valid ?? false).toBe(false);
    pointer("pointerup");
    expect(tokens()).toBe(2);
    act(() => void vi.advanceTimersByTime(GLIDE_MS));
    expect(tokens()).toBe(3);
    expect(useHeldStore.getState().pieces).toEqual([]);
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("Esc puts the token back; a refusal of the backend too", async () => {
    render(<Board />);
    grab();
    over("tile-101");
    fireEvent.keyDown(window, { key: "Escape" });
    pointer("pointerup");
    act(() => void vi.advanceTimersByTime(GLIDE_MS));
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    expect(tokens()).toBe(3);

    mocks.activateSystem.mockRejectedValue(new Error("422"));
    grab();
    over("tile-101");
    pointer("pointerup");
    await act(async () => {
      useAppStore.getState().answerActivation(true);
      await Promise.resolve();
    });
    await act(() => vi.runAllTimersAsync());
    expect(tokens()).toBe(3);
    expect(useHeldStore.getState().pieces).toEqual([]);
  });

  it("is no drag source when activation is not possible", () => {
    mocks.gameState = { ...mocks.gameState, activeSystem: "101" };
    render(<Board />);
    expect(pool()).not.toHaveAttribute("title");
    grab();
    over("tile-101");
    expect(tokens()).toBe(3);
    expect(useHeldStore.getState().pieces).toEqual([]);
  });

  it("another player's pool is never a drag source", () => {
    render(<Board faction="hacan" />);
    expect(screen.queryByRole("group", { name: /Tactic pool/ })).toBeNull();
    grab();
    over("tile-101");
    expect(useHeldStore.getState().pieces).toEqual([]);
  });
});
