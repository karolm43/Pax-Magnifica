import type { Objective, WebScoreBreakdown } from "@/entities/data/types";

/** The points a seat has from one objective or other source; negative = lost. */
export function netPoints(objective: Objective, faction: string) {
  if (objective.factionPoints) return objective.factionPoints[faction] ?? 0;
  return objective.scoredFactions.filter((scorer) => scorer === faction).length * objective.pointValue;
}

/** A line of the ledger with the points of each seat and nothing to open. */
export function pointsRow(key: string, name: string, factionPoints: Record<string, number>, pointValue = 1): Objective {
  return {
    key, name, pointValue, factionPoints, revealed: true, scoredFactions: [], peekingFactions: [], multiScoring: true,
    hasRedTape: false, progressThreshold: 0, factionProgress: {},
  };
}

/**
 * Scored public objectives that stand in neither stage: a secret objective made public by Classified Document Leaks.
 * The game lists it with no stage, so only the score breakdowns say its name and who scored it.
 */
export function objectivesOutsideStages(breakdowns: Record<string, WebScoreBreakdown> | undefined, listed: Objective[]): Objective[] {
  const known = new Set(listed.map((objective) => objective.key));
  const rows = new Map<string, Objective>();
  for (const [faction, { entries }] of Object.entries(breakdowns ?? {})) {
    for (const { type, state, objectiveKey: key, description, pointValue } of entries) {
      if (state !== "SCORED" || (type !== "PO_1" && type !== "PO_2") || !key || known.has(key)) continue;
      const points = rows.get(key)?.factionPoints;
      rows.set(key, pointsRow(key, description, { ...points, [faction]: pointValue }, pointValue));
    }
  }
  return [...rows.values()];
}