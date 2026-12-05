import { Profiler } from "react";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameData } from "@/entities/game/types";
import { useSettingsStore } from "@/state/appStore";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { PlayerHands } from "./PlayerHands";
import { IDLE_MS, LEAVE_MS, clearHands, receivePresence } from "./presenceStore";

/** The stylesheet as text: vitest runs with ``css: false``, so a module import carries no rules. */
const cssSource = readFileSync(join(__dirname, "PlayerHands.module.css"), "utf-8");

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

/** The declarations of the first ``selector`` rule in ``source``, starting the search at ``from``. */
function rule(source: string, selector: string, from = 0): string {
  const start = source.indexOf(selector, from);
  expect(start).toBeGreaterThanOrEqual(0);
  return source.slice(start, source.indexOf("}", start));
}

/** Milliseconds declared for ``property`` in a rule block. */
function declared(block: string, property: string): number {
  return Number(new RegExp(`${property}\\s*:\\s*(\\d+)ms`).exec(block)?.[1]);
}

const REDUCED_MOTION = "@media (prefers-reduced-motion: reduce)";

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

  it("fades after 5 s without movement and comes back", () => {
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
  });

  const leaving = (player: string) =>
    hand(player)!.firstElementChild!.hasAttribute("data-leaving");

  it("the leaving fade (delay + duration) ends before the hand is forgotten", () => {
    const fade = rule(cssSource, ".hand[data-leaving]");
    const wait = declared(fade, "transition-delay");
    const fadeOut = declared(fade, "transition-duration");
    expect(wait).toBeGreaterThan(0);
    expect(wait + fadeOut).toBeLessThan(LEAVE_MS);
  });

  it("reduced motion skips the fade but keeps the wait", () => {
    const fade = rule(cssSource, ".hand[data-leaving]");
    const reduced = rule(cssSource, ".hand[data-leaving]", cssSource.indexOf(REDUCED_MOTION));
    const times = [...reduced.matchAll(/(\d+)ms/g)].map((match) => Number(match[1]));
    expect(times[0]).toBe(0);
    expect(times[1]).toBe(declared(fade, "transition-delay"));
    expect(times[1]).toBeGreaterThan(0);
  });

  it("off the map: fades out where it left, never vanishing in one frame", () => {
    show();
    receive("p2", 40);
    receive("p2", null);
    expect(hand("p2")).toBeVisible();
    expect(leaving("p2")).toBe(true);
    expect(offsetX("p2")).toBeCloseTo(40, 1);
    advance(LEAVE_MS - 1);
    expect(hand("p2")).not.toBeNull();
    advance(1);
    expect(hand("p2")).toBeNull();
  });

  it("back on the map before the fade ends: the same hand, shown again", () => {
    show();
    receive("p2", 40);
    receive("p2", null);
    advance(LEAVE_MS / 2);
    receive("p2", 60);
    expect(leaving("p2")).toBe(false);
    advance(LEAVE_MS);
    expect(hand("p2")).toBeVisible();
    expect(offsetX("p2")).toBeCloseTo(60, 1);
  });

  it("a null pointer of a hand never shown draws nothing", () => {
    show();
    receive("p2", null);
    expect(hand("p2")).toBeNull();
  });

  it("clearHands while a hand is leaving cancels the removal; the next hand lives on", () => {
    show();
    receive("p2", 40);
    receive("p2", null);
    expect(leaving("p2")).toBe(true);
    act(() => clearHands());
    expect(hand("p2")).toBeNull();
    receive("p2", 60);
    advance(LEAVE_MS + 1);
    expect(hand("p2")).toBeVisible();
    expect(leaving("p2")).toBe(false);
    advance(IDLE_MS);
    expect(hand("p2")!.firstElementChild!.hasAttribute("data-idle")).toBe(true);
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
