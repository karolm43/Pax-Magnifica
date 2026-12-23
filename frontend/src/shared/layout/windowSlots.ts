/**
 * Window slots (T-0738): every floating window over the map opens in one named slot with a
 * fixed default place. Dragging the window stores the new place under that slot, so the next
 * window of the same slot opens where the player left it (user decision 2026-12-19: "the slot
 * remembers"). All saved positions live under one key family, and `resetAllWindowPositions()`
 * puts every window (and minimized pill) back at its default place without a reload.
 *
 * Positions are layout px (T-0703 UI scale), the same space as `style.left/top` and the
 * floating-window `translate` offset. The window hooks clamp/refit them to the viewport.
 */

export type WindowSlotId =
  | "decision"
  | "action"
  | "move-route"
  | "response"
  | "phase"
  | "decisions-column"
  | "turn-cards"
  | "turn-actions"
  | "game-state"
  | "chat"
  | "chess-clock";

export const WINDOW_SLOTS: readonly WindowSlotId[] = [
  "decision",
  "action",
  "move-route",
  "response",
  "phase",
  "decisions-column",
  "turn-cards",
  "turn-actions",
  "game-state",
  "chat",
  "chess-clock",
];

/** The reaction banner remembers its place like a slot, but its default is the top slot above the columns. */
export type MovableSlotId = WindowSlotId | "reaction";

export type SlotPosition = { x: number; y: number };

/** Key prefix of one slot's saved position: `windowSlot.v1:<slotId>`. */
export const WINDOW_SLOT_KEY_PREFIX = "windowSlot.v1:";

/** Prefix of a minimized pill's own per-label key (`DraggablePill` / `PillTray`). */
const PILL_KEY_PREFIX = "minimizedPill.pos.";

/** Prefix of the old floating-window keys (`ds.floating.<title>`, dropped, not migrated). */
const LEGACY_FLOATING_KEY_PREFIX = "ds.floating.";

/** The ten old `useDraggablePanel` keys (dropped on first load and by reset). */
export const LEGACY_PANEL_KEYS: readonly string[] = [
  "decisionCenter.pos.v2",
  "ti4_tactical_window_pos",
  "moveRouteBox.pos.v1",
  "ti4_space_cannon_response_pos",
  "statusPanel.pos.v3",
  "turnControls.cardZone.pos",
  "turnControls.actionZone.pos",
  "ti4_game_state_panel_pos",
  "panel:chat",
  "chessClock.pos",
];

/**
 * Pairs of slots that are never open in one browser at the same time, so their default places
 * may overlap (T-0740 / T-0741 read this; adding a pair needs its one-line reason here).
 */
export const EXCLUSIVE_SLOT_PAIRS: readonly (readonly [WindowSlotId, WindowSlotId])[] = [
  // The status phase has no tactical action.
  ["action", "phase"],
  // The status phase has no Space Cannon Offense response window.
  ["response", "phase"],
  // A movement route box exists only inside a tactical action.
  ["move-route", "phase"],
  // The Decisions column shrinks to its bar while a ds window is open (DecisionColumn.tsx, T-0435).
  ["decision", "decisions-column"],
  // The status panel is a phase window: the Decisions column waits as its bar (T-0435).
  ["phase", "decisions-column"],
  // The tactical window is the active seat's, the response window only a non-active seat's.
  ["action", "response"],
  // A route draft belongs to the active seat's tactical action; the response is a non-active seat's.
  ["move-route", "response"],
];

/**
 * Waiting windows the `decision` slot may cover (user decision 2026-12-19, T-0740 option 1).
 * Below 2560x1440 the centre column can be narrower than a readable decision window; the
 * decision window then keeps its minimum (~720 px, `--slot-decision-min` in
 * `styles/windowSlots.css`) and grows left over these slots - the player answers the decision
 * first, these wait behind it. It never covers any other slot, the top bar or the banner slot.
 * T-0741's geometric check allows a `decision` box to intersect exactly these slots.
 */
export const DECISION_MAY_COVER: readonly WindowSlotId[] = [
  "action",
  "response",
  "move-route",
  "phase",
  "game-state",
  "chat",
];

/**
 * Class of the floating decision window's full-screen frame (`AppModal floating`): the
 * `decision` slot's place in `styles/windowSlots.css` keys on it.
 */
export const WINDOW_SLOT_DECISION_CLASS = "window-slot-decision";

/** localStorage key of one slot's saved position. */
export function slotStorageKey(slot: MovableSlotId): string {
  return `${WINDOW_SLOT_KEY_PREFIX}${slot}`;
}

/** Whether `value` is a usable stored position (finite layout px). */
function isPosition(value: unknown): value is SlotPosition {
  if (!value || typeof value !== "object") return false;
  const { x, y } = value as { x?: unknown; y?: unknown };
  return (
    typeof x === "number" &&
    typeof y === "number" &&
    Number.isFinite(x) &&
    Number.isFinite(y)
  );
}

