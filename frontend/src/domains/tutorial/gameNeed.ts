/**
 * When the game needs the player at this browser (Layer 2).
 *
 * `gameNeed` is pure: the web-data document, the viewer and the open windows in, one stable
 * key out. A new pick, turn, window, battle or wait reason changes the key, so a running
 * tour can tell "the same thing still asks" from "the game moved on". The tutorial never
 * performs a game action; it only steps aside.
 */
import { useParams } from "react-router-dom";
import { usePlayerData } from "@/api/usePlayerData";
import { useGameState } from "@/api/useGameState";
import { useStrategyCards } from "@/api/useBoardEditor";
import { DEFAULT_GAME_ID } from "@/config";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import type {
  GameState,
  PlayerData,
  WaitReason,
} from "@/entities/data/types";
import { useDomSignals, type OpenWindow } from "./domSignals";

export type GameNeed = {
  /** Changes whenever a new thing asks for the player. */
  key: string;
  /** A turn to take (the tour may still run) or a decision that blocks the screen. */
  kind: "turn" | "decision";
};

/** The parts of the game document the gate reads. */
export type NeedDocument = {
  gameState?: GameState | null;
  playerData?: PlayerData[];
  /** `useStrategyCards()`: the picked_by field of the Strategy Card table. */
  strategyCards?: { picked_by?: string | null }[];
  waitReasons?: WaitReason[];
};

export type NeedViewer = {
  /** The seat this browser plays (network token); null in local play. */
  playerId: string | null;
  /** Every non-bot seat belongs to this browser (local play, host test mode). */
  controlAll: boolean;
  /** The viewer already passed the running reaction window. */
  passed: boolean;
};

/** Wait reasons that ask for a turn, not for an answer inside a window. */
const TURN_CODES = new Set(["turn", "score", "redistribute"]);

/** Seats the viewer at this browser plays: their own, or every human seat locally. */
export function viewerSeats(doc: NeedDocument, viewer: NeedViewer): PlayerData[] {
  const players = (doc.playerData ?? []).filter(
    (player) => player.faction && player.faction !== "neutral" && player.discordId,
  );
  if (viewer.controlAll) return players.filter((player) => player.controlType !== "BOT");
  return players.filter((player) => player.discordId === viewer.playerId);
}

function ownPicks(doc: NeedDocument, seats: PlayerData[]): number {
  const ids = new Set(seats.map((player) => player.discordId));
  return (doc.strategyCards ?? []).filter(
    (card) => card.picked_by != null && ids.has(card.picked_by),
  ).length;
}

/** A turn / window / battle identity, so that a new one is a new key. */
function stateKey(state: GameState): string {
  const turn = [
    "t",
    state.activeTurnPlayer ?? state.activePlayer ?? "",
    state.activeSystem ?? "",
    state.tacticalStep ?? "",
  ].join(":");
  const window = state.pendingWindow
    ? `w:${state.pendingWindow.windowType}:${state.pendingWindow.cursor}:${
        state.pendingWindow.currentResponderId ?? ""
      }`
    : "";
  const combat = state.activeCombat
    ? `c:${state.activeCombat.system ?? ""}:${state.activeCombat.round ?? ""}:${
        state.activeCombat.unitHolder ?? ""
      }`
    : "";
  return [turn, window, combat].filter(Boolean).join("|");
}

/**
 * What the game asks of the viewer now, or null. A window on screen wins (it blocks the
 * board); then the blocking wait reasons; then the viewer's own Strategy Card pick.
 */
