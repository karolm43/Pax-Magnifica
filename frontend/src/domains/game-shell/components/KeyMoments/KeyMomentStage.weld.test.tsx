import { StrictMode } from "react";
import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type {
  ActivityEntry,
  ActivityFact,
  ActivityFeed,
  ActivityPlayer,
} from "@/api/boardQueries";
import { useBattleSignatureFx } from "@/domains/battle/battleSignatureStore";
import { BattleSignatureFx } from "@/domains/battle/BattleSignatureFx";
import { useDiceGate } from "@/domains/dice/diceGate";
import { HeroBoardFxLayer } from "@/domains/map/components/layers/HeroBoardFxLayer";
import type { Tile } from "@/entities/game/types";
import { KeyMomentStage } from "./KeyMomentStage";
import { SLEEPER_TAKEN } from "./keyMoments";
import { useHeroFx } from "./heroBoardFx";

/**
 * T-0172 rework: the Sleeper Cell placement note continues Ipswitch's scene - it must NOT replay
 * the 5.6 s portrait scene and must NOT hold decision windows (`diceGate`); the `salvage` battle
 * layer (the weld, one plate set per ship) is the whole moment.
 */
const feedRef: { current: ActivityFeed | undefined } = { current: undefined };
const gameRef: { current: Record<string, unknown> } = { current: {} };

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
  return { ...actual, useNetworkMe: () => ({ data: { player_id: "p1" } }) };
});

vi.mock("@/shared/motion/motionPolicy", async () => {
  const actual = await vi.importActual<typeof import("@/shared/motion/motionPolicy")>(
    "@/shared/motion/motionPolicy",
  );
  return {
    ...actual,
    useMotionPolicy: () => ({ reduced: false, fast: false, factionFx: "on" }),
  };
});

vi.mock("@/api/useGameState", async () => {
  const actual = await vi.importActual<typeof import("@/api/useGameState")>("@/api/useGameState");
  return { ...actual, useGameState: () => ({ data: gameRef.current }) };
});

vi.mock("@/api/useNewGame", async () => {
  const actual = await vi.importActual<typeof import("@/api/useNewGame")>("@/api/useNewGame");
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

const placement = (marker: string | null): ActivityEntry =>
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
      marker,
    }),
  ]);

/** Render the stage, then hand it a NEW entry: the first read only anchors the feed. */
function stageWith(next: ActivityEntry) {
  const view = render(<KeyMomentStage />);
  feedRef.current = {
    entries: [next],
    players: { p1: player("mentak", "red"), p2: player("sol", "blue") },
    current_seq: next.seq,
  };
  act(() => view.rerender(<KeyMomentStage />));
  return view;
}

beforeEach(() => {
  // HeroScene's portrait measures its figure; jsdom has no ResizeObserver.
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
  // The battle window is open: Sleeper Cell places ships during a space combat.
  gameRef.current = { activeCombat: { position: "000", step: "roll" } };
});

afterEach(() => {
  vi.useRealTimers();
  act(() => useBattleSignatureFx.getState().stop());
  useDiceGate.getState().setScene(false);
});

vi.mock("@/api/usePlayerData", () => ({ usePlayerData: () => ({ data: [] }) }));

