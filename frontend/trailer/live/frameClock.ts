/**
 * Frame-stepped recording of the real game (trailer v2, cinema capture).
 *
 * The live screencast (`capture.ts`) records in real time, so a clip is only as smooth as the
 * renderer happens to be (42 fps on the map, 14 % repeated frames on shot 20). This module takes
 * the page off the wall clock instead: it runs on a virtual clock that moves only when the harness
 * says so, and every output frame is a screenshot taken while time stands still. A frame may take a
 * second to render at 3840x2160 - the clip still plays at an exact, constant frame rate.
 *
 * What runs on the virtual clock:
 * - `Date`, `performance.now`, `setTimeout`/`setInterval`, `requestAnimationFrame` - Playwright's
 *   own `page.clock`, installed before the page loads;
 * - CSS animations, CSS transitions and Web Animations - the compositor drives them from the real
 *   clock, so {@link ANIMATION_SYNC} pauses each one and seeks it to its age in virtual time before
 *   every frame. An animation past its end is `finish()`ed, so `animationend` / `onfinish` still
 *   fire and effects unmount as they do in play.
 *
 * Network (fetch, the game WebSocket) stays real: an API call made between two frames shows up on
 * the next frame or the one after - a visible instant, not a timing error.
 */
import { chromium, type Browser, type Page } from "playwright";
import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import { FRONTEND_URL } from "./ports";

/** CSS size of the page; screenshots are `scale` times larger (2 = 3840x2160). */
export const VIEW_WIDTH = 1920;
export const VIEW_HEIGHT = 1080;

/**
 * Page-side animation sync, installed before any app script runs. `__trailerSync(vt, adopt)`
 * pauses every live animation at its age in virtual time. With `adopt` (the freeze) a running
 * animation keeps its current phase; afterwards a newly seen animation is born at `vt`.
 */
const ANIMATION_SYNC = `
(() => {
  const births = new WeakMap();
  window.__trailerSync = (vt, adopt) => {
    let count = 0;
    for (const a of document.getAnimations()) {
      if (a.playState === "idle") continue;
      const rate = a.playbackRate || 1;
      let born = births.get(a);
      if (born === undefined) {
        born = adopt ? vt - (Number(a.currentTime) || 0) / rate : vt;
        births.set(a, born);
      }
      const age = (vt - born) * rate;
      const end = a.effect ? a.effect.getComputedTiming().endTime : Infinity;
      if (Number.isFinite(end) && age >= end) {
        if (a.playState !== "finished") a.finish();
      } else {
        if (a.playState !== "paused") a.pause();
        a.currentTime = Math.max(0, age);
      }
      count += 1;
    }
    return count;
  };
})();
`;

export type FramePage = { browser: Browser; page: Page };

/**
 * Opens the game with the virtual clock installed but still running in real time, so the
 * fixture's API setup and the first render behave like play. {@link FrameRecorder.freeze} stops it.
 */
export async function openFramePage(
  scale: number,
  path = "/game",
  ready = "[data-table-scroller]",
): Promise<FramePage> {
  const browser = await chromium.launch({
    headless: false,
    args: [
      "--window-position=0,0",
      "--disable-backgrounding-occluded-windows",
      "--disable-renderer-backgrounding",
      "--disable-background-timer-throttling",
      "--disable-features=CalculateNativeWinOcclusion",
    ],
  });
  const context = await browser.newContext({
    viewport: { width: VIEW_WIDTH, height: VIEW_HEIGHT },
    deviceScaleFactor: scale,
  });
  const page = await context.newPage();
  await page.addInitScript(ANIMATION_SYNC);
  await page.clock.install();
  await page.goto(`${FRONTEND_URL}${path}`, { waitUntil: "load" });
  await page.waitForSelector(ready, { timeout: 60_000 });
  return { browser, page };
}

export type FrameRecorderOptions = {
  output: string;
  fps: number;
  /** Output pixel size (CSS size x scale). */
  width: number;
  height: number;
  crf?: number;
};

/** Runs for one frame, before its screenshot: camera moves and other per-instant set-up. */
export type FrameHook = (virtualMs: number) => Promise<void>;

/**
 * Streams one PNG per frame straight into ffmpeg (`image2pipe`) at a rate fixed up front: no
 * retiming, so no frame can repeat or drop.
 */
export class FrameRecorder {
  readonly page: Page;
  readonly fps: number;
  private readonly ffmpeg: ChildProcessWithoutNullStreams;
  private readonly done: Promise<void>;
  private stderr = "";
  private virtual = 0;
  private written = 0;
  private screenshotMs = 0;

