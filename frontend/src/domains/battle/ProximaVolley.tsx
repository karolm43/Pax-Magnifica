import { useLayoutEffect, useState, type CSSProperties, type RefObject } from "react";

import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { playBattleSound } from "./battleSound";
import { flareStandard } from "./galvanizeFx";
import type { Volley } from "./useBattleFx";
import { measureField } from "./volleyField";
import fleet from "./BattleOverlay.module.css";
import styles from "./ProximaVolley.module.css";

/**
 * Proxima Targeting VI (Last Bastion faction tech, T-0147) in the battle window. Card
 * (`assets/data/technologies/te_techs.json` "proxima"): "At the start of a round of ground combat you
 * may resolve BOMBARDMENT 8 (x3) against your opponent's ground forces; if you do, make an identical
 * roll against your own ground forces" and "Cancel 1 hit produced by BOMBARDMENT rolls made against
 * your ground forces for each of your galvanized units present."
 *
 * The user's "how" (ANIMATIONS_PLAN.md): the Harrow family - targeting lines from orbit - but aimed at
 * your own ground forces, and the galvanized units cancel the hits. Each die of the roll is one line:
 * while the dice land, a gold targeting line locks from orbit onto a ground force and two crescents
 * (the Bastion emblem, `assets/factions/bastion.png`) close round it; then the lance falls. On the
 * roll against the Bastion's own forces, each cancelled hit ends on a galvanized unit's ward instead,
 * and its white iron standard flares (Galvanize, `galvanizeFx.module.css`). Harrow's lines would be the
 * L1Z1X red; these are Bastion gold with the crescent reticle.
 *
 * Drawn INSTEAD of `VolleyLayer` for these volleys: the generic bombardment always aims at the enemy,
 * and the second Proxima roll lands on the roller's own side.
 */

/** The line locks this long before its lance falls (ms). */
export const LOCK_MS = 650;
/** Fall of one lance from orbit (ms). */
export const LANCE_MS = 460;

/** Bastion gold of the emblem's rim (`assets/factions/bastion.png`). */
const BASTION_GOLD = "255 196 84";

type Strike = {
  id: string;
  /** Orbit point the lance falls from, px of the field. */
  x1: number;
  y1: number;
  /** Where it ends: the ground force (hit), the ground beside it (miss), or above it on a ward. */
  tx: number;
  ty: number;
  /** The ground force the line locked on. */
  ax: number;
  ay: number;
  len: number;
  angle: number;
  delayMs: number;
  outcome: "hit" | "miss" | "ward";
  victim: Element;
};

/**
 * The strikes of one Proxima roll, one per die (hits first, as the bolts come). `cancelled` hits end
 * on galvanized units of the target side, one ward per galvanized unit in turn.
 */
export function planStrikes(volley: Volley, field: HTMLElement): Strike[] {
  const proxima = volley.proxima;
  const roller = volley.bolts[0]?.from;
  if (!proxima || !roller) return [];
  const m = measureField(field);
  const target = proxima.own ? roller : roller === "left" ? "right" : "left";
  const forces = m.bySide.get(target) ?? [];
  if (forces.length === 0) return [];
  const galvanized = forces.filter((el) => el.hasAttribute("data-galvanized"));
  let wards = galvanized.length > 0 ? proxima.cancelled : 0;
  return volley.bolts.map((bolt, i) => {
    const warded = bolt.hit && wards > 0;
    if (warded) wards -= 1;
    const victim = warded ? galvanized[i % galvanized.length] : forces[i % forces.length];
    const at = m.placed.get(victim) ?? { x: m.width / 2, y: m.height / 2, w: 60, h: 60 };
    const spread = i % 2 === 0 ? 1 : -1;
    const tx = bolt.hit ? at.x : at.x + spread * (40 + (i % 3) * 18);
    const ty = warded ? at.y - at.h * 0.62 : bolt.hit ? at.y : at.y + at.h * 0.32;
    const x1 = tx + spread * (34 + (i % 3) * 14);
    const y1 = -30;
    const dx = tx - x1;
    const dy = ty - y1;
    return {
      id: bolt.id,
      x1,
      y1,
      tx,
      ty,
      ax: at.x,
      ay: at.y,
      len: Math.hypot(dx, dy),
      angle: (Math.atan2(dy, dx) * 180) / Math.PI,
      delayMs: bolt.delayMs,
      outcome: warded ? "ward" : bolt.hit ? "hit" : "miss",
      victim,
    };
  });
}

