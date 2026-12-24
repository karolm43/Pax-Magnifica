import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties, PointerEvent as ReactPointerEvent } from "react";
import {
  clientRectToLayoutRect,
  clientToLayoutPx,
  layoutViewportSize,
} from "@/utils/layoutViewport";
import {
  clearSlotPosition,
  readSlotPosition,
  subscribeWindowPositionsReset,
  subscribeWindowSlot,
  writeSlotPosition,
  type MovableSlotId,
} from "@/shared/layout/windowSlots";

/**
 * Pozycja panelu (piksele od lewego-górnego rogu obszaru planszy). Null = jeszcze
 * nieprzesunięty (panel trzyma pozycję domyślną z CSS).
 */
type Position = { x: number; y: number } | null;

type DraggablePanel = {
  /** Styl do nałożenia na panel (position/left/top albo pusty, gdy domyślny). */
  style: CSSProperties;
  /** Handler na uchwyt przeciągania (nagłówek panelu). */
  onHandlePointerDown: (event: ReactPointerEvent) => void;
  /** Czy panel jest właśnie przeciągany (do wyłączenia animacji/zaznaczania). */
  isDragging: boolean;
  /** Reset pozycji do domyślnej (np. dwuklik na uchwycie). */
  reset: () => void;
  /** Ref na element panelu - włącza dopasowanie pozycji do okna przy zmianie rozmiaru. */
  ref: (el: HTMLElement | null) => void;
  /** Zamontowany element panelu (null przed montażem) - np. do slotów HUD (useHudMetric). */
  el: HTMLElement | null;
  /** Czy gracz przesunął panel z domyślnego miejsca (wtedy panel zwalnia swój slot HUD). */
  isMoved: boolean;
};

/** Ile pikseli od góry panelu (pasek uchwytu) musi zostać w oknie - reszta może zjechać niżej. */
const HANDLE_STRIP = 48;

/** A position store behind the hook: a named slot, or one pill's own key. */
type PositionStore = {
  read: () => Position;
  write: (next: Position) => void;
  subscribe: (listener: () => void) => () => void;
};

function samePosition(a: Position, b: Position): boolean {
  if (a === null || b === null) return a === b;
  return a.x === b.x && a.y === b.y;
}

/** Per-key read for `DraggablePill` (its own key, tolerant of corrupt/missing entries). */
function readKeyedPosition(storageKey: string): Position {
  try {
    const raw = localStorage.getItem(storageKey);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { x?: unknown; y?: unknown };
    if (
      typeof parsed.x === "number" &&
      typeof parsed.y === "number" &&
      Number.isFinite(parsed.x) &&
      Number.isFinite(parsed.y)
    ) {
      return { x: parsed.x, y: parsed.y };
    }
  } catch {
    /* uszkodzony/niedostępny wpis — wracamy do domyślnej pozycji */
  }
  return null;
}

function writeKeyedPosition(storageKey: string, next: Position): void {
  try {
    if (next) localStorage.setItem(storageKey, JSON.stringify(next));
    else localStorage.removeItem(storageKey);
  } catch (error) {
    console.warn("Failed to save the panel position:", error);
  }
}

/**
 * Czyni panel przesuwalnym myszą/dotykiem za uchwyt (nagłówek). Pozycja jest
 * zapamiętywana w ``localStorage`` w slotem okna (``WindowSlotId``, patrz
 * ``shared/layout/windowSlots.ts``) - slot pamięta miejsce gracza, więc kolejne okno
 * tego slotu otwiera się tam samo. Dopóki użytkownik nie przesunie panelu, zwracany
 * ``style`` jest pusty i panel trzyma pozycję z CSS (lewy-górny róg planszy). Panel
 * jest utrzymywany w granicach okna, żeby nie uciekł poza ekran.
 */
