import { create } from "zustand";
import type { BoardPointer } from "./boardPoint";
import type { HeldPiece } from "./heldStore";

/** A hand that has not moved for this long fades out; the next movement brings it back. */
export const IDLE_MS = 5000;

/** The server writes ``type`` first, so a message is recognised without parsing it. */
const PRESENCE_PREFIX = '{"type":"presence"';

/** Another player's hand over the board (RULES.md 44.8). */
export type PlayerHand = {
  pointer: BoardPointer;
  /** Keeps its identity while the pieces stay the same: moving must not re-render anything. */
  held: HeldPiece[];
  idle: boolean;
};

type PresenceStore = {
  /** Player id -> hand. No entry = the player's pointer is not over their map. */
  hands: Record<string, PlayerHand>;
  /** The open push socket; null while there is none. */
  socket: WebSocket | null;
};

/** Hands of the other players and the way to send one's own. Presentation only, never game state. */
export const usePresenceStore = create<PresenceStore>(() => ({ hands: {}, socket: null }));

const idleTimers = new Map<string, ReturnType<typeof setTimeout>>();

const NO_PIECES: HeldPiece[] = [];

export function clearHands(): void {
  idleTimers.forEach((timer) => clearTimeout(timer));
  idleTimers.clear();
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
  clearTimeout(idleTimers.get(player));
  idleTimers.delete(player);
  usePresenceStore.setState(({ hands }) => {
    if (pointer === null) {
      const { [player]: _gone, ...rest } = hands;
      return { hands: rest };
    }
    const before = hands[player]?.held ?? NO_PIECES;
    const same = JSON.stringify(before) === JSON.stringify(held);
    return { hands: { ...hands, [player]: { pointer, held: same ? before : held, idle: false } } };
  });
  if (pointer === null) return;
  idleTimers.set(
    player,
    setTimeout(() => {
      idleTimers.delete(player);
      usePresenceStore.setState(({ hands }) =>
        hands[player] ? { hands: { ...hands, [player]: { ...hands[player], idle: true } } } : {},
      );
    }, IDLE_MS),
  );
}
