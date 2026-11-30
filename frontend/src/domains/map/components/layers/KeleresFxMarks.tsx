/**
 * The Council Keleres on the board (RULES.md 62.25, 64.4) — one mark per Tribunii hero:
 *
 * - **Overwing Zeta** (`HERO_BOARD_FX.keleresherokuuasi`, 5.6 s, area `keleres_overwing`): over
 *   the space combat the Tribunii seal (triple ring + three-pointed council star) unfolds, a wing
 *   of three chevrons (the flagship leading) dives in along streak trails; at the flash (2.3 s)
 *   they brake into the system and two arrival shockwaves roll out.
 * - **Erwan's Covenant** (`keleresheroharka`, 5.4 s, area `keleres_covenant`): a ring of
 *   face-down cards fans out over the Keleres home and spins; the cards flip one by one, three
 *   blaze gold and are drawn into the centre, the rest dim and dissolve; at the flash (3.6 s) the
 *   covenant seal (an eye between crossed quills) closes over them.
 * - **Operation Archon** (`keleresheroodlynn`, 5.8 s, area `keleres_archon` = Mecatol Rex): the
 *   senate ring of voting pillars rises, six of them (the additional votes) climb higher; at the
 *   flash (3.3 s) the hexagonal council gavel slams down, a shockwave and a ring of trade goods
 *   and command tokens burst outward.
 *
 * Fixed layouts (no `Math.random` in render — everybody sees the same effect).
 */
import type { CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { shapeCentre } from "./CreussFxMarks";
import classes from "./KeleresFx.module.css";

const vars = (v: Record<string, string | number>) => v as CSSProperties;
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));

/** Ships of the Overwing wing: offset from the system centre, scale (the flagship leads). */
export const WING = [
  { dx: 0, dy: 0, scale: 1.35, lag: 0 },
  { dx: -78, dy: 64, scale: 0.95, lag: 140 },
  { dx: 78, dy: 64, scale: 0.95, lag: 220 },
];
/** Cards of Erwan's Covenant (12 in the ring; `drawn` = the 3 component-action cards). */
export const COVENANT_CARDS = 12;
export const DRAWN = new Set([2, 6, 10]);
/** Voting pillars of the senate ring; the first `ARCHON_VOTES` rise higher (6 extra votes). */
export const SENATE = 18;
export const ARCHON_VOTES = 6;

/** A point on a circle of radius `r` at `deg` degrees. */
export function polar(r: number, deg: number): { x: number; y: number } {
  const a = (deg * Math.PI) / 180;
  return { x: r * Math.cos(a), y: r * Math.sin(a) };
}

/** A council star with `points` points (outer radius `r`, inner `r * inner`). */
export function starPath(r: number, points = 3, inner = 0.38): string {
  return (
    seq(points * 2, (k) => {
      const p = polar(k % 2 ? r * inner : r, -90 + (180 / points) * k);
      return `${k ? "L" : "M"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`;
    }).join(" ") + " Z"
  );
}

/** A chevron (wing) pointing down-right, `size` long. */
export function chevronPath(size: number): string {
  const s = size;
  return `M ${-s} ${-s * 0.55} L 0 0 L ${-s} ${s * 0.55} L ${-s * 0.62} 0 Z`;
}

/** A flat-top hexagon of radius `r` centred on (0, 0). */
export function hexPath(r: number): string {
  return (
    seq(6, (k) => {
      const p = polar(r, 60 * k);
      return `${k ? "L" : "M"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`;
    }).join(" ") + " Z"
  );
}

