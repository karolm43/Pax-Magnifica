import type { CSSProperties } from "react";
import { IconCrown, IconFlag } from "@tabler/icons-react";
import { useActivityFeed } from "@/api/useBoardEditor";
import { Named } from "@/domains/game-shell/components/ActivityPanel/Named";
import { HeaderTokens } from "@/domains/player/components/PlayerCardHeader/PlayerCardHeaderCompact";
import { getPlayerCardLayoutFields } from "@/domains/player/components/PlayerCardShared/getPlayerCardLayoutFields";
import { NeedsToFollow } from "@/domains/player/components/NeedsToFollow";
import { Neighbors } from "@/domains/player/components/Neighbors";
import { StatusIndicator } from "@/domains/player/components/StatusIndicator";
import { Breakthrough } from "@/domains/player/components/Breakthrough/Breakthrough";
import { resolveCardName } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import breakthroughStyles from "@/domains/player/components/Breakthrough/Breakthrough.module.css";
import { playerName, playerRgb } from "@/domains/strategy/PlayerChip";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import type { PlayerData } from "@/entities/data/types";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { useSettingsStore } from "@/state/appStore";
import styles from "./TableStrip.module.css";

/*
 * Top row of the Player tab: every seat (emblem, faction, player, victory points; standings order)
 * and, on the right, the table state of the shown player that is not printed on a faction sheet.
 */

/** One seat; the whole plate is the button. */
function Seat({
  player,
  person,
  vpsToWin,
  selected,
  isTurn,
  onSelect,
}: {
  player: PlayerData;
  /** Who plays it (the name from the lobby). */
  person?: string;
  vpsToWin: number;
  selected: boolean;
  isTurn: boolean;
  onSelect: () => void;
}) {
  const faction = getPlayerFactionDisplayName(player);
  const state = isTurn ? "turn" : player.passed ? "passed" : null;
  return (
    <li className={styles.seat} style={{ "--pc": playerRgb(player.color) } as CSSProperties}>
      <button
        type="button"
        className={styles.seatBtn}
        aria-pressed={selected}
        onClick={onSelect}
        aria-label={`Show ${playerName(player)}`}
        title={`${faction}, ${player.totalVps} of ${vpsToWin} victory points`}
      >
        {player.faction ? <CircularFactionIcon faction={player.faction} size={28} /> : null}
        <span className={styles.seatText}>
          <span className={styles.seatName}>{faction.replace(/^The /, "")}</span>
          <small>
            {state && <span className={styles.flag} data-kind={state}>{state}</span>}
            {player.isSpeaker ? <IconCrown size={13} aria-label="Speaker" /> : null}
            {person || (player.controlType === "BOT" ? "Bot" : null)}
          </small>
        </span>
        <b className={styles.seatVp}>{player.totalVps}</b>
      </button>
    </li>
  );
}

export function SeatSwitcher({
  players,
  selectedColor,
  turnColor,
  vpsToWin,
  onSelect,
}: {
  players: PlayerData[];
  selectedColor: string;
  turnColor: string | null;
  vpsToWin: number;
  onSelect: (color: string) => void;
}) {
  // Web-data names the seat after its faction; the person's name is in the activity feed.
  const { data: feed } = useActivityFeed();
  const standings = [...players].sort((a, b) => b.totalVps - a.totalVps);
  return (
    <nav className={styles.nav} aria-label="Table">
      <ol className={styles.seats}>
        {standings.map((p) => (
          <Seat
            key={p.color}
            player={p}
            person={feed?.players[p.discordId]?.display_name.trim()}
            vpsToWin={vpsToWin}
            selected={p.color === selectedColor}
            isTurn={turnColor === p.color}
            onSelect={() => onSelect(p.color)}
          />
        ))}
      </ol>
    </nav>
  );
}

export function TableBadges({
  player,
  vpsToWin,
  rank,
  votes,
  scouting,
}: {
  player: PlayerData;
  vpsToWin: number;
  rank: number;
  /** Votes available on the current agenda; null outside the agenda phase. */
  votes: number | null;
  /** Viewing another player than my own seat (Opponent Intel). */
  scouting: boolean;
}) {
  const showNeighbors = useSettingsStore((s) => s.settings.showPlayerAreaNeighborship);
  const fields = getPlayerCardLayoutFields(player);
  const breakthrough = player.breakthrough;

  return (
    <header className={styles.badges} aria-label="Commander">
      {scouting && <span className={styles.intel}>Intel</span>}
      <span className={styles.vp} title={`${player.totalVps} of ${vpsToWin} victory points`}>
        <IconFlag size={14} aria-hidden="true" />
        <b>{player.totalVps}</b>
        <small>
          / {vpsToWin} VP · #{rank}
        </small>
      </span>
      <StatusIndicator passed={player.passed} active={player.active} />
      <HeaderTokens
        faction={player.faction}
        factionDisplayName={fields.factionDisplayName}
        playerId={player.discordId}
        isSpeaker={player.isSpeaker}
        isTyrant={fields.isTyrant}
        scs={fields.scs}
        exhaustedSCs={player.exhaustedSCs}
      />
      {fields.unfollowedSCs.length > 0 && <NeedsToFollow values={fields.unfollowedSCs} />}
      {showNeighbors && <Neighbors neighbors={fields.neighbors} />}
      {breakthrough?.breakthroughId && (
        <span className={styles.breakthrough}>
          <Breakthrough
            breakthroughId={breakthrough.breakthroughId}
            exhausted={breakthrough.exhausted}
            tradeGoodsStored={breakthrough.tradeGoodsStored}
            unlocked={breakthrough.unlocked ?? false}
            flipped={breakthrough.flipped ?? false}
            strong={false}
            chipClassName={breakthroughStyles.headerChip}
          />
        </span>
      )}
      {(player.skimmedActionCards?.length ?? 0) > 0 && (
        // Data Skimmer (Ral Nel, RULES.md 62.29): public action cards lying on the breakthrough.
        <span className={styles.skimmed} aria-label="Action cards on Data Skimmer">
          <small>On Data Skimmer</small>
          {player.skimmedActionCards?.map((card, i) => (
            <Named
              key={`${card}-${i}`}
              kind="actionCard"
              id={card}
              name={resolveCardName("CARD_PLAY_ACTION_CARD", card)}
            />
          ))}
        </span>
      )}
      {votes !== null && (
        <span className={styles.votes} title="Votes available on the current agenda">
          Votes <b>{votes}</b>
        </span>
      )}
    </header>
  );
}
