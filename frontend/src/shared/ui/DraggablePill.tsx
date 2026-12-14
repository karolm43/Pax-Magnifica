import { useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { useBlockingSceneOpen } from "@/hooks/useBlockingScene";
import { usePillKey, usePillTray } from "./PillTray";

/** Przesunięcie kursora (px), od którego gest to przeciągnięcie, a nie klik. */
const DRAG_SLOP = 4;

/**
 * Pigułka zminimalizowanego okna (Decisions, okna ``AppModal minimizable``, dok karty
 * strategii): klik przywraca okno, przeciągnięcie przesuwa pigułkę (``useDraggablePanel``,
 * pozycja zapamiętana pod ``storageKey``).
 *
 * `tray` (T-0457): until the player drags it, the pill sits in the shared pill tray
 * (`PillTray`) next to the other window pills instead of on top of them; once dragged it leaves
 * the tray and stands at its own stored position (`storageKey` is one key per window; a second
 * live pill with the same key gets `#2`, see `usePillKey`).
 */
export function DraggablePill({
  storageKey,
  className,
  title,
  onRestore,
  tray = false,
  children,
}: {
  storageKey: string;
  className: string;
  title: string;
  onRestore: () => void;
  tray?: boolean;
  children: ReactNode;
}) {
  // A blocking scene owns the screen (T-0490/T-0515): a pill underneath is inert -
  // announced as disabled and ignoring clicks/drags - so it cannot restore its window
  // over the scene. `aria-disabled` (not `disabled`) keeps it discoverable by keyboard.
  const sceneBlocked = useBlockingSceneOpen();
  const ownKey = usePillKey(storageKey);
  // Until the pill-key claim lands the pill renders nothing (T-0521 attempt 2): the inner
  // component below is what mounts `useDraggablePanel`, which reads the stored position at
  // mount - mounting it with an unsettled key (`null`, or a base a same-commit sibling also
  // claimed) would read the wrong window's spot. `key={ownKey}` remounts the inner pill if
  // the claimed key ever changes, so the stored spot always matches the final key.
  if (ownKey === null) return null;
  return (
    <DraggablePillInner
      key={ownKey}
      ownKey={ownKey}
      sceneBlocked={sceneBlocked}
      className={className}
      title={title}
      onRestore={onRestore}
      tray={tray}
    >
      {children}
    </DraggablePillInner>
  );
}

function DraggablePillInner({
  ownKey,
  sceneBlocked,
  className,
  title,
  onRestore,
  tray = false,
  children,
}: {
  ownKey: string;
  sceneBlocked: boolean;
  className: string;
  title: string;
  onRestore: () => void;
  tray?: boolean;
  children: ReactNode;
}) {
  const drag = useDraggablePanel(ownKey);
  const start = useRef<{ x: number; y: number } | null>(null);
  const inTray = tray && !drag.isMoved;
  // A dragged-out pill lets go of the tray, so the last one out leaves no empty tray behind.
  const trayEl = usePillTray(inTray);
  // The tray exists after the first layout pass; the pill waits for it rather than flashing
  // at the wrong spot.
  if (inTray && !trayEl) return null;

  return createPortal(
    <button
      type="button"
      ref={drag.ref}
      className={className}
      data-draggable-panel
      data-dragging={drag.isDragging || undefined}
      // Przesunięta pigułka stoi od lewego-górnego rogu - bez centrowania i wjazdu z CSS.
      style={{
        ...drag.style,
        ...(drag.isMoved ? { transform: "none", animation: "none" } : {}),
        touchAction: "none",
      }}
      title={`${title} · drag to move`}
      aria-disabled={sceneBlocked || undefined}
      onPointerDown={(event) => {
        if (sceneBlocked) return;
        start.current = { x: event.clientX, y: event.clientY };
        drag.onHandlePointerDown(event);
      }}
      onClick={(event) => {
        if (sceneBlocked) return;
        const from = start.current;
        start.current = null;
        const moved =
          from !== null &&
          Math.hypot(event.clientX - from.x, event.clientY - from.y) > DRAG_SLOP;
        if (!moved) onRestore();
      }}
    >
      {children}
    </button>,
    inTray && trayEl ? trayEl : document.body,
  );
}
