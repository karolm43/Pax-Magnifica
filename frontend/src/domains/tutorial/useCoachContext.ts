import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useStrategyCards } from "@/api/useBoardEditor";
import { useGameData } from "@/state/useGameContext";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { summarizeSelection } from "@/domains/map/components/UnitStack/selectionCapacity";
import { isPlanetAgenda } from "@/domains/agenda/AgendaMapPick";
import { useUnitHand } from "@/domains/map/unitHandStore";
import { asksPlayer, isTurnEndWindow } from "@/domains/game-shell/components/TurnControls/expeditionButton";
import type { PlayerData } from "@/entities/data/types";
import { useShownStatusStep } from "@/state/revealScreen";
import type { CoachContext } from "./coachHint";

function seated(players: PlayerData[]): PlayerData[] {
  return players.filter((p) => p.faction && p.faction !== "neutral" && p.discordId);
}

/**
 * The player AT THE SCREEN: on the network my seat (token); locally and in test mode (a host
 * without a seat controls every player) the player whose turn it is, if human, otherwise the
 * first human at the table (solo vs bots).
 */
function viewer(
  players: PlayerData[],
  turn: PlayerData | undefined,
  me: { network?: boolean; host?: boolean; player_id?: string | null } | undefined,
): PlayerData | undefined {
  // Test mode behaves like local play - otherwise the coach said "Watch the map" on the player's turn.
  const testMode = me?.network === true && me.host === true && !me.player_id;
  if (me?.network && !testMode) return players.find((p) => p.discordId === me.player_id);
  if (turn && turn.controlType !== "BOT") return turn;
  return players.find((p) => p.controlType !== "BOT");
}

/** Whether a ship with cargo space was picked up since the Move ships step began. */
function useCargoShipHeld(moving: boolean, players: PlayerData[] | undefined): boolean {
  const holding = useUnitHand(
    (s) =>
      s.hand !== null && s.hand.canTakeMore && summarizeSelection(s.hand.selection, players).capacity > 0,
  );
  const [held, setHeld] = useState(false);
  useEffect(() => {
    if (!moving) setHeld(false);
    else if (holding) setHeld(true);
  }, [moving, holding]);
  return held;
}

/**
 * Game state seen from the viewer's seat, reduced to what the tutorial needs ("What now?"
 * coach and milestone tips). Null while the game or its players are not loaded yet.
 */
export function useCoachContext(): CoachContext | null {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const gameData = useGameData();
  const { data: me } = useNetworkMe();
  const { data: cards } = useStrategyCards();
  const cargoShipHeld = useCargoShipHeld(
    gameState?.tacticalStep === "MOVEMENT",
    gameData?.playerData,
  );
  const statusStep = useShownStatusStep(gameState?.status?.step);
  // The open objective stays on this screen even when the table has moved on.
  const reading = statusStep === "READ_OBJECTIVE";
  if (!gameState) return null;
  const players = seated(gameData?.playerData ?? []);
  if (players.length === 0) return null;
  const turn = gameState.activeTurnPlayer
    ? players.find((p) => p.color === gameState.activeTurnPlayer)
    : undefined;
  const mine = viewer(players, turn, me);
  const myCards = (cards ?? []).filter((c) => mine && c.picked_by === mine.discordId);
  const window = gameState.pendingWindow;
  const myTurn = turn != null && mine != null && turn.color === mine.color;
  return {
    phase: reading ? "status.scoring" : (gameState.phase ?? "unknown"),
    setupPending: gameState.setup != null,
    winner: gameState.winnerId != null || gameState.phase === "finished",
    // PT-19 (T-0488): why the game ended, so the winner hint names the real reason.
    endReason: gameState.endReason ?? null,
    vpsToWin: gameData?.vpsToWin,
    round: gameData?.gameRound,
    maxRounds: gameState.maxRounds ?? null,
    turnName: turn ? getPlayerFactionDisplayName(turn) : null,
    myTurn,
    /** The player at the screen (`player_id`), for the parts of the tutorial that need it. */
    myId: mine?.discordId ?? null,
    turnIsBot: turn?.controlType === "BOT",
    // With two cards each (three or four players) the second pick is a pick like the first.
    myCardPicked: myCards.length > 0 && !(gameState.phase === "strategy" && myTurn),
    myCardPlayed: myCards.some((c) => c.exhausted),
    passed: mine?.passed === true,
    tookAction: mine?.tookActionThisTurn === true,
    activeSystem: gameState.activeSystem ?? null,
    tacticalStep: gameState.tacticalStep ?? null,
    // A battle between others is something to watch, not something to do.
    inCombat:
      gameState.activeCombat != null &&
      (mine == null || (gameState.activeCombat.participantColors ?? []).includes(mine.color)),
    windowOpen: window != null && !window.isComplete,
    myDecision: asksPlayer(window, mine?.discordId),
    turnEndWindowOpen: isTurnEndWindow(window),
    turnEndedEarly: mine?.turnEndedEarly === true,
    isSpeaker: mine != null && gameState.speaker === mine.color,
    canAdvancePhase: !reading && gameState.canAdvancePhase === true,
    cargoShipHeld,
    statusStep,
    agendaStep: gameState.agendaPhase?.step ?? null,
    agendaVoter:
      mine != null && gameState.agendaPhase?.currentVoter === mine.discordId,
    agendaVoted:
      mine != null &&
      (gameState.agendaPhase?.votes[mine.discordId] != null ||
        gameState.agendaPhase?.abstained.includes(mine.discordId) === true ||
        gameState.agendaPhase?.blocked.includes(mine.discordId) === true),
    agendaPlanetVote:
      gameState.agendaPhase != null &&
      (gameState.agendaPhase.step === "VOTE" || gameState.agendaPhase.step === "TIEBREAK") &&
      isPlanetAgenda(gameState.agendaPhase.kind),
  };
}