  constructor(page: Page, options: FrameRecorderOptions) {
    this.page = page;
    this.fps = options.fps;
    this.ffmpeg = spawn(
      "ffmpeg",
      [
        "-v", "error", "-y",
        "-f", "image2pipe", "-framerate", String(options.fps), "-c:v", "png", "-i", "-",
        "-vf", `scale=${options.width}:${options.height}:flags=lanczos`,
        "-c:v", "libx264", "-preset", "slow", "-crf", String(options.crf ?? 12),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        options.output,
      ],
      { stdio: ["pipe", "pipe", "pipe"] },
    );
    this.ffmpeg.stdin.on("error", () => undefined);
    this.ffmpeg.stderr.on("data", (chunk: Buffer) => {
      this.stderr += chunk.toString();
    });
    this.done = new Promise((resolve, reject) => {
      this.ffmpeg.on("error", reject);
      this.ffmpeg.on("close", (code) =>
        code === 0 ? resolve() : reject(new Error(`ffmpeg exited ${code}: ${this.stderr}`)),
      );
    });
  }

  /** Virtual time since {@link freeze}, in ms. */
  get now(): number {
    return this.virtual;
  }

  get frames(): number {
    return this.written;
  }

  /** Mean real time of one screenshot, for the report. */
  get msPerScreenshot(): number {
    return this.written ? this.screenshotMs / this.written : 0;
  }

  /** Stops the page clock; from here on time moves only through {@link frame}. */
  async freeze(): Promise<void> {
    // The clock keeps ticking during the round trip; pause a little ahead of "now".
    const at = Number(await this.page.evaluate("Date.now()")) + 200;
    await this.page.clock.pauseAt(at);
    await this.page.evaluate("window.__trailerSync(0, true)");
  }

  /** Integer-ms instant of frame `n` on the exact frame grid. */
  private instant(n: number): number {
    return Math.round((n * 1000) / this.fps);
  }

  /** Advances one frame of virtual time, runs `before`, syncs animations and writes the frame. */
  async frame(before?: FrameHook): Promise<void> {
    const next = this.instant(this.written + 1);
    const delta = next - this.virtual;
    if (delta > 0) await this.page.clock.runFor(delta);
    this.virtual = next;
    // React commits and network replies land in real macrotask turns; zero-delay timers
    // (TanStack Query's notify batching) need the clock nudged without moving it.
    await this.page.waitForTimeout(8);
    await this.page.clock.runFor(0);
    if (before) await before(this.virtual);
    await this.page.evaluate(`window.__trailerSync(${this.virtual}, false)`);
    const started = Date.now();
    const png = await this.page.screenshot({ type: "png", scale: "device" });
    this.screenshotMs += Date.now() - started;
    await this.write(png);
    this.written += 1;
  }

  /** Records frames for `ms` of virtual time. */
  async hold(ms: number, before?: FrameHook): Promise<void> {
    const until = this.virtual + ms;
    while (this.virtual < until) await this.frame(before);
  }

  /** Records frames until `predicate` holds in the page; returns the virtual instant. */
  async until(predicate: string, maxMs: number): Promise<number> {
    const limit = this.virtual + maxMs;
    for (;;) {
      if (await this.page.evaluate(predicate)) return this.virtual;
      if (this.virtual >= limit) throw new Error(`frame clock: "${predicate}" never held`);
      await this.frame();
    }
  }

  private write(chunk: Buffer): Promise<void> {
    // A broken pipe surfaces through `done` (ffmpeg's exit code and stderr).
    return new Promise((resolve) => {
      if (this.ffmpeg.stdin.write(chunk)) resolve();
      else this.ffmpeg.stdin.once("drain", () => resolve());
    });
  }

  async close(): Promise<void> {
    this.ffmpeg.stdin.end();
    await this.done;
  }
}

/** Smoothstep (zero velocity at both ends, no overshoot). */
export function ease(t: number): number {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
}

/**
 * The map camera for one instant: the app's own zoom store, a few real macrotask turns for React
 * to lay the board out, then the scroller centres `position`'s tile. Same store instance as the
 * app (`import()` through the Vite dev server), never a synthetic mouse.
 */
export async function cameraAt(page: Page, zoom: number, position: string): Promise<void> {
  if (!/^\d{3}$/.test(position)) throw new Error(`bad map position ${position}`);
  await page.evaluate(
    `(async () => {
      const tick = () => new Promise((r) => {
        const c = new MessageChannel();
        c.port1.onmessage = r;
        c.port2.postMessage(0);
      });
      const mod = await import("/src/state/appStore.ts");
      mod.useAppStore.setState({ zoomLevel: ${Number(zoom)} });
      for (let i = 0; i < 4; i += 1) await tick();
      const scroller = document.querySelector("[data-table-scroller]");
      const tile = document.querySelector("#tile-${position} [data-map-tile-visual]");
      if (!scroller || !tile) throw new Error("no map tile for ${position}");
      const t = tile.getBoundingClientRect();
      const a = scroller.getBoundingClientRect();
      scroller.scrollLeft += t.left + t.width / 2 - (a.left + a.width / 2);
      scroller.scrollTop += t.top + t.height / 2 - (a.top + a.height / 2);
    })()`,
  );
}
