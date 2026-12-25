import { act, fireEvent, render } from "@testing-library/react";
import { StrictMode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityEntry, ActivityFact, ActivityFeed, ActivityPlayer } from "@/api/boardQueries";
import { useBattleSignatureFx } from "@/domains/battle/battleSignatureStore";
import { useDiceGate } from "@/domains/dice/diceGate";
import { ORCHESTRA_SCENE_MS, useHeroFx } from "./heroBoardFx";
import { KeyMomentStage } from "./KeyMomentStage";
import { SLEEPER_TAKEN, STELLAR_CONVERTER } from "./keyMoments";

/**
 * T-0521: a blocking key moment is a blocking scene for the DOM-marker windows (strategy
 * modals, pills, the Technology overlay) - from the dice wait before the portrait scene,
 * through the scene, to the board effect. The stage carries `data-blocking-scene` while it
 * plays (the same span the `diceGate` holds new windows for); a tier-B / battle-only moment
 * and a hero still waiting for its own decision never mark, so they never block.
 */
const feedRef: { current: ActivityFeed | undefined } = { current: undefined };
const gameRef: { current: Record<string, unknown> } = { current: {} };
const client = { player: "p1" as string | null, reduced: false };

vi.mock("@/api/useBoardEditor", async () => {
  const actual = await vi.importActual<typeof import("@/api/useBoardEditor")>(
    "@/api/useBoardEditor",
  );
  return { ...actual, useActivityFeed: () => ({ data: feedRef.current }) };
});

vi.mock("@/domains/network/useNetworkMe", async () => {
  const actual = await vi.importActual<typeof import("@/domains/network/useNetworkMe")>(
    "@/domains/network/useNetworkMe",
  );
  return { ...actual, useNetworkMe: () => ({ data: { player_id: client.player } }) };
});

vi.mock("@/shared/motion/motionPolicy", async () => {
  const actual = await vi.importActual<typeof import("@/shared/motion/motionPolicy")>(
    "@/shared/motion/motionPolicy",
  );
  return {
    ...actual,
    useMotionPolicy: () => ({ reduced: client.reduced, fast: false, factionFx: "on" }),
  };
});

vi.mock("@/api/useGameState", async () => {
  const actual = await vi.importActual<typeof import("@/api/useGameState")>("@/api/useGameState");
  return { ...actual, useGameState: () => ({ data: gameRef.current }) };
});

vi.mock("@/api/useNewGame", async () => {
  const actual = await vi.importActual<typeof import("@/api/useNewGame")>(
    "@/api/useNewGame",
  );
  return { ...actual, useFactions: () => ({ data: [] }) };
});

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual<typeof import("react-router-dom")>("react-router-dom");
  return { ...actual, useParams: () => ({ mapid: "game" }) };
});

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

const entry = (seq: number, facts: ActivityFact[]): ActivityEntry => ({
  seq,
  is_current: true,
  created_at: null,
  activity: {
    kind: "combat",
    action: "component.use",
    actor_id: "p1",
    target_id: "p2",
    subject: null,
    detail: null,
    round: 3,
    phase: "action",
    facts,
  },
});

const player = (faction: string, color: string): ActivityPlayer => ({
  faction,
  color,
  display_name: faction,
  is_bot: false,
});

/** Render the stage, then hand it a NEW entry: the first read only anchors the feed. */
function stageWith(next: ActivityEntry) {
  const view = render(<KeyMomentStage />);
  feedRef.current = {
    entries: [next],
    players: feedRef.current!.players,
    current_seq: next.seq,
  };
  act(() => view.rerender(<KeyMomentStage />));
  return view;
}

beforeEach(() => {
  if (typeof globalThis.ResizeObserver === "undefined") {
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
  }
  useBattleSignatureFx.getState().stop();
  useDiceGate.getState().setScene(false);
  feedRef.current = {
    entries: [],
    players: { p1: player("mentak", "red"), p2: player("sol", "blue") },
    current_seq: null,
  };
  gameRef.current = {};
  client.player = "p1";
  client.reduced = false;
});

afterEach(() => {
  act(() => useBattleSignatureFx.getState().stop());
  useDiceGate.getState().setScene(false);
  vi.useRealTimers();
});

