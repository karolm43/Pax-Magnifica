import { useEffect, useRef } from "react";
import { useLocation } from "react-router-dom";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useFactionBriefing } from "@/api/useFactionBriefing";
import { useBriefingStore } from "./briefingStore";

/** sessionStorage key remembering the new-game arrivals whose briefing already opened. */
export const BRIEFING_SHOWN_KEY = "briefing:auto-opened";
const MAX_REMEMBERED = 20;

function readShown(): string[] {
  try {
    const raw = sessionStorage.getItem(BRIEFING_SHOWN_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed)
      ? parsed.filter((value): value is string => typeof value === "string")
      : [];
  } catch {
    return [];
  }
}

function rememberShown(key: string): void {
  try {
    const next = [...new Set([...readShown(), key])].slice(-MAX_REMEMBERED);
    sessionStorage.setItem(BRIEFING_SHOWN_KEY, JSON.stringify(next));
  } catch {
    /* storage unavailable: the per-mount ref still prevents a StrictMode double open */
  }
}

/**
 * Auto-opens the viewer's faction briefing once on arrival from the setup intro
 * (`navigate("/game", { state: { newGame: true } })`).
 *
 * - nothing without `newGame`, on a loaded save, or for a bot/neutral seat;
 * - nothing when `GET /factions/{id}/briefing` answers 404;
 * - the arrival (`location.key` + faction) is remembered in sessionStorage, so a
 *   browser reload keeps history state `newGame` but does not reopen the window,
 *   while the next new game gets a fresh navigation key and opens again;
 * - the ref blocks React StrictMode's second effect pass from opening twice.
 */
export function useBriefingAutoOpen(): void {
  const location = useLocation();
  const newGame = (location.state as { newGame?: boolean } | null)?.newGame === true;
  const { data: me } = useNetworkMe();
  const viewer = useViewerSeat();
  // A network client only opens its own seat's briefing (spectators / an unmatched id get none).
  // Local play follows the ticket rule: the first human seat.
  const hasOwnSeat = me?.network
    ? Boolean(me.player_id && viewer?.discordId === me.player_id)
    : me !== undefined;
  const viewerFaction =
    hasOwnSeat && viewer && viewer.controlType !== "BOT" && viewer.faction && viewer.faction !== "neutral"
      ? viewer.faction
      : null;
  const factionId = newGame ? viewerFaction : null;
  const briefing = useFactionBriefing(factionId);
  const openBriefing = useBriefingStore((state) => state.openBriefing);
  const handledRef = useRef<string | null>(null);

  useEffect(() => {
    if (!newGame || !factionId) return;
    if (briefing.data === undefined) return; // still loading
    if (briefing.data === null) return; // 404 - no briefing for this faction
    const arrival = `${location.key}:${factionId}`;
    if (handledRef.current === arrival) return;
    handledRef.current = arrival;
    if (readShown().includes(arrival)) return;
    rememberShown(arrival);
    openBriefing(factionId);
  }, [newGame, factionId, briefing.data, location.key, openBriefing]);
}
