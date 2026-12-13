/*
 * The one spectator check for the whole game shell (T-0475 attempt 2): a seatless network
 * viewer watching a running game. Reads `/network/me` (`spectator`, T-0471) and mirrors it
 * into `appStore.isSpectator`, so every gate — tactical window, turn controls, decision
 * center, chat send, god-mode drag — asks this hook instead of re-deriving it.
 */
import { useEffect } from "react";
import { useAppStore } from "@/state/appStore";
import { useNetworkMe } from "./useNetworkMe";

export function useIsSpectator(): boolean {
  const { data: me } = useNetworkMe();
  const setSpectator = useAppStore((s) => s.setSpectator);
  const spectator = me?.spectator === true;
  useEffect(() => {
    setSpectator(spectator);
  }, [spectator, setSpectator]);
  return spectator;
}
