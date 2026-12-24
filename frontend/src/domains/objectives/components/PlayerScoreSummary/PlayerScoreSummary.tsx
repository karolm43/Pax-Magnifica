import type { CSSProperties } from "react";
import { IconCheck } from "@tabler/icons-react";
import cx from "clsx";
import type { PlayerData, Objectives, ScoreBreakdownEntry } from "@/entities/data/types";
import { getPrimaryColorCSS } from "@/entities/lookup/colors";
import { cardName, shortName } from "@/domains/game-shell/components/GameScreen/names";
import { Face, Points } from "@/domains/game-shell/components/GameScreen/Seats";
import { Panel } from "@/domains/objectives/components/ScoreBoard/Panel";
import { getTurnOrder } from "@/domains/objectives/hooks/useOrderedFactions";
import { useGameData } from "@/state/useGameContext";
import { VpToken } from "./VpToken";
import { getPlayerFactionDisplayName, getTableName } from "@/entities/game/playerUtils";
import styles from "./PlayerScoreSummary.module.css";

type Props = {
  playerData: PlayerData[];
  objectives: Objectives;
};

const LEGEND = [
  { label: "Scored", className: styles.keyScored },
  { label: "Ready to score", className: styles.keyReady },
  { label: "Possible", className: styles.keyPossible },
  { label: "Can be lost", className: styles.keyLosable },
];

function sumPoints(entries: ScoreBreakdownEntry[]) {
  return entries.reduce((sum, entry) => sum + entry.pointValue, 0);
}

/** Points still to come: everything on the track that is not scored yet. */
function openPoints(entries: ScoreBreakdownEntry[]) {
  return sumPoints(entries.filter((entry) => entry.state !== "SCORED"));
}

function Legend() {
  return (
    <span className={styles.legend}>
      {LEGEND.map(({ label, className }) => (
        <span key={label} className={styles.key}>
          <i className={cx(styles.swatch, className)} aria-hidden="true" />
          {label}
        </span>
      ))}
    </span>
  );
}

/** Acting, next in turn order, or passed; nothing in the phases without a turn. */
function turnState(player: PlayerData, next: PlayerData | undefined) {
  if (player.active) return "Active";
  if (player.passed) return "Passed";
  return player === next ? "Next" : null;
}

/**
 * The race for points: every seat on its own victory track, in initiative order. Points sit on the track as
 * tokens coloured by where they came from, scored first, then what could still be scored.
 */
export function PlayerScoreSummary({ playerData, objectives }: Props) {
  const gameData = useGameData();
  const breakdowns = gameData?.playerScoreBreakdowns;
  const vpsToWin = gameData?.vpsToWin ?? 10;

  if (!playerData || !objectives) return null;

  const seats = getTurnOrder(playerData);
  const entriesOf = (player: PlayerData) => breakdowns?.[player.faction]?.entries ?? [];
  const columns = Math.max(vpsToWin, ...seats.map((player) => sumPoints(entriesOf(player))));
  const best = Math.max(0, ...seats.map((player) => player.totalVps));
  const active = seats.findIndex((player) => player.active);
  const next = active < 0
    ? undefined
    : [...seats.slice(active + 1), ...seats.slice(0, active)].find((player) => !player.passed);

  return (
    <Panel
      title={`First to ${vpsToWin} points`}
      meta={<><span>Round {gameData?.gameRound ?? 1}</span><Legend /></>}
    >
      <div className={styles.race} style={{ "--vps-to-win": vpsToWin, "--columns": columns } as CSSProperties}>
        <div className={styles.head} aria-hidden="true">
          <span className={styles.points}>Points</span>
          <span className={styles.open}>Possible</span>
          <span className={styles.ruler}>
            {Array.from({ length: vpsToWin }, (_, i) => i + 1).map((space) => (
              <span key={space} data-win={space === vpsToWin || undefined}>{space}</span>
            ))}
          </span>
        </div>
        <ol className={styles.seats}>
          {seats.map((player) => {
            const entries = entriesOf(player);
            const possible = openPoints(entries);
            const state = turnState(player, next);
            const person = getTableName(player);
            const named = person !== getPlayerFactionDisplayName(player) && person !== player.faction;
            return (
              <li
                key={player.faction}
                className={styles.row}
                data-state={state?.toLowerCase()}
                aria-current={player.active ? "true" : undefined}
                style={{ "--pc": getPrimaryColorCSS(player.color) } as CSSProperties}
              >
                <Face faction={player.faction} />
                <span className={styles.who}>
                  <b>{shortName(player)}{named && <i>{person}</i>}</b>
                  <small>
                    {player.scs.length > 0
                      ? player.scs.map((n) => (
                          <span key={n}>
                            {n} {cardName(n)}
                            {player.exhaustedSCs?.includes(n) && <IconCheck size={14} stroke={2.6} aria-label="played" />}
                          </span>
                        ))
                      : "No strategy card"}
                  </small>
                </span>
                <span className={styles.state}>{state}</span>
                <Points points={player.totalVps} leads={best > 0 && player.totalVps === best} toWin={vpsToWin} />
                <span className={styles.open} title={`${possible} more possible`}>
                  {possible > 0 && `+${possible}`}
                </span>
                <span className={styles.track}>
                  {entries.map((entry, idx) => (
                    <VpToken key={`${entry.type}-${idx}`} entry={entry} />
                  ))}
                </span>
              </li>
            );
          })}
        </ol>
        <p className={styles.note}>
          Possible points only count what is visible on the board. Action cards such as Overrule or
          Impersonation can change them.
        </p>
      </div>
    </Panel>
  );
}
