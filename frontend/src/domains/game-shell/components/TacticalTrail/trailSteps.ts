/**
 * Pure data for the top-bar turn trail (T-0580): the four round phases plus,
 * during a tactical action, its main steps and the sub-steps of the current one.
 * Everything is derived from web-data `GameState`; step ids and statuses reuse
 * `TacticalActionWindow/tacticalSteps.ts` (no second implementation). Rule
 * sentences come from our summaries in docs/rules: R19 (activation), R03/R32
 * (movement), R38 (Space Cannon offense), R39 (space combat), R40 (invasion
 * sub-steps), R33/R22 (production).
 */
import type { GameState } from "@/entities/data/types";
import {
  TACTICAL_STEPS,
  stepStatuses,
  stepTitle,
  type StepStatus,
  type TacticalStepId,
} from "../TacticalActionWindow/tacticalSteps";
import { PHASE_STEPS, phaseToStep, type PhaseStep } from "../GameStatePanel";

/** The slice of the web-data game state the trail reads (tests pass only this). */
export type TrailGameState = {
  phase: GameState["phase"];
  activeSystem?: string | null;
  tacticalStep?: string | null;
  activeInvasion?: { phase: string } | null;
  tacticalMoved?: boolean;
  pendingWindow?: { windowType: string } | null;
  activeCombat?: object | null;
  invasionResolved?: boolean;
};

export type TrailSubStep = {
  key: string;
  label: string;
  status: StepStatus;
  tip: string;
};

export type TrailStep = TrailSubStep & {
  subs?: TrailSubStep[];
};

export type TrailPhase = {
  key: PhaseStep;
  label: string;
  status: StepStatus;
};

export type TurnTrail = {
  phases: TrailPhase[];
  steps: TrailStep[] | null;
};

/** R40.1: five invasion sub-steps in fixed order. */
const INVASION_SUBS: { key: string; label: string; tip: string }[] = [
  {
    key: "BOMBARDMENT",
    label: "Bombardment",
    tip: "The active player may bombard planets with every unit that has Bombardment in the active system.",
  },
  {
    key: "COMMIT",
    label: "Commit ground forces",
    tip: "The active player may land any number of ground forces from the active system's space area onto its planets.",
  },
  {
    key: "SPACE_CANNON_DEFENSE",
    label: "Space cannon defense",
    tip: "Units with Space Cannon on a planet may fire at the ground forces committed to that planet.",
  },
  {
    key: "GROUND_COMBAT",
    label: "Ground combat",
    tip: "On a planet where two players have ground forces, they fight a ground combat.",
  },
  {
    key: "ESTABLISH",
    label: "Establish control",
    tip: "The active player gains control of each planet where they still have at least one ground force after committing.",
  },
];

function labelOf(step: TacticalStepId): string {
  return stepTitle(step) ?? step;
}

function buildPhases(phase: GameState["phase"]): TrailPhase[] {
  const currentStep = phaseToStep(phase);
  const current = currentStep
    ? PHASE_STEPS.findIndex((s) => s.step === currentStep)
    : -1;
  return PHASE_STEPS.map((s, index) => ({
    key: s.step,
    label: s.label,
    status:
      current < 0
        ? phase === "finished"
          ? "done"
          : "upcoming"
        : index < current
          ? "done"
          : index === current
            ? "active"
            : "upcoming",
  }));
}

/**
 * Which steps the action visibly passed through. `stepStatuses` treats a step
 * before the first visited one as done (the action was opened mid-way), and a
 * step between visited ones as skipped (the engine had nothing to resolve).
 */
function visitedSteps(gameState: TrailGameState): string[] {
  const visited: string[] = [];
  if (gameState.tacticalMoved) visited.push("MOVEMENT");
  if (gameState.pendingWindow?.windowType === "SPACE_CANNON") {
    visited.push("SPACE_CANNON");
  }
  if (gameState.activeCombat != null) visited.push("SPACE_COMBAT");
  if (gameState.activeInvasion != null || gameState.invasionResolved) {
    visited.push("INVASION");
  }
  return visited;
}

