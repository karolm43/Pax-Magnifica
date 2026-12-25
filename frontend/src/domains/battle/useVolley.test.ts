import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BattleLogEntry, BattleView } from "@/api/useBoardEditor";
import { useVolley } from "./useBattleFx";
import { getUnitData } from "@/entities/lookup/units";
import { WEAPONS } from "./SignatureShot";

const roll = { baseType: "cruiser", dice: [7, 3], modifier: 0, hitsOn: 7 };

function entry(round: number): BattleLogEntry {
  return {
    round,
    phase: "COMBAT",
    rolls: { a: [roll], d: [roll] },
    hits: {},
    losses: {},
    sustained: {},
  } as unknown as BattleLogEntry;
}

function view(log: BattleLogEntry[], round: number): BattleView {
  return {
    attacker: { faction: "a" },
    defender: { faction: "d" },
    round,
    log,
    sideRolls: {},
  } as unknown as BattleView;
}

describe("useVolley - rounds never merge on screen", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it.each(WEAPONS)("%s follows only its own rolls, preserves misses and ends", (weapon) => {
    const { baseType, name, asyncId } = getUnitData(weapon)!;
    const shot = { ...roll, name, baseType, asyncId, hits: 1 };
    const round = entry(1);
    round.rolls = { a: [shot], d: [{ ...shot, name: "Other unit" }] };
    const battle = (log: BattleLogEntry[]) => ({
      ...view(log, 1),
      attacker: { faction: "a", units: [{ baseType }] },
      defender: { faction: "d", units: [{ baseType }] },
    }) as BattleView;
    const { result, rerender } = renderHook(({ v }) => useVolley(v), { initialProps: { v: battle([]) } });
    rerender({ v: battle([round]) });
    expect(result.current[0].bolts.map((b) => [b.from, b.weapon, b.hit])).toEqual([
      ["left", weapon, true], ["left", weapon, false],
      ["right", undefined, true], ["right", undefined, false],
    ]);
    act(() => { vi.advanceTimersByTime(15_000); });
    expect(result.current).toHaveLength(0);
  });

  it("two rounds arriving in one update play one after the other", () => {
    const { result, rerender } = renderHook(({ v }) => useVolley(v), {
      initialProps: { v: view([], 1) },
    });
    rerender({ v: view([entry(1), entry(2)], 3) });
    // Round 1 starts at once; round 2 waits until round 1 has finished.
    expect(result.current).toHaveLength(1);
    // Round 1 keeps the table until its dice land, are read and its shots fly (~5 s).
    act(() => {
      vi.advanceTimersByTime(4900);
    });
    expect(result.current).toHaveLength(1);
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(result.current).toHaveLength(2);
  });

  it("closed while the second round waits: no timer is left, and none is started later", () => {
    const { rerender, unmount } = renderHook(({ v }) => useVolley(v), { initialProps: { v: view([], 1) } });
    rerender({ v: view([entry(1), entry(2)], 3) });
    expect(vi.getTimerCount()).toBeGreaterThan(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("the other side's roll of the same round is not delayed", () => {
    const sideOnly = (rolled: Record<string, (typeof roll)[]>) =>
      ({ ...view([], 1), sideRolls: rolled }) as BattleView;
    const { result, rerender } = renderHook(({ v }) => useVolley(v), {
      initialProps: { v: view([], 1) },
    });
    rerender({ v: sideOnly({ a: [roll] }) });
    rerender({ v: sideOnly({ a: [roll], d: [roll] }) });
    expect(result.current).toHaveLength(2);
  });
});

/** No flight director here (faction effects short or off, fast mode): `sunsAt` is all the volley needs. */
describe("useVolley - a war sun still in its wormhole", () => {
  beforeEach(() => vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "setInterval", "clearInterval", "Date", "performance"] }));
  afterEach(() => vi.useRealTimers());
  const fire = (enemy: string[]) => {
    const sunsAt = { left: 0, right: performance.now() + 9000 };
    const v = (rolled: Record<string, (typeof roll)[]>) =>
      ({
        ...view([], 1),
        attacker: { faction: "a", units: [{ baseType: "cruiser" }] },
        defender: { faction: "d", units: enemy.map((baseType) => ({ baseType })) },
        sideRolls: rolled,
      }) as unknown as BattleView;
    const hook = renderHook(({ v }) => useVolley(v, sunsAt), { initialProps: { v: v({}) } });
    hook.rerender({ v: v({ a: [roll] }) });
    return hook;
  };

  it("the only target: the shots wait until it is there, then they are fired", () => {
    const { result } = fire(["warsun"]);
    expect(result.current.flatMap((v) => v.bolts)).toEqual([]);
    act(() => void vi.advanceTimersByTime(8800));
    expect(result.current.some((v) => v.late)).toBe(false);
    act(() => void vi.advanceTimersByTime(400));
    expect(result.current.find((v) => v.late)?.bolts).toHaveLength(2);
  });

  it("with another ship beside it the shots are fired on time, and the volley says that the sun is no target", () => {
    const [volley] = fire(["warsun", "cruiser"]).result.current;
    expect(volley.bolts).toHaveLength(2);
    expect(volley.sunless).toEqual(["right"]);
  });

  it("closed while the shots wait for the sun: nothing is left running", () => {
    const { unmount } = fire(["warsun"]);
    expect(vi.getTimerCount()).toBeGreaterThan(0);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
});
