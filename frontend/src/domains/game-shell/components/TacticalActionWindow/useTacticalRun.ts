import { useParams } from "react-router-dom";
import { create } from "zustand";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { isSimpleTacticalInvasion, useInvasion } from "@/domains/invasion/useInvasion";
import { useIsSpectator } from "@/domains/network/useIsSpectator";

/**
 * The tactical action this seat is resolving in the action panel, or null: nobody's action, another
 * seat's action, or a fullscreen scene (battle, a full invasion) that owns the screen meanwhile.
 * A simple tactical invasion has no scene and stays in the panel (T-0857).
 */
export function useTacticalRun(): { position: string; step: string | null; turnColor: string | null } | null {
  const gameId = useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID;
  const { data: state } = useGameState(gameId);
  const { data: invasion } = useInvasion(state?.activeInvasion != null);
  const desk = useDeskPlayer();
  const spectator = useIsSpectator();
  if (spectator || !state?.activeSystem || state.activeCombat != null) return null;
  if (state.activeInvasion != null && !isSimpleTacticalInvasion(state.activeInvasion, invasion)) return null;
  const turnColor = state.activeTurnPlayer ?? state.activePlayer ?? null;
  if (desk && turnColor && desk.color !== turnColor) return null;
  return { position: state.activeSystem, step: state.tacticalStep ?? null, turnColor };
}

/**
 * The place in the right column (`GameScreen/Tactical.tsx`) where the steps are drawn, and the system
 * they belong to, which `MapTile` outlines. Null on a phone: there the steps keep their own window.
 */
export const useTacticalSlot = create<{ el: HTMLElement | null; position: string | null }>(() => ({ el: null, position: null }));
export const setTacticalSlot = (el: HTMLElement | null) => useTacticalSlot.setState({ el });
