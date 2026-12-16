/*
 * Per-faction portrait framing for the main-menu transmission (T-0538 table,
 * T-0539 values).
 *
 * Presentation-only table keyed by faction id: `scale` multiplies the
 * portrait box, `x`/`y` shift it by that many percent of the box (positive
 * x = right, positive y = down). Factions without an entry use the neutral
 * default.
 *
 * Values are tuned so every figure reads the same way in the hero: the
 * visible silhouette (measured from each portrait file's alpha channel,
 * alpha > 128) is scaled to ~92% of the hero height, its bottom stays
 * anchored at the hero's bottom edge, and its centre sits on the portrait
 * box centre — so head height and horizontal position match from faction
 * to faction. Most canvases are 1792×2400 (the box aspect), so they need
 * only a gentle nudge; the wide/short canvases need real help: deepwrought
 * (1792×1672) rendered at only ~70% of the box height, titans and cabal at
 * ~85–89%, and nekro's silhouette starts 23% down its canvas. `x` is also
 * nudged right where scaling up would crop more than ~3% of the box width
 * off the left edge. The three Keleres variants share one canvas
 * (`keleres.png`), so they share one framing. obsidian is a lore-only
 * channel (affirming quote in `FACTION_LORE`, not a backend faction), framed
 * by the same formula so the lore-derived coverage test needs no exception
 * for it (T-0539 attempt 2).
 *
 * The transform scales about the box centre (no `transform-origin` on
 * `.portraitBox`), which is why up-scaled figures carry a negative `y`:
 * `y ≈ -50·(scale-1)` keeps the bottom anchored instead of sinking the
 * figure below the hero edge.
 *
 * T-0601: `x` was re-derived so the figure's ALPHA SILHOUETTE (measured from
 * each PNG, alpha > 128, then browser-measured at 1920x1080) touches the
 * left screen edge instead of floating with a gap (worst: winnu +126px,
 * keleres +56px, yssaril +46px). For every channel whose silhouette started
 * right of the edge, `x` moved left by exactly that gap (`Δx = gap / boxW`,
 * boxW = 758px at 1080p); channels already cropped by the edge (negative
 * measured gap) keep their T-0539 centred values. Invariant for the whole
 * table: the box's own left edge never sits right of the screen edge,
 * `x - 50·(scale-1) <= 0` (portraitFraming.test.ts).
 *
 * T-0610: axis and celdauri are the first Discordant Stars lore channels
 * (menu only, PAX on). Rows derived from their PNG alpha silhouettes with the
 * same T-0539/T-0601 formula (silhouette 92% of hero height, bottom anchored,
 * left edge flush with the screen): celdauri's 864x1152 canvas has a wide
 * transparent left margin (x0=140/864), so it needs a strong left shift like
 * winnu; axis fills its canvas and lands almost at the neutral default.
 *
 * T-0658: remeasured all DS channels and Yin, Letnev, Hacan and Muaat.
 * With `contain` aligned left bottom, subtract the scaled transparent left
 * inset from 50*(scale-1) for x. Add the scaled transparent bottom inset
 * to -50*(scale-1) for y (Ghoti, Mortheus and Zelian end above the canvas
 * bottom). Both insets are percentages of the untransformed box.
 */

export interface PortraitFraming {
  /** Zoom factor applied to the portrait box (sane range 0.5–2). */
  scale: number;
  /** Horizontal shift, % of the portrait box (sane range -50..50). */
  x: number;
  /** Vertical shift, % of the portrait box (sane range -50..50). */
  y: number;
}

/** Neutral framing for factions with no entry in the table. */
export const DEFAULT_PORTRAIT_FRAMING: PortraitFraming = { scale: 1, x: 0, y: 0 };

