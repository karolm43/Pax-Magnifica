import { IconCpu } from "@tabler/icons-react";
import { buttonClass } from "@/ds";
import { useTechTableStore } from "@/domains/technology/techTableStore";
import { useGameData } from "@/state/useGameContext";
import { CardPool } from "@/domains/game-shell/components/CardPool";
import { UnpickedSCs } from "@/domains/game-shell/components/UnpickedSCs";
import { LawList } from "@/domains/objectives/components/LawsInPlay";
import { PlayerScoreSummary } from "@/domains/objectives/components/PlayerScoreSummary/PlayerScoreSummary";
import { ObjectiveLedger } from "@/domains/objectives/components/PublicObjectives/ObjectiveLedger";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { Panel } from "./Panel";
import styles from "./ScoreBoard.module.css";

/**
 * The objectives page: the race for points and the shared table. Left: the race, the laws, the strategy cards
 * nobody holds, the decks and the way to the technologies. Right: every source of points, one column per seat.
 */
function ScoreBoard() {
  const gameData = useGameData();
  const showTechs = useTechTableStore((s) => s.show);
  if (!gameData) return null;
  const { objectives, playerData, lawsInPlay = [], strategyCards = [], cardPool } = gameData;

  return (
    <div className={styles.page} {...tutorialTarget(TUTORIAL_TARGETS.objectivesTab)}>
      <div className={styles.column}>
        <PlayerScoreSummary playerData={playerData} objectives={objectives} />
        <Panel title="Laws in play" meta={lawsInPlay.length > 0 && lawsInPlay.length}>
          {lawsInPlay.length > 0 ? (
            <LawList laws={lawsInPlay} playerData={playerData} className={styles.laws} />
          ) : (
            <p className={styles.none}>No laws in play</p>
          )}
        </Panel>
        <Panel title="Strategy cards nobody holds">
          <UnpickedSCs strategyCards={strategyCards} />
        </Panel>
        <div {...tutorialTarget(TUTORIAL_TARGETS.tableDecks)}>
          <Panel title="Decks and discard piles">
            <CardPool cardPool={cardPool} />
          </Panel>
        </div>
        <Panel title="Technologies">
          <button type="button" className={buttonClass("default", "lg", styles.techs)} onClick={() => showTechs()}>
            <IconCpu size={20} aria-hidden="true" />
            See every technology and who has it
          </button>
        </Panel>
      </div>
      <ObjectiveLedger objectives={objectives} playerData={playerData} breakdowns={gameData.playerScoreBreakdowns} />
    </div>
  );
}

export default ScoreBoard;