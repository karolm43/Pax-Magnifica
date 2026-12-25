import { useState, type CSSProperties, type ReactNode } from "react";
import type { Objective, Objectives, PlayerData, WebScoreBreakdown } from "@/entities/data/types";
import { getPrimaryColorCSS } from "@/entities/lookup/colors";
import { getTableName } from "@/entities/game/playerUtils";
import { shortName } from "@/domains/game-shell/components/GameScreen/names";
import { Face } from "@/domains/game-shell/components/GameScreen/Seats";
import { getTurnOrder } from "@/domains/objectives/hooks/useOrderedFactions";
import { Panel } from "@/domains/objectives/components/ScoreBoard/Panel";
import { ObjectiveRow, OtherPointRow, type ObjectiveStage } from "./ObjectiveTable";
import { netPoints, objectivesOutsideStages, pointsRow } from "./objectivePoints";
import styles from "./ObjectiveLedger.module.css";

type Props = { objectives: Objectives; playerData: PlayerData[]; breakdowns?: Record<string, WebScoreBreakdown> };

/** The head of a section: what a line is worth, and what the section gave each seat. */
function Band({ title, note, seats, points }: { title: string; note?: string; seats: PlayerData[]; points: (seat: PlayerData) => number }) {
  return (
    <div className={styles.band}>
      <h3>
        {title}
        {note && <small>{note}</small>}
      </h3>
      {seats.map((seat) => {
        const sum = points(seat);
        return (
          <span key={seat.faction} className={styles.sum} data-none={sum === 0 || undefined} title={`${shortName(seat)}: ${sum} from ${title.toLowerCase()}`}>
            {sum}
          </span>
        );
      })}
    </div>
  );
}

/**
 * Every source of victory points in one table: a seat keeps its column from top to bottom, and the sums of the
 * sections make the total under its face.
 */
export function ObjectiveLedger({ objectives, playerData, breakdowns }: Props) {
  const [openKey, setOpenKey] = useState<string | null>(null);
  const seats = getTurnOrder(playerData);
  const best = Math.max(0, ...seats.map((seat) => seat.totalVps));
  const secrets = (seat: PlayerData) => Object.keys(seat.secretsScored ?? {}).length;
  const from = (list: Objective[]) => (seat: PlayerData) => list.reduce((sum, objective) => sum + netPoints(objective, seat.faction), 0);

  // A score changed by hand has no card behind it; without its own line the sums would not make the total.
  const staged = [...objectives.stage1Objectives, ...objectives.stage2Objectives];
  const others = [...objectivesOutsideStages(breakdowns, staged), ...objectives.customObjectives];
  const explained = from([...staged, ...others]);
  const byHand = Object.fromEntries(seats.map((seat) => [seat.faction, seat.totalVps - explained(seat) - secrets(seat)]));
  if (Object.values(byHand).some(Boolean)) others.push(pointsRow("by-hand", "Score changed by hand", byHand));

  const stage = (title: string, note: string, tone: ObjectiveStage, list: Objective[]): ReactNode => {
    if (list.length === 0) return null;
    const open = list.filter((objective) => objective.revealed);
    return (
      <div className={styles.section} data-stage={tone} style={{ "--rows": list.length } as CSSProperties}>
        <Band title={title} note={note} seats={seats} points={from(open)} />
        {open.map((objective) => (
          <ObjectiveRow
            key={objective.key}
            objective={objective}
            stage={tone}
            seats={seats}
            playerData={playerData}
            showRequirement
            opened={openKey === objective.key}
            onOpenChange={(next) => setOpenKey(next ? objective.key : null)}
          />
        ))}
        {list.slice(open.length).map((objective, i) => (
          <div key={`down-${objective.key}-${i}`} className={styles.down}>
            Face down
          </div>
        ))}
      </div>
    );
  };

  return (
    <Panel title="Where the points come from" className={styles.ledger}>
      <div className={styles.table} style={{ "--seats": seats.length } as CSSProperties}>
        <div className={styles.seats}>
          <span />
          {seats.map((seat) => (
            <span
              key={seat.faction}
              role="img"
              aria-label={`${shortName(seat)}: ${seat.totalVps} victory points`}
              title={getTableName(seat)}
              className={styles.seat}
              data-leads={(best > 0 && seat.totalVps === best) || undefined}
              style={{ "--pc": getPrimaryColorCSS(seat.color) } as CSSProperties}
            >
              <Face faction={seat.faction} />
              <b>{seat.totalVps}</b>
            </span>
          ))}
        </div>
        {stage("Stage I", "1 point each", "orange", objectives.stage1Objectives)}
        {stage("Stage II", "2 points each", "blue", objectives.stage2Objectives)}
        <div className={styles.section} data-stage="secret">
          <Band title="Secret objectives" note="1 point each" seats={seats} points={secrets} />
        </div>
        {others.length > 0 && (
          <div className={styles.section} style={{ "--rows": others.length } as CSSProperties}>
            <Band title="Other points" seats={seats} points={from(others)} />
            {others.map((objective) => (
              <OtherPointRow key={objective.key} objective={objective} seats={seats} />
            ))}
          </div>
        )}
      </div>
    </Panel>
  );
}