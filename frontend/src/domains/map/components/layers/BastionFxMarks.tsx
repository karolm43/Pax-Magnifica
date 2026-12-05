/**
 * The Last Bastion on the board (RULES.md 62.27, 64.4):
 *
 * - **Entity 4X41A "Apollo"** (`HERO_BOARD_FX.bastionhero`, 6 s, area `bastion_apollo` = the system
 *   where the galvanized unit fell): an artificial sun opens - an iris of targeting rings rotates
 *   and locks, sun-lances fire outward one by one (one per rival unit's die) and burst; at the flash
 *   (3 s) a phoenix halo flares over the system and embers rise as the light burns down.
 * - **The Icon** (`ICON_BOARD_FX`, 3.4 s): a golden trail runs from the producing system, ship
 *   chevrons follow it and in the rally system a phoenix standard rises in a column of light.
 *
 * Fixed layouts (no `Math.random` in render - everybody sees the same effect).
 */
import type { CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { shapeCentre } from "./CreussFxMarks";
import classes from "./BastionFx.module.css";

const vars = (v: Record<string, string | number>) => v as CSSProperties;
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));

/** Sun-lances of Apollo: angle (deg), reach (px), delay (ms) - one per volley die. */
export const LANCES = seq(10, (i) => ({
  angle: i * 36 + ((i * 23) % 17) - 8,
  reach: 120 + ((i * 47) % 70),
  lag: 1500 + i * 120,
}));
/** Rising embers after the flash: x offset, size, delay (ms). */
export const EMBERS = seq(18, (i) => ({
  x: ((i * 61) % 220) - 110,
  r: 2 + (i % 3),
  lag: 3000 + ((i * 97) % 1400),
}));
/** Gradients (tone from `--tone` of the layer). */
export function BastionFxDefs() {
  const tone = (a: number) => ({ stopColor: "rgb(var(--tone))", stopOpacity: a });
  const white = (a: number) => ({ stopColor: "rgb(255 250 230)", stopOpacity: a });
  return (
    <defs>
      <radialGradient id="fxBastionSun">
        <stop offset="0%" style={white(1)} />
        <stop offset="35%" style={tone(0.95)} />
        <stop offset="70%" style={tone(0.35)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
      <linearGradient id="fxBastionColumn" x1="0" y1="1" x2="0" y2="0">
        <stop offset="0%" style={tone(0)} />
        <stop offset="35%" style={tone(0.55)} />
        <stop offset="100%" style={white(0)} />
      </linearGradient>
    </defs>
  );
}

/** Phoenix wings (a stylised bird with spread wings), centred on (0, 0). */
const PHOENIX =
  "M 0 -18 C -18 -40 -70 -46 -118 -20 C -80 -24 -52 -8 -40 6 C -62 2 -84 12 -96 30 " +
  "C -60 18 -30 22 -12 34 L 0 62 L 12 34 C 30 22 60 18 96 30 C 84 12 62 2 40 6 " +
  "C 52 -8 80 -24 118 -20 C 70 -46 18 -40 0 -18 Z";

/** Lyra Keen - Entity 4X41A "Apollo" over one system. */
export function ApolloMark({ tile }: { tile: Tile }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`}>
      <circle className={classes.sun} r={120} fill="url(#fxBastionSun)" />
      {seq(3, (i) => (
        <circle key={i} className={classes.iris} r={70 + i * 26} style={vars({ "--i": i })} />
      ))}
      <circle className={classes.pupil} r={18} />
      {LANCES.map((l, i) => (
        <g key={i} style={{ rotate: `${l.angle}deg` }}>
          <line className={classes.lance} x1={0} y1={-24} x2={0} y2={-l.reach}
            style={vars({ "--lag": `${l.lag}ms` })} />
          <circle className={classes.burst} cy={-l.reach} r={14}
            style={vars({ "--lag": `${l.lag + 160}ms` })} />
        </g>
      ))}
      <path className={classes.phoenix} d={PHOENIX} />
      {EMBERS.map((e, i) => (
        <circle key={i} className={classes.ember} cx={e.x} cy={20} r={e.r}
          style={vars({ "--lag": `${e.lag}ms` })} />
      ))}
    </g>
  );
}

/** The Icon: the produced ships rally from `from` to the standard raised in `to`. */
export function IconMark({ from, to }: { from: Tile; to: Tile }) {
  const a = shapeCentre(from);
  const b = shapeCentre(to);
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const trail = `M ${a.x} ${a.y} Q ${a.x + dx / 2 + dy * 0.18} ${a.y + dy / 2 - dx * 0.18} ${b.x} ${b.y}`;
  return (
    <g>
      <g transform={`translate(${a.x} ${a.y})`}>
        <circle className={classes.launch} r={70} />
      </g>
      <path className={classes.trail} d={trail} pathLength={100} />
      {seq(5, (i) => (
        <path key={i} className={classes.chevron} d="M -9 7 L 0 -9 L 9 7 L 0 2 Z"
          style={vars({ "--i": i, offsetPath: `path("${trail}")` })} />
      ))}
      <g transform={`translate(${b.x} ${b.y})`}>
        <rect className={classes.column} x={-26} y={-240} width={52} height={250}
          fill="url(#fxBastionColumn)" />
        <g className={classes.standard}>
          <line className={classes.pole} x1={0} y1={40} x2={0} y2={-110} />
          <path className={classes.banner} d="M 0 -108 L 70 -96 L 54 -74 L 70 -52 L 0 -60 Z" />
          <path className={classes.bannerBird} d={PHOENIX} transform="translate(30 -80) scale(0.22)" />
        </g>
        {seq(3, (i) => (
          <circle key={i} className={classes.rally} r={60} style={vars({ "--i": i })} />
        ))}
      </g>
    </g>
  );
}
