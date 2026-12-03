import { Profiler } from "react";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameData } from "@/entities/game/types";
import { useSettingsStore } from "@/state/appStore";
import { PlayerHands } from "./PlayerHands";
import { IDLE_MS, clearHands, receivePresence } from "./presenceStore";

let network = true;
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network, authenticated: true, player_id: "p1" } }),
}));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => undefined }));
const motion = vi.hoisted(() => ({ reduced: false }));
vi.mock("@/shared/motion/motionPolicy", () => ({ prefersReducedMotion: () => motion.reduced }));

const IDS = ["p1", "p2", "p3", "p4", "p5", "p6"];
const GAME = {
  tiles: { "000": { position: "000", systemId: "18", properties: { x: 100, y: 200 } } },
  tilePositions: ["000:18"],
  ringCount: 3,
  boardTurns: 0,
  factionColorMap: {},
  playerData: IDS.map((id) => ({
    discordId: id,
    faction: `faction-${id}`,
    color: "red",
    playerName: `Ann ${id}`,
  })),
} as unknown as GameData;

const receive = (player: string, x: number | null, held: unknown[] = []) =>
  act(() =>
    receivePresence(
      JSON.stringify({
        type: "presence",
        player,
        pointer: x === null ? null : { tile: "000", x, y: 0 },
        held,
      }),
    ),
  );
const advance = (ms: number) =>
  act(() => {
    vi.advanceTimersByTime(ms);
  });
const hand = (player: string) => screen.queryByRole("group", { name: `Ann ${player}'s hand` });
/** Unscaled x on the board; the centre of tile 000 is at 100 + 345 / 2. */
const offsetX = (player: string) =>
  Number(/translate3d\((-?[\d.]+)px/.exec(hand(player)!.style.transform)![1]) - 272.5;
const show = () => render(<PlayerHands gameData={GAME} mapZoom={0.5} />);

describe("PlayerHands", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    network = true;
    motion.reduced = false;
    useSettingsStore.getState().updateSettings({ showPlayerHands: true });
  });

  afterEach(() => {
    cleanup();
    clearHands();
    vi.useRealTimers();
  });

  it("shows another player's hand at the spot they point at, never one's own", () => {
    show();
    receive("p2", 40);
    receive("p1", 40);
    expect(hand("p2")).toBeVisible();
    expect(offsetX("p2")).toBeCloseTo(40, 1);
    expect(hand("p1")).toBeNull();
  });

  it("glides to the next position", () => {
    show();
    receive("p2", 0);
    receive("p2", 100);
    advance(40);
    expect(offsetX("p2")).toBeGreaterThan(5);
    expect(offsetX("p2")).toBeLessThan(95);
    advance(600);
    expect(offsetX("p2")).toBeCloseTo(100, 1);
  });

  it("jumps with reduced motion", () => {
    motion.reduced = true;
    show();
    receive("p2", 0);
    receive("p2", 100);
    expect(offsetX("p2")).toBeCloseTo(100, 1);
  });

  it("fades after 5 s without movement, comes back, and goes away with a null pointer", () => {
    show();
    receive("p2", 0);
    const faded = () => hand("p2")!.firstElementChild!.hasAttribute("data-idle");
    advance(IDLE_MS - 1);
    expect(faded()).toBe(false);
    advance(1);
    expect(faded()).toBe(true);
    receive("p2", 90);
    expect(faded()).toBe(false);
    expect(offsetX("p2")).toBeCloseTo(90, 1);
    receive("p2", null);
    expect(hand("p2")).toBeNull();
  });

  it("shows the pieces the player holds", () => {
    show();
    receive("p2", 0, [{ kind: "unit", id: "cv", count: 2 }]);
    expect(screen.getByRole("group", { name: "Held pieces" })).toBeInTheDocument();
    expect(screen.getAllByRole("img")).toHaveLength(2);
    receive("p2", 10);
    expect(screen.queryByRole("group", { name: "Held pieces" })).toBeNull();
  });

  it("moves five hands, some with pieces, without a single React commit", () => {
    const onRender = vi.fn();
    render(
      <Profiler id="hands" onRender={onRender}>
        <PlayerHands gameData={GAME} mapZoom={0.5} />
      </Profiler>,
    );
    const others = IDS.slice(1);
    const held = [{ kind: "unit", id: "cv", count: 1 }];
    others.forEach((id) => receive(id, 0, held));
    onRender.mockClear();
    for (let x = 1; x <= 20; x++) {
      others.forEach((id) => receive(id, x, held));
      advance(50);
    }
    advance(500);
    expect(offsetX("p6")).toBeCloseTo(20, 1);
    expect(onRender).not.toHaveBeenCalled();
  });

  it("shows nothing when the setting is off", () => {
    show();
    receive("p2", 0);
    act(() => useSettingsStore.getState().updateSettings({ showPlayerHands: false }));
    expect(hand("p2")).toBeNull();
  });

  it("draws nothing at all in a local game", () => {
    network = false;
    const { container } = show();
    receive("p2", 0);
    expect(container).toBeEmptyDOMElement();
  });
});
