import { useEffect } from "react";
import {
  UI_SCALE_EVENT,
  clientRectToLayoutRect,
  type LayoutRect,
} from "@/utils/layoutViewport";

/**
 * SLOTY HUD — pływające panele gry nie nakładają się w swoich domyślnych miejscach.
 *
 * Panel w DOMYŚLNEJ pozycji (nieprzesunięty przez gracza) publikuje swój wymiar jako
 * zmienną CSS na ``<html>`` (np. ``--hud-left-w`` = prawa krawędź doku akcji taktycznej), a sąsiednie panele
 * liczą z niej swoje miejsce startowe w CSS (ręka zwęża się przy karcie strategii, dok
 * akcji taktycznej kończy się nad panelem stanu gry itd.). Przesunięty panel zwalnia
 * slot (``enabled = false``) — gracz sam wybrał mu miejsce. Odmontowanie usuwa zmienną.
 *
 * Mapa slotów (domyślnie):
 *   lewa góra   — GameStatePanel            → ``--hud-gsp-bottom``
 *   lewy dół    — TacticalActionWindow      → ``--hud-left-w`` (prawa krawędź doku)
 *   prawa góra  — centrum decyzji (AbilityPrompts, stała szerokość 420 px)
 *   prawy dół   — panel akcji tury + karta strategii obok → ``--hud-right-w``
 *                 (odległość lewej krawędzi karty od prawej krawędzi okna) oraz górne
 *                 krawędzie ``--hud-action-top`` / ``--hud-card-top`` (centrum decyzji
 *                 kończy się nad nimi)
 *   dół środek  — ręka (BottomHandDock)     → ``--hand-dock-clear`` (mierzy sama ręka);
 *                 nad nią StatusPhasePanel, MoveRouteBox i paski nakładek
 *
 * FALLBACKS for the bottom-stack variables (T-0520): the values the bottom stack itself agrees on -
 * new consumers use these instead of inventing a per-component guess. (Some older consumers still
 * carry their own: StatusPhasePanel 6px/0px, MoveRouteBox, TutorialTour 0px - migrate them
 * opportunistically; the variables themselves are the shared set, the fallback is what differs.)
 *   ``--hand-dock-clear``   54px  (the folded dock bar, while no dock publishes a height)
 *   ``--hud-left-w`` /
 *   ``--hud-right-w``        0px  (no slot stands there: nothing is reserved)
 *   ``--hud-action-top`` /
 *   ``--hud-card-top`` /
 *   ``--hud-gsp-bottom``   100vh / 0px as the consumer's axis needs (see each usage)
 *   ``--banner-slot-h``      0px  (no floating reaction banner)
 *
 * A panel that only MOVES does not re-measure by itself: a CSS ``transform`` (the 18 px ``zoneRise``
 * entrance of the turn panel) changes the rectangle without changing the box, so neither the
 * ResizeObserver nor a resize fires and the published edge stays up to 18 px stale until the panel
 * next changes size (T-0493: the "Your cards" chip then overlapped the turn panel by ~6 px). The hook
 * therefore also re-measures on ``animationend`` / ``transitionend`` of the measured element (events
 * from its children bubble to it), i.e. once the entrance has settled at its final rectangle.
 */
export type HudMetric =
  | "--hud-gsp-bottom"
  | "--hud-left-w"
  | "--hud-right-w"
  | "--hud-action-top"
  | "--hud-card-top";

/**
 * Wymiar panelu liczony z jego prostokąta i rozmiaru okna. The rect is in
 * LAYOUT px (T-0703): `flush` converts the client-space bounding rect, and the
 * returned value is written as a CSS px variable. Measures that read the
 * window size must use `layoutViewportSize()`, not `window.innerWidth`.
 */
export type HudMeasure = (rect: LayoutRect) => number;

type Slot = { el: HTMLElement; name: HudMetric; measure: HudMeasure };

/**
 * Every slot of the screen: they are measured together and written together. Reading one panel,
 * writing its variable, then reading the next would lay the whole page out again for every
 * panel (T-0061) — a write between two reads is the expensive thing.
 */
const slots = new Set<Slot>();
let scheduled = false;

function flush(): void {
  scheduled = false;
  const root = document.documentElement;
  // All reads first: nothing is written until every rectangle is known.
  const values = [...slots].map(
    (slot) =>
      [
        slot,
        Math.max(
          0,
          Math.round(
            slot.measure(clientRectToLayoutRect(slot.el.getBoundingClientRect())),
          ),
        ),
      ] as const,
  );
  for (const [slot, value] of values) {
    const next = `${value}px`;
    if (root.style.getPropertyValue(slot.name) !== next) root.style.setProperty(slot.name, next);
  }
}

/** One measurement per task (a commit, a resize, a panel growing), not one per slot. */
function schedule(): void {
  if (scheduled) return;
  scheduled = true;
  queueMicrotask(flush);
}

/** Publikuje wymiar ``el`` jako ``name`` (px), dopóki ``enabled`` i element zamontowany. */
export function useHudMetric(
  el: HTMLElement | null,
  name: HudMetric,
  measure: HudMeasure,
  enabled = true,
): void {
  useEffect(() => {
    const root = document.documentElement;
    if (!el || !enabled) {
      root.style.removeProperty(name);
      return;
    }
    const slot: Slot = { el, name, measure };
    slots.add(slot);
    schedule();
    const observer =
      typeof ResizeObserver !== "undefined" ? new ResizeObserver(schedule) : null;
    observer?.observe(el);
    window.addEventListener("resize", schedule);
    // A UI-scale slider change moves every edge without a resize (T-0703).
    window.addEventListener(UI_SCALE_EVENT, schedule);
    // A transform-only entrance (zoneRise) moves the rectangle without resizing the box: re-measure
    // when it ends (and on any transition end), or the published edge is the mid-flight one (T-0520).
    el.addEventListener("animationend", schedule);
    el.addEventListener("transitionend", schedule);
    return () => {
      slots.delete(slot);
      observer?.disconnect();
      window.removeEventListener("resize", schedule);
      window.removeEventListener(UI_SCALE_EVENT, schedule);
      el.removeEventListener("animationend", schedule);
      el.removeEventListener("transitionend", schedule);
      root.style.removeProperty(name);
      // A neighbour may now take the room this panel gave back.
      if (slots.size > 0) schedule();
    };
    // `measure` to zwykle funkcja inline - celowo poza zależnościami (liczy z prostokąta).
  }, [el, name, enabled]);
}
