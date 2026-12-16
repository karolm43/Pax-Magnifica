import { useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { IconCheck, IconChevronDown } from "@tabler/icons-react";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { Popover, Tooltip } from "@/ds";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import {
  buildTrail,
  type TrailGameState,
  compactTrail,
  type TrailPhase,
  type TrailStep,
} from "./trailSteps";
import styles from "./TacticalTrail.module.css";

function TrailList({
  items,
  name,
  kind,
  full = false,
}: {
  items: (TrailPhase | TrailStep)[];
  name: string;
  kind: "phase" | "step" | "substep";
  full?: boolean;
}) {
  return (
    <ol aria-label={name} className={styles.list}>
      {items.map((item) => {
        const subs = "subs" in item ? item.subs : undefined;
        const currentSubs = subs?.filter((sub) => sub.status === "active");
        const children = full ? subs : currentSubs;
        const current = item.status === "active" && !currentSubs?.length;
        const chip = (
          <span
            className={styles.chip}
            tabIndex={full && "tip" in item ? 0 : undefined}
          >
            {item.status === "done" && <IconCheck size={14} aria-hidden />}
            {item.label}
            {item.status === "skipped" && <small>Skipped</small>}
          </span>
        );
        return (
          <li
            key={item.key}
            data-kind={kind}
            data-status={item.status}
            aria-current={!full && current ? "step" : undefined}
          >
            {"tip" in item ? (
              <Tooltip label={item.tip} openDelay={300} multiline maw={320}>
                {chip}
              </Tooltip>
            ) : (
              chip
            )}
            {!!children?.length && (
              <TrailList
                items={children}
                name={`${item.label} steps`}
                kind="substep"
                full={full}
              />
            )}
          </li>
        );
      })}
    </ol>
  );
}

export function TacticalTrail() {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  if (!gameState || gameState.phase === "unknown") return null;
  return (
    <Position
      key={`${params.mapid}:${gameState.turnStartedAt}:${gameState.activeSystem}`}
      gameState={gameState}
    />
  );
}

function Position({ gameState }: { gameState: TrailGameState }) {
  // The snapshot drops activeCombat after battle. Remember visited steps until
  // this action ends so a resolved battle never becomes a skip on the next tick.
  const [observed, setObserved] = useState<string[]>([]);
  const step = gameState.tacticalStep;
  if (step && !observed.includes(step)) setObserved([...observed, step]);
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  useEscapeLayer(
    ESCAPE_PRIORITY.transient,
    () => {
      setOpen(false);
      trigger.current?.focus();
    },
    open,
  );
  const trail = buildTrail(gameState, observed);
  const { phases, steps } = compactTrail(trail);
  const skipped = trail.steps?.filter(
    (step) => step.status === "skipped",
  ).length;
  return (
    <nav aria-label="Turn steps" className={styles.trail}>
      {phases.some((phase) => phase.status === "active") ? (
        <TrailList items={phases} name="Phases" kind="phase" full={!!steps} />
      ) : (
        <span>{gameState.phase.replace(".", " · ")}</span>
      )}
      {steps && (
        <TrailList items={steps} name="Tactical action steps" kind="step" />
      )}
      <Popover
        opened={open}
        onChange={setOpen}
        position="bottom-end"
        offset={16}
        zIndex="var(--z-header-disclosure)"
      >
        <Popover.Target>
          <button
            type="button"
            ref={trigger}
            aria-label="All turn steps"
            aria-expanded={open}
            data-header-disclosure=""
            className={styles.toggle}
            onClick={() => setOpen(!open)}
          >
            {!!skipped && <span>{skipped} skipped</span>}
            <IconChevronDown size={16} aria-hidden />
          </button>
        </Popover.Target>
        <Popover.Dropdown className={styles.detail} p={12}>
          <TrailList items={trail.phases} name="All phases" kind="phase" full />
          {trail.steps && (
            <TrailList
              items={trail.steps}
              name="All tactical steps"
              kind="step"
              full
            />
          )}
        </Popover.Dropdown>
      </Popover>
    </nav>
  );
}
