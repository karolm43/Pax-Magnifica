import { memo, useEffect, useState } from "react";
import { IconArrowsMaximize, IconArrowsMinimize, IconChevronRight, IconHistory } from "@tabler/icons-react";
import { useActivityFeed, type ActivityEntry } from "@/api/useBoardEditor";
import { EventsHub } from "@/domains/game-shell/components/ActivityPanel";
import { describeActivity, type ActivityContext } from "@/domains/game-shell/components/ActivityPanel/describeActivity";
import { isNewsFact } from "@/domains/game-shell/components/ActivityPanel/activityNews";
import { useActivityContext } from "@/domains/game-shell/components/ActivityPanel/useActivityContext";
import { useActivityUnread } from "@/domains/game-shell/components/ActivityPanel/useActivityUnread";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { useAppStore } from "@/state/appStore";
import { useColumnFold, useFoldFocus } from "./columnFold";
import { EdgeTab } from "./EdgeTab";
import styles from "./Log.module.css";

/** How many lines the column keeps; older ones are in the full log. */
const LINES = 60;

/** Steps without a result for the table: they stay in the list, in a quieter voice. */
const isQuiet = ({ action, detail }: ActivityEntry["activity"]) =>
  action === "reactions.passed" || action === "tactical.end" || (action === "strategy.secondary" && detail === "pass");

/** Whose emblem stands beside the entry: an `update` tells about the player of its facts, not about whose move it was. */
function subjectOf({ action, actor_id, facts }: ActivityEntry["activity"]): string | null {
  if (action !== "update") return actor_id;
  const players = new Set(facts.map((fact) => fact.player_id).filter((id) => id != null));
  return players.size === 1 ? [...players][0] : null;
}

/**
 * One entry: whose move it was (the emblem in the margin), what they did, and under it the news
 * facts the headline does not name already. A finished turn draws the line between two turns.
 * Memoized on the entry and the context so an old line is not described again when a new entry arrives (T-0926).
 */
const LogLine = memo(function LogLine({
  entry,
  ctx,
}: {
  entry: ActivityEntry;
  ctx: ActivityContext;
}) {
  const view = describeActivity(entry.activity, ctx);
  const named = new Set(view.named);
  const news = view.short.filter(
    (fact) => isNewsFact(fact.type) && !named.has(fact.key),
  );
  const subject = subjectOf(entry.activity);
  const faction = subject ? ctx.players[subject]?.faction : null;
  return (
    <div className={styles.entry} data-quiet={(news.length === 0 && isQuiet(entry.activity)) || undefined} data-turn={entry.activity.action === "turn.end" || undefined}>
      <div>
        {faction && <span className={styles.face} aria-hidden="true"><CircularFactionIcon faction={faction} size={22} /></span>}
        {view.headline}
      </div>
      {news.map((fact) => (
        <div key={fact.key} className={styles.result}>{fact.text}</div>
      ))}
    </div>
  );
});

/**
 * Right column: the newest lines of the turn log. The browser's scroll anchoring holds the reader's place.
 * Folded, it slides out to the right and a tab stays at the edge. `busy` = a tactical action takes its place:
 * the log folds by itself for that time, and opening it then does not change the player's stored choice.
 */
export function Log({ busy }: { busy: boolean }) {
  const { data: feed } = useActivityFeed();
  const ctx = useActivityContext(feed?.players);
  const [stored, toggleStored] = useColumnFold("log");
  const [peek, setPeek] = useState(false);
  useEffect(() => setPeek(false), [busy]);
  const folded = busy ? !peek : stored;
  const { fold, tab, flip } = useFoldFocus(folded, busy ? () => setPeek(!peek) : toggleStored);
  const unread = useActivityUnread(!folded);
  const lines = (feed?.entries ?? [])
    .filter((e) => (feed?.current_seq == null || e.seq <= feed.current_seq) && e.activity.kind !== "godmode")
    .slice(-LINES)
    .reverse();
  return (
    <>
    <section className={styles.log} aria-label="Activity" data-fold={folded ? "away" : "open"} inert={folded} data-busy={busy || undefined} data-hud-side="right" data-chrome {...(folded ? {} : tutorialTarget(TUTORIAL_TARGETS.eventLog))}>
      <h2>Activity
        <button type="button" onClick={() => useAppStore.getState().setActivityPanelOpen(true)} aria-label="Full log" title="Full log (L)">
          <IconArrowsMaximize size={16} aria-hidden="true" />
        </button>
        <button ref={fold} type="button" aria-expanded={!folded} aria-label="Fold Activity" title="Fold Activity away" onClick={flip}>
          <IconChevronRight size={17} aria-hidden="true" />
        </button>
      </h2>
      <div role="log" aria-label="Activity entries" tabIndex={0}>
        {lines.map((e) => <LogLine key={e.seq} entry={e} ctx={ctx} />)}
      </div>
    </section>
    {folded && (
      <EdgeTab ref={tab} side="right" title="Show Activity" icon={<IconHistory size={18} aria-hidden="true" />} target={TUTORIAL_TARGETS.eventLog} onOpen={flip}>
        Activity{unread > 0 && <b role="status">{unread > 99 ? "99+" : unread} new</b>}
      </EdgeTab>
    )}
    </>
  );
}

/** The whole log with its rounds, search and export, over the right side of any page until it is closed (`GameMapPage`). */
export function FullLog() {
  const close = () => useAppStore.getState().setActivityPanelOpen(false);
  useEscapeLayer(ESCAPE_PRIORITY.hud, close);
  return (
    <aside className={styles.full} aria-label="Activity & History" data-chrome>
      <h2>Full log
        <button type="button" onClick={close} aria-label="Close the full log" title="Close (L)"><IconArrowsMinimize size={16} aria-hidden="true" /></button>
      </h2>
      <EventsHub />
    </aside>
  );
}
