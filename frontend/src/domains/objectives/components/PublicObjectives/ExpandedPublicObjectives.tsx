import { useState } from "react";
import { Box } from "@/ds";
import type { LawInPlay, Objectives, PlayerData } from "@/entities/data/types";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { getSeatOrder } from "@/domains/objectives/hooks/useOrderedFactions";
import { LawsPanel } from "./LawsPanel";
import { ObjectiveTable } from "./ObjectiveTable";
import styles from "./PublicObjectives.module.css";

type Props = {
  objectives: Objectives;
  playerData: PlayerData[];
  lawsInPlay?: LawInPlay[];
  alwaysShowRequirements?: boolean;
};

/**
 * The objectives and laws on the table in one grid of pairs: Stage I beside Stage II (as many places each, a
 * face-down card keeps its own), then the one-off points beside the laws.
 */
function ExpandedPublicObjectives({
  objectives,
  playerData,
  lawsInPlay = [],
  alwaysShowRequirements = false,
}: Props) {
  const [openKey, setOpenKey] = useState<string | null>(null);
  const seats = getSeatOrder(playerData);
  const shared = {
    seats,
    playerData,
    showRequirement: !isMobileDevice() || alwaysShowRequirements,
    openKey,
    onOpenKeyChange: setOpenKey,
  };

  return (
    <Box className={styles.board}>
      <Box className={styles.stageGrid}>
        {objectives.stage1Objectives.length > 0 && (
          <ObjectiveTable title="Stage I" meta="1 point each" stage="orange" objectives={objectives.stage1Objectives} {...shared} />
        )}
        {objectives.stage2Objectives.length > 0 && (
          <ObjectiveTable title="Stage II" meta="2 points each" stage="blue" objectives={objectives.stage2Objectives} {...shared} />
        )}
        {objectives.customObjectives.length > 0 && (
          <ObjectiveTable title="Other points" stage="gray" objectives={objectives.customObjectives} {...shared} />
        )}
        <LawsPanel laws={lawsInPlay} playerData={playerData} rowsBeside={objectives.customObjectives.length} />
      </Box>
    </Box>
  );
}

export default ExpandedPublicObjectives;