describe("field signatures", () => {
  it.each([
    ["breakthroughs:letnevbt", "gravleash", true],
    ["breakthroughs:muaatbt", "avernus", false],
    ["promissory_notes:terraform", "terraces", false],
    ["units:mahact_mech", "starlancer", false],
    ["abilities:devotion", "devotion", true],
    ["units:naaz_mech", "eidolon", true],
    ["units:naaz_mech_space", "touchdown", true],
    ["units:naaz_mech_space", "touchdown", false],
    ["breakthroughs:naazbt", "maximum", false],
    ["breakthroughs:naazbt", "refit", true],
    ["breakthroughs:keleresbt", "vigilia", false],
    ["leaders:mahactcommander", "recall", false],
    ["technologies:lgf", "lazax", false],
    ["units:nomad_flagship", "memoria", false],
    ["units:nomad_flagship2", "memoriaII", false],
  ] as const)("%s plays only on its public note, once per use, and releases the stage", (value, mark, battle) => {
    vi.useFakeTimers();
    if (!battle) gameRef.current = {};
    const note = fact({
      type: "ability_used", value, player_id: "p1", position: "000", victim: "p2",
      ...(mark === "devotion" && { units: { cruiser: 1 }, detail: "1 hit on dreadnought" }),
      ...(mark === "refit" && { detail: "Eidolon Maximum repaired", planet: "meer" }),
      ...(mark === "maximum" && { detail: "Eidolon Maximum in system 000" }),
      ...(mark === "lazax" && { units: { infantry: 1 }, planet: "mr" }),
      ...(mark.startsWith("memoria") && { source_position: "102", detail: "jumped", victim: null }),
    });
    const view = stageWith(entry(1, [{ ...note, value: `${value}_other` }]));
    const run = () => battle ? useBattleSignatureFx.getState().run : useHeroFx.getState().run;
    expect(run()).toBeNull();
    for (const seq of [2, 3]) {
      feedRef.current = { ...feedRef.current!, entries: [entry(seq, [note])], current_seq: seq };
      view.rerender(<KeyMomentStage />);
      expect(run()?.recipe.mark).toBe(mark);
      if (mark === "devotion") {
        expect(run()).toMatchObject({ hitShip: "dreadnought", units: { cruiser: 1 }, lost: null });
      }
      if (!battle) expect(useHeroFx.getState().run?.areas?.[0].position).toBe("000");
      if (mark.startsWith("memoria")) {
        expect(useHeroFx.getState().run?.areas?.[1]).toMatchObject({ position: "102", kind: "loss" });
      }
      act(() => { vi.advanceTimersByTime(run()!.recipe.ms + 1); });
      expect(run()).toBeNull();
      expect(useDiceGate.getState().scene).toBe(false);
    }
  });

  it("Memoria flies from the reported source to the gain, not in area order", () => {
    gameRef.current = {};
    // movement.py:453, test_nomad.py:331: only the endpoints of the extra-adjacency hop.
    stageWith(entry(1, [fact({
      type: "ability_used", player_id: "p1", value: "units:nomad_flagship",
      detail: "jumped", source_position: "101", position: "103",
    })]));
    expect(useHeroFx.getState().run?.areas).toEqual([
      { position: "103", kind: "gain", self: true },
      { position: "101", kind: "loss", self: true },
    ]);
    const tiles = ["101", "103"].map((position, i) => ({
      position, systemId: i ? "47" : "53", properties: { x: i * 900, y: 0 }, planets: {}, unitsByFaction: {},
    } as Tile));
    const { container } = render(<HeroBoardFxLayer tiles={tiles} contentSize={{ width: 1400, height: 500 }} />);
    const jump = container.querySelector('[data-mark="memoria"]');
    expect(jump).toHaveAttribute("data-origin", "101");
    expect(jump).toHaveAttribute("data-target", "103");
  });

  it("Maximum repairs in battle while the card return waits for combat to close", () => {
    vi.useFakeTimers();
    const value = "breakthroughs:naazbt";
    const view = stageWith(entry(1, [fact({
      type: "ability_used", player_id: "p1", value, detail: "Eidolon Maximum repaired", position: "000",
    })]));
    const battle = render(<BattleSignatureFx attackerFaction="mentak" defenderFaction="sol" />);
    expect(battle.container.querySelector('[data-sig="refit"]')).toBeInTheDocument();
    const gone = fact({ type: "ability_used", player_id: "p1", value,
      detail: "Eidolon Maximum gone - card returned to the play area" });
    feedRef.current = { ...feedRef.current!, entries: [entry(2, [gone])], current_seq: 2 };
    view.rerender(<KeyMomentStage />);
    act(() => { vi.advanceTimersByTime(1200); });
    expect(useBattleSignatureFx.getState().run).toBeNull();
    expect(view.queryByRole("status")).toBeNull();
    act(() => { vi.advanceTimersByTime(5000); });
    gameRef.current = {};
    view.rerender(<KeyMomentStage />);
    expect(view.getByRole("status", { name: /Card returned/ })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1200); });
    expect(view.queryByRole("status")).toBeNull();
  });

  // activity.py:1167,1512-1550,2283: public deltas precede automatic notes. On transfer
  // the recipient's nested COMPONENT_GAINED resolves before the old holder's planet trigger.
  const shardGain = [
    fact({ type: "vp", player_id: "p1", delta: 1 }),
    fact({ type: "relic", player_id: "p1", value: "shard", detail: "gained" }),
  ];
  const shardNote = fact({ type: "ability_used", player_id: "p1", value: "relics:shard" });
  it.each([
    ["Shard gain", [...shardGain, shardNote], "Shard of the Throne: mentak +1 VP", 2900],
    ["Shard transfer", [
      ...shardGain,
      fact({ type: "vp", player_id: "p2", delta: -1 }),
      fact({ type: "relic", player_id: "p2", value: "shard", detail: "lost" }),
      shardNote, { ...shardNote, player_id: "p2", position: "101" },
    ], "Shard of the Throne: mentak takes it from sol, +1 VP", 2900],
    ["Obsidian draw", [
      fact({ type: "hand", player_id: "p1", value: "secret_objectives", delta: 1 }),
      fact({ type: "relic", player_id: "p1", value: "obsidian", detail: "gained" }),
      fact({ type: "ability_used", player_id: "p1", value: "relics:obsidian" }),
    ], "Secret drawn: mentak", 1200],
  ] as const)("%s waits out an invasion and plays once", (_, facts, name, ms) => {
    vi.useFakeTimers();
    gameRef.current = { activeInvasion: { position: "101" } };
    const view = stageWith(entry(1, [...facts]));
    expect(view.queryByRole("status")).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
    act(() => { vi.advanceTimersByTime(5000); });
    gameRef.current = {};
    view.rerender(<KeyMomentStage />);
    expect(view.getByRole("status", { name })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(ms - 1); });
    view.rerender(<KeyMomentStage />);
    expect(view.getByRole("status", { name })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1); });
    expect(view.queryByRole("status")).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });

  it("plays the parked card then the card arriving with battle closure exactly once", () => {
    vi.useFakeTimers();
    const view = render(<KeyMomentStage />, { wrapper: StrictMode });
    const first = entry(1, [fact({
      type: "ability_used", player_id: "p1", value: "breakthroughs:naazbt",
      detail: "Eidolon Maximum gone - card returned to the play area",
    })]);
    feedRef.current = { ...feedRef.current!, entries: [first], current_seq: 1 };
    view.rerender(<KeyMomentStage />);
    expect(view.queryByRole("status")).toBeNull();

    gameRef.current = {};
    feedRef.current = { ...feedRef.current, entries: [first, entry(2, [...shardGain, shardNote])], current_seq: 2 };
    view.rerender(<KeyMomentStage />);
    expect(view.getByRole("status", { name: /Card returned/ })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1200); });
    expect(view.getByRole("status", { name: "Shard of the Throne: mentak +1 VP" })).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(2900); });
    expect(view.queryByRole("status")).toBeNull();
  });

  it("restarts the same card mark for a second player in one entry", () => {
    vi.useFakeTimers();
    gameRef.current = {};
    const view = stageWith(entry(1, ["p1", "p2"].map((player_id) => fact({
      type: "ability_used", player_id, value: "relics:obsidian", detail: "discarded 1 secret objective",
    }))));
    const first = view.getByRole("status", { name: "Secret discarded: mentak" });
    act(() => { vi.advanceTimersByTime(1200); });
    expect(view.getByRole("status", { name: "Secret discarded: sol" })).not.toBe(first);
  });

  it.each([
    ["promissory_notes:dark_pact", "you each gain 1 TG", /\+1 TG each: sol.*mentak/, 1200],
    ["promissory_notes:blood_pact", "+4 votes", /\+4 votes: mentak/, 1200],
    ["abilities:telepathic", null, /First in initiative: mentak/, 1200],
    ["breakthroughs:yinbt", "alliance: Sol (Claire)", /Yin Ascendant: Sol \(Claire\)/, 3300],
    ["breakthroughs:naazbt", "Eidolon Maximum gone - card returned to the play area", /Card returned/, 1200],
    ["relics:obsidian", "discarded 1 secret objective", /Secret discarded: mentak/, 1200],
    ["relics:thesilverflame", "rolled 10", /mentak · \+1 VP/, 3400],
    ["relics:thesilverflame", "rolled 3", /mentak · Home system purged/, 3400],
  ] as const)("%s announces the public outcome once, even across a feed refresh", (value, detail, name, ms) => {
    vi.useFakeTimers();
    const note = fact({ type: "ability_used", value, player_id: "p1", victim: "p2", detail });
    const view = stageWith(entry(1, [{ ...note, value: `${value}_other` }]));
    expect(view.queryByRole("status")).toBeNull();
    feedRef.current = { ...feedRef.current!, entries: [entry(2, [note])], current_seq: 2 };
    view.rerender(<KeyMomentStage />);
    expect(view.queryByRole("status")).toBeNull();
    gameRef.current = {};
    view.rerender(<KeyMomentStage />);
    expect(view.getByRole("status", { name })).toBeTruthy();
    if (ms === 1200) expect(view.queryByRole("button", { name: /Skip/ })).toBeNull();
    act(() => { vi.advanceTimersByTime(ms - 1); });
    view.rerender(<KeyMomentStage />);
    expect(view.getByRole("status", { name })).toBeTruthy();
    act(() => { vi.advanceTimersByTime(1); });
    expect(view.queryByRole("status")).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });

  it("ignores a pact play, a PAX gate link, an ordinary move and an unrelated breakthrough note", () => {
    const view = stageWith(entry(1, [
      "promissory_notes:dark_pact", "promissory_notes:blood_pact", "technologies:lgf",
      "units:nomad_flagship2", "breakthroughs:naazbt", "breakthroughs:yinbt", "relics:thesilverflame",
    ].map((value) => fact({ type: "ability_used", value, player_id: "p1", position: "000" }))));
    expect(view.queryByRole("status")).toBeNull();
    expect(useHeroFx.getState().stageBusy).toBe(false);
  });
});