/** Gradients (tone from `--tone` of the layer). */
export function KeleresFxDefs() {
  const c = (color: string, opacity = 1) => ({ stopColor: color, stopOpacity: opacity });
  const tone = (a: number) => c("rgb(var(--tone))", a);
  return (
    <defs>
      <radialGradient id="fxKeleresGlow">
        <stop offset="0%" style={c("#fff", 0.9)} />
        <stop offset="35%" style={tone(0.55)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
      <linearGradient id="fxKeleresTrail" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0%" style={tone(0)} />
        <stop offset="100%" style={tone(0.9)} />
      </linearGradient>
      <linearGradient id="fxKeleresPillar" x1="0" y1="1" x2="0" y2="0">
        <stop offset="0%" style={tone(0.9)} />
        <stop offset="100%" style={c("#fff", 0)} />
      </linearGradient>
    </defs>
  );
}

/** The Tribunii seal: triple ring and the three-pointed council star. */
function TribuniiSeal({ r, className }: { r: number; className: string }) {
  return (
    <g className={className}>
      <circle className={classes.sealRing} r={r} />
      <circle className={classes.sealRing} r={r * 0.82} />
      <circle className={classes.sealRingThin} r={r * 0.66} />
      <path className={classes.sealStar} d={starPath(r * 0.6)} />
    </g>
  );
}

/** Overwing Zeta over the space combat `tile`. */
export function OverwingMark({ tile }: { tile: Tile }) {
  const centre = shapeCentre(tile);
  return (
    <g className={classes.overwing} data-mark="overwing" transform={`translate(${centre.x} ${centre.y})`}>
      <circle className={classes.glow} r={220} fill="url(#fxKeleresGlow)" />
      <TribuniiSeal r={150} className={classes.seal} />
      {WING.map((ship, k) => (
        <g key={k} transform={`translate(${ship.dx} ${ship.dy})`}>
          <g className={classes.ship} data-ship style={vars({ "--lag": `${ship.lag}ms` })}>
            <rect className={classes.trail} x={-260} y={-5} width={240} height={10} fill="url(#fxKeleresTrail)" />
            <path className={classes.chevron} d={chevronPath(34 * ship.scale)} />
          </g>
        </g>
      ))}
      <circle className={classes.wave} data-wave r={120} />
      <circle className={`${classes.wave} ${classes.waveLate}`} data-wave r={120} />
    </g>
  );
}

/** Erwan's Covenant over the Keleres home `tile`. */
export function CovenantMark({ tile }: { tile: Tile }) {
  const centre = shapeCentre(tile);
  return (
    <g className={classes.covenant} data-mark="covenant" transform={`translate(${centre.x} ${centre.y})`}>
      <circle className={classes.glow} r={200} fill="url(#fxKeleresGlow)" />
      <g className={classes.cardRing}>
        {seq(COVENANT_CARDS, (k) => {
          const p = polar(150, (360 / COVENANT_CARDS) * k);
          return (
            <g key={k} transform={`translate(${p.x.toFixed(1)} ${p.y.toFixed(1)}) rotate(${(360 / COVENANT_CARDS) * k + 90})`}>
              <rect
                className={DRAWN.has(k) ? `${classes.card} ${classes.cardDrawn}` : classes.card}
                data-card={DRAWN.has(k) ? "drawn" : "returned"}
                x={-17}
                y={-24}
                width={34}
                height={48}
                rx={4}
                style={vars({ "--k": k, "--dx": `${(-p.x).toFixed(1)}px`, "--dy": `${(-p.y).toFixed(1)}px` })}
              />
            </g>
          );
        })}
      </g>
      <g className={classes.covenantSeal} data-seal>
        <path className={classes.quill} d="M -70 50 L 70 -50" />
        <path className={classes.quill} d="M -70 -50 L 70 50" />
        <path className={classes.eye} d="M -46 0 Q 0 -34 46 0 Q 0 34 -46 0 Z" />
        <circle className={classes.pupil} r={11} />
      </g>
    </g>
  );
}

/** Operation Archon over Mecatol Rex `tile`. */
export function ArchonMark({ tile }: { tile: Tile }) {
  const centre = shapeCentre(tile);
  return (
    <g className={classes.archon} data-mark="archon" transform={`translate(${centre.x} ${centre.y})`}>
      <circle className={classes.glow} r={230} fill="url(#fxKeleresGlow)" />
      <g className={classes.senate}>
        {seq(SENATE, (k) => {
          const p = polar(165, (360 / SENATE) * k - 90);
          const vote = k < ARCHON_VOTES;
          return (
            <rect
              key={k}
              className={vote ? `${classes.pillar} ${classes.pillarVote}` : classes.pillar}
              data-pillar={vote ? "vote" : "seat"}
              x={p.x - 6}
              y={p.y - (vote ? 110 : 60)}
              width={12}
              height={vote ? 110 : 60}
              fill="url(#fxKeleresPillar)"
              style={vars({ "--k": k })}
            />
          );
        })}
      </g>
      <g className={classes.gavel} data-gavel>
        <path className={classes.gavelHex} d={hexPath(70)} />
        <path className={classes.sealStar} d={starPath(44)} />
      </g>
      <circle className={classes.wave} data-wave r={140} />
      <g className={classes.tokens}>
        {seq(12, (k) => {
          const p = polar(1, k * 30 + 15);
          return (
            <circle
              key={k}
              className={k % 2 ? classes.tokenCommand : classes.tokenTrade}
              data-token
              r={k % 2 ? 9 : 7}
              style={vars({ "--tx": `${(p.x * 230).toFixed(1)}px`, "--ty": `${(p.y * 230).toFixed(1)}px`, "--k": k })}
            />
          );
        })}
      </g>
    </g>
  );
}
