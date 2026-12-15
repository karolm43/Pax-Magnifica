import { describe, expect, it } from "vitest";
import type { Activity, ActivityEntry } from "@/api/useBoardEditor";
import {
  buildActivityTree,
  filterActivityTree,
  type ActivityTreeEntry,
  type ActivityTreeStep,
  type ActivityTreeTurn,
  phaseLabel,
  stepHeading,
} from "./activityTree";

type ActivityOverrides = Partial<Activity>;

function entry(
  seq: number,
  activity: ActivityOverrides = {},
  createdAt: number | null = null,
): ActivityEntry {
  return {
    seq,
    is_current: true,
    created_at: createdAt,
    activity: {
      kind: "tactical",
      action: "tactical.move",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 1,
      phase: "ACTION",
      turn_player: "p1",
      step: null,
      facts: [],
      ...activity,
    },
  };
}

function legacyEntry(seq: number, activity: ActivityOverrides = {}): ActivityEntry {
  const e = entry(seq, activity);
  delete e.activity.turn_player;
  delete e.activity.step;
  return e;
}

function turnEntries(turn: ActivityTreeTurn): number[] {
  return turn.items.flatMap((item) =>
    item.kind === "step" ? item.entries.map((e) => e.seq) : [item.entry.seq],
  );
}

function isEntry(item: ActivityTreeEntry | ActivityTreeStep): item is ActivityTreeEntry {
  return item.kind === "entry";
}

