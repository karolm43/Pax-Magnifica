import { useCallback, useEffect, useRef, useState } from "react";
import { create } from "zustand";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { useHeldStore, type HeldPiece } from "@/domains/presence/heldStore";
import type { PlayerData } from "@/entities/data/types";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { useAppStore } from "@/state/appStore";
import { useCanActivateSystem } from "../../useCanActivateSystem";
import { useConfirmAndActivate } from "../../useConfirmAndActivate";
import {
  clientPointToLayoutPoint,
  clientToLayoutPx,
} from "@/utils/layoutViewport";
import type { DragGhost } from "../UnitDragGhost";
import { DRAG_THRESHOLD, rawZoneAt, renderedScale } from "./useUnitDrag";

/** The token slides back to its pool (also the transition in ``UnitDragGhost.module.css``). */
export const GLIDE_MS = 180;
/** Long enough for the landing press (``CommandCounterStack.module.css``) to finish. */
const LANDING_MS = 500;

const TOKEN: HeldPiece[] = [{ kind: "token", id: "tactic", count: 1 }];

/** System where the viewer's token has just been put down: its counter settles with a press. */
export const useTokenLanding = create<{ position: string | null; owner: string | null }>(() => ({
  position: null,
  owner: null,
}));

/**
 * Activating a system by hand: the viewer's tactic pool is a drag source while a tactical action
 * is possible (RULES.md 31.7). Dropped on a legal system the token activates it; anywhere else,
 * after Esc or when the backend refuses, it glides back. Mouse only: touch and keyboard use the
 * "Activate system" button.
 */
