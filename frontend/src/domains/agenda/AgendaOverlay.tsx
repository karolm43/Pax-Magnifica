import { useEffect } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { IconGavel } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useAppStore } from "@/state/appStore";
import { buttonClass } from "@/ds";
import { DraggablePill } from "@/shared/ui/DraggablePill";
import { pillStorageKey } from "@/shared/ui/PillTray";
import { useCoveringWindowOpen } from "@/hooks/useCoveringWindow";
import { AgendaMapPickBar, useAgendaMapPick } from "./AgendaMapPick";
import { CouncilWindow } from "./CouncilWindow";
import styles from "./AgendaOverlay.module.css";

/*
 * GALACTIC COUNCIL - the agenda phase (RULES.md 51), full screen on assets/extra/agenda2.jpg.
 * This gate opens the window on its own during the agenda phase; "Show board" folds it into a
 * button. The window computes nothing: order, votes and outcomes come from the backend
 * (core/agenda_phase).
 */

/** Gate: the window opens itself in the agenda phase; "Show board" folds it into a button. */
export function AgendaOverlay() {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const hidden = useAppStore((s) => s.agendaHidden);
  const setHidden = useAppStore((s) => s.setAgendaHidden);
  const setProductionHidden = useAppStore((s) => s.setProductionHidden);
  const covered = useCoveringWindowOpen();
  const mapPicking = useAgendaMapPick((s) => s.picking);
  const finishMapPick = useAgendaMapPick((s) => s.finish);
  const agenda = gameState?.agendaPhase ?? null;
  // End of the agenda / a step change cancels a map pick (the bar would otherwise have no target).
  const pickKey = `${agenda?.agendaNumber}:${agenda?.card?.id}:${agenda?.step}`;
  useEffect(() => {
    if (useAgendaMapPick.getState().picking) finishMapPick(null);
  }, [pickKey, finishMapPick]);
  const ended = gameState?.winnerId != null;

  // Outside the agenda phase the window returns to its open state - the next agenda opens itself.
  useEffect(() => {
    if (!agenda && hidden) setHidden(false);
  }, [agenda, hidden, setHidden]);

  if (!agenda || ended) return null;
  if (mapPicking) return <AgendaMapPickBar agenda={agenda} />;
  // T-0569: while a production panel covers the pending Council, the Council waits in the
  // shared tray; its pill hides the production panel and brings the Council forward.
  if (covered) {
    return (
      <DraggablePill
        storageKey={pillStorageKey("Galactic Council")}
        className={buttonClass("primary", "lg", styles.waitingPill)}
        title="Bring the Council forward"
        onRestore={() => {
          setProductionHidden(true);
          setHidden(false);
        }}
      >
        <IconGavel size={16} aria-hidden="true" />
        Council waiting
      </DraggablePill>
    );
  }
  if (hidden) {
    return createPortal(
      <button
        type="button"
        className={buttonClass("primary", "lg", styles.returnPill)}
        onClick={() => setHidden(false)}
      >
        <IconGavel size={16} aria-hidden="true" />
        Open Galactic Council
      </button>,
      document.body,
    );
  }
  return (
    <CouncilWindow
      agenda={agenda}
      canAdvance={gameState?.canAdvancePhase === true}
      covertCard={gameState?.agendaCovertCard ?? null}
      reactionLabel={gameState?.reactionPause?.label ?? null}
    />
  );
}

export default AgendaOverlay;
