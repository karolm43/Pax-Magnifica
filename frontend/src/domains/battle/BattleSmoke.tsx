import { useLayoutEffect, useRef } from "react";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import styles from "./BattleOverlay.module.css";

/**
 * Smoke behind the missiles of one volley, on one canvas: every missile leaves a row of puffs on
 * its curve, each grows and fades for a second and a half. As elements they were up to 210 animated
 * layers at once, the largest cost of a big volley (T-0032).
 */

type Vec = { x: number; y: number };
/** A missile: quadratic curve from `from` over `bend` to `to` (px of the field). */
export type SmokeTrail = { from: Vec; bend: Vec; to: Vec; delayMs: number };
export type Puff = Vec & { t: number };

const PUFFS = 14;
const PUFF_MS = 1500;
const PUFF_SIZE = 13;

/** Puffs at equal distances along the curve, each when the missile passes it. */
export function puffsOf(trail: SmokeTrail, flightMs: number): Puff[] {
  const at = (u: number): Vec => {
    const [a, b, c] = [(1 - u) * (1 - u), 2 * u * (1 - u), u * u];
    return {
      x: a * trail.from.x + b * trail.bend.x + c * trail.to.x,
      y: a * trail.from.y + b * trail.bend.y + c * trail.to.y,
    };
  };
  const steps = Array.from({ length: 41 }, (_, i) => at(i / 40));
  const way = [0];
  for (let i = 1; i < steps.length; i += 1) {
    way.push(way[i - 1] + Math.hypot(steps[i].x - steps[i - 1].x, steps[i].y - steps[i - 1].y));
  }
  return Array.from({ length: PUFFS }, (_, k) => {
    const share = (k + 1) / (PUFFS + 1);
    const goal = share * way[way.length - 1];
    const i = Math.max(1, way.findIndex((w) => w >= goal));
    const f = (goal - way[i - 1]) / (way[i] - way[i - 1] || 1);
    return { ...at((i - 1 + f) / 40), t: Math.round(trail.delayMs + flightMs * share) };
  });
}

/** CSS `ease-out` = cubic-bezier(0, 0, 0.58, 1). */
export function easeOut(x: number): number {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  let [low, high] = [0, 1];
  for (let i = 0; i < 12; i += 1) {
    const s = (low + high) / 2;
    if (3 * (1 - s) * s * s * 0.58 + s * s * s < x) low = s;
    else high = s;
  }
  const s = (low + high) / 2;
  return 3 * (1 - s) * s * s + s * s * s;
}

/** Look of a puff at `u` (0-1) of its life. */
export function puffAt(u: number): { alpha: number; scale: number } {
  return {
    alpha: 0.85 * (u < 0.12 ? easeOut(u / 0.12) : 1 - easeOut((u - 0.12) / 0.88)),
    scale: 0.4 + 2.4 * easeOut(u),
  };
}

function puffSprite(): HTMLCanvasElement | null {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 72;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const fill = ctx.createRadialGradient(36, 36, 0, 36, 36, 36 * Math.SQRT2);
  fill.addColorStop(0, "rgb(236 238 245 / 0.78)");
  fill.addColorStop(0.55, "rgb(176 184 200 / 0.36)");
  fill.addColorStop(0.72, "rgb(176 184 200 / 0)");
  ctx.fillStyle = fill;
  ctx.arc(36, 36, 36, 0, Math.PI * 2);
  ctx.fill();
  return canvas;
}

export function BattleSmoke({
  trails,
  flightMs,
  size,
}: {
  trails: SmokeTrail[];
  flightMs: number;
  /** Size of the field, measured once by the volley (`volleyField.ts`). */
  size: { width: number; height: number };
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    const sprite = puffSprite();
    if (!canvas || !ctx || !sprite || trails.length === 0 || prefersReducedMotion()) return;
    const dpr = window.devicePixelRatio || 1;
    // Both sizes first, then both writes: reading `clientHeight` after setting `width` would
    // force the whole page to lay out a second time (T-0052: ~30 ms in a 25 v 25 roll).
    canvas.width = Math.round(size.width * dpr);
    canvas.height = Math.round(size.height * dpr);
    const puffs = trails.flatMap((trail) => puffsOf(trail, flightMs));
    const first = Math.min(...puffs.map((p) => p.t));
    const last = Math.max(...puffs.map((p) => p.t)) + PUFF_MS;
    const t0 = performance.now();
    let raf = 0;
    const frame = (now: number) => {
      const t = now - t0;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (t >= last) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      for (const p of puffs) {
        const u = (t - p.t) / PUFF_MS;
        if (u <= 0 || u >= 1) continue;
        const { alpha, scale } = puffAt(u);
        const size = PUFF_SIZE * scale;
        ctx.globalAlpha = alpha;
        // Rises a little while it grows.
        ctx.drawImage(sprite, p.x - size / 2, p.y - 4 * scale * easeOut(u) - size / 2, size, size);
      }
      ctx.globalAlpha = 1;
      raf = requestAnimationFrame(frame);
    };
    // The volley is mounted while the dice still roll: nothing to draw until the first missile.
    const wait = window.setTimeout(() => {
      raf = requestAnimationFrame(frame);
    }, Math.max(0, first - 20));
    return () => {
      window.clearTimeout(wait);
      cancelAnimationFrame(raf);
    };
  }, [trails, flightMs, size]);
  return <canvas ref={ref} className={styles.smokeCanvas} />;
}
