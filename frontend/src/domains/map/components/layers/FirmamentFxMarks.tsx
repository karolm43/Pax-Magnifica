/**
 * The Firmament / The Obsidian on the board (RULES.md 62.30, 64.4):
 *
 * - **Sharsiss - Knife in the Back** (`HERO_BOARD_FX.firmamenthero`, 5.2 s, area `firmament_coil`
 *   = the homes of the players whose control tokens went on a plot): a shadow serpent coils three
 *   times around each home and tightens; at the flash (3.2 s) a dagger drops into the tile and a
 *   plot seal brands it.
 * - **The Blade's Orchestra** (`OBSIDIAN_BOARD_FX.orchestra`, 6.2 s, areas = the flipped home,
 *   then the puppeted homes): the home cracks into black glass and turns over (the tile flips
 *   under the flash at 2.6 s), then marionette strings snap taut from it to each puppet's home,
 *   where a puppeteer's cross-bar jerks.
 * - **Seethe** (`OBSIDIAN_BOARD_FX.seethe`, 3.2 s): blisters boil on the planet, a pressure ring
 *   swells and bursts at 1.9 s.
 * - **Sharsiss Hollow - Eternity's End** (`HERO_BOARD_FX.obsidianhero`, 5 s, area
 *   `obsidian_eternity`): an obsidian shell seals each Obsidian system, cracks and shatters at the
 *   flash (2.4 s) - the planets burn awake.
 *
 * Fixed layouts (no `Math.random` in render - everybody sees the same effect).
 */
import type { CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { shapeCentre } from "./CreussFxMarks";
import classes from "./FirmamentFx.module.css";

const vars = (v: Record<string, string | number>) => v as CSSProperties;
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));
const polar = (angle: number, r: number): [number, number] => {
  const rad = (angle * Math.PI) / 180;
  return [Number((Math.cos(rad) * r).toFixed(1)), Number((Math.sin(rad) * r).toFixed(1))];
};

/** A three-turn spiral (the serpent), from the outside in, centred on (0, 0). */
export const COIL_PATH = (() => {
  const points = seq(73, (i) => {
    const angle = i * 15;
    const r = 120 - i * 1.25;
    return polar(angle - 90, r);
  });
  return `M ${points.map(([x, y]) => `${x} ${y}`).join(" L ")}`;
})();

/** Cracks of black glass radiating from the centre: angle (deg), length, delay (ms). */
export const CRACKS = seq(9, (i) => ({
  angle: i * 40 + ((i * 17) % 23),
  length: 70 + ((i * 29) % 60),
  lag: 400 + ((i * 173) % 1400),
}));

/** Shell shards flying off at the flash: direction (px) and spin (deg). */
export const SHARDS = seq(10, (i) => {
  const [dx, dy] = polar(i * 36 + 12, 90 + ((i * 19) % 50));
  return { dx, dy, spin: (i % 2 ? 1 : -1) * (60 + i * 14) };
});

/** Blisters boiling on a planet: position, size, delay (ms). */
export const BLISTERS = seq(11, (i) => {
  const [x, y] = polar(i * 33 + ((i * 7) % 19), 20 + ((i * 23) % 60));
  return { x, y, r: 7 + ((i * 5) % 9), lag: (i * 137) % 1500 };
});

const HEX = seq(6, (i) => polar(i * 60, 118).join(" ")).join(" ");

