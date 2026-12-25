import { Box } from "@/ds";
import type { PlayerData, LawInPlay } from "@/entities/data/types";
import { LawList } from "@/domains/objectives/components/LawsInPlay";
import styles from "./PublicObjectives.module.css";

type Props = {
  laws: LawInPlay[];
  playerData: PlayerData[];
  /** Rows of the box beside this one: the laws lie in as many columns as it takes to stay as tall. */
  rowsBeside: number;
};

/** Laws in play as one plate of the objectives board. With no laws the plate stays, so the layout does not move. */
export function LawsPanel({ laws, playerData, rowsBeside }: Props) {
  const columns = Math.min(3, Math.ceil(laws.length / Math.max(2, rowsBeside)));
  return (
    <Box className={styles.laws} role="group" aria-label="Laws in play">
      <span className={styles.lawsTitle}>
        Laws in play
        <small className={styles.lawsCount}>{laws.length}</small>
      </span>
      {laws.length > 0 ? (
        <LawList laws={laws} playerData={playerData} className={styles.lawGrid} columns={columns} />
      ) : (
        <span className={styles.noLaws}>No laws in play</span>
      )}
    </Box>
  );
}