/** Framing overrides by faction id (see the header for how they were derived). */
export const PORTRAIT_FRAMING: Record<string, PortraitFraming> = {
  arborec: { scale: 1.03, x: 1.5, y: -1.5 },
  argent: { scale: 1.094, x: 1, y: -4.7 },
  augers: { scale: 1.159, x: 3.93, y: -7.95 },
  axis: { scale: 0.983, x: -0.85, y: 0.85 },
  bastion: { scale: 0.997, x: -0.15, y: 0.1 },
  bentor: { scale: 1.015, x: -3.13, y: -0.75 },
  cabal: { scale: 1.123, x: 3.1, y: -6.1 },
  celdauri: { scale: 1.06, x: -14.18, y: -3 },
  cheiran: { scale: 1.056, x: 2.8, y: -2.8 },
  crimson: { scale: 1.092, x: -2.39, y: -4.6 },
  cymiae: { scale: 1.05, x: 2.5, y: -2.5 },
  deepwrought: { scale: 1.38, x: 13, y: -16.5 },
  dihmohn: { scale: 1.008, x: 0.4, y: -0.4 },
  edyn: { scale: 1.036, x: -11.03, y: -1.8 },
  empyrean: { scale: 1.081, x: -2.22, y: -4.1 },
  firmament: { scale: 0.979, x: -1.05, y: 1.1 },
  florzen: { scale: 1.124, x: -6.42, y: -6.2 },
  freesystems: { scale: 1.073, x: -0.32, y: -3.65 },
  ghemina: { scale: 1.047, x: 2.35, y: -2.35 },
  ghost: { scale: 1.014, x: -1.33, y: -0.7 },
  ghoti: { scale: 1.218, x: 7.66, y: 0.36 },
  gledge: { scale: 1.068, x: 3.4, y: -3.4 },
  hacan: { scale: 0.987, x: -0.65, y: 0.65 },
  jolnar: { scale: 1.023, x: 1.15, y: -1.2 },
  keleresa: { scale: 1.011, x: -8.85, y: -0.5 },
  keleresm: { scale: 1.011, x: -8.85, y: -0.5 },
  keleresx: { scale: 1.011, x: -8.85, y: -0.5 },
  khrask: { scale: 1.174, x: -2.31, y: -8.7 },
  kjalengard: { scale: 1, x: 0, y: 0 },
  kollecc: { scale: 1.117, x: -17.81, y: -5.85 },
  kolume: { scale: 1.066, x: 3.3, y: -3.3 },
  kortali: { scale: 0.983, x: -0.85, y: 0.85 },
  kyro: { scale: 1.15, x: -12.33, y: -7.5 },
  l1z1x: { scale: 1.012, x: -1.02, y: -0.6 },
  lanefir: { scale: 0.983, x: -0.85, y: 0.85 },
  letnev: { scale: 1.057, x: -12.56, y: -2.85 },
  lizho: { scale: 0.983, x: -0.85, y: 0.85 },
  mahact: { scale: 1.051, x: -3.02, y: -2.5 },
  mentak: { scale: 0.999, x: -6.34, y: 0.1 },
  mirveda: { scale: 1.005, x: 0.25, y: -0.25 },
  mortheus: { scale: 1.372, x: 1.41, y: -6.23 },
  muaat: { scale: 1.034, x: 1.64, y: -1.7 },
  mykomentori: { scale: 1.116, x: -7.76, y: -5.8 },
  naalu: { scale: 1.03, x: -2.72, y: -1.5 },
  naaz: { scale: 1.028, x: 1.09, y: -0.4 },
  nekro: { scale: 1.277, x: -4.92, y: -13.8 },
  nivyn: { scale: 0.985, x: -3.37, y: 0.75 },
  nokar: { scale: 0.983, x: -18.03, y: 0.85 },
  nomad: { scale: 1.068, x: -2.58, y: -3.4 },
  obsidian: { scale: 1.016, x: 0, y: -0.8 },
  olradin: { scale: 1.003, x: -6, y: -0.15 },
  ralnel: { scale: 1.17, x: -2.85, y: -8.5 },
  rohdhna: { scale: 1.062, x: 3.1, y: -3.1 },
  saar: { scale: 1.052, x: -0.6, y: -2.6 },
  sardakk: { scale: 1.03, x: 0, y: -1.5 },
  sol: { scale: 1.018, x: 0, y: -0.9 },
  titans: { scale: 1.194, x: 4.3, y: -9.7 },
  tnelis: { scale: 1.129, x: 5.67, y: -6.45 },
  vaden: { scale: 1.149, x: 7.45, y: -7.45 },
  vaylerian: { scale: 0.994, x: -0.3, y: 0.3 },
  veldyr: { scale: 1.007, x: 0.35, y: -0.35 },
  winnu: { scale: 1.012, x: -14.07, y: -0.6 },
  xxcha: { scale: 1.03, x: 1.5, y: -1.5 },
  yin: { scale: 1.011, x: -18.87, y: -0.55 },
  yssaril: { scale: 1.004, x: -5.02, y: -0.2 },
  zealots: { scale: 1.005, x: 0.25, y: -0.25 },
  zelian: { scale: 1.43, x: 17.53, y: 5.19 },
};

/** Framing for a faction: its table entry, or the neutral default. */
export function framingFor(factionId: string): PortraitFraming {
  const entry = PORTRAIT_FRAMING[factionId];
  return entry ? { ...entry } : { ...DEFAULT_PORTRAIT_FRAMING };
}
