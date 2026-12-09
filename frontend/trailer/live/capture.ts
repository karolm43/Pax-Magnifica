/**
 * Recording machinery for the live trailer shots (T-0250).
 *
 * The picture comes from Chrome DevTools Protocol `Page.startScreencast` - the renderer's own
 * frames, not the desktop. Nothing outside the page can leak into the clip: no cursor, no other
 * window, no window chrome; the browser may even be covered by the user's work. Frames arrive at
 * the compositor's own rate (42-55 fps on the map here) with reception timestamps; {@link retime}
 * re-samples them to a constant 30 fps and reports how many output frames repeat a source frame,
 * so a slow scene shows up in the report instead of silently stuttering.
 *
 * A headed Chromium is used on purpose: the headless software renderer runs the map at ~13 fps,
 * far below the 30 fps the trailer needs. The window is then sized so the page content is exactly
 * 1920x1080: the screencast surface is the window client, so the link is measured and the window
 * resized by the difference. The first frame's metadata is asserted to be 1920x1080, so no clip
 * can silently come out scaled.
 */
import { chromium, type Browser, type CDPSession, type Page } from "playwright";
import { execFileSync } from "node:child_process";
import { copyFileSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { FRONTEND_URL } from "./ports";

/** The clip is always exactly this; the page is laid out at it and the screencast must match. */
export const FRAME_WIDTH = 1920;
export const FRAME_HEIGHT = 1080;

export type ScreencastFrame = { at: number; file: string; bytes: number };

export type Recording = {
  /** `Date.now()` of the `startScreencast` call; every `at` is relative to it. */
  startedAt: number;
  frames: ScreencastFrame[];
  bytes: number;
  stoppedAt: number;
  /** Viewport size the compositor reported for the first frame. */
  frameWidth: number;
  frameHeight: number;
};

export type Screencast = {
  startedAt: number;
  stop(): Promise<Recording>;
};

export type Retimed = {
  dir: string;
  frames: number;
  /** Output frames that had to repeat the previous source frame (0 = the scene held 30 fps). */
  duplicates: number;
  sourceFrames: number;
  sourceFps: number;
};

export type Probe = {
  width: number;
  height: number;
  fps: string;
  frames: number;
  durationSec: number;
};

type WindowSize = { innerWidth: number; innerHeight: number; outerWidth: number; outerHeight: number };

/** Opens the real game at exactly 1920x1080 (page content, no window chrome in the capture). */
export async function openGamePage(): Promise<{ browser: Browser; page: Page }> {
  const browser = await chromium.launch({
    headless: false,
    args: [
      // 1 CSS pixel = 1 physical pixel, so the measured window frame is exact.
      "--force-device-scale-factor=1",
      "--window-size=1920,1080",
      "--window-position=0,0",
      // Keep drawing the page while another window covers it: the screencast is the only output,
      // so the window may sit behind the user's work.
      "--disable-backgrounding-occluded-windows",
      "--disable-renderer-backgrounding",
      "--disable-background-timer-throttling",
      "--disable-features=CalculateNativeWinOcclusion",
    ],
  });
  // Create the page with Playwright's 1920x1080 viewport (Playwright sizes the window for it),
  // then drop the emulation override: the page lays itself out at the real window client, which
  // is exactly 1920x1080. The screencast surface is that client, so no frame is resampled.
  const page = await browser.newPage({ viewport: { width: FRAME_WIDTH, height: FRAME_HEIGHT } });
  const cdp: CDPSession = await page.context().newCDPSession(page);
  await cdp.send("Emulation.clearDeviceMetricsOverride").catch(() => undefined);
  await cdp.detach().catch(() => undefined);
  await page.goto(`${FRONTEND_URL}/game`, { waitUntil: "load" });
  await waitForBoard(page);
  await fitWindow(page);
  return { browser, page };
}

async function measureWindow(page: Page): Promise<WindowSize> {
  const raw = await page.evaluate(
    "JSON.stringify({ innerWidth, innerHeight, outerWidth, outerHeight })",
  );
  return JSON.parse(String(raw)) as WindowSize;
}

/** Resizes the OS window until the page content is exactly {@link FRAME_WIDTH}x{@link FRAME_HEIGHT}. */
async function fitWindow(page: Page): Promise<void> {
  const cdp: CDPSession = await page.context().newCDPSession(page);
  const size = await measureWindow(page);
  const { windowId } = await cdp.send("Browser.getWindowForTarget");
  await cdp.send("Browser.setWindowBounds", { windowId, bounds: { windowState: "normal" } });
  await page.waitForTimeout(200);
  await cdp.send("Browser.setWindowBounds", {
    windowId,
    bounds: {
      width: size.outerWidth + (FRAME_WIDTH - size.innerWidth),
      height: size.outerHeight + (FRAME_HEIGHT - size.innerHeight),
    },
  });
  await cdp.detach().catch(() => undefined);
  await page.waitForTimeout(500);
  const fitted = await measureWindow(page);
  if (fitted.innerWidth !== FRAME_WIDTH || fitted.innerHeight !== FRAME_HEIGHT) {
    throw new Error(
      `the page content is ${fitted.innerWidth}x${fitted.innerHeight}, expected ${FRAME_WIDTH}x${FRAME_HEIGHT}`,
    );
  }
}

export async function waitForBoard(page: Page): Promise<void> {
  await page.waitForSelector("[data-table-scroller]", { timeout: 60_000 });
}

/** Skips the screen tour and collapses the "What now?" hints (the game's own tutorial switch). */
export async function dismissTutorial(page: Page): Promise<void> {
  await page.waitForTimeout(1200);
  const skipAll = page.getByRole("button", { name: "Skip all" });
  // Synthetic clicks: a phase window (the Galactic Council) may cover these buttons.
  if ((await skipAll.count()) > 0) {
    await skipAll.first().dispatchEvent("click");
    await page.waitForTimeout(300);
  }
  const hideHints = page.getByRole("button", { name: "Hide hints" });
  if ((await hideHints.count()) > 0) await hideHints.first().dispatchEvent("click");
}

/**
 * Capture-only CSS, never production code:
 * - both scrollbars are hidden, so the map scroller never paints a bar into the frame;
 * - the black page backdrop keeps the few uncovered pixels black, not the player's theme colour;
 * - the moment's "Skip" buttons and the Decisions column are hidden (the shot accepts the offer
 *   from the script; the card would only flash in frame);
 * - `cleanView` pins the game's own clean view (`styles/cleanView.css`: header height 0, every
 *   `[data-chrome]` hidden). The H toggle alone is not enough for a take: the game leaves the
 *   clean view by itself when a decision window arrives, which would flash the whole interface
 *   behind the hero scene's translucent backdrop. The H press is still made.
 */
export async function installCaptureCss(page: Page, cleanView: boolean): Promise<void> {
  // Cinema view (styles/cleanView.css): the board's own HUD leaves the frame with the chrome.
  if (cleanView) await page.evaluate("document.documentElement.setAttribute('data-cinema', '')");
  await page.addStyleTag({
    content: `
      html, body, * { scrollbar-width: none !important; -ms-overflow-style: none !important; }
      ::-webkit-scrollbar { display: none !important; width: 0 !important; height: 0 !important; }
      html, body { background: #000 !important; }
      [role="status"] button, button[class*="_skip_"] { display: none !important; }
      [aria-label="Decisions"] { display: none !important; }
      [role="dialog"][aria-label="Screen tour"] { display: none !important; }
      ${
        cleanView
          ? `html { --app-header-height: 0px !important; }
             /* Tutorial guide cards ("Your first battle"): the callout, its rings and its line. */
             [data-tour-callout], [data-tour-callout] *,
             [class*="_ring_"][data-variant], svg[class*="_line_"][aria-hidden] {
               visibility: hidden !important;
             }
             [data-chrome] { visibility: hidden !important; pointer-events: none !important; }`
          : ""
      }
    `,
  });
}

/** Turns the game's clean view on (H) and fails loudly if the page did not take it. */
export async function pressCleanView(page: Page): Promise<void> {
  await page.keyboard.press("h");
  const clean = Boolean(
    await page.evaluate("document.documentElement.hasAttribute('data-clean-view')"),
  );
  if (!clean) throw new Error("the H clean view did not turn on");
}

/** Clean view only if it is off: the game leaves it on its own when a decision window arrives. */
export async function ensureCleanView(page: Page): Promise<void> {
  const clean = Boolean(
    await page.evaluate("document.documentElement.hasAttribute('data-clean-view')"),
  );
  if (!clean) await pressCleanView(page);
}

/**
 * The map's own camera: the zoom store the map renders from, and its scroll container for the
 * pan. `import("/src/state/appStore.ts")` resolves in the Vite dev server to the very module the
 * app is using (same store instance), so this is the app's camera - no mouse, no synthetic drag.
 * The page function is a self-invoking expression: Playwright's string form evaluates an
 * expression, so an arrow function would be returned instead of run. Used only by the trailer
 * harness against the dev server.
 */
export async function setCameraOnBoard(page: Page, zoom: number): Promise<void> {
  await page.evaluate(
    `(async () => {
      const mod = await import("/src/state/appStore.ts");
      mod.useAppStore.setState({ zoomLevel: ${Number(zoom)} });
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      const scroller = document.querySelector("[data-table-scroller]");
      const area = scroller.getBoundingClientRect();
      // The galaxy's painted bounds: every system tile's visual element. The player stat areas are
      // decorations around it and may reach past the frame; the hex board is what "the map" is.
      const rects = [...document.querySelectorAll("[data-map-tile-visual]")].map((e) =>
        e.getBoundingClientRect(),
      );
      const minX = Math.min(...rects.map((r) => r.left));
      const maxX = Math.max(...rects.map((r) => r.right));
      const minY = Math.min(...rects.map((r) => r.top));
      const maxY = Math.max(...rects.map((r) => r.bottom));
      scroller.scrollLeft += (minX + maxX) / 2 - (area.left + area.width / 2);
      scroller.scrollTop += (minY + maxY) / 2 - (area.top + area.height / 2);
      await new Promise((r) => requestAnimationFrame(r));
    })()`,
  );
}

/**
 * Eased push-in on the same camera: `from` -> `to` zoom with a smoothstep (zero velocity at both
 * ends, no overshoot) while the map keeps `center`'s tile in the middle of the frame. Returns the
 * real duration in ms.
 */
export async function pushIn(
  page: Page,
  from: number,
  to: number,
  center: string,
  durationMs: number,
): Promise<number> {
  const pos = mapPosition(center);
  const took = await page.evaluate(
    `(async () => {
      const mod = await import("/src/state/appStore.ts");
      const scroller = document.querySelector("[data-table-scroller]");
      const tile = document.querySelector("#tile-${pos} [data-map-tile-visual]");
      if (!scroller || !tile) throw new Error("no map tile for ${pos}");
      const from = ${Number(from)};
      const to = ${Number(to)};
      const ms = ${Number(durationMs)};
      const ease = (x) => x * x * (3 - 2 * x);
      const start = performance.now();
      const frame = () => new Promise((r) => requestAnimationFrame(r));
      for (;;) {
        const t = Math.min(1, (performance.now() - start) / ms);
        mod.useAppStore.setState({ zoomLevel: from + (to - from) * ease(t) });
        await frame();
        await frame();
        const t2 = tile.getBoundingClientRect();
        const a2 = scroller.getBoundingClientRect();
        scroller.scrollLeft += t2.left + t2.width / 2 - (a2.left + a2.width / 2);
        scroller.scrollTop += t2.top + t2.height / 2 - (a2.top + a2.height / 2);
        if (t >= 1) return performance.now() - start;
      }
    })()`,
  );
  return Number(took);
}

/** Map positions are three digits (`000` = Mecatol Rex); reject anything else before injecting. */
function mapPosition(position: string): string {
  if (!/^\d{3}$/.test(position)) throw new Error(`bad map position ${position}`);
  return position;
}

/** Starts recording the page; frames stream until {@link Screencast.stop}. */
export async function startScreencast(page: Page, dir: string): Promise<Screencast> {
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const cdp: CDPSession = await page.context().newCDPSession(page);
  const frames: ScreencastFrame[] = [];
  let bytes = 0;
  let stopping = false;
  let frameWidth = 0;
  let frameHeight = 0;
  const startedAt = Date.now();
  cdp.on("Page.screencastFrame", (frame) => {
    if (frames.length === 0) {
      frameWidth = frame.metadata.deviceWidth;
      frameHeight = frame.metadata.deviceHeight;
    }
    const file = join(dir, `${String(frames.length).padStart(5, "0")}.jpg`);
    const buffer = Buffer.from(frame.data, "base64");
    frames.push({ at: Date.now() - startedAt, file, bytes: buffer.length });
    bytes += buffer.length;
    // Ack before the write: the renderer must not wait on our disk.
    if (!stopping) {
      void cdp
        .send("Page.screencastFrameAck", { sessionId: frame.sessionId })
        .catch(() => undefined);
    }
    writeFileSync(file, buffer);
  });
  await cdp.send("Page.startScreencast", {
    format: "jpeg",
    quality: 100,
    maxWidth: FRAME_WIDTH,
    maxHeight: FRAME_HEIGHT,
    everyNthFrame: 1,
  });
  return {
    startedAt,
    async stop() {
      stopping = true;
      await cdp.send("Page.stopScreencast").catch(() => undefined);
      await cdp.detach().catch(() => undefined);
      const stoppedAt = Date.now();
      if (frameWidth !== FRAME_WIDTH || frameHeight !== FRAME_HEIGHT) {
        throw new Error(
          `the screencast surface is ${frameWidth}x${frameHeight}, expected ${FRAME_WIDTH}x${FRAME_HEIGHT}`,
        );
      }
      return { startedAt, frames, bytes, stoppedAt, frameWidth, frameHeight };
    },
  };
}

/**
 * Samples the recording at a constant `fps` from `trimStartMs` (relative to the recording start)
 * for `durationMs`. Each output frame uses the newest source frame received at or before its
 * instant, so the result is real time: a stalled renderer shows up as `duplicates`.
 */
export function retime(
  recording: Recording,
  trimStartMs: number,
  durationMs: number,
  dir: string,
  fps = 30,
): Retimed {
  if (recording.frames.length === 0) throw new Error("the screencast captured no frames");
  if (recording.frameWidth !== FRAME_WIDTH || recording.frameHeight !== FRAME_HEIGHT) {
    throw new Error(
      `the screencast surface is ${recording.frameWidth}x${recording.frameHeight}, expected ${FRAME_WIDTH}x${FRAME_HEIGHT}`,
    );
  }
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const wanted = Math.max(1, Math.round((durationMs * fps) / 1000));
  let source = 0;
  let previous = -1;
  let duplicates = 0;
  for (let index = 0; index < wanted; index += 1) {
    const at = trimStartMs + (index * 1000) / fps;
    while (source + 1 < recording.frames.length && recording.frames[source + 1].at <= at) {
      source += 1;
    }
    if (source === previous) duplicates += 1;
    previous = source;
    copyFileSync(recording.frames[source].file, join(dir, `${String(index).padStart(4, "0")}.jpg`));
  }
  const sourceFps =
    (recording.frames.length * 1000) / Math.max(1, recording.stoppedAt - recording.startedAt);
  return {
    dir,
    frames: wanted,
    duplicates,
    sourceFrames: recording.frames.length,
    sourceFps,
  };
}

/** Encodes a `%04d.jpg` sequence as a 1920x1080 30 fps H.264 clip (1:1, no rescale). */
export function encodeFrames(framesDir: string, output: string): void {
  mkdirSync(dirname(output), { recursive: true });
  execFileSync("ffmpeg", [
    "-y",
    "-loglevel",
    "error",
    "-framerate",
    "30",
    "-i",
    join(framesDir, "%04d.jpg"),
    "-c:v",
    "libx264",
    "-crf",
    "14",
    "-preset",
    "veryfast",
    "-pix_fmt",
    "yuv420p",
    "-movflags",
    "+faststart",
    output,
  ]);
}

export function ffprobe(file: string): Probe {
  const json = execFileSync(
    "ffprobe",
    [
      "-v",
      "error",
      "-select_streams",
      "v:0",
      "-show_entries",
      "stream=width,height,r_frame_rate,nb_frames:format=duration",
      "-of",
      "json",
      file,
    ],
    { encoding: "utf8" },
  );
  const parsed = JSON.parse(json) as {
    streams?: { width?: number; height?: number; r_frame_rate?: string; nb_frames?: string }[];
    format?: { duration?: string };
  };
  const stream = parsed.streams?.[0];
  if (!stream) throw new Error(`ffprobe found no video stream in ${file}`);
  return {
    width: stream.width ?? 0,
    height: stream.height ?? 0,
    fps: stream.r_frame_rate ?? "0/0",
    frames: Number(stream.nb_frames ?? 0),
    durationSec: Number(parsed.format?.duration ?? 0),
  };
}

/** Six stills spread over the clip, for the orchestrator's frame-by-frame review. */
export function saveStills(file: string, dir: string, count = 6): string[] {
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const { durationSec } = ffprobe(file);
  const fractions = [0.03, 0.18, 0.36, 0.55, 0.76, 0.94].slice(0, count);
  return fractions.map((fraction, index) => {
    const still = join(dir, `${String(index + 1).padStart(2, "0")}.png`);
    execFileSync("ffmpeg", [
      "-y",
      "-loglevel",
      "error",
      "-ss",
      (durationSec * fraction).toFixed(3),
      "-i",
      file,
      "-frames:v",
      "1",
      still,
    ]);
    return still;
  });
}

export function waitUntil(timestamp: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, Math.max(0, timestamp - Date.now())));
}
