/**
 * Interface sounds. Resolution per role (plan U1): DEV audition override
 * (`uiSoundFiles.ts`) -> shipped sample file(s) from the audio manifest
 * (`assets/extra/sfx/ui/<role>[-n].ogg`, random variant) -> synthesized
 * WebAudio recipe (`uiSynthRecipes.ts`) as fallback. A file that fails to
 * play (locked audio, missing/undecodable) falls through to the next stage.
 *
 * `installUiSounds()` mounts ONE global listener each: click on a button/tab/link gives a sound,
 * and pointerover on a mouse gives a quiet hover tick once per clickable entry — no per-component
 * wiring. An element can override its click sound with `data-sound="<name>"` or silence both
 * with `data-sound="none"` (also on an ancestor). Other events (turn, error, card drop…) call
 * `playUi(name)` directly.
 */
import { dropCachedBuffers, playFile, unlockAudio } from "./audioEngine";
import { audioManifest, uiCandidateUrl, uiUrl } from "./audioManifest";
import { playRecipe } from "./uiSynth";
import { uiRecipe } from "./uiSynthRecipes";
import { getUiAudition, groupUiFiles, levelGain } from "./uiSoundFiles";
import { SET_PACKS, resolvedSoundSet } from "./soundSets";

export type UiSound =
  | "hover"
  | "click"
  | "select"
  | "open"
  | "close"
  | "confirm"
  | "activate"
  | "draw"
  | "tech"
  | "relic"
  | "error"
  | "drop"
  | "transition"
  | "turn"
  | "notify"
  | "tick";

const MICRO_VARIATION = new Set<UiSound>(["click", "select", "tick", "draw", "drop", "hover"]);

const lastPlayed = new Map<UiSound, number>();
/** Same sound is not played more often than this (burst of clicks, duplicate events). */
const MIN_GAP_MS = 60;
/** Hover ticks have their own larger gap. */
const HOVER_GAP_MS = 100;

/** Shipped files by role; empty until the manifest has loaded (synth while loading). */
let shippedFiles = new Map<UiSound, string[]>();
/**
 * Set files grouped by role, computed once when the manifest loads
 * (set id -> role -> files). Empty until then / on a clean checkout.
 */
let candidateSetFiles = new Map<string, Map<string, string[]>>();
let shippedPromise: Promise<void> | null = null;

/**
 * Loads the audio manifest once (lazy, first `playUi` / install) and groups
 * the shipped UI files by role. Files decode on first play through
 * `audioEngine.loadBuffer`'s cache — shortcut: no `preloadAudio` export
 * exists in `audioEngine.ts` (out of this ticket's scope), upgrade when one
 * is added. Never rejects.
 */
export function preloadUiSounds(): Promise<void> {
  if (shippedPromise) return shippedPromise;
  try {
    shippedPromise = audioManifest()
      .then((m) => {
        shippedFiles = groupUiFiles(m.ui ?? []);
        const grouped = new Map<string, Map<string, string[]>>();
        for (const [setId, pack] of Object.entries(SET_PACKS)) {
          grouped.set(setId, groupUiFiles(m.ui_candidates?.[pack] ?? []));
        }
        candidateSetFiles = grouped;
      })
      .catch(() => undefined);
  } catch {
    shippedPromise = Promise.resolve();
  }
  return shippedPromise;
}

/**
 * Drops the cached manifest grouping and decoded UI buffers, then reloads
 * (dev page "Reload sounds" after a set rebuild). Callers must reset the
 * audio-manifest cache first (`refreshAudioManifest`) so the reload does
 * not reuse the stale manifest promise.
 */
export function refreshUiSounds(): void {
  shippedPromise = null;
  shippedFiles = new Map();
  candidateSetFiles = new Map();
  lastVariantFile.clear();
  lastPlayed.clear();
  dropCachedBuffers("/static/extra/sfx/ui");
  void preloadUiSounds();
}

const lastVariantFile = new Map<string, string>();

/**
 * Random variant that is never the file played last for this key, so a burst
 * of clicks/shots does not repeat one identical file in a row. Shared with
 * the /dev/sounds preview buttons, so previews and the game draw from the
 * same no-repeat sequence.
 */
export function pickUiVariant(key: string, files: string[]): string {
  if (files.length <= 1) return files[0];
  const last = lastVariantFile.get(key);
  const pool = last !== undefined && files.includes(last) ? files.filter((f) => f !== last) : files;
  const file = pool[Math.floor(Math.random() * pool.length)] ?? files[0];
  lastVariantFile.set(key, file);
  return file;
}

