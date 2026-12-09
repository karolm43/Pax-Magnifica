import { fileURLToPath } from "node:url";

/** `trailer-out/` at the repo root: `frontend/trailer/paths.ts` + two levels up. Git-ignored. */
export const OUT_DIR = fileURLToPath(new URL("../../trailer-out/", import.meta.url));

/** Scratch frames of one shot live here only while the clip is encoded. */
export function frameDir(name: string): string {
  return `${OUT_DIR}.frames/${name}`;
}

/** Stills the harness saves for review, one folder per shot. */
export function stillsDir(name: string): string {
  return `${OUT_DIR}.stills/${name}`;
}
