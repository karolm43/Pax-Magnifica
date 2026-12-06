/**
 * The Ral Nel Consortium on the board (RULES.md 62.29, 64.4):
 *
 * - **Signal Intrusion** (`HERO_BOARD_FX.ralnelhero`, 5.6 s, area `ralnel_signal` = the Ral Nel
 *   home and every system with their units): glitch slices tear each tile, signal bars spike,
 *   data packets stream in along the spokes and the pass marker - the passed player's dead,
 *   flat carrier trace - is eaten by the noise; at the flash (3 s) it jolts back to life (a beat,
 *   then a strong steady wave spreading out), the signal bars fill and a carrier ring rolls out.
 * - **Survival Instinct** (`survival`, areas = the adjacent system, then the active one): an alarm
 *   pings in the active system, a beacon reaches the neighbour and two ship echoes answer along it.
 * - **Last Dispatch** (`dispatch`): a flagship echo pulls away, charges and fires a parting lance
 *   back into the system - the target bursts.
 *
 * Fixed layouts (no `Math.random` in render - everybody sees the same effect).
 */
import type { CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { shapeCentre } from "./CreussFxMarks";
import classes from "./RalNelFx.module.css";

const vars = (v: Record<string, string | number>) => v as CSSProperties;
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));
const polar = (angle: number, r: number): [number, number] => {
  const rad = (angle * Math.PI) / 180;
  return [Number((Math.cos(rad) * r).toFixed(1)), Number((Math.sin(rad) * r).toFixed(1))];
};

/** A ship silhouette (wedge hull with two fins), nose up, centred on (0, 0). */
const SHIP = "M 0 -18 L 7 2 L 15 13 L 5 10 L 0 15 L -5 10 L -15 13 L -7 2 Z";

/** Horizontal glitch slices over a tile: y, height, shift (px), delay (ms). */
export const SLICES = seq(7, (i) => ({
  y: -96 + i * 28 + ((i * 7) % 9),
  h: 6 + ((i * 5) % 9),
  shift: (i % 2 ? 1 : -1) * (18 + ((i * 13) % 26)),
  lag: 300 + ((i * 197) % 1900),
}));

/** Data packets streaming into the centre: angle (deg), start radius, delay (ms). */
export const PACKETS = seq(12, (i) => ({
  angle: i * 30 + ((i * 11) % 13),
  reach: 120 + ((i * 23) % 40),
  lag: 900 + ((i * 131) % 1700),
}));

/**
 * The pass marker: the passed player's carrier lies dead, a flat trace across the system. Pieces
 * of it, left to right: x, width, how far the noise throws it (px, up or down) and when it starts
 * to stutter (ms). The noise reaches the middle last.
 */
export const DEAD_TRACE = seq(12, (i) => ({
  x: -108 + i * 18,
  w: 18,
  kick: (i % 2 ? 1 : -1) * (3 + ((i * 5) % 6)),
  lag: Math.round(2000 - Math.abs(i - 5.5) * 90),
}));

/** Half the width of the trace (it runs from -108 to 108). */
const HALF = 108;
/** Height of the revived carrier's first beat and of its steady waves (px). */
export const BEAT = { spike: 40, wave: 13 };

/**
 * The carrier revived at the flash, one half of it from the middle out (`side` 1 = right, -1 =
 * left): a flatline brought back - one sharp beat in the middle, then a strong steady wave to the
 * end. Drawn from the middle, so the life spreads outwards along the dead line.
 */
export function liveHalf(side: 1 | -1): string {
  const beat: [number, number][] = [
    [0, 0],
    [4, -BEAT.spike],
    [10, BEAT.spike * 0.45],
    [15, 0],
  ];
  const steps = 28;
  const wave = seq(steps, (k) => {
    const x = 15 + ((k + 1) * (HALF - 15)) / steps;
    return [x, -Math.sin(((x - 15) / 36) * Math.PI * 2) * BEAT.wave] as [number, number];
  });
  return [...beat, ...wave]
    .map(([x, y], i) => `${i ? "L" : "M"} ${(x * side).toFixed(1)} ${y.toFixed(1)}`)
    .join(" ");
}

