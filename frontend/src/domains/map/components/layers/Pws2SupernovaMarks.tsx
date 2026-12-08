/**
 * Prototype War Sun II (PAX) supernova - the map signature (`warsunnova`, recipe
 * `FACT_SIGNATURE_FX` in `signatureFx.ts`) and the lasting look of the system for the rest of the
 * action. Both are drawn INSIDE the tile (`MapTile`), at the anomaly-overlay level: under the planet
 * circles and the unit stacks, so the heat and the ash blend only with the tile art and the units
 * keep their colours (T-0213 review). The FX layer above the map only carries the run's clock, its
 * sounds and the light dim; its `warsunnova` mark draws nothing over the units.
 *
 * Source: the card (`assets/data/units/black_spectrum.json:193`: "assign a hit to this unit to
 * treat 1 system ... that contains your flagship as if it were a supernova for the duration of that
 * action") and its lore (`entities/lore/cardLore.ts` pws2: "its containment core burning brighter
 * and faster"). The war sun's white-hot core breaks out of its containment ring and the system
 * starts to burn like a small star. Unlike the hero's Nova Seed (`NovaMark`: a swelling star that
 * implodes, a white flash with spikes, a gas shell, ejecta and a nebula over a replaced tile) there
 * is no flash, no shell and no ejecta: one small core, two short plumes, a dim ember glow.
 */
