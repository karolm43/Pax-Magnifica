import type { BattleView } from "@/api/useBoardEditor";
import type { WaitReason } from "@/entities/data/types";
import { waitStatus } from "@/domains/network/waitReasons";

/**
 * What the battle is doing right now, for the centre column: whose move it is and what they do.
 * The column is never empty - every engine step ends in a sentence, also the ones without a
 * control for the viewer (`TRIGGERS`: the engine waits for players' combat abilities).
 */

export type StatusEntry = {
  /** Full names of the players; empty = the sentence stands alone. */
  who: string[];
  what: string;
};

export type BattleStatus = {
  /** yours = this client can act; waiting = somebody else; busy = animation / short engine pause. */
  tone: "yours" | "waiting" | "busy";
  entries: StatusEntry[];
};

export type LiveStep = NonNullable<BattleView["step"]>;

/** Reasons the battle view describes itself, in step with the window; the rest interrupt it. */
const STEP_REASONS = new Set(["assign_hits", "combat", "retreat", "turn", "invasion", "speaker"]);

const rolledThisRound = (view: BattleView) =>
  view.log.some((e) => e.phase === "COMBAT" && e.round === view.round);

/** Which abilities the `TRIGGERS` step waits for. */
export function triggerMoment(view: BattleView): string {
  if (rolledThisRound(view)) return "abilities after the combat roll";
  const fought = view.log.some((e) => e.phase === "AFB" || e.phase === "COMBAT");
  return view.round <= 1 && !fought ? "start-of-combat abilities" : "start-of-round abilities";
}

export type TrackStep = { key: string; label: string; state: "done" | "now" | "next" };

/** Progress line of the round: what is done, what happens now and what comes next. */
export function trackSteps(view: BattleView): TrackStep[] {
  const step = view.step;
  const list: { key: string; label: string }[] = [{ key: "START", label: "Start" }];
  if (view.kind === "space") {
    const barrage =
      step === "AFB" || view.log.some((e) => e.phase === "AFB" && e.round === 1);
    if (view.round === 1 && barrage) list.push({ key: "AFB", label: "Barrage" });
    // Announce Retreats comes before the rolls, the retreat itself after the losses (39.5).
    list.push({ key: "ANNOUNCE", label: "Retreat?" });
  }
  list.push({ key: "ROLL", label: "Roll" }, { key: "ASSIGN", label: "Assign hits" });
  if (view.kind === "space" && (view.retreating.length > 0 || step === "RETREAT")) {
    list.push({ key: "RETREAT", label: "Withdraw" });
  }
  let now: string | null = step;
  if (view.resolving) {
    // The volley is still in flight: stay on the step that started it.
    now = view.log[view.log.length - 1]?.phase === "AFB" ? "AFB" : "ROLL";
  } else if (step === "TRIGGERS" || step === null) {
    now = rolledThisRound(view) ? "ASSIGN" : "START";
  }
  // Barrage and a retreat in one round: six labels do not fit the column, the start is long over.
  if (list.length > 5 && now !== "START") list.shift();
  const at = list.findIndex((s) => s.key === now);
  return list.map((s, i) => ({ ...s, state: i < at ? "done" : i === at ? "now" : "next" }));
}

const hitsText = (n: number) => `${n} hit${n === 1 ? "" : "s"}`;

export function battleStatus({
  view,
  reasons,
  me,
  control,
  passed = false,
  rolling = false,
  canDecide,
  nameOf,
  playerName,
}: {
  view: BattleView;
  /** `waitReasons` of the game document (who the engine waits for, public). */
  reasons: WaitReason[];
  /** The viewer's `player_id`; null without a seat. */
  me: string | null;
  /** This client plays for everyone (local game, host test mode). */
  control: boolean;
  /** The viewer has already passed in the open reaction window. */
  passed?: boolean;
  rolling?: boolean;
  canDecide: (side: string) => boolean;
  nameOf: (side: string) => string;
  playerName: (playerId: string) => string;
}): BattleStatus | null {
  if (view.resolving) {
    const what = rolling ? "Dice are rolling…" : "Volley in flight…";
    return { tone: "busy", entries: [{ who: [], what }] };
  }
  const step = view.step;

  const fromReasons = (list: WaitReason[]): BattleStatus | null => {
    const worded = list.map((r) =>
      r.reasonCode === "decide" && step === "TRIGGERS" ? { ...r, summary: triggerMoment(view) } : r,
    );
    const { mine, groups } = waitStatus(worded, me, { controlAll: control, passed });
    if (groups.length === 0) return null;
    return {
      tone: mine ? "yours" : "waiting",
      entries: groups.map((g) => ({
        who: mine && !control ? [] : g.playerIds.map(playerName),
        what: g.summary,
      })),
    };
  };

  // Reaction windows, ability offers, hand limit...: the battle itself stands still meanwhile.
  const interrupt = fromReasons(reasons.filter((r) => !STEP_REASONS.has(r.reasonCode)));
  if (interrupt) return interrupt;

  /** One sentence for the sides that still have to act: to me what to do, to others what I wait for. */
  const sides = (keys: (string | null | undefined)[], todo: string, doing: string): BattleStatus => {
    const all = keys.filter((k): k is string => !!k);
    const mine = all.filter(canDecide);
    if (mine.length > 0) {
      return { tone: "yours", entries: [{ who: control ? mine.map(nameOf) : [], what: todo }] };
    }
    return { tone: "waiting", entries: [{ who: all.map(nameOf), what: doing }] };
  };
  const both = [view.attacker?.faction, view.defender?.faction];

  switch (step) {
    case "DONE":
      return null; // the result plate says everything
    case "AFB":
      return sides(both, "fire the Anti-Fighter Barrage", "Anti-Fighter Barrage");
    case "ANNOUNCE":
      if (view.announcing) {
        return sides([view.announcing], "stand and fight, or retreat?", "deciding on a retreat");
      }
      break;
    case "ROLL": {
      const left = both.filter((k) => k && !view.sideRolls?.[k]);
      if (left.length > 0) return sides(left, "roll the combat dice", "rolling combat dice");
      break;
    }
    case "ASSIGN":
      if (view.assigning) {
        const hits = hitsText(view.required[view.assigning] ?? 0);
        return sides([view.assigning], `assign ${hits}`, `assigning ${hits}`);
      }
      if (view.sustainHold) {
        const what =
          "Sustain Damage used - waiting for reactions (Direct Hit, Reflective Shielding)";
        return { tone: "busy", entries: [{ who: [], what }] };
      }
      break;
    case "RETREAT":
      if (view.retreating[0]) {
        return sides([view.retreating[0]], "choose where to retreat", "choosing where to retreat");
      }
      break;
  }
  return (
    fromReasons(reasons) ?? {
      tone: "busy",
      entries: [{ who: [], what: "The next step starts in a moment…" }],
    }
  );
}
