/**
 * The Crimson Rebellion on the board (RULES.md 62.28, 64.4):
 *
 * - **Fragment Reality** (`HERO_BOARD_FX.crimsonhero`, 6 s, area `crimson_fragment` = the space
 *   combat): reality over the system cracks like a mirror, the shards drift apart and spin, each
 *   showing a ship of another reality; at the flash (3.1 s) they slam back together and the
 *   phantom fleet steps out of the seams.
 * - **Breach** (`CRIMSON_BOARD_FX`): `breachopen` tears a rift and drops the inactive token,
 *   `breachignite` sets it ablaze and flips the token to its active side, `breachquiet` flips it
 *   back while the fire dies, `breachseal` stitches the rift shut.
 * - **Sever** (`sever`): a crimson shear arc cuts the wormhole mouth, its two lips drift apart and
 *   go dark, and the sever token settles.
 *
 * Fixed layouts (no `Math.random` in render - everybody sees the same effect).
 */
import type { CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { tokenArtHref } from "@/shared/assets/tokenArt";
import { shapeCentre } from "./CreussFxMarks";
import classes from "./CrimsonFx.module.css";

const vars = (v: Record<string, string | number>) => v as CSSProperties;
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));
const polar = (angle: number, r: number): [number, number] => {
  const rad = (angle * Math.PI) / 180;
  return [Number((Math.cos(rad) * r).toFixed(1)), Number((Math.sin(rad) * r).toFixed(1))];
};

/** Shards of the broken mirror: kite-shaped pieces around an off-centre impact point. */
export const SHARDS = seq(9, (i) => {
  const start = i * 40 + ((i * 17) % 13);
  const end = (i + 1) * 40 + (((i + 1) * 17) % 13);
  const reach = 118 + ((i * 29) % 34);
  const [ax, ay] = polar(start, reach * 0.72);
  const [bx, by] = polar((start + end) / 2, reach);
  const [cx, cy] = polar(end, reach * 0.72);
  const [dx, dy] = polar((start + end) / 2, 46 + ((i * 11) % 20));
  return {
    d: `M 0 0 L ${ax} ${ay} L ${bx} ${by} L ${cx} ${cy} Z`,
    dx,
    dy,
    spin: (i % 2 ? 1 : -1) * (14 + ((i * 7) % 16)),
    /** Every third shard shows a ship silhouette of another reality. */
    ship: i % 3 === 0 ? polar((start + end) / 2, reach * 0.6) : null,
  };
});

/** A jagged vertical tear, `h` tall, centred on (0, 0). */
export function tearPath(h: number, w: number, kinks = 7): string {
  const side = (sign: number) =>
    seq(kinks - 1, (k) => {
      const y = -h / 2 + (h * (k + 1)) / kinks;
      const swell = Math.sin(((k + 1) / kinks) * Math.PI);
      const jag = k % 2 ? 0.55 : 1;
      return `${(sign * w * swell * jag).toFixed(1)} ${y.toFixed(1)}`;
    });
  return `M 0 ${-h / 2} L ${side(1).join(" L ")} L 0 ${h / 2} L ${side(-1).reverse().join(" L ")} Z`;
}

/** Cracks running out of a breach: angle (deg), length, delay (ms). */
export const CRACKS = seq(7, (i) => ({
  angle: i * 51 + ((i * 23) % 19),
  reach: 62 + ((i * 37) % 46),
  lag: 260 + i * 60,
}));
/** Flames licking out of an ignited breach: x offset, height, delay (ms). */
export const FLAMES = seq(8, (i) => ({
  x: ((i * 13) % 44) - 22,
  h: 40 + ((i * 19) % 38),
  lag: 500 + ((i * 83) % 520),
}));


/** A ship silhouette (wedge hull with two fins), nose up, centred on (0, 0). */
const SHIP = "M 0 -22 L 8 2 L 18 16 L 6 12 L 0 18 L -6 12 L -18 16 L -8 2 Z";

const BREACH_TOKEN = {
  active: "/tokens/token_breachActive.png",
  inactive: "/tokens/token_breachInactive.png",
};
const SEVER_TOKEN = "/tokens/token_severed.png";

