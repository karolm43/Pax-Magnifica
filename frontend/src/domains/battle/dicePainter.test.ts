import { beforeEach, describe, expect, it, vi } from "vitest";
import { dieState, planDice, DIE_MS } from "./diceRoll";
import {
  DicePainter,
  TEXTURE_CACHE_LIMIT,
  TextureCache,
  brightShare,
  desaturate,
  dieMatrix,
  forgetTextures,
  glowAt,
  keepTexture,
  onFontReady,
  projectDie,
  textureKey,
} from "./dicePainter";
import { faceOf } from "./dieGeometry";
import { easeOut, puffAt, puffsOf } from "./BattleSmoke";

const REST = { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0 };
const area = (points: [number, number][]) =>
  points.reduce((sum, [x, y], i) => {
    const [nx, ny] = points[(i + 1) % points.length];
    return sum + x * ny - nx * y;
  }, 0) / 2;

describe("dicePainter", () => {
  it("a die at rest shows its value in front, upright and largest", () => {
    for (let value = 1; value <= 10; value += 1) {
      const faces = projectDie(dieMatrix(REST, faceOf(value)));
      const size = (f: (typeof faces)[number]) => Math.abs(area(f.outer));
      const front = [...faces].sort((a, b) => size(b) - size(a))[0];
      expect(front.face.value).toBe(value);
      // Flat towards the viewer: the number is neither turned nor sheared.
      expect(front.map.b).toBeCloseTo(0, 3);
      expect(front.map.c).toBeCloseTo(0, 3);
      expect(front.map.a).toBeGreaterThan(0.9);
      expect(front.map.d).toBeCloseTo(front.map.a, 3);
    }
  });

  it("the engine's value lands on top at the end of every throw", () => {
    const dice = planDice({
      left: [{ dice: [1, 5, 10, 7], modifier: 0, hitsOn: 7 }],
      right: [{ dice: [2, 9], modifier: 0, hitsOn: 7 }],
      width: 1600,
      height: 800,
      seed: 5,
      fromPool: false,
      pool: { left: 0, right: 0 },
    });
    for (const die of dice) {
      const pose = dieState(die, DIE_MS);
      const faces = projectDie(dieMatrix(pose, faceOf(die.value)));
      const front = [...faces].sort((a, b) => Math.abs(area(b.outer)) - Math.abs(area(a.outer)))[0];
      expect(front.face.value).toBe(die.value);
    }
  });

  it("draws only the faces turned to the viewer, as one closed solid", () => {
    for (let i = 0; i < 60; i += 1) {
      const faces = projectDie(dieMatrix({ ...REST, rx: i * 0.7, ry: i * 1.3, rz: i * 0.4 }, 0));
      expect(faces.length).toBeGreaterThanOrEqual(3);
      expect(faces.length).toBeLessThanOrEqual(7);
      for (const f of faces) {
        expect(f.light).toBeGreaterThanOrEqual(0.5);
        expect(f.light).toBeLessThanOrEqual(1.25);
        expect(Math.abs(area(f.inner))).toBeLessThan(Math.abs(area(f.outer)));
      }
    }
  });

  it("the glow of a hit fades in and breathes", () => {
    expect(glowAt(0).alpha).toBe(0);
    expect(glowAt(1800)).toEqual({ alpha: 1, scale: 1 });
    expect(glowAt(2700).alpha).toBeCloseTo(0.75, 5);
    expect(glowAt(2700).scale).toBeCloseTo(1.12, 5);
  });
});

describe("the two finished surfaces of a face", () => {
  it("a lit face is made 1.25 lighter, and its dark edge is taken into account", () => {
    // Opaque: `brightness(1.25)` of the surface alone.
    expect(brightShare(255)).toBeCloseTo(1.25, 6);
    // The gloss fades the surface out to 0.62 alpha: the black edge under it is lifted too.
    expect(brightShare(158)).toBeLessThan(1);
    expect(brightShare(158)).toBeCloseTo(0.84525, 5);
    // Made lighter, never darker, and monotonic in alpha.
    expect(brightShare(0)).toBe(0);
    for (let a = 1; a <= 255; a += 1) expect(brightShare(a)).toBeGreaterThan(brightShare(a - 1));
  });

  it("a miss loses 30 % of its colour, and keeps its brightness", () => {
    const [r, g] = desaturate(255, 0, 0);
    // Grey of pure red (CSS luma weights), plus 70 % of the way back to red.
    expect(0.213 * 255).toBeCloseTo(54.315, 3);
    expect(g).toBeCloseTo(54.315 * 0.3, 6);
    expect(r).toBeGreaterThan(g);
    expect(r - g).toBeCloseTo(255 * 0.7, 6);
    // Grey and white have nothing to lose.
    expect(desaturate(80, 80, 80)).toEqual([80, 80, 80]);
    expect(desaturate(255, 255, 255)).toEqual([255, 255, 255]);
  });
});

