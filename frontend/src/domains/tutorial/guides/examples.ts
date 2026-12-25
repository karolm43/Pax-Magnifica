/**
 * Example worlds for the tests: one short game sequence per guide, from the moment it opens
 * to the step that finishes it. Not used by the app - the real world comes from
 * `useGuideWorld`.
 */
import { EMPTY_GUIDE_WORLD, type GuideId, type GuideWorld } from "./types";

const world = (patch: Partial<GuideWorld>): GuideWorld => ({ ...EMPTY_GUIDE_WORLD, ...patch });

/** The action phase of the viewer's own turn, card in hand, nothing done yet. */
const ACTION = world({
  phase: "action",
  setupPending: false,
  myTurn: true,
  myCardPicked: true,
});

export const GUIDE_EXAMPLES: Record<GuideId, GuideWorld[]> = {
  "strategy-pick": [
    world({ phase: "strategy", setupPending: false, myTurn: true }),
    world({ phase: "strategy", setupPending: false, myTurn: true, cardRead: true }),
    world({ phase: "strategy", setupPending: false, myTurn: true, myCardPicked: true }),
  ],
  "tactical-activation": [
    { ...ACTION },
    world({ ...ACTION, activeSystem: "26", tacticalStep: "ACTIVATION" }),
    world({ ...ACTION, activeSystem: "26", tacticalStep: "MOVEMENT", moving: true }),
    world({
      ...ACTION,
      activeSystem: "26",
      tacticalStep: "MOVEMENT",
      moving: true,
      canCargo: true,
      cargoHeld: true,
    }),
    world({ ...ACTION, activeSystem: "26", tacticalStep: "MOVEMENT", moved: true }),
    world({ ...ACTION, activeSystem: "26", tacticalStep: "PRODUCTION", moved: true }),
  ],
  "strategic-action": [
    { ...ACTION },
    world({ ...ACTION, myCardPlayed: true, pendingStrategy: true }),
    world({ ...ACTION, myCardPlayed: true, tookAction: true }),
    // The others answer the secondary: a window on screen while the viewer waits to end the turn.
    world({ ...ACTION, myCardPlayed: true, tookAction: true, windowOpen: true }),
    world({ ...ACTION, myCardPlayed: true, myTurn: false }),
  ],
  secondary: [
    world({ ...ACTION, windowOpen: true, myDecision: true, screen: ["secondary-answer"] }),
    world({ ...ACTION, windowOpen: true, myDecision: true, following: true }),
    world({ ...ACTION, windowOpen: true, myDecision: false }),
  ],
  "board-choice": [
    world({ ...ACTION, pick: { systems: ["26"], planets: ["p1"], selected: false } }),
    world({ ...ACTION, pick: { systems: ["26"], planets: ["p1"], selected: true } }),
    world({ ...ACTION, setupPending: false }),
  ],
  combat: [
    world({ ...ACTION, inCombat: true, combatRound: 1 }),
    world({ ...ACTION, inCombat: true, combatRound: 1, screen: ["battle-assign"] }),
    world({ ...ACTION, inCombat: true, combatRound: 2, screen: ["battle-roll"] }),
    world({ ...ACTION, inCombat: false, combatRound: 2 }),
  ],
  invasion: [
    world({ ...ACTION, tacticalStep: "INVASION", invasionPhase: "COMMIT" }),
    world({ ...ACTION, tacticalStep: "INVASION", invasionPhase: "COMMIT", landing: 2 }),
    world({
      ...ACTION,
      tacticalStep: "INVASION",
      invasionPhase: "GROUND_COMBAT",
      landing: 2,
    }),
    world({ ...ACTION, tacticalStep: "INVASION", invasionPhase: "ESTABLISH", landing: 0 }),
  ],
  production: [
    world({ ...ACTION, tacticalStep: "PRODUCTION" }),
    world({ ...ACTION, tacticalStep: "PRODUCTION", productionCart: 3 }),
    world({ ...ACTION, tacticalStep: "PRODUCTION", productionBuilt: true }),
    world({ ...ACTION, setupPending: false }),
  ],
  exploration: [
    world({ ...ACTION, exploring: true }),
    world({ ...ACTION, exploring: true, screen: ["exploration-choice"] }),
    world({ ...ACTION, exploring: false }),
  ],
  "action-card": [
    world({ ...ACTION, actionCardPlayable: true }),
    world({ ...ACTION, actionCardPlayed: true }),
    world({ ...ACTION, actionCardPlayed: true, tookAction: true }),
    world({ ...ACTION, actionCardPlayed: true, myTurn: false }),
  ],
  passing: [
    world({ ...ACTION, myCardPlayed: true, tacticTokens: 0 }),
    world({ ...ACTION, myCardPlayed: true, tacticTokens: 0, passed: true }),
    world({ ...ACTION, myCardPlayed: true, tacticTokens: 0, passed: true, myTurn: false }),
  ],
  status: [
    world({ phase: "status.scoring", setupPending: false, statusStep: "SCORE_OBJECTIVES", myTurn: true, statusScoreable: true }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "SCORE_OBJECTIVES", myTurn: false }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "SCORE_OBJECTIVES", myTurn: false, statusScored: true }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "REVEAL_OBJECTIVE", myTurn: true }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "REVEAL_OBJECTIVE", myTurn: false }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "READ_OBJECTIVE" }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "REDISTRIBUTE" }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "REDISTRIBUTE", statusTokensDone: true }),
    world({ phase: "status.scoring", setupPending: false, statusStep: "COMPLETE" }),
    world({ phase: "strategy", setupPending: false }),
  ],
  agenda: [
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "REVEAL" }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2 }),
    // "Elect Planet": the outcome is a planet, chosen only on the board.
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "VOTE", agendaVoter: true, agendaPlanetVote: true, agendaPickPlanets: ["jord"] }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2, agendaOutcomeChosen: true }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2, agendaOutcomeChosen: true, agendaPlanetsPicked: 2 }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "VOTE" }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "TIEBREAK" }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "COUNTED" }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "RESOLVED" }),
    world({ phase: "agenda.voting", setupPending: false, agendaStep: "COMPLETE" }),
    world({ phase: "strategy", setupPending: false }),
  ],
  transaction: [
    world({ ...ACTION, setupPending: false, transactionPartner: "p2" }),
    world({ ...ACTION, setupPending: false, transactionPartner: "p2", transactionGiven: true }),
    world({ ...ACTION, setupPending: false, transactionPartner: "p2", transactionGiven: true, transactionReady: true }),
    world({ ...ACTION, setupPending: false }),
  ],
  reactions: [world({ ...ACTION, setupPending: false, reactionWindow: true }), world({ ...ACTION, setupPending: false })],
  hold: [
    world({ ...ACTION, setupPending: false, holdCards: 2 }),
    world({ ...ACTION, setupPending: false, holdCards: 2, holdOpened: true }),
    world({ ...ACTION, setupPending: false }),
  ],
  technology: [
    world({ ...ACTION, setupPending: false, researchOffer: true }),
    world({ ...ACTION, setupPending: false, pendingResearch: true }),
    world({ ...ACTION, setupPending: false }),
  ],
  leaders: [world({ ...ACTION, setupPending: false, leaderUnlocked: true }), world({ ...ACTION, setupPending: false })],
  relic: [world({ ...ACTION, setupPending: false, fragmentGained: true }), world({ ...ACTION, setupPending: false })],
};


