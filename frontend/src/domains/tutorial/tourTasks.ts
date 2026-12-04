import { leaveCleanView, useCleanViewStore } from "@/domains/navigation/cleanView";
import { useTableNav } from "@/domains/navigation/tableNav";
import { useChronicleStore } from "@/domains/chronicle/useChronicleStore";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { TUTORIAL_TARGETS, findTutorialTarget, type TutorialTargetId } from "./targets";
import type { TourTaskId } from "./tourSteps";

/**
 * Watches for the player doing what a step asks. The returned function ends the watch when the
 * step is left, and puts back what trying it has switched on.
 */
type Watch = (done: () => void) => () => void;

function listen(type: "click" | "focusin", id: TutorialTargetId, done: () => void, check?: () => boolean) {
  const onEvent = (event: Event) => {
    const region = findTutorialTarget(id);
    if (!region?.contains(event.target as Node)) return;
    if (!check) done();
    // After React has drawn what the click opened.
    else window.setTimeout(() => check() && done(), 50);
  };
  window.addEventListener(type, onEvent, true);
  return () => window.removeEventListener(type, onEvent, true);
}

export const TOUR_TASKS: Record<TourTaskId, Watch> = {
  zoom: (done) => {
    const before = useAppStore.getState().zoomLevel;
    return useAppStore.subscribe((s) => {
      if (s.zoomLevel !== before) done();
    });
  },
  dossier: (done) =>
    useAppStore.subscribe((s) => {
      if (s.systemDossier !== null) done();
    }),
  lens: (done) => {
    const before = useSettingsStore.getState().settings.planetTypesMode;
    const stop = useSettingsStore.subscribe((s) => {
      if (s.settings.planetTypesMode !== before) done();
    });
    return () => {
      stop();
      const { settings, handlers } = useSettingsStore.getState();
      if (settings.planetTypesMode !== before) handlers.togglePlanetTypesMode();
    };
  },
  area: (done) =>
    useTableNav.subscribe((s) => {
      if (s.spot !== null && "area" in s.spot) done();
    }),
  back: (done) => {
    // The way there may still be scrolling when the step begins.
    let there = useTableNav.getState().view === "areas";
    return useTableNav.subscribe((s, before) => {
      if (s.view === "areas") there = true;
      if (there && (s.view === "board" || (before.spot !== null && s.spot === null))) done();
    });
  },
  search: (done) => listen("focusin", TUTORIAL_TARGETS.search, done),
  card: (done) =>
    listen("click", TUTORIAL_TARGETS.hand, done, () => {
      const hand = findTutorialTarget(TUTORIAL_TARGETS.hand);
      return hand?.querySelector('[role="tabpanel"] [aria-expanded="true"]') != null;
    }),
  lore: (done) => listen("click", TUTORIAL_TARGETS.loreButton, done),
  chronicle: (done) =>
    useChronicleStore.subscribe((s) => {
      if (s.open) done();
    }),
  clean: (done) => {
    const stop = useCleanViewStore.subscribe((s) => {
      if (s.clean) done();
    });
    return () => {
      stop();
      leaveCleanView();
    };
  },
};