/** Gradients (tone from `--tone` of the layer). */
export function FirmamentFxDefs() {
  const tone = (a: number) => ({ stopColor: "rgb(var(--tone))", stopOpacity: a });
  const glass = (a: number) => ({ stopColor: "rgb(14 8 26)", stopOpacity: a });
  return (
    <defs>
      <radialGradient id="fxObsidianGlow">
        <stop offset="0%" style={{ stopColor: "rgb(245 230 255)", stopOpacity: 0.9 }} />
        <stop offset="40%" style={tone(0.7)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
      <radialGradient id="fxObsidianGlass">
        <stop offset="0%" style={glass(0.95)} />
        <stop offset="75%" style={glass(0.85)} />
        <stop offset="100%" style={tone(0.5)} />
      </radialGradient>
    </defs>
  );
}

/** Sharsiss: the serpent coils around a home and the knife goes in. */
export function CoilMark({ tile, index }: { tile: Tile; index: number }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`} style={vars({ "--k": index })} data-coil>
      <g className={classes.coil}>
        <path className={classes.serpent} d={COIL_PATH} pathLength={100} />
        <path className={classes.serpentScales} d={COIL_PATH} pathLength={100} />
        <circle className={classes.eye} cx={-6} cy={-118} r={3} />
        <circle className={classes.eye} cx={6} cy={-118} r={3} />
      </g>
      <g className={classes.dagger} data-dagger>
        <path className={classes.blade} d="M 0 18 L -7 -40 L 0 -52 L 7 -40 Z" />
        <rect className={classes.hilt} x={-14} y={-60} width={28} height={6} rx={2} />
        <rect className={classes.hilt} x={-3} y={-78} width={6} height={18} rx={2} />
      </g>
      <g className={classes.seal}>
        <rect className={classes.sealCard} x={-22} y={-30} width={44} height={60} rx={5} />
        <circle className={classes.sealToken} r={10} />
      </g>
    </g>
  );
}

/** The Blade's Orchestra: the home turns to black glass, strings run to every puppet's home. */
export function OrchestraMark({ home, puppets }: { home: Tile; puppets: Tile[] }) {
  const h = shapeCentre(home);
  const hand = { x: h.x, y: h.y - 150 };
  return (
    <g data-orchestra>
      <g transform={`translate(${h.x} ${h.y})`}>
        <polygon className={classes.glass} points={HEX} fill="url(#fxObsidianGlass)" />
        {CRACKS.map((k, i) => {
          const [x, y] = polar(k.angle, k.length);
          return (
            <line
              key={i}
              className={classes.crack}
              x1={0}
              y1={0}
              x2={x}
              y2={y}
              pathLength={100}
              style={vars({ "--lag": `${k.lag}ms` })}
            />
          );
        })}
        <polygon className={classes.turn} points={HEX} />
        <circle className={classes.flipGlow} r={130} fill="url(#fxObsidianGlow)" />
      </g>
      <g className={classes.hand} transform={`translate(${hand.x} ${hand.y})`}>
        <rect className={classes.bar} x={-40} y={-4} width={80} height={8} rx={3} />
        <rect className={classes.bar} x={-4} y={-30} width={8} height={60} rx={3} />
      </g>
      {puppets.map((tile, i) => {
        const p = shapeCentre(tile);
        const top = { x: p.x, y: p.y - 110 };
        const d = `M ${hand.x} ${hand.y} Q ${(hand.x + top.x) / 2} ${Math.min(hand.y, top.y) - 80} ${top.x} ${top.y}`;
        return (
          <g key={tile.position} style={vars({ "--i": i })} data-string>
            <path className={classes.string} d={d} pathLength={100} />
            <g className={classes.puppet} transform={`translate(${top.x} ${top.y})`}>
              <rect className={classes.bar} x={-34} y={-3} width={68} height={6} rx={3} />
              {[-28, 0, 28].map((x) => (
                <line key={x} className={classes.thread} x1={x} y1={0} x2={x * 1.6} y2={110} />
              ))}
            </g>
            <circle className={classes.puppetGlow} cx={p.x} cy={p.y} r={90} fill="url(#fxObsidianGlow)" />
          </g>
        );
      })}
    </g>
  );
}

/** Seethe: the puppet's planet boils over. */
export function SeetheMark({ tile }: { tile: Tile }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`} data-seethe>
      <circle className={classes.heat} r={110} fill="url(#fxObsidianGlow)" />
      {BLISTERS.map((b, i) => (
        <circle
          key={i}
          className={classes.blister}
          cx={b.x}
          cy={b.y}
          r={b.r}
          style={vars({ "--lag": `${b.lag}ms` })}
        />
      ))}
      <circle className={classes.pressure} r={60} />
      <circle className={classes.burst} r={120} fill="url(#fxObsidianGlow)" />
    </g>
  );
}

/** Sharsiss Hollow: an obsidian shell over the system cracks; the planets burn awake. */
export function EternityMark({ tile, index }: { tile: Tile; index: number }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`} style={vars({ "--k": index })} data-eternity>
      <polygon className={classes.shell} points={HEX} fill="url(#fxObsidianGlass)" />
      {CRACKS.map((k, i) => {
        const [x, y] = polar(k.angle, k.length);
        return (
          <line
            key={i}
            className={classes.shellCrack}
            x1={0}
            y1={0}
            x2={x}
            y2={y}
            pathLength={100}
            style={vars({ "--lag": `${k.lag}ms` })}
          />
        );
      })}
      {SHARDS.map((s, i) => (
        <polygon
          key={i}
          className={classes.shard}
          points="-9,-6 10,-3 2,9"
          style={vars({ "--dx": `${s.dx}px`, "--dy": `${s.dy}px`, "--spin": `${s.spin}deg` })}
        />
      ))}
      <circle className={classes.ignite} r={95} fill="url(#fxObsidianGlow)" />
    </g>
  );
}
