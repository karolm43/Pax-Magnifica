import { playBattleSound } from "./battleSound";

/**
 * Ground unit death - sounds only (T-0165). Infantry and mechs die like every other unit: one
 * short flash at the hit and the unit is gone (`.explosion` / `.deathSmoke` in
 * `BattleOverlay.module.css`; a mech's blast is a little bigger and darker, the infantry puff is
 * dust). The bolts land at 1.1 s, so the samples play there; no fall or collapse sound.
 */

export type GroundKind = "infantry" | "mech";

/** Ground unit kind from the asyncId (`gf` infantry, `mf` mech); anything else is not ground. */
export function groundKindOf(asyncId: string): GroundKind | null {
  if (asyncId === "gf") return "infantry";
  if (asyncId === "mf") return "mech";
  return null;
}

/** Moments (ms after the unit is marked destroyed) - the flash in the CSS (`1.1s + --die-delay`). */
export const GROUND_DEATH_TIMING = {
  infantry: { cry: 1100 },
  mech: { blast: 1100 },
} as const;

/*
 * Noise limit: when a whole squad dies at once there is no choir of cries. The same sound plays at
 * most `limit` times within `windowMs`.
 */
const recent = new Map<string, number[]>();

/** Whether this sound may play now (and records the play). Exported for tests. */
export function allowSound(
  key: string,
  limit: number,
  windowMs: number,
  now: number = performance.now(),
): boolean {
  const list = (recent.get(key) ?? []).filter((t) => now - t < windowMs);
  if (list.length >= limit) {
    recent.set(key, list);
    return false;
  }
  list.push(now);
  recent.set(key, list);
  return true;
}

/** Schedules the death sound of a ground unit; returns a function that cancels it. */
export function scheduleGroundDeathSounds(
  kind: GroundKind,
  pan: number,
  /** Death delay of this unit (the volley's stagger, `dieDelay`). */
  offset = 0,
): () => void {
  const timer =
    kind === "infantry"
      ? window.setTimeout(() => {
          if (allowSound("infantryDeath", 1, 900)) {
            playBattleSound("infantryDeath", { pan, gain: 0.4 });
          }
        }, GROUND_DEATH_TIMING.infantry.cry + offset)
      : window.setTimeout(() => {
          if (allowSound("mechBlast", 2, 600)) {
            playBattleSound("groundBlast", { pan, heavy: true, gain: 0.85 });
          }
        }, GROUND_DEATH_TIMING.mech.blast + offset);
  return () => window.clearTimeout(timer);
}
