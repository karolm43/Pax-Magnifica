import { useCallback, useEffect, useRef } from "react";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useAppStore, type ActivationAsk } from "@/state/appStore";

/**
 * One gate for every activation path (map click, token drag, the Activate system button,
 * Warfare): asks through the activation menu first and posts the activation only when
 * the player confirms.
 *
 * The pending ask belongs to this hook instance; unmounting it cancels that ask
 * (resolves it `false`) so a later confirm can never post from an unmounted surface.
 * Resolves `true` after the backend call, `false` on Cancel/close; rejects when the
 * backend refuses (the caller decides what to undo).
 */
export function useConfirmAndActivate() {
  const { activateSystem } = useBoardEditor();
  const askActivation = useAppStore((s) => s.askActivation);
  const cancelActivationAsk = useAppStore((s) => s.cancelActivationAsk);
  const pending = useRef<ActivationAsk | null>(null);

  useEffect(
    () => () => {
      const asked = pending.current;
      pending.current = null;
      if (asked && useAppStore.getState().activationAsk === asked) {
        cancelActivationAsk();
      }
    },
    [cancelActivationAsk],
  );

  return useCallback(
    async (position: string, point?: { x: number; y: number }) => {
      const answer = askActivation(position, point);
      const ask = useAppStore.getState().activationAsk;
      pending.current = ask;
      try {
        const ok = await answer;
        if (pending.current === ask) pending.current = null;
        if (!ok) return false;
        await activateSystem(position);
        return true;
      } finally {
        if (pending.current === ask) pending.current = null;
      }
    },
    [askActivation, activateSystem],
  );
}