/** A hit ground force flashes and jolts (Web Animations, no React state - like the volley's own). */
function jolt(el: Element, delayMs: number) {
  const sprite = el.querySelector(`.${fleet.shipSprite}`);
  if (!sprite || typeof sprite.animate !== "function") return;
  sprite.animate(
    [
      { translate: "0 0", filter: "brightness(1)" },
      { translate: "0 3px", filter: "brightness(2.4)", offset: 0.15 },
      { translate: "0 -1px", filter: "brightness(1.3)", offset: 0.45 },
      { translate: "0 0", filter: "brightness(1)" },
    ],
    { duration: 460, delay: Math.max(0, delayMs), easing: "ease-out" },
  );
}

export function ProximaVolley({
  volley,
  fieldRef,
}: {
  volley: Volley;
  fieldRef: RefObject<HTMLDivElement | null>;
}) {
  const [strikes, setStrikes] = useState<{ id: number; list: Strike[] } | null>(null);

  useLayoutEffect(() => {
    const field = fieldRef.current;
    if (!field || !volley.proxima) return;
    const list = planStrikes(volley, field);
    setStrikes({ id: volley.id, list });
    const still = prefersReducedMotion();
    const timers: number[] = [];
    const at = (ms: number, f: () => void) => timers.push(window.setTimeout(f, Math.max(0, ms)));
    // One lock tone for the whole roll, then a lance and its landing per die (capped, like the volley).
    if (list.length > 0) {
      at(list[0].delayMs - LOCK_MS, () => playBattleSound("sustain", { gain: 0.22, rate: 2.1 }));
    }
    list.forEach((s, n) => {
      const pan = s.tx < (field.clientWidth || 1) / 2 ? -0.5 : 0.5;
      if (n < 6) at(s.delayMs, () => playBattleSound("plasma", { pan, gain: 0.4, rate: 0.8 }));
      const land = s.delayMs + LANCE_MS;
      if (s.outcome === "ward") {
        at(land, () => playBattleSound("sustain", { pan, gain: 0.45, rate: 1.3 }));
        if (!still) flareStandard(s.victim, land);
      } else if (n < 8) {
        at(land, () => playBattleSound("groundBlast", { pan, gain: s.outcome === "hit" ? 0.7 : 0.45 }));
        if (s.outcome === "hit" && !still) jolt(s.victim, land);
      }
    });
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [volley, fieldRef]);

  if (!volley.proxima || !strikes || strikes.id !== volley.id) return null;
  return (
    <div
      className={styles.layer}
      data-proxima={volley.proxima.own ? "own" : "foe"}
      style={{ "--bastion": BASTION_GOLD } as CSSProperties}
      aria-hidden="true"
    >
      {strikes.list.map((s) => {
        const place = (x: number, y: number, extra: Record<string, string | number> = {}) =>
          ({ left: x, top: y, ...extra }) as CSSProperties;
        const path = {
          width: s.len,
          transform: `rotate(${s.angle}deg)`,
          "--lock": `${s.delayMs - LOCK_MS}ms`,
          "--fall": `${s.delayMs}ms`,
        };
        return (
          <span key={s.id} className={styles.strike} data-outcome={s.outcome}>
            <span className={styles.lock} style={place(s.x1, s.y1, path)} />
            <span className={styles.reticle} style={place(s.ax, s.ay, { "--lock": `${s.delayMs - LOCK_MS}ms` })}>
              <i />
              <i />
            </span>
            <span className={styles.lance} style={place(s.x1, s.y1, path)}>
              <i />
            </span>
            <span
              className={s.outcome === "ward" ? styles.ward : styles.burst}
              data-outcome={s.outcome}
              style={place(s.tx, s.ty, { "--land": `${s.delayMs + LANCE_MS}ms` })}
            />
          </span>
        );
      })}
    </div>
  );
}
