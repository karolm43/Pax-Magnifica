import { memo, useId, type CSSProperties } from "react";
import { IconChevronDown, IconChevronUp } from "@tabler/icons-react";
import { useActivityFeed, type ActivityEntry } from "@/api/useBoardEditor";
import { useSettingsStore } from "@/state/appStore";
import { describeActivity } from "./describeActivity";
import { isImportantActivityEntry, matchesActivityFilter } from "./activityFilter";
import { ActivityLine } from "./ActivityLine";
import { useActivityContext } from "./useActivityContext";
import styles from "./RecentActivity.module.css";

/**
 * Compact "What just happened" (T-0424): the last few entries of the public Activity feed,
 * in the feed's own wording (`describeActivity` + `useActivityContext`, exactly like
 * `ActivityPanel`), for decision windows and reaction banners. Collapsed by default; the
 * open/closed choice is the persisted `showRecentActivity` setting, shared by every window.
 * The feed query only mounts while open, so a collapsed toggle costs no fetch and never
 * steals focus from the window's own Enter/Esc shortcuts.
 */
export function RecentActivity({
  limit = 5,
  variant = "toggle",
}: {
  limit?: number;
  /**
   * "important" (T-0886, reaction windows): always open, no toggle - the last important
   * events (no passes, no technical entries) are readable without a click.
   */
  variant?: "toggle" | "important";
}) {
  const open = useSettingsStore((s) => s.settings.showRecentActivity);
  const updateSettings = useSettingsStore((s) => s.updateSettings);
  const panelId = useId();
  if (variant === "important") {
    return (
      <div className={styles.root}>
        <RecentActivityBody id={panelId} limit={limit} important />
      </div>
    );
  }
  return (
    <div className={styles.root}>
      <button
        type="button"
        className={styles.toggle}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => updateSettings({ showRecentActivity: !open })}
      >
        What just happened
        {open ? (
          <IconChevronUp size={12} aria-hidden="true" />
        ) : (
          <IconChevronDown size={12} aria-hidden="true" />
        )}
      </button>
      {open && <RecentActivityBody id={panelId} limit={limit} />}
    </div>
  );
}

/**
 * The last `limit` entries, newest first: visible in the Activity panel's default
 * "All" view (the shared {@link matchesActivityFilter} — God-Mode edits are hidden
 * in both lists) and still in effect (`seq <= current_seq`; the panel keeps undone
 * entries flagged, the short list drops them).
 */
function RecentActivityBody({
  id,
  limit,
  important = false,
}: {
  id: string;
  limit: number;
  important?: boolean;
}) {
  const { data, isLoading, isError } = useActivityFeed();
  const ctx = useActivityContext(data?.players);
  if (isLoading) {
    return (
      <p id={id} className={styles.state}>
        Loading recent activity…
      </p>
    );
  }
  if (isError || !data) {
    return (
      <p id={id} className={styles.state}>
        Couldn't load recent activity.
      </p>
    );
  }
  const currentSeq = data.current_seq;
  const entries = data.entries
    .filter(
      (entry) =>
        (important
          ? isImportantActivityEntry(entry)
          : matchesActivityFilter(entry, "all")) &&
        (currentSeq === null || entry.seq <= currentSeq),
    )
    // Important list only: a real event may also carry grouped pass facts -
    // drop those facts so no pass line renders, keep the event (T-0886).
    .map((entry) =>
      important
        ? {
            ...entry,
            activity: {
              ...entry.activity,
              facts: entry.activity.facts.filter((f) => f.type !== "reactions_passed"),
            },
          }
        : entry,
    )
    .slice(-limit)
    .reverse();
  if (entries.length === 0) {
    return (
      <p id={id} className={styles.state}>
        Nothing has happened yet. Player actions will show up here.
      </p>
    );
  }
  return (
    <ul id={id} className={styles.list} aria-label="Recent activity">
      {entries.map((entry) => (
        <RecentRow key={entry.seq} entry={entry} ctx={ctx} important={important} />
      ))}
    </ul>
  );
}

const RecentRow = memo(function RecentRow({
  entry,
  ctx,
  important = false,
}: {
  entry: ActivityEntry;
  ctx: Parameters<typeof describeActivity>[1];
  important?: boolean;
}) {
  const described = describeActivity(entry.activity, ctx);
  // A kept pass entry (its queued play resolved, T-0886 point 6): the pass
  // headline must not show - only the played fact remains.
  const view =
    important && entry.activity.action === "reactions.passed"
      ? { ...described, headline: null }
      : described;
  const Icon = view.Icon;
  return (
    <li className={styles.item} style={{ "--ek": view.tone } as CSSProperties}>
      <span className={styles.icon} aria-hidden="true">
        <Icon size={12} stroke={2.4} />
      </span>
      <div className={styles.body}>
        <ActivityLine view={view} />
      </div>
    </li>
  );
});
