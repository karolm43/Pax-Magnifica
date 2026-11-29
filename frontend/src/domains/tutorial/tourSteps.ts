import { TUTORIAL_TARGETS, type TutorialTargetId } from "./targets";

/** One stop of the Guided UI Tour (Layer 2). */
export type TourStep = {
  id: string;
  /** Region to spotlight; with a list, the first one on screen wins (fallbacks in order). */
  target: TutorialTargetId | TutorialTargetId[];
  title: string;
  body: string;
};

/** Resolves a target id to its visible element, or null (injected so helpers stay testable). */
export type TargetFinder = (id: TutorialTargetId) => HTMLElement | null;

export const TOUR_STEPS: TourStep[] = [
  {
    id: "map",
    target: TUTORIAL_TARGETS.map,
    title: "The galaxy",
    body:
      "This is the board. Drag to pan and scroll to zoom. Your fleet starts in your home system, and " +
      "Mecatol Rex sits in the center. Whenever the game needs a system or planet from you, valid " +
      "targets light up here. Click one to select it.",
  },
  {
    id: "phase",
    target: [TUTORIAL_TARGETS.coach, TUTORIAL_TARGETS.phasePanel],
    title: "What now?",
    body:
      'The phase panel shows the round, the current phase, and whose turn it is. Its "What now?" section ' +
      "tells you in one line what to do next. Check it whenever you are unsure.",
  },
  {
    id: "economy",
    target: [TUTORIAL_TARGETS.commandPools, TUTORIAL_TARGETS.economy],
    title: "Command tokens & economy",
    body:
      "Command tokens fuel your actions. Tactic tokens activate systems. Fleet tokens limit how many " +
      "non-fighter ships can share a system. Strategy tokens let you follow other players' strategy " +
      "cards. Next to them are your resources, influence, trade goods, and commodities.",
  },
  {
    id: "turn",
    target: TUTORIAL_TARGETS.turnControls,
    title: "Your turn",
    body:
      "On your turn, act from here: play your strategy card, take a component action, end your turn, or " +
      "pass when you have nothing left to do this round. To activate a system, click Activate system and pick it on the map.",
  },
  {
    id: "strategy",
    target: TUTORIAL_TARGETS.strategyCards,
    title: "Strategy cards",
    body:
      "In the strategy phase each player picks a strategy card, starting with the speaker. The number on " +
      "the card is its initiative: lower numbers act first in the action phase. Unpicked cards gain a " +
      "trade good each round.",
  },
  {
    id: "hand",
    target: TUTORIAL_TARGETS.hand,
    title: "Your hand",
    body:
      "Action cards, secret objectives, and promissory notes live here. To play an action card, drag it " +
      "from your hand onto the table. Only cards you can legally play right now can be picked up.",
  },
  {
    id: "toolbar",
    target: [TUTORIAL_TARGETS.mapLenses, TUTORIAL_TARGETS.mapToolbar],
    title: "Map lenses & log",
    body:
      "Lenses add overlays to the map: planet traits, technology skips, Space Cannon range, and " +
      "more. The event log lists everything that has happened, and the help buttons open the guide or " +
      "replay this tour.",
  },
  {
    id: "objectives",
    target: [TUTORIAL_TARGETS.objectives, TUTORIAL_TARGETS.boardHud],
    title: "Objectives & players",
    body:
      "Below the board you can see the victory point track, public objectives you can score in the status phase, " +
      "laws in play, and each player's area. The first player to reach the target score wins.",
  },
];

function targetsOf(step: TourStep): TutorialTargetId[] {
  return Array.isArray(step.target) ? step.target : [step.target];
}

/** The first visible element among the step's targets (fallbacks in order), or null. */
export function resolveStep(step: TourStep, find: TargetFinder): HTMLElement | null {
  for (const id of targetsOf(step)) {
    const el = find(id);
    if (el) return el;
  }
  return null;
}

/**
 * The next step index from `from` in direction `dir` (exclusive) whose target is on screen;
 * null when there is none before the end (or the start). Steps whose regions are all
 * unmounted (another phase, a mobile layout) are skipped.
 */
export function nextAvailableStep(
  steps: TourStep[],
  from: number,
  dir: 1 | -1,
  find: TargetFinder,
): number | null {
  for (let i = from + dir; i >= 0 && i < steps.length; i += dir) {
    if (resolveStep(steps[i], find)) return i;
  }
  return null;
}
