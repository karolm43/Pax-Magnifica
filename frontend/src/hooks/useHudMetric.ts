import { useEffect } from "react";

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
 */
export type HudMetric =
  | "--hud-gsp-bottom"
  | "--hud-left-w"
  | "--hud-right-w"
  | "--hud-action-top"
  | "--hud-card-top";

/** Wymiar panelu liczony z jego prostokąta i rozmiaru okna. */
export type HudMeasure = (rect: DOMRect) => number;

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
    (slot) => [slot, Math.max(0, Math.round(slot.measure(slot.el.getBoundingClientRect())))] as const,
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
    return () => {
      slots.delete(slot);
      observer?.disconnect();
      window.removeEventListener("resize", schedule);
      root.style.removeProperty(name);
      // A neighbour may now take the room this panel gave back.
      if (slots.size > 0) schedule();
    };
    // `measure` to zwykle funkcja inline - celowo poza zależnościami (liczy z prostokąta).
  }, [el, name, enabled]);
}
