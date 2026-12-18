import {
  BOX,
  FACES,
  apply,
  mul,
  restMatrix,
  rotX,
  rotY,
  rotZ,
  shade,
  type Face,
  type Mat,
  type Vec,
} from "./dieGeometry";
import type { DieSide } from "./diceRoll";
import { clientToLayoutPx, getUiScale } from "@/utils/layoutViewport";

/**
 * Draws the d10s of a throw on ONE 2D canvas. Each die is the solid of `dieGeometry`: its faces are
 * projected here (perspective, hidden faces skipped) and filled with a texture of the side's
 * colour and the number, lit for its angle. One element per throw instead of 46 per die: 50 dice
 * as DOM faces meant 500 filtered 3D layers that the browser restyled in every frame (T-0032).
 *
 * The throw itself - path, spin, timing - is planned in `diceRoll`; nothing is decided here.
 */

/** Viewer distance (px in the 100 px box of a die); every die is seen straight on. */
const PERSPECTIVE = 520;
/** Texture margin around a face (box px): the affine texture may not end before the edge does. */
const PAD = 10;
/** A lit face is at most this bright (`shade`), a face of a settled miss this dark. */
const BRIGHT = 1.25;
const MISS_LIGHT = 0.6;
const MISS_SATURATION = 0.7;
/** The gold glow under a hit: fades in, then breathes. */
const GLOW_IN_MS = 400;
export const GLOW_PULSE_MS = 1800;

export type DicePose = { x: number; y: number; z: number; rx: number; ry: number; rz: number };

type Point = [number, number];
export type Finish = "plain" | "bright" | "miss";

export type ProjectedFace = {
  face: Face;
  /** Outline and filled surface (px from the centre of a die of 100 px). */
  outer: Point[];
  inner: Point[];
  /** Affine map of the texture: local face px -> the plane of the table. */
  map: { a: number; b: number; c: number; d: number; e: number; f: number };
  /** Brightness from the angle to the light. */
  light: number;
};

const INNER = 0.93;
/** Opacity of the dark edge, which also lies under the surface. */
const EDGE = 0.78;

/** The visible faces of a die with rotation `m`. */
export function projectDie(m: Mat): ProjectedFace[] {
  const out: ProjectedFace[] = [];
  for (const face of FACES) {
    const [ex, ey] = face.rows;
    const at = (u: number, w: number): Point => {
      const p: Vec = [
        face.origin[0] + ex[0] * u + ey[0] * w,
        face.origin[1] + ex[1] * u + ey[1] * w,
        face.origin[2] + ex[2] * u + ey[2] * w,
      ];
      const q = apply(m, p);
      const s = PERSPECTIVE / (PERSPECTIVE - q[2]);
      return [q[0] * s, q[1] * s];
    };
    const { cx, cy } = face;
    const o = at(cx, cy);
    const [l, r] = [at(cx - 1, cy), at(cx + 1, cy)];
    const [t, b] = [at(cx, cy - 1), at(cx, cy + 1)];
    const [ua, ub] = [(r[0] - l[0]) / 2, (r[1] - l[1]) / 2];
    const [wa, wb] = [(b[0] - t[0]) / 2, (b[1] - t[1]) / 2];
    if (ua * wb - ub * wa <= 0.002) continue; // seen from behind or edge-on
    out.push({
      face,
      outer: face.outline.map(([u, w]) => at(u, w)),
      inner: face.outline.map(([u, w]) => at(cx + (u - cx) * INNER, cy + (w - cy) * INNER)),
      map: {
        a: ua,
        b: ub,
        c: wa,
        d: wb,
        e: o[0] - ua * cx - wa * cy,
        f: o[1] - ub * cx - wb * cy,
      },
      light: shade(apply(m, face.normal)),
    });
  }
  return out;
}

export function dieMatrix(pose: DicePose, face: number): Mat {
  return mul(mul(rotZ(pose.rz), mul(rotX(pose.rx), rotY(pose.ry))), restMatrix(face));
}

/** Glow of a hit `ms` after the die came to rest. */
export function glowAt(ms: number): { alpha: number; scale: number } {
  if (ms <= 0) return { alpha: 0, scale: 1 };
  const u = Math.min(1, ms / GLOW_IN_MS);
  const on = 1 - (1 - u) * (1 - u);
  const p = (ms % GLOW_PULSE_MS) / GLOW_PULSE_MS;
  const h = p < 0.5 ? p * 2 : 2 - p * 2;
  const breath = h * h * (3 - 2 * h);
  return { alpha: on + (0.75 - on) * breath, scale: 1 + 0.12 * breath };
}

