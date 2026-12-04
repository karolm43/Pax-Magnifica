import type { CSSProperties } from "react";
import { IconMap2, IconTargetArrow } from "@tabler/icons-react";
import { buttonClass } from "@/ds";
import { filterPlayersWithAssignedFaction, getTableName } from "@/entities/game/playerUtils";
import { resolvePrimaryRgb } from "@/entities/lookup/colors";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { useGameData } from "@/state/useGameContext";
import { backToMap, currentArea, jumpToArea, jumpToObjectives, useTableNav } from "./tableNav";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./SeatBar.module.css";

/**
 * The bar over the player areas: the way back to the map, every seat and the objectives. The map
 * view shows it only in the areas view (`useTableView`).
 */
export function SeatBar() {
  const players = filterPlayersWithAssignedFaction(useGameData()?.playerData ?? []);
  const spot = useTableNav((s) => s.spot);
  const area = currentArea(spot);
  const atObjectives = spot !== null && "objectives" in spot;

  return (
    <nav
      className={styles.bar}
      aria-label="Around the table"
      data-zoom={spot === null || undefined}
      data-chrome
      {...tutorialTarget(TUTORIAL_TARGETS.seatBar)}
    >
      <button
        type="button"
        className={buttonClass("default", "sm", styles.back)}
        onClick={backToMap}
        title="Back to the map, where you left it (B)"
      >
        <IconMap2 size={16} aria-hidden="true" />
        <span>Back to map</span>
        <kbd className={styles.key}>B</kbd>
      </button>
      <div className={styles.seats} role="group" aria-label="Player areas by seat">
        {players.map((player, index) => {
          const name = getTableName(player);
          const rgb = resolvePrimaryRgb(player.color);
          const current = area === player.faction;
          const vp = player.totalVps ?? 0;
          return (
            <button
              key={player.faction}
              type="button"
              className={styles.seat}
              style={
                (rgb
                  ? { "--pc": `${rgb.red} ${rgb.green} ${rgb.blue}` }
                  : undefined) as CSSProperties | undefined
              }
              aria-current={current ? "true" : undefined}
              aria-label={`${name}, ${vp} VP${player.active ? ", active" : ""}`}
              data-active={player.active || undefined}
              title={current ? `${name}: press again for the map` : `Go to ${name}'s area`}
              onClick={() => jumpToArea(player.faction)}
            >
              {index < 8 && <kbd className={styles.key}>{index + 1}</kbd>}
              <CircularFactionIcon
                faction={player.faction}
                size={20}
                factionImageOverride={player.factionImage}
                factionImageTypeOverride={player.factionImageType}
              />
              <span className={styles.name}>{name}</span>
              <b className={styles.vp}>{vp}</b>
            </button>
          );
        })}
      </div>
      <button
        type="button"
        className={styles.seat}
        data-fixed
        aria-current={atObjectives ? "true" : undefined}
        title="Objectives and victory points (G)"
        onClick={jumpToObjectives}
      >
        <kbd className={styles.key}>G</kbd>
        <IconTargetArrow size={16} aria-hidden="true" />
        <span>Objectives</span>
      </button>
    </nav>
  );
}