/** Gradients (tone from `--tone` of the layer). */
export function RalNelFxDefs() {
  const tone = (a: number) => ({ stopColor: "rgb(var(--tone))", stopOpacity: a });
  const white = (a: number) => ({ stopColor: "rgb(235 255 248)", stopOpacity: a });
  return (
    <defs>
      <radialGradient id="fxRalNelGlow">
        <stop offset="0%" style={white(0.9)} />
        <stop offset="35%" style={tone(0.65)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
      <linearGradient id="fxRalNelBeam" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0%" style={tone(0)} />
        <stop offset="40%" style={tone(0.9)} />
        <stop offset="100%" style={white(1)} />
      </linearGradient>
    </defs>
  );
}

/** Director Nel - Signal Intrusion over one Ral Nel system. */
export function SignalMark({ tile, index }: { tile: Tile; index: number }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`} style={vars({ "--k": index })} data-signal>
      <circle className={classes.carrierGlow} r={140} fill="url(#fxRalNelGlow)" />
      {SLICES.map((s, i) => (
        <rect
          key={i}
          className={classes.slice}
          x={-130}
          y={s.y}
          width={260}
          height={s.h}
          style={vars({ "--shift": `${s.shift}px`, "--lag": `${s.lag}ms` })}
        />
      ))}
      {PACKETS.map((p, i) => {
        const [x, y] = polar(p.angle, p.reach);
        return (
          <rect
            key={i}
            className={classes.packet}
            x={-4}
            y={-4}
            width={8}
            height={8}
            data-packet
            style={vars({ "--x": `${x}px`, "--y": `${y}px`, "--lag": `${p.lag}ms` })}
          />
        );
      })}
      {/* Signal strength: empty while passed, filling bar by bar once the carrier is back. */}
      <g transform="translate(0 -70)">
        {seq(4, (i) => (
          <rect
            key={i}
            className={classes.bar}
            x={-27 + i * 15}
            y={-i * 8 - 10}
            width={10}
            height={i * 8 + 10}
            data-bar
            style={vars({ "--i": i })}
          />
        ))}
      </g>
      {/* Passed -> back in (T-0043, T-0133): the passed player's carrier is a dead flat trace. The
          intrusion's noise eats it from the ends inwards; at the flash it jolts back to life - one
          sharp beat in the middle and a strong steady wave spreading out to both ends, in the Ral
          Nel green. No text, no lock. */}
      <g className={classes.passTrace} data-pass>
        {DEAD_TRACE.map((p, i) => (
          <rect
            key={i}
            className={classes.traceBit}
            x={p.x}
            y={-2}
            width={p.w + 0.5}
            height={4}
            data-trace
            style={vars({ "--kick": `${p.kick}px`, "--lag": `${p.lag}ms` })}
          />
        ))}
        {/* The scope's cursor runs along the flat line: nothing on the carrier. */}
        <circle className={classes.traceBlip} cx={-108} r={4.5} />
      </g>
      <g data-live>
        {([1, -1] as const).map((side) => (
          <g key={side}>
            <path className={classes.liveGlow} d={liveHalf(side)} pathLength={100} />
            <path className={classes.liveWave} d={liveHalf(side)} pathLength={100} />
          </g>
        ))}
      </g>

      <circle className={classes.carrierRing} r={60} />
    </g>
  );
}

/** Survival Instinct: an alarm in `to`, ships answer from the adjacent `from`. */
export function SurvivalMark({ from, to }: { from: Tile; to: Tile }) {
  const p = shapeCentre(from);
  const q = shapeCentre(to);
  const dx = q.x - p.x;
  const dy = q.y - p.y;
  const mid = { x: p.x + dx / 2 - dy * 0.15, y: p.y + dy / 2 + dx * 0.15 };
  const d = `M ${p.x} ${p.y} Q ${mid.x} ${mid.y} ${q.x} ${q.y}`;
  const heading = (Math.atan2(dy, dx) * 180) / Math.PI + 90;
  return (
    <g data-survival>
      <g transform={`translate(${q.x} ${q.y})`}>
        {seq(3, (i) => (
          <circle key={i} className={classes.ping} r={40} style={vars({ "--i": i })} />
        ))}
        <circle className={classes.arrival} r={70} />
      </g>
      <path className={classes.beacon} d={d} pathLength={100} />
      {seq(2, (i) => (
        <g key={i} className={classes.answer} style={vars({ "--i": i, offsetPath: `path("${d}")` })}>
          <path d={SHIP} transform={`rotate(${heading - 90})`} className={classes.answerShip} />
        </g>
      ))}
    </g>
  );
}

/** Last Dispatch: the retreating flagship's parting lance destroys a ship here. */
export function DispatchMark({ tile }: { tile: Tile }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`} data-dispatch>
      <g className={classes.leaving}>
        <path d={SHIP} transform="scale(1.6)" className={classes.flagship} />
        <circle className={classes.charge} r={14} fill="url(#fxRalNelGlow)" />
      </g>
      {/* Fired from where the flagship pulled away to (see `.leaving` at the shot) back here. */}
      <line className={classes.lance} x1={126} y1={-31} x2={0} y2={0} stroke="url(#fxRalNelBeam)" />
      <circle className={classes.burst} r={70} fill="url(#fxRalNelGlow)" />
      {seq(8, (i) => {
        const [x, y] = polar(i * 45 + 10, 50 + ((i * 13) % 30));
        return (
          <rect
            key={i}
            className={classes.debris}
            x={-3}
            y={-3}
            width={6}
            height={6}
            style={vars({ "--x": `${x}px`, "--y": `${y}px` })}
          />
        );
      })}
    </g>
  );
}
