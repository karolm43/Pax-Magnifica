/**
 * Tutorial target registry (Layer 1). Every HUD region the tour, the "Show me" pulse or a
 * milestone tip can point at carries a stable `data-tutorial-id` attribute with one of these ids.
 * Spread `tutorialTarget(id)` on the region's root element; resolve it with `findTutorialTarget`.
 */
export const TUTORIAL_TARGETS = {
  map: "map",
  phasePanel: "phase-panel",
  coach: "coach",
  economy: "economy",
  commandPools: "command-pools",
  turnControls: "turn-controls",
  strategyCards: "strategy-cards",
  tacticalAction: "tactical-action",
  hand: "hand",
  mapToolbar: "map-toolbar",
  mapLenses: "map-lenses",
  boardHud: "board-hud",
  objectives: "objectives",
  players: "players",
  secondaryDecision: "secondary-decision",
  battle: "battle",
  production: "production",
  ownField: "own-field",
  tacticPool: "tactic-pool",
  say: "say",
  seatBar: "seat-bar",
  search: "search",
  ownStrategyCard: "own-strategy-card",
  undo: "undo",
  hold: "hold",
  eventLog: "event-log",
  chronicle: "chronicle",
  sound: "sound",
  chat: "chat",
  mainTabs: "main-tabs",
  objectivesTab: "objectives-tab",
  generalTab: "general-tab",
  playersTab: "players-tab",
  factionSheet: "faction-sheet",
  playmatCards: "playmat-cards",
  advisor: "advisor",
  loreButton: "lore-button",
  settings: "settings",
  guide: "guide",
  bugReport: "bug-report",
} as const;

export type TutorialTargetId = (typeof TUTORIAL_TARGETS)[keyof typeof TUTORIAL_TARGETS];

export const TUTORIAL_ATTR = "data-tutorial-id";

/** Props to spread on a target's root element: `<div {...tutorialTarget("hand")}>`. */
export function tutorialTarget(id: TutorialTargetId): { "data-tutorial-id": TutorialTargetId } {
  return { [TUTORIAL_ATTR]: id } as { "data-tutorial-id": TutorialTargetId };
}

function isDrawn(node: HTMLElement): boolean {
  const rect = node.getBoundingClientRect();
  return rect.width > 0 && rect.height > 0;
}

/**
 * The mounted, visible element for a target, or null (unmounted, hidden, or zero-sized —
 * e.g. a desktop-only panel on mobile). A wrapper without a size of its own stands for the first
 * picture in it (the token piles on the map). Callers skip targets that resolve to null.
 */
export function findTutorialTarget(
  id: TutorialTargetId,
  root: ParentNode = document,
): HTMLElement | null {
  const nodes = root.querySelectorAll<HTMLElement>(`[${TUTORIAL_ATTR}="${id}"]`);
  for (const node of nodes) {
    if (isDrawn(node)) return node;
    const content = [...node.querySelectorAll<HTMLElement>("img")].find(isDrawn);
    if (content) return content;
  }
  return null;
}
