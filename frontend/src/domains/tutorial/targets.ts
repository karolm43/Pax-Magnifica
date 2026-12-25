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
  techTable: "tech-table",
  /** The menu button at the top right: it stands for what lies in the closed menu. */
  menu: "menu",
  objectivesTab: "objectives-tab",
  tableDecks: "table-decks",
  playersTab: "players-tab",
  factionSheet: "faction-sheet",
  playmatCards: "playmat-cards",
  advisor: "advisor",
  loreButton: "lore-button",
  settings: "settings",
  guide: "guide",
  bugReport: "bug-report",
  // The exact thing to press or to choose from.
  strategyCardChoice: "strategy-card-choice",
  activateSystem: "activate-system",
  pass: "pass",
  component: "component",
  transaction: "transaction",
  endTurn: "end-turn",
  reactions: "reactions",
  tacticalNext: "tactical-next",
  tacticalUndo: "tactical-undo",
  /** The cargo strip at the pointer while ships are held (free cargo space). */
  cargoStrip: "cargo-strip",
  invasionLand: "invasion-land",
  /** "Fight for <planet>" of a contested planet (ground combat not started yet). */
  invasionFight: "invasion-fight",
  productionUnits: "production-units",
  productionFunds: "production-funds",
  productionBuild: "production-build",
  productionFinish: "production-finish",
  secondaryAnswer: "secondary-answer",
  battleRoll: "battle-roll",
  battleAssign: "battle-assign",
  explorationDraw: "exploration-draw",
  explorationChoice: "exploration-choice",
  playableCard: "playable-card",
  handTabs: "hand-tabs",
  handObjectives: "hand-objectives",
  handNotes: "hand-notes",
  backToMap: "back-to-map",
  decision: "decision",
  /** The viewer's home system on the board (a concrete example for board steps). */
  ownSystem: "own-system",
  /** The "Yes, pass" button of the pass confirmation dialog. */
  passConfirm: "pass-confirm",
  /** Mecatol Rex on the board (the Custodians token gives the table the agenda phase). */
  mecatolRex: "mecatol-rex",
  // Status phase.
  statusPanel: "status-panel",
  statusObjectives: "status-objectives",
  /** A "Score +N" button of an objective the viewer may score now. */
  statusScore: "status-score",
  statusFinish: "status-finish",
  /** The speaker's "Reveal" button of the next public objective. */
  statusReveal: "status-reveal",
  /** "Continue" under the open card: each player closes it for themselves. */
  statusContinue: "status-continue",
  statusTokens: "status-tokens",
  statusConfirm: "status-confirm",
  // Agenda phase.
  agendaWindow: "agenda-window",
  agendaCard: "agenda-card",
  /** The speaker's button of the current step (reveal, resolve, next, end). */
  agendaAction: "agenda-action",
  agendaOutcomes: "agenda-outcomes",
  agendaPlanets: "agenda-planets",
  agendaCast: "agenda-cast",
  agendaAbstain: "agenda-abstain",
  agendaMapPick: "agenda-map-pick",
  agendaSeats: "agenda-seats",
  agendaLaws: "agenda-laws",
  agendaTrade: "agenda-trade",
  // The remaining first moments.
  /** A reaction or Sabotage window in the Decisions panel. */
  reactionWindow: "reaction-window",
  transactionTable: "transaction-table",
  /** The viewer's own side of that table ("Your things"). */
  transactionSide: "transaction-side",
  transactionReady: "transaction-ready",
  technology: "technology",
  technologyTree: "technology-tree",
  technologyResearch: "technology-research",
  forgeRelic: "forge-relic",
} as const;

export type TutorialTargetId = (typeof TUTORIAL_TARGETS)[keyof typeof TUTORIAL_TARGETS];

export const TUTORIAL_ATTR = "data-tutorial-id";

const inside = (id: TutorialTargetId, selector: string) => `[${TUTORIAL_ATTR}="${id}"] ${selector}`;

/** Targets that can be told from the marks their component has anyway. */
export const TARGET_SELECTORS: Partial<Record<TutorialTargetId, string>> = {
  "strategy-card-choice": inside("strategy-cards", '[role="list"][aria-label="Strategy cards"] button'),
  reactions: inside("turn-controls", 'button[aria-label^="Reaction settings"]'),
  "secondary-answer": inside("secondary-answer", "button"),
  "battle-roll": inside("battle", '[aria-label$=": combat roll"] button'),
  "playable-card": inside("hand", "[data-playable]"),
  "hand-tabs": inside("hand", '[role="tab"]'),
  "hand-objectives": inside("hand", '[data-hand-tab="secrets"]'),
  "hand-notes": inside("hand", '[data-hand-tab="notes"]'),
  "back-to-map": inside("seat-bar", "> button:first-child"),
  decision: "[data-decision-zone]:not([data-collapsed])",
};

/** Props to spread on a target's root element: `<div {...tutorialTarget("hand")}>`. */
export function tutorialTarget(id: TutorialTargetId): { "data-tutorial-id": TutorialTargetId } {
  return { [TUTORIAL_ATTR]: id } as { "data-tutorial-id": TutorialTargetId };
}

function isDrawn(node: HTMLElement): boolean {
  const rect = node.getBoundingClientRect();
  return rect.width > 0 && rect.height > 0;
}

/**
 * Every mounted, visible element for a target: one for most, several for "the cards you can play".
 * Empty when it is unmounted, hidden or zero-sized (a desktop-only panel on mobile). A wrapper
 * without a size of its own stands for the first picture in it (the token piles on the map).
 */
export function findTutorialTargets(
  id: TutorialTargetId,
  root: ParentNode = document,
): HTMLElement[] {
  const selector = TARGET_SELECTORS[id] ?? `[${TUTORIAL_ATTR}="${id}"]`;
  return [...root.querySelectorAll<HTMLElement>(selector)].flatMap((node) => {
    if (isDrawn(node)) return [node];
    return [...node.querySelectorAll<HTMLElement>("img")].find(isDrawn) ?? [];
  });
}

/** The first of them, or null. Callers skip targets that resolve to null. */
export function findTutorialTarget(
  id: TutorialTargetId,
  root: ParentNode = document,
): HTMLElement | null {
  return findTutorialTargets(id, root)[0] ?? null;
}