describe("textures kept between throws", () => {
  const canvas = () => document.createElement("canvas");

  it("a texture is the same only for the same side, number, finish, size, colour and font", () => {
    const base = textureKey("left", 7, "bright", 1.56, "IBM Plex Mono", [56, 189, 248]);
    expect(textureKey("left", 7, "bright", 1.56, "IBM Plex Mono", [56, 189, 248])).toBe(base);
    for (const other of [
      textureKey("right", 7, "bright", 1.56, "IBM Plex Mono", [56, 189, 248]),
      textureKey("left", 8, "bright", 1.56, "IBM Plex Mono", [56, 189, 248]),
      textureKey("left", 7, "miss", 1.56, "IBM Plex Mono", [56, 189, 248]),
      textureKey("left", 7, "bright", 1.57, "IBM Plex Mono", [56, 189, 248]),
      textureKey("left", 7, "bright", 1.56, "monospace", [56, 189, 248]),
      textureKey("left", 7, "bright", 1.56, "IBM Plex Mono", [239, 68, 68]),
    ]) {
      expect(other).not.toBe(base);
    }
    // A size that moves by a fraction of a pixel is the same texture: the texel is rounded.
    expect(textureKey("left", 7, "bright", 1.560001, "IBM Plex Mono", [56, 189, 248])).toBe(base);
  });

  it("keeps the limit and pushes the oldest texture out, not the one in use", () => {
    const cache = new TextureCache(3);
    for (const key of ["a", "b", "c"]) cache.set(key, canvas());
    expect(cache.size).toBe(3);
    // `a` is read again: `b` becomes the oldest.
    expect(cache.get("a")).toBeDefined();
    cache.set("d", canvas());
    expect(cache.size).toBe(3);
    expect(cache.get("b")).toBeUndefined();
    expect(cache.get("a")).toBeDefined();
    expect(cache.get("c")).toBeDefined();
    expect(cache.get("d")).toBeDefined();
    // Writing a key again does not grow the cache.
    cache.set("a", canvas());
    expect(cache.size).toBe(3);
    cache.clear();
    expect(cache.size).toBe(0);
  });

  it("a whole throw of both sides fits in the shared cache", () => {
    // 2 sides x 10 numbers x 3 finishes, without pushing out the first texture of the throw.
    const cache = new TextureCache();
    for (let i = 0; i < 2 * 10 * 3; i += 1) cache.set(`k${i}`, canvas());
    expect(cache.get("k0")).toBeDefined();
    expect(TEXTURE_CACHE_LIMIT).toBeGreaterThanOrEqual(2 * 10 * 3);
    // Two whole throws (another die size) still fit.
    expect(TEXTURE_CACHE_LIMIT).toBeGreaterThanOrEqual(2 * (2 * 10 * 3));
  });
});

describe("the number font and the shared store", () => {
  const canvas = () => document.createElement("canvas");
  const keyOf = () => textureKey("left", 10, "plain", 1.05, "IBM Plex Mono", [56, 189, 248]);

  beforeEach(() => forgetTextures());

  it("a second painter draws over the texture the first kept", () => {
    // No 2D canvas in jsdom: the painters meet in the shared store, which is what they share.
    let painted = 0;
    const paint = () => {
      painted += 1;
      return canvas();
    };
    const first = keepTexture(keyOf(), paint);
    const second = keepTexture(keyOf(), paint);
    expect(painted).toBe(1);
    expect(second).toBe(first);
  });

  it("a font that arrives after the painter is gone still drops the fallback numbers", async () => {
    const key = keyOf();
    let painted = 0;
    const paint = () => {
      painted += 1;
      return canvas();
    };
    keepTexture(key, paint);
    expect(painted).toBe(1);

    let arrive: () => void = () => {};
    let repaints = 0;
    const fonts = {
      check: () => false,
      load: () => new Promise<FontFace[]>((resolve) => (arrive = () => resolve([]))),
    };
    // The tray is unmounted (calls `forget`) before the font is there: nobody is left to repaint.
    onFontReady("IBM Plex Mono", () => (repaints += 1), fonts)();
    arrive();
    await Promise.resolve();

    expect(repaints).toBe(0);
    expect(painted).toBe(1);
    keepTexture(key, paint);
    expect(painted).toBe(2); // the shared store went anyway
  });

  it("a painter still on screen repaints the numbers once the font is there", async () => {
    let arrive: () => void = () => {};
    let repaints = 0;
    const fonts = {
      check: () => false,
      load: () => new Promise<FontFace[]>((resolve) => (arrive = () => resolve([]))),
    };
    const forget = onFontReady("IBM Plex Mono", () => (repaints += 1), fonts);
    expect(repaints).toBe(0);
    arrive();
    await Promise.resolve();
    expect(repaints).toBe(1);
    forget();
  });
});