export function useTokenDrag(player: PlayerData) {
  const { canActivate, isLegalSystem } = useCanActivateSystem(player);
  const confirmAndActivate = useConfirmAndActivate();
  const enabled = canActivate && player.tacticalCC > 0;
  const [ghost, setGhost] = useState<DragGhost | null>(null);
  const drag = useRef<{
    startX: number;
    startY: number;
    home: { x: number; y: number };
    scale: number;
    active: boolean;
  } | null>(null);
  const stopListening = useRef<(() => void) | null>(null);
  const glideTimer = useRef<number | undefined>(undefined);
  /** A token is in the air (held, gliding or being put down): no second one can be taken. */
  const busy = useRef(false);

  const release = () => {
    drag.current = null;
    stopListening.current?.();
    stopListening.current = null;
    useAppStore.getState().setDraggingUnit(false);
    useAppStore.getState().setDragOver(null);
    document.body.classList.remove("dragging-unit");
  };
  const emptyHand = () => {
    busy.current = false;
    setGhost(null);
    useHeldStore.getState().clearHeld();
  };
  const glideHome = (home: { x: number; y: number }, scale: number) => {
    setGhost({ ...home, pieces: TOKEN, scale, gliding: true });
    window.clearTimeout(glideTimer.current);
    glideTimer.current = window.setTimeout(emptyHand, prefersReducedMotion() ? 0 : GLIDE_MS);
  };

  const onMove = (e: PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    if (!d.active) {
      if (
        Math.hypot(
          clientToLayoutPx(e.clientX - d.startX),
          clientToLayoutPx(e.clientY - d.startY),
        ) < DRAG_THRESHOLD
      ) return;
      d.active = true;
      busy.current = true;
      useAppStore.getState().setDraggingUnit(true);
      document.body.classList.add("dragging-unit");
      useHeldStore.getState().setHeld(player.faction, TOKEN);
    }
    e.preventDefault();
    // Ghost position is layout px (T-0703); rawZoneAt below stays client px.
    setGhost({
      x: clientToLayoutPx(e.clientX),
      y: clientToLayoutPx(e.clientY),
      pieces: TOKEN,
      scale: d.scale,
    });
    const position = rawZoneAt(e.clientX, e.clientY)?.position;
    useAppStore
      .getState()
      .setDragOver(
        position ? { position, zone: "space", valid: enabled && isLegalSystem(position) } : null,
      );
  };

  const onEnd = (e: PointerEvent | null) => {
    const d = drag.current;
    release();
    if (!d?.active) return;
    const position = e ? rawZoneAt(e.clientX, e.clientY)?.position : undefined;
    if (!position || !enabled || !isLegalSystem(position)) {
      glideHome(d.home, d.scale);
      return;
    }
    // Put down: the token waits where it was dropped until confirmed and the new state shows it.
    useTokenLanding.setState({ position, owner: player.faction });
    const point = e ? clientPointToLayoutPoint({ x: e.clientX, y: e.clientY }) : undefined;
    void confirmAndActivate(position, point).then(
      (activated) => {
        if (!activated) {
          useTokenLanding.setState({ position: null, owner: null });
          glideHome(d.home, d.scale);
          return;
        }
        emptyHand();
        window.setTimeout(() => {
          if (useTokenLanding.getState().position === position) {
            useTokenLanding.setState({ position: null, owner: null });
          }
        }, LANDING_MS);
      },
      () => {
        // The backend refused (the notice says why).
        useTokenLanding.setState({ position: null, owner: null });
        glideHome(d.home, d.scale);
      },
    );
  };

  // Newest closures for the native listeners.
  const gesture = useRef({ onMove, onEnd, enabled });
  gesture.current = { onMove, onEnd, enabled };

  const listen = useCallback(() => {
    const controller = new AbortController();
    const { signal } = controller;
    stopListening.current = () => controller.abort();
    window.addEventListener("pointermove", (e) => gesture.current.onMove(e), {
      passive: false,
      signal,
    });
    window.addEventListener("pointerup", (e) => gesture.current.onEnd(e), { signal });
    window.addEventListener("pointercancel", () => gesture.current.onEnd(null), { signal });
  }, []);

  useEscapeLayer(ESCAPE_PRIORITY.transient, () => onEnd(null), ghost !== null && !ghost.gliding);

  useEffect(
    () => () => {
      window.clearTimeout(glideTimer.current);
      stopListening.current?.();
      if (!busy.current) return;
      useHeldStore.getState().clearHeld();
      useAppStore.getState().setDraggingUnit(false);
      useAppStore.getState().setDragOver(null);
      document.body.classList.remove("dragging-unit");
    },
    [],
  );

  // Native capture listeners: the map pans on a native ``mousedown`` (see ``useUnitDrag``).
  const cleanupRef = useRef<(() => void) | null>(null);
  const dragRef = useCallback(
    (node: HTMLElement | null) => {
      cleanupRef.current?.();
      cleanupRef.current = null;
      if (!node) return;
      const controller = new AbortController();
      const { signal } = controller;
      cleanupRef.current = () => controller.abort();
      node.addEventListener(
        "mousedown",
        (e) => {
          if (e.button !== 0 || !gesture.current.enabled || busy.current) return;
          e.stopPropagation();
          // The last token image on the pile: where a token that is not used goes back to.
          const images = node.querySelectorAll<HTMLElement>("img[src*='command_token']");
          const top = images[images.length - 1] ?? node;
          const rect = top.getBoundingClientRect();
          drag.current = {
            startX: e.clientX,
            startY: e.clientY,
            home: {
              x: clientToLayoutPx(rect.left + rect.width / 2),
              y: clientToLayoutPx(rect.top + rect.height / 2),
            },
            // Off the map (the resource bar) the token is as big as it will lie on the board.
            scale: renderedScale(
              top === node ? (document.querySelector<HTMLElement>("[id^='tile-']") ?? top) : top,
            ),
            active: false,
          };
          listen();
        },
        { capture: true, signal },
      );
      node.addEventListener("dragstart", (e) => e.preventDefault(), { signal });
    },
    [listen],
  );

  return { dragRef, ghost, enabled };
}
