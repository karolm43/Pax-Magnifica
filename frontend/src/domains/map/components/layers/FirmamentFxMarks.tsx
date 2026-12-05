/**
 * The Firmament / The Obsidian on the board (RULES.md 62.30, 64.4):
 *
 * - **Sharsiss - Knife in the Back** (`HERO_BOARD_FX.firmamenthero`, 5.2 s, area `firmament_coil`
 *   = the homes of the players whose control tokens went on a plot): a serpent winds twice around
 *   each home and tightens; at the flash (3.2 s) the sword Obsidian comes down and pins a plot card
 *   with a control token beside the planet.
 * - **The Blade's Orchestra** (`OBSIDIAN_BOARD_FX.orchestra`, 6.2 s, areas = the flipped home,
 *   then the puppeted homes): the home cracks into black glass and turns over (the tile flips
 *   under the flash at 2.6 s), then marionette strings snap taut from it to each puppet's home,
 *   where a puppeteer's cross-bar jerks.
 * - **Seethe** (`OBSIDIAN_BOARD_FX.seethe`, 3.2 s): blisters boil on the planet, a pressure ring
 *   swells and bursts at 1.9 s.
 * - **Sharsiss Hollow - Eternity's End** (`HERO_BOARD_FX.obsidianhero`, 5 s, area
 *   `obsidian_eternity`): a faceted shell of black glass (the Obsidian's material, `factionLore.ts`)
 *   seals each Obsidian system, glows at its edges and bursts at the flash (2.4 s) - the planets the
 *   Obsidian control burn awake.
 *
 * Fixed layouts (no `Math.random` in render - everybody sees the same effect).
 */
import type { CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { shapeCentre } from "./CreussFxMarks";
import { markPoint } from "./HeroFxMarks";
import classes from "./FirmamentFx.module.css";

const vars = (v: Record<string, string | number>) => v as CSSProperties;
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));
const polar = (angle: number, r: number): [number, number] => {
  const rad = (angle * Math.PI) / 180;
  return [Number((Math.cos(rad) * r).toFixed(1)), Number((Math.sin(rad) * r).toFixed(1))];
};

/** Two turns of the serpent round the planet, from the tail (outside) to the neck; degrees, radius. */
const COIL_STEPS = 96;
const coilAt = (i: number): [number, number] => [i * 7.5 + 130, 144 - (i * 60) / COIL_STEPS];
const linePath = (points: [number, number][]) => `M ${points.map(([x, y]) => `${x} ${y}`).join(" L ")}`;

/** The line the head travels and the body follows, centred on (0, 0). */
export const COIL_PATH = linePath(seq(COIL_STEPS + 1, (i) => polar(...coilAt(i))));

/** Half the thickness of the body: a thin tail, a full body, a slimmer neck. */
const girth = (i: number) => {
  const f = i / COIL_STEPS;
  return 1.5 + 11.5 * Math.min(1, f * 2.4) - Math.max(0, f - 0.88) * 35;
};
const COIL_BODY = (() => {
  const edge = (side: number) =>
    seq(COIL_STEPS + 1, (i) => {
      const [angle, r] = coilAt(i);
      return polar(angle, r + side * girth(i));
    });
  return `${linePath([...edge(1), ...edge(-1).reverse()])} Z`;
})();
/** Diamonds along the back of the serpent. */
const COIL_BACK = seq(30, (k) => {
  const i = 8 + k * 2.9;
  const [angle, r] = coilAt(i);
  const w = girth(i) * 0.62;
  return `${linePath([polar(angle - 5.5, r), polar(angle, r + w), polar(angle + 5.5, r), polar(angle, r - w)])} Z`;
}).join(" ");

/** Cracks of black glass radiating from the centre: angle (deg), length, delay (ms). */
export const CRACKS = seq(9, (i) => ({
  angle: i * 40 + ((i * 17) % 23),
  length: 70 + ((i * 29) % 60),
  lag: 400 + ((i * 173) % 1400),
}));

/**
 * The black-glass shell as a cut stone over the whole hex: an outer ring of 12 facets and 6 round an
 * off-centre point. Each knows its shade (light from the upper left), when it closes and where it
 * flies when the shell bursts.
 */
export const FACETS = (() => {
  const outer = seq(6, (i) => polar(i * 60, 166));
  const inner = seq(6, (i) => polar(i * 60 + 30, 84 + (i % 2) * 12));
  const heart: [number, number] = [10, -12];
  const triangles = seq(6, (i) => {
    const next = (i + 1) % 6;
    return [
      [outer[i], outer[next], inner[i]],
      [outer[next], inner[i], inner[next]],
      [heart, inner[i], inner[next]],
    ];
  }).flat();
  return triangles.map((points, i) => {
    const mx = points.reduce((sum, p) => sum + p[0], 0) / 3;
    const my = points.reduce((sum, p) => sum + p[1], 0) / 3;
    const light = (-mx * 0.6 - my * 0.8) / 130;
    return {
      points: points.map((p) => p.join(",")).join(" "),
      shade: Number(Math.min(1, Math.max(0.06, 0.42 + light * 0.42 + ((i * 7) % 5) * 0.06)).toFixed(2)),
      lag: (i * 137) % 800,
      dx: Number((mx * 1.15).toFixed(1)),
      dy: Number((my * 1.15).toFixed(1)),
      spin: (i % 2 ? 1 : -1) * (40 + ((i * 23) % 80)),
    };
  });
})();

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
      {/* Fire round a planet: its face stays free. */}
      <radialGradient id="fxObsidianCorona">
        <stop offset="44%" style={tone(0)} />
        <stop offset="54%" style={{ stopColor: "rgb(236 214 255)", stopOpacity: 0.95 }} />
        <stop offset="68%" style={tone(0.65)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
    </defs>
  );
}

