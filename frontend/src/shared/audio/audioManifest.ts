/**
 * Spis plików audio, które NAPRAWDĘ leżą w `assets/` (`GET /audio/manifest`), pytany raz.
 * Pliki serwuje backend pod `/static/...`.
 */

export type AudioManifest = {
  /** `{frakcja: [pliki]}` z `assets/voices/<frakcja>/`. */
  voices: Record<string, string[]>;
  transmissions: string[];
  /** `{nastrój: [pliki]}` z `assets/music/<nastrój>/`; klucz "" = pliki wprost w `assets/music/`. */
  music: Record<string, string[]>;
  ui: string[];
  /** `{pack: [pliki]}` from `assets/extra/sfx/ui_candidates/` (DEV audition candidates). */
  ui_candidates: Record<string, string[]>;
};

const EMPTY: AudioManifest = { voices: {}, transmissions: [], music: {}, ui: [], ui_candidates: {} };

let pending: Promise<AudioManifest> | null = null;

/** Drops the cached manifest so the next `audioManifest()` refetches (dev page after a rebuild). */
export function refreshAudioManifest(): Promise<AudioManifest> {
  pending = null;
  return audioManifest();
}

export function audioManifest(): Promise<AudioManifest> {
  pending ??= fetch("/bot/audio/manifest")
    .then((res) => (res.ok ? (res.json() as Promise<Partial<AudioManifest>>) : EMPTY))
    .then((data) => ({ ...EMPTY, ...data }))
    .catch(() => EMPTY);
  return pending;
}

export const voiceUrl = (faction: string, file: string) =>
  `/static/voices/${encodeURIComponent(faction)}/${encodeURIComponent(file)}`;
export const transmissionUrl = (file: string) =>
  `/static/voices/transmissions/${encodeURIComponent(file)}`;
export const musicUrl = (mood: string, file: string) =>
  mood
    ? `/static/music/${encodeURIComponent(mood)}/${encodeURIComponent(file)}`
    : `/static/music/${encodeURIComponent(file)}`;
export const uiUrl = (file: string) => `/static/extra/sfx/ui/${encodeURIComponent(file)}`;
/** Candidate audition path `"<pack>/<file>"` (each segment encoded). */
export const uiCandidateUrl = (path: string) =>
  `/static/extra/sfx/ui_candidates/${path.split("/").map(encodeURIComponent).join("/")}`;
