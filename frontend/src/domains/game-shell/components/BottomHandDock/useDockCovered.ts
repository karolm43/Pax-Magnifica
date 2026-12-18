import { useEffect, useRef, useState } from "react";
import {
  HAND_COVERING_OVERLAY_SELECTOR,
  decisionZoneOverlaps,
} from "@/hooks/useDecisionZone";
import {
  clientToLayoutPx,
  layoutToClientPx,
  layoutViewportSize,
} from "@/utils/layoutViewport";

/** Wysokość rozwiniętego doku, zanim pierwszy raz go zmierzymy (wachlarz kart + pasek). */
const FALLBACK_OPEN_HEIGHT = 220;

/**
 * Czy dok ręki ma ustąpić (start zwinięty, rozwinięcie tylko chwilowe):
 * - otwarte okno pełnoekranowe (Rada, produkcja… - `data-fullscreen-overlay`), chyba że okno
 *   jawnie zostawia rękę w spokoju (`data-keeps-hand`: walka, inwazja - ręka działa tam jak
 *   w reszcie gry),
 * - okno decyzji (`data-decision-zone`, U3) wchodzi na miejsce ROZWINIĘTEGO doku.
 *
 * Zasłonięcie liczymy względem wysokości rozwiniętego doku (zapamiętanej, gdy był otwarty), a nie
 * bieżącej - inaczej zwinięcie odsłaniałoby okno i dok rozwijałby się z powrotem (miganie).
 */
export function useDockCovered(dockNode: HTMLElement | null): boolean {
  const [covered, setCovered] = useState(false);
  const openTop = useRef<number | null>(null);

  useEffect(() => {
    let frame = 0;
    const check = () => {
      frame = 0;
      if (document.querySelector(HAND_COVERING_OVERLAY_SELECTOR)) {
        setCovered(true);
        return;
      }
      if (!dockNode) {
        setCovered(false);
        return;
      }
      const rect = dockNode.getBoundingClientRect();
      // The remembered open top is cached in layout px (T-0703 review), so a
      // scale change cannot leave it in the old scale's client px.
      if (dockNode.hasAttribute("data-open")) openTop.current = clientToLayoutPx(rect.top);
      const topLayout =
        openTop.current ?? layoutViewportSize().height - FALLBACK_OPEN_HEIGHT;
      // decisionZoneOverlaps compares client rects, so the box goes back to client px.
      const top = layoutToClientPx(topLayout);
      setCovered(
        decisionZoneOverlaps(
          { left: rect.left, right: rect.right, top, bottom: window.innerHeight },
          dockNode,
        ),
      );
    };
    // Przesuwanie okien zmienia ich `style` w każdej klatce - liczymy najwyżej raz na klatkę.
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(check);
    };
    check();
    const observer = new MutationObserver(schedule);
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["style", "data-decision-zone", "data-fullscreen-overlay", "data-keeps-hand"],
    });
    window.addEventListener("resize", schedule);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", schedule);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [dockNode]);

  return covered;
}
