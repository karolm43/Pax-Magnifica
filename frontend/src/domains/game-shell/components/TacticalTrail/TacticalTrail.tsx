import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { IconCheck } from "@tabler/icons-react";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { Tooltip } from "@/ds";
import { buildTrail, selectTrail, type TrailStep, type TrailSubStep } from "./trailSteps";
import styles from "./TacticalTrail.module.css";

/** Narrow top bar: collapse earlier steps so the current step stays visible. */
const COMPACT_QUERY = "(max-width: 1200px)";

function useCompactTrail(): boolean {
  const [compact, setCompact] = useState(
    () =>
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia(COMPACT_QUERY).matches,
  );
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const query = window.matchMedia(COMPACT_QUERY);
    const update = () => setCompact(query.matches);
    update();
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);
  return compact;
}

/** Check mark of a finished trail item. */
function Check() {
  return <IconCheck size={11} aria-hidden="true" className={styles.check} />;
}

function StepChip({
  item,
  current,
}: {
  item: TrailStep | TrailSubStep;
  current: boolean;
}) {
  return (
    <Tooltip label={item.tip} openDelay={300}>
      <span
        className={styles.chip}
        data-current={current || undefined}
      >
        {item.status === "done" && <Check />}
        <span>{item.label}</span>
      </span>
    </Tooltip>
  );
}

/**
 * Turn trail in the top bar (T-0580): round phases for every viewer and, during
 * a tactical action, its steps and the sub-steps of the current one. All data
 * comes from web-data through `buildTrail`; the component only lays it out.
 */
export function TacticalTrail() {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const compact = useCompactTrail();
  if (!gameState || gameState.phase === "unknown") return null;

  const trail = selectTrail(buildTrail(gameState), compact);
  const activeStep = trail.steps?.find((step) => step.status === "active") ?? null;
  const activeSub =
    activeStep?.subs?.find((sub) => sub.status === "active") ?? null;
  const activePhase = trail.phases.find((phase) => phase.status === "active");
  // One `aria-current="step"` in the whole trail: the deepest current item
  // (the current sub-step, else the current main step, else the current phase).
  const currentPhaseKey = activeStep ? null : (activePhase?.key ?? null);
  const currentStepKey = activeStep && !activeSub ? activeStep.key : null;

  return (
    <nav
      aria-label="Turn steps"
      className={styles.trail}
      data-compact={compact || undefined}
    >
      <ol className={styles.list} aria-label="Phases">
        {trail.phases.map((phase) => (
          <li
            key={phase.key}
            className={styles.item}
            data-status={phase.status}
            data-kind="phase"
            aria-current={phase.key === currentPhaseKey ? "step" : undefined}
          >
            <span className={styles.chip} data-current={phase.key === currentPhaseKey || undefined}>
              {phase.status === "done" && <Check />}
              <span>{phase.label}</span>
            </span>
          </li>
        ))}
      </ol>
      {trail.steps && (
        <ol
          className={`${styles.list} ${styles.steps}`}
          aria-label="Tactical action steps"
        >
          {trail.steps.map((step) => {
            const isCurrent = step.key === currentStepKey;
            return (
              <li
                key={step.key}
                className={styles.item}
                data-status={step.status}
                data-kind="step"
                aria-current={isCurrent ? "step" : undefined}
              >
                <StepChip item={step} current={isCurrent} />
                {step.subs && (
                  <ol
                    className={`${styles.list} ${styles.subs}`}
                    aria-label={`${step.label} steps`}
                  >
                    {step.subs.map((sub) => {
                      const subCurrent = activeSub?.key === sub.key;
                      return (
                        <li
                          key={sub.key}
                          className={styles.item}
                          data-status={sub.status}
                          data-kind="substep"
                          aria-current={subCurrent ? "step" : undefined}
                        >
                          <StepChip item={sub} current={subCurrent} />
                        </li>
                      );
                    })}
                  </ol>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </nav>
  );
}