/** Gradients (tone from `--tone` of the layer). */
export function CrimsonFxDefs() {
  const tone = (a: number) => ({ stopColor: "rgb(var(--tone))", stopOpacity: a });
  const hot = (a: number) => ({ stopColor: "rgb(255 226 210)", stopOpacity: a });
  return (
    <defs>
      <radialGradient id="fxCrimsonGlow">
        <stop offset="0%" style={hot(0.95)} />
        <stop offset="30%" style={tone(0.8)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
      <linearGradient id="fxCrimsonTear" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0%" style={tone(0.9)} />
        <stop offset="50%" style={hot(1)} />
        <stop offset="100%" style={tone(0.9)} />
      </linearGradient>
      <linearGradient id="fxCrimsonShard" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" style={hot(0.5)} />
        <stop offset="45%" style={tone(0.22)} />
        <stop offset="100%" style={tone(0.6)} />
      </linearGradient>
    </defs>
  );
}

/** Homesick Phantom - Fragment Reality over the combat's system. */
export function FragmentMark({ tile }: { tile: Tile }) {
  const c = shapeCentre(tile);
  return (
    <g transform={`translate(${c.x} ${c.y})`}>
      <circle className={classes.voidGlow} r={150} fill="url(#fxCrimsonGlow)" />
      {SHARDS.map((s, i) => (
        <g
          key={i}
          className={classes.shard}
          data-shard
          style={vars({ "--i": i, "--dx": `${s.dx}px`, "--dy": `${s.dy}px`, "--spin": `${s.spin}deg` })}
        >
          <path d={s.d} fill="url(#fxCrimsonShard)" className={classes.shardGlass} />
          {s.ship && (
            <path d={SHIP} className={classes.echo} transform={`translate(${s.ship[0]} ${s.ship[1]})`} />
          )}
        </g>
      ))}
      {seq(5, (i) => {
        const [x, y] = polar(i * 72 - 90, 62);
        return (
          <g key={i} transform={`translate(${x} ${y})`}>
            <path className={classes.phantom} d={SHIP} data-phantom style={vars({ "--i": i })} />
          </g>
        );
      })}
      <circle className={classes.rejoin} r={70} />
    </g>
  );
}

/** What happens to a breach (the moment's `fx`, passed as the run's id). */
export type BreachStage = "breachopen" | "breachignite" | "breachquiet" | "breachseal";

/** A breach token placed (`side` = its side), flipped or removed in this system. */
export function BreachMark({ tile, stage, active }: { tile: Tile; stage: BreachStage; active: boolean }) {
  const c = shapeCentre(tile);
  const token = (side: "active" | "inactive", className: string) => (
    <image
      className={className}
      {...tokenArtHref(BREACH_TOKEN[side])}
      x={-24}
      y={-40}
      width={48}
      height={80}
      data-token={side}
    />
  );
  const flip = stage === "breachignite" || stage === "breachquiet";
  return (
    <g transform={`translate(${c.x} ${c.y})`} data-stage={stage}>
      <circle className={classes.breachGlow} data-stage={stage} r={118} fill="url(#fxCrimsonGlow)" />
      {stage === "breachopen" &&
        CRACKS.map((k, i) => (
          <g key={i} transform={`rotate(${k.angle})`}>
            <path
              className={classes.crack}
              d={`M 0 -14 L 5 ${-k.reach * 0.45} L -4 ${-k.reach * 0.7} L 2 ${-k.reach}`}
              pathLength={100}
              style={vars({ "--lag": `${k.lag}ms` })}
            />
          </g>
        ))}
      <path className={classes.tear} data-stage={stage} d={tearPath(168, 26)} fill="url(#fxCrimsonTear)" />
      {stage === "breachignite" &&
        FLAMES.map((f, i) => (
          <g key={i} transform={`translate(${f.x} 20)`}>
            <path
              className={classes.flame}
              d={`M -9 0 Q -12 ${-f.h * 0.5} 0 ${-f.h} Q 12 ${-f.h * 0.5} 9 0 Z`}
              style={vars({ "--lag": `${f.lag}ms` })}
            />
          </g>
        ))}
      {stage === "breachseal" &&
        seq(5, (i) => (
          <line
            key={i}
            className={classes.stitch}
            x1={-20}
            x2={20}
            y1={-56 + i * 28}
            y2={-48 + i * 28}
            pathLength={100}
            style={vars({ "--i": i })}
          />
        ))}
      {flip ? (
        <>
          {token(stage === "breachignite" ? "inactive" : "active", classes.tokenFrom)}
          {token(stage === "breachignite" ? "active" : "inactive", classes.tokenTo)}
        </>
      ) : (
        token(
          active ? "active" : "inactive",
          stage === "breachseal" ? classes.tokenGone : classes.tokenDrop,
        )
      )}
    </g>
  );
}

/**
 * The Sever shear: an arc of a wide circle that passes through the middle of the wormhole mouth
 * (`centre`, `r`), drawn from `from` to `to` (deg on that circle). Not a straight blade: the blade
 * is the Obsidian's (T-0043); the Crimson's own word is "a crimson arc sheared the jump-lane"
 * (`cardLore.ts` sever).
 */
export const SEVER_SHEAR = { centre: [-30, 232] as [number, number], r: 234, from: -121, to: -45 };
/** The wormhole mouth the shear cuts: its radius, and how far each lip drifts off the cut. */
export const SEVER_MOUTH = { r: 58, drift: 26 };

/** A point on the shear circle at `deg`. */
const shearAt = (deg: number): [number, number] => {
  const [x, y] = polar(deg, SEVER_SHEAR.r);
  return [Number((SEVER_SHEAR.centre[0] + x).toFixed(1)), Number((SEVER_SHEAR.centre[1] + y).toFixed(1))];
};

/**
 * Sever (place the sever token in a system with your units; its wormholes have no effect during
 * movement, `promissory_notes/thunders_edge.json:41`). The wormhole mouth turns slowly in the
 * system; a crimson shear arc is drawn across it (the card's lore: "A crimson arc sheared the
 * jump-lane, leaving the pursuing cruisers drifting blind", `cardLore.ts:213`), the mouth comes apart
 * along the cut, its two lips drift off and go dark, and the sever token settles where it was.
 * No blade, no white flash.
 */
export function SeverMark({ tile }: { tile: Tile }) {
  const c = shapeCentre(tile);
  const [ax, ay] = shearAt(SEVER_SHEAR.from);
  const [bx, by] = shearAt(SEVER_SHEAR.to);
  const { centre, r } = SEVER_SHEAR;
  const shear = `M ${ax} ${ay} A ${r} ${r} 0 0 1 ${bx} ${by}`;
  // Each lip leaves the cut along the shear circle's normal at the middle of the mouth.
  const len = Math.hypot(centre[0], centre[1]);
  const normal = [-centre[0] / len, -centre[1] / len];
  const id = `fxSever-${tile.position}`;
  const lip = (side: 1 | -1) => (
    <g
      key={side}
      className={classes.lip}
      data-part="lip"
      clipPath={`url(#${id}-${side > 0 ? "out" : "in"})`}
      style={vars({
        "--dx": `${(normal[0] * side * SEVER_MOUTH.drift).toFixed(1)}px`,
        "--dy": `${(normal[1] * side * SEVER_MOUTH.drift).toFixed(1)}px`,
      })}
    >
      <circle className={classes.mouth} r={SEVER_MOUTH.r} />
      <g className={classes.mouthTurn}>
        {[0.72, 0.44].map((k) => (
          <ellipse key={k} className={classes.mouthRing} rx={SEVER_MOUTH.r * k} ry={SEVER_MOUTH.r * k * 0.82} />
        ))}
      </g>
      <circle className={classes.mouthRim} r={SEVER_MOUTH.r} />
    </g>
  );
  return (
    <g transform={`translate(${c.x} ${c.y})`} data-mark="sever">
      <defs>
        {/* The two sides of the shear circle: inside it (the lip below the cut), outside (above). */}
        <clipPath id={`${id}-in`}>
          <circle cx={centre[0]} cy={centre[1]} r={r} />
        </clipPath>
        <clipPath id={`${id}-out`}>
          <path
            clipRule="evenodd"
            d={`M -400 -400 H 400 V 400 H -400 Z M ${centre[0] - r} ${centre[1]} a ${r} ${r} 0 1 0 ${r * 2} 0 a ${r} ${r} 0 1 0 ${-r * 2} 0 Z`}
          />
        </clipPath>
      </defs>
      {lip(1)}
      {lip(-1)}
      <path className={classes.shearGlow} data-part="shear" d={shear} pathLength={100} />
      <path className={classes.shear} d={shear} pathLength={100} />
      <image
        className={classes.severToken}
        {...tokenArtHref(SEVER_TOKEN)}
        x={-30}
        y={-30}
        width={60}
        height={60}
      />
    </g>
  );
}
