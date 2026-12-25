/**
 * Live guides ("First time") - pure data and the world they read (Layer 3).
 *
 * A guide is one moment of the game (a Strategy Card pick, a tactical action, a battle...)
 * with two to eight short steps. Every step says where to look and, where the game or the
 * screen can tell, when it is done. The engine (`engine.ts`) is pure; the world is built
 * once by `useGuideWorld` from data that is already on the client.
 */
import type { TutorialTargetId } from "../targets";

/** One place a step can point at: a HUD region, or a system / planet on the board. */
export type GuideTarget =
  | { kind: "region"; id: TutorialTargetId }
  | { kind: "system"; id: string }
  | { kind: "planet"; id: string };

/** Shorthand for the three kinds of target, used by the guide data files. */
export const region = (id: TutorialTargetId): GuideTarget => ({ kind: "region", id });
export const system = (id: string): GuideTarget => ({ kind: "system", id });
export const planet = (id: string): GuideTarget => ({ kind: "planet", id });

/** The places the board waits for; without a pick what the step points at otherwise. */
export const pickOr = (world: GuideWorld, ...others: TutorialTargetId[]): GuideTarget[] =>
  world.pick && !world.pick.selected
    ? [...world.pick.systems.map(system), ...world.pick.planets.map(planet)]
    : others.map(region);

/** The guide ids. The old milestone tips used the same ids, so `localStorage` still reads. */
export type GuideId =
  | "strategy-pick"
  | "tactical-activation"
  | "strategic-action"
  | "secondary"
  | "board-choice"
  | "combat"
  | "invasion"
  | "production"
  | "exploration"
  | "action-card"
  | "passing"
  | "status"
  | "agenda"
  | "transaction"
  | "reactions"
  | "hold"
  | "technology"
  | "leaders"
  | "relic";

/**
 * The game and the screen, seen from the player at this browser. Built by `useGuideWorld`;
 * guides never read the DOM or the network themselves.
 */
export type GuideWorld = {
  /** Game phase (`strategy`, `action`, `status.scoring`, `agenda.voting`, ...). */
  phase: string;
  setupPending: boolean;
  winner: boolean;
  myTurn: boolean;
  /** The viewer has a Strategy Card this round. */
  myCardPicked: boolean;
  /** The viewer has played (exhausted) their Strategy Card this round. */
  myCardPlayed: boolean;
  passed: boolean;
  tookAction: boolean;
  activeSystem: string | null;
  tacticalStep: string | null;
  inCombat: boolean;
  /** Round of the running battle (1 at the start). */
  combatRound: number;
  windowOpen: boolean;
  /** The open window waits for the viewer. */
  myDecision: boolean;
  /** A multi-step Strategy Card primary is being resolved. */
  pendingStrategy: boolean;
  /** A ship with cargo space is held right now. */
  canCargo: boolean;
  /** Such a ship was held at some point in this Move ships step. */
  cargoHeld: boolean;
  /** A movement box is open or a leg is staged. */
  moving: boolean;
  /** A tactical move was already sent in this action. */
  moved: boolean;
  /** Ground forces staged in the invasion panel (its `data-tour-landing`). */
  landing: number;
  /** `BOMBARDMENT` | `COMMIT` | `GROUND_COMBAT` | `ESTABLISH`, or null outside an invasion. */
  invasionPhase: string | null;
  /** Units in the production cart (its `data-tour-cart`). */
  productionCart: number;
  /** The cart was filled and emptied again in this production step (built or cleared). */
  productionBuilt: boolean;
  /** An exploration of the viewer's own still waits for a planet, a revealed card or a
   *  frontier token (the Done click alone is not the moment). */
  exploring: boolean;
  /** A playable action card is in the viewer's hand right now. */
  actionCardPlayable: boolean;
  /** The viewer played an action card in this turn (latched until the turn ends). */
  actionCardPlayed: boolean;
  /** The viewer rested the pointer (or the focus) on a Strategy Card of the table. */
  cardRead: boolean;
  /** The viewer chose to follow: the question is answered, its choices are open. */
  following: boolean;
  /** Tokens left in the viewer's tactic pool. */
  tacticTokens: number;
  /** Systems with ships that can reach the active system. */
  sources: string[];
  /** Watched regions on screen now (`domSignals.ts`). */
  screen: TutorialTargetId[];
  /** The pick the map is holding for the viewer; null when none. */
  pick: { systems: string[]; planets: string[]; selected: boolean } | null;
  // ── Status phase (RULES.md 41) ────────────────────────────────────────────
  /** `SCORE_OBJECTIVES` | `REVEAL_OBJECTIVE` | `REDISTRIBUTE` | `COMPLETE`; null outside the phase.
   *  `READ_OBJECTIVE` = this screen still shows the open card (`useShownStatusStep`). */
  statusStep: string | null;
  /** The viewer finished their own scoring turn ("Done scoring"/"Score nothing"). */
  statusScored: boolean;
  /** At least one objective can be scored by the viewer right now. */
  statusScoreable: boolean;
  /** The viewer confirmed their command-token pools. */
  statusTokensDone: boolean;
  // ── Agenda phase (RULES.md 51) ────────────────────────────────────────────
  /** `REVEAL` | `VOTE` | `TIEBREAK` | `COUNTED` | `RESOLVED` | `COMPLETE`; null outside. */
  agendaStep: string | null;
  /** The viewer is the player voting right now. */
  agendaVoter: boolean;
  /** The viewer's vote is in (cast, abstained or blocked). */
  agendaVoted: boolean;
  /** The outcome is a planet, chosen on the board ("Elect Planet"). */
  agendaPlanetVote: boolean;
  /** Planets that can be picked for the outcome right now. */
  agendaPickPlanets: string[];
  /** The voter has chosen an outcome (on the podium or on the map). */
  agendaOutcomeChosen: boolean;
  /** How many planets the voter has picked to pay for the votes. */
  agendaPlanetsPicked: number;
  /** Ready planets the current voter can exhaust (0: nothing to pick). */
  agendaVotePlanets: number;
  // ── The other first moments ───────────────────────────────────────────────
  /** A reaction window waits for the viewer (they may still pass or play). */
  reactionWindow: boolean;
  /** A trade table with the viewer is open: the partner, or null. */
  transactionPartner: string | null;
  /** One side has put something on that table. */
  transactionGiven: boolean;
  /** The viewer pressed Ready at that table. */
  transactionReady: boolean;
  /** A technology is offered to the viewer and waits for their answer. */
  researchOffer: boolean;
  /** The viewer's multi-step Strategy Card primary is at its research step. */
  pendingResearch: boolean;
  /** One of the viewer's leaders just unlocked in this phase. */
  leaderUnlocked: boolean;
  /** The viewer gained relic fragments in this phase. */
  fragmentGained: boolean;
  /** A missed moment: cards the viewer can still play by going back (Hold). */
  holdCards: number;
  /** The Hold window was opened. */
  holdOpened: boolean;
};