import { useId, type CSSProperties } from "react";
import { HEX_PATH, TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import css from "./Pws2Supernova.module.css";

/** Muaat ember, the tone of the recipe (`FACT_SIGNATURE_FX`). */
const EMBER = "255 150 60";

/** A React id usable inside `url(#...)` (React wraps its ids in `«»` or `:`). */
const safeId = (id: string) => id.replace(/[^a-zA-Z0-9_-]/g, "");

const CX = TILE_WIDTH / 2;
const CY = TILE_HEIGHT / 2;

/** Core radius (px): its falloff spans about a tenth of the hex width. */
export const CORE_R = 17;
/** Plume length (px): at most ~40 % of the hex radius (`TILE_WIDTH / 2`). */
export const PLUME_LENGTH = 66;
/** Tilt of the war sun's containment ring and of the plumes it vents along (deg). */
const AXIS = -18;

/** The containment ring: an ellipse broken into four arcs (start/end angle on the ellipse, deg). */
const RING = { rx: 40, ry: 14 };
const RING_ARCS: [number, number][] = [
  [14, 76],
  [104, 166],
  [194, 256],
  [284, 346],
];
const onRing = (deg: number) => {
  const t = (deg * Math.PI) / 180;
  return { x: RING.rx * Math.cos(t), y: RING.ry * Math.sin(t) };
};
/** Each arc as a path, with the direction it drifts away in when the ring breaks. */
export const RING_SEGMENTS = RING_ARCS.map(([a, b]) => {
  const p = onRing(a);
  const q = onRing(b);
  const mid = ((a + b) / 2) * (Math.PI / 180);
  return {
    d: `M ${p.x.toFixed(1)} ${p.y.toFixed(1)} A ${RING.rx} ${RING.ry} 0 0 1 ${q.x.toFixed(1)} ${q.y.toFixed(1)}`,
    dx: Math.round(Math.cos(mid) * 22),
    dy: Math.round(Math.sin(mid) * 10),
  };
});

/** A tapered plume pointing along +x: wide and dense at the core, thin at its tip. */
const PLUME = `M 6 -9 C 22 -14 44 -9 ${PLUME_LENGTH} 0 C 44 9 22 14 6 9 Z`;

/** Ash banks rolling out along the plumes: angle from the axis (deg), distance (px), size, lag. */
const ASH = [
  { angle: 6, dist: 70, rx: 30, ry: 14, lag: 0 },
  { angle: 184, dist: 72, rx: 32, ry: 15, lag: 0.04 },
  { angle: 26, dist: 52, rx: 22, ry: 11, lag: 0.09 },
  { angle: 206, dist: 54, rx: 24, ry: 11, lag: 0.12 },
];

/** The ignition of a running signature (`ms` = the run's clock); absent = the lasting look. */
export type SupernovaIgnition = { id: number; ms: number };

/**
 * The system as a temporary supernova, drawn in the tile under its planet circles and units.
 * Lasting (no `ignition`): a dim ember glow from the centre, a small banked core, a faint warm rim on
 * the inner hex edge and the tile art darkened towards the edges - static, no pulse. Igniting: the
 * war sun's white-hot core flares inside its containment ring, the ring breaks into four arcs that
 * drift apart and fade, two short plumes vent with ash rolling out, and the glow rises into the
 * lasting look, which the tile then keeps.
 */
export function Pws2SupernovaOverlay({
  show,
  ignition = null,
}: {
  show: boolean;
  ignition?: SupernovaIgnition | null;
}) {
  const uid = safeId(useId());
  if (!show) return null;
  const ids = {
    glow: `pws2Glow${uid}`,
    shade: `pws2Shade${uid}`,
    core: `pws2Core${uid}`,
    plume: `pws2Plume${uid}`,
    rough: `pws2Rough${uid}`,
    soft: `pws2Soft${uid}`,
    halo: `pws2Halo${uid}`,
  };
  const igniting = ignition !== null;
  const box = {
    viewBox: `0 0 ${TILE_WIDTH} ${TILE_HEIGHT}`,
    width: TILE_WIDTH,
    height: TILE_HEIGHT,
  };
  const clock = {
    "--tone": EMBER,
    ...(igniting ? { "--fx-ms": `${ignition.ms}ms` } : {}),
  } as CSSProperties;
  const heat = igniting ? css.heatIgnite : undefined;
  return (
    <>
      {/* Normal blend with the tile art: the darkening towards the edges and the ash. */}
      <svg
        {...box}
        key={`shade-${ignition?.id ?? "lasting"}`}
        className={css.overlay}
        style={clock}
        data-state={igniting ? "igniting" : "lasting"}
        role="img"
        aria-label="Supernova for this action (Prototype War Sun II)"
      >
        <defs>
          <radialGradient id={ids.shade} cx="50%" cy="50%" r="55%">
            <stop offset="0%" style={{ stopColor: "rgb(8 4 2)", stopOpacity: 0 }} />
            <stop offset="55%" style={{ stopColor: "rgb(8 4 2)", stopOpacity: 0.06 }} />
            <stop offset="100%" style={{ stopColor: "rgb(8 4 2)", stopOpacity: 0.4 }} />
          </radialGradient>
          <filter id={ids.soft} x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="6" />
          </filter>
          <radialGradient id={ids.core}>
            <stop offset="0%" style={{ stopColor: "#fff", stopOpacity: 1 }} />
            <stop offset="28%" style={{ stopColor: "rgb(255 238 205)", stopOpacity: 1 }} />
            <stop offset="62%" style={{ stopColor: "rgb(var(--tone))", stopOpacity: 0.85 }} />
            <stop offset="100%" style={{ stopColor: "rgb(70 22 8)", stopOpacity: 0 }} />
          </radialGradient>
          <linearGradient id={ids.plume} gradientUnits="userSpaceOnUse" x1={6} y1={0} x2={PLUME_LENGTH} y2={0}>
            <stop offset="0%" style={{ stopColor: "rgb(255 236 196)", stopOpacity: 1 }} />
            <stop offset="28%" style={{ stopColor: "rgb(255 160 64)", stopOpacity: 0.95 }} />
            <stop offset="68%" style={{ stopColor: "rgb(var(--tone))", stopOpacity: 0.5 }} />
            <stop offset="100%" style={{ stopColor: "rgb(var(--tone))", stopOpacity: 0 }} />
          </linearGradient>
          {/* Static turbulence on the plume edges: computed once, never animated. */}
          <filter id={ids.rough} x="-30%" y="-80%" width="160%" height="260%">
            <feTurbulence type="fractalNoise" baseFrequency="0.07" numOctaves="2" seed="5" result="noise" />
            <feDisplacementMap in="SourceGraphic" in2="noise" scale="7" xChannelSelector="R" yChannelSelector="G" />
            <feGaussianBlur stdDeviation="1.4" />
          </filter>
        </defs>
        <path className={heat} d={HEX_PATH} fill={`url(#${ids.shade})`} data-part="shade" />
        {igniting &&
          ASH.map((a, i) => (
            <g key={i} transform={`translate(${CX} ${CY}) rotate(${AXIS + a.angle})`}>
              <g
                className={css.ash}
                data-part="ash"
                style={{ "--dist": `${a.dist}px`, "--lag": a.lag } as CSSProperties}
              >
                <g filter={`url(#${ids.soft})`}>
                  <ellipse className={css.ashBank} rx={a.rx} ry={a.ry} />
                </g>
              </g>
            </g>
          ))}
        {/* The light sources in their true colours (a screen blend turns orange pink over the blue
            art); small, at the centre, still under the units. */}
        <g transform={`translate(${CX} ${CY})`}>
          {igniting && (
            <g transform={`rotate(${AXIS})`}>
              {[1, -1].map((side) => (
                // The animated group is OUTSIDE the filtered one: a filter whose input is scaled
                // to nothing paints a dark box in Chromium.
                <g key={side} transform={`scale(${side} 1)`}>
                  <g className={css.plume} data-part="plume">
                    <g filter={`url(#${ids.rough})`}>
                      <path d={PLUME} fill={`url(#${ids.plume})`} />
                    </g>
                  </g>
                </g>
              ))}
              {RING_SEGMENTS.map((s, i) => (
                <path
                  key={i}
                  className={css.ringArc}
                  d={s.d}
                  data-part="ring"
                  style={{ "--dx": `${s.dx}px`, "--dy": `${s.dy}px`, "--i": i } as CSSProperties}
                />
              ))}
            </g>
          )}
          <circle
            className={igniting ? css.coreIgnite : css.coreLasting}
            r={CORE_R}
            fill={`url(#${ids.core})`}
            data-part="core"
          />
        </g>
      </svg>
      {/* Screen blend: light added to the tile art, so planets keep their colours under it. */}
      <svg {...box} key={`glow-${ignition?.id ?? "lasting"}`} className={css.overlayLight} style={clock}>
        <defs>
          <radialGradient id={ids.glow} cx="50%" cy="50%" r="50%">
            <stop offset="0%" style={{ stopColor: "rgb(255 220 170)", stopOpacity: 0.85 }} />
            <stop offset="20%" style={{ stopColor: "rgb(var(--tone))", stopOpacity: 0.62 }} />
            <stop offset="55%" style={{ stopColor: "rgb(210 86 30)", stopOpacity: 0.26 }} />
            <stop offset="100%" style={{ stopColor: "rgb(120 40 14)", stopOpacity: 0 }} />
          </radialGradient>
          <filter id={ids.halo} x="-10%" y="-10%" width="120%" height="120%">
            <feGaussianBlur stdDeviation="4" />
          </filter>
        </defs>
        <circle className={heat} cx={CX} cy={CY} r={170} fill={`url(#${ids.glow})`} data-part="glow" />
        <path
          className={`${css.innerRim} ${heat ?? ""}`}
          d={HEX_PATH}
          transform={`translate(${CX} ${CY}) scale(0.93) translate(${-CX} ${-CY})`}
          filter={`url(#${ids.halo})`}
          data-part="rim"
        />
      </svg>
    </>
  );
}

/**
 * The `warsunnova` mark of the FX layer above the map: deliberately empty. The signature is drawn
 * by the tile itself (`Pws2SupernovaOverlay` with an ignition), under the units.
 */
export function WarSunNova() {
  return <g data-glyph="warsunnova" />;
}
