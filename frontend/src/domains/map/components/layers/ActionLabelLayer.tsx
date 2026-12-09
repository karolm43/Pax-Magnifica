import { useEffect, useRef, useState, type CSSProperties } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useActivityFeed, type ActivityPlayer } from "@/api/boardQueries";
import { useGameState } from "@/api/useGameState";
import type { Tile } from "@/entities/game/types";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { getPrimaryColorCSS } from "@/entities/lookup/colors";
import { useNetworkMe, type NetworkMe } from "@/domains/network/useNetworkMe";
import { playerName } from "@/domains/game-shell/components/ActivityPanel/describeActivity";
import { useActivityContext } from "@/domains/game-shell/components/ActivityPanel/useActivityContext";
import { useMotionPolicy } from "@/shared/motion/motionPolicy";
import { LABEL_MS, labelFromEntry, placeLabel, type ActionLabel } from "./actionLabels";
import classes from "./ActionLabelLayer.module.css";

/** Where on the hex the label's centre sits: across its top edge, clear of most units. */
const ANCHOR_Y = 0.1;

/**
 * Whether `actor` is this client's own seat. Network game: the seat from `/network/me`.
 * Local game (solo vs bots): every human seat is the viewer's own, bots are "another player".
 */
export function isOwnAction(
  me: NetworkMe | undefined,
  players: Record<string, ActivityPlayer> | undefined,
  actor: string,
): boolean {
  if (!me) return true; // identity still loading: show nothing rather than echo own moves
  if (me.network) return me.player_id === actor;
  return !players?.[actor]?.is_bot;
}

/**
 * T-0275: a quiet, short-lived label next to the system where ANOTHER player just acted
 * (activated, moved in, explored, produced, landed), in that player's colour. Fed by NEW
 * Activity entries only (entries present when the page opens are history). Never takes a
 * click, never opens anything; the Activity feed stays the full record. Admin fast mode
 * skips it with the rest of the presentation layer.
 */
export function ActionLabelLayer({
  tiles,
  contentSize,
  mapZoom,
}: {
  tiles: Tile[];
  contentSize: { width: number; height: number };
  mapZoom: number;
}) {
  const { data: feed } = useActivityFeed();
  const { data: me } = useNetworkMe();
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const ctx = useActivityContext(feed?.players);
  const { fast } = useMotionPolicy();
  const [labels, setLabels] = useState<ActionLabel[]>([]);
  const seen = useRef<number | null>(null);
  const nextId = useRef(0);
  const timers = useRef(new Map<number, number>());

  // The newest inputs, read by the feed effect without re-running it on every map refresh.
  // Declared before the feed effect, so it runs first in the same commit.
  const activeSystem = gameState?.activeSystem ?? null;
  const latest = useRef({ tiles, me, activeSystem, fast });
  useEffect(() => {
    latest.current = { tiles, me, activeSystem, fast };
  }, [tiles, me, activeSystem, fast]);

  useEffect(() => {
    if (!feed) return;
    const newest = feed.entries.at(-1)?.seq ?? 0;
    if (seen.current === null || newest < seen.current) {
      seen.current = newest;
      return;
    }
    const since = seen.current;
    seen.current = Math.max(since, newest);
    const { tiles: board, me: viewer, activeSystem, fast: skip } = latest.current;
    if (skip) return;
    const drafts = feed.entries
      .filter((e) => e.seq > since && (feed.current_seq === null || e.seq <= feed.current_seq))
      .map((e) => labelFromEntry(e, board, activeSystem))
      .filter((d) => d !== null)
      .filter((d) => !isOwnAction(viewer, feed.players, d.actor));
    if (drafts.length === 0) return;
    setLabels((current) =>
      drafts.reduce((acc, draft) => placeLabel(acc, draft, ++nextId.current), current),
    );
  }, [feed]);

  // One removal timer per label; a replaced or dropped label loses its timer.
  useEffect(() => {
    const live = new Set(labels.map((l) => l.id));
    for (const [id, timer] of timers.current) {
      if (!live.has(id)) {
        window.clearTimeout(timer);
        timers.current.delete(id);
      }
    }
    for (const label of labels) {
      if (timers.current.has(label.id)) continue;
      const timer = window.setTimeout(() => {
        timers.current.delete(label.id);
        setLabels((current) => current.filter((l) => l.id !== label.id));
      }, LABEL_MS);
      timers.current.set(label.id, timer);
    }
  }, [labels]);

  useEffect(() => {
    const pending = timers.current;
    return () => pending.forEach((timer) => window.clearTimeout(timer));
  }, []);

  if (fast || labels.length === 0) return null;
  const byPosition = new Map(tiles.map((t) => [t.position, t]));
  return (
    <div
      className={classes.layer}
      style={
        {
          width: contentSize.width,
          height: contentSize.height,
          "--label-ms": `${LABEL_MS}ms`,
          "--label-scale": 1 / (mapZoom || 1),
        } as CSSProperties
      }
    >
      {labels.map((label) => {
        const tile = byPosition.get(label.position);
        if (!tile) return null;
        const player = ctx.players[label.actor];
        const who = playerName(ctx, label.actor);
        return (
          <div
            key={label.id}
            role="status"
            aria-label={`${who} ${label.text} (${ctx.systemName(label.position)})`}
            className={classes.anchor}
            style={{
              left: tile.properties.x + TILE_WIDTH / 2,
              top: tile.properties.y + TILE_HEIGHT * ANCHOR_Y,
            }}
          >
            <span
              className={classes.label}
              data-kind={label.kind}
              style={{ "--who": getPrimaryColorCSS(player?.color ?? "") } as CSSProperties}
            >
              <b className={classes.who}>{who}</b>
              <span className={classes.what}>{label.text}</span>
            </span>
          </div>
        );
      })}
    </div>
  );
}