/**
 * How much the colour of a pixel is multiplied for the `bright` finish: the surface over its dark
 * edge (alpha `alpha`) made `BRIGHT` lighter, as one opaque colour.
 */
export function brightShare(alpha: number): number {
  const a = alpha / 255;
  return (a / (a + EDGE * (1 - a))) * BRIGHT;
}

/** CSS `saturate(MISS_SATURATION)` of one colour: grey, plus what is left of the distance to it. */
export function desaturate(r: number, g: number, b: number): [number, number, number] {
  const grey = 0.213 * r + 0.715 * g + 0.072 * b;
  return [
    grey + (r - grey) * MISS_SATURATION,
    grey + (g - grey) * MISS_SATURATION,
    grey + (b - grey) * MISS_SATURATION,
  ];
}

function sheet(w: number, h: number, readBack = false): CanvasRenderingContext2D | null {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.ceil(w));
  canvas.height = Math.max(1, Math.ceil(h));
  // A surface that is read back must not live on the GPU: `getImageData` would wait for it
  // (`finish` stalled 250 ms of one frame on a Radeon before this, T-0051).
  return readBack ? canvas.getContext("2d", { willReadFrequently: true }) : canvas.getContext("2d");
}

/**
 * Textures by identity, oldest out first, so that a cache kept across battles stays bounded.
 * Two whole sets of both sides fit (2 sides x 10 numbers x 3 finishes = 60 for one size): the pool
 * and the table lay the dice out differently, so a 25 v 25 round asks for two sizes (84 and 68 px)
 * and the next round wants both again. About 0.29 MB per texture for the largest die (84 px) at dpr 3,
 * so 120 of them are at most ~34 MB (~4 MB at dpr 1, ~15 MB at dpr 2); that 25 v 25 round asks for ~28 MB.
 */
export const TEXTURE_CACHE_LIMIT = 120;

/** A bounded, least-recently-used store of finished textures. */
export class TextureCache {
  private readonly kept = new Map<string, HTMLCanvasElement>();

  constructor(readonly limit = TEXTURE_CACHE_LIMIT) {}

  get(key: string): HTMLCanvasElement | undefined {
    const hit = this.kept.get(key);
    if (hit) {
      // Read counts as use: `set` pushes out the texture used longest ago.
      this.kept.delete(key);
      this.kept.set(key, hit);
    }
    return hit;
  }

  set(key: string, canvas: HTMLCanvasElement): void {
    this.kept.delete(key);
    this.kept.set(key, canvas);
    while (this.kept.size > this.limit) {
      const oldest = this.kept.keys().next().value;
      if (oldest === undefined) break;
      this.kept.delete(oldest);
    }
  }

  clear(): void {
    this.kept.clear();
  }

  get size(): number {
    return this.kept.size;
  }
}

/**
 * The shared store: one texture is identical for every die of the same side and number at the
 * same texel size, colours and font - that is all of a battle and every battle after it.
 * `finish` (a read-back and a pixel pass) is the expensive part, so finished textures outlive
 * the painter: a new salvo, a new `DiceTray`, a new battle only make patterns on top of them.
 */
const textures = new TextureCache();

/**
 * Identity of a finished texture: the number and finish drawn on it, the colour, the font and the
 * texel size (which carries the die size and the dpr). Floating point is rounded, so a size that
 * moves by a fraction of a pixel does not make a second set.
 */
export function textureKey(
  side: DieSide,
  value: number,
  finish: Finish,
  texel: number,
  font: string,
  rgb: number[],
): string {
  return `${side}|${value}|${finish}|${texel.toFixed(4)}|${rgb.join(",")}|${font}`;
}

/** Drops every kept texture: the numbers are drawn with the font that was there at the time. */
export function forgetTextures(): void {
  textures.clear();
}

/**
 * The shared texture under `key`: `paint` runs only when it is missing, so a second painter - a new
 * salvo, a new tray, a new battle - draws over the one the first made.
 */
export function keepTexture(key: string, paint: () => HTMLCanvasElement | null): HTMLCanvasElement | null {
  const kept = textures.get(key);
  if (kept) return kept;
  const canvas = paint();
  if (canvas) textures.set(key, canvas);
  return canvas;
}

/**
 * Runs `repaint` once the number font has loaded, and drops every kept texture first: the numbers
 * painted before it arrived carry the fallback font. The store is shared by every painter, so it
 * goes even when this painter has already been unmounted; only the repaint waits for it. Otherwise
 * a fallback number would stay in the cache under the right key for the whole session.
 */
