import type { ActivityEntry, ActivityFeed } from "@/api/useBoardEditor";

/**
 * "Since your last action" window over the activity feed.
 *
 * The feed is the whole history (oldest first) including redo-branch entries
 * past `current_seq`; the window is everything that happened after the viewer's
 * own most recent entry, with that branch and God-Mode rows dropped.
 */
export type ActivityDigest = {
  /** Seq of the viewer's last own entry — everything newer was someone else. */
  lastOwnSeq: number;
  /** Newer entries, in feed order. */
  entries: ActivityEntry[];
  /** Distinct other players who acted in the window, in first-seen order. */
  actors: string[];
};

export function activityDigest(
  feed: Pick<ActivityFeed, "entries" | "current_seq">,
  myId: string | null,
): ActivityDigest | null {
  if (!myId) return null;
  const currentSeq = feed.current_seq;

  const inState = (entry: ActivityEntry) =>
    currentSeq === null || entry.seq <= currentSeq;

  let lastOwnSeq: number | null = null;
  for (const entry of feed.entries) {
    if (entry.activity.actor_id !== myId || !inState(entry)) continue;
    if (lastOwnSeq === null || entry.seq > lastOwnSeq) lastOwnSeq = entry.seq;
  }
  if (lastOwnSeq === null) return null;

  const entries = feed.entries.filter(
    (entry) =>
      entry.seq > lastOwnSeq &&
      inState(entry) &&
      entry.activity.kind !== "godmode",
  );
  const actors = [
    ...new Set(
      entries
        .map((entry) => entry.activity.actor_id)
        .filter((id): id is string => id !== null && id !== myId),
    ),
  ];
  return { lastOwnSeq, entries, actors };
}

/** Whether an entry belongs to the digest window (drives the row accent). */
export function isSinceOwnAction(
  entry: ActivityEntry,
  digest: ActivityDigest | null,
  currentSeq: number | null,
): boolean {
  if (!digest) return false;
  return (
    entry.seq > digest.lastOwnSeq &&
    (currentSeq === null || entry.seq <= currentSeq)
  );
}