describe("resolved faction events (T-0949)", () => {
  const rally = fact({ type: "icon_rally", player_id: "p1", value: "105", detail: "101", units: { cruiser: 1 } });
  const shred = fact({ type: "sundered", player_id: "p2", position: "tr", units: { destroyer: 1 } });
  const select = fact({ type: "ability_used", value: "breakthroughs:deepwroughtbt", player_id: "p2" });
  const paid = entry(41, [{ ...select, position: "103", detail: "spends 3 trade goods and gives a promissory note" }]);
  const run = () => useHeroFx.getState().run;

  it("StrictMode plays a single combined fleet, then releases the gate", () => {
    const stage = () => <StrictMode><KeyMomentStage /></StrictMode>;
    const view = render(stage());
    feedRef.current = { ...feedRef.current!, entries: [entry(40, [shred, { ...shred, units: { carrier: 1 } }])] };
    view.rerender(stage());
    expect(run()).toMatchObject({ recipe: { mark: "sundered" }, lost: { carrier: 1, destroyer: 1 } });
    fireEvent.click(view.getByRole("button", { name: "Skip" }));
    expect(run()).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });

  it.each(["payment", "battle", "playing"])("player undo at a higher seq drops the %s branch", state => {
    vi.useFakeTimers();
    feedRef.current!.players.p1 = player("deepwrought", "red");
    if (state === "battle") gameRef.current = { activeCombat: {} };
    const view = stageWith(state === "payment" ? paid : entry(41, [rally, shred]));
    if (state === "playing") expect(run()?.recipe.mark).toBe("icon");
    else expect(run()).toBeNull();
    gameRef.current = {};
    feedRef.current = { ...feedRef.current!, current_seq: 42, entries: [entry(42, [])] };
    view.rerender(<KeyMomentStage />);
    act(() => { vi.advanceTimersByTime(1000); });
    expect(run()).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });

  it.each(["p1", "p2", null])("queues once without captions for client %s; skip and reload leave no mark", viewer => {
    vi.useFakeTimers();
    client.player = viewer;
    const view = stageWith(entry(40, [rally, shred]));
    expect(run()?.recipe.mark).toBe("icon");
    expect(view.queryByRole("status")).toBeNull();
    expect(view.queryByRole("heading")).toBeNull();
    const first = run();
    feedRef.current = { ...feedRef.current! };
    view.rerender(<KeyMomentStage />);
    expect(run()).toBe(first);
    fireEvent.click(view.getByRole("button", { name: "Skip" }));
    expect(run()).toMatchObject({ recipe: { mark: "sundered" }, victim: { color: "blue" }, lost: { destroyer: 1 } });
    view.unmount();
    render(<KeyMomentStage />);
    act(() => { vi.advanceTimersByTime(10000); });
    expect(run()).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });

  it("undo clears the playing and queued marks and redo does not start them again", () => {
    const view = stageWith(entry(42, [rally, shred]));
    expect(run()?.recipe.mark).toBe("icon");
    for (const current_seq of [41, 42]) {
      feedRef.current = { ...feedRef.current!, current_seq };
      view.rerender(<KeyMomentStage />);
      expect(run()).toBeNull();
      expect(useDiceGate.getState().scene).toBe(false);
    }
  });

  it("parks behind combat; a reduced mark takes neither the gate nor Skip", () => {
    vi.useFakeTimers();
    client.reduced = true;
    gameRef.current = { activeCombat: {} };
    const view = stageWith(entry(44, [shred]));
    expect(run()).toBeNull();
    gameRef.current = {};
    view.rerender(<KeyMomentStage />);
    expect(run()?.recipe.mark).toBe("sundered");
    expect(view.queryByRole("button", { name: "Skip" })).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
    act(() => { vi.advanceTimersByTime(1200); });
    expect(run()).toBeNull();
  });

  it.each(["payment", "research", "both"])("Visionaria waits for the choice and plays only %s", outcome => {
    vi.useFakeTimers();
    feedRef.current!.players.p1 = player("deepwrought", "red");
    gameRef.current = { pendingOffers: [{ label: "Visionaria Select: research", playerId: "p2" }] };
    const view = stageWith(paid);
    act(() => { vi.advanceTimersByTime(5000); });
    expect(run()).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
    gameRef.current = {};
    const answer = entry(42, [
      ...(outcome === "payment" ? [] : [fact({ type: "tech", player_id: "p2", value: "nm" })]),
      ...(outcome === "both" ? [{ ...select, player_id: "p1", detail: "also gains Neural Motivator" }] : []),
    ]);
    feedRef.current = { ...feedRef.current!, entries: [paid, answer], current_seq: 42 };
    view.rerender(<KeyMomentStage />);
    act(() => { vi.advanceTimersByTime(1000); });
    expect(run()).toMatchObject({ recipe: { mark: "visionaria" }, faction: "deepwrought", color: "red",
      victim: { faction: "sol" }, detail: outcome, areas: [{ position: "103" }] });
    act(() => { vi.advanceTimersByTime(5300); });
    expect(run()).toBeNull();
  });
});

