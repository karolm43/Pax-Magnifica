/**
 * Guided tactical action (RULES.md 19): step metadata, step statuses, the plain-English prompt
 * of the current step, the window's single primary action and the rule lock that blocks it.
 * Pure functions - the window component only wires them to game state.
 */

export type TacticalStepId =
  | "MOVEMENT"
  | "SPACE_CANNON"
  | "SPACE_COMBAT"
  | "INVASION"
  | "PRODUCTION";

export const TACTICAL_STEPS: { step: TacticalStepId; label: string }[] = [
  { step: "MOVEMENT", label: "Movement" },
  { step: "SPACE_CANNON", label: "Space Cannon" },
  { step: "SPACE_COMBAT", label: "Space combat" },
  { step: "INVASION", label: "Invasion" },
  { step: "PRODUCTION", label: "Production" },
];

/** R40.1: five invasion sub-steps in fixed order. */
export const INVASION_SUBS: { key: string; label: string; tip: string }[] = [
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

/** Name of an invasion sub-step, also for the head of the invasion scene. */
export const invasionStepLabel = (phase: string | null | undefined): string | undefined =>
  INVASION_SUBS.find((sub) => sub.key === phase)?.label;

export type StepStatus = "done" | "active" | "skipped" | "upcoming";

export function stepIndex(step: string | null): number {
  return TACTICAL_STEPS.findIndex((s) => s.step === step);
}

/** Label of the current step - the one source shared with the top-bar trail. */
export function stepTitle(step: string | null): string | null {
  const index = stepIndex(step);
  return index >= 0 ? TACTICAL_STEPS[index].label : null;
}

/**
 * Status of every step: before the current one it is "done" when the window saw it during this
 * action, otherwise "skipped" (the engine skips steps with nothing to resolve). Steps before
 * the first one the window saw (opened mid-action) are unknown and count as done.
 */
export function stepStatuses(
  current: string | null,
  visited: readonly string[],
): Record<TacticalStepId, StepStatus> {
  const now = stepIndex(current);
  const seen = visited.map(stepIndex).filter((i) => i >= 0);
  const first = seen.length > 0 ? Math.min(...seen) : now;
  return Object.fromEntries(
    TACTICAL_STEPS.map(({ step }, index) => [
      step,
      index === now
        ? "active"
        : index > now
          ? "upcoming"
          : index < first || visited.includes(step)
            ? "done"
            : "skipped",
    ]),
  ) as Record<TacticalStepId, StepStatus>;
}

/** What the window knows about the current situation (from game state + the flight plan). */
export type StepContext = {
  system: string;
  /** Ships already moved in this action. */
  moved: boolean;
  /** Ships picked for the flight (staged or not ready yet) / systems they fly from. */
  stagedShips: number;
  stagedCargo: number;
  stagedSystems: number;
  /** Why the plan cannot fly yet. */
  flightBlocker: string | null;
  /** Open timing window type (`SPACE_CANNON`, `CAPACITY`, `FLEET_POOL`, `REACTION`...). */
  windowType: string | null;
  inCombat: boolean;
  /** Two players have ships in the active system (space combat is mandatory). */
  combatOwed: boolean;
  /** An invasion is running and not yet at Establish Control. */
  invasionOpen: boolean;
  /** The invasion reached Establish Control: the invasion panel owns the step and closes it. */
  invasionEstablish: boolean;
  invasionResolved: boolean;
  /**
   * The resolved invasion was a simple one (landed in the panel, T-0857): the step then
   * continues by itself to production instead of waiting for a "Next step" click.
   * Latched by the panel while the invasion is active, because the view is gone once it closes.
   */
  invasionSimple: boolean;
  /** The INVASION step has work and no invasion is open yet - the player may start it by hand. */
  invasionPossible: boolean;
  /** A protective reaction pause is open (RULES.md 54.10) - leaving the step must wait. */
  reactionPause: boolean;
  /** A played card waits for Sabotage (RULES.md 53.6) - leaving the step must wait. */
  heldPlay: boolean;
  /** One of the active player's own offers (pendingOffers) is open. */
  ownOffer: boolean;
  /** No ship of the active player can reach the active system (range loaded and empty). */
  noShipsCanReach: boolean;
  /** Going on without moving ends the whole action: no later step has anything to resolve. */
  skippingEndsAction: boolean;
};

/** Why an outer wait holds the flow (reaction pause, held play, own offer); null = none. */
function flowWaitReason(ctx: StepContext): string | null {
  if (ctx.reactionPause) return "Players may react now - wait until the reaction window closes.";
  if (ctx.heldPlay) return "A played card is waiting for reactions - resolve it first.";
  if (ctx.ownOffer) return "Answer your open decision first.";
  return null;
}

/** One-line plain-English prompt of the current step. */
export function stepPrompt(step: string | null, ctx: StepContext): string {
  const wait = flowWaitReason(ctx);
  if (wait !== null) return wait;
  switch (step) {
    case "MOVEMENT":
      if (ctx.stagedShips + ctx.stagedCargo > 0) {
        return `Add ships from more glowing systems, or fly the plan into ${ctx.system}.`;
      }
      return ctx.moved
        ? "Your fleet has arrived. Go on to the next step."
        : `Click a glowing system on the map to pick ships that fly into ${ctx.system}. Nothing moves until you fly.`;
    case "SPACE_CANNON":
      return ctx.windowType === "SPACE_CANNON"
        ? "Players with Space Cannon in range may fire at the ships that just arrived."
        : "Space Cannon is resolved. Go on to the next step.";
    case "SPACE_COMBAT":
      if (ctx.inCombat) return "Space combat is underway. Resolve it in the battle window.";
      return ctx.combatOwed
        ? "Two fleets share this system. Space combat must be fought."
        : "No opposing fleet here. Go on to the next step.";
    case "INVASION":
      if (ctx.inCombat) return "Ground combat is underway. Resolve it in the battle window.";
      if (ctx.invasionResolved) {
        // A simple invasion already continued by itself (T-0857): no "next step" wording.
        return ctx.invasionSimple
          ? "Invasion resolved."
          : "Invasion resolved. Go on to the next step.";
      }
      if (ctx.invasionEstablish) {
        return "Control is settled. Resolve the exploration cards to continue.";
      }
      if (ctx.invasionOpen) {
        return ctx.invasionSimple
          ? "Choose a planet and how many ground forces to land."
          : "Bombard, then land ground forces on planets, or skip the invasion.";
      }
      return ctx.invasionPossible
        ? "An invasion can start here. Start it to bombard or land ground forces."
        : "Nothing to land here. Go on to the next step.";
    case "PRODUCTION":
      return "Build units with the PRODUCTION of your units in this system, then finish the action.";
    default:
      return "";
  }
}

/** Rule lock above the primary button, phrased as what to do about it (null = free). */
export function lockReason(ctx: StepContext, step: string | null): string | null {
  if (ctx.inCombat) return "Combat is in progress. Finish it in the battle window.";
  const wait = flowWaitReason(ctx);
  if (wait !== null) return wait;
  switch (ctx.windowType) {
    case "SPACE_CANNON":
      return "Space Cannon is being resolved. Wait until every player has fired or passed.";
    case "CAPACITY":
      return "Units exceed capacity. Choose the excess to remove in the capacity window.";
    case "FLEET_POOL":
      return "Ships exceed the fleet pool. Choose which ships to remove in the fleet pool window.";
    case "REACTION":
      return "Players are still deciding on their abilities. Wait for their answers.";
    default:
      break;
  }
  if (ctx.invasionOpen) return "The invasion is in progress. Finish or skip it first.";
  if (step === "SPACE_COMBAT" && ctx.combatOwed) {
    return "Space combat is mandatory. Start it first.";
  }
  return null;
}

export type PrimaryKind = "fly" | "next" | "finish" | "battle" | "startCombat";

export type PrimaryAction = {
  kind: PrimaryKind;
  label: string;
  /** Why it is disabled (null = enabled). */
  disabled: string | null;
  /** "secondary" = quiet: another control is the main one, or it gives up a possible move. */
  emphasis?: "secondary";
};

/**
 * True when the current step has nothing left for the player to decide and no reaction
 * pause, held play, own offer or open window holds the flow (UI_DECISIONS.md (a), (g)).
 * The panel hides "Next step" and fires it once for the active player's own client.
 */
export function autoContinue(step: string | null, ctx: StepContext): boolean {
  if (ctx.reactionPause || ctx.heldPlay || ctx.ownOffer) return false;
  if (ctx.windowType !== null) return false;
  if (lockReason(ctx, step) !== null) return false;
  if (step === "MOVEMENT") {
    if (ctx.stagedShips + ctx.stagedCargo > 0) return false;
    return ctx.moved || ctx.noShipsCanReach;
  }
  if (step === "SPACE_COMBAT") return !ctx.combatOwed;
  // A resolved simple invasion goes straight on to production (T-0857); a resolved
  // non-simple one keeps its manual "Next step" (unchanged).
  if (step === "INVASION") return ctx.invasionResolved && ctx.invasionSimple;
  return false;
}

/** The single, context-aware primary action of the window footer. */
export function primaryAction(step: string | null, ctx: StepContext): PrimaryAction {
  const isLast = step === "PRODUCTION";
  const lock = lockReason(ctx, step);
  if (step === "MOVEMENT" && ctx.stagedShips + ctx.stagedCargo > 0) {
    const ships = ctx.stagedShips;
    const label =
      `Fly ${ships} ship${ships === 1 ? "" : "s"}` +
      (ctx.stagedCargo > 0 ? ` + ${ctx.stagedCargo} cargo` : "") +
      ` from ${ctx.stagedSystems} system${ctx.stagedSystems === 1 ? "" : "s"}`;
    return { kind: "fly", label, disabled: ctx.flightBlocker ?? lock };
  }
  if (ctx.inCombat) return { kind: "battle", label: "Return to battle", disabled: null };
  if (step === "SPACE_COMBAT" && ctx.combatOwed) {
    // Normally started on step entry (RULES.md 19.1); by hand only when an open window held it.
    return { kind: "startCombat", label: "Start space combat", disabled: lockReason(ctx, null) };
  }
  if (step === "MOVEMENT" && !ctx.moved) {
    return {
      kind: "next",
      label: ctx.skippingEndsAction ? "End action without moving" : "Continue without moving",
      disabled: lock,
      // Gold only when there is nothing to move (T-0879).
      emphasis: ctx.noShipsCanReach ? undefined : "secondary",
    };
  }
  if (step === "INVASION" && ctx.invasionEstablish) {
    // At Establish Control the invasion panel shows its own primary "Close invasion":
    // the footer step button stays available but must not compete with it.
    return { kind: "next", label: "Next step", disabled: lock, emphasis: "secondary" };
  }
  return isLast
    ? { kind: "finish", label: "Finish action", disabled: lock }
    : { kind: "next", label: "Next step", disabled: lock };
}
