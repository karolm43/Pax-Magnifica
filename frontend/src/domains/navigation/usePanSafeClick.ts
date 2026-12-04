import { useRef, type MouseEvent, type PointerEvent } from "react";

/** A press that moved further than this was meant for the map (panning), not for the button. */
const PAN_DISTANCE = 6;

/**
 * Click handlers for a button that lies on the board: the map pans under the same press, so a
 * press that travelled is a pan even when it ends where it began. The keyboard always clicks.
 */
export function usePanSafeClick(onClick: (event: MouseEvent) => void) {
  const press = useRef({ x: 0, y: 0, travelled: false });
  return {
    onPointerDown: (event: PointerEvent) => {
      press.current = { x: event.clientX, y: event.clientY, travelled: false };
    },
    onPointerMove: (event: PointerEvent) => {
      const { x, y } = press.current;
      if (event.buttons !== 0 && Math.hypot(event.clientX - x, event.clientY - y) > PAN_DISTANCE) {
        press.current.travelled = true;
      }
    },
    onClick: (event: MouseEvent) => {
      const { x, y, travelled } = press.current;
      const byKeyboard = event.detail === 0;
      press.current.travelled = false;
      if (!byKeyboard) {
        if (travelled || Math.hypot(event.clientX - x, event.clientY - y) > PAN_DISTANCE) return;
      }
      onClick(event);
    },
  };
}
