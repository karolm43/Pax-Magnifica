import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { flushSync } from "react-dom";
import { Loader, Text, Tooltip } from "@/ds";
import cx from "clsx";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import {
  useActivityFeed,
  type ActivityEntry,
  type ActivityPlayer,
} from "@/api/useBoardEditor";
import {
  formatAbsoluteTime,
  prettifyId,
} from "../GameEventPanel/eventFormatting";
import { describeActivity, type ActivityContext } from "./describeActivity";
import { activityDigest, isSinceOwnAction } from "./activityDigest";
import { useActivityContext } from "./useActivityContext";
import {
  ACTIVITY_FILTERS,
  matchesActivityFilter,
  type ActivityFilterKey,
} from "./activityFilter";
import { ActivityLine } from "./ActivityLine";
import {
  buildActivityTree,
  filterActivityTree,
  type ActivityTreeRound,
  type ActivityTreeStep,
  type ActivityTreeTurn,
} from "./activityTree";
import { activitySearchText } from "./activitySearchText";
import classes from "./ActivityPanel.module.css";

function toneStyle(tone: string): CSSProperties {
  return { "--ek": tone } as CSSProperties;
}

function displayName(id: string, player: ActivityPlayer | undefined): string {
  if (player?.faction_name?.trim()) return player.faction_name.trim();
  if (player?.display_name.trim()) return player.display_name.trim();
  return player?.faction ? prettifyId(player.faction) : prettifyId(id);
}

function PlayerBadge({
  player,
  id,
  size,
}: {
  player: ActivityPlayer | undefined;
  id: string | null;
  size: number;
}) {
  if (!id || !player?.faction) {
    return <span className={classes.noFaction} style={{ width: size, height: size }} />;
  }
  return (
    <Tooltip label={displayName(id, player)} withArrow openDelay={300}>
      <span className={classes.faction}>
        <CircularFactionIcon faction={player.faction} size={size} />
      </span>
    </Tooltip>
  );
}

