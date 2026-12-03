import { useEffect, useRef, type RefObject } from "react";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import type { Point } from "@/entities/data/types";
import { useIsTabActive } from "@/hooks/useIsTabActive";
import { useSettingsStore } from "@/state/appStore";
import { toPointer, type BoardGeometry, type BoardPointer } from "./boardPoint";
import { useHeldStore, type HeldPiece } from "./heldStore";
import { usePresenceStore } from "./presenceStore";

/** At most one message per this time (the server allows 30 a second, RULES.md 44.8). */
export const SEND_MS = 50;
/** The server refuses a message with more kinds of pieces than this. */
const MAX_HELD = 12;

/** True over the board and the empty table around it, false over every window and panel. */
function isOverMap(target: EventTarget | null, board: HTMLElement): boolean {
  if (!(target instanceof Node)) return false;
  if (board.contains(target)) return true;
  const scroller = board.closest(".dragscroll");
  return scroller !== null && scroller.contains(target) && target.contains(board);
}

/**
 * Sends this player's hand to the table: where the pointer is over the map and which of their own
 * pieces it holds. ``layerRef`` is a box laid exactly over the unscaled board.
 */
export function usePresenceSender(
  layerRef: RefObject<HTMLElement | null>,
  geometry: BoardGeometry,
  zoom: number,
  /** Faction of the viewer's own seat: only its pieces are announced. */
  faction: string | undefined,
): void {
  const { data: me } = useNetworkMe();
  const shared = useSettingsStore((s) => s.settings.showMyHand);
  const tabActive = useIsTabActive();
  const socket = usePresenceStore((s) => s.socket);
  const seat = me?.network && me.authenticated ? me.player_id : null;
  const sending = seat && shared && tabActive ? socket : null;

  const latest = useRef({ geometry, faction });
  latest.current = { geometry, faction };
  const boardMoved = useRef<(() => void) | null>(null);

  useEffect(() => {
    const layer = layerRef.current;
    const board = layer?.parentElement;
    if (!sending || !layer || !board) return;

    let client: Point | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let lastAt = -Infinity;
    // Nobody sees a hand yet, so there is nothing to take away.
    let lastText = message(null, []);

    const flush = () => {
      clearTimeout(timer);
      timer = undefined;
      let text = message(null, []);
      if (client && document.visibilityState === "visible") {
        const rect = layer.getBoundingClientRect();
        const scale = layer.offsetWidth > 0 ? rect.width / layer.offsetWidth : 1;
        const view = { left: rect.left, top: rect.top, zoom: scale };
        const held = useHeldStore.getState();
        text = message(
          toPointer(client, view, latest.current.geometry),
          held.faction !== null && held.faction === latest.current.faction ? held.pieces : [],
        );
      }
      if (text === lastText || sending.readyState !== WebSocket.OPEN) return;
      sending.send(text);
      lastText = text;
      lastAt = Date.now();
    };
    const schedule = () => {
      if (timer !== undefined) return;
      const wait = lastAt + SEND_MS - Date.now();
      if (wait <= 0) flush();
      else timer = setTimeout(flush, wait);
    };
    const leave = () => {
      client = null;
      flush();
    };
    const onMove = (e: PointerEvent) => {
      if (!isOverMap(e.target, board)) {
        if (client) leave();
        return;
      }
      client = { x: e.clientX, y: e.clientY };
      schedule();
    };
    // A finger that is lifted points at nothing.
    const onLift = (e: PointerEvent) => {
      if (e.pointerType === "touch") leave();
    };
    const onScroll = () => {
      if (client) schedule();
    };
    const onVisibility = () => {
      if (document.visibilityState !== "visible") leave();
    };

    const controller = new AbortController();
    const { signal } = controller;
    const passive = { capture: true, passive: true, signal };
    window.addEventListener("pointermove", onMove, passive);
    window.addEventListener("pointerup", onLift, passive);
    window.addEventListener("pointercancel", onLift, passive);
    window.addEventListener("scroll", onScroll, passive);
    document.documentElement.addEventListener("pointerleave", leave, { signal });
    document.addEventListener("visibilitychange", onVisibility, { signal });
    const unsubscribe = useHeldStore.subscribe(onScroll);
    boardMoved.current = onScroll;
    return () => {
      controller.abort();
      unsubscribe();
      boardMoved.current = null;
      leave();
    };
  }, [sending, seat, layerRef]);

  // Zoom, rotation or a new map: the pointer stands still, the board under it does not.
  useEffect(() => boardMoved.current?.(), [geometry, zoom]);
}

/** The server requires all three keys in every message. */
function message(pointer: BoardPointer | null, held: HeldPiece[]): string {
  return JSON.stringify({ type: "presence", pointer, held: held.slice(0, MAX_HELD) });
}
