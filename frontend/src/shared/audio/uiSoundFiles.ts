/**
 * Pure helpers for file-based interface sounds (T-0852, plan U1/U4/U6):
 * shipped-file grouping by role, per-role loudness gain for auditioned
 * candidates, and the DEV-only audition override store.
 *
 * Candidates are normalised to `_candidate` LUFS on import preparation, so
 * auditioning a candidate for a role plays it at
 * `level(role) - level("_candidate")` dB relative gain — the loudness the
 * file will have once shipped for that role.
 *
 * The audition store lives in `localStorage["audio.uiAudition"]`
 * (`{role: ["pack/file.ogg"]}`) and is a no-op outside `import.meta.env.DEV`:
 * production builds never read or write it.
 */
import levelsJson from "./uiSoundLevels.json";
import { UI_SOUNDS } from "./uiSynthRecipes";
import type { UiSound } from "./uiSounds";

/** Roles derived from the synth recipe table, so a new UiSound cannot be silently dropped here. */
const ROLE_SET = new Set<string>(UI_SOUNDS.map((s) => s.name));
const LEVELS = levelsJson as Record<string, number>;

/** `click.ogg` / `click-2.ogg` -> `click`; unknown names (e.g. `LICENSES.md`) are ignored. */
export function groupUiFiles(files: string[]): Map<UiSound, string[]> {
  const out = new Map<UiSound, string[]>();
  for (const file of files) {
    const base = (file.split("/").pop() ?? file).toLowerCase();
    const role = base.replace(/\.[^.]+$/, "").replace(/-\d+$/, "");
    if (!ROLE_SET.has(role)) continue;
    const name = role as UiSound;
    out.set(name, [...(out.get(name) ?? []), file]);
  }
  return out;
}

/** Linear gain bringing a `_candidate`-levelled file to `role`'s target level. */
export function levelGain(role: UiSound): number {
  const target = LEVELS[role];
  const candidate = LEVELS._candidate;
  if (typeof target !== "number" || typeof candidate !== "number") return 1;
  return 10 ** ((target - candidate) / 20);
}

export const UI_AUDITION_STORAGE_KEY = "audio.uiAudition";

export type UiAudition = Partial<Record<UiSound, string[]>>;

const isDev = () => import.meta.env.DEV === true;

function parseAudition(raw: string | null): UiAudition {
  if (!raw) return {};
  try {
    const data = JSON.parse(raw) as unknown;
    if (!data || typeof data !== "object" || Array.isArray(data)) return {};
    const out: UiAudition = {};
    for (const [role, paths] of Object.entries(data)) {
      if (!ROLE_SET.has(role) || !Array.isArray(paths)) continue;
      const files = paths.filter((p): p is string => typeof p === "string" && p.length > 0);
      if (files.length > 0) out[role as UiSound] = files;
    }
    return out;
  } catch {
    return {};
  }
}

function readAuditionRaw(): string | null {
  try {
    return localStorage.getItem(UI_AUDITION_STORAGE_KEY);
  } catch {
    return null;
  }
}

/** Current DEV audition overrides (empty in production or when none are set). */
export function getUiAudition(): UiAudition {
  if (!isDev()) return {};
  return parseAudition(readAuditionRaw());
}

/** Assign candidate `paths` (`"pack/file.ogg"`) to `role` for live audition. No-op outside DEV. */
export function setUiAudition(role: UiSound, paths: string[]): void {
  if (!isDev()) return;
  const audition = parseAudition(readAuditionRaw());
  const files = paths.filter((p) => typeof p === "string" && p.length > 0);
  if (files.length > 0) audition[role] = files;
  else delete audition[role];
  try {
    localStorage.setItem(UI_AUDITION_STORAGE_KEY, JSON.stringify(audition));
  } catch {
    // No localStorage (private mode, blocked) — audition stays unset.
  }
}

/** Drop every DEV audition override. No-op outside DEV. */
export function clearUiAudition(): void {
  if (!isDev()) return;
  try {
    localStorage.removeItem(UI_AUDITION_STORAGE_KEY);
  } catch {
    // No localStorage — nothing to clear.
  }
}
