/**
 * The world the live guides read, built once from data already on the client: the coach
 * context (game state seen from the viewer's seat), a few extra document fields, the map
 * pick / movement stores and the two screen attributes. No new requests (the exploration
 * view is the query the exploration window already fetches).
 */
import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { useGameState } from "@/api/useGameState";
import { useActionCardPlayability, useHoldCandidates } from "@/api/useActionCard";
import { useOffers } from "@/api/useOffers";
import { DEFAULT_GAME_ID } from "@/config";
import { isPlanetAgenda, pickablePlanets } from "@/domains/agenda/AgendaMapPick";
import { useExploration } from "@/domains/exploration/useExploration";
import { summarizeSelection } from "@/domains/map/components/UnitStack/selectionCapacity";
import { useUnitHand } from "@/domains/map/unitHandStore";
import { useGameData } from "@/state/useGameContext";
import { useAppStore } from "@/state/appStore";
import { useShownStatusStep } from "@/state/revealScreen";
import { useTutorialStore } from "../tutorialStore";
import { useCoachContext } from "../useCoachContext";
import { TUTORIAL_TARGETS, findTutorialTargets } from "../targets";
import { useDomSignals } from "../domSignals";
import { EMPTY_GUIDE_WORLD, type GuideWorld } from "./types";

export { EMPTY_GUIDE_WORLD };

/** Units of one faction standing on the board: in space and on planets, from the game document. */
export function unitsOnBoard(
  tiles:
    | Record<
        string,
        {
          unitsByFaction?: { [faction: string]: { entityType: string; count: number }[] };
          planets?: {
            [planet: string]: {
              unitsByFaction?: { [faction: string]: { entityType: string; count: number }[] };
            };
          };
        }
      >
    | undefined,
  faction: string | undefined,
): number {
  if (!tiles || !faction) return 0;
  const count = (
    byFaction?: { [name: string]: { entityType: string; count: number }[] },
  ): number =>
    (byFaction?.[faction] ?? []).reduce(
      (total, entity) => total + (entity.entityType === "unit" ? entity.count : 0),
      0,
    );
  let total = 0;
  for (const tile of Object.values(tiles)) {
    total += count(tile.unitsByFaction);
    for (const planet of Object.values(tile.planets ?? {})) total += count(planet.unitsByFaction);
  }
  return total;
}

/** What production really did; the cart only says what the player is about to ask for. */
export type ProductionTrack = { units: number | null; built: boolean };

export const NO_PRODUCTION: ProductionTrack = { units: null, built: false };

/**
 * Production is done when the game document shows MORE of the player's units than when the
 * step began - a build. Emptying the cart by hand (Clear) changes no unit on the board.
 */
export function trackProduction(
  track: ProductionTrack,
  inProductionStep: boolean,
  units: number | null,
): ProductionTrack {
  if (!inProductionStep) return track.built || track.units !== null ? NO_PRODUCTION : track;
  if (units === null || track.built) return track;
  if (track.units === null) return { units, built: false };
  return units > track.units ? { units: track.units, built: true } : track;
}

/** Whether the player has read a card of the Strategy Card table since it lies there for them. */
function useCardRead(picking: boolean): boolean {
  const [read, setRead] = useState(false);
  useEffect(() => {
    if (!picking) {
      setRead(false);
      return;
    }
    // A click opens the card's text.
    const onClick = (event: Event) => {
      const card = event.target instanceof Element ? event.target.closest("button") : null;
      if (card && findTutorialTargets(TUTORIAL_TARGETS.strategyCardChoice).includes(card)) setRead(true);
    };
    window.addEventListener("click", onClick, true);
    return () => window.removeEventListener("click", onClick, true);
  }, [picking]);
  return read;
}

/** Whether the follow question was on screen and was answered while the decision is still mine. */
function useFollowing(myDecision: boolean, asked: boolean): boolean {
  const [following, setFollowing] = useState(false);
  const wasAsked = useRef(false);
  useEffect(() => {
    if (!myDecision || asked) setFollowing(false);
    else if (wasAsked.current) setFollowing(true);
    wasAsked.current = myDecision && (asked || wasAsked.current);
  }, [myDecision, asked]);
  return following;
}

/**
 * A moment that has no window of its own (a leader unlocking, fragments arriving): true from the
 * moment a number grows until the phase changes. Closing the guide marks it seen for good.
 */
function useGrew(count: number, scope: string): boolean {
  const [grew, setGrew] = useState(false);
  const previous = useRef<number | null>(null);
  const scopeNow = useRef(scope);
  useEffect(() => {
    if (scopeNow.current !== scope) {
      scopeNow.current = scope;
      previous.current = count;
      setGrew(false);
      return;
    }
    if (previous.current !== null && count > previous.current) setGrew(true);
    previous.current = count;
  }, [count, scope]);
  return grew;
}

