import { useEffect, useState } from "react";

/*
 * STREFA DECYZJI (`docs/archive/PLAN_OKNA_DECYZJI.md`, U3): okna, w których gracz właśnie decyduje, oznaczają
 * swój korzeń atrybutem w DOM, a reszta interfejsu im ustępuje (zasada 5: „Nic nie zasłania okna
 * decyzji”). Atrybut zamiast wspólnego stanu - okna żyją w różnych domenach (oferty, faza statusu,
 * Rada, karty strategii), a ten sam wzorzec ma już `data-fullscreen-overlay`.
 *
 * - `data-decision-zone`  - każde okno decyzji (rama `DecisionFrame`, panel fazy statusu, Rada,
 *   okno karty strategii). Dymki mapy go nie zasłaniają, dok ręki zwija się, gdy na nie wchodzi,
 *   baner okna reakcji przenosi się na górę ekranu.
 * - `data-phase-window`   - okno FAZY (status, agenda, karta strategii). Gdy jest otwarte, centrum
 *   „Decisions” nie otwiera drugiego okna: zwija się do pastylki z licznikiem „+N”.
 */
export const DECISION_ZONE_SELECTOR = "[data-decision-zone]";
export const PHASE_WINDOW_SELECTOR = "[data-phase-window]";
export const FULLSCREEN_OVERLAY_SELECTOR = "[data-fullscreen-overlay]";

/** Atrybuty korzenia okna decyzji (rozwijane w JSX: `<div {...DECISION_ZONE}>`). */
export const DECISION_ZONE = { "data-decision-zone": "" } as const;
/** Okno fazy jest zawsze też oknem decyzji. */
export const PHASE_WINDOW = { "data-phase-window": "", "data-decision-zone": "" } as const;

/**
 * Okno pełnoekranowe, które NIE zwija doku ręki (walka i inwazja przez portal sceny
 * `#ds-scene-portal-root`, produkcja stacjonarnie w `#root` na warstwie grantu - decyzja
 * użytkownika 2026-12-09, produkcja T-0877): ręka wygląda i działa tam jak w reszcie gry,
 * więc karty akcji można zagrać w oknie walki, a planety płacą za zamówienie w produkcji.
 * Rozwijane w JSX razem z `data-fullscreen-overlay`: `{...KEEPS_HAND}`.
 */
export const KEEPS_HAND_ATTRIBUTE = "data-keeps-hand";
export const KEEPS_HAND = { "data-keeps-hand": "" } as const;
/** A battle keeps the hand folded to its header; opening it there is temporary (T-0877, user decision 2026-12-24). */
export const FOLDS_HAND = { "data-folds-hand": "" } as const;
export const FOLDS_HAND_SELECTOR = "[data-folds-hand]";
/** Okna pełnoekranowe, które zasłaniają dok: każde BEZ znacznika `KEEPS_HAND`. */
export const HAND_COVERING_OVERLAY_SELECTOR = `${FULLSCREEN_OVERLAY_SELECTOR}:not([${KEEPS_HAND_ATTRIBUTE}])`;

/** Czy w dokumencie jest element pasujący do selektora (śledzi montowanie i atrybuty). */
export function useDomPresence(selector: string): boolean {
  // The first read is right at mount (a dock mounting under an already-open battle starts
  // folded); a battle opened later folds through the observer below, after its first frame.
  const [present, setPresent] = useState(
    () => typeof document !== "undefined" && document.querySelector(selector) !== null,
  );
  useEffect(() => {
    const check = () => setPresent(document.querySelector(selector) !== null);
    check();
    const observer = new MutationObserver(check);
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      // Every attribute a presence selector may key on must be listed here, or a change of THAT
      // flag alone (a window collapsing, its tutorial id moving) is never re-checked (T-0520
      // attempt 2: the strategy slot's selector reads data-collapsed + data-tutorial-id).
      attributeFilter: [
        "data-decision-zone",
        "data-phase-window",
        "data-fullscreen-overlay",
        "data-keeps-hand",
        "data-folds-hand",
        "data-collapsed",
        "data-tutorial-id",
        "data-reaction-window",
        "data-row",
      ],
    });
    return () => observer.disconnect();
  }, [selector]);
  return present;
}

export type Box = { left: number; top: number; right: number; bottom: number };

/** Czy dwa prostokąty (współrzędne ekranu) mają część wspólną o niezerowym polu. */
export function boxesOverlap(a: Box, b: Box): boolean {
  return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
}

/**
 * Czy jakieś okno decyzji nachodzi na prostokąt `box` (pomija elementy wewnątrz `ignore`, np.
 * sam dok ręki). Okna z zerowym rozmiarem (niewyrenderowane, `display: contents`) się nie liczą.
 */
export function decisionZoneOverlaps(box: Box, ignore?: Element | null): boolean {
  for (const el of document.querySelectorAll(DECISION_ZONE_SELECTOR)) {
    if (ignore && ignore.contains(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (boxesOverlap(box, r)) return true;
  }
  return false;
}