/** Header time as HH:MM in local time; the full date lives in the tooltip. */
function formatClock(ms: number): string {
  const d = new Date(ms);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function LogHeader({
  className,
  expanded,
  onToggle,
  createdAt,
  ariaLabel,
  children,
}: {
  className: string;
  expanded: boolean;
  onToggle: () => void;
  /** Epoch seconds of the header's first entry; null for old saves without a timestamp. */
  createdAt: number | null;
  ariaLabel?: string;
  children: ReactNode;
}) {
  const ms = createdAt === null ? null : createdAt * 1000;
  return (
    <button
      type="button"
      className={cx(classes.headerButton, className)}
      aria-expanded={expanded}
      aria-label={ariaLabel}
      onClick={onToggle}
    >
      <span className={classes.headerLabel}>{children}</span>
      {ms !== null && (
        <time
          className={classes.headerTime}
          dateTime={new Date(ms).toISOString()}
          title={formatAbsoluteTime(ms)}
          aria-hidden="true"
        >
          {formatClock(ms)}
        </time>
      )}
    </button>
  );
}

function Row({
  entry,
  ctx,
  undone,
  since,
}: {
  entry: ActivityEntry;
  ctx: ActivityContext;
  /** Cofnięte przez Undo — wciąż w historii, ale nie w bieżącym stanie. */
  undone: boolean;
  /** Younger than the viewer's last own action ("since your last turn"). */
  since: boolean;
}) {
  const a = entry.activity;
  const view = describeActivity(a, ctx);
  const Icon = view.Icon;
  const actor = a.actor_id ? ctx.players[a.actor_id] : undefined;
  const timestamp = entry.created_at === null ? null : entry.created_at * 1000;
  return (
    <div
      className={classes.row}
      data-undone={undone || undefined}
      data-since={since || undefined}
      style={toneStyle(view.tone)}
      title={timestamp !== null ? formatAbsoluteTime(timestamp) : undefined}
    >
      <span className={classes.mark}>
        <PlayerBadge player={actor} id={a.actor_id} size={26} />
        <span className={classes.glyph}>
          <Icon size={10} stroke={2.4} />
        </span>
      </span>
      <div className={classes.body}>
        <ActivityLine view={view} />
      </div>
    </div>
  );
}

/**
 * Turn log (T-0584): oldest at the top, newest at the bottom (follows new entries
 * unless scrolled up), grouped Round > Phase > Player's turn > Step. Rounds, phases,
 * turns and step headings fold; filters, search, the digest and undone marking keep
 * working. Lines show their time only as a tooltip (headers carry HH:MM).
 */
export function ActivityPanel() {
  const { data, isLoading, isError } = useActivityFeed();
  const seat = useViewerSeat();
  const [filter, setFilter] = useState<ActivityFilterKey>("all");
  const [playerFilter, setPlayerFilter] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [folded, setFolded] = useState<ReadonlySet<string>>(() => new Set());
  const [exportExpanded, setExportExpanded] = useState(false);
  const listRef = useRef<HTMLDivElement | null>(null);
  const stickRef = useRef(true);
  const myId = seat?.discordId ?? null;
  const currentSeq = data?.current_seq ?? null;

  /* Everything after the viewer's own most recent action: the "since your last
     turn" digest that replaced the old top-of-screen toasts. */
  const since = useMemo(
    () => (data ? activityDigest(data, myId) : null),
    [data, myId],
  );

  const ctx = useActivityContext(data?.players);
  const normalizedSearch = search.trim().toLowerCase();
  const searchTextCache = useMemo(() => new Map<number, string>(), [ctx]);
  const visibleEntries = useMemo(() => {
    if (!data) return [];
    return data.entries.filter((e) => {
      if (!matchesActivityFilter(e, filter)) return false;
      if (playerFilter && e.activity.actor_id !== playerFilter) return false;
      if (!normalizedSearch) return true;
      let text = searchTextCache.get(e.seq);
      if (text === undefined) {
        text = activitySearchText(e, ctx);
        searchTextCache.set(e.seq, text);
      }
      return text.includes(normalizedSearch);
    });
  }, [data, filter, playerFilter, normalizedSearch, ctx, searchTextCache]);
  const visualTree = useMemo(() => buildActivityTree(data?.entries ?? []), [data]);
  const visibleSeqs = useMemo(
    () => new Set(visibleEntries.map((e) => e.seq)),
    [visibleEntries],
  );
  const tree = useMemo(
    () => filterActivityTree(visualTree, (e) => visibleSeqs.has(e.seq)),
    [visualTree, visibleSeqs],
  );

  /* Follow the newest entry at the bottom unless the reader scrolled up. */
  const newestSeq = data?.entries.at(-1)?.seq ?? null;
  const lastVisibleSeq = visibleEntries.at(-1)?.seq ?? null;
  useEffect(() => {
    const el = listRef.current;
    if (el && stickRef.current) el.scrollTop = el.scrollHeight;
  }, [newestSeq, lastVisibleSeq]);

  if (isLoading) {
    return (
      <div className={classes.state}>
        <Loader size="xs" color="gray" />
        <Text size="sm" c="dimmed">
          Loading activity…
        </Text>
      </div>
    );
  }
  if (isError || !data) {
    return (
      <Text className={classes.state} size="sm" c="dimmed">
        Couldn't load the activity feed.
      </Text>
    );
  }

  const counts = Object.fromEntries(
    ACTIVITY_FILTERS.map((f) => [
      f.key,
      data.entries.filter((e) => matchesActivityFilter(e, f.key)).length,
    ]),
  ) as Record<ActivityFilterKey, number>;
  const playerIds = Object.keys(data.players).filter((id) => data.players[id].faction);

  function toggleFold(key: string) {
    setFolded((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  function isOpen(key: string): boolean {
    return exportExpanded || !folded.has(key);
  }

  function handleScroll() {
    const el = listRef.current;
    if (!el) return;
    stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight <= 24;
  }

  function handleExport() {
    const list = listRef.current;
    if (!list || visibleEntries.length === 0) return;
    // Folded groups are expanded for the export; the reader's fold state is restored
    // immediately afterwards.
    flushSync(() => setExportExpanded(true));
    let text: string;
    try {
      text = (list.innerText || list.textContent || "").trim();
    } finally {
      flushSync(() => setExportExpanded(false));
    }
    const round = visibleEntries.at(-1)?.activity.round ?? data?.entries.at(-1)?.activity.round ?? 0;
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `activity-r${round}.txt`;
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  const renderRow = (entry: ActivityEntry) => (
    <Row
      key={entry.seq}
      entry={entry}
      ctx={ctx}
      undone={data.current_seq !== null && entry.seq > data.current_seq}
      since={isSinceOwnAction(entry, since, currentSeq)}
    />
  );

  const renderStep = (step: ActivityTreeStep) => {
    const open = isOpen(step.key);
    return (
      <section key={step.key} className={classes.step} aria-label={step.label}>
        <LogHeader
          className={classes.stepHeader}
          expanded={open}
          onToggle={() => toggleFold(step.key)}
          createdAt={null}
        >
          {step.label}
        </LogHeader>
        {open && step.entries.map(renderRow)}
      </section>
    );
  };

  const renderTurn = (turn: ActivityTreeTurn) => {
    const open = isOpen(turn.key);
    const player = ctx.players[turn.playerId];
    const name = displayName(turn.playerId, player);
    return (
      <section key={turn.key} className={classes.turn} aria-label={`${name}'s turn`}>
        <LogHeader
          className={classes.turnHeader}
          expanded={open}
          onToggle={() => toggleFold(turn.key)}
          createdAt={turn.createdAt}
          ariaLabel={`${name}'s turn`}
        >
          <PlayerTag
            playerId={turn.playerId}
            size={14}
            known={{ name, faction: player?.faction, color: player?.color }}
          />
          <span>{"'s turn"}</span>
        </LogHeader>
        {open &&
          turn.items.map((item) =>
            item.kind === "step" ? renderStep(item) : renderRow(item.entry),
          )}
      </section>
    );
  };

  const renderRound = (round: ActivityTreeRound) => {
    const open = isOpen(round.key);
    return (
      <section key={round.key} aria-label={round.label}>
        <div className={classes.band}>
          <LogHeader
            className={classes.roundHeader}
            expanded={open}
            onToggle={() => toggleFold(round.key)}
            createdAt={round.createdAt}
          >
            {round.label}
          </LogHeader>
        </div>
        {open &&
          round.phases.map((phase) => {
            const phaseOpen = isOpen(phase.key);
            return (
              <section
                key={phase.key}
                className={classes.phase}
                aria-label={phase.label}
              >
                <LogHeader
                  className={classes.phaseHeader}
                  expanded={phaseOpen}
                  onToggle={() => toggleFold(phase.key)}
                  createdAt={phase.createdAt}
                >
                  {phase.label}
                </LogHeader>
                {phaseOpen &&
                  phase.items.map((item) =>
                    item.kind === "turn" ? renderTurn(item) : renderRow(item.entry),
                  )}
              </section>
            );
          })}
      </section>
    );
  };

  return (
    <div className={classes.root}>
      {since && (
        <div className={classes.since} data-idle={since.entries.length === 0 || undefined}>
          <b>
            {since.entries.length === 0
              ? "Nothing since your last action"
              : `${since.entries.length} ${since.entries.length === 1 ? "entry" : "entries"} since your last action`}
          </b>
          {since.actors.length > 0 && (
            <span className={classes.sinceActors}>
              {since.actors.slice(0, 8).map((id) => {
                const faction = data.players[id]?.faction;
                return faction ? (
                  <CircularFactionIcon key={id} faction={faction} size={18} />
                ) : null;
              })}
            </span>
          )}
        </div>
      )}
      <div className={classes.searchBar}>
        <input
          type="search"
          role="searchbox"
          aria-label="Search the log"
          placeholder="Search the log"
          className={classes.searchInput}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <button
          type="button"
          className={classes.exportButton}
          onClick={handleExport}
          disabled={visibleEntries.length === 0}
        >
          Export the log
        </button>
      </div>
      <div className={classes.filters} role="toolbar" aria-label="Filter activity">
        {ACTIVITY_FILTERS.filter((f) => f.key !== "admin" || counts.admin > 0).map((f) => (
          <button
            key={f.key}
            type="button"
            className={classes.chip}
            aria-pressed={filter === f.key}
            style={f.tone ? toneStyle(f.tone) : undefined}
            onClick={() => setFilter(f.key)}
          >
            {f.tone && <i aria-hidden="true" />}
            {f.label}
            <b>{counts[f.key]}</b>
          </button>
        ))}
      </div>
      {playerIds.length > 1 && (
        <div className={classes.players} role="toolbar" aria-label="Filter by player">
          {playerIds.map((id) => (
            <button
              key={id}
              type="button"
              className={classes.playerButton}
              aria-pressed={playerFilter === id}
              aria-label={displayName(id, ctx.players[id])}
              title={displayName(id, ctx.players[id])}
              onClick={() => setPlayerFilter((cur) => (cur === id ? null : id))}
            >
              <CircularFactionIcon faction={data.players[id].faction ?? ""} size={22} />
            </button>
          ))}
        </div>
      )}
      <div
        ref={listRef}
        className={classes.list}
        role="log"
        aria-label="Activity log"
        onScroll={handleScroll}
      >
        {tree.length === 0 && (
          <p className={classes.empty}>
            {data.entries.length === 0
              ? "Nothing has happened yet. Player actions will show up here."
              : "No activity matches this filter."}
          </p>
        )}
        {tree.map(renderRound)}
      </div>
    </div>
  );
}