/** Live guide world for the card and the engine. */
export function useGuideWorld(): GuideWorld {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const coach = useCoachContext();
  const { data: gameState } = useGameState(gameId);
  const gameData = useGameData();
  const players = gameData?.playerData ?? [];
  const dom = useDomSignals();

  const turnColor = gameState?.activeTurnPlayer ?? gameState?.activePlayer;
  const activeSeat = players.find((player) => player.color === turnColor);
  const myTurn = coach?.myTurn === true;
  // The guide waits for the viewer's own exploration and ends once nothing waits (no queued
  // planet, no revealed card, no frontier token), not only when the window closes after Done.
  const explorationOpen = gameState?.activeExploration != null;
  const { data: explorationView } = useExploration(gameId, explorationOpen);
  const { data: playable } = useActionCardPlayability(
    myTurn ? (activeSeat?.discordId ?? null) : null,
    myTurn,
  );
  const holding = useUnitHand(
    (state) =>
      state.hand !== null &&
      state.hand.canTakeMore &&
      summarizeSelection(state.hand.selection, players).capacity > 0,
  );
  const pick = useAppStore((state) => state.mapPick);
  const sources = useAppStore((state) => state.moveRangeSources);
  const cardRead = useCardRead(coach?.phase === "strategy" && myTurn);
  const following = useFollowing(
    coach?.myDecision === true,
    dom.screen.includes(TUTORIAL_TARGETS.secondaryAnswer),
  );
  const moving = useAppStore((state) => state.moveDraft != null || state.movePlan.length > 0);

  // The viewer's own seat, by `player_id` (the coach already picked one: my seat, the turn or the
  // first human in solo). Only used to judge what is theirs.
  const myId = coach?.myId ?? null;
  const me = players.find((player) => player.discordId === myId);
  // The exploration view names its explorer by identity key (faction when unique, else
  // player_id): the guide is only the viewer's own exploration, never another seat's or a
  // bot's, and not a view that is still loading or failed.
  const exploring =
    explorationView?.done === false &&
    myId != null &&
    (explorationView.player === myId ||
      (me?.faction != null && explorationView.player === me.faction));
  const status = gameState?.status ?? null;
  const statusStep = useShownStatusStep(status?.step);
  const agenda = gameState?.agendaPhase ?? null;
  const offers = useOffers((gameState?.pendingOffers ?? []).length > 0);
  // The Hold list is the normal interface's own query (same key): ask only while the guide can
  // still use it - tips on and the guide not seen.
  const tipsDisabled = useTutorialStore((state) => state.tipsDisabled);
  const holdSeen = useTutorialStore((state) => state.seenTips.includes("hold"));
  const hold = useHoldCandidates(myId, myId != null && !tipsDisabled && !holdSeen);
  const leaderUnlocked = useGrew(
    (me?.leaders ?? []).filter((leader) => !leader.locked && !leader.purged).length,
    coach?.phase ?? "unknown",
  );
  const fragmentGained = useGrew(me?.fragments?.length ?? 0, coach?.phase ?? "unknown");
  // A table with the viewer where the trade has not happened yet; `transactedWith` is by colour.
  const table = (gameState?.transactionTables ?? []).find(
    (row) =>
      (row.opener === myId || row.partner === myId) &&
      !(me?.transactedWith ?? []).includes(
        row.opener === myId
          ? (players.find((player) => player.discordId === row.partner)?.color ?? "")
          : (players.find((player) => player.discordId === row.opener)?.color ?? ""),
      ),
  );
  const partnerId = table ? (table.opener === myId ? table.partner : table.opener) : null;
  const votes = agenda?.votes ?? {};
  const agendaVoted =
    myId != null &&
    (votes[myId] != null ||
      agenda?.abstained.includes(myId) === true ||
      agenda?.blocked.includes(myId) === true);
  // Only a voter who can still answer gets the reaction guide (the Decisions panel asks the same players).
  const canReact =
    myId != null &&
    ((gameState?.reactionPause != null &&
      gameState.reactionPause.eligible.includes(myId) &&
      !gameState.reactionPause.passed.includes(myId)) ||
      (gameState?.heldPlay != null &&
        gameState.heldPlay.eligible.includes(myId) &&
        !gameState.heldPlay.passed.includes(myId)));
  const voter = myId != null ? agenda?.voters[myId] : undefined;
  const agendaVotePlanets = voter ? voter.planets.filter((planet) => !planet.exhausted).length : 0;
  const scoredPublic = myId != null && (status?.scoredPublic.includes(myId) ?? false);
  const scoredSecret = myId != null && (status?.scoredSecret.includes(myId) ?? false);
  const statusScoreable =
    myId != null &&
    ((status?.plotOptions?.[myId] ?? []).some((option) => option.ready) ||
      (!scoredPublic &&
        (status?.publicOptions[myId] ?? []).some((option) => option.ready)) ||
      (!scoredSecret && (status?.secretOptions[myId] ?? []).some((option) => option.ready)));
  const holdCards = (hold.data?.steps ?? [])
    .filter((step) => step.stepsBack >= 1)
    .reduce((count, step) => count + step.cards.length, 0);

  // Built = the game document shows more of the viewer's units than when the step began.
  // The cart is only the order: emptying it by hand builds nothing.
  const productionStep = gameState?.tacticalStep === "PRODUCTION";
  const [production, setProduction] = useState<ProductionTrack>(NO_PRODUCTION);
  const units = gameData && activeSeat?.faction
    ? unitsOnBoard(gameData.tiles, activeSeat.faction)
    : null;
  useEffect(() => {
    setProduction((track) => trackProduction(track, productionStep, units));
  }, [productionStep, units]);

  // Played = a playable card was in hand and the hand has one card less, until the turn ends.
  const actionCardPlayable = Object.values(playable ?? {}).some(
    (card) => card.playable && !card.reaction,
  );
  const cardsInHand = activeSeat?.acCount ?? 0;
  const [actionCardPlayed, setActionCardPlayed] = useState(false);
  const handWithPlayable = useRef<number | null>(null);
  useEffect(() => {
    if (!myTurn) {
      handWithPlayable.current = null;
      setActionCardPlayed(false);
      return;
    }
    if (handWithPlayable.current !== null && cardsInHand < handWithPlayable.current) {
      setActionCardPlayed(true);
      handWithPlayable.current = null;
    } else if (actionCardPlayable) handWithPlayable.current = cardsInHand;
  }, [myTurn, actionCardPlayable, cardsInHand]);

  if (!coach) return EMPTY_GUIDE_WORLD;

  return {
    phase: coach.phase,
    setupPending: coach.setupPending,
    winner: coach.winner,
    myTurn: coach.myTurn,
    myCardPicked: coach.myCardPicked,
    myCardPlayed: coach.myCardPlayed,
    passed: coach.passed,
    tookAction: coach.tookAction,
    activeSystem: coach.activeSystem,
    tacticalStep: coach.tacticalStep,
    inCombat: coach.inCombat,
    combatRound: gameState?.activeCombat?.round ?? 0,
    windowOpen: coach.windowOpen,
    myDecision: coach.myDecision,
    pendingStrategy: gameState?.pendingStrategy != null,
    canCargo: holding,
    cargoHeld: coach.cargoShipHeld,
    moving,
    moved: gameState?.tacticalMoved === true,
    landing: dom.landing,
    invasionPhase: gameState?.activeInvasion?.phase ?? null,
    productionCart: dom.productionCart,
    productionBuilt: production.built,
    // Another player's exploration is not the viewer's moment.
    exploring,
    actionCardPlayable,
    actionCardPlayed,
    cardRead,
    following,
    tacticTokens: myTurn ? (activeSeat?.tacticalCC ?? 0) : 0,
    sources: [...sources],
    screen: dom.screen,
    pick: pick
      ? { systems: pick.systems, planets: pick.planets, selected: pick.selected != null }
      : null,
    statusStep,
    statusScored: scoredPublic || scoredSecret,
    statusScoreable,
    statusTokensDone: myId != null && (status?.done.includes(myId) ?? false),
    agendaStep: agenda?.step ?? null,
    agendaVoter: myId != null && agenda?.currentVoter === myId,
    agendaVoted,
    agendaPlanetVote:
      agenda != null &&
      (agenda.step === "VOTE" || agenda.step === "TIEBREAK") &&
      isPlanetAgenda(agenda.kind),
    agendaPickPlanets: agenda && isPlanetAgenda(agenda.kind) ? pickablePlanets(agenda) : [],
    agendaOutcomeChosen: dom.outcomeChosen,
    agendaPlanetsPicked: dom.planetsPicked,
    agendaVotePlanets,
    reactionWindow: canReact,
    transactionPartner: partnerId,
    transactionGiven: dom.tradeGiven,
    transactionReady: partnerId != null && (table?.ready.includes(myId ?? "") ?? false),
    researchOffer:
      (offers.data ?? []).some(
        (offer) =>
          offer.player_id === myId && offer.inputs.some((input) => input.kind === "research"),
      ),
    pendingResearch:
      myId != null &&
      gameState?.pendingStrategy?.ownerId === myId &&
      gameState.pendingStrategy.initiative === 7 &&
      gameState.pendingStrategy.step.startsWith("research"),
    leaderUnlocked,
    fragmentGained,
    holdCards,
    holdOpened: dom.holdOpen,
  };
}
