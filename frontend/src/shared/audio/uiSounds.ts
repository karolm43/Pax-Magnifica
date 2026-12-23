/**
 * Interface sounds: exactly one shipped WAV per role in
 * `assets/extra/sfx/ui/<role>.wav` (our own renders, `scripts/render_ui_sounds.py`),
 * served under `/static/extra/sfx/ui/`. A file that is missing or fails to play
 * is silent — there is no synth fallback. Loudness lives in the files; the UI
 * channel trim is 1 (`audioSettings.ts`).
 *
 * `installUiSounds()` mounts ONE global listener each: a click on a
 * button/tab/link/control plays its sound (first match wins, see
 * `soundForClick`), and a mouse pointerover plays the quiet `hover` tick only
 * over an enabled main (gold) button. An element can override its click sound
 * with `data-sound="<role>"` or silence the click with `data-sound="none"`
 * (also on an ancestor); the hover tick belongs to main buttons and is not
 * silenced by `data-sound="none"`. Other events (turn, error, card drop…)
 * call `playUi(role)` directly.
 *
 * Toggles are special: the direction is decided from the state BEFORE the
 * click, as presented at capture time — a role="switch" still carries its old
 * `aria-checked` (so ON is "not checked"), while a native checkbox already
 * carries its new `checked`. A later DOM read would misjudge switches whose
 * state comes back from the server. The kit's Switch may also forward a
 * second click to its hidden native checkbox (a sibling of the switch
 * element, not a child); the forwarded click is paired with the first by
 * their shared parent and dropped inside a 40 ms window, so one click gives
 * exactly one sound. A genuine second click after the window plays its own
 * sound; one inside the window is treated as the forwarded duplicate.
 */
import { preloadAudioFiles, playFile, unlockAudio } from "./audioEngine";
import { isMainButton } from "@/ds/buttonClass";

/** The 14 interface sound roles; each has exactly one file `ui/<role>.wav`. */
export type UiSound =
  | "hover"
  | "click"
  | "select"
  | "toggleOn"
  | "toggleOff"
  | "confirm"
  | "close"
  | "error"
  | "draw"
  | "drop"
  | "activate"
  | "notify"
  | "turn"
  | "tech";

export const UI_SOUND_ROLES: readonly UiSound[] = [
  "hover",
  "click",
  "select",
  "toggleOn",
  "toggleOff",
  "confirm",
  "close",
  "error",
  "draw",
  "drop",
  "activate",
  "notify",
  "turn",
  "tech",
];

const ROLE_SET = new Set<string>(UI_SOUND_ROLES);

const uiFileUrl = (role: UiSound) => `/static/extra/sfx/ui/${role}.wav`;

const lastPlayed = new Map<UiSound, number>();
/** Same sound is not played more often than this (burst of clicks, duplicate events). */
const MIN_GAP_MS = 60;
/** Hover ticks have their own larger gap. */
const HOVER_GAP_MS = 100;

let preloadPromise: Promise<void> | null = null;

/**
 * Decodes every interface file once (started by `installUiSounds`), so the
 * first click is not late. Decoding works before the first user gesture; a
 * missing file simply stays silent. Never rejects.
 */
export function preloadUiSounds(): Promise<void> {
  preloadPromise ??= preloadAudioFiles(UI_SOUND_ROLES.map(uiFileUrl)).catch(() => undefined);
  return preloadPromise;
}

/** Plays one interface sound (rate varied by at most 2%). Silent when it cannot play. */
export function playUi(name: UiSound): void {
  void preloadUiSounds();
  const now = performance.now();
  const gap = name === "hover" ? HOVER_GAP_MS : MIN_GAP_MS;
  const last = lastPlayed.get(name);
  if (last !== undefined && now - last < gap) return;
  lastPlayed.set(name, now);
  const rate = 0.98 + Math.random() * 0.04;
  void playFile(uiFileUrl(name), "ui", { rate });
}

const CLICKABLE =
  'button, [role="button"], [role="tab"], [role="menuitem"], [role="option"], [role="switch"], [role="checkbox"], [role="radio"], a[href], summary, input[type="checkbox"], input[type="radio"], select';

/**
 * Cancel-like accessible labels give the falling "close" sound (start of label). Word labels
 * need a word boundary; x-mark glyphs need end-of-label or whitespace so a unit badge like
 * "×3Destroyer" is not a close label.
 */
const CLOSE_LABEL =
  /^(?:(?:cancel|close|back|no|dismiss|not\s+now)(?=$|\b|\s)|(?:×|✕|✖|✗)(?=$|\s))/i;

function accessibleLabel(el: Element): string {
  const aria = el.getAttribute("aria-label");
  if (aria && aria.trim()) return aria.trim();
  return (el.textContent ?? "").trim();
}

function isDisabled(el: Element): boolean {
  return el.matches(":disabled, [aria-disabled='true']");
}

/** A switch or a checkbox (role or native input) — the toggle case of `soundForClick`. */
function isToggle(el: Element): boolean {
  const role = el.getAttribute("role");
  return (
    role === "switch" ||
    role === "checkbox" ||
    (el instanceof HTMLInputElement && el.type === "checkbox")
  );
}

/**
 * The sound for a toggle click, from the state before the click as presented
 * at capture time: a switch/checkbox role still has its old `aria-checked`
 * (turning ON unless it reads "true"), while a native checkbox already has
 * its new `checked` (that value is the direction).
 */
