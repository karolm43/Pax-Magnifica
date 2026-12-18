import { useEffect, useState } from "react";
import { create } from "zustand";
import {
  UI_SCALE_EVENT,
  clientToLayoutPx,
  layoutViewportSize,
} from "@/utils/layoutViewport";

/** The tactical window (its smallest height) and the chat button under it, at the left edge. */
const TACTICAL_ROOM = 460;

/** Whether the tactical window stands in its place at the left edge, under the phase panel. */
const useHudRoom = create<{ tactical: boolean }>(() => ({ tactical: false }));

/** The tactical window tells that it needs its place. */
export function useTacticalRoom(taken: boolean) {
  useEffect(() => {
    useHudRoom.setState({ tactical: taken });
    return () => useHudRoom.setState({ tactical: false });
  }, [taken]);
}

/**
 * Whether the phase panel has to fold to its header: the tactical window is open and the unfolded
 * panel would reach into it. Judged by the panel's unfolded height and kept for the whole tactical
 * action, so that folding (which makes room) does not unfold it again.
 */
export function useCrowdedOut(panel: HTMLElement | null): boolean {
  const tactical = useHudRoom((s) => s.tactical);
  const [crowded, setCrowded] = useState(false);
  useEffect(() => {
    if (!tactical || !panel) {
      setCrowded(false);
      return;
    }
    let bottom = 0;
    const check = () => {
      // Layout px (T-0703): rect is client px, TACTICAL_ROOM is layout px.
      bottom = Math.max(bottom, clientToLayoutPx(panel.getBoundingClientRect().bottom));
      setCrowded(bottom > layoutViewportSize().height - TACTICAL_ROOM);
    };
    check();
    window.addEventListener("resize", check);
    window.addEventListener(UI_SCALE_EVENT, check);
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(check);
    observer?.observe(panel);
    return () => {
      window.removeEventListener("resize", check);
      window.removeEventListener(UI_SCALE_EVENT, check);
      observer?.disconnect();
    };
  }, [tactical, panel]);
  return crowded;
}