/** Parse one JSON entry; corrupt, missing or non-finite values give null (the default place). */
function parseStoredPosition(raw: string | null): SlotPosition | null {
  if (!raw) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    return isPosition(parsed) ? { x: parsed.x, y: parsed.y } : null;
  } catch {
    return null;
  }
}

type Listener = () => void;

const slotListeners = new Map<MovableSlotId, Set<Listener>>();
const resetListeners = new Set<Listener>();

function notifySlot(slot: MovableSlotId): void {
  const listeners = slotListeners.get(slot);
  if (!listeners) return;
  for (const listener of [...listeners]) listener();
}

/**
 * Subscribe to changes of one slot (a drag finished, a reset cleared it). Returns the
 * unsubscribe function, so a mounted window can react without a reload.
 */
export function subscribeWindowSlot(slot: MovableSlotId, listener: Listener): () => void {
  let listeners = slotListeners.get(slot);
  if (!listeners) {
    listeners = new Set();
    slotListeners.set(slot, listeners);
  }
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) slotListeners.delete(slot);
  };
}

/** Subscribe to `resetAllWindowPositions()` (the per-pill keyed entry point uses this). */
export function subscribeWindowPositionsReset(listener: Listener): () => void {
  resetListeners.add(listener);
  return () => {
    resetListeners.delete(listener);
  };
}

/** The saved position of a slot, or null for the window's default place. */
export function readSlotPosition(slot: MovableSlotId): SlotPosition | null {
  try {
    return parseStoredPosition(localStorage.getItem(slotStorageKey(slot)));
  } catch {
    /* storage unavailable - no saved position, the default applies */
    return null;
  }
}

/** Save a slot's position (layout px). A failing localStorage only loses persistence. */
export function writeSlotPosition(slot: MovableSlotId, position: SlotPosition): void {
  if (!isPosition(position)) return;
  try {
    localStorage.setItem(slotStorageKey(slot), JSON.stringify(position));
  } catch (error) {
    console.warn("Failed to save the window slot position:", error);
  }
  notifySlot(slot);
}

/** Clear one slot's saved position (back to its default place). */
export function clearSlotPosition(slot: MovableSlotId): void {
  try {
    localStorage.removeItem(slotStorageKey(slot));
  } catch (error) {
    console.warn("Failed to clear the window slot position:", error);
  }
  notifySlot(slot);
}

/** Remove every key that belongs to a saved window position (slots, pills, legacy keys). */
function clearAllStoredPositions(): void {
  try {
    const keys: string[] = [];
    for (let i = 0; i < localStorage.length; i += 1) {
      const key = localStorage.key(i);
      if (key !== null) keys.push(key);
    }
    for (const key of keys) {
      const isSlot = key.startsWith(WINDOW_SLOT_KEY_PREFIX);
      const isPill = key.startsWith(PILL_KEY_PREFIX);
      const isLegacy =
        key.startsWith(LEGACY_FLOATING_KEY_PREFIX) || LEGACY_PANEL_KEYS.includes(key);
      if (isSlot || isPill || isLegacy) localStorage.removeItem(key);
    }
  } catch (error) {
    console.warn("Failed to clear the saved window positions:", error);
  }
}

/**
 * Put every window and minimized pill back at its default place without a reload: clears every
 * slot key, every pill key and the legacy keys, then notifies mounted windows.
 */
export function resetAllWindowPositions(): void {
  clearAllStoredPositions();
  for (const slot of [...WINDOW_SLOTS, "reaction"] as const) notifySlot(slot);
  for (const listener of [...resetListeners]) listener();
}

/** Flag of the one-time legacy cleanup (the old keys are dropped, never migrated). */
export const LEGACY_CLEANUP_FLAG_KEY = "windowSlot.legacyCleanup.v1";

/** Remove the legacy keys (old floating and panel keys) - never touches pills or slots. */
function removeLegacyKeys(): void {
  try {
    const keys: string[] = [];
    for (let i = 0; i < localStorage.length; i += 1) {
      const key = localStorage.key(i);
      if (key !== null) keys.push(key);
    }
    for (const key of keys) {
      if (key.startsWith(LEGACY_FLOATING_KEY_PREFIX) || LEGACY_PANEL_KEYS.includes(key)) {
        localStorage.removeItem(key);
      }
    }
  } catch {
    /* storage unavailable - nothing to clean */
  }
}

/**
 * One-time cleanup on first load (T-0738): old per-title / per-window keys are dropped, not
 * migrated - everyone starts from the defaults. Does not touch saved pill positions (pills keep
 * their own keys; reset clears them). Safe to call repeatedly.
 */
export function cleanupLegacyWindowPositionsOnce(): void {
  try {
    if (localStorage.getItem(LEGACY_CLEANUP_FLAG_KEY)) return;
    removeLegacyKeys();
    localStorage.setItem(LEGACY_CLEANUP_FLAG_KEY, "1");
  } catch {
    /* storage unavailable - nothing to clean */
  }
}

// Runs when the store loads (the hooks/overlays import it), i.e. on the app's first load.
cleanupLegacyWindowPositionsOnce();