describe("the painter on a canvas", () => {
  /** Only what the painter touches while it prepares its two sheets. */
  function fakeContext() {
    const gradient = { addColorStop: () => {} };
    return {
      canvas: document.createElement("canvas"),
      createRadialGradient: () => gradient,
      createPattern: () => null,
      createLinearGradient: () => gradient,
      beginPath: () => {},
      ellipse: () => {},
      fill: () => {},
      fillRect: () => {},
      setTransform: () => {},
      measureText: () => ({ width: 1 }),
      fillText: () => {},
      getImageData: () => ({ data: new Uint8ClampedArray(0) }),
      putImageData: () => {},
    };
  }

  it("takes every value from one read, before it writes the canvas", () => {
    const table = document.createElement("div");
    const canvas = document.createElement("canvas");
    table.appendChild(canvas);
    document.body.appendChild(table);
    const events: string[] = [];
    table.getBoundingClientRect = () => {
      events.push("rect");
      return { top: 40, left: 10, width: 900, height: 600 } as DOMRect;
    };
    const context = vi
      .spyOn(HTMLCanvasElement.prototype, "getContext")
      .mockReturnValue(fakeContext() as unknown as RenderingContext);
    const computed = window.getComputedStyle.bind(window);
    const style = vi.spyOn(window, "getComputedStyle").mockImplementation((element) => {
      events.push("style");
      return computed(element);
    });
    for (const name of ["width", "height"] as const) {
      Object.defineProperty(canvas, name, {
        configurable: true,
        get: () => 0,
        set: () => events.push("write"),
      });
    }

    const painter = DicePainter.on(canvas, 84);

    expect(painter).toBeInstanceOf(DicePainter);
    // The table was read once; no read (rect or style) came after the canvas was written.
    expect(events.filter((event) => event === "rect")).toHaveLength(1);
    const firstWrite = events.indexOf("write");
    expect(firstWrite).toBeGreaterThan(0);
    expect(events.slice(firstWrite).filter((event) => event !== "write")).toEqual([]);
    context.mockRestore();
    style.mockRestore();
    table.remove();
  });
});

describe("missile smoke", () => {
  const trail = { from: { x: 0, y: 0 }, bend: { x: 300, y: -200 }, to: { x: 600, y: 0 }, delayMs: 500 };

  it("leaves puffs on the curve, evenly and in step with the missile", () => {
    const puffs = puffsOf(trail, 1300);
    expect(puffs).toHaveLength(14);
    const gaps = puffs.slice(1).map((p, i) => Math.hypot(p.x - puffs[i].x, p.y - puffs[i].y));
    expect(Math.max(...gaps) - Math.min(...gaps)).toBeLessThan(1);
    expect(puffs[0].t).toBeGreaterThan(500);
    expect(puffs.at(-1)!.t).toBeLessThan(1800);
    expect(Math.min(...puffs.map((p) => p.y))).toBeGreaterThan(-101);
  });

  it("a puff grows and fades away", () => {
    expect(puffAt(0)).toEqual({ alpha: 0, scale: 0.4 });
    expect(puffAt(0.12).alpha).toBeCloseTo(0.85, 3);
    expect(puffAt(1).alpha).toBeCloseTo(0, 5);
    expect(puffAt(1).scale).toBeCloseTo(2.8, 5);
    expect(easeOut(0.5)).toBeGreaterThan(0.6);
  });
});