export function gameNeed(
  doc: NeedDocument,
  viewer: NeedViewer,
  windows: readonly OpenWindow[],
): GameNeed | null {
  const state = doc.gameState;
  if (!state) return null;
  if (state.winnerId != null || state.phase === "finished") return null;
  const seats = viewerSeats(doc, viewer);
  if (seats.length === 0) return null;

  if (windows.length > 0) {
    return {
      key: `window:${windows.map((window) => window.key).join("|")}`,
      kind: "decision",
    };
  }

  const ids = new Set(seats.map((player) => player.discordId));
  const blocking = (doc.waitReasons ?? []).filter(
    (reason) => reason.blocking && ids.has(reason.playerId),
  );
  // A reaction the viewer already passed is no need (someone else may still answer).
  const active = blocking.filter(
    (reason) => !(viewer.passed && reason.reasonCode === "react"),
  );
  if (active.length > 0) {
    const kind = active.every((reason) => TURN_CODES.has(reason.reasonCode))
      ? "turn"
      : "decision";
    const codes = active
      .map((reason) => `${reason.playerId}:${reason.reasonCode}`)
      .sort()
      .join(",");
    return { key: `wait:${codes}|${stateKey(state)}`, kind };
  }

  // The document's wait reasons are authoritative, but a Strategy Card pick before they
  // arrive still must not look like an idle screen.
  if (state.phase === "strategy") {
    const pickCount = state.strategyPickCount ?? 1;
    const turnColor = state.activeTurnPlayer ?? state.activePlayer;
    const myPick = seats.some((player) => player.color === turnColor);
    if (myPick && ownPicks(doc, seats) < pickCount) {
      return { key: `pick:${stateKey(state)}`, kind: "turn" };
    }
  }
  return null;
}

/**
 * The viewer's own turn with nothing done yet: the tour may be offered there (it never
 * touches the game), but not once they have acted or a window / battle asks them.
 */
export function ownTurnFree(doc: NeedDocument, viewer: NeedViewer): boolean {
  const state = doc.gameState;
  if (!state || state.winnerId != null) return false;
  if (state.phase !== "action" || state.setup != null) return false;
  const seats = viewerSeats(doc, viewer);
  const turnColor = state.activeTurnPlayer ?? state.activePlayer;
  const mine = seats.find((player) => player.color === turnColor);
  if (!mine) return false;
  if (state.pendingWindow != null && !state.pendingWindow.isComplete) return false;
  if (state.activeCombat != null || state.activeInvasion != null) return false;
  if (state.activeSystem != null) return false;
  return mine.tookActionThisTurn !== true;
}

/** Whether the first-visit offer may show: never over a window, never before the pick. */
export function offerAllowed(
  doc: NeedDocument,
  viewer: NeedViewer,
  windows: readonly OpenWindow[],
  need: GameNeed | null,
): boolean {
  const state = doc.gameState;
  if (!state) return false;
  if (state.winnerId != null || state.phase === "finished") return false;
  if (state.setup != null || state.phase.startsWith("setup")) return false;
  if (windows.length > 0) return false;

  const seats = viewerSeats(doc, viewer);
  if (seats.length === 0) return false;
  // In the Strategy phase the player must have their Strategy Card(s) first.
  if (state.phase === "strategy") {
    const pickCount = state.strategyPickCount ?? 1;
    if (ownPicks(doc, seats) < pickCount) return false;
  }

  if (need == null) return true;
  return need.kind === "turn" && ownTurnFree(doc, viewer);
}

export type GameNeedState = {
  /** What the game asks for now; null = the tour may go on. */
  need: GameNeed | null;
  /** The first-visit offer may show now. */
  offer: boolean;
  /** The game itself waits for the viewer, whatever windows they have opened to look around. */
  owes: boolean;
  /** The viewer's own turn before they acted: a turn need the tour may run through. */
  free: boolean;
};

/** Live gate for the tour and its offer. One document read, no new requests. */
export function useGameNeed(): GameNeedState {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: doc } = usePlayerData(gameId);
  const { data: gameState } = useGameState(gameId);
  const { data: cards } = useStrategyCards();
  const { data: me } = useNetworkMe();
  const dom = useDomSignals();

  const myId = me?.network === true ? (me.player_id ?? null) : null;
  const controlAll = me?.network !== true || (me?.host === true && !myId);
  const passed = [gameState?.reactionPause, gameState?.heldPlay].some(
    (window) => myId !== null && window?.passed.includes(myId),
  );
  const viewer: NeedViewer = { playerId: myId, controlAll, passed };
  const gameDocument: NeedDocument = {
    gameState: doc?.gameState ?? gameState ?? null,
    playerData: doc?.playerData,
    waitReasons: doc?.waitReasons,
    strategyCards: cards ?? [],
  };
  const need = gameNeed(gameDocument, viewer, dom.windows);
  return {
    need,
    owes: gameNeed(gameDocument, viewer, []) !== null,
    offer: offerAllowed(gameDocument, viewer, dom.windows, need),
    free: ownTurnFree(gameDocument, viewer),
  };
}
