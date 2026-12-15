import type { ActivityEntry } from "@/api/useBoardEditor";

/**
 * Turn-log tree for the Activity feed (T-0584): Round > Phase > Player's turn > Step.
 *
 * The input is the feed as the backend stores it (oldest first). Entries from the action
 * phase that carry `turn_player` become turn groups; legacy entries (no turn/step fields)
 * and entries from another phase stay loose lines under their round and phase. A commit
 * that closes the action phase can still carry `turn_player`/`step` while its `phase` is
 * already STATUS - it is a loose STATUS line, never a turn group.
 */
export type ActivityTreeEntry = {
  kind: "entry";
  key: string;
  entry: ActivityEntry;
};

export type ActivityTreeStep = {
  kind: "step";
  key: string;
  step: string;
  label: string;
  entries: ActivityEntry[];
  firstSeq: number;
  /** Epoch seconds of the first entry in this step, or null for old saves. */
  createdAt: number | null;
};

export type ActivityTreeTurnItem = ActivityTreeEntry | ActivityTreeStep;

export type ActivityTreeTurn = {
  kind: "turn";
  key: string;
  playerId: string;
  items: ActivityTreeTurnItem[];
  firstSeq: number;
  /** Epoch seconds of the first entry in this turn, or null for old saves. */
  createdAt: number | null;
};

export type ActivityTreePhaseItem = ActivityTreeEntry | ActivityTreeTurn;

export type ActivityTreePhase = {
  kind: "phase";
  key: string;
  phase: string;
  label: string;
  items: ActivityTreePhaseItem[];
  firstSeq: number;
  /** Epoch seconds of the first entry in this phase, or null for old saves. */
  createdAt: number | null;
};

export type ActivityTreeRound = {
  kind: "round";
  key: string;
  round: number;
  label: string;
  phases: ActivityTreePhase[];
  firstSeq: number;
  /** Epoch seconds of the first entry in this round, or null for old saves. */
  createdAt: number | null;
};

/** Actions after which the next entry starts a new turn group even for the same player. */
const TURN_BOUNDARY_ACTIONS = new Set(["turn.end", "turn.pass", "turn.next"]);

/** Step values that get a small heading inside a turn; ACTIVATION has no heading. */
export const STEP_LABELS: Readonly<Record<string, string>> = {
  MOVEMENT: "Movement",
  SPACE_CANNON: "Space cannon",
  SPACE_COMBAT: "Space combat",
  INVASION: "Invasion",
  PRODUCTION: "Production",
};

/** Title-case phase key ("ACTION" -> "Action"). */
export function phaseName(phase: string): string {
  const words = phase.replace(/[._]+/g, " ").trim().toLowerCase();
  return words ? words[0].toUpperCase() + words.slice(1) : "";
}

/** Full phase header label ("Action phase"). */
export function phaseLabel(phase: string): string {
  const name = phaseName(phase);
  return name ? `${name} phase` : "";
}

/** Heading label for a tactical step, or null when the step gets no heading. */
export function stepHeading(step: string | null | undefined): string | null {
  if (!step) return null;
  return STEP_LABELS[step.toUpperCase()] ?? null;
}

function isTurnEntry(entry: ActivityEntry): boolean {
  const a = entry.activity;
  return a.phase.toUpperCase() === "ACTION" && !!a.turn_player;
}

export function buildActivityTree(entries: ActivityEntry[]): ActivityTreeRound[] {
  const rounds: ActivityTreeRound[] = [];
  let round: ActivityTreeRound | null = null;
  let phase: ActivityTreePhase | null = null;
  let turn: ActivityTreeTurn | null = null;
  let step: ActivityTreeStep | null = null;
  let previousWasBoundary = false;

  for (const entry of entries) {
    const a = entry.activity;

    if (!round || round.round !== a.round) {
      round = {
        kind: "round",
        key: `round:${a.round}:${entry.seq}`,
        round: a.round,
        label: `Round ${a.round}`,
        phases: [],
        firstSeq: entry.seq,
        createdAt: entry.created_at,
      };
      rounds.push(round);
      phase = null;
      turn = null;
      step = null;
      previousWasBoundary = false;
    }

    if (!phase || phase.phase !== a.phase) {
      phase = {
        kind: "phase",
        key: `phase:${round.round}:${a.phase}:${entry.seq}`,
        phase: a.phase,
        label: phaseLabel(a.phase),
        items: [],
        firstSeq: entry.seq,
        createdAt: entry.created_at,
      };
      round.phases.push(phase);
      turn = null;
      step = null;
      previousWasBoundary = false;
    }

    if (isTurnEntry(entry)) {
      const playerId = a.turn_player as string;
      if (!turn || previousWasBoundary || turn.playerId !== playerId) {
        turn = {
          kind: "turn",
          key: `turn:${round.round}:${phase.phase}:${entry.seq}`,
          playerId,
          items: [],
          firstSeq: entry.seq,
          createdAt: entry.created_at,
        };
        phase.items.push(turn);
        step = null;
      }
      previousWasBoundary = TURN_BOUNDARY_ACTIONS.has(a.action);

      const heading = stepHeading(a.step);
      if (heading) {
        const normalized = (a.step as string).toUpperCase();
        if (!step || step.step !== normalized) {
          step = {
            kind: "step",
            key: `${turn.key}:step:${normalized}:${entry.seq}`,
            step: normalized,
            label: heading,
            entries: [],
            firstSeq: entry.seq,
            createdAt: entry.created_at,
          };
          turn.items.push(step);
        }
        step.entries.push(entry);
      } else {
        // ACTIVATION (or no step) gets no heading and closes a previous step section.
        step = null;
        turn.items.push({ kind: "entry", key: `entry:${entry.seq}`, entry });
      }
    } else {
      // Loose line: legacy entry, no turn holder, or a non-ACTION phase.
      turn = null;
      step = null;
      previousWasBoundary = false;
      phase.items.push({ kind: "entry", key: `entry:${entry.seq}`, entry });
    }
  }

  return rounds;
}

function filterTurnItems(
  items: ActivityTreeTurnItem[],
  keep: (entry: ActivityEntry) => boolean,
): ActivityTreeTurnItem[] {
  const out: ActivityTreeTurnItem[] = [];
  for (const item of items) {
    if (item.kind === "entry") {
      if (keep(item.entry)) out.push(item);
    } else {
      const entries = item.entries.filter(keep);
      if (entries.length > 0) out.push({ ...item, entries });
    }
  }
  return out;
}

/**
 * Narrow a tree built from the full feed to the entries a filter/search keeps,
 * preserving the header keys (and times) from the unfiltered tree so folding a turn
 * stays put when a search hides its first line. Empty steps/turns/phases/rounds drop out.
 */
export function filterActivityTree(
  rounds: ActivityTreeRound[],
  keep: (entry: ActivityEntry) => boolean,
): ActivityTreeRound[] {
  const out: ActivityTreeRound[] = [];
  for (const round of rounds) {
    const phases: ActivityTreePhase[] = [];
    for (const phase of round.phases) {
      const items: ActivityTreePhaseItem[] = [];
      for (const item of phase.items) {
        if (item.kind === "entry") {
          if (keep(item.entry)) items.push(item);
        } else {
          const turnItems = filterTurnItems(item.items, keep);
          if (turnItems.length > 0) items.push({ ...item, items: turnItems });
        }
      }
      if (items.length > 0) phases.push({ ...phase, items });
    }
    if (phases.length > 0) out.push({ ...round, phases });
  }
  return out;
}
