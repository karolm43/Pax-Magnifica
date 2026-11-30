/**
 * The Ral Nel Consortium on the board (RULES.md 62.29, 64.4):
 *
 * - **Signal Intrusion** (`HERO_BOARD_FX.ralnelhero`, 5.6 s, area `ralnel_signal` = the Ral Nel
 *   home and every system with their units): glitch slices tear each tile, signal bars spike,
 *   data packets stream in along the spokes and a "passed" padlock hangs over the system - at the
 *   flash (3 s) the lock shatters and a carrier ring rolls out.
 * - **Survival Instinct** (`survival`, areas = the adjacent system, then the active one): an alarm
 *   pings in the active system, a beacon reaches the neighbour and two ship echoes answer along it.
 * - **Miniaturization / Nano-Link Permit** (`miniaturize`): a nano-grid contracts and a structure
 *   is printed layer by layer onto the planet, then settles.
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

/** Shards of the "passed" padlock flying off at the flash: direction (px), spin (deg). */
export const LOCK_SHARDS = seq(6, (i) => {
  const [dx, dy] = polar(i * 60 + 20, 70 + ((i * 17) % 30));
  return { dx, dy, spin: (i % 2 ? 1 : -1) * (40 + i * 12) };
});

/** Nano-grid dots around a printed structure: position and delay (ms). */
export const GRID = seq(19, (i) => {
  const ring = i === 0 ? 0 : i < 7 ? 1 : 2;
  const k = i === 0 ? 0 : i < 7 ? i - 1 : i - 7;
  const count = ring === 1 ? 6 : 12;
  const [x, y] = ring === 0 ? [0, 0] : polar((360 / count) * k + (ring === 2 ? 15 : 0), ring * 46);
  return { x, y, lag: ring * 120 + k * 25 };
});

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
      <g transform="translate(0 -70)">
        {seq(4, (i) => (
          <rect
            key={i}
            className={classes.bar}
            x={-27 + i * 15}
            y={-i * 8 - 10}
            width={10}
            height={i * 8 + 10}
            style={vars({ "--i": i })}
          />
        ))}
      </g>
      <g className={classes.lock} data-lock>
        <path className={classes.lockShackle} d="M -14 -6 L -14 -18 A 14 14 0 0 1 14 -18 L 14 -6" />
        <rect className={classes.lockBody} x={-20} y={-6} width={40} height={30} rx={4} />
      </g>
      {LOCK_SHARDS.map((s, i) => (
        <rect
          key={i}
          className={classes.lockShard}
          x={-7}
          y={-5}
          width={14}
          height={10}
          style={vars({ "--dx": `${s.dx}px`, "--dy": `${s.dy}px`, "--spin": `${s.spin}deg` })}
        />
      ))}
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

/** Miniaturization / Nano-Link Permit: a structure is printed onto a planet of the system. */
export function MiniaturizeMark({ tile }: { tile: Tile }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`} data-miniaturize>
      {GRID.map((g, i) => (
        <circle
          key={i}
          className={classes.gridDot}
          cx={g.x}
          cy={g.y}
          r={3}
          style={vars({ "--x": `${-g.x}px`, "--y": `${-g.y}px`, "--lag": `${g.lag}ms` })}
        />
      ))}
      <g className={classes.print}>
        <path className={classes.tower} d="M -22 26 L 22 26 L 12 -4 L -12 -4 Z M -4 -4 L -4 -22 L 4 -22 L 4 -4 Z" />
        <path className={classes.dish} d="M -18 -30 Q 0 -10 18 -30" />
      </g>
      <line className={classes.scan} x1={-34} x2={34} y1={0} y2={0} />
      <circle className={classes.settle} r={44} />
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
