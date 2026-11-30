/**
 * The Deepwrought Scholarate on the board (RULES.md 62.26, 64.4):
 *
 * - **Wave Function Collapse** (`HERO_BOARD_FX.deepwroughthero`, 6.6 s, area `deepwroughtwave` =
 *   the homes that lose the technology): over each home two wave sources interfere (rings and a
 *   standing sine), a technology card hovers in superposition (three ghost copies), the rings
 *   collapse into the card and at the flash (3.2 s) it shatters into shards that sink with bubbles.
 * - **Oceanbound tide** (`TIDE_BOARD_FX`, 2.8 s): where coexistence begins, water ripples open,
 *   a swell rolls across the system and bubbles rise.
 * - **Eanautic dive** (`DIVE_BOARD_FX`, 3.4 s): the mech sinks into a whirlpool in the system it
 *   leaves, a current with bubbles runs to the home system and it surfaces there in a splash.
 *
 * Fixed layouts (no `Math.random` in render — everybody sees the same effect).
 */
import type { CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { shapeCentre } from "./CreussFxMarks";
import classes from "./DeepwroughtFx.module.css";

const vars = (v: Record<string, string | number>) => v as CSSProperties;
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));

/** Shards of the collapsed technology card: direction (deg), distance (px), delay (ms). */
export const SHARDS = seq(14, (i) => ({
  angle: i * 26 + ((i * 17) % 11),
  dist: 90 + ((i * 53) % 90),
  lag: (i * 31) % 200,
}));
/** Bubbles: offset from the centre, radius, delay (ms). */
export const BUBBLES = seq(16, (i) => ({
  x: ((i * 67) % 180) - 90,
  y: ((i * 41) % 90) - 20,
  r: 2 + (i % 4),
  lag: (i * 137) % 1100,
}));

/** A horizontal sine wave of `width`, `amp` high, with `periods` periods, centred on (0, 0). */
export function wavePath(width: number, amp: number, periods: number): string {
  const steps = periods * 12;
  return seq(steps + 1, (k) => {
    const x = -width / 2 + (width * k) / steps;
    const y = Math.sin((k / 12) * Math.PI * 2) * amp;
    return `${k ? "L" : "M"} ${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(" ");
}

/** Gradients (tone from `--tone` of the layer). */
export function DeepwroughtFxDefs() {
  const tone = (a: number) => ({ stopColor: "rgb(var(--tone))", stopOpacity: a });
  return (
    <defs>
      <radialGradient id="fxDeepPool">
        <stop offset="0%" style={{ stopColor: "rgb(0 18 40)", stopOpacity: 0.9 }} />
        <stop offset="60%" style={tone(0.35)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
    </defs>
  );
}

function Bubbles({ count = BUBBLES.length }: { count?: number }) {
  return (
    <>
      {BUBBLES.slice(0, count).map((b, i) => (
        <circle
          key={i}
          className={classes.bubble}
          cx={b.x}
          cy={b.y}
          r={b.r}
          style={vars({ "--lag": `${b.lag}ms` })}
        />
      ))}
    </>
  );
}

/** Wave Function Collapse over one home system. */
export function WaveCollapseMark({ tile, index }: { tile: Tile; index: number }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`} style={vars({ "--d": `${index * 140}ms` })}>
      <circle className={classes.pool} r={150} fill="url(#fxDeepPool)" />
      {[-55, 55].map((x) =>
        seq(4, (i) => (
          <circle
            key={`${x}-${i}`}
            className={classes.interfere}
            cx={x}
            r={40}
            style={vars({ "--i": i, "--sx": `${-x}px` })}
          />
        )),
      )}
      {[-34, 0, 34].map((y, i) => (
        <path key={y} className={classes.standing} d={wavePath(230, 14 - i * 3, 3)}
          transform={`translate(0 ${y})`} style={vars({ "--i": i })} />
      ))}
      {[-1, 0, 1].map((side) => (
        <g key={side} className={classes.superposed} style={vars({ "--side": side })}>
          <rect className={classes.card} x={-24} y={-34} width={48} height={68} rx={6} />
          <path className={classes.cardMark} d="M -10 4 L 0 -12 L 10 4 L 0 18 Z" />
        </g>
      ))}
      <circle className={classes.collapse} r={150} />
      {SHARDS.map((s, i) => (
        <g key={i} style={{ rotate: `${s.angle}deg` }}>
          <path className={classes.shard} d="M -5 0 L 0 -12 L 6 -3 Z"
            style={vars({ "--dist": `${-s.dist}px`, "--lag": `${s.lag}ms` })} />
        </g>
      ))}
      <Bubbles />
    </g>
  );
}

/** Oceanbound: coexistence begins on a planet of this system. */
export function TideMark({ tile }: { tile: Tile }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`}>
      <circle className={classes.tidePool} r={140} fill="url(#fxDeepPool)" />
      {seq(3, (i) => (
        <ellipse key={i} className={classes.ripple} rx={110} ry={62} style={vars({ "--i": i })} />
      ))}
      {[-18, 22].map((y, i) => (
        <path key={y} className={classes.swell} d={wavePath(220, 12, 2)}
          transform={`translate(0 ${y})`} style={vars({ "--i": i })} />
      ))}
      <Bubbles count={10} />
    </g>
  );
}

/** Eanautic: it dives in `from` and surfaces in `to`. */
export function DiveMark({ from, to }: { from: Tile; to: Tile }) {
  const a = shapeCentre(from);
  const b = shapeCentre(to);
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const current = `M ${a.x} ${a.y} Q ${a.x + dx / 2 - dy * 0.22} ${a.y + dy / 2 + dx * 0.22} ${b.x} ${b.y}`;
  return (
    <g>
      <g transform={`translate(${a.x} ${a.y})`}>
        <circle className={classes.tidePool} r={120} fill="url(#fxDeepPool)" />
        {seq(3, (i) => (
          <path key={i} className={classes.whirl} d="M 0 -62 C 44 -58 66 -18 54 20"
            transform={`rotate(${i * 120})`} />
        ))}
      </g>
      <path className={classes.current} d={current} pathLength={100} />
      {seq(7, (i) => (
        <circle key={i} className={classes.traveller} r={3 + (i % 3)}
          style={vars({ "--i": i, offsetPath: `path("${current}")` })} />
      ))}
      <g transform={`translate(${b.x} ${b.y})`}>
        {seq(3, (i) => (
          <ellipse key={i} className={classes.surface} rx={96} ry={50} style={vars({ "--i": i })} />
        ))}
        <path className={classes.mechShape}
          d="M -22 18 L -22 -8 L -10 -22 L 10 -22 L 22 -8 L 22 18 L 10 18 L 10 4 L -10 4 L -10 18 Z" />
        <Bubbles count={8} />
      </g>
    </g>
  );
}