function movementSubs(current: TacticalStepId): TrailSubStep[] {
  return [
    {
      key: "MOVEMENT",
      label: "Move ships",
      status: current === "MOVEMENT" ? "active" : "done",
      tip: "A ship ends its movement in the active system and cannot pass through a system containing another player's ships.",
    },
    {
      key: "SPACE_CANNON",
      label: "Space cannon offense",
      status: current === "SPACE_CANNON" ? "active" : "upcoming",
      tip: "After movement, every player may fire the Space Cannon of their units in the active system, starting with the active player clockwise.",
    },
  ];
}

function invasionSubs(phase: string | null | undefined): TrailSubStep[] {
  const current = INVASION_SUBS.findIndex((s) => s.key === phase);
  return INVASION_SUBS.map((s, index) => ({
    ...s,
    status:
      current < 0
        ? "upcoming"
        : index < current
          ? "done"
          : index === current
            ? "active"
            : "upcoming",
  }));
}

export function buildTrail(gameState: TrailGameState, observed: readonly string[] = []): TurnTrail {
  const phases = buildPhases(gameState.phase);
  if (!gameState.activeSystem) return { phases, steps: null };

  // ACTIVATION is transient (R19: the state machine opens on MOVEMENT), so any
  // non-step value maps to the first main step; Activation itself is always done.
  const current: TacticalStepId =
    TACTICAL_STEPS.find((s) => s.step === gameState.tacticalStep)?.step ??
    "MOVEMENT";
  const statuses = stepStatuses(current, [...visitedSteps(gameState), ...observed]);
  const movementActive = current === "MOVEMENT" || current === "SPACE_CANNON";
  const movementStatus: StepStatus = movementActive
    ? "active"
    : statuses.MOVEMENT === "done" || statuses.SPACE_CANNON === "done"
      ? "done"
      : "skipped";

  const steps: TrailStep[] = [
    {
      key: "ACTIVATION",
      label: "Activation",
      status: "done",
      tip: "Activate a system by placing a command token from your tactic pool in its space area.",
    },
    {
      key: "MOVEMENT",
      label: labelOf("MOVEMENT"),
      status: movementStatus,
      tip: "Move ships within range into the active system; every ship ends its movement there.",
      ...(movementActive ? { subs: movementSubs(current) } : {}),
    },
    {
      key: "SPACE_COMBAT",
      label: labelOf("SPACE_COMBAT"),
      status: statuses.SPACE_COMBAT,
      tip: "When two players have ships in the active system, they fight rounds of space combat until only one side has ships.",
    },
    {
      key: "INVASION",
      label: labelOf("INVASION"),
      status: statuses.INVASION,
      tip: "Bombard, commit ground forces, resolve Space Cannon Defense and ground combat, then establish control of the planets.",
      ...(statuses.INVASION === "active"
        ? { subs: invasionSubs(gameState.activeInvasion?.phase) }
        : {}),
    },
    {
      key: "PRODUCTION",
      label: labelOf("PRODUCTION"),
      status: statuses.PRODUCTION,
      tip: "Produce units up to the total Production of your units in the active system, paying their cost.",
    },
  ];

  return { phases, steps };
}

/**
 * Header-space selection: the wide trail shows everything; a narrow top bar
 * collapses earlier phases and steps to the current step group (with its
 * sub-steps) plus the active phase, so the current step is never clipped.
 */
export function compactTrail(trail: TurnTrail): TurnTrail {
  const activeStep = trail.steps?.find((step) => step.status === "active") ?? null;
  const activePhase = trail.phases.find((phase) => phase.status === "active") ?? null;
  if (activeStep) {
    return {
      phases: activePhase ? [activePhase] : [],
      steps: [activeStep],
    };
  }
  if (activePhase) return { phases: [activePhase], steps: null };
  return trail;
}

export function selectTrail(trail: TurnTrail, compact: boolean): TurnTrail {
  return compact ? compactTrail(trail) : trail;
}
