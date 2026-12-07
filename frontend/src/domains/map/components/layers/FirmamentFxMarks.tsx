/**
 * The Firmament / The Obsidian on the board (RULES.md 62.30, 64.4):
 *
 * - **Sharsiss - Knife in the Back** (`HERO_BOARD_FX.firmamenthero`, 5.2 s, area `firmament_coil`
 *   = the homes of the players whose control tokens went on a plot): a serpent winds twice around
 *   each home and tightens; at the flash (3.2 s) the sword Obsidian comes down and pins a plot card
 *   with a control token beside the planet.
 * - **The Blade's Orchestra** (`OBSIDIAN_BOARD_FX.orchestra`, 8 s, areas = the flipped home,
 *   then the puppeted homes): three beats - the home turns over (2.2 s edge-on, lands 2.7 s), the
 *   revealed plot cards turn face up (3.8 s), one cut falls on every puppet's home (5.6 s).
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



const hexPoints = (r: number) => seq(6, (i) => polar(i * 60, r).join(" ")).join(" ");
/** The slab of black glass over the whole home tile, and its cut face (centre to each corner). */
const SLAB = hexPoints(164);
const SLAB_INNER = hexPoints(132);
const SLAB_FACETS = seq(6, (i) => {
  const [x, y] = polar(i * 60, 164);
  return `M 0 0 L ${x} ${y}`;
}).join(" ");

/** Card size and the widest the row of revealed plots may get (board px). */
const PLOT = { w: 58, h: 82 };
const PLOT_ROW = 300;
/** The plot cards turn one after another, the whole row within this (ms). */
const PLOT_STAGGER = 200;
const PLOT_STAGGER_MAX = 800;

/**
 * Where the revealed plot cards lie over the home: a shallow fan centred a little above the
 * middle, and when each one turns. Fixed - every player sees the same row.
 */
export function plotLayout(count: number) {
  const n = Math.max(0, Math.floor(count));
  const gap = n > 1 ? Math.min(PLOT.w + 18, PLOT_ROW / (n - 1)) : 0;
  const step = n > 1 ? Math.min(PLOT_STAGGER, PLOT_STAGGER_MAX / (n - 1)) : 0;
  return seq(n, (k) => {
    const off = k - (n - 1) / 2;
    return {
      x: Number((off * gap).toFixed(1)),
      y: Number((-24 + Math.abs(off) * 6).toFixed(1)),
      tilt: Number((off * 4).toFixed(1)),
      lag: Math.round(k * step),
    };
  });
}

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

/** The blade on a revealed plot card (the sword Obsidian, `factionLore.ts`), centred on (0, 0). */
const PLOT_BLADE = "M 0 26 L -5 14 L -4 -24 L 4 -24 L 5 14 Z M -12 -24 L 12 -24 L 9 -29 L -9 -29 Z";
/** The face-down back: two nested diamonds, as on the Firmament's plot mark. */
const PLOT_BACK = "M 0 -26 L 17 0 L 0 26 L -17 0 Z M 0 -15 L 10 0 L 0 15 L -10 0 Z";

/**
 * The Blade's Orchestra (card: "Flip your home system ... and all of your in-play plot cards";
 * lore, `cardLore.ts`: "every cut falls in rhythm") in three beats on the `ORCHESTRA_BEATS` clock:
 * 1. a slab of black glass settles on the home and turns over like the tile it covers - edge-on the
 *    Obsidian side is swapped in underneath (`revealAt`), and it drops back down with a thud;
 * 2. the revealed plot cards (`plots`, from the `plot_revealed` facts) rise out of the home face
 *    down and turn face up, one after another;
 * 3. a string runs from the home to every puppet's home, they snap taut together and ONE blade cut
 *    falls on every puppet on the same beat - no per-puppet delay, however many there are.
 */
export function OrchestraMark({
  home,
  puppets,
  plots = 0,
}: {
  home: Tile;
  puppets: Tile[];
  plots?: number;
}) {
  const h = shapeCentre(home);
  const anchor = { x: h.x, y: h.y - 30 };
  return (
    <g data-orchestra>
      {/* Beat 1: the home turns over. */}
      <g transform={`translate(${h.x} ${h.y})`} data-slab>
        <g className={classes.slab}>
          <polygon className={classes.slabShadow} points={SLAB} />
          <g className={classes.slabLift}>
            <g className={classes.slabTurn}>
              <g className={classes.faceFront}>
                <polygon className={classes.slabFront} points={SLAB} fill="url(#fxObsidianGlass)" />
                <polygon className={classes.slabLine} points={SLAB_INNER} />
              </g>
              <g className={classes.faceBack}>
                <polygon className={classes.slabBack} points={SLAB} />
                <path className={classes.slabLine} d={SLAB_FACETS} />
              </g>
            </g>
          </g>
        </g>
        <polygon className={classes.landRing} points={SLAB} />
        <polygon className={classes.rim} points={SLAB} />
      </g>
      {/* Beat 3 (drawn under the cards): the strings to the puppets. */}
      {puppets.map((tile) => {
        const p = shapeCentre(tile);
        const sag = Math.max(anchor.y, p.y) + 130;
        return (
          <g key={tile.position} data-string>
            <path
              className={classes.stringSlack}
              d={`M ${anchor.x} ${anchor.y} Q ${(anchor.x + p.x) / 2} ${sag} ${p.x} ${p.y}`}
              pathLength={100}
            />
            <path className={classes.stringTaut} d={`M ${anchor.x} ${anchor.y} L ${p.x} ${p.y}`} />
          </g>
        );
      })}
      {/* Beat 2: the plot cards turn face up. */}
      <g transform={`translate(${h.x} ${h.y})`}>
        {plotLayout(plots).map((card, k) => (
          <g key={k} transform={`translate(${card.x} ${card.y}) rotate(${card.tilt})`}>
            <g className={classes.plot} data-plot>
              <g className={classes.plotTurn} style={vars({ "--lag": `${card.lag}ms` })}>
                <rect
                  className={classes.plotCard}
                  x={-PLOT.w / 2}
                  y={-PLOT.h / 2}
                  width={PLOT.w}
                  height={PLOT.h}
                  rx={5}
                />
                <path className={classes.plotBack} d={PLOT_BACK} />
                <path className={classes.plotFace} d={PLOT_BLADE} />
              </g>
            </g>
          </g>
        ))}
      </g>
      {/* Beat 3: one cut per puppet, every one on the same beat (no per-index delay). */}
      {puppets.map((tile) => {
        const p = shapeCentre(tile);
        const d = `M ${p.x + 92} ${p.y - 108} L ${p.x - 92} ${p.y + 108}`;
        return (
          <g key={tile.position} data-cut>
            <path className={classes.wound} d={d} />
            <path className={classes.cut} d={d} pathLength={100} />
          </g>
        );
      })}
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
