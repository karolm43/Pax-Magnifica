import type { PlayerData } from "@/entities/data/types";
import type { EmpireStats } from "../empireStats";
import { CommandWing } from "./CommandWing";
import { FactionSheet } from "./FactionSheet";
import { LeaderWing } from "./LeaderWing";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./PlayerBoard.module.css";

/**
 * The back row of the playmat: leaders and mech | faction sheet | command sheet. `empire`
 * (board-derived stats) feeds the build chips of the unit boxes and the fleet-pool check;
 * without it those are simply left out. Lies on a `Playmat`.
 */
export function PlayerBoard({ player, empire }: { player: PlayerData; empire?: EmpireStats }) {
  return (
    <div className={styles.wings} {...tutorialTarget(TUTORIAL_TARGETS.factionSheet)}>
      <div className={styles.stars} aria-hidden="true" />
      <div className={styles.leaders}>
        <LeaderWing player={player} empire={empire} />
      </div>
      <div className={styles.sheet}>
        <FactionSheet key={player.color} player={player} empire={empire} />
      </div>
      <div className={styles.command}>
        <CommandWing player={player} empire={empire} />
      </div>
    </div>
  );
}