function toggleSoundFor(el: Element): UiSound {
  const sw = el.getAttribute("role") === "checkbox" || el.getAttribute("role") === "switch"
    ? el
    : el.closest('[role="switch"], [role="checkbox"]');
  const aria = sw?.getAttribute("aria-checked");
  if (aria !== null && aria !== undefined) return aria === "true" ? "toggleOff" : "toggleOn";
  if (el instanceof HTMLInputElement) return el.checked ? "toggleOn" : "toggleOff";
  const input = (sw ?? el).querySelector<HTMLInputElement>('input[type="checkbox"]');
  return input?.checked ? "toggleOn" : "toggleOff";
}

/** Which sound to play for a click on this element (null = silent). Exported for tests. */
export function soundForClick(target: Element | null): UiSound | null {
  if (!target) return null;
  const marked = target.closest("[data-sound]");
  const el = target.closest(CLICKABLE);
  if (marked && (!el || marked.contains(el))) {
    const value = marked.getAttribute("data-sound");
    if (value === "none") return null;
    if (value && ROLE_SET.has(value)) return value as UiSound;
    // A bare `data-sound` (empty value) only shields the element from an
    // ancestor's override; the rules below still decide.
  }
  if (!el) return null;
  if (isDisabled(el)) return null;
  if (CLOSE_LABEL.test(accessibleLabel(el))) return "close";
  if (isToggle(el)) return toggleSoundFor(el);
  const role = el.getAttribute("role");
  if (
    role === "tab" ||
    role === "radio" ||
    role === "option" ||
    el.tagName === "SELECT" ||
    (el instanceof HTMLInputElement && el.type === "radio")
  ) {
    return "select";
  }
  if (isMainButton(el)) return "confirm";
  return "click";
}

/**
 * The main (gold) button a hover tick belongs to (null = silent): enabled main
 * buttons only — cards, tabs and quiet buttons stay silent. `data-sound="none"`
 * silences the click, not the hover tick of a main button. Exported for tests.
 */
export function soundForHover(target: Element | null): Element | null {
  if (!target) return null;
  const el = target.closest(CLICKABLE);
  if (!el) return null;
  if (isDisabled(el)) return null;
  if (!isMainButton(el)) return null;
  return el;
}

let installed = false;

/** Global click + hover listeners (once per page). Returns a cleanup function. */
export function installUiSounds(): () => void {
  if (installed || typeof document === "undefined") return () => undefined;
  installed = true;
  void preloadUiSounds();
  const unlock = () => unlockAudio();
  // Toggle group -> time of its last played sound. The kit Switch's switch
  // element and its hidden native checkbox are siblings under one parent;
  // the forwarded click on the checkbox pairs with the click on the switch
  // through that parent and is dropped inside the window. A genuine second
  // click after the window (40 ms) plays its own sound; inside the window it
  // is treated as the forwarded duplicate and dropped.
  const TOGGLE_PAIR_MS = 40;
  const lastToggleAt = new WeakMap<Element, number>();
  const toggleGroup = (el: Element): Element => {
    const nested = el.closest('[role="switch"]');
    if (nested && nested !== el) return nested;
    const parent = el.parentElement;
    if (parent) {
      const siblings = Array.from(parent.children);
      const isSwitch = el.getAttribute("role") === "switch";
      const isCheckboxInput = el instanceof HTMLInputElement && el.type === "checkbox";
      if (
        (isSwitch &&
          siblings.some((s) => s !== el && s instanceof HTMLInputElement && s.type === "checkbox")) ||
        (isCheckboxInput &&
          siblings.some((s) => s !== el && s.getAttribute("role") === "switch"))
      ) {
        return parent;
      }
    }
    return nested ?? el;
  };
  const onClick = (event: MouseEvent) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    const el = target.closest(CLICKABLE);
    const marked = target.closest("[data-sound]");
    const explicit =
      marked && (!el || marked.contains(el)) ? marked.getAttribute("data-sound") : null;
    if (
      el &&
      !explicit &&
      !isDisabled(el) &&
      isToggle(el) &&
      !CLOSE_LABEL.test(accessibleLabel(el))
    ) {
      const key = toggleGroup(el);
      const now = performance.now();
      const last = lastToggleAt.get(key);
      if (last !== undefined && now - last >= 0 && now - last < TOGGLE_PAIR_MS) return;
      lastToggleAt.set(key, now);
      const sound = soundForClick(target);
      if (sound) playUi(sound);
      return;
    }
    const sound = soundForClick(target);
    if (sound) playUi(sound);
  };
  let lastHovered: Element | null = null;
  const onPointerOver = (event: PointerEvent) => {
    if (event.pointerType !== "mouse") return;
    const target = event.target instanceof Element ? event.target : null;
    if (lastHovered && target && lastHovered.contains(target)) return;
    const el = soundForHover(target);
    if (el === lastHovered) return;
    lastHovered = el;
    if (el) playUi("hover");
  };
  document.addEventListener("pointerdown", unlock, true);
  document.addEventListener("keydown", unlock, true);
  document.addEventListener("click", onClick, true);
  document.addEventListener("pointerover", onPointerOver, true);
  return () => {
    installed = false;
    document.removeEventListener("pointerdown", unlock, true);
    document.removeEventListener("keydown", unlock, true);
    document.removeEventListener("click", onClick, true);
    document.removeEventListener("pointerover", onPointerOver, true);
  };
}
