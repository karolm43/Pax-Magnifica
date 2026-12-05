import { useEffect, useRef } from "react";
import { useParams } from "react-router-dom";
import { create } from "zustand";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { useGameData } from "@/state/useGameContext";

/**
 * The clean view for recording: only the board, the pieces and the players' hands. Elements marked
 * `data-chrome` disappear (`styles/cleanView.css`); they stay mounted, so nothing loses its state.
 * Decision windows are never marked: they are visible whatever happens here.
 */
export const useCleanViewStore = create<{ clean: boolean }>(() => ({ clean: false }));

export const toggleCleanView = () => useCleanViewStore.setState((s) => ({ clean: !s.clean }));
export const leaveCleanView = () => useCleanViewStore.setState({ clean: false });

/** Everything that asks the viewer for an answer: its arrival brings the interface back. */
export const ASKS_VIEWER = [
  "[data-decision-zone]",
  "[data-fullscreen-overlay]",
  "[data-reaction-banner]",
  "[data-needs-viewer]",
  '[role="dialog"][aria-modal="true"]',
  '[role="dialog"][data-open]',
  '[role="alertdialog"][data-open]',
].join(",");

/** In a network game: whether the game waits for this seat's turn or pick. */
function useMyMove(): boolean {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const { data: me } = useNetworkMe();
  const players = useGameData()?.playerData;
  if (!me?.network || !me.player_id) return false;
  const color = players?.find((p) => p.discordId === me.player_id)?.color;
  if (!color) return false;
  return color === (gameState?.activeTurnPlayer ?? gameState?.activePlayer);
}

/** Mounted once by the map view: the mark on `<html>`, Esc, and the way back on its own. */
export function useCleanView() {
  const clean = useCleanViewStore((s) => s.clean);
  const myMove = useMyMove();

  useEscapeLayer(ESCAPE_PRIORITY.hud, leaveCleanView, clean);

  useEffect(() => leaveCleanView, []);

  useEffect(() => {
    if (!clean) return;
    const root = document.documentElement;
    root.setAttribute("data-clean-view", "");
    // What was already on screen when the player pressed H does not count as arriving.
    const known = new WeakSet<Element>(document.querySelectorAll(ASKS_VIEWER));
    const observer = new MutationObserver(() => {
      for (const element of document.querySelectorAll(ASKS_VIEWER)) {
        if (!known.has(element)) {
          leaveCleanView();
          return;
        }
      }
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["data-open", "data-needs-viewer", "data-decision-zone"],
    });
    return () => {
      observer.disconnect();
      root.removeAttribute("data-clean-view");
    };
  }, [clean]);

  // My turn begins: the turn panel is part of the interface, so it has to come back too.
  const wasMyMove = useRef(myMove);
  useEffect(() => {
    if (myMove && !wasMyMove.current) leaveCleanView();
    wasMyMove.current = myMove;
  }, [myMove]);
}
