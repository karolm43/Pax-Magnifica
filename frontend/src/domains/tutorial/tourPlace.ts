import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { TABLE_SCROLLER_ATTR, backToMap, jumpToArea, useTableNav } from "@/domains/navigation/tableNav";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { useAppStore } from "@/state/appStore";
import type { TourPlace } from "./tourSteps";

/** Where the screen is now, in the words of the tour. */
export function currentPlace(): TourPlace {
  const tab = useMainTabStore.getState().current;
  if (tab !== "map") return tab;
  return useTableNav.getState().view;
}

/**
 * One move towards `place`. False = the tab is only now being opened: call again when it is there.
 * Once it returned true the player is free to go elsewhere (a task may ask for exactly that).
 */
export function moveTowards(place: TourPlace, ownFaction: string | undefined): boolean {
  const tabs = useMainTabStore.getState();
  const tab = place === "board" || place === "areas" ? "map" : place;
  if (tabs.current !== tab) {
    tabs.open(tab);
    return false;
  }
  const nav = useTableNav.getState();
  if (place === "board" && (nav.view === "areas" || nav.spot !== null)) backToMap();
  if (place === "areas" && nav.view === "board" && nav.spot === null && ownFaction) {
    jumpToArea(ownFaction);
  }
  return true;
}

const scroller = () => document.querySelector<HTMLElement>(`[${TABLE_SCROLLER_ATTR}]`);

/** Remembers the tab and the spot on the table; the returned function goes back there. */
export function rememberPlace(): () => void {
  const tab = useMainTabStore.getState().current;
  const { spot, boardPlace } = useTableNav.getState();
  const room = scroller();
  const place = { left: room?.scrollLeft ?? 0, top: room?.scrollTop ?? 0 };
  const zoom = useAppStore.getState().zoomLevel;

  return () => {
    const tabs = useMainTabStore.getState();
    const backOnTable = () => {
      // Another zoom = another board under the same numbers: then the board stays as it is.
      if (useAppStore.getState().zoomLevel !== zoom) return;
      useTableNav.setState({ spot, boardPlace });
      scroller()?.scrollTo({ ...place, behavior: prefersReducedMotion() ? "auto" : "smooth" });
    };
    if (tabs.current === tab) {
      if (tab === "map") backOnTable();
      return;
    }
    tabs.open(tab);
    if (tab !== "map") return;
    // The map can scroll again once its tab is on screen.
    const stop = useMainTabStore.subscribe((state) => {
      if (state.current !== "map") return;
      stop();
      backOnTable();
    });
  };
}
