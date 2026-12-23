import { useParams } from "react-router-dom";
import { useGameState } from "@/api/useGameState";
import { usePlayerData } from "@/api/usePlayerData";
import { DEFAULT_GAME_ID } from "@/config";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { waitStatus } from "@/domains/network/waitReasons";
import { systemDisplayName } from "@/entities/lookup/systems";
import { useGameData } from "@/state/useGameContext";
import { shortName } from "./names";
import styles from "./TableStatus.module.css";

/**
 * Whose move it is and what for, and what is going on: the head of the players' column. `float` = a plate of its
 * own where the column is not in sight: beside the tab of the folded column, or in the corner of another page.
 */
export function TableStatus({ float }: { float?: "tab" | "page" }) {
  const gameId = useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID;
  const { data: state } = useGameState(gameId);
  const { data: reasons } = usePlayerData(gameId, { select: (doc) => doc.waitReasons ?? [] });
  const { data: me } = useNetworkMe();
  const game = useGameData();
  if (!state) return null;

  const seat = me?.player_id ?? null;
  // A local game and a host without a seat play every seat, so there the player is always named.
  const every = !me?.network || (me.host && !seat);
  const passed = [state.reactionPause, state.heldPlay].some((w) => seat !== null && w?.passed.includes(seat));
  const wait = waitStatus(reasons ?? [], seat, { controlAll: every, passed });
  const own = wait.mine && !every;
  const nameOf = (id: string) => {
    const player = game?.playerData?.find((p) => p.discordId === id);
    return player ? shortName(player) : id;
  };
  const colorName = (color: string) => {
    const player = game?.playerData?.find((p) => p.color === color);
    return player ? shortName(player) : color;
  };
  const place = (position: string | null | undefined) =>
    position ? systemDisplayName(game?.tiles?.[position]?.systemId, position).replace(/ \(.*\)$/, "") : null;

  const fight = state.activeCombat;
  const now = fight
    ? `Combat${fight.system ? ` in ${place(fight.system)}` : ""}${fight.round != null ? `, round ${fight.round}` : ""}${
        fight.participantColors.length > 1 ? `: ${fight.participantColors.map(colorName).join(" against ")}` : ""}`
    : state.activeSystem ? `Tactical action in ${place(state.activeSystem)}` : null;
  const queued = state.pendingWindow && !state.pendingWindow.isComplete ? state.pendingWindow.remaining : 0;

  // A plate of its own with nothing to say would be an empty frame.
  if (float && wait.groups.length === 0 && !now && queued <= 1) return null;
  return (
    <div className={styles.status} role="status" data-mine={own || undefined} data-float={float} data-chrome={float && ""} data-hud-side={float === "tab" ? "left" : undefined}>
      {wait.groups.map((group) => (
        <p key={group.summary}>
          {(own || group.playerIds.length > 0) && <b>{own ? "Your move" : group.playerIds.map(nameOf).join(", ")}</b>}
          <span>{group.summary}</span>
        </p>
      ))}
      {now && <p><span>{now}</span></p>}
      {queued > 1 && <p><span>{queued} answers still to come</span></p>}
    </div>
  );
}