export function onFontReady(
  font: string,
  repaint: () => void,
  fonts: Pick<FontFaceSet, "check" | "load"> | undefined = document.fonts,
): () => void {
  const face = `800 25px ${font}`;
  if (!fonts || fonts.check(face)) return () => {};
  let wanted = true;
  void fonts.load(face).then(() => {
    forgetTextures();
    if (!wanted) return;
    repaint();
  });
  return () => {
    wanted = false;
  };
}

export class DicePainter {
  private readonly patterns = new Map<string, CanvasPattern>();
  private readonly settled = new Map<string, HTMLCanvasElement>();
  private readonly shadow: HTMLCanvasElement | null;
  private readonly glow: HTMLCanvasElement | null;

  /**
   * Covers the whole window, not only the table: dice fly in from outside and bounce above its
   * upper edge. `null` where there is no 2D canvas (tests).
   */
  static on(canvas: HTMLCanvasElement, size: number): DicePainter | null {
    const ctx = canvas.getContext("2d");
    const table = canvas.parentElement;
    if (!ctx || !table) return null;
    // Poses and die sizes are layout px (T-0703): the painter's scale factor is
    // dpr x uiScale, so layout coords land one backing px per physical px - the
    // dice stay sharp and UI-sized at any scale. The canvas CSS box is layout px.
    const uiScale = getUiScale();
    const dpr = (window.devicePixelRatio || 1) * uiScale;
    // Every value first (one read of the page), the canvas written after: a `getComputedStyle`
    // after resizing and restyling the canvas would lay the whole page out a second time (T-0061).
    const rect = table.getBoundingClientRect();
    const [w, h] = [clientToLayoutPx(window.innerWidth, uiScale), clientToLayoutPx(window.innerHeight, uiScale)];
    const css = getComputedStyle(table);
    const rgb = (name: string) =>
      (css.getPropertyValue(name).match(/[\d.]+/g) ?? ["148", "163", "184"]).slice(0, 3).map(Number);
    const left = rgb("--left-rgb");
    const right = rgb("--right-rgb");
    const font = css.getPropertyValue("--font-data").trim() || "monospace";
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    Object.assign(canvas.style, {
      left: `${clientToLayoutPx(-rect.left, uiScale)}px`,
      top: `${clientToLayoutPx(-rect.top, uiScale)}px`,
      width: `${w}px`,
      height: `${h}px`,
    });
    return new DicePainter(
      ctx,
      dpr,
      { x: clientToLayoutPx(rect.left, uiScale), y: clientToLayoutPx(rect.top, uiScale) },
      { left, right },
      font,
      size,
    );
  }

  private constructor(
    private readonly ctx: CanvasRenderingContext2D,
    private readonly dpr: number,
    private readonly origin: { x: number; y: number },
    private readonly rgb: Record<DieSide, number[]>,
    private readonly font: string,
    /** Size of the largest die (px): the textures are made for it. */
    private readonly size: number,
  ) {
    this.shadow = this.makeShadow();
    this.glow = this.makeGlow();
  }

  /** The numbers are part of the textures: made again once their font has arrived. */
  whenFontReady(repaint: () => void): () => void {
    return onFontReady(this.font, () => {
      // These point at the textures that were just dropped.
      this.patterns.clear();
      this.settled.clear();
      repaint();
    });
  }

  clear(): void {
    this.ctx.setTransform(1, 0, 0, 1, 0, 0);
    this.ctx.clearRect(0, 0, this.ctx.canvas.width, this.ctx.canvas.height);
  }

  /** A die in the air or rolling. */
  flying(side: DieSide, pose: DicePose, size: number, face: number): void {
    this.drawShadow(pose, size);
    const { ctx, dpr } = this;
    const k = (size / BOX) * (1 + pose.z / (size * 3.2)) * dpr;
    const x = (pose.x + this.origin.x) * dpr;
    const y = (pose.y - pose.z + this.origin.y) * dpr;
    this.body(ctx, side, dieMatrix(pose, face), k, x, y, false);
  }

