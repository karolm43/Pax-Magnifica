import { create } from "zustand";
import type { BoardPointer } from "./boardPoint";
import type { HeldPiece } from "./heldStore";

/** A hand that has not moved for this long fades out; the next movement brings it back. */
export const IDLE_MS = 5000;
/**
 * A hand whose pointer left the map (onto a panel or a window) stays where it left and fades out;
 * after this long it is forgotten. Must outlast the delay and the fade in ``PlayerHands.module.css``.
 */
export const LEAVE_MS = 700;

/** The server writes ``type`` first, so a message is recognised without parsing it. */
const PRESENCE_PREFIX = '{"type":"presence"';

/** Another player's hand over the board (RULES.md 44.8). */
export type PlayerHand = {
  pointer: BoardPointer;
  /** Keeps its identity while the pieces stay the same: moving must not re-render anything. */
  held: HeldPiece[];
  idle: boolean;
  /** The pointer left the map: the hand fades out at its last place and is then removed. */
  leaving: boolean;
};

type PresenceStore = {
  /** Player id -> hand. No entry = the player's pointer is not over their map. */
  hands: Record<string, PlayerHand>;
  /** The open push socket; null while there is none. */
  socket: WebSocket | null;
};

/** Hands of the other players and the way to send one's own. Presentation only, never game state. */
export const usePresenceStore = create<PresenceStore>(() => ({ hands: {}, socket: null }));

/** One slot per player: the idle mark of a shown hand or the removal deadline of a leaving one. */
const handTimers = new Map<string, ReturnType<typeof setTimeout>>();

const NO_PIECES: HeldPiece[] = [];

export function clearHands(): void {
  handTimers.forEach((timer) => clearTimeout(timer));
  handTimers.clear();
  usePresenceStore.setState({ hands: {} });
}

/** Called by ``useBackendPush`` only: a new or lost connection forgets every hand. */
export function setPresenceSocket(socket: WebSocket | null): void {
  clearHands();
  usePresenceStore.setState({ socket });
}

export const isPresenceMessage = (data: unknown): data is string =>
  typeof data === "string" && data.startsWith(PRESENCE_PREFIX);

type RelayedPresence = { player: string; pointer: BoardPointer | null; held: HeldPiece[] };

export function receivePresence(text: string): void {
  // The server validates and rebuilds every message before it relays it.
  const { player, pointer, held } = JSON.parse(text) as RelayedPresence;
  disarm(player);
  if (pointer === null) {
    leave(player);
    return;
  }
  usePresenceStore.setState(({ hands }) => {
    const before = hands[player]?.held ?? NO_PIECES;
    const same = JSON.stringify(before) === JSON.stringify(held);
    return {
      hands: {
        ...hands,
        [player]: { pointer, held: same ? before : held, idle: false, leaving: false },
      },
    };
  });
  const timer = setTimeout(() => {
    if (handTimers.get(player) === timer) handTimers.delete(player);
    usePresenceStore.setState(({ hands }) =>
      hands[player] ? { hands: { ...hands, [player]: { ...hands[player], idle: true } } } : {},
    );
  }, IDLE_MS);
  handTimers.set(player, timer);
}

/** Cancels the player's pending idle mark or removal, if any. */
function disarm(player: string): void {
  const timer = handTimers.get(player);
  if (timer !== undefined) clearTimeout(timer);
  handTimers.delete(player);
}

/** The pointer went off the map: fade the hand out where it is, then forget it. */
function leave(player: string): void {
  let shown = false;
  usePresenceStore.setState(({ hands }) => {
    const hand = hands[player];
    if (!hand) return {};
    shown = true;
    if (hand.leaving) return {};
    return { hands: { ...hands, [player]: { ...hand, leaving: true } } };
  });
  if (!shown) return;
  const timer = setTimeout(() => {
    if (handTimers.get(player) === timer) handTimers.delete(player);
    usePresenceStore.setState(({ hands }) => {
      if (!hands[player]?.leaving) return {};
      const { [player]: _gone, ...rest } = hands;
      return { hands: rest };
    });
  }, LEAVE_MS);
  handTimers.set(player, timer);
}