/**
 * Sharsiss: a serpent (he is a Druaa, the "serpentine race", `base.json`) winds round a home, head
 * first, and tightens; the sword Obsidian comes down and pins a plot card with a control token.
 */
export function CoilMark({ tile, index }: { tile: Tile; index: number }) {
  const c = shapeCentre(tile);
  const mask = `fxCoil-${tile.position}`;
  return (
    <g transform={`translate(${c.x} ${c.y})`} style={vars({ "--k": index })} data-coil>
      <mask id={mask} maskUnits="userSpaceOnUse" x={-190} y={-190} width={380} height={380}>
        <path className={classes.coilReveal} d={COIL_PATH} pathLength={100} />
      </mask>
      <g className={classes.coil}>
        <g mask={`url(#${mask})`}>
          <path className={classes.serpentShadow} d={COIL_BODY} />
          <path className={classes.serpent} d={COIL_BODY} />
          <path className={classes.serpentBack} d={COIL_BACK} />
        </g>
        <g className={classes.head} style={{ offsetPath: `path("${COIL_PATH}")` }} data-head>
          <g transform="scale(1.35)">
            <path className={classes.tongueFork} d="M 38 0 L 58 0 L 70 -8 M 58 0 L 70 8" />
            <path
              className={classes.skull}
              d="M 46 0 C 42 -11 28 -15 12 -23 C -4 -28 -18 -20 -26 -9 L -26 9 C -18 20 -4 28 12 23 C 28 15 42 11 46 0 Z"
            />
            <path className={classes.brow} d="M 30 -7 L 4 -18 M 30 7 L 4 18 M 2 0 L -14 0" />
            {[-11, 11].map((y) => (
              <g key={y}>
                <ellipse className={classes.eye} cx={17} cy={y} rx={7} ry={4.6} />
                <ellipse className={classes.slit} cx={17} cy={y} rx={1.6} ry={4.4} />
              </g>
            ))}
          </g>
        </g>
      </g>
      <g transform="translate(74 70) rotate(9)">
        <g className={classes.seal} data-card>
          <rect className={classes.sealCard} x={-33} y={-46} width={66} height={92} rx={7} />
          <path className={classes.sealBack} d="M 0 -34 L 22 0 L 0 34 L -22 0 Z M 0 -20 L 13 0 L 0 20 L -13 0 Z" />
          <circle className={classes.sealToken} cx={-14} cy={26} r={14} />
        </g>
      </g>
      <g transform="translate(78 66) rotate(20)">
        <g className={classes.dagger} data-dagger>
          <path className={classes.blade} d="M 0 6 L -15 -26 L -12 -128 L 12 -128 L 15 -26 Z" />
          <path className={classes.bladeLight} d="M 0 -2 L 0 -126 L 8 -126 L 10 -26 Z" />
          <path className={classes.hilt} d="M -42 -146 L -30 -128 L 30 -128 L 42 -146 L 26 -139 L -26 -139 Z" />
          <rect className={classes.hilt} x={-6} y={-180} width={12} height={42} rx={4} />
          <circle className={classes.hilt} cy={-186} r={9} />
        </g>
        <circle className={classes.stab} r={22} />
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

/** The planets the hero readies in this system: those its owner controls. */
function readiedPlanets(tile: Tile, owner?: { faction: string | null; color: string | null }): string[] {
  return Object.keys(tile.planets).filter((planet) => {
    const holder = tile.planets[planet].controlledBy;
    return !!holder && (holder === owner?.faction || holder === owner?.color);
  });
}

/**
 * Sharsiss Hollow: a shell of black glass closes over the system facet by facet, its edges heat up,
 * it bursts - and every planet the Obsidian control burns awake (they are all readied).
 */
export function EternityMark({
  tile,
  index,
  owner,
}: {
  tile: Tile;
  index: number;
  owner?: { faction: string | null; color: string | null };
}) {
  const c = shapeCentre(tile);
  const planets = readiedPlanets(tile, owner);
  const suns = planets.length > 0 ? planets.map((planet) => markPoint(tile, planet)) : [c];
  return (
    <g style={vars({ "--k": index })} data-eternity>
      {suns.map((sun, i) => (
        <g key={planets[i] ?? "system"} transform={`translate(${sun.x} ${sun.y})`} data-planet={planets[i]}>
          <g className={classes.corona} style={vars({ "--i": i })}>
            <circle r={118} fill="url(#fxObsidianCorona)" />
            {seq(16, (k) => (
              <g key={k} transform={`rotate(${k * 22.5})`}>
                <path className={classes.tongue} d="M -11 -64 Q -5 -84 3 -108 Q 5 -84 11 -64 Z" style={vars({ "--t": k % 3 })} />
              </g>
            ))}
            <circle className={classes.coronaRim} r={63} />
          </g>
        </g>
      ))}
      <g transform={`translate(${c.x} ${c.y})`}>
        {FACETS.map((f, i) => (
          <g
            key={i}
            className={classes.facetFly}
            style={vars({ "--dx": `${f.dx}px`, "--dy": `${f.dy}px`, "--spin": `${f.spin}deg` })}
            data-facet
          >
            <polygon
              className={classes.facet}
              points={f.points}
              style={vars({ "--shade": f.shade, "--lag": `${f.lag}ms` })}
            />
          </g>
        ))}
        <circle className={classes.shellFlash} r={170} fill="url(#fxObsidianGlow)" />
      </g>
    </g>
  );
}
