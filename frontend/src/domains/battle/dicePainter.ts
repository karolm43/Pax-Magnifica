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
type Finish = "plain" | "bright" | "miss";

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

function sheet(w: number, h: number): CanvasRenderingContext2D | null {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.ceil(w));
  canvas.height = Math.max(1, Math.ceil(h));
  return canvas.getContext("2d");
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
    const dpr = window.devicePixelRatio || 1;
    const rect = table.getBoundingClientRect();
    const [w, h] = [window.innerWidth, window.innerHeight];
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    Object.assign(canvas.style, {
      left: `${-rect.left}px`,
      top: `${-rect.top}px`,
      width: `${w}px`,
      height: `${h}px`,
    });
    const css = getComputedStyle(canvas);
    const rgb = (name: string) =>
      (css.getPropertyValue(name).match(/[\d.]+/g) ?? ["148", "163", "184"]).slice(0, 3).map(Number);
    return new DicePainter(
      ctx,
      dpr,
      { x: rect.left, y: rect.top },
      { left: rgb("--left-rgb"), right: rgb("--right-rgb") },
      css.getPropertyValue("--font-data").trim() || "monospace",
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
    const font = `800 25px ${this.font}`;
    const fonts = document.fonts as FontFaceSet | undefined;
    if (!fonts || fonts.check(font)) return () => {};
    let wanted = true;
    void fonts.load(font).then(() => {
      if (!wanted) return;
      this.patterns.clear();
      this.settled.clear();
      repaint();
    });
    return () => {
      wanted = false;
    };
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
    const t = this.texel;
    const ctx = sheet((face.width + 2 * PAD) * t, (face.height + 2 * PAD) * t);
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
        const a = p[i + 3] / 255;
        const share = (a / (a + EDGE * (1 - a))) * BRIGHT;
        for (let c = i; c < i + 3; c += 1) p[c] = Math.min(255, p[c] * share);
        p[i + 3] = 255;
      } else {
        const grey = 0.213 * p[i] + 0.715 * p[i + 1] + 0.072 * p[i + 2];
        for (let c = i; c < i + 3; c += 1) p[c] = grey + (p[c] - grey) * MISS_SATURATION;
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
