import { useEffect, useRef, useState } from "react";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";

/**
 * Does this client sit in the active player's seat? Spectators and other seats never drive
 * the tactical action; local play compares the desk player (the turn player) by colour.
 * Waits for `/network/me` and the seat so an unidentified client never advances the game.
 */
export function useOwnActiveTurn(activePlayerColor: string | null): boolean {
  const spectator = useIsSpectator();
  const { data: me } = useNetworkMe();
  const desk = useDeskPlayer();
  if (!me || spectator) return false;
  if (!activePlayerColor || !desk) return false;
  return desk.color === activePlayerColor;
}

export type AutoContinueOptions = {
  /** Pure `autoContinue` flag from `tacticalSteps.ts`. */
  enabled: boolean;
  /** Stable key of the current step entry (system + step). */
  stepKey: string | null;
  /** Colour of the active player (`activeTurnPlayer ?? activePlayer`). */
  activePlayerColor: string | null;
  /** The "Next step" action the footer button calls. */
  onNext: () => Promise<void> | void;
};

export type AutoContinueStatus = "idle" | "firing" | "failed";

/**
 * Fires the next-step action once when `enabled` turns true for the active player's own
 * client (UI_DECISIONS.md (g)) and reports what happened so the panel never dead-ends:
 *
 * - `idle`: nothing in flight and no failed attempt for this step;
 * - `firing`: the step-advance request is in flight;
 * - `failed`: the request rejected OR resolved but the step did not change (the backend kept
 *   the step - e.g. a CAPACITY / FLEET_POOL window opened or an unmodelled blocker answered
 *   422). The panel then shows the manual "Next step" control again; there is no automatic
 *   retry loop.
 *
 * The per-step guard is set before the call, so a React StrictMode double mount still
 * advances once. A step change resets the guard for the next step.
 */
export function useAutoContinue({
  enabled,
  stepKey,
  activePlayerColor,
  onNext,
}: AutoContinueOptions): AutoContinueStatus {
  const ownTurn = useOwnActiveTurn(activePlayerColor);
  const [status, setStatus] = useState<AutoContinueStatus>("idle");
  const attempted = useRef<string | null>(null);
  const attemptSeq = useRef(0);
  const stepRef = useRef<string | null>(stepKey);
  stepRef.current = stepKey;
  const nextRef = useRef(onNext);
  nextRef.current = onNext;

  useEffect(() => {
    if (stepKey === null) {
      if (attempted.current !== null) {
        attempted.current = null;
        setStatus("idle");
      }
      return;
    }
    if (attempted.current !== null && attempted.current !== stepKey) {
      attempted.current = null;
      setStatus("idle");
    }
    if (!ownTurn || !enabled) return;
    if (attempted.current === stepKey) return;
    attempted.current = stepKey;
    const attempt = ++attemptSeq.current;
    setStatus("firing");
    Promise.resolve()
      .then(() => nextRef.current())
      .then(
        () => {
          // The refresh may notify React on the next task: give the new step a chance to
          // render before deciding the advance stuck on the same step.
          setTimeout(() => {
            if (attemptSeq.current !== attempt || stepRef.current !== stepKey) return;
            setStatus("failed");
          }, 0);
        },
        () => {
          if (attemptSeq.current !== attempt || stepRef.current !== stepKey) return;
          setStatus("failed");
        },
      );
  }, [enabled, ownTurn, stepKey]);

  return status;
}