export function useDraggablePanel(slot: MovableSlotId): DraggablePanel {
  const store = useMemo<PositionStore>(
    () => ({
      read: () => readSlotPosition(slot),
      write: (next) => {
        if (next) writeSlotPosition(slot, next);
        else clearSlotPosition(slot);
      },
      subscribe: (listener) => subscribeWindowSlot(slot, listener),
    }),
    [slot],
  );
  return useDraggableStore(store);
}

/**
 * Sibling entry point for minimized pills (`DraggablePill`): they are not window slots and
 * keep their own per-label key (`minimizedPill.pos.v2:<label>`), but still jump back to their
 * default place when `resetAllWindowPositions()` runs.
 */
export function useDraggablePill(storageKey: string): DraggablePanel {
  const store = useMemo<PositionStore>(
    () => ({
      read: () => readKeyedPosition(storageKey),
      write: (next) => writeKeyedPosition(storageKey, next),
      subscribe: (listener) => subscribeWindowPositionsReset(listener),
    }),
    [storageKey],
  );
  return useDraggableStore(store);
}

function useDraggableStore(store: PositionStore): DraggablePanel {
  const [position, setPosition] = useState<Position>(() => store.read());
  const [isDragging, setIsDragging] = useState(false);
  // Element panelu trzymany w state: panel może się zamontować później niż hook
  // (np. TurnControls renderuje się warunkowo), a efekt ma się wtedy przepiąć.
  const [panelEl, setPanelEl] = useState<HTMLElement | null>(null);

  // Offset kursora względem rogu panelu + rozmiar panelu (do trzymania w oknie).
  const dragRef = useRef<{
    offsetX: number;
    offsetY: number;
    width: number;
    height: number;
  } | null>(null);

  const persist = store.write;

  // Reset z Settings albo zmiana slotu przez inne okno: wczytaj zapisane miejsce ponownie
  // bez przeładowania (nie zależy od tego, które okno było zamontowane pierwsze).
  useEffect(
    () =>
      store.subscribe(() => {
        const next = store.read();
        setPosition((current) => (samePosition(current, next) ? current : next));
      }),
    [store],
  );

  const clampToViewport = useCallback(
    (x: number, y: number): { x: number; y: number } => {
      const drag = dragRef.current;
      const margin = 4;
      const w = drag?.width ?? 300;
      const h = drag?.height ?? HANDLE_STRIP;
      // CAŁY panel (przyciski, nie tylko pasek) zostaje na ekranie; panel wyższy od okna
      // trzyma górę (uchwyt) w zasięgu.
      const viewport = layoutViewportSize();
      const maxX = Math.max(margin, viewport.width - w - margin);
      const maxY = Math.max(margin, viewport.height - h - margin);
      return {
        x: Math.min(Math.max(margin, x), maxX),
        y: Math.min(Math.max(margin, y), maxY),
      };
    },
    [],
  );

  useEffect(() => {
    if (!isDragging) return;

    // Na czas przeciągania wyłączamy zaznaczanie tekstu/kafelków na całej stronie
    // (inaczej kursor „maluje" zaznaczenie po mapie).
    const previousUserSelect = document.body.style.userSelect;
    document.body.style.userSelect = "none";
    window.getSelection()?.removeAllRanges();

    const handleMove = (event: PointerEvent) => {
      const drag = dragRef.current;
      if (!drag) return;
      const next = clampToViewport(
        clientToLayoutPx(event.clientX) - drag.offsetX,
        clientToLayoutPx(event.clientY) - drag.offsetY,
      );
      setPosition(next);
    };

    const handleUp = () => {
      setIsDragging(false);
      setPosition((current) => {
        persist(current);
        return current;
      });
    };

    window.addEventListener("pointermove", handleMove);
    window.addEventListener("pointerup", handleUp);
    window.addEventListener("pointercancel", handleUp);
    return () => {
      document.body.style.userSelect = previousUserSelect;
      window.removeEventListener("pointermove", handleMove);
      window.removeEventListener("pointerup", handleUp);
      window.removeEventListener("pointercancel", handleUp);
    };
  }, [isDragging, clampToViewport, persist]);

  const onHandlePointerDown = useCallback((event: ReactPointerEvent) => {
    // Tylko lewy przycisk; pomijamy klik w interaktywne elementy nagłówka
    // (np. przycisk zwijania) — tam drag by przeszkadzał.
    if (event.button !== 0) return;
    const target = event.target as HTMLElement;
    if (target.closest("[data-no-drag]")) return;
    // Zapobiega startowi zaznaczania tekstu już na pointerdown.
    event.preventDefault();

    // Panel = najbliższy przodek z atrybutem data-draggable-panel (sam panel).
    const handle = event.currentTarget as HTMLElement;
    const panel = handle.closest("[data-draggable-panel]");
    const rect = (panel ?? handle).getBoundingClientRect();
    // Stored drag state is layout px (T-0703): the position is written to
    // `style.left/top` and persisted, so client coords are divided by the scale.
    dragRef.current = {
      offsetX: clientToLayoutPx(event.clientX - rect.left),
      offsetY: clientToLayoutPx(event.clientY - rect.top),
      width: clientToLayoutPx(rect.width),
      height: clientToLayoutPx(rect.height),
    };
    setIsDragging(true);
  }, []);

  const reset = useCallback(() => {
    setPosition(null);
    persist(null);
  }, [persist]);

  // Dopasowanie do okna: gdy okno się zmniejszy albo panel urośnie/zmaleje (np. inna
  // liczba przycisków), zapisana pozycja mogłaby wypchnąć panel poza ekran. Wtedy
  // przycinamy POZYCJĘ BIEŻĄCĄ (bez zapisu - po powiększeniu okna wraca zapisane
  // miejsce po przeładowaniu, a następny drag i tak zapisze nową).
  const hasPosition = position !== null;
  useEffect(() => {
    if (!hasPosition || !panelEl) return;
    const fit = () => {
      if (dragRef.current) return;
      const rect = clientRectToLayoutRect(panelEl.getBoundingClientRect());
      const viewport = layoutViewportSize();
      setPosition((current) => {
        if (!current) return current;
        const margin = 4;
        const maxX = Math.max(margin, viewport.width - rect.width - margin);
        const maxY = Math.max(margin, viewport.height - rect.height - margin);
        const x = Math.min(Math.max(margin, current.x), maxX);
        const y = Math.min(Math.max(margin, current.y), maxY);
        return x === current.x && y === current.y ? current : { x, y };
      });
    };
    fit();
    window.addEventListener("resize", fit);
    const observer =
      typeof ResizeObserver !== "undefined" ? new ResizeObserver(fit) : null;
    observer?.observe(panelEl);
    return () => {
      window.removeEventListener("resize", fit);
      observer?.disconnect();
    };
  }, [hasPosition, panelEl]);

  const style: CSSProperties = position
    ? {
        position: "fixed",
        left: position.x,
        top: position.y,
        // Never over the top bar and the tokens hanging below it, also at a remembered place (T-0877).
        marginTop: `max(0px, calc(var(--map-viewport-top, 0px) - ${position.y}px))`,
        // KLUCZOWE: zdejmujemy CSS-owe ``bottom``/``right`` — inaczej przy ``fixed``
        // z jednoczesnym ``top`` i ``bottom`` (bez ``height``) panel rozciąga się
        // pionowo (bug „dok rośnie przy przesuwaniu"). Pozycjonujemy wyłącznie od
        // lewego-górnego rogu.
        right: "auto",
        bottom: "auto",
        // Góra panelu jest stała; zjechany niżej panel nie wychodzi poza ekran (przewija się
        // w środku, jeśli ma overflow), a uchwyt zostaje w zasięgu.
        maxHeight: `max(${HANDLE_STRIP * 2}px, calc(var(--vh-ui) - max(var(--map-viewport-top, 0px), ${position.y}px) - 8px))`,
      }
    : {};

  return {
    style,
    onHandlePointerDown,
    isDragging,
    reset,
    ref: setPanelEl,
    el: panelEl,
    isMoved: position !== null,
  };
}
