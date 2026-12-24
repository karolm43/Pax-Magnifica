import type { ActivityEntry, ActivityKind } from "@/api/useBoardEditor";

/**
 * The Activity panel's category filters (T-0517): the single definition of which
 * feed entries a view shows. The panel's toolbar uses {@link matchesActivityFilter}
 * for every chip, and `RecentActivity` ("What just happened") reuses the default
 * "all" view through the same function, so an entry the panel hides by default
 * (God-Mode edits) is hidden in the short list too — the two can no longer drift.
 */
export type ActivityFilterKey =
  | "all"
  | "strategy"
  | "moves"
  | "combat"
  | "economy"
  | "progress"
  | "flow"
  | "admin";

export const ACTIVITY_FILTERS: {
  key: ActivityFilterKey;
  label: string;
  kinds: ActivityKind[] | null;
  tone?: string;
}[] = [
  { key: "all", label: "All", kinds: null },
  { key: "strategy", label: "Strategy", kinds: ["strategy"], tone: "var(--gd-purple)" },
  { key: "moves", label: "Moves", kinds: ["tactical", "exploration"], tone: "var(--gd-blue)" },
  { key: "combat", label: "Combat", kinds: ["combat"], tone: "var(--gd-red)" },
  { key: "economy", label: "Trades", kinds: ["economy"], tone: "var(--gd-cyan)" },
  { key: "progress", label: "Progress", kinds: ["scoring", "misc"], tone: "var(--gd-green)" },
  { key: "flow", label: "Turns", kinds: ["turn"], tone: "var(--gd-gray)" },
  { key: "admin", label: "God Mode", kinds: ["godmode"], tone: "var(--gd-orange)" },
];

/**
 * Technical window bookkeeping (T-0886): entries that only record that a
 * reaction window opened, waited, was taken quick, or that players passed in
 * it. The "what just happened" lists inside reaction windows leave these -
 * and every pass - out, so the last important events stay readable.
 */
const TECHNICAL_ACTIONS: ReadonlySet<string> = new Set([
  "reactions.passed",
  "reactions.quick",
  "reactions.wait",
  "reactions.window",
]);

/**
 * Whether `entry` is an important event worth showing in a reaction window's
 * short list (T-0886): not God Mode, not a pass by its OWN action (ending in
 * `.pass`), not technical window bookkeeping. A real event that also
 * carries grouped `reactions_passed` facts stays - only the pass facts are
 * stripped at render (see `RecentActivity`), never the event itself.
 */
export function isImportantActivityEntry(entry: ActivityEntry): boolean {
  const a = entry.activity;
  if (a.kind === "godmode") return false;
  if (TECHNICAL_ACTIONS.has(a.action) || a.action.endsWith(".pass")) {
    // A pass entry can still carry a real event (a queued card that resolved
    // in the closing commit rides here with a `queued_played` fact): keep it
    // when other facts remain after stripping the pass facts.
    return (a.facts ?? []).some((fact) => fact.type !== "reactions_passed");
  }
  return true;
}

/**
 * Whether `entry` passes the given panel filter. The default "all" view hides
 * God-Mode edits; every other chip shows only its own kinds.
 */
export function matchesActivityFilter(entry: ActivityEntry, filter: ActivityFilterKey): boolean {
  const def = ACTIVITY_FILTERS.find((f) => f.key === filter);
  if (!def || def.kinds === null) return entry.activity.kind !== "godmode";
  return def.kinds.includes(entry.activity.kind);
}
