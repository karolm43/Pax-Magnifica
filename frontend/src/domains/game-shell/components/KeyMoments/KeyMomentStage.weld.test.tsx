import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type {
  ActivityEntry,
  ActivityFact,
  ActivityFeed,
  ActivityPlayer,
} from "@/api/boardQueries";
import { useBattleSignatureFx } from "@/domains/battle/battleSignatureStore";
import { useDiceGate } from "@/domains/dice/diceGate";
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
      ...(mark.startsWith("memoria") && { source_position: "102" }),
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

  it.each([
    ["promissory_notes:dark_pact", "you each gain 1 TG", /\+1 TG each: sol.*mentak/, 1200],
    ["promissory_notes:blood_pact", "+4 votes", /\+4 votes: mentak/, 1200],
    ["abilities:telepathic", null, /First in initiative: mentak/, 1200],
    ["breakthroughs:yinbt", "alliance: Sol (Claire)", /Yin Ascendant: Sol \(Claire\)/, 3300],
    ["breakthroughs:naazbt", "Eidolon Maximum gone - card returned to the play area", /Card returned/, 1200],
    ["relics:obsidian", null, /Secret drawn: mentak/, 1200],
    ["relics:obsidian", "discarded 1 secret objective", /Secret discarded: mentak/, 1200],
    ["relics:thesilverflame", "rolled 10", /mentak · \+1 VP/, 3400],
    ["relics:thesilverflame", "rolled 3", /mentak · Home system purged/, 3400],
    ["relics:shard", null, /sol → mentak.*\+1 VP/, 2900],
  ] as const)("%s announces the public outcome once, even across a feed refresh", (value, detail, name, ms) => {
    vi.useFakeTimers();
    const note = fact({ type: "ability_used", value, player_id: "p1", victim: "p2", detail });
    const view = stageWith(entry(1, [{ ...note, value: `${value}_other` }]));
    expect(view.queryByRole("status")).toBeNull();
    const facts = value === "relics:shard" ? [
      { ...note, player_id: "p2" }, note,
      fact({ type: "relic", value: "shard", player_id: "p2", detail: "lost" }),
      fact({ type: "relic", value: "shard", player_id: "p1", detail: "gained" }),
    ] : [note];
    feedRef.current = { ...feedRef.current!, entries: [entry(2, facts)], current_seq: 2 };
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
