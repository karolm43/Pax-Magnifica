import type { QueuedPlayData } from "@/entities/data/types";

/**
 * Map the viewer's queued plays (backend T-0316, RULES.md 54.17) onto hand-dock tiles.
 * Backend kinds: "action_card" (tile tab "actions"), "promissory" (tab "notes") and
 * "component" (id "<kind>:<component>", e.g. a relic tile whose id is the bare component id).
 * Keys are `${tab}:${id}` so `BottomHandDock` can ask `isTileQueued` per tile. The list is
 * viewer-only (the backend projects it), so other players simply get no keys.
 */
export function queuedTileKeys(plays: readonly QueuedPlayData[] | null | undefined): ReadonlySet<string> {
  const keys = new Set<string>();
  for (const play of plays ?? []) {
    const bare = play.id.includes(":") ? play.id.slice(play.id.indexOf(":") + 1) : play.id;
    if (play.kind === "action_card") {
      keys.add(`actions:${play.id}`);
    } else if (play.kind === "promissory") {
      keys.add(`notes:${play.id}`);
    } else if (play.kind === "component") {
      keys.add(`relics:${play.id}`);
      if (bare && bare !== play.id) keys.add(`relics:${bare}`);
    } else {
      // Unknown future kind: match the id (and its bare form) in every playable hand tab.
      for (const tab of ["actions", "notes", "relics"] as const) {
        keys.add(`${tab}:${play.id}`);
        if (bare && bare !== play.id) keys.add(`${tab}:${bare}`);
      }
    }
  }
  return keys;
}

export function isTileQueued(
  keys: ReadonlySet<string>,
  tab: string,
  id: string,
): boolean {
  return keys.has(`${tab}:${id}`);
}