describe("Sleeper Cell weld (T-0172)", () => {
  it("a marked placement note plays only the battle weld - no portrait scene, no scene gate", () => {
    stageWith(placement(SLEEPER_TAKEN));

    const run = useBattleSignatureFx.getState().run;
    expect(run?.component).toBe("leaders:mentakhero");
    expect(run?.recipe.mark).toBe("salvage");
    // The ships really taken ride along, one plate set per ship.
    expect(run?.lost).toEqual({ destroyer: 2, cruiser: 1 });

    // No blocking portrait scene and no decision window held behind it.
    expect(document.querySelector('[data-kind="hero"]')).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });

  it("the purge itself still opens the hero scene (only later notes are continuations)", () => {
    stageWith(
      entry(41, [
        fact({ type: "leader", player_id: "p1", value: "mentakhero", detail: "purged" }),
        fact({ type: "ability_used", player_id: "p1", value: "leaders:mentakhero", victim: "p2" }),
      ]),
    );

    expect(document.querySelector('[data-kind="hero"]')).not.toBeNull();
    expect(useDiceGate.getState().scene).toBe(true);
  });

  it("an unmarked note from any hero is not a hero scene at all", () => {
    stageWith(
      entry(41, [
        fact({ type: "ability_used", player_id: "p1", value: "leaders:yssarilhero", detail: "shows a card" }),
      ]),
    );

    expect(document.querySelector('[data-kind="hero"]')).toBeNull();
    expect(useBattleSignatureFx.getState().run).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
  });
});