  /** A die at rest: drawn once, then copied (`key` = the die). `ms` since it came to rest. */
  resting(key: string, side: DieSide, pose: DicePose, size: number, face: number, hit: boolean, ms: number): void {
    const { ctx, dpr } = this;
    this.drawShadow(pose, size);
    const x = (pose.x + this.origin.x) * dpr;
    const y = (pose.y + this.origin.y) * dpr;
    if (hit && this.glow) {
      const { alpha, scale } = glowAt(ms);
      const r = size * 0.72 * scale * dpr;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalAlpha = alpha;
      ctx.drawImage(this.glow, x - r, y - r, r * 2, r * 2);
      ctx.globalAlpha = 1;
    }
    const half = Math.ceil(size * 0.7 * dpr);
    const [left, top] = [Math.floor(x) - half, Math.floor(y) - half];
    let image = this.settled.get(key);
    if (!image) {
      const own = sheet(half * 2 + 1, half * 2 + 1);
      if (!own) return;
      this.body(own, side, dieMatrix(pose, face), (size / BOX) * dpr, x - left, y - top, !hit);
      image = own.canvas;
      this.settled.set(key, image);
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(image, left, top);
  }

  /** The solid; `k` = device px per box px, (x, y) = its centre in device px. */
  private body(
    ctx: CanvasRenderingContext2D,
    side: DieSide,
    m: Mat,
    k: number,
    x: number,
    y: number,
    miss: boolean,
  ): void {
    const trace = (points: Point[]) => {
      // Built in device px: the fill may then carry the transform of the texture.
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.beginPath();
      points.forEach(([px, py], i) => {
        if (i === 0) ctx.moveTo(x + px * k, y + py * k);
        else ctx.lineTo(x + px * k, y + py * k);
      });
      ctx.closePath();
    };
    for (const { face, outer, inner, map, light } of projectDie(m)) {
      trace(outer);
      ctx.fillStyle = `rgb(0 0 0 / ${EDGE})`;
      ctx.fill();
      trace(inner);
      const paint = (finish: Finish, alpha: number) => {
        const pattern = this.pattern(ctx, side, face, finish);
        if (!pattern) return;
        const s = k / this.texel;
        ctx.setTransform(
          map.a * s,
          map.b * s,
          map.c * s,
          map.d * s,
          x + (map.e - (map.a + map.c) * PAD) * k,
          y + (map.f - (map.b + map.d) * PAD) * k,
        );
        ctx.globalAlpha = alpha;
        ctx.fillStyle = pattern;
        ctx.fill();
        ctx.globalAlpha = 1;
      };
      const b = miss ? light * MISS_LIGHT : light;
      paint(miss ? "miss" : "plain", 1);
      // Light changes the colour of what is there, not how opaque it is.
      ctx.globalCompositeOperation = "source-atop";
      if (b > 1) paint("bright", (b - 1) / (BRIGHT - 1));
      else if (b < 1) {
        ctx.fillStyle = `rgb(0 0 0 / ${(1 - b).toFixed(3)})`;
        ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
    }
  }

  /** Texture px per box px. */
  private get texel(): number {
    return Math.max(0.5, (this.size / BOX) * 1.25 * this.dpr);
  }

  private pattern(
    ctx: CanvasRenderingContext2D,
    side: DieSide,
    face: Face,
    finish: Finish,
  ): CanvasPattern | null {
    const key = `${side}${face.value}${finish}`;
    const known = this.patterns.get(key);
    if (known) return known;
    const texture = this.texture(side, face, finish);
    const pattern = texture && ctx.createPattern(texture, "no-repeat");
    if (pattern) this.patterns.set(key, pattern);
    return pattern;
  }

  /** Surface of one face: the side's colour with a gloss (like resin) and the number. */
  private texture(side: DieSide, face: Face, finish: Finish): HTMLCanvasElement | null {
    const key = textureKey(side, face.value, finish, this.texel, this.font, this.rgb[side]);
    return keepTexture(key, () => this.paintTexture(side, face, finish));
  }

  private paintTexture(side: DieSide, face: Face, finish: Finish): HTMLCanvasElement | null {
    const t = this.texel;
    const ctx = sheet((face.width + 2 * PAD) * t, (face.height + 2 * PAD) * t, finish !== "plain");
    if (!ctx) return null;
    const { width: w, height: h, cx, cy } = face;
    const [r, g, b] = this.rgb[side];
    const all = () => ctx.fillRect(-PAD, -PAD, w + 2 * PAD, h + 2 * PAD);
    ctx.setTransform(t, 0, 0, t, PAD * t, PAD * t);

    // CSS `linear-gradient(160deg, ...)` over the box of the face.
    const angle = (160 * Math.PI) / 180;
    const [dx, dy] = [Math.sin(angle), -Math.cos(angle)];
    const len = (Math.abs(w * dx) + Math.abs(h * dy)) / 2;
    const base = ctx.createLinearGradient(w / 2 - dx * len, h / 2 - dy * len, w / 2 + dx * len, h / 2 + dy * len);
    base.addColorStop(0, `rgb(${r} ${g} ${b})`);
    base.addColorStop(1, `rgb(${r} ${g} ${b} / 0.62)`);
    ctx.fillStyle = base;
    all();

    // CSS `radial-gradient(ellipse at 28% 18%, white 50%, transparent 52%)`: farthest corner.
    ctx.save();
    ctx.translate(w * 0.28, h * 0.18);
    ctx.scale(w * 0.72 * Math.SQRT2, h * 0.82 * Math.SQRT2);
    const gloss = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    gloss.addColorStop(0, "rgb(255 255 255 / 0.5)");
    gloss.addColorStop(0.52, "rgb(255 255 255 / 0)");
    ctx.fillStyle = gloss;
    ctx.fillRect(-4, -4, 8, 8);
    ctx.restore();

    this.number(ctx, String(face.value), cx, cy, face.value === 6 || face.value === 9);
    if (finish !== "plain") this.finish(ctx, finish);
    return ctx.canvas;
  }

  private number(ctx: CanvasRenderingContext2D, text: string, cx: number, cy: number, line: boolean) {
    ctx.font = `800 25px ${this.font}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    const size = ctx.measureText(text);
    // A 25 px line (6 and 9: + 1 px space + 2 px rule) centred on the face.
    const top = cy - (line ? 28 : 25) / 2;
    const ascent = size.fontBoundingBoxAscent ?? 25.6;
    const descent = size.fontBoundingBoxDescent ?? 6.9;
    const y = top + (25 - ascent - descent) / 2 + ascent;
    const write = () => ctx.fillText(text, cx, y);
    // Shadows are in canvas px, whatever the transform.
    const t = this.texel;
    ctx.fillStyle = "#fff";
    ctx.shadowColor = "rgb(0 0 0 / 0.55)";
    ctx.shadowBlur = 5 * t;
    write();
    ctx.shadowBlur = 0;
    ctx.shadowOffsetY = t;
    write();
    ctx.shadowColor = "transparent";
    ctx.shadowOffsetY = 0;
    if (line) ctx.fillRect(cx - size.width / 2, top + 26, size.width, 2);
  }

  /** CSS `brightness(1.25)` of a lit face or `saturate(0.7)` of a settled miss. */
  private finish(ctx: CanvasRenderingContext2D, finish: Finish) {
    const image = ctx.getImageData(0, 0, ctx.canvas.width, ctx.canvas.height);
    const p = image.data;
    for (let i = 0; i < p.length; i += 4) {
      if (finish === "bright") {
        // The finished surface (over its dark edge) made lighter, and opaque: it replaces colour.
        const share = brightShare(p[i + 3]);
        for (let c = i; c < i + 3; c += 1) p[c] = Math.min(255, p[c] * share);
        p[i + 3] = 255;
      } else {
        const [r, g, b] = desaturate(p[i], p[i + 1], p[i + 2]);
        p[i] = r;
        p[i + 1] = g;
        p[i + 2] = b;
      }
    }
    ctx.putImageData(image, 0, 0);
  }

  private drawShadow(pose: DicePose, size: number) {
    if (!this.shadow) return;
    const { ctx, dpr } = this;
    const k = (size / BOX) * dpr;
    const s = Math.max(0.5, 1 - pose.z / (size * 4)) * k;
    const x = (pose.x + pose.z * 0.22 + this.origin.x) * dpr + 5 * k;
    const y = (pose.y + pose.z * 0.4 + this.origin.y) * dpr + 5 * k;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = Math.max(0.15, 0.62 - pose.z / (size * 3.4));
    ctx.drawImage(this.shadow, x - 70 * s, y - 70 * s, 140 * s, 140 * s);
    ctx.globalAlpha = 1;
  }

  /** Blurred ellipse of 86 x 90 px (7 px blur) in a sheet of 140 px. */
  private makeShadow(): HTMLCanvasElement | null {
    const ctx = sheet(140, 140);
    if (!ctx) return null;
    // `shadowBlur` = twice the radius of a CSS blur; the ellipse itself is drawn outside the sheet.
    ctx.shadowColor = "rgb(0 0 0 / 0.75)";
    ctx.shadowBlur = 14;
    ctx.shadowOffsetX = 400;
    ctx.beginPath();
    ctx.ellipse(70 - 400, 70, 43, 45, 0, 0, Math.PI * 2);
    ctx.fill();
    return ctx.canvas;
  }

  private makeGlow(): HTMLCanvasElement | null {
    const ctx = sheet(144, 144);
    if (!ctx) return null;
    const fill = ctx.createRadialGradient(72, 72, 0, 72, 72, 72 * Math.SQRT2);
    fill.addColorStop(0, "rgb(251 191 36 / 0.6)");
    fill.addColorStop(0.68, "rgb(251 191 36 / 0)");
    ctx.fillStyle = fill;
    ctx.fillRect(0, 0, 144, 144);
    return ctx.canvas;
  }
}
