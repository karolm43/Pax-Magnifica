import { useEffect, useState } from "react";
import { useActivityFeed } from "@/api/useBoardEditor";

const SEEN_KEY = "ti4.activitySeenSeq";

function readSeen(): number | null {
  try {
    const raw = sessionStorage.getItem(SEEN_KEY);
    if (raw === null) return null;
    const value = Number(raw);
    return Number.isFinite(value) ? value : null;
  } catch {
    return null;
  }
}

function writeSeen(seq: number) {
  try {
    sessionStorage.setItem(SEEN_KEY, String(seq));
  } catch {
    /* Private mode / storage disabled: the badge just restarts on reload. */
  }
}

/**
 * How many feed entries arrived since the player last opened the events panel.
 *
 * God-Mode entries and undone entries (past `current_seq`) are not news. The
 * read mark lives in sessionStorage per game, so switching tabs — which unmounts
 * the toolbar — no longer silently clears the badge. The first load of a session
 * treats everything as read; a rewound log (new game, Undo past the mark) snaps
 * the mark back to the current head instead of freezing the badge forever.
 */
export function useActivityUnread(open: boolean): number {
  const { data } = useActivityFeed();
  const [seenSeq, setSeenSeq] = useState<number | null>(readSeen);

  const latest = data
    ? (data.current_seq ?? data.entries.at(-1)?.seq ?? 0)
    : 0;

  useEffect(() => {
    if (!data) return;
    if (seenSeq === null || open || latest < seenSeq) {
      setSeenSeq(latest);
      writeSeen(latest);
    }
  }, [data, latest, open, seenSeq]);

  if (!data || seenSeq === null) return 0;
  return data.entries.filter(
    (e) =>
      e.seq > seenSeq && e.seq <= latest && e.activity.kind !== "godmode",
  ).length;
}