describe("buildActivityTree", () => {
  it("splits turns after turn.end even when the same player acts again", () => {
    const tree = buildActivityTree([
      entry(1, { action: "tactical.activate", step: "ACTIVATION" }),
      entry(2, { action: "turn.end", step: null }),
      entry(3, { action: "tactical.activate", step: "ACTIVATION" }),
    ]);

    expect(tree).toHaveLength(1);
    expect(tree[0].phases).toHaveLength(1);
    const items = tree[0].phases[0].items;
    expect(items.map((i) => i.kind)).toEqual(["turn", "turn"]);
    expect(items.map((i) => (i.kind === "turn" ? turnEntries(i) : []))).toEqual([[1, 2], [3]]);
    expect(items.every((i) => i.kind === "turn" && i.playerId === "p1")).toBe(true);
  });

  it("splits turns after turn.pass and turn.next too", () => {
    const tree = buildActivityTree([
      entry(1, { action: "turn.pass", step: null }),
      entry(2, { action: "tactical.move" }),
      entry(3, { action: "turn.next", step: null }),
      entry(4, { action: "tactical.move" }),
    ]);
    const items = tree[0].phases[0].items;
    expect(items.map((i) => (i.kind === "turn" ? turnEntries(i) : []))).toEqual([
      [1],
      [2, 3],
      [4],
    ]);
  });

  it("keeps another player's secondary inside the active player's turn", () => {
    const tree = buildActivityTree([
      entry(1, { action: "tactical.activate", step: "ACTIVATION", actor_id: "p1" }),
      entry(2, {
        action: "strategy.secondary",
        step: "ACTIVATION",
        actor_id: "p2",
        subject: "1",
        turn_player: "p1",
      }),
      entry(3, { action: "tactical.end", actor_id: "p1", turn_player: "p1" }),
    ]);
    const items = tree[0].phases[0].items;
    expect(items).toHaveLength(1);
    const turn = items[0];
    expect(turn.kind).toBe("turn");
    if (turn.kind !== "turn") return;
    expect(turn.playerId).toBe("p1");
    expect(turnEntries(turn)).toEqual([1, 2, 3]);
    expect(turn.items.every(isEntry)).toBe(true);
  });

  it("starts a turn group when turn_player changes", () => {
    const tree = buildActivityTree([
      entry(1, { action: "tactical.activate", turn_player: "p1" }),
      entry(2, { action: "tactical.activate", turn_player: "p2", actor_id: "p2" }),
    ]);
    const items = tree[0].phases[0].items;
    expect(items.map((i) => (i.kind === "turn" ? i.playerId : null))).toEqual(["p1", "p2"]);
  });

  it("groups step headings inside a turn, with no heading for ACTIVATION", () => {
    const tree = buildActivityTree([
      entry(1, { action: "tactical.activate", step: "ACTIVATION" }),
      entry(2, { action: "tactical.move", step: "MOVEMENT" }),
      entry(3, { action: "tactical.move", step: "MOVEMENT" }),
      entry(4, { action: "spacecannon.fire", step: "SPACE_CANNON", kind: "combat" }),
      entry(5, { action: "combat.start", step: "SPACE_COMBAT", kind: "combat" }),
      entry(6, { action: "invasion.begin", step: "INVASION", kind: "combat" }),
      entry(7, { action: "tactical.produce", step: "PRODUCTION" }),
      entry(8, { action: "tactical.activate", step: "ACTIVATION" }),
    ]);
    const turn = tree[0].phases[0].items[0];
    expect(turn.kind).toBe("turn");
    if (turn.kind !== "turn") return;

    expect(
      turn.items.map((item) =>
        item.kind === "entry" ? `entry:${item.entry.seq}` : `step:${item.label}:${item.entries.map((e) => e.seq).join(",")}`,
      ),
    ).toEqual([
      "entry:1",
      "step:Movement:2,3",
      "step:Space cannon:4",
      "step:Space combat:5",
      "step:Invasion:6",
      "step:Production:7",
      "entry:8",
    ]);
    expect(turn.items[1].kind === "step" && turn.items[1].step).toBe("MOVEMENT");
  });

  it("keeps legacy entries and non-action phases as loose phase lines", () => {
    const tree = buildActivityTree([
      legacyEntry(1, { round: 1, phase: "ACTION", action: "round.start" }),
      legacyEntry(2, { round: 1, phase: "ACTION", action: "tactical.move" }),
      legacyEntry(3, { round: 1, phase: "STATUS", action: "phase.start" }),
      legacyEntry(4, { round: 2, phase: "STRATEGY", action: "round.start" }),
    ]);

    expect(tree.map((r) => r.round)).toEqual([1, 2]);
    expect(tree[0].phases.map((p) => p.label)).toEqual(["Action phase", "Status phase"]);
    expect(tree[1].phases.map((p) => p.label)).toEqual(["Strategy phase"]);
    expect(tree[0].phases[0].items).toMatchObject([
      { kind: "entry", entry: { seq: 1 } },
      { kind: "entry", entry: { seq: 2 } },
    ]);
    expect(tree[0].phases[1].items).toMatchObject([{ kind: "entry", entry: { seq: 3 } }]);
    expect(tree[1].phases[0].items).toMatchObject([{ kind: "entry", entry: { seq: 4 } }]);
  });

  it("treats a STATUS commit carrying turn/step as a loose phase line (closing action phase)", () => {
    const tree = buildActivityTree([
      entry(1, { phase: "ACTION", turn_player: "p1", step: "MOVEMENT" }),
      entry(2, {
        phase: "STATUS",
        turn_player: "p1",
        step: "MOVEMENT",
        action: "tactical.move",
      }),
    ]);
    const [actionPhase, statusPhase] = tree[0].phases;
    expect(actionPhase.phase).toBe("ACTION");
    expect(actionPhase.items[0].kind).toBe("turn");
    expect(statusPhase.phase).toBe("STATUS");
    expect(statusPhase.items).toHaveLength(1);
    expect(statusPhase.items[0].kind).toBe("entry");
    if (statusPhase.items[0].kind === "entry") {
      expect(statusPhase.items[0].entry.seq).toBe(2);
    }
  });

  it("stamps each header with the timestamp of its first entry", () => {
    const tree = buildActivityTree([
      entry(1, { action: "tactical.activate", step: "ACTIVATION" }, 1000),
      entry(2, { action: "tactical.move", step: "MOVEMENT" }, 1010),
      entry(3, { action: "tactical.move", step: "MOVEMENT" }, 1020),
    ]);
    const round = tree[0];
    const phase = round.phases[0];
    const turn = phase.items[0];
    expect(round.createdAt).toBe(1000);
    expect(phase.createdAt).toBe(1000);
    expect(turn.kind).toBe("turn");
    if (turn.kind !== "turn") return;
    expect(turn.createdAt).toBe(1000);
    const step = turn.items[1];
    expect(step.kind).toBe("step");
    if (step.kind === "step") expect(step.createdAt).toBe(1010);
  });

  it("returns no rounds for an empty feed", () => {
    expect(buildActivityTree([])).toEqual([]);
  });

  it("gives non-consecutive repeated rounds and phases distinct keys", () => {
    const tree = buildActivityTree([
      entry(1, { round: 2, phase: "ACTION", action: "round.start" }),
      entry(2, { round: 3, phase: "ACTION", action: "round.start" }),
      entry(3, { round: 2, phase: "ACTION", action: "tactical.activate" }),
    ]);
    expect(tree.map((r) => r.round)).toEqual([2, 3, 2]);
    expect(tree.map((r) => r.firstSeq)).toEqual([1, 2, 3]);
    expect(new Set(tree.map((r) => r.key)).size).toBe(3);

    const phaseTree = buildActivityTree([
      entry(4, { round: 2, phase: "ACTION" }),
      entry(5, { round: 2, phase: "STATUS" }),
      entry(6, { round: 2, phase: "ACTION" }),
    ]);
    expect(phaseTree[0].phases.map((p) => p.phase)).toEqual(["ACTION", "STATUS", "ACTION"]);
    expect(new Set(phaseTree[0].phases.map((p) => p.key)).size).toBe(3);
  });

  it("filterActivityTree keeps the unfiltered keys when the first turn entry is hidden", () => {
    const full = buildActivityTree([
      entry(1, { action: "tactical.activate", step: "ACTIVATION" }),
      entry(2, { action: "tactical.move", step: "MOVEMENT" }),
    ]);
    const turn = full[0].phases[0].items[0];
    expect(turn.kind).toBe("turn");
    if (turn.kind !== "turn") return;

    const filtered = filterActivityTree(full, (e) => e.seq === 2);
    const filteredTurn = filtered[0].phases[0].items[0];
    expect(filteredTurn.kind).toBe("turn");
    if (filteredTurn.kind !== "turn") return;
    expect(filteredTurn.key).toBe(turn.key);
    expect(filteredTurn.firstSeq).toBe(1);
    expect(filteredTurn.items).toMatchObject([{ kind: "step", step: "MOVEMENT" }]);
  });
});

describe("phaseLabel / stepHeading", () => {
  it("title-cases phases and maps only the five heading steps", () => {
    expect(phaseLabel("ACTION")).toBe("Action phase");
    expect(phaseLabel("STATUS")).toBe("Status phase");
    expect(stepHeading("ACTIVATION")).toBeNull();
    expect(stepHeading(null)).toBeNull();
    expect(stepHeading("MOVEMENT")).toBe("Movement");
    expect(stepHeading("SPACE_CANNON")).toBe("Space cannon");
    expect(stepHeading("SPACE_COMBAT")).toBe("Space combat");
    expect(stepHeading("INVASION")).toBe("Invasion");
    expect(stepHeading("PRODUCTION")).toBe("Production");
  });
});
