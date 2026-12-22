/**
 * Shared DEV-only localStorage helpers for the audition stores
 * (`uiSoundFiles.ts`, `soundSets.ts`): production builds never read or
 * write, and every access is guarded (private mode, blocked storage).
 */
export const isDevBuild = () => import.meta.env.DEV === true;

export function readDevStorage(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

/** Writes `value`, or removes the key when `value` is null. */
export function writeDevStorage(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // No localStorage (private mode, blocked) — the choice stays unset.
  }
}
