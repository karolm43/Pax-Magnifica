/**
 * DEV-only sound sets (T-0870): the active set ("current" = shipped game
 * sounds, or "c1"/"c2"/"c3" audition sets under
 * `assets/extra/sfx/ui_candidates/set-c<N>/`) plus per-role "keep this one"
 * marks. Playback resolves the set on every play, so switching on
 * `/dev/sounds` changes the running game with no reload and survives page
 * changes (localStorage). Outside DEV every getter reports "current" and
 * nothing is read or written: a production build ignores the audition sets.
 *
 * A role with no file in the resolved set falls back to the current sound
 * (shipped sample or synth) - gaps are never silently substituted.
 */
import { isDevBuild, readDevStorage, writeDevStorage } from "./devStorage";

export type SoundSetId = "current" | "c1" | "c2" | "c3";
export type AuditionSetId = Exclude<SoundSetId, "current">;
export type SoundRoleKind = "ui" | "battle";

export const SOUND_SETS: readonly SoundSetId[] = ["current", "c1", "c2", "c3"];
export const AUDITION_SETS: readonly AuditionSetId[] = ["c1", "c2", "c3"];

/** Candidate pack holding a set's prepared files (`ui_candidates/<pack>/`). */
export const SET_PACKS: Record<AuditionSetId, string> = {
  c1: "set-c1",
  c2: "set-c2",
  c3: "set-c3",
};

export const SOUND_SET_STORAGE_KEY = "audio.soundSet";
export const SOUND_SET_KEEPS_STORAGE_KEY = "audio.soundSetKeeps";

export type SoundSetKeeps = {
  ui: Partial<Record<string, AuditionSetId>>;
  battle: Partial<Record<string, AuditionSetId>>;
};

/** The active audition set ("current" in production or when unset/invalid). */
export function getSoundSet(): SoundSetId {
  if (!isDevBuild()) return "current";
  const raw = readDevStorage(SOUND_SET_STORAGE_KEY);
  return raw === "c1" || raw === "c2" || raw === "c3" ? raw : "current";
}

/** Switch the active set for UI and battle sounds. No-op outside DEV. */
export function setSoundSet(id: SoundSetId): void {
  if (!isDevBuild()) return;
  writeDevStorage(SOUND_SET_STORAGE_KEY, id === "current" ? null : id);
}

function parseKeeps(raw: string | null): SoundSetKeeps {
  const empty: SoundSetKeeps = { ui: {}, battle: {} };
  if (!raw) return empty;
  try {
    const data = JSON.parse(raw) as unknown;
    if (!data || typeof data !== "object" || Array.isArray(data)) return empty;
    const out: SoundSetKeeps = { ui: {}, battle: {} };
    for (const kind of ["ui", "battle"] as const) {
      const section = (data as Record<string, unknown>)[kind];
      if (!section || typeof section !== "object" || Array.isArray(section)) continue;
      for (const [role, setId] of Object.entries(section)) {
        if (typeof setId === "string" && (setId === "c1" || setId === "c2" || setId === "c3")) {
          out[kind][role] = setId;
        }
      }
    }
    return out;
  } catch {
    return empty;
  }
}

/** Per-role "keep this one" marks (empty in production). */
export function getSoundSetKeeps(): SoundSetKeeps {
  if (!isDevBuild()) return { ui: {}, battle: {} };
  return parseKeeps(readDevStorage(SOUND_SET_KEEPS_STORAGE_KEY));
}

/**
 * Mark one role to always play from `setId` ("current" clears the mark, so
 * the role follows the active set again). No-op outside DEV.
 */
export function setSoundSetKeep(kind: SoundRoleKind, role: string, setId: SoundSetId): void {
  if (!isDevBuild()) return;
  const keeps = parseKeeps(readDevStorage(SOUND_SET_KEEPS_STORAGE_KEY));
  if (setId === "current") delete keeps[kind][role];
  else keeps[kind][role] = setId;
  const empty = Object.keys(keeps.ui).length === 0 && Object.keys(keeps.battle).length === 0;
  writeDevStorage(SOUND_SET_KEEPS_STORAGE_KEY, empty ? null : JSON.stringify(keeps));
}

/** The set a role actually plays from: its keep mark, else the active set. */
export function resolvedSoundSet(kind: SoundRoleKind, role: string): SoundSetId {
  return getSoundSetKeeps()[kind][role] ?? getSoundSet();
}
