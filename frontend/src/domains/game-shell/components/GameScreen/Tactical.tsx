import { useLayoutEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { IconCheck, IconMinus } from "@tabler/icons-react";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { TACTICAL_STEPS, stepStatuses, type TacticalStepId } from "@/domains/game-shell/components/TacticalActionWindow/tacticalSteps";
import { setTacticalSlot, useTacticalRun, useTacticalSlot } from "@/domains/game-shell/components/TacticalActionWindow/useTacticalRun";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import { getPlanetData } from "@/entities/lookup/planets";
import { getTileById, systemDisplayName } from "@/entities/lookup/systems";
import { assetUrl } from "@/shared/assets/resolveAsset";
import InfluenceIcon from "@/shared/ui/InfluenceIcon";
import { useGameData } from "@/state/useGameContext";
import { Log } from "./Log";
import styles from "./Tactical.module.css";

/** The steps this action went through; the others before the current one had nothing to resolve. A battle hides the column, not this. */
function useSeenSteps(): string[] {
  const { data: state } = useGameState(useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID);
  const action = state?.activeSystem ? `${state.turnStartedAt}:${state.activeSystem}` : null;
  const step = state?.tacticalStep;
  const [seen, setSeen] = useState<{ action: string | null; steps: string[] }>({ action: null, steps: [] });
  if (action !== seen.action) setSeen({ action, steps: step ? [step] : [] });
  else if (step && !seen.steps.includes(step)) setSeen({ action, steps: [...seen.steps, step] });
  return seen.steps;
}

/**
 * The right column over the wheel: Activity, and under its heading the tactical action while one is
 * resolved (T-0867). Choosing and confirming a system happen at the system and change nothing here.
 */
export function Side() {
  const run = useTacticalRun();
  const seen = useSeenSteps();
  const position = run?.position ?? null;
  useLayoutEffect(() => {
    if (!position) return;
    document.documentElement.dataset.act = "run";
    // `MapTile` outlines this system.
    useTacticalSlot.setState({ position });
    return () => {
      delete document.documentElement.dataset.act;
      useTacticalSlot.setState({ position: null });
    };
  }, [position]);
  return (
    <div className={styles.side}>
      <Log busy={run !== null} />
      {run && <Tactical position={run.position} step={run.step} seen={seen} />}
    </div>
  );
}

const SHORT: Record<TacticalStepId, string> = { MOVEMENT: "Move", SPACE_CANNON: "Cannon", SPACE_COMBAT: "Battle", INVASION: "Invade", PRODUCTION: "Build" };

function Tactical({ position, step, seen }: { position: string; step: string | null; seen: string[] }) {
  const tile = useGameData()?.tiles?.[position];
  const def = tile && getTileById(tile.systemId);
  const title = systemDisplayName(tile?.systemId, position).replace(/ \(.*\)$/, "");
  const statuses = stepStatuses(step, seen);
  return (
    <section className={styles.act} aria-label="Tactical action" data-chrome data-hud-side="right">
      <h2>Tactical action <HelpPopover help="tacticalAction" /></h2>
      <div className={styles.system}>
        {def && <img src={assetUrl(`/tiles/${def.imagePath}`)} alt="" />}
        <div>
          <b>{title.replaceAll("/", "/\u200b")}</b>
          <ul>
            {Object.entries(tile?.planets ?? {}).map(([id, p]) => {
              const planet = getPlanetData(id);
              return (
                <li key={id}>
                  {planet?.name !== title && (planet?.name ?? id)}
                  <span><img src="/pa_resources.png" alt="resources" />{p.resources ?? planet?.resources}</span>
                  <span><InfluenceIcon size={15} />{p.influence ?? planet?.influence}</span>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
      <ol className={styles.steps} aria-label="Steps">
        {TACTICAL_STEPS.map(({ step: id, label }, i) => {
          const status = statuses[id];
          return (
            <li key={id} data-status={status} title={status === "skipped" ? `${label}: skipped, nothing to resolve` : label} aria-current={status === "active" ? "step" : undefined}>
              <i>
                {status === "done" ? <IconCheck size={13} stroke={3} aria-hidden="true" />
                  : status === "skipped" ? <IconMinus size={13} stroke={3} aria-label="skipped" /> : i + 1}
              </i>
              {SHORT[id]}
            </li>
          );
        })}
      </ol>
      <div ref={setTacticalSlot} className={styles.slot} />
    </section>
  );
}
