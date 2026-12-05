import { describe, expect, it } from "vitest";
import { EMPTY_PROGRESS, currentStepOf, nextProgress, type GuideProgress } from "./engine";
import { EMPTY_GUIDE_WORLD, type Guide, type GuideWorld } from "./types";

const world = (patch: Partial<GuideWorld>): GuideWorld => ({ ...EMPTY_GUIDE_WORLD, ...patch });

function guide(
  id: Guide["id"],
  priority: number,
  active: (w: GuideWorld) => boolean,
  steps: Guide["steps"],
): Guide {
  return { id, title: id, priority, active, steps };
}

const always = () => true;
const never = () => false;

describe("nextProgress", () => {
  it("picks the most urgent active guide that was not seen", () => {
    const low = guide("passing", 10, always, [{ text: "a", targets: () => [], done: never }]);
    const high = guide("combat", 90, always, [{ text: "b", targets: () => [], done: never }]);
    const progress = nextProgress(EMPTY_PROGRESS, world({}), [low, high]);
    expect(progress.current).toBe("combat");
    expect(nextProgress({ ...progress, seen: ["combat"] }, world({}), [low, high]).current).toBe(
      "passing",
    );
  });

  it("latches ticks and a later tick ticks the earlier steps", () => {
    const g = guide("combat", 50, always, [
      { text: "one", targets: () => [], done: (w) => w.landing > 0 },
      { text: "two", targets: () => [], done: (w) => w.landing > 1 },
      { text: "three", targets: () => [], done: (w) => w.landing > 2 },
    ]);
    let progress: GuideProgress = nextProgress(EMPTY_PROGRESS, world({}), [g]);
    expect(progress).toMatchObject({ current: "combat", ticks: 0 });

    progress = nextProgress(progress, world({ landing: 1 }), [g]);
    expect(progress.ticks).toBe(1);
    // The value goes back (a step whose done is no longer true) but the tick stays.
    progress = nextProgress(progress, world({ landing: 0 }), [g]);
    expect(progress.ticks).toBe(1);

    // Doing the third step ticks the two before it, and the guide is seen.
    progress = nextProgress(progress, world({ landing: 3 }), [g]);
    expect(progress).toMatchObject({ current: null, ticks: 0, seen: ["combat"] });
  });

  it("skips steps that do not exist now and finishes when only hidden ones are left", () => {
    const g = guide("tactical-activation", 50, always, [
      { text: "token", targets: () => [], done: (w) => w.landing > 0 },
      { text: "cargo", targets: () => [], when: (w) => w.myTurn, done: (w) => w.landing > 1 },
      { text: "fly", targets: () => [], done: (w) => w.landing > 2 },
    ]);
    let progress = nextProgress(EMPTY_PROGRESS, world({ landing: 1 }), [g]);
    expect(currentStepOf(g, progress, world({ landing: 1 }))?.index).toBe(2);
    progress = nextProgress(progress, world({ landing: 3 }), [g]);
    expect(progress.seen).toContain("tactical-activation");
  });

  it("drops a guide whose moment ended unfinished, and keeps a finished one", () => {
    const g = guide("combat", 50, (w) => w.inCombat, [
      { text: "roll", targets: () => [], done: (w) => w.combatRound > 1 },
      { text: "end", targets: () => [], done: (w) => !w.inCombat },
    ]);
    const running = nextProgress(EMPTY_PROGRESS, world({ inCombat: true }), [g]);
    const finished = nextProgress(running, world({ inCombat: true, combatRound: 2 }), [g]);
    expect(finished).toMatchObject({ current: "combat", ticks: 1 });
    const seen = nextProgress(finished, world({ inCombat: false, combatRound: 2 }), [g]);
    expect(seen).toMatchObject({ current: null, seen: ["combat"] });

    const unfinished = guide("exploration", 50, (w) => w.exploring, [
      { text: "read", targets: () => [], done: (w) => w.landing > 0 },
      { text: "take", targets: () => [], done: (w) => w.landing > 5 },
    ]);
    const started = nextProgress(EMPTY_PROGRESS, world({ exploring: true }), [unfinished]);
    expect(started.current).toBe("exploration");
    const dropped = nextProgress(started, world({ exploring: false }), [unfinished]);
    expect(dropped).toMatchObject({ current: null, seen: [] });
  });

  it("a closed guide (already in seen) is never picked again", () => {
    const g = guide("passing", 50, always, [{ text: "pass", targets: () => [], done: never }]);
    expect(nextProgress({ ...EMPTY_PROGRESS, seen: ["passing"] }, world({}), [g]).current).toBeNull();
  });

  it("returns the same state when nothing changes", () => {
    const g = guide("combat", 50, always, [{ text: "one", targets: () => [], done: never }]);
    const first = nextProgress(EMPTY_PROGRESS, world({}), [g]);
    expect(nextProgress(first, world({}), [g])).toBe(first);
  });
});