describe("key moment as a blocking scene (T-0521)", () => {
  it("the hero portrait scene carries data-blocking-scene", () => {
    stageWith(
      entry(41, [
        fact({ type: "leader", player_id: "p1", value: "mentakhero", detail: "purged" }),
        fact({ type: "ability_used", player_id: "p1", value: "leaders:mentakhero", victim: "p2" }),
      ]),
    );

    const stage = document.querySelector('[data-kind="hero"]');
    expect(stage).not.toBeNull();
    expect(stage).toHaveAttribute("data-blocking-scene");
    expect(useDiceGate.getState().scene).toBe(true);
  });

  it("the dice wait before the Fracture scene already blocks (hero dice moment)", () => {
    stageWith(entry(41, [fact({ type: "fracture_entered", player_id: "p1", value: "fracture" })]));

    // Still in the `wait` phase (the entry dice land first): no portrait stage yet, but the
    // blocking marker is already up, so no window paints over the rolling dice.
    expect(document.querySelector('[data-kind="fracture"]')).toBeNull();
    expect(document.querySelector("[data-blocking-scene]")).not.toBeNull();
  });

  it("the board phase of a board-only moment (Stellar Converter) carries the marker", () => {
    stageWith(
      entry(41, [
        fact({ type: "relic", player_id: "p1", value: STELLAR_CONVERTER, detail: "lost" }),
        fact({ type: "planet_destroyed", player_id: "p1", value: "arinam", detail: "101" }),
      ]),
    );

    // No portrait stage ever appears for the converter, but its board effect blocks:
    // the marker is up while the effect plays on the map.
    expect(document.querySelector('[data-kind="converter"]')).toBeNull();
    expect(document.querySelector("[data-blocking-scene]")).not.toBeNull();
    expect(useDiceGate.getState().scene).toBe(true);
  });

  it("an obsidian scene keeps the marker through leaving into the board phase (attempt 2)", () => {
    // The Orchestra's portrait, leaving beat and board effect share the marker.
    vi.useFakeTimers();
    stageWith(
      entry(41, [fact({ type: "obsidian_fx", player_id: "p1", value: "104", detail: "obsidian_orchestra" })]),
    );
    const stage = document.querySelector('[data-kind="obsidian"]');
    expect(stage).not.toBeNull();
    expect(stage).toHaveAttribute("data-blocking-scene");

    act(() => {
      vi.advanceTimersByTime(ORCHESTRA_SCENE_MS);
    });
    expect(document.querySelector('[data-leaving="true"]')).not.toBeNull();
    expect(document.querySelector("[data-blocking-scene]")).not.toBeNull();

    act(() => {
      vi.advanceTimersByTime(450); // LEAVE_MS
    });
    // Board phase: the portrait stage is gone, the hidden marker carries the span.
    expect(document.querySelector('[data-kind="obsidian"]')).toBeNull();
    expect(document.querySelector("[data-blocking-scene]")).not.toBeNull();
    expect(useDiceGate.getState().scene).toBe(true);
  });

  it("a battle-only hero continuation (Sleeper Cell weld) never blocks", () => {
    gameRef.current = { activeCombat: { position: "000", step: "roll" } };
    stageWith(
      entry(41, [
        fact({
          type: "ability_used",
          player_id: "p1",
          value: "leaders:mentakhero",
          detail: "Sleeper Cell: ships taken",
          position: "000",
          victim: "p2",
          units: { destroyer: 2, cruiser: 1 },
          lost: { destroyer: 2, cruiser: 1 },
          marker: SLEEPER_TAKEN,
        }),
      ]),
    );

    expect(document.querySelector("[data-blocking-scene]")).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });
});
