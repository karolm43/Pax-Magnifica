import { useEffect, useRef } from "react";

/**
 * One Escape stack for the whole app.
 *
 * Before this, every menu, HUD and decision frame listened on `window` on its own, so one
 * Esc press closed a map menu AND declined a pending "may" ability. Now there is a single
 * capture-phase listener: the layer with the highest priority handles the key, calls
 * `preventDefault()` and stops the event; layers below never see it. Decisions sit lowest, so
 * anything transient on top of them is dismissed first.
 *
 * A window with a backdrop (`Modal`, `Drawer`) lies above the map scenes and the decisions, so
 * while one is open it owns Esc: those layers are passed over and the window closes itself. Only
 * a transient popup may sit on top of a window. Floating and full-screen game windows have no
 * backdrop: Esc = Skip keeps working next to them.
 */
export const ESCAPE_PRIORITY = {
  /** A pending offer/decision: Esc = Skip. Always the lowest layer. */
  decision: 0,
  /** Persistent HUD selections (multi-select, open toolbar panel). */
  hud: 10,
  /** Transient popups over the map (context menu, move draft). */
  transient: 20,
  /** Full-screen takeover that the user may dismiss (relic reveal, tutorial). */
  takeover: 30,
  /** Cinematics that Esc skips; only an open window (see above) goes first. */
  cinematic: 40,
} as const;

/**
 * Return `false` to pass the key to the next layer down (e.g. while a text field has focus);
 * any other return value (or none) means the layer consumed it.
 */
export type EscapeHandler = (event: KeyboardEvent) => boolean | void;

type Layer = { id: number; priority: number; handler: { current: EscapeHandler } };

const layers: Layer[] = [];
let nextId = 1;
let listening = false;

const OPEN_WINDOW = ".ds-modal-backdrop[data-open], .ds-drawer-backdrop[data-open]";

function onKeyDown(event: KeyboardEvent): void {
  if (event.key !== "Escape" || event.defaultPrevented) return;
  // Highest priority first; among equals, the most recently mounted wins.
  const ordered = [...layers].sort((a, b) => b.priority - a.priority || b.id - a.id);
  const windowOpen = document.querySelector(OPEN_WINDOW) !== null;
  for (const layer of ordered) {
    if (windowOpen && layer.priority !== ESCAPE_PRIORITY.transient) continue;
    if (layer.handler.current(event) === false) continue;
    event.preventDefault();
    event.stopImmediatePropagation();
    return;
  }
}

function ensureListener(): void {
  if (listening || typeof window === "undefined") return;
  window.addEventListener("keydown", onKeyDown, true);
  listening = true;
}

/** Registers an Escape layer while `enabled`. The handler may change every render. */
export function useEscapeLayer(
  priority: number,
  handler: EscapeHandler,
  enabled = true,
): void {
  const handlerRef = useRef<EscapeHandler>(handler);
  handlerRef.current = handler;

  useEffect(() => {
    if (!enabled) return;
    ensureListener();
    const layer: Layer = { id: nextId++, priority, handler: handlerRef };
    layers.push(layer);
    return () => {
      const index = layers.indexOf(layer);
      if (index >= 0) layers.splice(index, 1);
    };
  }, [priority, enabled]);
}