export function playUi(name: UiSound, gain = 1): void {
  void preloadUiSounds();
  const now = performance.now();
  const gap = name === "hover" ? HOVER_GAP_MS : MIN_GAP_MS;
  const last = lastPlayed.get(name);
  if (last !== undefined && now - last < gap) return;
  lastPlayed.set(name, now);
  const rate = MICRO_VARIATION.has(name) ? 0.97 + Math.random() * 0.06 : 1;

  const playShippedOrSynth = (): void => {
    const files = shippedFiles.get(name) ?? [];
    if (files.length === 0) {
      playRecipe(uiRecipe(name), gain, rate);
      return;
    }
    void playFile(uiUrl(pickUiVariant(`shipped:${name}`, files)), "ui", { gain, rate }).then((ok) => {
      if (!ok) playRecipe(uiRecipe(name), gain, rate);
    });
  };

  const playAuditionOrShipped = (): void => {
    const audition = getUiAudition()[name] ?? [];
    if (audition.length > 0) {
      void playFile(uiCandidateUrl(pickUiVariant(`audition:${name}`, audition)), "ui", {
        gain: gain * levelGain(name),
        rate,
      }).then((ok) => {
        if (!ok) playShippedOrSynth();
      });
      return;
    }
    playShippedOrSynth();
  };

  // DEV sound set (per-role keep wins over the active set): set files are
  // already levelled to the role, so no levelGain. A missing role or a file
  // that fails to play falls back to the current sound chain below.
  const setId = resolvedSoundSet("ui", name);
  if (setId !== "current") {
    const pack = SET_PACKS[setId];
    const files = candidateSetFiles.get(setId)?.get(name) ?? [];
    if (files.length > 0) {
      const file = pickUiVariant(`set:${pack}:${name}`, files);
      void playFile(uiCandidateUrl(`${pack}/${file}`), "ui", { gain, rate }).then((ok) => {
        if (!ok) playAuditionOrShipped();
      });
      return;
    }
  }
  playAuditionOrShipped();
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

/** `data-sound="none"` on the element or an ancestor that contains it. */
function isMuted(target: Element, el: Element | null): boolean {
  const marked = target.closest("[data-sound]");
  return !!marked && marked.getAttribute("data-sound") === "none" && (!el || marked.contains(el));
}

/** Which sound to play for a click on this element (null = silent). Exported for tests. */
export function soundForClick(target: Element | null): UiSound | null {
  if (!target) return null;
  const marked = target.closest("[data-sound]");
  const el = target.closest(CLICKABLE);
  if (marked && (!el || marked.contains(el))) {
    const value = marked.getAttribute("data-sound");
    if (value === "none") return null;
    if (value) return value as UiSound;
  }
  if (!el) return null;
  if (isDisabled(el)) return null;
  if (CLOSE_LABEL.test(accessibleLabel(el))) return "close";
  const role = el.getAttribute("role");
  if (role === "tab" || role === "option" || el.tagName === "SELECT") return "select";
  if (
    role === "switch" ||
    role === "checkbox" ||
    role === "radio" ||
    (el instanceof HTMLInputElement && (el.type === "checkbox" || el.type === "radio"))
  ) {
    // Toggles: quiet "tick" (the old toggle.ogg was unpleasant — user decision).
    return "tick";
  }
  return "click";
}

/**
 * The clickable element a hover tick belongs to (null = no hover sound). Same `CLICKABLE`
 * selector and `data-sound="none"` opt-out as clicks; disabled elements are silent. Exported
 * for tests and for element-identity de-duplication.
 */
export function soundForHover(target: Element | null): Element | null {
  if (!target) return null;
  const el = target.closest(CLICKABLE);
  if (!el) return null;
  if (isMuted(target, el)) return null;
  if (isDisabled(el)) return null;
  return el;
}

let installed = false;

/** Global click + hover listeners (once per page). Returns a cleanup function. */
export function installUiSounds(): () => void {
  if (installed || typeof document === "undefined") return () => undefined;
  installed = true;
  void preloadUiSounds();
  const unlock = () => unlockAudio();
  const onClick = (event: MouseEvent) => {
    const sound = soundForClick(event.target instanceof Element ? event.target : null);
    if (sound) playUi(sound, sound === "tick" ? 0.6 : 1);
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
