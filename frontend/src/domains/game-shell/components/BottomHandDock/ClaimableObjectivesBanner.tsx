import { useState } from "react";
import { useBoardEditor } from "@/api/useBoardEditor";
import { getSecretObjectiveData } from "@/entities/lookup/secretObjectives";
import type { StatusObjectiveOption } from "@/entities/data/types";
import { ObjectiveRow } from "@/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel";
import styles from "./ClaimableObjectivesBanner.module.css";

/** The condition is met - nothing left to measure, so the row's meter reads full. */
const met = (key: string): StatusObjectiveOption => ({
  key,
  progress: 1,
  threshold: 1,
  ready: true,
  manual: false,
});

/**
 * Action/agenda-phase objectives whose condition the desk player has just met (RULES.md 41.5).
 *
 * PRIVATE: the list comes from the player's own hand, so nobody else learns that they hold a
 * matching secret. The engine never scores these - clicking "Score" does; ignoring it lets the
 * chance lapse (a combat objective when that combat's window closes, others at the end of the
 * phase). Same rows as the status-phase scoring panel (`ObjectiveRow`).
 */
export function ClaimableObjectivesBanner({
  viewerId,
  objectives,
}: {
  /** The player whose hand this desk shows (the only one who may score these). */
  viewerId: string | null;
  /** `PlayerHandData.claimableObjectives` of that player. */
  objectives: string[];
}) {
  const { claimObjective } = useBoardEditor();
  const [busy, setBusy] = useState(false);

  if (!viewerId || objectives.length === 0) return null;

  const score = (objectiveId: string) => {
    if (busy) return;
    setBusy(true);
    void claimObjective(viewerId, objectiveId)
      .catch(() => undefined) // the reason is already shown as a notice
      .finally(() => setBusy(false));
  };

  return (
    <aside className={styles.banner} role="region" aria-label="Objectives you can score">
      <div className={styles.head}>
        <b>{objectives.length === 1 ? "Objective achieved" : "Objectives achieved"}</b>
        <small>
          Only you can see this. Score now, or the chance passes when this combat or phase ends.
          {objectives.length > 1 && " One objective per combat."}
        </small>
      </div>
      {objectives.map((key) => {
        const data = getSecretObjectiveData(key);
        return (
          <ObjectiveRow
            key={key}
            name={data?.name ?? key}
            text={data?.text}
            points={data?.points ?? 1}
            option={met(key)}
            stage="red"
            scored={false}
            busy={busy}
            onScore={() => score(key)}
          />
        );
      })}
    </aside>
  );
}
