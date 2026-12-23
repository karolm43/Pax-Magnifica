import { StrictMode } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TabActiveContext } from "@/hooks/useIsTabActive";
import { useAppStore } from "@/state/appStore";
import { ActivatePrompt } from "./ActivatePrompt";

const mine = { phase: "action", activeTurnPlayer: "red", activeSystem: null as string | null };
const me = { discordId: "p1", color: "red", actionsLeft: 1 };
const world = vi.hoisted(() => ({ game: {} as object | undefined, desk: {} as object | undefined }));
vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: world.game }) }));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({ useDeskPlayer: () => world.desk }));

const prompt = () => screen.queryByRole("status");
const mode = () => useAppStore.getState().activateMode;
const set = (state: Partial<ReturnType<typeof useAppStore.getState>>) => act(() => useAppStore.setState(state));
const screenOf = (onMap: boolean) => <StrictMode><TabActiveContext value={onMap}><ActivatePrompt /></TabActiveContext></StrictMode>;
let show: (onMap?: boolean) => void;
let leaveScreen: () => void;

beforeEach(() => {
  useAppStore.setState({ activateMode: false, activationAsk: null });
  world.game = mine;
  world.desk = me;
  const { rerender, unmount } = render(screenOf(true));
  leaveScreen = unmount;
  show = (onMap = true) => rerender(screenOf(onMap));
});

describe("ActivatePrompt", () => {
  it("says what to do while a system is being chosen, and Cancel leaves the mode", () => {
    expect(prompt()).toBeNull();
    set({ activateMode: true });
    expect(prompt()).toHaveTextContent("Click a system on the map");
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(prompt()).toBeNull();
    expect(mode()).toBe(false);
  });

  it("Escape leaves the mode, and does nothing outside it", () => {
    set({ activateMode: true });
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(mode()).toBe(false);
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(mode()).toBe(false);
  });

  it("steps aside while the confirmation bubble is open", () => {
    set({ activateMode: true, activationAsk: { position: "101", x: 0, y: 0 } });
    expect(prompt()).toBeNull();
    set({ activationAsk: null });
    expect(prompt()).toBeInTheDocument();
  });

  it("is not there on another page, and is back with the map", () => {
    set({ activateMode: true });
    show(false);
    expect(prompt()).toBeNull();
    show(true);
    expect(prompt()).toBeInTheDocument();
  });

  it.each([
    ["a timing window is open", { ...mine, pendingWindow: { kind: "x" } }, me],
    ["the game state is missing", undefined, me],
    ["the desk is missing", mine, undefined],
  ])("only hides while %s, and comes back with the mode still on", (_, game, desk) => {
    set({ activateMode: true });
    world.game = game;
    world.desk = desk;
    show();
    expect(prompt()).toBeNull();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(mode()).toBe(true);
    world.game = mine;
    world.desk = me;
    show();
    expect(prompt()).toBeInTheDocument();
  });

  it.each([
    ["the turn is over", { ...mine, activeTurnPlayer: "blue" }],
    ["the phase is over", { ...mine, phase: "status", activeTurnPlayer: null }],
    ["a dragged token activated a system", { ...mine, activeSystem: "101" }],
    ["the player has passed", mine, { ...me, passed: true }],
    ["no action is left", mine, { ...me, actionsLeft: 0 }],
  ])("the mode ends when %s, and does not come back by itself", (_, game, desk: object = me) => {
    set({ activateMode: true });
    world.game = game;
    world.desk = desk;
    show();
    expect(prompt()).toBeNull();
    expect(mode()).toBe(false);
    world.game = mine;
    world.desk = me;
    show();
    expect(prompt()).toBeNull();
  });

  it("the mode ends with the screen", () => {
    set({ activateMode: true });
    leaveScreen();
    expect(mode()).toBe(false);
  });

  it("does not pass to the next player of a local game", () => {
    set({ activateMode: true });
    world.game = { ...mine, activeTurnPlayer: "blue" };
    world.desk = { discordId: "p2", color: "blue", actionsLeft: 1 };
    show();
    expect(prompt()).toBeNull();
    expect(mode()).toBe(false);
  });
});
