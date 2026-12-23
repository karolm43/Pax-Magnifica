import { useEffect, useRef } from "react";
import { Button } from "@/ds";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { useCanActivateSystem } from "@/domains/map/useCanActivateSystem";
import { useIsTabActive } from "@/hooks/useIsTabActive";
import { useAppStore } from "@/state/appStore";
import styles from "./ActivatePrompt.module.css";

const leave = () => useAppStore.setState({ activateMode: false });

/**
 * After "Activate system": what to do next, over the board just above the hand, until a system is chosen or
 * the player cancels. The confirmation bubble takes over while it is open. Only Cancel catches the pointer.
 * The mode ends with the chance to activate: the turn or the phase is over, or a dragged token did it.
 * While a timing window is open (or data is missing) only the line hides; the map refuses clicks meanwhile.
 */
export function ActivatePrompt() {
  const on = useAppStore((s) => s.activateMode && s.activationAsk === null);
  const onMap = useIsTabActive();
  const player = useDeskPlayer();
  const { canActivate, activationOver } = useCanActivateSystem(player);
  const mode = useAppStore((s) => s.activateMode);
  useEffect(() => { if (mode && activationOver) leave(); }, [mode, activationOver]);
  // Leave on seat change and on unmount: in a local game the next player sits down at the same desk and may
  // activate too. A desk without data is not a seat change.
  const seat = player?.discordId;
  const lastSeat = useRef(seat);
  useEffect(() => {
    if (!seat) return;
    if (lastSeat.current && lastSeat.current !== seat) leave();
    lastSeat.current = seat;
  }, [seat]);
  useEffect(() => leave, []);
  const shown = on && onMap && canActivate;
  useEscapeLayer(ESCAPE_PRIORITY.hud, leave, shown);
  if (!shown) return null;
  return (
    <div className={styles.prompt} role="status" data-chrome>
      Click a system on the map
      <Button size="xs" variant="default" onClick={leave}>Cancel</Button>
    </div>
  );
}