/** Nothing is happening: every guide is inactive against this world. */
export const EMPTY_GUIDE_WORLD: GuideWorld = {
  phase: "unknown",
  setupPending: true,
  winner: false,
  myTurn: false,
  myCardPicked: false,
  myCardPlayed: false,
  passed: false,
  tookAction: false,
  activeSystem: null,
  tacticalStep: null,
  inCombat: false,
  combatRound: 0,
  windowOpen: false,
  myDecision: false,
  pendingStrategy: false,
  canCargo: false,
  cargoHeld: false,
  moving: false,
  moved: false,
  landing: 0,
  invasionPhase: null,
  productionCart: 0,
  productionBuilt: false,
  exploring: false,
  actionCardPlayable: false,
  actionCardPlayed: false,
  cardRead: false,
  following: false,
  tacticTokens: 0,
  sources: [],
  screen: [],
  pick: null,
  statusStep: null,
  statusScored: false,
  statusScoreable: false,
  statusTokensDone: false,
  agendaStep: null,
  agendaVoter: false,
  agendaVoted: false,
  agendaPlanetVote: false,
  agendaPickPlanets: [],
  agendaOutcomeChosen: false,
  agendaPlanetsPicked: 0,
  agendaVotePlanets: 0,
  reactionWindow: false,
  transactionPartner: null,
  transactionGiven: false,
  transactionReady: false,
  researchOffer: false,
  pendingResearch: false,
  leaderUnlocked: false,
  fragmentGained: false,
  holdCards: 0,
  holdOpened: false,
};

/** One stop of a live guide. */
export type GuideStep = {
  /** One short sentence (English, no card numbers). */
  text: string;
  /**
   * The same in a few words, for the callout folded to one line. It has to name the click:
   * the folded line keeps the callout small beside a window, so about 30 characters fit.
   */
  short?: string;
  /** Where the step points; resolved fresh, so a pick can light several planets. */
  targets: (world: GuideWorld) => GuideTarget[];
  /** The step only exists now (e.g. cargo needs a ship with room). */
  when?: (world: GuideWorld) => boolean;
  /** The player did it, judged on the real game or screen state. */
  done?: (world: GuideWorld) => boolean;
};

export type Guide = {
  id: GuideId;
  title: string;
  /** Higher = more urgent: when two moments overlap, the one that blocks play wins. */
  priority: number;
  /** Its windows open over any page. Every other guide belongs to the map and waits there. */
  anyPage?: true;
  /** The moment this guide explains is happening now. */
  active: (world: GuideWorld) => boolean;
  steps: GuideStep[];
};
