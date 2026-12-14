import { isValidElement, useLayoutEffect, useState, type ReactNode } from "react";
import styles from "./AppModal.module.css";

/**
 * The one tray of window pills at the default spot over the hand dock (T-0457): a fixed flex
 * row, created in `document.body` when the first pill needs it and removed with the last one.
 * Every pill that the player has not dragged (minimized `AppModal`, strategy `PromptDock`,
 * "Open production") is portalled into it, so pills line up side by side instead of sitting on
 * top of each other. A dragged pill leaves the tray and stands at its own stored position.
 */
let tray: HTMLElement | null = null;
let users = 0;

function acquireTray(): HTMLElement {
  if (!tray) {
    tray = document.createElement("div");
    tray.className = styles.tray;
    tray.setAttribute("data-pill-tray", "");
    tray.setAttribute("role", "group");
    tray.setAttribute("aria-label", "Minimized windows");
    document.body.appendChild(tray);
  }
  users += 1;
  return tray;
}

function releaseTray(): void {
  users -= 1;
  if (users <= 0 && tray) {
    tray.remove();
    tray = null;
    users = 0;
  }
}

/** The shared pill tray while the caller is mounted (null before the first layout pass). */
export function usePillTray(enabled = true): HTMLElement | null {
  const [el, setEl] = useState<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (!enabled) return;
    setEl(acquireTray());
    return () => {
      releaseTray();
      setEl(null);
    };
  }, [enabled]);
  return el;
}

/**
 * Stored position of one window's pill: a key per window, so dragging one moves only it. The
 * key comes from the window label, not from the runtime window id of `useWindowStack`: that id
 * is a counter that changes every session, so a position stored under it could never be found
 * again after a reload. Two live pills with the same base key are kept apart by `usePillKey`.
 */
export function pillStorageKey(windowLabel: string): string {
  return `minimizedPill.pos.v2:${windowLabel}`;
}

/**
 * Plain text of a window label for its pill key: a string as is, the text of simple markup
 * (`<b>Title</b>`), or "Window" when the label renders through a component with no text props.
 */
export function labelText(node: ReactNode): string {
  const text = collectText(node).replace(/\s+/g, " ").trim();
  return text || "Window";
}

function collectText(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(collectText).join(" ");
  if (isValidElement<{ children?: ReactNode }>(node)) return collectText(node.props.children);
  return "";
}

/**
 * Moves keyboard focus to the first focusable control inside `container` (T-0515):
 * restoring a minimized window from its pill must land the keyboard player inside the
 * window, not back on the page body (the pill unmounts as the window returns).
 * Returns whether a control was focused.
 */
const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), ' +
  'select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function focusFirstFocusable(container: HTMLElement): boolean {
  const el = container.querySelector<HTMLElement>(FOCUSABLE_SELECTOR);
  if (!el) return false;
  el.focus();
  return document.activeElement === el;
}

/** Storage keys held by mounted pills (key -> number of holders). */
const liveKeys = new Map<string, number>();

/**
 * This pill's own storage key: `base`, or `base#2`, `base#3`... when a pill already mounted
 * holds `base` (two windows with the same label, or several windows whose title is not text and
 * fall back to "Window"). The suffix is picked once at mount, so a pill never changes key while
 * mounted, and it is deterministic (the second same-named window always gets `#2`), so its
 * stored spot is found again the next time. Returns `null` until the claim lands.
 *
 * The claim is taken in a layout effect, not in a `useState` initializer (T-0521 attempt 2):
 * an initializer side effect leaks under StrictMode (the discarded double render's claim is
 * never released, and the effect unmount/remount would release the committed claim without
 * re-claiming), voiding uniqueness in the dev build the game is actually played in. Layout
 * effects of siblings run in tree order within a commit, so two pills created together still
 * claim atomically - the first takes `base`, the second `base#2` - and the cleanup/release +
 * setup/re-claim pair survives StrictMode's simulated remount with no drift: a remounted pill
 * whose key was released takes the first free number again (`base` when it is free).
 */
export function usePillKey(base: string): string | null {
  const [key, setKey] = useState<string | null>(null);
  useLayoutEffect(() => {
    let candidate = base;
    for (let n = 2; liveKeys.has(candidate); n += 1) candidate = `${base}#${n}`;
    liveKeys.set(candidate, (liveKeys.get(candidate) ?? 0) + 1);
    setKey(candidate);
    return () => {
      const left = (liveKeys.get(candidate) ?? 1) - 1;
      if (left > 0) liveKeys.set(candidate, left);
      else liveKeys.delete(candidate);
    };
  }, [base]);
  return key;
}
